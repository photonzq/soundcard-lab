// The gateway's side of the Files page (interfaces.md, Section 8.2): a port of frontend/scm_client/filesweb.py. The
// measurement results as traces, CSV downloads of each, snapshots and their history, the snapshots of the data folder
// (listing, downloads, zips, deletions) and the lock-in history; the recordings' part is record_web.cpp, which also
// keeps the data folder's reply line (files.folder_message), apart from the Snapshots panel's (files.message).
//
// It reads the gateway's own results (the engine's scope and spectrum, the readout's measurements, the Generator page's
// preview, the frequency response, the lock-in's snapshot, the meters, the impedance page's sweep) through the parts'
// accessors. The data folder is the recorder's folder.
#include "files.h"

#include <algorithm>
#include <cctype>
#include <chrono>
#include <cmath>
#include <cstring>
#include <ctime>
#include <filesystem>
#include <set>
#include <string_view>

#include "calexport.h"
#include "calibration.h"
#include "civetweb.h"
#include "csv_time.h"
#include "fra.h"
#include "gw.h"
#include "impedance.h"
#include "impedance_calc.h"  // pyfmt
#include "lockin.h"
#include "lockin_disk.h"
#include "main_page.h"
#include "correlation.h"  // kCorrOutput: the correlation page's signals (framework_plan.md, Section 145)
#include "measure.h"
#include "preset.h"
#include "meters.h"
#include "meters_log.h"
#include "modules.h"
#include "preview.h"
#include "record_files.h"
#include "record_web.h"
#include "record_zip.h"

namespace {

// The traces of the Files page (filesweb.py, TRACES), in the order a snapshot takes them.
const char* const kTraceKeys[] = {"scope",       "spectrum",  "correlation", "measurements",  "out_scope", "out_spectrum",
                                  "fra",         "fra_impulse", "fra_gated", "lockin",        "lockin_stream", "meters",
                                  "impedance"};
// The engine's window codes as the spectrum's info names them (processing.cpp, kWindowNames; filesweb.py's
// WINDOW_NAMES before it).
const char* const kWindowCodeNames[] = {"rect",            "hann",   "blackmanharris", "flattop",
                                        "blackmanharris7", "hft90d", "hft116d",        "hft144d",
                                        "albrecht7"};
constexpr unsigned kWindowCodeCount = sizeof(kWindowCodeNames) / sizeof(kWindowCodeNames[0]);

SnapshotHistory g_history;
StreamHistory make_lockin_history() {
    StreamHistory h;
    stream_history_init(&h, kLockinHistorySeconds, kLockinHistoryChannels, kLockinHistoryMaxFrames);
    return h;
}

// Made at start-up, so that the lock-in's state has the history's fields also before files_init.
StreamHistory g_lockin_history = make_lockin_history();
// the history behind the Lock-in page's Save CSV, on disk (lockin_disk.h; plan Section 54); the memory ring above
// keeps the last 10 minutes for the snapshots and for a data folder that cannot be written
LockinDisk g_lockin_disk;
// The Unix time of the lock-in history's time zero, capture index 0 (interfaces.md, Section 37): from the capture
// stream's newest time-stamped block record at each addition, NaN while unknown (an empty history, no time stamps, or
// a time axis of lock-in frames over the output rate). The history clears itself when a new stream starts again from
// a lower index, so the newest estimate belongs to the history's stream.
double g_lockin_t0 = std::nan("");
GwReply g_message;  // the Snapshots panel's reply to a page's last request, tagged with its page (reply.h)
std::string g_level = "ok";
double (*g_clock)() = nullptr;
FilesCheckTexts g_check = {nullptr, nullptr, nullptr, nullptr};

std::string folder() { return record_folder(); }

double now_seconds() {
    if (g_clock != nullptr) return g_clock();
    return std::chrono::duration<double>(std::chrono::system_clock::now().time_since_epoch()).count();
}

// _say: the Snapshots panel's reply (files.message: a snapshot taken, saved or discarded) and the answer of
// POST /api/snapshot. The data folder's deletions answer on a line of their own (record_web_folder_say; ui_audit.md,
// FIL-10).
void say(const std::string& text, const char* level = "ok") {
    g_message = text;
    g_level = level;
}

// ---- JSON helpers ------------------------------------------------------------------------------------------------------

std::shared_ptr<yyjson_mut_doc> parse_mut(const std::string& text) {
    yyjson_doc* d = yyjson_read(text.data(), text.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
    if (d == nullptr) return nullptr;
    yyjson_mut_doc* m = yyjson_doc_mut_copy(d, nullptr);
    yyjson_doc_free(d);
    if (m == nullptr) return nullptr;
    return std::shared_ptr<yyjson_mut_doc>(m, yyjson_mut_doc_free);
}

yyjson_mut_val* get(yyjson_mut_val* obj, const char* key) {
    return obj != nullptr && yyjson_mut_is_obj(obj) ? yyjson_mut_obj_get(obj, key) : nullptr;
}

// str() of a JSON value: None, True, 12, 12.0, text.
std::string str_of(yyjson_mut_val* v) {
    if (v == nullptr || yyjson_mut_is_null(v)) return "None";
    if (yyjson_mut_is_bool(v)) return yyjson_mut_get_bool(v) ? "True" : "False";
    if (yyjson_mut_is_uint(v)) return std::to_string(yyjson_mut_get_uint(v));
    if (yyjson_mut_is_sint(v)) return std::to_string(yyjson_mut_get_sint(v));
    if (yyjson_mut_is_real(v)) return repr_float(yyjson_mut_get_real(v));
    if (yyjson_mut_is_str(v)) return std::string(yyjson_mut_get_str(v), yyjson_mut_get_len(v));
    return py_repr(v);
}

// The truth of a JSON value, as Python's bool() of it.
bool truthy(yyjson_mut_val* v) {
    if (v == nullptr || yyjson_mut_is_null(v)) return false;
    if (yyjson_mut_is_bool(v)) return yyjson_mut_get_bool(v);
    if (yyjson_mut_is_num(v)) return yyjson_mut_get_num(v) != 0.0;
    if (yyjson_mut_is_str(v)) return yyjson_mut_get_len(v) > 0;
    if (yyjson_mut_is_arr(v)) return yyjson_mut_arr_size(v) > 0;
    return yyjson_mut_obj_size(v) > 0;
}

void put(Trace* t, const char* key, yyjson_mut_val* v) {
    yyjson_mut_obj_put(t->info, yyjson_mut_strcpy(t->doc.get(), key), v);
}
void put_int(Trace* t, const char* key, int64_t v) { put(t, key, yyjson_mut_sint(t->doc.get(), v)); }
void put_uint(Trace* t, const char* key, uint64_t v) { put(t, key, yyjson_mut_uint(t->doc.get(), v)); }
void put_real(Trace* t, const char* key, double v) { put(t, key, yyjson_mut_real(t->doc.get(), v)); }
void put_str(Trace* t, const char* key, const std::string& v) {
    put(t, key, yyjson_mut_strncpy(t->doc.get(), v.data(), v.size()));
}
// The absolute time of a time series' zero, time_s = 0, as ISO local time and Unix seconds (interfaces.md, Section 37).
void put_time_zero(Trace* t, double unix_s) {
    if (!std::isfinite(unix_s)) return;
    put_str(t, "time_zero", csv_time_iso(unix_s));
    put_real(t, "time_zero_unix", csv_time_ms(unix_s));
}
// A stream's rate: an integer in Python (the stream header's sample_rate).
yyjson_mut_val* rate_val(yyjson_mut_doc* d, double rate) {
    return rate == std::floor(rate) && std::fabs(rate) < 9e15 ? yyjson_mut_sint(d, static_cast<int64_t>(rate))
                                                               : yyjson_mut_real(d, rate);
}

// dict(gw.xxx_cfg): a settings object of the store with its keys in the Python gateway's order (the store keeps the
// default state's sorted keys), then any key a part added since, without the field only the state message carries.
yyjson_mut_val* settings_copy(yyjson_mut_doc* d, const char* name, std::initializer_list<const char*> order,
                              const char* state_only) {
    yyjson_mut_val* src = store_obj(&G->store, name);
    yyjson_mut_val* out = yyjson_mut_obj(d);
    for (const char* k : order)
        if (yyjson_mut_val* v = yyjson_mut_obj_get(src, k)) yyjson_mut_obj_put(out, yyjson_mut_strcpy(d, k), jcopy(d, v));
    yyjson_mut_obj_iter it = yyjson_mut_obj_iter_with(src);
    yyjson_mut_val* k;
    while ((k = yyjson_mut_obj_iter_next(&it)) != nullptr) {
        const std::string key(yyjson_mut_get_str(k), yyjson_mut_get_len(k));
        if (key == state_only || yyjson_mut_obj_get(out, key.c_str()) != nullptr) continue;
        yyjson_mut_obj_put(out, yyjson_mut_strncpy(d, key.data(), key.size()), jcopy(d, yyjson_mut_obj_iter_get_val(k)));
    }
    return out;
}

yyjson_mut_val* scope_settings(yyjson_mut_doc* d) {
    return settings_copy(d, "scope", {"span", "mode", "level", "channel", "slope", "position", "holdoff", "type",
                                      "hysteresis", "low", "high", "window_when", "pulse_negative", "pulse_condition",
                                      "width_min", "width_max", "gen_tone", "gen_phase_deg", "delta", "pixels"},
                         "run_state");
}

yyjson_mut_val* spectrum_settings(yyjson_mut_doc* d) {
    return settings_copy(d, "spectrum", {"nfft", "window", "overlap", "average", "length_by", "count", "seconds",
                                         "cross", "pair", "invert", "hold", "triggered", "reject_overload",
                                         "vector"},
                       "");
}

yyjson_mut_val* preview_settings_copy(yyjson_mut_doc* d) {
    return settings_copy(d, "preview",
                         {"span", "trigger", "channel", "level", "gen_ref", "gen_number", "gen_part", "gen_phase_deg", "nfft",
                          "window", "average", "pixels"},
                         "open");
}

std::vector<std::string> chan_names(size_t n, const char* prefix) {
    std::vector<std::string> out;
    for (size_t c = 0; c < n; ++c) out.push_back(prefix + std::to_string(c + 1));
    return out;
}

// The results mapping has the slot, and is mapped (a stand-in of the checks may name slots without memory).
bool results_has(const char* slot) {
    return G->results != nullptr && G->results->m.base != nullptr && results_slot(G->results, slot) != nullptr;
}

// ---- the results as traces -----------------------------------------------------------------------------------------

bool trace_scope(Trace* t) {
    // the copies the trace CSVs read: the pages' while a page keeps them current or under Hold plots, else the
    // engine's newest (framework_plan.md, Section 135.3)
    const Result* r = main_files_scope_result();
    if (r == nullptr || G->stream == nullptr) return false;
    std::vector<float> x;
    StreamMap* stream = G->stream;
    // The plotted trace can be min/max pairs: the original samples of its range, refused if overwritten; while the
    // scope shows the triggered average, the average's full-rate frames (slot 9; plan Section 52).
    const Result* avg = main_files_scope_average_result();
    if (avg != nullptr && avg->h.channels == stream->channels) {
        const uint32_t ch = avg->h.channels, n = avg->h.points;
        x.resize(static_cast<size_t>(ch) * n);
        for (uint32_t c = 0; c < ch; ++c)
            for (uint32_t i = 0; i < n; ++i) x[static_cast<size_t>(i) * ch + c] = avg->f32()[static_cast<size_t>(c) * n + i];
    } else if (!stream_copy_range(stream, r->h.first_index, r->h.end_index, &x)) {
        return false;
    }
    const uint32_t ch = stream->channels;
    const double rate = stream->rate;
    *t = trace_new(TRACE_TIME);
    t->title = avg != nullptr ? "Scope: the triggered average of the input's records, time from the trigger"
                              : "Scope: the input's samples of the trace shown, time from the trigger";
    t->unit = "FS";
    t->x0 = r->h.x0;
    t->dx = 1.0 / rate;
    t->columns = chan_names(ch, "ch");
    const size_t n = ch ? x.size() / ch : 0;
    t->values.assign(ch, std::vector<double>(n));
    for (size_t i = 0; i < n; ++i)
        for (uint32_t c = 0; c < ch; ++c) t->values[c][i] = x[i * ch + c];
    put_str(t, "source", "engine");
    put_uint(t, "first_index", r->h.first_index);
    if (avg != nullptr) {  // how many records the average holds (Section 52)
        ScopeResultInfo si;
        std::memcpy(&si, avg->raw_header + 152, sizeof(si));
        put_uint(t, "average_records", si.records);
    }
    put(t, "triggered", yyjson_mut_bool(t->doc.get(), (r->h.flags & RESF_TRIGGERED) != 0));
    put(t, "sample_rate", rate_val(t->doc.get(), rate));
    put(t, "settings", scope_settings(t->doc.get()));
    // the absolute time of time_s = 0, the trigger (interfaces.md, Section 37): the sample at first_index lies at x0,
    // so time zero is the capture's time zero plus first_index / rate less x0; for the triggered average, that of
    // its newest record
    double capture_t0 = 0.0;
    if (csv_capture_time_zero(stream, &capture_t0))
        put_time_zero(t, capture_t0 + static_cast<double>(r->h.first_index) / rate - r->h.x0);
    return true;
}

}  // namespace

double spectrum_csv_value(double v, double shift, bool linear, bool signed_row) {
    if (signed_row) {
        const double x = v * std::pow(10.0, shift / 10.0);
        if (linear) return (x < 0.0 ? -1.0 : 1.0) * std::sqrt(std::fabs(x) / 2.0);
        return x > 1e-30 ? 10.0 * std::log10(x) : -300.0;
    }
    if (v <= -299.0) return linear ? 0.0 : v;
    const double level = v + shift;
    return linear ? std::pow(10.0, level / 20.0) / std::sqrt(2.0) : level;
}

namespace {

bool trace_spectrum(Trace* t, bool density, bool linear) {
    const Result* r = main_files_spectrum_result();
    if (r == nullptr) return false;
    const ResultBuffer& h = r->h;
    const bool cross = (h.flags & RESF_CROSS) != 0;
    const bool signed_cross = cross && h.cross_form == 5;  // the signed real part, linear (Section 96)
    // The density view (framework_plan.md, Section 60): each value less 10 log10 of the window's noise bandwidth in Hz
    // (ENBW in bins times the bin width), so that broadband noise reads in dBFS/sqrt(Hz), a full-scale sine's power in
    // 1 Hz as 0 dB, whatever the FFT length and window; the cross row the same; -300 stays.
    const double enbw_hz = h.enbw_bins * h.dx;
    density = density && enbw_hz > 0.0;
    const double shift = density ? -10.0 * std::log10(enbw_hz) : 0.0;
    *t = trace_new(TRACE_FREQUENCY);
    t->title = linear
                   ? (density ? "Spectrum: one-sided amplitude spectral density of the input in FS rms/sqrt(Hz) (the "
                                "rms amplitude in 1 Hz, a full-scale sine's rms being 1/sqrt(2) FS); a cross row holds "
                                "the cross-spectral density of the pair as the same kind of amplitude, signed for the "
                                "signed real part"
                              : "Spectrum: one-sided rms amplitude of the input per bin in FS rms (a full-scale sine "
                                "reads 1/sqrt(2) FS); a cross row holds the cross-spectrum of the pair as the same kind "
                                "of amplitude, signed for the signed real part")
               : density
                   ? "Spectrum: one-sided power spectral density of the input in dBFS/sqrt(Hz) (dB relative to a "
                     "full-scale sine's power in 1 Hz); a cross row holds the cross-spectral density of the pair; -300 "
                     "stands for a value that is not positive"
                   : "Spectrum: one-sided power of the input in dBFS (a full-scale sine reads 0 dBFS); a cross row holds "
                     "the cross-spectrum of the pair; -300 stands for a value that is not positive";
    t->unit = linear ? (density ? "FS rms/sqrt(Hz)" : "FS rms") : density ? "dBFS/sqrt(Hz)" : "dBFS";
    t->x0 = h.x0;
    t->dx = h.dx;
    const size_t n = h.points;
    const size_t have = r->values.size() / sizeof(float);
    const uint32_t rows = h.channels;
    t->values.assign(rows, std::vector<double>(n));
    for (uint32_t c = 0; c < rows; ++c) {
        const bool signed_row = signed_cross && c + 1 == rows;
        for (size_t i = 0; i < n && c * n + i < have; ++i)
            t->values[c][i] = spectrum_csv_value(r->f32()[c * n + i], shift, linear, signed_row);
    }
    const uint32_t plain = rows > (cross ? 1u : 0u) ? rows - (cross ? 1u : 0u) : 0u;
    t->columns = chan_names(plain, "ch");
    if (cross) t->columns.push_back("cross");
    // the cross row taken with the second input's sign reversed (plan Section 85.6); absent otherwise
    if (cross && (h.flags & RESF_CROSS_INVERTED)) put_str(t, "second_input", "inverted");
    if (signed_cross) put_str(t, "cross_form", "real_signed");
    if (linear) put_str(t, "level_axis", "linear");  // only on the linear axis, so that the dB files stay as they were
    put_str(t, "source", "engine");
    put_int(t, "nfft", h.nfft);
    put_str(t, "window", h.window < kWindowCodeCount ? kWindowCodeNames[h.window] : std::to_string(h.window));
    put_uint(t, "segments", h.segments);
    put_real(t, "enbw_bins", h.enbw_bins);
    put_real(t, "sample_rate", h.sample_rate);
    if (density) {  // only in the density view, so that the power view's file stays as it was
        put_str(t, "units", "density");
        put_real(t, "enbw_hz", enbw_hz);
    }
    put(t, "settings", spectrum_settings(t->doc.get()));
    return true;
}

// A correlation page's signal as the page names it: "in1", "out2" (framework_plan.md, Section 145).
std::string corr_signal_name(uint32_t id) {
    return id >= kCorrOutput ? "out" + std::to_string(id - kCorrOutput + 1) : "in" + std::to_string(id + 1);
}

// The correlation page's rows against lag (framework_plan.md, Section 145; interfaces.md, Section 41.6): a column for
// each entry running, "in1" for an autocorrelation, "in1-in2" for a pair ("_phat" for the phase transform, "_inv" with
// the second signal inverted); a positive lag means the entry's second signal is later. Each row's automatic peak, as
// the page shows it, in the header.
bool trace_correlation(Trace* t) {
    const Result* r = nullptr;
    if (!correlation_latest(&r)) return false;
    const ResultBuffer& h = r->h;
    CorrResultInfo info;
    std::memcpy(&info, r->raw_header + 152, sizeof(info));
    const size_t rows = info.rows, n = info.lags;
    const float* v = r->f32();
    if (rows == 0 || r->values.size() / sizeof(float) < rows * n + rows || h.sample_rate <= 0.0) return false;
    const uint32_t* desc = reinterpret_cast<const uint32_t*>(v + rows * n);
    *t = trace_new(TRACE_TIME);
    t->title = "Correlations against lag: an autocorrelation for each column named by one signal, the correlation "
               "coefficient for each named by two (the phase transform for those ending _phat); a positive lag means "
               "the second signal is later";
    t->unit = "";
    t->x0 = -static_cast<double>(info.center) / h.sample_rate;
    t->dx = 1.0 / h.sample_rate;
    t->values.assign(rows, std::vector<double>(n));
    yyjson_mut_doc* d = t->doc.get();
    yyjson_mut_val* peaks = yyjson_mut_arr(d);
    for (size_t i = 0; i < rows; ++i) {
        for (size_t k = 0; k < n; ++k) t->values[i][k] = v[i * n + k];
        const CorrEntry e = corr_entry_of(desc[i]);
        std::string name = corr_signal_name(e.a);
        if (e.a != e.b) name += "-" + corr_signal_name(e.b) + (e.phat ? "_phat" : "") + (e.invert ? "_inv" : "");
        t->columns.push_back(name);
        const MeasCorrelation p = correlation_row_peak(v + i * n, static_cast<uint32_t>(n), info.center,
                                                       h.sample_rate, h.nfft, info.estimator, e.a == e.b);
        yyjson_mut_val* o = yyjson_mut_obj(d);
        jset_str(d, o, "entry", name);
        jset_num_or_null(d, o, "lag_frames", p.valid ? p.lag_frames : std::nan(""));
        jset_num_or_null(d, o, "delay_s", p.valid ? p.delay_s : std::nan(""));
        jset_num_or_null(d, o, "peak", p.valid ? p.peak : std::nan(""));
        yyjson_mut_arr_append(peaks, o);
    }
    put_str(t, "source", "engine");
    put_str(t, "estimator", info.estimator == CORR_LINEAR ? "linear" : "circular");
    put_int(t, "nfft", h.nfft);
    put_uint(t, "segments", h.segments);
    put_real(t, "sample_rate", h.sample_rate);
    put_real(t, "lag_limit_s", corr_search_lag(h.nfft, static_cast<CorrEstimator>(info.estimator)) / h.sample_rate);
    if (std::isfinite(info.offset_frames)) put_real(t, "offset_frames", info.offset_frames);
    put(t, "peaks", peaks);
    put(t, "settings", jcopy(d, correlation_settings_value()));
    return true;
}

struct RowSpec {
    const char* key;
    const char* name;
    const char* unit;
};

const RowSpec kWaveformRows[] = {{"mean", "DC", "FS"}, {"rms", "RMS", "FS"}, {"rms_dbfs", "RMS", "dBFS"},
                                 {"ac_rms", "AC RMS", "FS"}, {"max", "maximum", "FS"}, {"min", "minimum", "FS"},
                                 {"pp", "peak to peak", "FS"}, {"crest", "crest factor", ""},
                                 {"freq_hz", "frequency", "Hz"}, {"low", "low level", "FS"},
                                 {"high", "high level", "FS"}, {"rise_s", "rise time, 10 to 90 %", "s"},
                                 {"fall_s", "fall time, 90 to 10 %", "s"}, {"overshoot_pct", "overshoot", "%"},
                                 {"width_s", "pulse width at 50 %", "s"}, {"duty_pct", "duty cycle", "%"}};
const RowSpec kSpectrumRows[] = {{"f1_hz", "fundamental", "Hz"}, {"level_dbfs", "fundamental level", "dBFS"},
                                 {"thd_pct", "THD", "%"}, {"thd_db", "THD", "dB"}, {"thdn_pct", "THD+N", "%"},
                                 {"thdn_db", "THD+N", "dB"}, {"sinad_db", "SINAD", "dB"}, {"snr_db", "SNR", "dB"},
                                 {"enob", "ENOB", "bits"}, {"noise_dbfs", "noise in band", "dBFS"},
                                 {"noise_density_db", "noise density", "dBFS/sqrt(Hz)"}};

std::string row_label(const RowSpec& r) {
    return r.unit != nullptr && r.unit[0] ? std::string(r.name) + " (" + r.unit + ")" : std::string(r.name);
}

bool trace_measurements(Trace* t) {
    const std::string text = g_check.readout != nullptr ? *g_check.readout : main_files_readout();
    auto doc = parse_mut(text);
    if (!doc) return false;
    yyjson_mut_val* meas = get(yyjson_mut_doc_get_root(doc.get()), "measurements");
    yyjson_mut_val* w = get(meas, "waveform");
    yyjson_mut_val* s = get(meas, "spectrum");
    const size_t nw = w && yyjson_mut_is_arr(w) ? yyjson_mut_arr_size(w) : 0;
    const size_t ns = s && yyjson_mut_is_arr(s) ? yyjson_mut_arr_size(s) : 0;
    const size_t n = std::max(nw, ns);
    if (n == 0) return false;
    *t = trace_new(TRACE_TABLE);
    t->title = "Measurements of the input (interfaces.md, Section 18)";
    t->unit = "";
    t->columns = {"quantity"};
    for (const auto& c : chan_names(n, "ch")) t->columns.push_back(c);
    for (const RowSpec& spec : kWaveformRows) {
        std::vector<Cell> row = {cell_text(row_label(spec))};
        for (size_t c = 0; c < n; ++c)
            row.push_back(c < nw ? cell_of_json(get(yyjson_mut_arr_get(w, c), spec.key)) : cell_null());
        t->rows.push_back(std::move(row));
    }
    for (const RowSpec& spec : kSpectrumRows) {
        std::vector<Cell> row = {cell_text(row_label(spec))};
        for (size_t c = 0; c < n; ++c) {
            yyjson_mut_val* e = c < ns ? yyjson_mut_arr_get(s, c) : nullptr;
            row.push_back(truthy(e) ? cell_of_json(get(e, spec.key)) : cell_null());
        }
        t->rows.push_back(std::move(row));
    }
    for (int k = 2; k <= 10; ++k) {
        std::vector<Cell> row = {cell_text("H" + std::to_string(k) + " (dBc)")};
        for (size_t c = 0; c < n; ++c) {
            yyjson_mut_val* e = c < ns ? yyjson_mut_arr_get(s, c) : nullptr;
            Cell v = cell_null();
            yyjson_mut_val* hs = truthy(e) ? get(e, "harmonics") : nullptr;
            if (hs != nullptr && yyjson_mut_is_arr(hs)) {
                yyjson_mut_arr_iter it = yyjson_mut_arr_iter_with(hs);
                yyjson_mut_val* h;
                while ((h = yyjson_mut_arr_iter_next(&it)) != nullptr) {
                    yyjson_mut_val* hn = get(h, "n");
                    if (hn != nullptr && yyjson_mut_is_num(hn) && yyjson_mut_get_num(hn) == k) {
                        v = cell_of_json(get(h, "dbc"));
                        break;
                    }
                }
            }
            row.push_back(v);
        }
        t->rows.push_back(std::move(row));
    }
    // the J-test reading's rows, while it is on (interfaces.md, Section 18.1): the tone, the summary jitter (the largest
    // lower bound) and the most jitter the lines allow, and each line's level
    bool any_jtest = false;
    for (size_t c = 0; c < ns; ++c) {
        yyjson_mut_val* e = yyjson_mut_arr_get(s, c);
        any_jtest = any_jtest || (truthy(e) && get(e, "jtest") != nullptr);
    }
    if (any_jtest) {
        auto jt = [&](size_t c) -> yyjson_mut_val* {
            yyjson_mut_val* e = c < ns ? yyjson_mut_arr_get(s, c) : nullptr;
            yyjson_mut_val* j = truthy(e) ? get(e, "jtest") : nullptr;
            return j != nullptr && yyjson_mut_is_obj(j) ? j : nullptr;
        };
        const RowSpec kJtestRows[] = {{"tone_hz", "J-test tone", "Hz"}, {"jitter_s", "J-test jitter, at least", "s"},
                                      {"bound_s", "J-test jitter, at most", "s"}};
        for (const RowSpec& spec : kJtestRows) {
            std::vector<Cell> row = {cell_text(row_label(spec))};
            for (size_t c = 0; c < n; ++c) row.push_back(jt(c) ? cell_of_json(get(jt(c), spec.key)) : cell_null());
            t->rows.push_back(std::move(row));
        }
        static const int kLines[16] = {1, 3, 35, 37, 39, 41, 43, 45, 47, 49, 51, 53, 55, 57, 59, 61};
        for (int i = 0; i < 16; ++i) {
            std::vector<Cell> row = {cell_text("J-test line k = " + std::to_string(kLines[i]) + " (dBc)")};
            for (size_t c = 0; c < n; ++c) {
                yyjson_mut_val* lines = jt(c) ? get(jt(c), "lines") : nullptr;
                yyjson_mut_val* ln = lines != nullptr && yyjson_mut_is_arr(lines) && yyjson_mut_arr_size(lines) > static_cast<size_t>(i)
                                         ? yyjson_mut_arr_get(lines, i)
                                         : nullptr;
                row.push_back(ln != nullptr ? cell_of_json(get(ln, "dbc")) : cell_null());
            }
            t->rows.push_back(std::move(row));
        }
    }
    put(t, "band", settings_copy(t->doc.get(), "measure", {"f_lo", "f_hi", "harmonics"}, ""));  // with the J-test's
    return true;
}

bool trace_out_scope(Trace* t) {
    const OutputMonitor* mon = preview_monitor();
    if (mon == nullptr || !mon->scope.has_last_raw || !mon->scope.has_last) return false;
    const uint32_t ch = mon->channels;
    const std::vector<float>& x = mon->scope.last_raw;
    *t = trace_new(TRACE_TIME);
    t->title = "Output: the samples given to the output device, time from the preview's trigger";
    t->unit = "FS";
    t->x0 = mon->scope.last.x0;
    t->dx = 1.0 / mon->rate;
    t->columns = chan_names(ch, "out");
    const size_t n = ch ? x.size() / ch : 0;
    t->values.assign(ch, std::vector<double>(n));
    for (size_t i = 0; i < n; ++i)
        for (uint32_t c = 0; c < ch; ++c) t->values[c][i] = x[i * ch + c];
    put(t, "sample_rate", rate_val(t->doc.get(), mon->rate));
    put(t, "settings", preview_settings_copy(t->doc.get()));
    return true;
}

bool trace_out_spectrum(Trace* t) {
    const OutputMonitor* mon = preview_monitor();
    if (mon == nullptr) return false;
    std::vector<float> db;
    uint32_t rows = 0;
    bool cross = false;
    if (!spectrum_dbfs(&mon->spectrum, &db, &rows, &cross)) return false;
    const Spectrum& s = mon->spectrum;
    *t = trace_new(TRACE_FREQUENCY);
    t->title = "Output spectrum in dBFS";
    t->unit = "dBFS";
    t->x0 = 0.0;
    t->dx = mon->rate / s.nfft;
    t->columns = chan_names(rows, "out");  // every row, a cross row too, as the Python service names them
    const size_t n = rows ? db.size() / rows : 0;
    t->values.assign(rows, std::vector<double>(n));
    for (uint32_t c = 0; c < rows; ++c)
        for (size_t i = 0; i < n; ++i) t->values[c][i] = db[c * n + i];
    put(t, "sample_rate", rate_val(t->doc.get(), mon->rate));
    put_int(t, "nfft", s.nfft);
    put_str(t, "window", s.window_kind >= 0 && s.window_kind < kProcWindows ? kWindowNames[s.window_kind] : "");
    put_int(t, "segments", s.segments);
    put(t, "settings", preview_settings_copy(t->doc.get()));
    return true;
}

// The rows of a result (rows x points, lists) as table rows (points x rows): list(zip(*rows)).
void transpose_rows(yyjson_mut_val* rows, yyjson_mut_val* extra, Trace* t) {
    std::vector<yyjson_mut_val*> lists;
    if (rows != nullptr && yyjson_mut_is_arr(rows)) {
        yyjson_mut_arr_iter it = yyjson_mut_arr_iter_with(rows);
        yyjson_mut_val* r;
        while ((r = yyjson_mut_arr_iter_next(&it)) != nullptr) lists.push_back(r);
    }
    if (extra != nullptr) lists.push_back(extra);
    if (lists.empty()) return;
    size_t n = SIZE_MAX;
    for (yyjson_mut_val* l : lists) n = std::min(n, yyjson_mut_is_arr(l) ? yyjson_mut_arr_size(l) : size_t{0});
    for (size_t i = 0; i < n; ++i) {
        std::vector<Cell> row;
        for (yyjson_mut_val* l : lists) row.push_back(cell_of_json(yyjson_mut_arr_get(l, i)));
        t->rows.push_back(std::move(row));
    }
}

// The info of a result: its fields but the ones named, in its order.
void copy_info(Trace* t, yyjson_mut_val* r, std::initializer_list<const char*> skip) {
    yyjson_mut_obj_iter it = yyjson_mut_obj_iter_with(r);
    yyjson_mut_val* k;
    while ((k = yyjson_mut_obj_iter_next(&it)) != nullptr) {
        const std::string key(yyjson_mut_get_str(k), yyjson_mut_get_len(k));
        bool skipped = false;
        for (const char* s : skip) skipped = skipped || key == s;
        if (!skipped)
            yyjson_mut_obj_put(t->info, yyjson_mut_strncpy(t->doc.get(), key.data(), key.size()),
                               yyjson_mut_val_mut_copy(t->doc.get(), yyjson_mut_obj_iter_get_val(k)));
    }
}

// The stepped-sine result's columns (engine/src/results_layout.h, kFraRows), named as the FRA page's Export CSV names
// them: H1 and H2 with a reference input, the gain relative to 1 kHz when normalized (the phase as measured, plan
// Section 115), the plain gain otherwise; the harmonics are hd2 to hd4, so that "h2" means only the H2 estimator; then
// the drive each point was measured at and the automatic level's mark (plan Section 143.7: 0 in the band, 1 at a
// ceiling, 2 at a turn of direction, 3 at the count of tries, 4 left out as still overflowing; empty without it); and
// since results layout version 17 H_r's gain and phase with a reference input, the ratio of the two inputs'
// whole-window fits (plan Section 175.7), the names the user chose, unused without one.
std::vector<std::string> fra_columns(bool dual, bool normalized) {
    std::vector<std::string> head;
    if (dual) head = {"frequency_hz", "h1_db", "h1_phase_deg", "h2_db", "h2_phase_deg", "coherence"};
    else if (normalized)
        head = {"frequency_hz", "relative_gain_db", "phase_deg", "unused_db", "unused_deg", "unused"};
    else head = {"frequency_hz", "gain_db", "phase_deg", "unused_db", "unused_deg", "unused"};
    for (const char* c : {"thd_dbc", "hd2_dbc", "hd3_dbc", "hd4_dbc", "snr_db", "drive_dbfs", "auto_level_mark"})
        head.push_back(c);
    if (dual) head.insert(head.end(), {"hr_db", "hr_phase_deg"});
    else head.insert(head.end(), {"unused_hr_db", "unused_hr_phase_deg"});
    return head;
}

// The newest stepped-sine result (gateway.py, self.fra_result), "" if none.
const std::string& fra_text() {
    return g_check.fra_result != nullptr && !g_check.fra_result->empty() ? *g_check.fra_result : fra_result_json();
}

bool trace_fra(Trace* t) {
    const std::string text = fra_text();
    if (text.empty()) return false;
    auto doc = parse_mut(text);
    yyjson_mut_val* r = doc ? yyjson_mut_doc_get_root(doc.get()) : nullptr;
    if (r == nullptr || !yyjson_mut_is_obj(r)) return false;
    yyjson_mut_val* rows = get(r, "rows");
    if (rows == nullptr || !yyjson_mut_is_arr(rows)) return false;
    *t = trace_new(TRACE_TABLE);
    transpose_rows(rows, nullptr, t);
    copy_info(t, r, {"rows", "type"});
    yyjson_mut_val* ref = get(r, "reference");
    const bool dual = ref == nullptr ? false : yyjson_mut_is_num(ref) && yyjson_mut_get_num(ref) >= 0;
    std::vector<std::string> cols = fra_columns(dual, truthy(get(r, "normalized")));
    cols.resize(std::min(cols.size(), yyjson_mut_arr_size(rows)));
    t->columns = cols;
    t->title = "Frequency response, stepped sine, run " + str_of(get(r, "run")) +
               ": frequency, gain and phase (H1 and H2 with a reference input, with the coherence), THD and harmonics "
               "in dBc" + std::string(yyjson_mut_arr_size(rows) > 10 ? ", SNR in dB" : "") +
               std::string(dual && yyjson_mut_arr_size(rows) > 14 ? ", drive and mark, Hr's gain and phase" : "") +
               "; empty where the engine has no value" +
               std::string(truthy(get(r, "partial")) ? "; partial: the points measured before the run ended or so far"
                                                     : "");
    t->unit = "";
    return true;
}

// The impulse response of the newest swept measurement (fra.cpp), time from the reference origin.
bool trace_fra_impulse(Trace* t) {
    const FraImpulse* imp = fra_impulse();
    if (imp == nullptr) return false;
    *t = trace_new(TRACE_TIME);
    copy_info(t, fra_impulse_json(t->doc.get(), *imp), {"type"});
    t->title = "Impulse response, swept measurement, run " + std::to_string(imp->run) + ": time from the reference origin" +
               (imp->partial ? "; partial: the average of " + std::to_string(imp->periods) + " periods" : std::string());
    t->unit = "FS";
    t->x0 = static_cast<double>(imp->first_frame) / static_cast<double>(imp->sample_rate);
    t->dx = 1.0 / imp->sample_rate;
    t->columns = {"impulse"};
    t->values.assign(1, std::vector<double>(imp->samples.begin(), imp->samples.end()));
    return true;
}

// The frequency response of the newest gate a page applied to that impulse.
bool trace_fra_gated(Trace* t) {
    const std::string text =
        g_check.fra_gated != nullptr && !g_check.fra_gated->empty() ? *g_check.fra_gated : fra_gated_json();
    if (text.empty()) return false;
    auto doc = parse_mut(text);
    yyjson_mut_val* g = doc ? yyjson_mut_doc_get_root(doc.get()) : nullptr;
    if (g == nullptr || !yyjson_mut_is_obj(g)) return false;
    yyjson_mut_val* start = get(g, "start_ms");
    yyjson_mut_val* end = get(g, "end_ms");
    if (start == nullptr || end == nullptr || !yyjson_mut_is_num(start) || !yyjson_mut_is_num(end)) return false;
    *t = trace_new(TRACE_TABLE);
    transpose_rows(get(g, "rows"), get(g, "unwrapped_phase_deg"), t);
    // the SNR as a last column where the impulse had a noise impulse (plan Section 45.6)
    yyjson_mut_val* snr = get(g, "snr_db");
    const bool with_snr = snr != nullptr && yyjson_mut_is_arr(snr) && yyjson_mut_arr_size(snr) >= t->rows.size();
    if (with_snr)
        for (size_t i = 0; i < t->rows.size(); ++i) t->rows[i].push_back(cell_of_json(yyjson_mut_arr_get(snr, i)));
    copy_info(t, g, {"rows", "unwrapped_phase_deg", "snr_db", "type"});
    t->title = "Frequency response, gated impulse, run " + str_of(get(g, "run")) + ", gate " +
               pyfmt("%.3f", yyjson_mut_get_num(start)) + " to " + pyfmt("%.3f", yyjson_mut_get_num(end)) +
               " ms: frequency, gain, phase and unwrapped phase" + std::string(with_snr ? ", SNR (dB)" : "");
    t->unit = "";
    t->columns = {"frequency_hz", "gain_db", "phase_deg", "unwrapped_phase_deg"};
    if (with_snr) t->columns.push_back("snr_db");
    return true;
}

// The newest lock-in snapshot the gateway has read (Lockin.snapshot); before the first, the newest the results mapping
// holds, without the calibration's fields (read_snapshot of a reader that has read none). False without a lock-in slot.
bool lockin_snap(LockinSnapshot* out) {
    if (!results_has("lockin")) return false;
    if (const LockinSnapshot* s = lockin_snapshot()) {
        *out = *s;
        return true;
    }
    Result r;
    if (!results_read_slot(G->results, "lockin", 0, &r) || !lockin_decode_snapshot(&r, out)) return false;
    out->has_cal = false;
    return true;
}

bool trace_lockin(Trace* t) {
    LockinSnapshot snap;
    if (!lockin_snap(&snap)) return false;
    *t = trace_new(TRACE_TABLE);
    yyjson_mut_doc* d = t->doc.get();
    t->title = "Lock-in: the newest snapshot of the eight demodulators (interfaces.md, Section 16.3)";
    t->unit = "FS rms, rad";
    // The keys of the first demodulator whose values are not lists or dictionaries, in the snapshot's order: "cal"
    // only where the first demodulator's factor is None.
    t->columns = {"enabled", "settled", "overload", "ref_missing", "x", "y", "r", "phase", "mean_x", "mean_y", "std_x",
                  "std_y", "ref_hz", "tau", "poles", "enbw", "rate", "index", "generation"};
    const bool cal_column = snap.has_cal && !snap.demods[0].has_cal;
    if (cal_column) t->columns.push_back("cal");
    for (const LockinDemodRow& r : snap.demods) {
        std::vector<Cell> row = {cell_bool(r.enabled), cell_bool(r.settled), cell_bool(r.overload),
                                 cell_bool(r.ref_missing), cell_real(r.x), cell_real(r.y), cell_real(r.r),
                                 cell_real(r.phase), cell_real(r.mean_x), cell_real(r.mean_y), cell_real(r.std_x),
                                 cell_real(r.std_y), cell_real(r.ref_hz), cell_real(r.tau), cell_int(r.poles),
                                 cell_real(r.enbw), cell_real(r.rate), cell_int(r.index), cell_int(r.generation)};
        if (cal_column)
            row.push_back(r.has_cal ? cell_text("[" + repr_float(r.cal_re) + ", " + repr_float(r.cal_im) + "]")
                                    : cell_null());
        t->rows.push_back(std::move(row));
    }
    yyjson_mut_val* plls = yyjson_mut_arr(d);
    for (const LockinPllRow& p : snap.plls) {
        yyjson_mut_val* o = yyjson_mut_arr_add_obj(d, plls);
        yyjson_mut_obj_add_bool(d, o, "enabled", p.enabled);
        yyjson_mut_obj_add_bool(d, o, "locked", p.locked);
        yyjson_mut_obj_add_real(d, o, "freq_hz", p.freq_hz);
        yyjson_mut_obj_add_real(d, o, "phase_err", p.phase_err);
        yyjson_mut_obj_add_real(d, o, "amplitude", p.amplitude);
        yyjson_mut_obj_add_real(d, o, "bandwidth", p.bandwidth);
        yyjson_mut_obj_add_sint(d, o, "channel", p.channel);
        yyjson_mut_obj_add_real(d, o, "locked_s", p.locked_s);
    }
    put(t, "plls", plls);
    put_real(t, "rate", snap.rate);
    return true;
}

// The PLLs in the lock-in history (framework_plan.md, Section 92; interfaces.md, Section 16.2): a frame holds after the
// demodulators' X and Y, for each PLL, its frequency as two 32-bit parts, its lock and its phase error rms.
constexpr uint32_t kPllBase = 2 * kLockinDemods;
constexpr uint32_t kPllColumns = 4;
const char* const kPllUnits = "PLLn_freq in Hz on the capture stream's clock, the sum of the frame's two 32-bit parts; "
                              "PLLn_locked 1 when locked, 0 when not; PLLn_phase_err the phase error rms in rad";

// The info of the PLLs with values in a history: their settings at the download and their first and last time.
static void put_pll_info(Trace* t, const std::vector<int>& plls, const std::vector<double>& first_s,
                         const std::vector<double>& last_s, const LockinSnapshot& snap, bool have) {
    if (plls.empty()) return;
    yyjson_mut_doc* d = t->doc.get();
    yyjson_mut_val* pm = yyjson_mut_obj(d);
    for (size_t q = 0; q < plls.size(); ++q) {
        const int p = plls[q];
        yyjson_mut_val* o = yyjson_mut_obj(d);
        const bool on = have && snap.plls[p].enabled;
        yyjson_mut_obj_add_bool(d, o, "on", on);
        if (on) {
            yyjson_mut_obj_add_sint(d, o, "channel", snap.plls[p].channel + 1);
            yyjson_mut_obj_add_real(d, o, "bandwidth_hz", snap.plls[p].bandwidth);
        }
        yyjson_mut_obj_add_real(d, o, "first_s", first_s[q]);
        yyjson_mut_obj_add_real(d, o, "last_s", last_s[q]);
        yyjson_mut_obj_put(pm, yyjson_mut_strcpy(d, std::to_string(p + 1).c_str()), o);
    }
    put(t, "plls", pm);
    put_str(t, "pll_units", kPllUnits);
}

bool trace_lockin_stream(Trace* t) {
    const StreamHistory& h = g_lockin_history;
    if (h.n == 0) return false;
    std::vector<int64_t> all_idx;
    std::vector<float> all_v;
    stream_history_frames(&h, &all_idx, &all_v);
    // The frames within the history's length of the newest: after the output rate fell, the ring (sized for the
    // highest rate) can hold older frames than that.
    const double t_last = stream_history_time(&h, all_idx.back());
    size_t skip = 0;
    while (skip + 1 < all_idx.size() && stream_history_time(&h, all_idx[skip]) < t_last - h.seconds) ++skip;
    const size_t n = all_idx.size() - skip;
    const int64_t* idx = all_idx.data() + skip;
    const float* v = all_v.data() + skip * h.channels;
    LockinSnapshot snap;
    const bool have = lockin_snap(&snap);
    // A column pair for every demodulator with a value in these frames, on or off now: a demodulator that is off has
    // NaN in its frames (interfaces.md, Section 16.2), an empty cell in the CSV. first and last: its first and last
    // frame with a value.
    std::vector<int> shown;
    std::vector<size_t> first_at, last_at;
    for (int j = 0; j < kLockinDemods; ++j) {
        size_t a = n, b = 0;
        for (size_t i = 0; i < n; ++i)
            if (std::isfinite(v[i * h.channels + static_cast<size_t>(2 * j)])) {
                if (a == n) a = i;
                b = i;
            }
        if (a == n) continue;
        shown.push_back(j);
        first_at.push_back(a);
        last_at.push_back(b);
    }
    const bool capture = h.index_rate > 0.0;
    *t = trace_new(TRACE_TIME);
    yyjson_mut_doc* d = t->doc.get();
    t->title = "Lock-in history: X and Y of each demodulator with a value in it, in FS rms, an empty cell where it "
               "was off; the time in seconds as the info's time_basis says";
    t->unit = "FS rms";
    t->has_x = true;
    t->x.resize(n);
    for (size_t i = 0; i < n; ++i) t->x[i] = stream_history_time(&h, idx[i]);
    t->x0 = t->x[0];
    t->dx = 1.0 / h.rate;
    t->float32 = true;  // the ring's float32 values
    for (int j : shown) {
        for (int k = 0; k < 2; ++k) {
            t->columns.push_back((k ? "Y" : "X") + std::to_string(j + 1));
            std::vector<double> col(n);
            const size_t c = static_cast<size_t>(2 * j + k);
            for (size_t i = 0; i < n; ++i) col[i] = v[i * h.channels + c];
            t->values.push_back(std::move(col));
            t->exact.push_back(false);
        }
    }
    // each PLL with a frequency in these frames: its frequency in full, its lock and its phase error
    std::vector<int> plls;
    std::vector<double> pll_first, pll_last;
    for (int p = 0; p < kLockinPlls && kPllBase + kPllColumns * static_cast<uint32_t>(p) + 3 < h.channels; ++p) {
        const size_t c0 = kPllBase + kPllColumns * static_cast<size_t>(p);
        size_t a = n, b = 0;
        for (size_t i = 0; i < n; ++i)
            if (std::isfinite(v[i * h.channels + c0])) {
                if (a == n) a = i;
                b = i;
            }
        if (a == n) continue;
        plls.push_back(p);
        pll_first.push_back(t->x[a]);
        pll_last.push_back(t->x[b]);
        const std::string name = "PLL" + std::to_string(p + 1);
        std::vector<double> f(n), lk(n), pe(n);
        for (size_t i = 0; i < n; ++i) {
            const float* q = v + i * h.channels + c0;
            f[i] = static_cast<double>(q[0]) + static_cast<double>(q[1]);
            lk[i] = q[2];
            pe[i] = q[3];
        }
        t->columns.push_back(name + "_freq");
        t->values.push_back(std::move(f));
        t->exact.push_back(true);
        t->columns.push_back(name + "_locked");
        t->values.push_back(std::move(lk));
        t->exact.push_back(false);
        t->columns.push_back(name + "_phase_err");
        t->values.push_back(std::move(pe));
        t->exact.push_back(false);
    }
    if (!plls.empty())
        t->title += "; then each PLL's frequency, lock and phase error, as the info's pll_units says";
    put(t, "sample_rate", rate_val(d, h.rate));
    put_uint(t, "frames", n);
    put_uint(t, "kept_at_most", h.capacity);
    put_int(t, "first_index", idx[0]);
    put_int(t, "last_index", idx[n - 1]);
    put_str(t, "time_basis", capture ? "the output's capture index divided by the capture rate"
                                     : "the lock-in frame's index divided by the output rate");
    put(t, "index_rate", rate_val(d, capture ? h.index_rate : h.rate));
    if (capture) put_time_zero(t, g_lockin_t0);  // the absolute time of time_s = 0 (interfaces.md, Section 37)
    yyjson_mut_val* dm = yyjson_mut_obj(d);
    for (size_t q = 0; q < shown.size(); ++q) {
        const int j = shown[q];
        yyjson_mut_val* o = yyjson_mut_obj(d);
        const bool on = have && snap.demods[j].enabled;
        yyjson_mut_obj_add_bool(d, o, "on", on);
        if (on) {  // the settings at the download; a demodulator off now has none to give
            const LockinDemodRow& r = snap.demods[j];
            yyjson_mut_obj_add_real(d, o, "ref_hz", r.ref_hz);
            yyjson_mut_obj_add_real(d, o, "tau", r.tau);
            yyjson_mut_obj_add_sint(d, o, "poles", r.poles);
            yyjson_mut_obj_add_real(d, o, "enbw", r.enbw);
        }
        yyjson_mut_obj_add_real(d, o, "first_s", t->x[first_at[q]]);
        yyjson_mut_obj_add_real(d, o, "last_s", t->x[last_at[q]]);
        yyjson_mut_obj_put(dm, yyjson_mut_strcpy(d, std::to_string(j + 1).c_str()), o);
    }
    put(t, "demodulators", dm);
    put_pll_info(t, plls, pll_first, pll_last, snap, have);
    return true;
}

// The rows of the meters' table (interfaces.md, Section 19): the decoded scalars, the levels (IEC 61672-1 symbols, dB
// re a full-scale sine) and the flags; the harmonic readings (Section 26.6) when the engine's rows hold them, empty
// without a reading of the interval (the tone off or changing, or the readings off).
const RowSpec kMeterRows[] = {{"rms", "rms", "FS"}, {"mean", "DC", "FS"}, {"ac_rms", "AC rms", "FS"},
                              {"peak", "peak", "FS"}, {"max", "maximum", "FS"}, {"min", "minimum", "FS"},
                              {"pkpk", "peak to peak", "FS"}, {"crest", "crest factor", ""},
                              {"peak_hold", "peak hold since the reset", "FS"},
                              {"max_hold", "maximum hold since the reset", "FS"},
                              {"min_hold", "minimum hold since the reset", "FS"},
                              {"leq_seconds", "time integrated since the reset", "s"},
                              {"interval_s", "length of the interval", "s"}};
const RowSpec kMeterLevels[] = {{"zf", "L_ZF", nullptr}, {"zs", "L_ZS", nullptr}, {"af", "L_AF", nullptr},
                                {"as", "L_AS", nullptr}, {"cf", "L_CF", nullptr}, {"cs", "L_CS", nullptr},
                                {"zeq", "L_Zeq since the reset", nullptr}, {"aeq", "L_Aeq since the reset", nullptr},
                                {"ceq", "L_Ceq since the reset", nullptr},
                                {"zfmax", "L_ZFmax since the reset", nullptr},
                                {"afmax", "L_AFmax since the reset", nullptr},
                                {"cfmax", "L_CFmax since the reset", nullptr}};
// Keys "0" to "3" are the harmonics 2 to 5 of hd_dbc.
const RowSpec kMeterHarmonics[] = {{"reading", "harmonics: a reading of this interval", nullptr},
                                   {"freq_hz", "harmonics: the tone's frequency", "Hz"},
                                   {"level_dbfs", "harmonics: the fundamental, coherent", "dB re a full-scale sine"},
                                   {"phase_deg", "harmonics: the fundamental's phase against the tone", "deg"},
                                   {"thd_db", "harmonics: THD", "dB"},
                                   {"thd_pct", "harmonics: THD", "%"},
                                   {"0", "harmonics: harmonic 2", "dBc"},
                                   {"1", "harmonics: harmonic 3", "dBc"},
                                   {"2", "harmonics: harmonic 4", "dBc"},
                                   {"3", "harmonics: harmonic 5", "dBc"},
                                   {"periods", "harmonics: periods used (0 for Hann)", nullptr}};

// The newest interval of the engine's meters, read without changing what the gateway sends the Meters page.
// The meters' rows that the way of reading the peaks changes (framework_plan.md, Section 155.11).
static bool meter_row_is_peak(const char* key) {
    for (const char* k : {"peak", "max", "min", "pkpk", "crest", "peak_hold", "max_hold", "min_hold"})
        if (std::strcmp(key, k) == 0) return true;
    return false;
}

bool trace_meters(Trace* t) {
    if (!results_has("meters") || !meters_bank_running()) return false;  // not a stale interval as current
    Result r;
    if (!results_read_slot(G->results, "meters", 0, &r)) return false;
    auto doc = parse_mut(meters_decode(r));
    yyjson_mut_val* m = doc ? yyjson_mut_doc_get_root(doc.get()) : nullptr;
    yyjson_mut_val* chans = get(m, "channels");
    if (chans == nullptr || !yyjson_mut_is_arr(chans)) return false;
    std::vector<yyjson_mut_val*> cs;
    yyjson_mut_arr_iter it = yyjson_mut_arr_iter_with(chans);
    yyjson_mut_val* c;
    while ((c = yyjson_mut_arr_iter_next(&it)) != nullptr) cs.push_back(c);
    // How the interval's peaks were read (column 36, results layout 15; framework_plan.md, Section 155.11): with a
    // parabola or four points a frame the rows of the readings it changes read "true ...", an "over" row follows the
    // flags and the info's "peaks" names the method; with the samples the file is as it was.
    yyjson_mut_val* pv = get(m, "peaks");
    const std::string peaks = pv != nullptr && yyjson_mut_is_str(pv) ? yyjson_mut_get_str(pv) : "samples";
    const bool true_peaks = peaks != "samples";
    *t = trace_new(TRACE_TABLE);
    t->title = "Meters: the newest interval of the engine's meters (interfaces.md, Section 19); an empty level is no "
               "signal";
    t->unit = "";
    t->columns = {"quantity"};
    for (const auto& name : chan_names(cs.size(), "ch")) t->columns.push_back(name);
    for (const RowSpec& spec : kMeterRows) {
        std::vector<Cell> row = {cell_text((true_peaks && meter_row_is_peak(spec.key) ? "true " : "") + row_label(spec))};
        for (yyjson_mut_val* ch : cs) row.push_back(cell_of_json(get(ch, spec.key)));
        t->rows.push_back(std::move(row));
    }
    for (const RowSpec& spec : kMeterLevels) {
        std::vector<Cell> row = {cell_text(std::string(spec.name) + " (dB re a full-scale sine)")};
        for (yyjson_mut_val* ch : cs) row.push_back(cell_of_json(get(get(ch, "levels"), spec.key)));
        t->rows.push_back(std::move(row));
    }
    for (const char* flag : {"valid", "break", "clipped", "over"}) {
        if (!true_peaks && std::strcmp(flag, "over") == 0) continue;  // a true peak over full scale, never from samples
        std::vector<Cell> row = {cell_text(flag)};
        for (yyjson_mut_val* ch : cs) row.push_back(cell_int(truthy(get(ch, flag)) ? 1 : 0));  // int(c[flag])
        t->rows.push_back(std::move(row));
    }
    bool any = false;
    for (yyjson_mut_val* ch : cs) {
        yyjson_mut_val* h = get(ch, "harmonics");
        any = any || (h != nullptr && !yyjson_mut_is_null(h));
    }
    if (any) {
        for (const RowSpec& spec : kMeterHarmonics) {
            std::vector<Cell> row = {cell_text(row_label(spec))};
            for (yyjson_mut_val* ch : cs) {
                yyjson_mut_val* h = get(ch, "harmonics");
                Cell v = cell_null();
                if (spec.key[0] >= '0' && spec.key[0] <= '3') {
                    yyjson_mut_val* hd = get(h, "hd_dbc");
                    if (hd != nullptr && yyjson_mut_is_arr(hd))
                        v = cell_of_json(yyjson_mut_arr_get(hd, static_cast<size_t>(spec.key[0] - '0')));
                } else {
                    v = cell_of_json(get(h, spec.key));
                }
                if (v.kind == CELL_BOOL) v = cell_int(v.integer);  // int(v) if isinstance(v, bool)
                row.push_back(v);
            }
            t->rows.push_back(std::move(row));
        }
    }
    for (const char* k : {"first_index", "end_index", "sample_rate", "interval_s"}) {
        yyjson_mut_val* v = get(m, k);
        put(t, k, v ? yyjson_mut_val_mut_copy(t->doc.get(), v) : yyjson_mut_null(t->doc.get()));
    }
    if (true_peaks) put_str(t, "peaks", peaks);
    return true;
}

// The impedance page's corrected sweep, naming the calibration set and the skipped steps (impedanceweb.py, trace).
bool trace_impedance(Trace* t) {
    yyjson_mut_doc* tmp = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* src = impedance_trace(tmp);
    if (src == nullptr) {
        yyjson_mut_doc_free(tmp);
        return false;
    }
    *t = trace_new(TRACE_TABLE);
    t->title = str_of(get(src, "title"));
    t->unit = str_of(get(src, "unit"));
    yyjson_mut_arr_iter it = yyjson_mut_arr_iter_with(get(src, "columns"));
    yyjson_mut_val* c;
    while ((c = yyjson_mut_arr_iter_next(&it)) != nullptr) t->columns.push_back(str_of(c));
    it = yyjson_mut_arr_iter_with(get(src, "rows"));
    yyjson_mut_val* r;
    while ((r = yyjson_mut_arr_iter_next(&it)) != nullptr) {
        std::vector<Cell> row;
        yyjson_mut_arr_iter jt = yyjson_mut_arr_iter_with(r);
        yyjson_mut_val* v;
        while ((v = yyjson_mut_arr_iter_next(&jt)) != nullptr) row.push_back(cell_of_json(v));
        t->rows.push_back(std::move(row));
    }
    yyjson_mut_val* info = get(src, "info");
    if (info != nullptr && yyjson_mut_is_obj(info)) copy_info(t, info, {});
    yyjson_mut_doc_free(tmp);
    return true;
}

bool build_trace(const std::string& key, Trace* t, const TraceOptions& options) {
    if (key == "scope") return trace_scope(t);
    if (key == "spectrum") return trace_spectrum(t, options.spectrum_density, options.spectrum_linear);
    if (key == "correlation") return trace_correlation(t);
    if (key == "measurements") return trace_measurements(t);
    if (key == "out_scope") return trace_out_scope(t);
    if (key == "out_spectrum") return trace_out_spectrum(t);
    if (key == "fra") return trace_fra(t);
    if (key == "fra_impulse") return trace_fra_impulse(t);
    if (key == "fra_gated") return trace_fra_gated(t);
    if (key == "lockin") return trace_lockin(t);
    if (key == "lockin_stream") return trace_lockin_stream(t);
    if (key == "meters") return trace_meters(t);
    if (key == "impedance") return trace_impedance(t);
    return false;
}

std::vector<std::string> all_keys() { return std::vector<std::string>(std::begin(kTraceKeys), std::end(kTraceKeys)); }

// The traces a CSV can be made of now (cheap tests only: no copying), sorted.
std::vector<std::string> traces_available() {
    std::set<std::string> out;
    if (main_scope_result() != nullptr) out.insert("scope");
    if (main_spectrum_result() != nullptr) {
        out.insert("spectrum");
        out.insert("measurements");
    }
    {
        const Result* cr = nullptr;  // the correlation page's rows (framework_plan.md, Section 145)
        if (correlation_latest(&cr)) out.insert("correlation");
    }
    if (preview_monitor() != nullptr) {
        out.insert("out_scope");
        out.insert("out_spectrum");
    }
    if (!fra_text().empty()) out.insert("fra");
    if (fra_impulse() != nullptr) out.insert("fra_impulse");  // the newest swept measurement's impulse response
    if ((g_check.fra_gated != nullptr && !g_check.fra_gated->empty()) || !fra_gated_json().empty())
        out.insert("fra_gated");  // the newest gate a page applied to it (as trace_fra_gated finds it)
    if (results_has("lockin") && lockin_snapshot() != nullptr) out.insert("lockin");
    if (g_lockin_history.n || lkd_frames(&g_lockin_disk) > 0) out.insert("lockin_stream");
    if (impedance_has_result()) out.insert("impedance");
    if (mlog_records(meters_log()) > 0) out.insert("meters_log");  // the Meters trend's log on disk (plan Section 55)
    // the meters only while the bank runs: while no page shows them and the trend's log is not being saved the gateway
    // switches it off (plan Section 56.4), and the slot then
    // holds the last interval measured before, which would be saved as if it were current (meters_bank_running)
    if (results_has("meters") && results_published(G->results, "meters") > 0 && meters_bank_running())
        out.insert("meters");
    return std::vector<std::string>(out.begin(), out.end());
}

// ---- messages from the page ----------------------------------------------------------------------------------------

// The id of a page's message as History.find takes it (int(ident)); false, with Python's text where it raises a
// ValueError, or with an empty text where it raises another exception (the message then stays).
bool message_id(const Msg* m, int64_t* id, std::string* error) {
    yyjson_val* v = mget(m, "id");
    if (v == nullptr) {
        *id = -1;
        return true;
    }
    if (py_int_of(v, id)) return true;
    if (yyjson_is_str(v)) *error = "invalid literal for int() with base 10: " + py_repr_str(yyjson_get_str(v));
    else if (yyjson_is_real(v) && std::isnan(yyjson_get_real(v))) *error = "cannot convert float NaN to integer";
    else error->clear();
    return false;
}

// History.find of the page's id: int(ident) is evaluated per item, so that an id that is not a number finds nothing
// in an empty history.
bool find_item(const Msg* m, SnapshotItem** item, std::string* error) {
    *item = nullptr;
    if (g_history.items.empty()) return true;
    int64_t id;
    if (!message_id(m, &id, error)) return false;
    *item = history_find(&g_history, id);
    return true;
}

void take_snapshot() {
    const std::string state = g_check.state != nullptr ? *g_check.state : gw_state_message();
    auto doc = parse_mut(state);
    yyjson_mut_val* st = doc ? yyjson_mut_doc_get_root(doc.get()) : nullptr;
    if (st != nullptr && yyjson_mut_is_obj(st)) {
        yyjson_mut_obj_remove_key(st, "events");
        // the replies' origins name page connections, which mean nothing in a saved file (interfaces.md, 8.3)
        yyjson_mut_obj_remove_key(st, "replies");
    }
    std::vector<std::pair<std::string, Trace>> traces = files_traces(all_keys());
    SnapshotItem* item = history_add(&g_history, doc, st, std::move(traces), now_seconds());
    if (!item->snap.traces.empty())  // the settings as a preset beside the traces (plan Section 86.11)
        item->snap.preset = preset_text("snapshot " + item->snap.name, "");
    if (item->snap.traces.empty()) {
        history_discard(&g_history, item->id);
        say("Nothing to take: no trace has arrived yet.", "error");
        return;
    }
    // A short reply (ui_audit.md, FIL-5): the snapshot's name and how many results it holds, and whether it was saved;
    // the traces' names are in the Snapshots panel's list and the folder in the data folder's heading.
    const size_t n = item->snap.traces.size();
    std::string text = "Took " + item->snap.name + " (" + std::to_string(n) + (n == 1 ? " result)" : " results)");
    if (g_history.autosave) {
        std::string dir, error;
        if (!history_save(&g_history, folder(), item, &dir, &error)) {
            say(error, "error");
            return;
        }
        text += ", saved";
    }
    say(text + ".");
}

void files_message(const Msg* m) {
    const std::string action = mstr(m, "action", "");
    std::string error;
    if (action == "snapshot") {
        take_snapshot();
    } else if (action == "save") {
        SnapshotItem* item;
        if (!find_item(m, &item, &error)) {
            if (!error.empty()) say(error, "error");
            return;
        }
        if (item == nullptr) {
            say("That snapshot is no longer in the history.", "error");
            return;
        }
        std::string dir;
        if (!history_save(&g_history, folder(), item, &dir, &error)) say(error, "error");
        else say("Saved " + item->snap.name + " to " + dir + ".");
    } else if (action == "save_all") {
        int n = 0;
        for (auto& item : g_history.items) {
            if (item.saved) continue;
            std::string dir;
            if (!history_save(&g_history, folder(), &item, &dir, &error)) {
                say(error, "error");
                return;
            }
            ++n;
        }
        say("Saved " + std::to_string(n) + " snapshot" + (n != 1 ? "s" : "") + ".");
    } else if (action == "discard") {
        SnapshotItem* item;
        if (!find_item(m, &item, &error)) {
            if (!error.empty()) say(error, "error");
            return;
        }
        say(item != nullptr && history_discard(&g_history, item->id) ? "Discarded."
                                                                      : "That snapshot is no longer in the history.");
    } else if (action == "options") {
        if (mhas(m, "autosave")) g_history.autosave = mbool(m, "autosave", false);
        yyjson_val* f = mget(m, "formats");
        if (f != nullptr && yyjson_is_arr(f)) {
            std::vector<std::string> keep;
            size_t i, n;
            yyjson_val* x;
            yyjson_arr_foreach(f, i, n, x) {
                if (!yyjson_is_str(x)) continue;
                const std::string s = yyjson_get_str(x);
                if (s == "csv" || (s == "hdf5" && files_hdf5_available())) keep.push_back(s);
            }
            g_history.formats = keep.empty() ? std::vector<std::string>{"csv"} : keep;
        }
    } else if (action == "delete_recording") {
        record_web_delete(m);  // the recordings' part (record_web.cpp) says what it did, on the folder's line
    } else if (action == "normalize") {
        record_web_normalize(m);  // a stream's normalized copy (record_web.cpp; framework_plan.md, Section 164.4)
    } else if (action == "delete_snapshot") {
        yyjson_val* name = mget(m, "name");
        if (!delete_snapshot(folder(), name ? py_str(name) : "", &error)) record_web_folder_say(error, true);
        else record_web_folder_say("Deleted snapshot " + py_str(name) + ".", false);
    } else if (action == "delete_file") {  // one of the user's files (plan Section 86.18), by its relative name
        yyjson_val* name = mget(m, "name");
        const std::string rel = name && yyjson_is_str(name) ? std::string(yyjson_get_str(name)) : "";
        if (!delete_data_file(folder(), rel, &error)) record_web_folder_say(error, true);
        else record_web_folder_say("Deleted " + rel + ".", false);
    }
}

// ---- HTTP ------------------------------------------------------------------------------------------------------------

std::string attachment(const std::string& name) {
    return "Content-Disposition: attachment; filename=\"" + name + "\"\r\nCache-Control: no-store\r\n";
}

int files_page(mg_connection* conn, void*) {
    http_send_file(conn, web_dir() + "/files.html", "Cache-Control: no-store\r\n");
    return 200;
}

// The lock-in history from disk (lockin_disk.h; plan Section 54), written as it is read. The response begins at once;
// a first pass over the files finds the frames within the length kept and each demodulator's first and last value,
// for a header as the memory trace's (trace_lockin_stream), and a second pass writes the rows. False when the disk
// holds none or writing it failed (the memory trace is sent then).
static bool lockin_disk_csv(mg_connection* conn, bool head_only) {
    LockinDiskView view;
    LockinSnapshot snap;
    CalExportSource cal;
    bool have = false;
    double seconds = 0.0, t0 = std::nan("");
    {
        std::lock_guard<std::mutex> lock(G->mu);
        if (!lkd_view(&g_lockin_disk, &view)) return false;
        have = lockin_snap(&snap);
        cal = calexport_source();  // the calibration in force, as files_traces takes it
        seconds = g_lockin_disk.seconds;
        t0 = g_lockin_t0;  // the history's time zero (interfaces.md, Section 37), which changes under the lock
    }
    const std::time_t now = std::time(nullptr);
    std::tm tm{};
#ifdef _WIN32
    localtime_s(&tm, &now);
#else
    localtime_r(&now, &tm);
#endif
    char date[20] = {};
    std::strftime(date, sizeof(date), "%Y%m%d-%H%M%S", &tm);
    mg_printf(conn, "HTTP/1.1 200 OK\r\nContent-Type: text/csv; charset=utf-8\r\n%sConnection: close\r\n\r\n",
              attachment(std::string("lockin_stream-") + date + ".csv").c_str());
    LockinDiskScan scan;
    if (!head_only) {
        if (!lkd_scan(view, &scan) || scan.frames == 0) {
            const std::string text = "# the lock-in history could not be read from its files\n";
            mg_write(conn, text.data(), text.size());
        } else {
            // a column pair for every demodulator with a value in these frames, as the memory trace has
            std::vector<int> cols;
            for (int j = 0; j < kLockinDemods && j < kLockinDiskDemods; ++j)
                if (scan.has[j]) cols.push_back(j);
            const bool capture = view.index_rate > 0.0;
            Trace t = trace_new(TRACE_TIME);
            yyjson_mut_doc* d = t.doc.get();
            t.title = "Lock-in history: X and Y of each demodulator with a value in it, in FS rms, an empty cell where "
                      "it was off; the time in seconds as the info's time_basis says";
            t.unit = "FS rms";
            t.has_x = true;
            for (int j : cols)
                for (int k = 0; k < 2; ++k) {
                    t.columns.push_back((k ? "Y" : "X") + std::to_string(j + 1));
                    t.values.emplace_back();  // no points: the rows come from the files
                }
            // each PLL with a frequency in these frames, after the demodulators, as the memory trace has them
            std::vector<int> plls;
            std::vector<double> pll_first, pll_last;
            for (int p = 0; p < kLockinPlls && p < kLockinDiskPlls; ++p) {
                if (!scan.pll_has[p]) continue;
                plls.push_back(p);
                pll_first.push_back(static_cast<double>(scan.pll_first_at[p]) / view.per_s);
                pll_last.push_back(static_cast<double>(scan.pll_last_at[p]) / view.per_s);
                const std::string name = "PLL" + std::to_string(p + 1);
                for (const char* suffix : {"_freq", "_locked", "_phase_err"}) {
                    t.columns.push_back(name + suffix);
                    t.values.emplace_back();
                }
            }
            if (!plls.empty())
                t.title += "; then each PLL's frequency, lock and phase error, as the info's pll_units says";
            t.float32 = true;  // the ring's and the files' 32-bit values, as trace_lockin_stream
            put(&t, "sample_rate", rate_val(d, view.rate));
            put_uint(&t, "frames", scan.frames);
            put_real(&t, "history_s", seconds);
            put_str(&t, "kept_in", "files in the data folder");
            put_int(&t, "first_index", scan.first);
            put_int(&t, "last_index", scan.last);
            put_str(&t, "time_basis", capture ? "the output's capture index divided by the capture rate"
                                              : "the lock-in frame's index divided by the output rate");
            put(&t, "index_rate", rate_val(d, view.per_s));
            if (capture) put_time_zero(&t, t0);  // the absolute time of time_s = 0 (interfaces.md, Section 37)
            yyjson_mut_val* dm = yyjson_mut_obj(d);
            for (int j : cols) {
                yyjson_mut_val* o = yyjson_mut_obj(d);
                const bool on = have && snap.demods[j].enabled;
                yyjson_mut_obj_add_bool(d, o, "on", on);
                if (on) {  // the settings at the download; a demodulator off now has none to give
                    const LockinDemodRow& r = snap.demods[j];
                    yyjson_mut_obj_add_real(d, o, "ref_hz", r.ref_hz);
                    yyjson_mut_obj_add_real(d, o, "tau", r.tau);
                    yyjson_mut_obj_add_sint(d, o, "poles", r.poles);
                    yyjson_mut_obj_add_real(d, o, "enbw", r.enbw);
                }
                yyjson_mut_obj_add_real(d, o, "first_s", static_cast<double>(scan.first_at[j]) / view.per_s);
                yyjson_mut_obj_add_real(d, o, "last_s", static_cast<double>(scan.last_at[j]) / view.per_s);
                yyjson_mut_obj_put(dm, yyjson_mut_strcpy(d, std::to_string(j + 1).c_str()), o);
            }
            put(&t, "demodulators", dm);
            put_pll_info(&t, plls, pll_first, pll_last, snap, have);
            // the calibration, as files_traces adds it to the memory trace: its info, and X_V and Y_V of each
            // demodulator with a factor, which make the trace 64-bit (calexport.cpp)
            calexport_annotate(cal, "lockin_stream", &t);
            // a factor for each demodulator whose X_V column the annotation added (none without a calibration)
            std::vector<LockinDiskCal> factors;
            for (int j : cols) {
                LockinDiskCal f;
                const std::string xv = "X" + std::to_string(j + 1) + "_V";
                if (std::find(t.columns.begin(), t.columns.end(), xv) != t.columns.end())
                    f = {true, cal.demods[static_cast<size_t>(j)].re, cal.demods[static_cast<size_t>(j)].im};
                factors.push_back(f);
            }
            std::string head, error;
            if (!trace_csv(t, &head, &error)) head = "# " + error + "\n";
            if (mg_write(conn, head.data(), head.size()) == static_cast<int>(head.size()))
                lkd_write_rows(view, cols, plls, factors, t.float32, [conn](const std::string& s) {
                    return mg_write(conn, s.data(), s.size()) == static_cast<int>(s.size());
                });
        }
    }
    std::lock_guard<std::mutex> lock(G->mu);
    lkd_release(&g_lockin_disk);
    return true;
}

// The Meters trend's log from disk (meters_log.h; plan Section 55), written as it is read. A page under physical units
// adds conv, a JSON list of each trace's conversion ({key, unit, a, b, exp}: meters.js, converter and unitLabel), and
// cal, the calibration in force (CalUnits.describe), so that the file is the one its own Save CSV wrote; without them
// (the Files page) the values stay in full-scale terms. False when the log holds nothing or writing it failed.
static std::string query_var(const mg_request_info* ri, const char* name) {
    if (ri->query_string == nullptr) return "";
    const size_t len = std::strlen(ri->query_string);
    std::vector<char> buf(len + 1);
    const int n = mg_get_var(ri->query_string, len, name, buf.data(), buf.size());
    return n > 0 ? std::string(buf.data(), static_cast<size_t>(n)) : "";
}

static bool meters_log_csv(mg_connection* conn, bool head_only) {
    const mg_request_info* ri = mg_get_request_info(conn);
    // the page's system of physical units (dbv, dbu or spl; anything else: full scale), each value converted with the
    // calibration of its time (framework_plan.md, Section 138)
    const std::string system = query_var(ri, "system");
    MlogView view;
    {
        std::lock_guard<std::mutex> lock(G->mu);
        if (!mlog_view(meters_log(), &view)) return false;
    }
    const std::time_t now = std::time(nullptr);
    std::tm tm{};
#ifdef _WIN32
    localtime_s(&tm, &now);
#else
    localtime_r(&now, &tm);
#endif
    char date[20] = {};
    std::strftime(date, sizeof(date), "%Y%m%d-%H%M%S", &tm);
    mg_printf(conn, "HTTP/1.1 200 OK\r\nContent-Type: text/csv; charset=utf-8\r\n%sConnection: close\r\n\r\n",
              attachment(std::string("meters-trend-") + date + ".csv").c_str());
    if (!head_only)
        mlog_write_csv(view, system, csv_time_now(), [conn](const std::string& s) {
            return mg_write(conn, s.data(), s.size()) == static_cast<int>(s.size());
        });
    std::lock_guard<std::mutex> lock(G->mu);
    mlog_release(meters_log());
    return true;
}

int files_trace_route(mg_connection* conn, void*) {
    const mg_request_info* request = mg_get_request_info(conn);
    const std::string_view uri = request->local_uri ? request->local_uri : "";
    constexpr std::string_view prefix = "/api/trace/", suffix = ".csv";
    const bool get_or_head =
        std::strcmp(request->request_method, "GET") == 0 || std::strcmp(request->request_method, "HEAD") == 0;
    if (!get_or_head || !uri.starts_with(prefix) || !uri.ends_with(suffix) ||
        uri.size() <= prefix.size() + suffix.size()) {
        http_not_found(conn);
        return 404;
    }
    const std::string key(uri.substr(prefix.size(), uri.size() - prefix.size() - suffix.size()));
    if (key == "lockin_stream" && lockin_disk_csv(conn, std::strcmp(request->request_method, "HEAD") == 0))
        return 200;
    if (key == "meters_log") {  // only from disk: the page writes its own hour where the gateway keeps no log
        if (meters_log_csv(conn, std::strcmp(request->request_method, "HEAD") == 0)) return 200;
        http_send(conn, 404, "text/plain; charset=utf-8", "no meters log kept");
        return 404;
    }
    const auto keys = all_keys();
    if (key.find('/') != std::string::npos || std::find(keys.begin(), keys.end(), key) == keys.end()) {
        http_send(conn, 404, "text/plain; charset=utf-8", "no trace " + key);
        return 404;
    }
    std::vector<std::pair<std::string, Trace>> got;
    {
        // Copy the values and settings together; the CSV text and the HTTP write follow without the lock. The main
        // page's Save CSV of the spectrum adds ?units=density in its density view (framework_plan.md, Section 60) and
        // ?axis=linear on its linear level axis (Section 96).
        TraceOptions options;
        options.spectrum_density = key == "spectrum" && query_var(request, "units") == "density";
        options.spectrum_linear = key == "spectrum" && query_var(request, "axis") == "linear";
        std::lock_guard<std::mutex> lock(G->mu);
        got = files_traces({key}, options);
    }
    if (got.empty()) {
        http_send(conn, 404, "text/plain; charset=utf-8", "no " + key + " result yet");
        return 404;
    }
    std::string csv, error;
    if (!trace_csv(got[0].second, &csv, &error)) {
        http_send(conn, 500, "text/plain; charset=utf-8", "500 Internal Server Error\n\nServer got itself in trouble");
        return 500;
    }
    const std::time_t now = std::time(nullptr);
    std::tm tm{};
#ifdef _WIN32
    localtime_s(&tm, &now);
#else
    localtime_r(&now, &tm);
#endif
    char date[20] = {};
    std::strftime(date, sizeof(date), "%Y%m%d-%H%M%S", &tm);
    http_send(conn, 200, "text/csv; charset=utf-8", csv, attachment(key + "-" + date + ".csv").c_str());
    return 200;
}

// The Snapshot buttons of the pages (save.js): take one, and answer with the message.
int files_snapshot_route(mg_connection* conn, void*) {
    if (std::strcmp(mg_get_request_info(conn)->request_method, "POST") != 0) {
        http_send(conn, 405, "text/plain; charset=utf-8", "405: Method Not Allowed", "Allow: POST\r\n");
        return 405;
    }
    std::string body;
    {
        std::lock_guard<std::mutex> lock(G->mu);
        body = files_snapshot_reply();
    }
    http_send(conn, 200, "application/json; charset=utf-8", body);
    return 200;
}

std::string folder_locked() {
    std::lock_guard<std::mutex> lock(G->mu);
    return folder();
}

// /api/zip/snapshot/NAME: a stored zip of the snapshot's files in a folder of its name.
int files_zip_route(mg_connection* conn, void*) {
    const mg_request_info* request = mg_get_request_info(conn);
    const std::string uri = request->local_uri ? request->local_uri : "";
    constexpr std::string_view prefix = "/api/zip/snapshot/";
    const std::string name = uri.size() > prefix.size() && uri.starts_with(prefix) ? uri.substr(prefix.size()) : "";
    const std::string base = folder_locked();
    std::vector<RecordingZipFile> files;
    const std::string d =
        name.empty() || name.find('/') != std::string::npos ? "" : files_inside(base, "snapshots/" + name);
    if (!d.empty() && path_is_dir(d)) {
        std::error_code ec;
        for (std::filesystem::directory_iterator it(fs_path(d), ec), end; !ec && it != end; it.increment(ec)) {
            std::error_code e2;
            if (!it->is_regular_file(e2)) continue;
            const uint64_t bytes = it->file_size(e2);
            if (!e2) files.push_back({it->path(), name + "/" + fs_text(it->path().filename()), bytes});
        }
        // sorted(d.iterdir()): by name, without case on Windows as pathlib compares there
        auto fold = [](std::string s) {
#ifdef _WIN32
            for (char& c : s) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
#endif
            return s;
        };
        std::sort(files.begin(), files.end(),
                  [&fold](const RecordingZipFile& a, const RecordingZipFile& b) { return fold(a.name) < fold(b.name); });
    }
    if (files.empty()) {
        http_send(conn, 404, "text/plain; charset=utf-8", "no snapshot " + name + " in the data folder");
        return 404;
    }
    if (std::strcmp(request->request_method, "HEAD") == 0) http_send(conn, 200, "application/zip", "");
    else recording_zip(conn, name, files);
    return 200;
}

// /api/download/snapshots/NAME/FILE: a file of a snapshot (datafiles.inside keeps it inside the data folder).
int files_download_route(mg_connection* conn, void*) {
    const mg_request_info* request = mg_get_request_info(conn);
    const std::string uri = request->local_uri ? request->local_uri : "";
    constexpr std::string_view prefix = "/api/download/";
    const std::string base = folder_locked();
    const std::string p = uri.starts_with(prefix) ? files_inside(base, uri.substr(prefix.size())) : "";
    if (p.empty() || !path_is_file(p)) {
        http_send(conn, 404, "text/plain; charset=utf-8", "no such file in the data folder");
        return 404;
    }
    return http_send_download(conn, p, mime_type(p), attachment(path_name(p)).c_str());
}

// ---- the user's files of the data folder (framework_plan.md, Section 86.18; interfaces.md, Section 8.2) ----------------

void json_reply(mg_connection* conn, int status, bool ok, const std::string& message, const std::string& file,
                int64_t bytes = -1, bool exists = false) {
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_bool(d, o, "ok", ok);
    jset_str(d, o, "message", message);
    if (!file.empty()) jset_str(d, o, "file", file);
    if (bytes >= 0) jset_int(d, o, "bytes", bytes);
    if (exists) jset_bool(d, o, "exists", true);
    yyjson_write_err err;
    size_t len = 0;
    char* text = yyjson_mut_val_write_opts(o, 0, nullptr, &len, &err);
    const std::string body = text ? std::string(text, len) : "{}";
    std::free(text);
    yyjson_mut_doc_free(d);
    http_send(conn, status, "application/json; charset=utf-8", body, "Cache-Control: no-store\r\n");
}

// GET /api/data/files: the user's files of the data folder, {folder, items: [{file, bytes, mtime}]}.
int data_files_route(mg_connection* conn, void*) {
    const std::string base = folder_locked();
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_str(d, o, "folder", base);
    yyjson_mut_val* items = yyjson_mut_obj_add_arr(d, o, "items");
    data_files_listing(d, items, base);
    yyjson_write_err err;
    size_t len = 0;
    char* text = yyjson_mut_val_write_opts(o, 0, nullptr, &len, &err);
    const std::string body = text ? std::string(text, len) : "{}";
    std::free(text);
    yyjson_mut_doc_free(d);
    http_send(conn, 200, "application/json; charset=utf-8", body, "Cache-Control: no-store\r\n");
    return 200;
}

// GET /api/data/file/REL: one of those files, as a download.
int data_file_route(mg_connection* conn, void*) {
    const mg_request_info* request = mg_get_request_info(conn);
    const std::string uri = request->local_uri ? request->local_uri : "";
    constexpr std::string_view prefix = "/api/data/file/";
    std::string error;
    const std::string p =
        uri.starts_with(prefix) ? data_file_of_user(folder_locked(), uri.substr(prefix.size()), &error) : "";
    if (p.empty()) {
        http_send(conn, 404, "text/plain; charset=utf-8", error.empty() ? "no such file in the data folder" : error);
        return 404;
    }
    return http_send_download(conn, p, mime_type(p), attachment(path_name(p)).c_str());
}

// An uploaded file's name as the data folder keeps it: ASCII letters, digits, spaces, dots, hyphens and underscores,
// every other character an underscore, without spaces or dots at either end, at most 120 characters.
std::string upload_name(const std::string& name) {
    std::string base = name;
    const size_t cut = base.find_last_of("/\\");
    if (cut != std::string::npos) base = base.substr(cut + 1);  // a browser's path, if one came with the name
    std::string out;
    for (unsigned char c : base)
        out += (c < 0x80 && (std::isalnum(c) || c == ' ' || c == '.' || c == '-' || c == '_')) ? static_cast<char>(c) : '_';
    while (!out.empty() && (out.back() == ' ' || out.back() == '.')) out.pop_back();
    while (!out.empty() && (out.front() == ' ' || out.front() == '.')) out.erase(out.begin());
    if (out.size() > 120) out = out.substr(out.size() - 120);
    return out;
}

// GET /api/calibrations: the Calibration page's files and the Impedance page's fixture calibration sets, for the Files
// page's two tables (framework_plan.md, Section 97): {calibrations: [...], fixture_sets: [...]}, as cal_files_listing
// and impedance_sets_listing give them. Each downloads from its page's own route (GET /calibration/file/NAME.json, GET
// /impedance/sets/NAME.json).
int calibrations_route(mg_connection* conn, void*) {
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    yyjson_mut_val* cals = yyjson_mut_obj_add_arr(d, o, "calibrations");
    yyjson_mut_val* sets = yyjson_mut_obj_add_arr(d, o, "fixture_sets");
    {
        std::lock_guard<std::mutex> lock(G->mu);  // both folders follow the data folder's setting
        cal_files_listing(d, cals);
        impedance_sets_listing(d, sets);
    }
    yyjson_write_err err;
    size_t len = 0;
    char* text = yyjson_mut_val_write_opts(o, YYJSON_WRITE_ALLOW_INF_AND_NAN, nullptr, &len, &err);
    const std::string body = text ? std::string(text, len) : "{}";
    std::free(text);
    yyjson_mut_doc_free(d);
    http_send(conn, 200, "application/json; charset=utf-8", body, "Cache-Control: no-store\r\n");
    return 200;
}

// POST /api/data/upload?dir=SUB&name=NAME[&replace=1]: the request's body written as the file NAME (upload_name) in the
// data folder's subfolder SUB ("files" when empty; folders joined by "/"), the folders made as needed. A WAV, RF64, CSV,
// text or PNG file goes there (PNG: the pictures of the plots, framework_plan.md, Section 170). A .json file goes by its format, whatever SUB says (framework_plan.md, Sections 86.18 and
// 97): a preset ("soundcard-preset") to presets/, a calibration file ("scm-calibration-1") to calibration/ when the
// Calibration page could load it, a fixture calibration set ("soundcard-impedance-calibration") to impedance_sets/
// when the Impedance page could; any other JSON is refused. The program's own folders are refused for the other
// kinds, and a file that exists unless replace is 1. Written as NAME.part and then renamed, so that no half-written
// file is ever listed or played; a JSON file is read whole first, as its format names its folder. The answer: {ok,
// message, file, bytes, exists}.
int data_upload_route(mg_connection* conn, void*) {
    const mg_request_info* request = mg_get_request_info(conn);
    auto drain = [conn]() {  // the body of a refused request read and dropped, so that the answer goes back cleanly
        char sink[1 << 14];
        while (mg_read(conn, sink, sizeof(sink)) > 0) {
        }
    };
    if (std::strcmp(request->request_method, "POST") != 0) {
        http_not_found(conn);
        return 404;
    }
    const std::string name = upload_name(http_query(conn, "name"));
    std::string ext;
    if (const size_t dot = name.find_last_of('.'); dot != std::string::npos)
        for (char c : name.substr(dot)) ext += static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    const bool json = ext == ".json";
    if (name.empty() ||
        (!json && ext != ".wav" && ext != ".rf64" && ext != ".csv" && ext != ".txt" && ext != ".png")) {
        drain();
        json_reply(conn, 400, false, "Not uploaded: the data folder takes WAV, RF64, CSV, text and PNG files, and "
                                     "presets, calibration files and fixture calibration sets (.json).", "");
        return 400;
    }
    if (json) {
        // read whole, then placed by its format; a preset is a few kilobytes, a calibration file or a set some hundreds
        constexpr uint64_t kJsonMax = 16u << 20;
        const std::string too_large =
            "Not uploaded: the file is too large for a preset, a calibration file or a fixture calibration set (16 MB "
            "at most).";
        const int64_t length = request->content_length;
        if (length > static_cast<int64_t>(kJsonMax)) {
            drain();
            json_reply(conn, 400, false, too_large, "");
            return 400;
        }
        std::string text;
        std::vector<char> buf(1 << 16);
        bool over = false;
        for (int got; (got = mg_read(conn, buf.data(), buf.size())) > 0;) {
            if (text.size() + static_cast<size_t>(got) > kJsonMax) {
                over = true;
                break;
            }
            text.append(buf.data(), static_cast<size_t>(got));
        }
        if (over) {
            drain();
            json_reply(conn, 400, false, too_large, "");
            return 400;
        }
        if (length >= 0 && text.size() != static_cast<uint64_t>(length)) {
            json_reply(conn, 400, false, "Not uploaded: the file did not arrive whole.", "");
            return 400;
        }
        std::string fmt;
        {
            // NaN and Infinity as a calibration file may hold them; a preset as the gear's loader reads it
            yyjson_doc* doc = yyjson_read(text.data(), text.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
            if (doc == nullptr) doc = preset_parse(text);
            yyjson_val* root = doc ? yyjson_doc_get_root(doc) : nullptr;
            yyjson_val* f = root && yyjson_is_obj(root) ? yyjson_obj_get(root, "format") : nullptr;
            if (f && yyjson_is_str(f)) fmt = yyjson_get_str(f);
            if (doc) yyjson_doc_free(doc);
        }
        const std::string stem = name.substr(0, name.size() - 5);
        std::string dir, why;
        bool fits = true;
        if (fmt == "soundcard-preset") {
            dir = "presets";
        } else if (fmt == "scm-calibration-1") {
            dir = "calibration";
            std::lock_guard<std::mutex> lock(G->mu);
            fits = cal_upload_check(stem, text, &why);
            if (!fits) why = name + " is a calibration file, but " + why + ".";
        } else if (fmt == "soundcard-impedance-calibration") {
            dir = "impedance_sets";
            std::lock_guard<std::mutex> lock(G->mu);
            fits = impedance_upload_check(stem, text, &why);
            if (!fits) why = name + " is a fixture calibration set, but " + why + ".";
        } else {
            fits = false;
            why = name + " is not a preset, a calibration file or a fixture calibration set (its format is none of "
                         "soundcard-preset, scm-calibration-1 and soundcard-impedance-calibration); the data folder "
                         "takes WAV, RF64, CSV, text and PNG files besides.";
        }
        if (!fits) {
            json_reply(conn, 400, false, "Not uploaded: " + why, "");
            return 400;
        }
        const std::string rel = dir + "/" + name;
        const std::string base = folder_locked();
        std::string err;
        if (!make_dirs(path_join(base, dir), &err)) {
            json_reply(conn, 500, false, "Not uploaded: " + err, rel);
            return 500;
        }
        const std::string path = rec_data_file(base, rel);
        if (path.empty()) {
            json_reply(conn, 400, false, "Not uploaded: " + rel + " is not a name inside the data folder.", rel);
            return 400;
        }
        if (path_exists(path) && http_query(conn, "replace") != "1") {
            json_reply(conn, 409, false, rel + " exists in the data folder; upload again to replace it.", rel, -1,
                       true);
            return 409;
        }
        const std::string part = path + ".part";
        std::error_code ec;
        if (!write_text(part, text, &err)) {
            path_unlink(part);
            json_reply(conn, 500, false, "Not uploaded: the file could not be written in the data folder.", rel);
            return 500;
        }
        std::filesystem::rename(fs_path(part), fs_path(path), ec);
        if (ec) {
            path_unlink(part);
            json_reply(conn, 500, false, "Not uploaded: " + py_oserror(ec.value(), path), rel);
            return 500;
        }
        {
            // the Calibration page's list follows its folder at the next state; the Impedance page's is read again
            std::lock_guard<std::mutex> lock(G->mu);
            if (dir == "impedance_sets") impedance_sets_changed();
            G->state_dirty = true;
        }
        gw_log("uploaded to the data folder: %s (%llu bytes)", rel.c_str(),
               static_cast<unsigned long long>(text.size()));
        char mb[32];
        std::snprintf(mb, sizeof(mb), "%.1f MB", static_cast<double>(text.size()) / 1e6);
        json_reply(conn, 200, true, "Uploaded " + rel + " (" + mb + ").", rel, static_cast<int64_t>(text.size()));
        return 200;
    }
    std::string sub = http_query(conn, "dir");
    for (char& c : sub)
        if (c == '\\') c = '/';
    while (!sub.empty() && sub.back() == '/') sub.pop_back();
    while (!sub.empty() && sub.front() == '/') sub.erase(sub.begin());
    if (sub.empty()) sub = "files";
    {
        size_t start = 0;
        int depth = 0;
        for (size_t i = 0; i <= sub.size(); ++i)
            if (i == sub.size() || sub[i] == '/') {
                const std::string part = sub.substr(start, i - start);
                if (!rec_data_folder_part(part) || (depth == 0 && rec_data_reserved(part)) || ++depth > 8) {
                    drain();
                    json_reply(conn, 400, false,
                               "Not uploaded: the folder " + sub + " is not one for your files: folders of ASCII letters, "
                               "digits, spaces, dots, hyphens and underscores, up to 8 deep, not the program's own "
                               "(snapshots, presets, calibration, impedance_sets, lockin_history, meters_log).",
                               "");
                    return 400;
                }
                start = i + 1;
            }
    }
    const std::string rel = sub + "/" + name;
    const std::string base = folder_locked();
    std::string err;
    if (!make_dirs(path_join(base, sub), &err)) {
        drain();
        json_reply(conn, 500, false, "Not uploaded: " + err, rel);
        return 500;
    }
    const std::string path = rec_data_file(base, rel);
    if (path.empty()) {
        drain();
        json_reply(conn, 400, false, "Not uploaded: " + rel + " is not a name inside the data folder.", rel);
        return 400;
    }
    if (path_exists(path) && http_query(conn, "replace") != "1") {
        drain();
        json_reply(conn, 409, false, rel + " exists in the data folder; upload again to replace it.", rel, -1, true);
        return 409;
    }
    const int64_t length = request->content_length;
    std::error_code ec;
    const auto space = std::filesystem::space(fs_path(base), ec);
    if (!ec && length > 0 && static_cast<uint64_t>(length) + (64u << 20) > space.available) {
        drain();
        json_reply(conn, 507, false, "Not uploaded: the data folder's disk has " +
                                         std::to_string(space.available >> 20) + " MiB free, too little for " +
                                         std::to_string(static_cast<uint64_t>(length) >> 20) + " MiB.", rel);
        return 507;
    }
    const std::string part = path + ".part";
#ifdef _WIN32
    std::FILE* f = _wfopen(fs_path(part).c_str(), L"wb");
#else
    std::FILE* f = std::fopen(part.c_str(), "wb");
#endif
    if (f == nullptr) {
        drain();
        json_reply(conn, 500, false, "Not uploaded: the file could not be written in the data folder.", rel);
        return 500;
    }
    std::vector<char> buf(1 << 16);
    uint64_t total = 0;
    bool ok = true;
    for (int got; (got = mg_read(conn, buf.data(), buf.size())) > 0;) {
        total += static_cast<uint64_t>(got);
        if (std::fwrite(buf.data(), 1, static_cast<size_t>(got), f) != static_cast<size_t>(got)) {
            ok = false;
            break;
        }
    }
    ok = std::fclose(f) == 0 && ok;
    if (!ok || (length >= 0 && total != static_cast<uint64_t>(length))) {
        path_unlink(part);
        drain();
        json_reply(conn, 400, false, "Not uploaded: the file did not arrive whole.", rel);
        return 400;
    }
    std::filesystem::rename(fs_path(part), fs_path(path), ec);
    if (ec) {
        path_unlink(part);
        json_reply(conn, 500, false, "Not uploaded: " + py_oserror(ec.value(), path), rel);
        return 500;
    }
    gw_log("uploaded to the data folder: %s (%llu bytes)", rel.c_str(), static_cast<unsigned long long>(total));
    char mb[32];
    std::snprintf(mb, sizeof(mb), "%.1f MB", static_cast<double>(total) / 1e6);
    json_reply(conn, 200, true, "Uploaded " + rel + " (" + mb + ").", rel, static_cast<int64_t>(total));
    return 200;
}

}  // namespace

// ---- the part's functions (modules.h, files.h) -------------------------------------------------------------------

std::vector<std::pair<std::string, Trace>> files_traces(const std::vector<std::string>& keys,
                                                        const TraceOptions& options) {
    std::vector<std::pair<std::string, Trace>> out;
    bool have_cal = false;
    CalExportSource cal;
    for (const auto& k : keys) {
        Trace t;
        if (!build_trace(k, &t, options)) continue;
        if (!have_cal) {  // the calibration in force (the Python gateway always has its calibration service)
            cal = calexport_source();
            have_cal = true;
        }
        calexport_annotate(cal, k, &t);
        out.emplace_back(k, std::move(t));
    }
    return out;
}

const SnapshotHistory& files_history() { return g_history; }
const StreamHistory& files_lockin_history() { return g_lockin_history; }
void files_set_clock_for_check(double (*now)()) { g_clock = now; }
void files_set_check_texts(const FilesCheckTexts& texts) { g_check = texts; }

std::string files_snapshot_reply() {
    take_snapshot();
    G->state_dirty = true;
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    yyjson_mut_obj_add_strncpy(d, o, "message", g_message.text.data(), g_message.text.size());
    yyjson_mut_obj_add_strncpy(d, o, "level", g_level.data(), g_level.size());
    std::string text = py_json(o, -1);
    yyjson_mut_doc_free(d);
    return text;
}

void files_lockin_history_add(uint64_t first, uint64_t step, double rate, double index_rate, const float* data,
                              uint64_t frames, uint32_t channels) {
    stream_history_add_spaced(&g_lockin_history, static_cast<int64_t>(first), static_cast<int64_t>(step), rate,
                              index_rate, data, frames, channels);
    lkd_add(&g_lockin_disk, folder(), static_cast<int64_t>(first), static_cast<int64_t>(step), rate, index_rate, data,
            frames, channels);
    // the time zero of a history on capture indices, from the capture stream whose indices they are
    double t0 = 0.0;
    if (index_rate > 0.0 && G->stream != nullptr && static_cast<double>(G->stream->rate) == index_rate &&
        csv_capture_time_zero(G->stream, &t0))
        g_lockin_t0 = t0;
    else if (index_rate <= 0.0)
        g_lockin_t0 = std::nan("");
}

void files_lockin_history_clear() {
    // the memory ring emptied at its own length (a check program may have set one), and the files deleted
    stream_history_init(&g_lockin_history, g_lockin_history.seconds, kLockinHistoryChannels, kLockinHistoryMaxFrames);
    lkd_clear(&g_lockin_disk);
    g_lockin_t0 = std::nan("");
}

bool files_lockin_time_zero(double* t0) {
    if (!std::isfinite(g_lockin_t0)) return false;
    *t0 = g_lockin_t0;
    return true;
}

void files_lockin_disk_enable(bool on) { g_lockin_disk.enabled = on; }

void files_lockin_history_record(bool on) { lkd_set_recording(&g_lockin_disk, on); }

bool files_lockin_disk_view(LockinDiskView* v, double* seconds) {
    if (!lkd_view(&g_lockin_disk, v)) return false;
    if (seconds != nullptr) *seconds = g_lockin_disk.seconds;
    return true;
}

void files_lockin_disk_release() { lkd_release(&g_lockin_disk); }

void files_lockin_history_seconds(double seconds) {
    if (!g_lockin_disk.enabled) {  // the memory ring only (the check programs): its length, 10 s to 1 h, as before
        if (std::isnan(seconds)) seconds = g_lockin_history.seconds;
        stream_history_set_seconds(&g_lockin_history,
                                   std::min(std::max(seconds, kLockinHistoryMinSeconds), kLockinHistoryMaxSeconds));
        return;
    }
    // the length of the history on disk, 10 s to 1000 h; the memory ring keeps its 10 minutes (plan Section 54)
    if (std::isnan(seconds)) seconds = g_lockin_disk.seconds;
    lkd_set_seconds(&g_lockin_disk, std::min(std::max(seconds, kLockinHistoryMinSeconds), kLockinDiskMaxSeconds));
}

void files_init() {
    history_init(&g_history);
    stream_history_init(&g_lockin_history, kLockinHistorySeconds, kLockinHistoryChannels, kLockinHistoryMaxFrames);
    g_message.clear();
    g_level = "ok";
    server_route("/files$", files_page);
    server_route("/api/trace/", files_trace_route);
    server_route("/api/snapshot$", files_snapshot_route);
    // Without a trailing '/', these match before record_web.cpp's "/api/download/" and "/api/zip/" prefixes.
    server_route("/api/zip/snapshot", files_zip_route);
    server_route("/api/download/snapshots", files_download_route);
    // the user's files of the data folder (framework_plan.md, Section 86.18)
    server_route("/api/data/files$", data_files_route);
    server_route("/api/data/file/", data_file_route);
    server_route("/api/data/upload$", data_upload_route);
    // the calibration files and the fixture calibration sets (framework_plan.md, Section 97)
    server_route("/api/calibrations$", calibrations_route);
}

// Whether the traces offered (files.available) changed since the last call: the state then goes out at once, so
// that the Files page offers what the gateway has (performance_review.md, After the first five fixes).
bool files_available_changed() {
    static std::vector<std::string> last;
    std::vector<std::string> now = traces_available();
    if (now == last) return false;
    last = std::move(now);
    return true;
}

bool files_handle(const char* kind, const Msg* m) {
    if (std::strcmp(kind, "files") != 0) return false;
    files_message(m);
    return true;
}

void files_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    yyjson_mut_val* f = yyjson_mut_obj(d);
    history_state(d, f, g_history);
    jset_reply(d, f, "message", g_message, "files.message");
    jset_str(d, f, "level", g_level);
    record_web_state(d, f);  // the data folder's reply line, folder_message and folder_level, once there is one
    yyjson_mut_val* keys = yyjson_mut_arr(d);
    for (const auto& k : traces_available()) yyjson_mut_arr_add_strncpy(d, keys, k.data(), k.size());
    jset_val(d, f, "available", keys);
    jset_val(d, m, "files", f);
}

// For the state's lockin record: the length asked for, the frames the ring holds at the stream's rate (0 before the
// rate is known), the frames kept so far, and whether the frame cap shortened the history.
void files_lockin_history_state(yyjson_mut_doc* d, yyjson_mut_val* lockin) {
    if (!g_lockin_disk.enabled) {  // the memory ring only (the check programs)
        const StreamHistory& h = g_lockin_history;
        jset_num(d, lockin, "history_s", h.seconds);
        jset_val(d, lockin, "history_frames", yyjson_mut_uint(d, h.capacity));
        jset_val(d, lockin, "history_kept", yyjson_mut_uint(d, h.n));
        jset_bool(d, lockin, "history_capped",
                  h.rate != 0.0 && static_cast<double>(h.capacity) < std::nearbyint(h.seconds * h.rate));
        return;
    }
    // the history on disk (plan Section 54): the length, the frames it holds at the rate, those kept, the bytes, and
    // why it is not being written; then Save CSV gives the memory ring's last 10 minutes
    const LockinDisk& k = g_lockin_disk;
    jset_num(d, lockin, "history_s", k.seconds);
    const double room = k.rate > 0.0 ? std::nearbyint(k.seconds * k.rate) : 0.0;
    jset_val(d, lockin, "history_frames", yyjson_mut_uint(d, static_cast<uint64_t>(room)));
    const bool failed = !k.error.empty();
    jset_val(d, lockin, "history_kept", yyjson_mut_uint(d, failed ? g_lockin_history.n : lkd_frames(&k)));
    jset_bool(d, lockin, "history_capped", failed);
    jset_val(d, lockin, "history_bytes", yyjson_mut_uint(d, lkd_bytes(&k)));
    jset_str(d, lockin, "history_error", failed ? k.error + "; Save CSV gives the last 10 minutes, kept in memory" : "");
    // saving is the page's choice, off at the start; while nothing is recorded Save CSV gives the memory ring's frames
    jset_bool(d, lockin, "history_recording", k.recording);
    jset_val(d, lockin, "history_recent", yyjson_mut_uint(d, g_lockin_history.n));
}
