// The levels the speech transmission index needs (sti_levels.h; framework_plan.md, Section 106; interfaces.md,
// Section 13.6).
#include "sti_levels.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <limits>
#include <string>
#include <vector>

#include "arb_stream.h"
#include "calibration.h"
#include "csv_time.h"
#include "defaults.h"
#include "fra.h"
#include "gw.h"
#include "modules.h"
#include "record_files.h"
#include "stream_reader.h"

namespace {

const double kNaN = std::numeric_limits<double>::quiet_NaN();
const char* kBandNames[kStiBands] = {"125 Hz", "250 Hz", "500 Hz", "1 kHz", "2 kHz", "4 kHz", "8 kHz"};
// A design choice (framework_plan.md, Section 106.10: "after 0.25 s for the filters to settle"). A filter switched on
// into a steady sound settles as its impulse response dies away; the slowest of the seven, the 125 Hz octave's
// 8th-order band-pass, leaves 1e-6 of its impulse response's energy after 183 ms and 1e-9 after 278 ms
// (Section 109), so after 0.25 s its start-up transient no longer moves a level measured over seconds.
const double kSkipS = 0.25;  // the octave filters settle before a measurement counts

enum Job { JOB_NONE, JOB_NOISE, JOB_SPEECH, JOB_FILE };

Job g_job = JOB_NONE;
// The last refusal or what the last measurement gave, tagged with the page whose request it answers (reply.h;
// interfaces.md, Section 8.3): a refusal the asking page's, a measurement's end the page that started it.
GwReply g_message;
int g_job_page = 0;             // the page whose request started the measurement under way (plan Section 50.11)
StiBandMeter g_meter;
StreamReader g_reader;
bool g_reader_on = false;
StreamMap* g_job_stream = nullptr;
int g_job_channel = 0;
uint32_t g_job_channels = 1;
double g_job_frames = 0.0, g_job_total = 0.0, g_next_dirty = 0.0;
StreamFileReader g_file;
uint64_t g_file_pos = 0;
int g_file_channel = 0;         // 0-based, -1 the mean of every channel

const char* job_name(Job j) {
    switch (j) {
    case JOB_NOISE: return "noise";
    case JOB_SPEECH: return "speech";
    case JOB_FILE: return "file";
    default: return "";
    }
}

yyjson_mut_val* settings() {
    yyjson_mut_val* c = jget(G->store.root, "sti");
    if (c == nullptr || !yyjson_mut_is_obj(c)) c = store_default("sti", "sti");
    return c;
}

yyjson_mut_val* part(const char* name) {
    yyjson_mut_val* c = settings();
    yyjson_mut_val* p = jget(c, name);
    if (p == nullptr || !yyjson_mut_is_obj(p)) {
        p = yyjson_mut_obj(G->store.doc);
        jset_val(G->store.doc, c, name, p);
    }
    return p;
}

// Seven numbers of a list in a mutable object, false unless all are there and finite.
bool seven(yyjson_mut_val* obj, const char* key, double out[kStiBands]) {
    yyjson_mut_val* a = jget(obj, key);
    if (a == nullptr || !yyjson_mut_is_arr(a) || yyjson_mut_arr_size(a) != kStiBands) return false;
    for (int k = 0; k < kStiBands; ++k) {
        yyjson_mut_val* v = yyjson_mut_arr_get(a, static_cast<size_t>(k));
        if (v == nullptr || !yyjson_mut_is_num(v)) return false;
        out[k] = yyjson_mut_get_num(v);
        if (!std::isfinite(out[k])) return false;
    }
    return true;
}

// Stored to 0.01 dB, a design choice of the store's precision.
void set_seven(yyjson_mut_val* obj, const char* key, const double v[kStiBands]) {
    yyjson_mut_val* a = yyjson_mut_arr(G->store.doc);
    for (int k = 0; k < kStiBands; ++k)
        yyjson_mut_arr_append(a, yyjson_mut_real(G->store.doc, std::round(v[k] * 100.0) / 100.0));
    jset_val(G->store.doc, obj, key, a);
}

// The FRA page's response input (fra_settings.response).
int response_input() {
    yyjson_mut_val* f = jget(G->store.root, "fra_settings");
    return f != nullptr ? static_cast<int>(jint(f, "response", 0)) : 0;
}

void stop_job() {
    if (g_reader_on) reader_free(&g_reader);
    g_reader_on = false;
    g_file.close();
    g_job = JOB_NONE;
    g_job_stream = nullptr;
}

// A list of seven numbers or nulls from a page, each from -50 to 150 dB; false with the reason.
// (The range is a design choice of the interface, interfaces.md, Section 13.6: wide enough for levels in dB re full
// scale, which are negative, and for any sound pressure level met in a room.)
bool page_seven(yyjson_val* a, yyjson_mut_val* into, const char* key, std::string* why) {
    if (a == nullptr || !yyjson_is_arr(a) || yyjson_arr_size(a) != kStiBands) {
        *why = std::string(key) + " refused: seven levels, 125 Hz to 8 kHz";
        return false;
    }
    yyjson_mut_val* out = yyjson_mut_arr(G->store.doc);
    for (int k = 0; k < kStiBands; ++k) {
        yyjson_val* v = yyjson_arr_get(a, static_cast<size_t>(k));
        if (v != nullptr && yyjson_is_num(v)) {
            const double x = yyjson_get_num(v);
            if (!(x >= -50.0 && x <= 150.0)) {
                *why = std::string(key) + " refused: each level from -50 to 150 dB";
                return false;
            }
            yyjson_mut_arr_append(out, yyjson_mut_real(G->store.doc, x));
        } else {
            yyjson_mut_arr_append(out, yyjson_mut_null(G->store.doc));
        }
    }
    jset_val(G->store.doc, into, key, out);
    return true;
}

void apply_settings(const Msg* m) {
    std::string why;
    if (yyjson_val* sp = mget(m, "speech"); sp != nullptr && yyjson_is_obj(sp)) {
        yyjson_mut_val* s = part("speech");
        if (yyjson_val* src = yyjson_obj_get(sp, "source"); src != nullptr && yyjson_is_str(src)) {
            const std::string v = yyjson_get_str(src);
            if (v == "measured" || v == "typed" || v == "curve") jset_str(G->store.doc, s, "source", v);
            else why = "speech source refused: measured, typed or curve";
        }
        // The curve's A-weighted speech level: 20 to 120 dB(A), a design choice of the interface (interfaces.md,
        // Section 13.6) that brackets A-21's normal (60 dB(A)) and raised (66 dB(A)) efforts widely.
        if (yyjson_val* dba = yyjson_obj_get(sp, "dba"); dba != nullptr && yyjson_is_num(dba)) {
            const double x = yyjson_get_num(dba);
            if (x >= 20.0 && x <= 120.0) jset_num(G->store.doc, s, "dba", x);
            else why = "speech level refused: 20 to 120 dB(A)";
        }
        if (yyjson_val* t = yyjson_obj_get(sp, "typed_db"); t != nullptr) page_seven(t, s, "typed_db", &why);
    }
    if (yyjson_val* np = mget(m, "noise"); np != nullptr && yyjson_is_obj(np)) {
        yyjson_mut_val* s = part("noise");
        if (yyjson_val* src = yyjson_obj_get(np, "source"); src != nullptr && yyjson_is_str(src)) {
            const std::string v = yyjson_get_str(src);
            if (v == "measured" || v == "typed" || v == "file" || v == "none") jset_str(G->store.doc, s, "source", v);
            else why = "noise source refused: measured, typed, file or none";
        }
        if (yyjson_val* t = yyjson_obj_get(np, "typed_db"); t != nullptr) page_seven(t, s, "typed_db", &why);
        if (yyjson_val* f = yyjson_obj_get(np, "file"); f != nullptr && yyjson_is_str(f)) {
            const std::string name = yyjson_get_str(f);
            if (name != jstr(s, "file", "")) {  // another file: its levels are those of the old one no more
                jset_str(G->store.doc, s, "file", name);
                jset_null(G->store.doc, s, "file_dbfs");
            }
        }
        if (yyjson_val* fc = yyjson_obj_get(np, "file_channel"); fc != nullptr && yyjson_is_str(fc)) {
            int c = 0;
            if (stream_channel_parse(yyjson_get_str(fc), &c)) {
                if (jstr(s, "file_channel", "1") != yyjson_get_str(fc)) jset_null(G->store.doc, s, "file_dbfs");
                jset_str(G->store.doc, s, "file_channel", yyjson_get_str(fc));
            } else {
                why = "file channel refused: 1, 2, ... or mix";
            }
        }
    }
    // The measuring time, 1 to 600 s (10 s by default, below): design choices of the interface (interfaces.md,
    // Section 13.6; framework_plan.md, Section 106.10). A fluctuating noise needs the longer times (Section 106.3).
    if (yyjson_val* ms = mget(m, "measure_s"); ms != nullptr && yyjson_is_num(ms)) {
        const double x = yyjson_get_num(ms);
        if (x >= 1.0 && x <= 600.0) jset_num(G->store.doc, settings(), "measure_s", x);
        else why = "measuring time refused: 1 to 600 s";
    }
    g_message = why;
}

void start_live(Job job) {
    // Only a run that goes on refuses: a run that ended keeps its phase (complete, cancelled or failed), which once
    // refused here too, after any sweep and while nothing ran.
    if (fra_running()) {
        g_message = "An FRA run is going: measure the levels before or after it.";
        return;
    }
    if (G->stream == nullptr) {
        g_message = "No input stream: open the audio interface first.";
        return;
    }
    const int ch = response_input();
    if (ch < 0 || static_cast<uint32_t>(ch) >= G->stream->channels) {
        g_message = "The FRA page's response input is not among the input's channels.";
        return;
    }
    g_reader_on = reader_init(&g_reader, &G->stream->v, G->stream->rate);
    if (!g_reader_on) {
        g_message = "No memory for the measurement.";
        return;
    }
    const double fs = static_cast<double>(G->stream->rate);
    sti_meter_init(&g_meter, fs, kSkipS * fs);
    if (g_meter.sos.empty()) {
        stop_job();
        g_message = "The sample rate is too low for the 8 kHz octave.";
        return;
    }
    g_job = job;
    g_job_page = gw_origin();
    g_job_stream = G->stream;
    g_job_channel = ch;
    g_job_channels = G->stream->channels;
    g_job_frames = 0.0;
    // The frames to read: the settling time, filtered but not counted, plus the measuring time (10 s when unset,
    // the default of interfaces.md, Section 13.6).
    g_job_total = (kSkipS + jnum(settings(), "measure_s", 10.0)) * fs;
    g_message = "";
}

void start_file() {
    yyjson_mut_val* s = part("noise");
    const std::string name = jstr(s, "file", "");
    if (name.empty()) {
        g_message = "No file chosen: give a WAV or a recording of the data folder.";
        return;
    }
    const std::string path = rec_data_file(record_folder(), name);
    if (path.empty() || !path_is_file(path)) {
        g_message = name + " is not in the data folder.";
        return;
    }
    StreamFileInfo info;
    if (!stream_probe(path, &info)) {
        g_message = name + ": " + (info.error.empty() ? std::string("not a WAV file or a recording") : info.error);
        return;
    }
    int ch = 0;
    if (!stream_channel_parse(jstr(s, "file_channel", "1"), &ch) || ch >= static_cast<int>(info.channels)) {
        g_message = name + " has no channel " + jstr(s, "file_channel", "1") + ".";
        return;
    }
    std::string err;
    if (!g_file.open(info, &err)) {
        g_message = name + ": " + err;
        return;
    }
    sti_meter_init(&g_meter, info.sample_rate, kSkipS * info.sample_rate);
    if (g_meter.sos.empty()) {
        stop_job();
        g_message = name + ": its sample rate is too low for the 8 kHz octave.";
        return;
    }
    g_job = JOB_FILE;
    g_job_page = gw_origin();
    g_file_pos = 0;
    g_file_channel = ch;
    g_job_channels = info.channels;
    g_job_frames = 0.0;
    g_job_total = static_cast<double>(info.frames);
    g_message = "";
}

void finish() {
    double lv[kStiBands];
    const Job job = g_job;
    const int channel = g_job_channel;
    const bool ok = sti_meter_levels(g_meter, lv);
    stop_job();
    if (!ok) {
        g_message = "Too little was measured to give a level.";
        return;
    }
    yyjson_mut_val* s = part(job == JOB_SPEECH ? "speech" : "noise");
    set_seven(s, job == JOB_FILE ? "file_dbfs" : "measured_dbfs", lv);
    if (job != JOB_FILE) {
        jset_int(G->store.doc, s, "measured_channel", channel);
        jset_num(G->store.doc, s, "measured_at", csv_time_now());
    }
    g_message = std::string(job == JOB_SPEECH ? "Speech" : job == JOB_NOISE ? "Noise" : "File's noise") + " measured.";
}

}  // namespace

// ---- the octave meter (sti_levels.h) --------------------------------------------------------------------------------

// The seven octaves of sti.cpp (base-10 midbands f_m = 1000 x 10^(0.3 (k - 3)), edges f_m 10^(+-0.15), IEC 61260-1
// as python-acoustics implements it; see sti_mtf in sti.cpp) through the same 8th-order band-passes, run forward with
// a state per octave (zi: two values per second-order section, the direct form II transposed state of sosfilt) so that
// successive blocks of samples filter as one record. A rate whose half lies below the 8 kHz octave's upper edge
// (11 220 Hz) cannot carry that octave, and the meter is left empty (sos cleared), which the callers report.
void sti_meter_init(StiBandMeter* b, double fs, double skip_frames) {
    *b = StiBandMeter{};
    b->fs = fs;
    b->skip = skip_frames;
    for (int k = 0; k < kStiBands; ++k) {
        const double fm = 1000.0 * std::pow(10.0, 0.3 * (k - 3));
        const double f2 = fm * std::pow(10.0, 0.15);
        if (f2 >= 0.5 * fs) {
            b->sos.clear();
            b->zi.clear();
            return;
        }
        b->sos.push_back(sti_octave_sos(fm * std::pow(10.0, -0.15), f2, fs));
        b->zi.push_back(std::vector<double>(2 * b->sos.back().size(), 0.0));
    }
}

void sti_meter_add(StiBandMeter* b, const float* x, size_t n, size_t stride) {
    if (b->sos.empty() || n == 0) return;
    std::vector<double> in(n), out(n);
    for (size_t i = 0; i < n; ++i) in[i] = x[i * stride];
    const double first = b->count;  // frames seen before these
    for (int k = 0; k < kStiBands; ++k) {
        sosfilt(b->sos[k], in.data(), n, out.data(), b->zi[k].data());
        for (size_t i = 0; i < n; ++i)
            if (first + static_cast<double>(i) >= b->skip) b->sum[k] += out[i] * out[i];
    }
    b->count += static_cast<double>(n);
}

// The mean square of each octave over the frames counted, as a level re a full-scale sine, 10 log10(2 ms) (see
// sti_levels.h). At least 0.1 s must have been counted, a design choice that keeps a level from a handful of
// samples out; an octave with no energy at all reads -300 dB, a design choice standing for minus infinity in a field
// that must hold a finite number.
bool sti_meter_levels(const StiBandMeter& b, double out_db[kStiBands]) {
    const double counted = b.count - b.skip;
    if (b.sos.empty() || counted < 0.1 * b.fs) return false;
    for (int k = 0; k < kStiBands; ++k) {
        const double ms = b.sum[k] / counted;
        out_db[k] = ms > 0.0 ? 10.0 * std::log10(2.0 * ms) : -300.0;
    }
    return true;
}

// ---- the module -----------------------------------------------------------------------------------------------------

void sti_levels_init() {
    stop_job();
    g_message.clear();
    store_default("sti", "sti");
}

const std::string& sti_levels_message() { return g_message.text; }

bool sti_levels_run_going(int page) { return g_job != JOB_NONE && page > 0 && g_job_page == page; }

bool sti_levels_handle(const char* kind, const Msg* m) {
    if (std::strcmp(kind, "sti") != 0) return false;
    const std::string action = mstr(m, "action", "settings");
    if (action == "settings") {
        apply_settings(m);
    } else if (action == "measure") {
        const std::string what = mstr(m, "what", "");
        if (g_job != JOB_NONE) g_message = "A measurement is under way: cancel it first.";
        else if (what == "noise") start_live(JOB_NOISE);
        else if (what == "speech") start_live(JOB_SPEECH);
        else if (what == "file") start_file();
        else g_message = "measure refused: noise, speech or file";
    } else if (action == "cancel") {
        if (g_job != JOB_NONE) g_message = "Measurement stopped; the levels before it stay.";
        stop_job();
    } else if (action == "clear") {
        const std::string what = mstr(m, "what", "");
        if (what == "speech" || what == "noise") {
            yyjson_mut_val* s = part(what.c_str());
            jset_null(G->store.doc, s, "measured_dbfs");
            jset_null(G->store.doc, s, "measured_at");
            if (what == "noise") jset_null(G->store.doc, s, "file_dbfs");
            g_message = "";
        } else {
            g_message = "clear refused: speech or noise";
        }
    } else {
        g_message = "sti: unknown action " + action;
    }
    G->state_dirty = true;
    fra_sti_refresh();
    return true;
}

void sti_levels_tick(double t) {
    if (g_job == JOB_NONE) return;
    const GwOrigin origin(g_job_page);  // the measurement's end answers the page that started it (reply.h)
    if (g_job == JOB_FILE) {
        // about a second of the file a pass, so that a long file does not hold the gateway
        // (fs frames, at least one; the second is a design choice, framework_plan.md, Section 106.10)
        std::vector<float> buf;
        const uint64_t want = static_cast<uint64_t>(std::max(1.0, g_meter.fs));
        const uint64_t got = g_file.read(g_file_pos, want, &buf);
        if (got > 0) {
            const uint32_t c = g_job_channels;
            if (g_file_channel >= 0) {
                sti_meter_add(&g_meter, buf.data() + g_file_channel, static_cast<size_t>(got), c);
            } else {
                // "mix": the mean of the channels' samples, frame by frame (interfaces.md, Section 13.6,
                // file_channel "mix").
                std::vector<float> mix(static_cast<size_t>(got));
                for (uint64_t i = 0; i < got; ++i) {
                    double s = 0.0;
                    for (uint32_t j = 0; j < c; ++j) s += buf[static_cast<size_t>(i * c + j)];
                    mix[static_cast<size_t>(i)] = static_cast<float>(s / c);
                }
                sti_meter_add(&g_meter, mix.data(), mix.size(), 1);
            }
            g_file_pos += got;
            g_job_frames += static_cast<double>(got);
        }
        if (got < want || g_job_frames >= g_job_total) {
            finish();
            G->state_dirty = true;
            fra_sti_refresh();
            return;
        }
    } else {
        if (G->stream != g_job_stream) {
            stop_job();
            g_message = "The input stream changed: measure again.";
            G->state_dirty = true;
            return;
        }
        // Up to four polls of the reader a tick, each up to its buffer (reader_poll), stopping at the first that does
        // not fill it: a design choice that lets the meter catch up after a slow tick without holding the gateway.
        for (int i = 0; i < 4; ++i) {  // catch up if more than a second is waiting
            ReadResult r = reader_poll(&g_reader);
            for (uint32_t p = 0; p < r.n_pieces; ++p) {  // a gap's frames are zeros the ring filled in: left out
                const DataPiece& pc = r.pieces[p];
                const float* x = g_reader.buf + (pc.first_index - r.first_index) * g_job_channels + g_job_channel;
                sti_meter_add(&g_meter, x, static_cast<size_t>(pc.frames), g_job_channels);
                g_job_frames += static_cast<double>(pc.frames);
            }
            if (r.frames < g_reader.buf_frames) break;
        }
        if (g_job_frames >= g_job_total) {
            finish();
            G->state_dirty = true;
            fra_sti_refresh();
            return;
        }
    }
    if (t >= g_next_dirty) {  // the progress four times a second
        // (every 0.25 s, a design choice of how often the page's progress moves)
        g_next_dirty = t + 0.25;
        G->state_dirty = true;
    }
}

void sti_levels_stream_closed() {
    if (g_job == JOB_NOISE || g_job == JOB_SPEECH) {
        const GwOrigin origin(g_job_page);
        stop_job();
        g_message = "The input stream closed: measure again.";
        G->state_dirty = true;
    }
}

void sti_levels_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    yyjson_mut_val* o = jcopy(d, settings());
    yyjson_mut_val* st = yyjson_mut_obj(d);
    jset_str(d, st, "measuring", job_name(g_job));
    jset_num(d, st, "done_s", g_meter.fs > 0.0 && g_job != JOB_NONE ? g_job_frames / g_meter.fs : 0.0);
    jset_num(d, st, "total_s", g_meter.fs > 0.0 && g_job != JOB_NONE ? g_job_total / g_meter.fs : 0.0);
    jset_reply(d, st, "message", g_message, "sti.status.message");
    double lfs = 0.0;
    const int input = response_input();
    jset_int(d, st, "input", input);
    jset_num_or_null(d, st, "input_fs_spl", cal_fs_spl(input, &lfs) ? lfs : kNaN);
    jset_val(d, o, "status", st);
    jset_val(d, m, "sti", o);
}

bool sti_levels_current(int input, StiLevels* lv, std::string* speech_source, std::string* noise_source,
                        std::string* note) {
    *lv = StiLevels{};
    note->clear();
    const auto add = [&](const std::string& s) { *note = note->empty() ? s : *note + "; " + s; };
    yyjson_mut_val* sp = part("speech");
    yyjson_mut_val* np = part("noise");
    *speech_source = jstr(sp, "source", "curve");
    *noise_source = jstr(np, "source", "none");
    double ls[kStiBands], ln[kStiBands];
    bool speech_abs = false, noise_abs = false, speech_measured = false, has_speech = false, has_noise = false;
    // the speech
    // "curve": Table A.4's male spectrum (kStiSpeechDb, octave levels relative to the A-weighted level) shifted to
    // the typed A-weighted level, whose A-weighted sum is then that level (sti.cpp, at the constants). The default
    // 60 dB(A) is A-21's normal vocal effort (Step 1: 60 dB(A) at 1 m, 66 dB(A) raised) and MATLAB's default speech
    // level (speechTransmissionIndex.m, line 83: 60 + Table A.4). Levels in dB SPL, so `absolute`.
    if (*speech_source == "curve") {
        const double dba = jnum(sp, "dba", 60.0);
        for (int k = 0; k < kStiBands; ++k) ls[k] = dba + kStiSpeechDb[k];
        has_speech = speech_abs = true;
    } else if (*speech_source == "typed") {
        has_speech = speech_abs = seven(sp, "typed_db", ls);
        if (!has_speech) add("type the seven speech levels");
    } else {
        double raw[kStiBands];
        // A measured level is in dB re a full-scale sine; adding the measuring channel's L_FS (cal_fs_spl, the dB SPL
        // of a full-scale sine, framework_plan.md, Eq. 79) turns it into dB SPL, and without that calibration it
        // stays relative (speech_abs false).
        if (seven(sp, "measured_dbfs", raw)) {
            double lfs = 0.0;
            speech_abs = cal_fs_spl(static_cast<int>(jint(sp, "measured_channel", input)), &lfs);
            for (int k = 0; k < kStiBands; ++k) ls[k] = raw[k] + (speech_abs ? lfs : 0.0);
            has_speech = speech_measured = true;
        } else {
            add("measure the speech, with the test noise playing, first");
        }
    }
    // the noise
    if (*noise_source == "typed") {
        has_noise = noise_abs = seven(np, "typed_db", ln);
        if (!has_noise) add("type the seven noise levels");
    } else if (*noise_source == "measured" || *noise_source == "file") {
        double raw[kStiBands];
        const bool file = *noise_source == "file";
        if (seven(np, file ? "file_dbfs" : "measured_dbfs", raw)) {
            double lfs = 0.0;
            const int ch = file ? input : static_cast<int>(jint(np, "measured_channel", input));
            noise_abs = cal_fs_spl(ch, &lfs);
            for (int k = 0; k < kStiBands; ++k) ln[k] = raw[k] + (noise_abs ? lfs : 0.0);
            has_noise = true;
            if (file) add("the file's levels taken through input " + std::to_string(input + 1) + "'s calibration");
        } else {
            add(file ? "analyse the noise file first" : "measure the noise, with the system silent, first");
        }
    }
    if (!has_speech) return false;
    if (has_noise && speech_abs != noise_abs) {
        add("the speech and the noise are in different units (dB SPL and dB re full scale): calibrate the input in "
            "sound pressure, or give both alike");
        return false;
    }
    // Eq. 434's first part (A-21, Step 4): the speech measured with the test noise playing holds the background noise
    // too, L_k = 10 log10(I_S + I_N), so the speech alone is L_S = 10 log10(10^(L_k/10) - 10^(L_N/10)), power from
    // power; A-21's 125 Hz octave, L_k = 50 dB and L_N = 48 dB, gives 45.671 dB. Only when both were measured through
    // the same chain is the noise known to be the one inside the speech measurement.
    // The refusal below 0.1 dB is a design choice (framework_plan.md, Section 106.10): the subtraction is
    // ill-conditioned there, since dL_S/dL_k = I_k / (I_k - I_N) = 1 / (1 - 10^(-(L_k - L_N)/10)), which at a
    // difference of 0.1 dB is 1 / (1 - 0.97724) = 43.9, so a 0.1 dB error in either reading moves L_S by about 4 dB.
    if (speech_measured && has_noise && *noise_source == "measured") {
        for (int k = 0; k < kStiBands; ++k) {  // Eq. 434: the speech alone from the speech with the noise
            if (ls[k] - ln[k] < 0.1) {
                add(std::string("the speech measured is not above the noise in the ") + kBandNames[k] + " octave");
                return false;
            }
            ls[k] = 10.0 * std::log10(std::pow(10.0, ls[k] / 10.0) - std::pow(10.0, ln[k] / 10.0));
        }
    } else if (speech_measured) {
        add("the speech measured includes the noise present then, taken as the speech alone");
    }
    lv->has_speech = true;
    for (int k = 0; k < kStiBands; ++k) lv->speech_db[k] = ls[k];
    lv->has_noise = has_noise;
    for (int k = 0; has_noise && k < kStiBands; ++k) lv->noise_db[k] = ln[k];
    lv->absolute = speech_abs;
    if (!speech_abs)
        add("levels in dB re full scale (input " + std::to_string(input + 1) +
            " has no sound pressure calibration): masking and the reception threshold left out");
    return true;
}
