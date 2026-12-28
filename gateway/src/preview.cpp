// The Generator page's preview of the output (notes/framework/interfaces.md, Section 8.1). A port of
// frontend/scm_client/monitor.py (OutputMonitor) and of frontend/gateway.py's _close_monitor, _check_output,
// _send_preview, _out_readout, _preview_message (the "preview" branch of handle), the preview field of _state_message,
// and the monitor's parts of the main loop (poll, send, readout) and of _disconnect.
//
// The monitor is open only while a page shows the preview (view out_scope or out_spectrum) and the engine has an output
// stream, so that the gateway reads the output ring only for a page that asks for it. It computes the scope and the
// spectrum itself (processing.h) from the frames of the ring, sends them as kinds 5 and 6 with the layout of kinds 1
// and 2, and five times a second sends the "out_readout" message to the pages that show the preview.
#include "preview.h"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstring>
#include <limits>

#include "defaults.h"
#include "genmod.h"
#include "gw.h"
#include "measure.h"
#include "modules.h"

static const double kNaN = std::numeric_limits<double>::quiet_NaN();

// Binary messages (interfaces.md, Section 8): the preview's kinds (kind 4 is the lock-in's) and the min-max flag.
enum { KIND_OUT_SCOPE = 5, KIND_OUT_SPECTRUM = 6 };
enum { FLAG_MINMAX = 1 };

// ---- the output monitor (monitor.py) ------------------------------------------------------------------------------------

bool monitor_open(OutputMonitor* mon, StreamMap* stream) {
    mon->stream = stream;
    mon->rate = static_cast<double>(stream->rate);
    mon->channels = stream->channels;
    mon->reader_on = reader_init(&mon->reader, &stream->v, stream->rate);  // at most one second per poll
    if (!mon->reader_on) {
        reader_free(&mon->reader);
        stream_close(stream);
        mon->stream = nullptr;
        return false;
    }
    scope_init(&mon->scope, mon->rate, mon->channels);
    spectrum_init(&mon->spectrum, mon->rate, mon->channels);
    mon->has_sent_scope = false;
    mon->sent_scope_id = 0;
    mon->has_sent_spec = false;
    mon->sent_spec_version = 0;
    mon->sent_spec_total = 0;
    mon->fresh = true;
    return true;
}

void monitor_close(OutputMonitor* mon) {
    if (mon->reader_on) reader_free(&mon->reader);
    mon->reader_on = false;
    if (mon->stream != nullptr) stream_close(mon->stream);
    mon->stream = nullptr;
    spectrum_free(&mon->spectrum);
    // The scope's buffers (twice 2.2 s of every channel, more for a span above a second) are given back, not only
    // emptied.
    std::vector<float>().swap(mon->scope.history.buf);
    std::vector<float>().swap(mon->scope.last.values);
    std::vector<float>().swap(mon->scope.last_raw);
    std::vector<ScopeAccepted>().swap(mon->scope.accepted);
    mon->scope.history.n = 0;
    mon->scope.history.w = 0;
    mon->scope.history.cap = 0;
    mon->scope.history.room = 0;
    mon->scope.has_last = false;
    mon->scope.has_last_raw = false;
}

// The phase in units of 2^-64 cycle: u = round(phi / 360 deg * 2^64), the engine's phase-accumulator scale. A
// negative phase is brought into [0, 360) first, and a NaN (for which ph >= 0 is false and ph < 0 is false too)
// becomes 0.
uint64_t preview_phase_units(double deg) {
    double ph = std::fmod(deg, 360.0);  // 360 degrees are 0
    if (!(ph >= 0.0)) ph = ph < 0.0 ? ph + 360.0 : 0.0;
    const double two64 = 18446744073709551616.0;  // 2^64
    const double u = std::nearbyint(ph / 360.0 * two64);
    return u >= two64 ? 0 : static_cast<uint64_t>(u);  // a phase just below 360 degrees may round up to a full cycle
}

void monitor_configure(OutputMonitor* mon, const PreviewCfg& cfg, const PreviewPhaseRef* ref) {
    const bool gen = cfg.trigger == "generator" && ref != nullptr && ref->step != 0;
    const int mode = cfg.trigger == "free" ? SCOPE_FREE : gen ? SCOPE_GENERATOR : SCOPE_AUTO;
    scope_set_reference(&mon->scope, gen, gen ? ref->index0 : 0, gen ? ref->phase0 : 0, gen ? ref->step : 0,
                        preview_phase_units(cfg.gen_phase_deg));
    // a rising edge, a tenth of the span before the trigger and no holdoff: monitor.py's fixed settings (configure),
    // design choices; the page sets only the span, the trigger kind, the channel and the level
    scope_configure(&mon->scope, cfg.span, mode, cfg.level, cfg.channel, SCOPE_RISING, 0.1, 0.0);
    // average 0 shows the latest segment; N > 0 an exponential average with a time constant of N segments, whose
    // count N is passed as the length (interfaces.md, Section 8, message `preview`, `average`); overlap 0.5 (preview.h)
    const int64_t n = static_cast<int64_t>(cfg.average);
    spectrum_configure(&mon->spectrum, cfg.nfft, window_code(cfg.window.c_str()), n > 0 ? SPEC_EXPONENTIAL : SPEC_NONE,
                       LEN_COUNT, static_cast<double>(std::max<int64_t>(n, 1)), kNaN, XS_OFF, false, kNaN, kNaN, 0.5);
}

void monitor_poll(OutputMonitor* mon) {
    if (!mon->reader_on) return;
    for (int i = 0; i < 4; ++i) {  // catch up if more than a second is waiting
        ReadResult r = reader_poll(&mon->reader);
        if (r.frames > 0) {
            mon->fresh = true;
            scope_feed(&mon->scope, r.first_index, mon->reader.buf, r.pieces, r.n_pieces);
            spectrum_feed(&mon->spectrum, r.first_index, mon->reader.buf, r.pieces, r.n_pieces);
        }
        if (r.frames < mon->reader.buf_frames) break;
    }
}

const RefScopeTrace* monitor_scope_trace(OutputMonitor* mon, uint32_t pixels) {
    if (!mon->fresh) return nullptr;
    mon->fresh = false;
    const RefScopeTrace* tr = scope_trace(&mon->scope, pixels);
    if (tr == nullptr || (mon->has_sent_scope && mon->sent_scope_id == mon->scope.last_id)) return nullptr;
    mon->has_sent_scope = true;
    mon->sent_scope_id = mon->scope.last_id;
    return tr;
}

bool monitor_spectrum_rows(OutputMonitor* mon, std::vector<float>* db, uint32_t* rows) {
    const Spectrum& sp = mon->spectrum;
    if (sp.segments == 0 ||
        (mon->has_sent_spec && mon->sent_spec_version == sp.version && mon->sent_spec_total == sp.total))
        return false;
    mon->has_sent_spec = true;
    mon->sent_spec_version = sp.version;
    mon->sent_spec_total = sp.total;
    bool cross = false;
    return spectrum_dbfs(&sp, db, rows, &cross);
}

void monitor_resend(OutputMonitor* mon) {
    mon->has_sent_scope = false;
    mon->has_sent_spec = false;
    mon->fresh = true;
}

void monitor_readout(OutputMonitor* mon, yyjson_mut_doc* d, yyjson_mut_val* out) {
    const ScopeHistory& h = mon->scope.history;
    const uint64_t n = std::min<uint64_t>(h.n, static_cast<uint64_t>(kMonitorMeasureSeconds * mon->rate));
    std::vector<double> p;
    const bool have_p = spectrum_power(&mon->spectrum, &p);
    // each channel's spectral peak as the frequency hint of its crossings, as the main page's readout has: without
    // one, the frequency fell back to a 131,072-point FFT per channel five times a second (performance_review.md)
    // (131072 = 4 x 32768: meas_peak_frequency pads half a second, 24000 frames at 48 kHz, to the next power of two,
    // 32768, and four times that); the tone is sought above 10 Hz (preview.h)
    std::vector<double> hints(mon->channels, kNaN);
    for (uint32_t c = 0; c < mon->channels && have_p; ++c) {
        double f = kNaN, level = kNaN;
        if (spectrum_peak(&mon->spectrum, p, c, 10.0, &f, &level)) hints[c] = f;
    }
    std::vector<MeasWaveform> w;
    if (n >= 2) {
        uint64_t got = 0;
        const float* x = history_newest(&h, n, &got);
        w = meas_waveform(x, got, mon->channels, mon->rate, hints.data(), static_cast<uint32_t>(hints.size()));
    }
    yyjson_mut_val* chans = yyjson_mut_arr(d);
    for (uint32_t c = 0; c < mon->channels; ++c) {
        yyjson_mut_val* o;
        if (!w.empty()) {
            // A silent or constant trace has no frequency, even if the averaged FFT remembers a tone.
            if (w[c].max == w[c].min) w[c].freq_hz = kNaN;
            o = meas_waveform_json(d, &w[c]);
            jset_num(d, o, "peak", std::max(std::fabs(w[c].max), std::fabs(w[c].min)));
        } else {
            o = yyjson_mut_obj(d);
        }
        double f = kNaN, level = kNaN;
        if (!(have_p && !w.empty() && w[c].max != w[c].min && spectrum_peak(&mon->spectrum, p, c, 10.0, &f, &level))) f = level = kNaN;
        jset_num_or_null(d, o, "tone_hz", f);
        jset_num_or_null(d, o, "tone_dbfs", level);
        yyjson_mut_arr_append(chans, o);
    }
    const Spectrum& sp = mon->spectrum;
    jset_val(d, out, "channels", chans);
    jset_num(d, out, "seconds", static_cast<double>(n) / mon->rate);
    jset_bool(d, out, "triggered", mon->scope.triggered);
    jset_int(d, out, "segments", sp.segments);
    jset_int(d, out, "missed_frames", static_cast<int64_t>(mon->reader.missed_total));
    jset_num(d, out, "bin_hz", mon->rate / sp.nfft);
    jset_num(d, out, "enbw_bins", sp.enbw_bins);
}

// ---- the preview part (gateway.py) --------------------------------------------------------------------------------------

static OutputMonitor g_mon;
static bool g_open = false;
static std::string g_key;  // mapping name and generation of the output slot the monitor reads (gateway.py, outmon_key)
static uint32_t g_key_gen = 0;
static double g_t_out = 0.0;  // the next out_readout (the pump's t_out)

// The phase reference of the generator trigger as code 77 last answered it (interfaces.md, Section 8.10), for the tone,
// source or modulator it was asked for, kept between the asks. An answer for another than the one chosen does not
// count: the preview then triggers on the level until the new answer comes.
enum RefStatus { REF_NONE = 0, REF_OK = 1, REF_REFUSED = 2, REF_NO_ANSWER = 3 };
struct RefAnswer {
    int status;  // RefStatus
    int kind;    // 0 a tone, 1 a source slot, 3 a row's modulator (code 77's kinds); -1 before the first answer
    int number;
    int part;  // a modulator's part (0 or 1); 0 for the others
    PreviewPhaseRef ref;  // with REF_OK
    int code;             // with REF_REFUSED, the engine's result code, and its reply
    std::string reply;
};
static RefAnswer g_ans = {REF_NONE, -1, 0, 0, {0, 0, 0}, 0, ""};
static std::atomic<int> g_ref_tasks{0};  // requests running: at most one at a time
static bool g_ref_again = false;          // asked for again while a request ran
static uint64_t g_ref_generation = 0;     // counts the resets of the part: an answer that arrives after one is dropped
static double g_t_ref = 0.0;              // the next once-a-second request
static double g_t_trace = 0.0;            // the next trace of a span above a second (span / 100 apart)

static yyjson_mut_val* S() { return store_obj(&G->store, "preview"); }

yyjson_mut_val* preview_settings() { return S(); }

// The settings with their defaults where the store has none: a span of 5 ms, the auto trigger at 0 FS on output 0,
// 32768 points ("32768 at first, the user's choice, 8192 before", interfaces.md, Section 8, message `preview`), the
// 7-term Blackman-Harris window ("blackmanharris7 at first", the same place), the latest segment (average 0), a plot
// 1000 pixels wide, and for the phase trigger tone 1 at 0 degrees. The span, the level, the pixels and the phase
// trigger's defaults are design choices.
PreviewCfg preview_cfg() {
    yyjson_mut_val* c = S();
    PreviewCfg p;
    p.span = jnum(c, "span", 0.005);
    p.trigger = jstr(c, "trigger", "auto");
    p.channel = jnum(c, "channel", 0);
    p.level = jnum(c, "level", 0.0);
    p.nfft = jnum(c, "nfft", 32768);
    p.window = jstr(c, "window", "blackmanharris7");
    p.average = jnum(c, "average", 0);
    p.pixels = jnum(c, "pixels", 1000);
    p.gen_ref = jstr(c, "gen_ref", "tone");
    p.gen_number = jnum(c, "gen_number", 0);
    p.gen_part = jnum(c, "gen_part", 0);
    p.gen_phase_deg = jnum(c, "gen_phase_deg", 0.0);
    return p;
}

OutputMonitor* preview_monitor() { return g_open ? &g_mon : nullptr; }

// ---- the phase trigger's reference (interfaces.md, Section 8.10) ---------------------------------------------------------

static int ref_kind(const PreviewCfg& c) { return c.gen_ref == "source" ? 1 : c.gen_ref == "mod" ? 3 : 0; }
static int ref_number(const PreviewCfg& c) { return static_cast<int>(c.gen_number); }
static int ref_part(const PreviewCfg& c) { return ref_kind(c) == 3 ? static_cast<int>(c.gen_part) : 0; }

// "Tone 2" or "source 3": the page's names of the tones 1 to 4 and of the source rows, which count from 1; for a
// modulator "the FM modulator of source 3" (its part's type as the modulation's setting has it, "AM" for the
// amplitude part, "angle" for an angle part not set).
static std::string ref_name(const PreviewCfg& c, bool capital) {
    if (ref_kind(c) == 3) {
        const int row = ref_number(c);
        const std::string slot = row < 4 ? "tone" + std::to_string(row) : "source" + std::to_string(row - 4);
        const std::string rowname = row < 4 ? "tone " + std::to_string(row + 1) : "source " + std::to_string(row - 3);
        std::string what = ref_part(c) == 0 ? "AM" : "angle";
        GmSetting set;
        if (ref_part(c) == 1 && genmod_get(slot, &set) && (set.angle.type == "pm" || set.angle.type == "fm"))
            what = set.angle.type == "pm" ? "PM" : "FM";
        return std::string(capital ? "The " : "the ") + what + " modulator of " + rowname;
    }
    const char* word = ref_kind(c) == 1 ? (capital ? "Source " : "source ") : (capital ? "Tone " : "tone ");
    return word + std::to_string(ref_number(c) + 1);
}

// The reference to trigger on for the current choice, or null (no phase trigger chosen, or no answer for it).
static const PreviewPhaseRef* current_ref(const PreviewCfg& c) {
    if (c.trigger != "generator") return nullptr;
    if (g_ans.status != REF_OK || g_ans.kind != ref_kind(c) || g_ans.number != ref_number(c) ||
        g_ans.part != ref_part(c))
        return nullptr;
    return &g_ans.ref;
}

// The monitor follows the settings and the reference; with resend, it sends its trace and spectrum again.
static void configure_monitor(bool resend) {
    if (!g_open) return;
    const PreviewCfg c = preview_cfg();
    monitor_configure(&g_mon, c, current_ref(c));
    if (resend) monitor_resend(&g_mon);
}

// The trigger in use ("generator", "level" or "free") and, when it is not the one chosen, the sentence that says why
// and what the preview does instead; empty with the trigger chosen.
static void trigger_in_use(std::string* used, std::string* note) {
    const PreviewCfg c = preview_cfg();
    note->clear();
    if (c.trigger == "free") {
        *used = "free";
        return;
    }
    if (c.trigger != "generator" || current_ref(c) != nullptr) {
        *used = c.trigger == "generator" ? "generator" : "level";
        return;
    }
    *used = "level";
    // the output the level trigger watches: the scope's, which keeps the channel within the stream's
    const int ch = g_open ? g_mon.scope.channel : static_cast<int>(c.channel);
    const std::string fallback = ": level trigger on output " + std::to_string(ch + 1) + ".";
    const bool answered = g_ans.kind == ref_kind(c) && g_ans.number == ref_number(c) && g_ans.part == ref_part(c) &&
                          g_ans.status != REF_NONE;
    // result code 3 is code 77's "no phase" refusal (the tone or source keeps no phase or does not play; for a
    // modulator, the row's own oscillator is not in use; interfaces.md, Sections 8.10 and 42.2)
    if (!answered) {
        *note = "The phase of " + ref_name(c, false) + " has not been read from the engine yet" + fallback;
    } else if (g_ans.status == REF_REFUSED && g_ans.code == 3) {
        *note = ref_name(c, true) + (ref_kind(c) == 1   ? " keeps no phase or does not play"
                                     : ref_kind(c) == 3 ? " is not the row's own oscillator, or is off"
                                                        : " does not play") +
                fallback;
    } else if (g_ans.status == REF_REFUSED) {
        *note = "The engine refused the phase request for " + ref_name(c, false) + " (" + g_ans.reply + ")" + fallback;
    } else {
        *note = "The engine did not answer the phase request" + fallback;
    }
}

// Code 77's answer as the part keeps it: the reference with its phase put together from its two halves and its step
// rounded to an integer; a refusal with its code and reply; or no answer (the command not sent, abandoned or timed out).
static RefAnswer answer_of(const CmdResult& r, int kind, int number, int part) {
    RefAnswer a = {REF_NO_ANSWER, kind, number, part, {0, 0, 0}, 0, ""};
    const double two64 = 18446744073709551616.0;  // 2^64
    // The results come as doubles, so the 64-bit phase arrives as its two 32-bit halves (each exact in a double's
    // 53-bit mantissa), phase0 = hi 2^32 + lo; 4294967296 = 2^32 is each half's bound. The frame index and the step
    // must lie in [0, 2^64), the step at least 1 (interfaces.md, Section 8.10). A step, 2^64 f / fs, is mostly above
    // 2^53 and so arrives rounded to 53 significant bits: a relative error of at most 2^-53, so that the phase it
    // predicts drifts by at most about 1.1e-16 of a cycle per cycle elapsed.
    if (r.status == CS_DONE && r.result_code == 0) {
        const double i0 = r.results[0], hi = r.results[1], lo = r.results[2], st = std::nearbyint(r.results[3]);
        if (i0 >= 0.0 && i0 < two64 && hi >= 0.0 && hi < 4294967296.0 && lo >= 0.0 && lo < 4294967296.0 && st >= 1.0 &&
            st < two64) {
            a.status = REF_OK;
            a.ref.index0 = static_cast<uint64_t>(i0);
            a.ref.phase0 = (static_cast<uint64_t>(hi) << 32) | static_cast<uint64_t>(lo);
            a.ref.step = static_cast<uint64_t>(st);
        } else {  // a reference no phase can be had from counts as the engine's "no phase"
            a.status = REF_REFUSED;
            a.code = 3;
            a.reply = "no phase";
        }
    } else if (r.status == CS_DONE || r.status == CS_FAILED) {
        a.status = REF_REFUSED;
        a.code = r.result_code;
        a.reply = r.reply;
    }
    return a;
}

// Ask code 77 for the chosen tone's, source's or modulator's reference, in a task of its own (gw_cmd waits for the
// engine): iargs {kind, number}, for a modulator {3, row, part} (interfaces.md, Section 42.2). One
// request runs at a time; a request asked for meanwhile runs after it, with the settings as they are then.
static void ask_reference() {
    if (preview_cfg().trigger != "generator") return;
    if (g_ref_tasks.load() > 0) {
        g_ref_again = true;
        return;
    }
    ++g_ref_tasks;
    const uint64_t generation = g_ref_generation;
    // three rounds and the command's wait of 1 s (gw_cmd_v's last argument) are design choices
    gw_spawn([generation]() {
        for (int round = 0; round < 3; ++round) {  // a few rounds at most; the once-a-second request catches up
            g_ref_again = false;
            const PreviewCfg c = preview_cfg();
            if (generation != g_ref_generation || c.trigger != "generator") break;
            const int kind = ref_kind(c), number = ref_number(c), part = ref_part(c);
            const std::vector<int64_t> iargs =
                kind == 3 ? std::vector<int64_t>{kind, number, part} : std::vector<int64_t>{kind, number};
            const CmdResult r = gw_cmd_v(CMD_GEN_REFERENCE, 0, std::vector<double>(), iargs, "", 1.0);
            // gw_cmd released the lock while it waited: the part may have been reset and the choice changed since, so
            // the answer is kept for the tone or source it was asked for, and the settings are read again
            if (generation != g_ref_generation) break;
            g_ans = answer_of(r, kind, number, part);
            configure_monitor(false);
            G->state_dirty = true;
            if (!g_ref_again) break;
        }
        --g_ref_tasks;
    });
}

void preview_generator_command() { ask_reference(); }

int preview_tasks() { return g_ref_tasks.load(); }

// gateway.py, _close_monitor.
static void close_monitor() {
    if (g_open) monitor_close(&g_mon);
    g_open = false;
    g_key.clear();
    g_key_gen = 0;
}

bool preview_open(const char* name, uint32_t generation) {
    close_monitor();
    StreamMap* s = stream_open(name);
    if (s == nullptr) return false;  // the stream is being opened: tried again at the next check
    if (!monitor_open(&g_mon, s)) return false;
    g_open = true;
    g_key = name;
    g_key_gen = generation;
    configure_monitor(false);
    g_t_ref = 0.0;  // with a phase trigger chosen, its reference is asked for at the next tick
    G->state_dirty = true;
    return true;
}

void preview_init() {
    // The settings from the Python gateway's default state (its prev_cfg; the state message adds "open"), and the rest
    // of the part's state as a fresh gateway has it.
    yyjson_mut_val* c = store_default("preview", "preview");
    yyjson_mut_obj_remove_key(c, "open");
    close_monitor();
    g_t_out = 0.0;
    g_ans = RefAnswer{REF_NONE, -1, 0, 0, {0, 0, 0}, 0, ""};
    g_ref_again = false;
    ++g_ref_generation;
    g_t_ref = 0.0;
    g_t_trace = 0.0;
}

// gateway.py, _check_output: open the output monitor while a page shows the preview and the engine has an output
// stream; close it otherwise, so that the gateway reads the output ring only for a page that asks for it.
void preview_check() {
    const int o = gw_output_slot();
    if (o < 0 || !(view_wanted(V_OUT_SCOPE) || view_wanted(V_OUT_SPECTRUM))) {
        if (g_open) {
            close_monitor();
            G->state_dirty = true;
        }
        return;
    }
    const StreamStatus* s = gw_slot(o);
    const std::string key = field_text(s->stream_mapping, sizeof(s->stream_mapping));
    if (!g_open || key != g_key || s->generation != g_key_gen) preview_open(key.c_str(), s->generation);
}

// gateway.py, _send_preview: the monitor's trace and spectrum, as kinds 5 and 6 (the layout of kinds 1 and 2). A trace
// of a span above a second is made at most every hundredth of its span (framework_plan.md, Section 105): each
// takes the min-max of the whole span, and a 10 s span at a high rate would otherwise cost much at every poll.
static void send_preview(double t) {
    const bool long_span = g_mon.scope.span > 1.0;
    const RefScopeTrace* tr = nullptr;
    // at most 100 traces per span (one every span / 100 s; Section 105's choice): a 10 s span then gets a trace every
    // 0.1 s; the default of 1000 pixels is preview_cfg's
    if (!long_span || t >= g_t_trace) {
        tr = monitor_scope_trace(&g_mon, static_cast<uint32_t>(jint(S(), "pixels", 1000)));
        if (long_span && tr != nullptr) g_t_trace = t + g_mon.scope.span / 100.0;
    }
    if (tr != nullptr) {
        std::string data = bin_header(KIND_OUT_SCOPE, tr->channels, tr->points, tr->minmax ? FLAG_MINMAX : 0, tr->x0,
                                      tr->dx);
        bin_append_f32s(&data, tr->values.data(), tr->values.size());
        gw_send_frame(V_OUT_SCOPE, data);
    }
    std::vector<float> db;
    uint32_t rows = 0;
    if (monitor_spectrum_rows(&g_mon, &db, &rows) && rows > 0) {
        const uint32_t pts = static_cast<uint32_t>(db.size() / rows);
        std::string data = bin_header(KIND_OUT_SPECTRUM, rows, pts, 0, 0.0, g_mon.rate / g_mon.spectrum.nfft);
        bin_append_f32s(&data, db.data(), db.size());
        gw_send_frame(V_OUT_SPECTRUM, data);
    }
}

std::string preview_readout_text() {
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* m = yyjson_mut_obj(d);
    jset_str(d, m, "type", "out_readout");
    jset_val(d, m, "channels", yyjson_mut_arr(d));
    jset_num(d, m, "seconds", 0.0);
    jset_bool(d, m, "triggered", false);
    jset_int(d, m, "segments", 0);
    jset_int(d, m, "missed_frames", 0);
    if (g_open) monitor_readout(&g_mon, d, m);
    std::string text = json_text(d, m);
    yyjson_mut_doc_free(d);
    return text;
}

// The monitor's part of the main loop (gateway.py, pump): poll the ring, send what is new, and five times a second the
// readout to the pages that show out_scope or out_spectrum. With a phase trigger chosen, its reference is asked for
// once a second (in a task: the loop does not wait for the engine).
void preview_tick(double t) {
    if (!g_open) return;
    // the phase reference once a second and the readout five times a second, as interfaces.md states them (the
    // `out_readout` row of Section 8 and Section 8.10); both intervals are design choices
    if (t >= g_t_ref) {
        g_t_ref = t + 1.0;
        ask_reference();
    }
    monitor_poll(&g_mon);
    send_preview(t);
    if (t >= g_t_out) {
        g_t_out = t + 0.2;
        const unsigned out_views = (1u << V_OUT_SCOPE) | (1u << V_OUT_SPECTRUM);
        std::vector<int> pages;
        for (int p : page_ids())
            if (page_views(p) & out_views) pages.push_back(p);
        if (!pages.empty()) {
            const std::string text = preview_readout_text();
            for (int p : pages) send_page(p, text, false);
        }
    }
}

// gateway.py, _preview_message: the settings of the `preview` message (interfaces.md, Section 8), each clamped to its
// range; the monitor, if open, follows them and sends its trace and spectrum again.
// The ranges: span 0.1 ms to 10 s, level -1 to 1 FS, nfft a power of two from 256 to 65536 and average 0 to 1000
// (interfaces.md, Section 8, message `preview`); gen_number up to 3 for the four tones, 7 for the eight source slots
// and 11 for the twelve modulator rows (the same place); the output channel up to 63 and the pixels from 100 to 4000
// are design choices.
static void preview_message(const Msg* m) {
    yyjson_mut_doc* d = G->store.doc;
    yyjson_mut_val* c = S();
    const PreviewCfg before = preview_cfg();
    if (mhas(m, "span")) jset_num(d, c, "span", std::min(std::max(mnum(m, "span", jnum(c, "span", 0.005)), 1e-4), 10.0));
    static const char* const kTriggers[] = {"auto", "free", "generator"};
    if (mstr_in(m, "trigger", kTriggers, 3)) jset_str(d, c, "trigger", mstr(m, "trigger", "auto"));
    // The phase trigger's tone, source or modulator (interfaces.md, Sections 8.10 and 42.2): an unknown gen_ref is
    // ignored, gen_number is kept within 0 to 3 for a tone, 0 to 7 for a source slot and 0 to 11 for a modulator's row
    // (also when only gen_ref changes), gen_part within 0 and 1, and gen_phase_deg within 0 to 360 degrees.
    static const char* const kGenRefs[] = {"tone", "source", "mod"};
    if (mstr_in(m, "gen_ref", kGenRefs, 3)) jset_str(d, c, "gen_ref", mstr(m, "gen_ref", "tone"));
    if (mhas(m, "gen_number") || mhas(m, "gen_ref")) {
        const std::string ref = jstr(c, "gen_ref", "tone");
        const double top = ref == "source" ? 7.0 : ref == "mod" ? 11.0 : 3.0;
        jset_int(d, c, "gen_number",
                 static_cast<int64_t>(std::min(std::max(mnum(m, "gen_number", jnum(c, "gen_number", 0)), 0.0), top)));
    }
    if (mhas(m, "gen_part"))
        jset_int(d, c, "gen_part",
                 static_cast<int64_t>(std::min(std::max(mnum(m, "gen_part", jnum(c, "gen_part", 0)), 0.0), 1.0)));
    if (mhas(m, "gen_phase_deg"))
        jset_num(d, c, "gen_phase_deg",
                 std::min(std::max(mnum(m, "gen_phase_deg", jnum(c, "gen_phase_deg", 0.0)), 0.0), 360.0));
    if (mhas(m, "channel"))
        jset_int(d, c, "channel",
                 static_cast<int64_t>(std::min(std::max(mnum(m, "channel", jnum(c, "channel", 0)), 0.0), 63.0)));
    if (mhas(m, "level")) jset_num(d, c, "level", std::min(std::max(mnum(m, "level", jnum(c, "level", 0.0)), -1.0), 1.0));
    if (mhas(m, "nfft")) {
        // Python's int() truncates toward zero; anything outside 256 .. 65536 fails the test below anyway, so only
        // values within it are converted (a cast of a value beyond the integer's range is undefined).
        // (65537 rather than 65536 as the open bound lets 65536.5 through to be truncated to 65536, as int() does.)
        const double v = mnum(m, "nfft", jnum(c, "nfft", 32768));
        if (v >= 256.0 && v < 65537.0) {
            const int64_t n = static_cast<int64_t>(v);
            if ((n & (n - 1)) == 0 && n >= 256 && n <= (1 << 16)) jset_int(d, c, "nfft", n);
        }
    }
    if (mstr_in(m, "window", kWindowNames, kProcWindows)) jset_str(d, c, "window", mstr(m, "window", "hann"));
    if (mhas(m, "average"))
        jset_int(d, c, "average",
                 static_cast<int64_t>(std::min(std::max(mnum(m, "average", jnum(c, "average", 0)), 0.0), 1000.0)));
    if (mhas(m, "pixels"))
        jset_int(d, c, "pixels",
                 static_cast<int64_t>(std::min(std::max(mnum(m, "pixels", jnum(c, "pixels", 1000)), 100.0), 4000.0)));
    configure_monitor(true);
    // A new trigger choice (the trigger, or the phase trigger's tone, source or modulator) asks for its reference at
    // once.
    const PreviewCfg after = preview_cfg();
    if (after.trigger == "generator" && (after.trigger != before.trigger || after.gen_ref != before.gen_ref ||
                                         after.gen_number != before.gen_number || after.gen_part != before.gen_part))
        ask_reference();
}

bool preview_handle(const char* kind, const Msg* m) {
    if (std::strcmp(kind, "preview") != 0) return false;
    preview_message(m);
    return true;
}

// The preview field of the state message: the settings (the phase trigger's with their defaults until a page sets
// them), with open, rate and bin_hz while the monitor is open, and the trigger in use with its note and, while the phase
// trigger waits for a full trace, next_trace_s (Section 8.10).
void preview_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    yyjson_mut_val* p = jcopy(d, S());
    const PreviewCfg c = preview_cfg();
    if (yyjson_mut_obj_get(p, "gen_ref") == nullptr) jset_str(d, p, "gen_ref", c.gen_ref.c_str());
    if (yyjson_mut_obj_get(p, "gen_number") == nullptr) jset_int(d, p, "gen_number", static_cast<int64_t>(c.gen_number));
    if (yyjson_mut_obj_get(p, "gen_part") == nullptr) jset_int(d, p, "gen_part", static_cast<int64_t>(c.gen_part));
    if (yyjson_mut_obj_get(p, "gen_phase_deg") == nullptr) jset_num(d, p, "gen_phase_deg", c.gen_phase_deg);
    std::string used, note;
    trigger_in_use(&used, &note);
    jset_str(d, p, "trigger_used", used.c_str());
    jset_str(d, p, "trigger_note", note.c_str());
    // While the phase trigger is in use and waits for a t_m with a full trace (a slow tone), the seconds until the
    // output has it; null otherwise.
    jset_num_or_null(d, p, "next_trace_s",
                     g_open && used == "generator" ? g_mon.scope.next_trace_s : std::numeric_limits<double>::quiet_NaN());
    if (g_open) {
        jset_bool(d, p, "open", true);
        jset_int(d, p, "rate", static_cast<int64_t>(g_mon.stream->rate));
        jset_num(d, p, "bin_hz", g_mon.rate / g_mon.spectrum.nfft);
    } else {
        jset_bool(d, p, "open", false);
    }
    jset_val(d, m, "preview", p);
}

// gateway.py, _disconnect: the monitor closes with the engine, and the phase reference, which was that engine's, is
// forgotten.
void preview_engine_lost() {
    close_monitor();
    g_ans = RefAnswer{REF_NONE, -1, 0, 0, {0, 0, 0}, 0, ""};
    g_ref_again = false;
    ++g_ref_generation;
}
