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
#include <cmath>
#include <cstring>
#include <limits>

#include "defaults.h"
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
    // The scope's buffers (2.2 s of every channel) are given back, not only emptied.
    std::vector<float>().swap(mon->scope.history.buf);
    std::vector<float>().swap(mon->scope.last.values);
    std::vector<float>().swap(mon->scope.last_raw);
    std::vector<ScopeAccepted>().swap(mon->scope.accepted);
    mon->scope.history.n = 0;
    mon->scope.has_last = false;
    mon->scope.has_last_raw = false;
}

void monitor_configure(OutputMonitor* mon, const PreviewCfg& cfg) {
    scope_configure(&mon->scope, cfg.span, cfg.trigger == "free" ? SCOPE_FREE : SCOPE_AUTO, cfg.level, cfg.channel,
                    SCOPE_RISING, 0.1, 0.0);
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
            o = meas_waveform_json(d, &w[c]);
            jset_num(d, o, "peak", std::max(std::fabs(w[c].max), std::fabs(w[c].min)));
        } else {
            o = yyjson_mut_obj(d);
        }
        double f = kNaN, level = kNaN;
        if (!(have_p && spectrum_peak(&mon->spectrum, p, c, 10.0, &f, &level))) f = level = kNaN;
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

static yyjson_mut_val* S() { return store_obj(&G->store, "preview"); }

yyjson_mut_val* preview_settings() { return S(); }

PreviewCfg preview_cfg() {
    yyjson_mut_val* c = S();
    PreviewCfg p;
    p.span = jnum(c, "span", 0.005);
    p.trigger = jstr(c, "trigger", "auto");
    p.channel = jnum(c, "channel", 0);
    p.level = jnum(c, "level", 0.0);
    p.nfft = jnum(c, "nfft", 8192);
    p.window = jstr(c, "window", "blackmanharris7");
    p.average = jnum(c, "average", 0);
    p.pixels = jnum(c, "pixels", 1000);
    return p;
}

OutputMonitor* preview_monitor() { return g_open ? &g_mon : nullptr; }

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
    monitor_configure(&g_mon, preview_cfg());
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

// gateway.py, _send_preview: the monitor's trace and spectrum, as kinds 5 and 6 (the layout of kinds 1 and 2).
static void send_preview() {
    const RefScopeTrace* tr = monitor_scope_trace(&g_mon, static_cast<uint32_t>(jint(S(), "pixels", 1000)));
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
// readout to the pages that show out_scope or out_spectrum.
void preview_tick(double t) {
    if (!g_open) return;
    monitor_poll(&g_mon);
    send_preview();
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
static void preview_message(const Msg* m) {
    yyjson_mut_doc* d = G->store.doc;
    yyjson_mut_val* c = S();
    if (mhas(m, "span")) jset_num(d, c, "span", std::min(std::max(mnum(m, "span", jnum(c, "span", 0.005)), 1e-4), 1.0));
    static const char* const kTriggers[] = {"auto", "free"};
    if (mstr_in(m, "trigger", kTriggers, 2)) jset_str(d, c, "trigger", mstr(m, "trigger", "auto"));
    if (mhas(m, "channel"))
        jset_int(d, c, "channel",
                 static_cast<int64_t>(std::min(std::max(mnum(m, "channel", jnum(c, "channel", 0)), 0.0), 63.0)));
    if (mhas(m, "level")) jset_num(d, c, "level", std::min(std::max(mnum(m, "level", jnum(c, "level", 0.0)), -1.0), 1.0));
    if (mhas(m, "nfft")) {
        // Python's int() truncates toward zero; anything outside 256 .. 65536 fails the test below anyway, so only
        // values within it are converted (a cast of a value beyond the integer's range is undefined).
        const double v = mnum(m, "nfft", jnum(c, "nfft", 8192));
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
    if (g_open) {
        monitor_configure(&g_mon, preview_cfg());
        monitor_resend(&g_mon);
    }
}

bool preview_handle(const char* kind, const Msg* m) {
    if (std::strcmp(kind, "preview") != 0) return false;
    preview_message(m);
    return true;
}

// The preview field of the state message: the settings, with open, and rate and bin_hz while the monitor is open.
void preview_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    yyjson_mut_val* p = jcopy(d, S());
    if (g_open) {
        jset_bool(d, p, "open", true);
        jset_int(d, p, "rate", static_cast<int64_t>(g_mon.stream->rate));
        jset_num(d, p, "bin_hz", g_mon.rate / g_mon.spectrum.nfft);
    } else {
        jset_bool(d, p, "open", false);
    }
    jset_val(d, m, "preview", p);
}

// gateway.py, _disconnect: the monitor closes with the engine.
void preview_engine_lost() { close_monitor(); }
