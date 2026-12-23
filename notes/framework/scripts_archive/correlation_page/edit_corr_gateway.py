r"""The correlation page's edits to the gateway's existing files (framework_plan.md, Section 145; interfaces.md,
Section 41), as anchored replacements, so that they apply to HEAD's version of a file that another session also edits
(the commit rebuilds the shared files from HEAD with this script): the main page's correlation readout and the
spectrum's correlation names gone (main_page.cpp, processing.cpp/.h); the peak rule over a range of lags
(measure.h/.cpp); the Files page's trace "correlation" from the new averager (files.cpp); the view and binary kind
"correlation" (server.h, server.cpp); the part's hooks (modules.h, gw_core.cpp, the route /correlation); the store's
defaults (state_defaults.inc). Each replacement must find its anchor once; a file already edited is left as it is.
The files keep their line endings.

Usage: python edit_corr_gateway.py <repository root>"""
import sys
from pathlib import Path

E = []  # (file, old, new)


def edit(path, old, new):
    E.append((path, old, new))


S = "gateway/src/"

# ---- measure.h / measure.cpp: the peak over a range of lags -----------------------------------------------------------
edit(S + "measure.h", '''// The peak of a correlation against lag (values r[0 .. n-1], value i at lag i - center frames), sought among the lags
// within max_lag frames of 0: its lag to a fraction of a frame by a parabola through the value of largest magnitude
// there and its neighbours, when that value is a local maximum of the magnitude, the delay lag / fs, and the height
// with the peak's sign, negative when one input inverts the other (Section 51; plan Section 85.6). Not valid when the
// lags sought are all zero.
struct MeasCorrelation {
    bool valid;
    double lag_frames, delay_s, peak;
};
MeasCorrelation meas_correlation_peak(const float* r, uint32_t n, uint32_t center, double fs, double max_lag);
// The main page's correlation from a record of nfft frames holds the lags -nfft/4 to +nfft/4; its peak is sought, and
// its plot drawn, within this fraction of them, the edges carrying artifacts (framework_plan.md, Section 91; the user's
// choice). frontend/web/app.js keeps the same fraction (CORR_LAG_FRACTION).
constexpr double kCorrLagFraction = 0.7;''', '''// The peak of a correlation against lag (values r[0 .. n-1], value i at lag i - center frames), sought among the lags
// from lo_lag to hi_lag frames: its lag to a fraction of a frame by a parabola through the value of largest magnitude
// there (with positive_only, the largest value) and its neighbours, when that value is a local maximum, the delay
// lag / fs, and the height with the peak's sign, negative when one signal inverts the other (framework_plan.md,
// Sections 51, 85.6 and 145.8). Not valid when the lags sought are all zero (with positive_only, none above zero). The
// correlation page's rows (correlation.cpp) and the page itself (correlation.js, a region's peak) use this rule.
struct MeasCorrelation {
    bool valid;
    double lag_frames, delay_s, peak;
};
MeasCorrelation meas_correlation_peak_range(const float* r, uint32_t n, uint32_t center, double fs, double lo_lag,
                                            double hi_lag, bool positive_only);''')
edit(S + "measure.cpp", '''MeasCorrelation meas_correlation_peak(const float* r, uint32_t n, uint32_t center, double fs, double max_lag) {
    MeasCorrelation m = {false, kNaN, kNaN, kNaN};
    if (r == nullptr || n < 3 || !(fs > 0) || !(max_lag >= 0.0)) return m;
    // the lags sought, |i - center| <= max_lag (framework_plan.md, Section 91)
    const double lo = std::ceil(static_cast<double>(center) - max_lag - 1e-9);
    const double hi = std::floor(static_cast<double>(center) + max_lag + 1e-9);
    const uint32_t i_lo = lo <= 0.0 ? 0u : static_cast<uint32_t>(std::min(lo, static_cast<double>(n - 1)));
    const uint32_t i_hi = hi >= static_cast<double>(n - 1) ? n - 1 : static_cast<uint32_t>(std::max(hi, 0.0));
    if (i_lo > i_hi) return m;
    // the value of largest magnitude: an input that inverts the other gives a negative peak at the true lag (plan
    // Section 85.3); the parabola is fitted to s r, s the peak's sign, and the height keeps the sign
    uint32_t i = i_lo;
    for (uint32_t k = i_lo + 1; k <= i_hi; ++k)
        if (std::fabs(r[k]) > std::fabs(r[i])) i = k;
    if (!(std::fabs(r[i]) > 0.0f)) return m;
    const double s = r[i] < 0.0f ? -1.0 : 1.0;''', '''MeasCorrelation meas_correlation_peak_range(const float* r, uint32_t n, uint32_t center, double fs, double lo_lag,
                                            double hi_lag, bool positive_only) {
    MeasCorrelation m = {false, kNaN, kNaN, kNaN};
    if (r == nullptr || n < 3 || !(fs > 0) || !(lo_lag <= hi_lag)) return m;
    // the lags sought, lo_lag <= i - center <= hi_lag (framework_plan.md, Sections 91 and 145.8)
    const double lo = std::ceil(static_cast<double>(center) + lo_lag - 1e-9);
    const double hi = std::floor(static_cast<double>(center) + hi_lag + 1e-9);
    const uint32_t i_lo = lo <= 0.0 ? 0u : static_cast<uint32_t>(std::min(lo, static_cast<double>(n - 1)));
    const uint32_t i_hi = hi >= static_cast<double>(n - 1) ? n - 1 : static_cast<uint32_t>(std::max(hi, 0.0));
    if (i_lo > i_hi || hi < 0.0 || lo > static_cast<double>(n - 1)) return m;
    // the value of largest magnitude: an input that inverts the other gives a negative peak at the true lag (plan
    // Section 85.3); the parabola is fitted to s r, s the peak's sign, and the height keeps the sign. With
    // positive_only the largest value: an autocorrelation's echo or period past its first zero crossing (Section 145.8)
    uint32_t i = i_lo;
    for (uint32_t k = i_lo + 1; k <= i_hi; ++k)
        if (positive_only ? r[k] > r[i] : std::fabs(r[k]) > std::fabs(r[i])) i = k;
    if (positive_only ? !(r[i] > 0.0f) : !(std::fabs(r[i]) > 0.0f)) return m;
    const double s = r[i] < 0.0f ? -1.0 : 1.0;''')

# ---- processing.cpp / .h: the cross row's names --------------------------------------------------------------------------
edit(S + "processing.cpp", '''// the cross row's forms; the two correlations are the engine's only (Section 51): the gateway's own spectrum, for an
// engine without a results mapping, treats them as off; the signed real part (Section 96) is the engine's only too,
// and the gateway's own spectrum takes it as the real part in dB
const char* const kCrossKinds[6] = {"off", "magnitude", "real", "correlation", "correlation_phat", "real_signed"};''',
     '''// the cross row's forms, their codes the engine's CrossForm (spectrum.h): the signed real part (Section 96) is the
// engine's only, and the gateway's own spectrum takes it as the real part in dB. The two correlations, codes 3 and 4,
// moved to the correlation page (framework_plan.md, Section 145.9): their names set nothing now.
const char* const kCrossKinds[4] = {"off", "magnitude", "real", "real_signed"};
static const int kCrossCodes[4] = {0, 1, 2, 5};
int cross_form_of(const std::string& name) {
    const int i = name_index(kCrossKinds, 4, name.c_str());
    return i < 0 ? -1 : kCrossCodes[i];
}
const char* cross_name_of(int form) {
    for (int i = 0; i < 4; ++i)
        if (kCrossCodes[i] == form) return kCrossKinds[i];
    return "off";
}''')
edit(S + "processing.h", '''#include <cstdint>
#include <vector>
''', '''#include <cstdint>
#include <string>
#include <vector>
''')
edit(S + "processing.h", '''extern const char* const kCrossKinds[6];    // off, magnitude, real, correlation, correlation_phat, real_signed''',
     '''extern const char* const kCrossKinds[4];    // off, magnitude, real, real_signed
// A cross form's code (spectrum.h, CrossForm: 0, 1, 2 or 5) by its name, -1 for none; the name of a code ("off" for
// none).
int cross_form_of(const std::string& name);
const char* cross_name_of(int form);''')

# ---- main_page.cpp: the main page without the correlation (Section 145.9) -----------------------------------------------
edit(S + "main_page.cpp", '''    // The correlation form's peak of the spectrum take corr_take (0: none), and the waveform readings of the scope
    // take wave_take (0: none) with the frequency hints, rate and channels they were made with: a stopped, held or
    // single trace is measured once instead of at every readout (framework_plan.md, Section 137).
    uint64_t corr_take = 0;
    MeasCorrelation corr{};
    uint64_t wave_take = 0;''', '''    // The waveform readings of the scope take wave_take (0: none) with the frequency hints, rate and channels they were
    // made with: a stopped, held or single trace is measured once instead of at every readout (framework_plan.md,
    // Section 137).
    uint64_t wave_take = 0;''')
edit(S + "main_page.cpp", '''    const int form = index_of(kCrossKinds, 6, jstr(c, "cross", "off"));
    if (form <= 0) return false;''', '''    const int form = cross_form_of(jstr(c, "cross", "off"));
    if (form <= 0) return false;''')
edit(S + "main_page.cpp", '''std::min(index_of(kCrossKinds, 6, jstr(c, "cross", "off")), 2)''',
     '''std::min(cross_form_of(jstr(c, "cross", "off")), 2)''')
edit(S + "main_page.cpp", '''    // the engine's correlation forms and its signed real part stay as set; the gateway's own spectrum computes no
    // correlation (Section 51) and takes the signed real part as the real part in dB (Section 96)
    if (index_of(kCrossKinds, 6, jstr(c, "cross", "off")) < 3) jset_str(d, c, "cross", kCrossKinds[sp->cross]);''',
     '''    // the engine's signed real part stays as set; the gateway's own spectrum takes it as the real part in dB
    // (Section 96)
    if (cross_form_of(jstr(c, "cross", "off")) < 3) jset_str(d, c, "cross", cross_name_of(sp->cross));''')
edit(S + "main_page.cpp", '''        // the correlation form's delay: the peak's lag to a fraction of a frame, its height (Section 51), sought within
        // kCorrLagFraction of the lags the record gives (framework_plan.md, Section 91)
        if ((h.flags & RESF_CROSS) && (h.cross_form == 3 || h.cross_form == 4) && h.channels >= 1) {
            const double max_lag = kCorrLagFraction * static_cast<double>(h.nfft / 4);
            // kept for the take, which the peak depends on alone (Section 137)
            if (r.takes == 0 || r.kept->corr_take != r.takes) {
                r.kept->corr = meas_correlation_peak(r.spec->f32() + static_cast<size_t>(h.channels - 1) * h.points,
                                                     h.points, h.nfft / 4, h.sample_rate, max_lag);
                r.kept->corr_take = r.takes;
            }
            const MeasCorrelation mc = r.kept->corr;
            yyjson_mut_val* co = yyjson_mut_obj(d);
            jset_str(d, co, "form", kCrossKinds[h.cross_form]);
            jset_num_or_null(d, co, "lag_frames", mc.valid ? mc.lag_frames : kNaN);
            jset_num_or_null(d, co, "delay_s", mc.valid ? mc.delay_s : kNaN);
            jset_num_or_null(d, co, "peak", mc.valid ? mc.peak : kNaN);
            jset_num_or_null(d, co, "lag_limit_s", h.sample_rate > 0.0 ? max_lag / h.sample_rate : kNaN);
            jset_int(d, co, "a", h.cross_a);
            jset_int(d, co, "b", h.cross_b);
            jset_bool(d, co, "inverted", (h.flags & RESF_CROSS_INVERTED) != 0);  // channel b taken as -b (85.6)
            jset_val(d, o, "correlation", co);
        }
''', '')
edit(S + "main_page.cpp", '''    if (mstr_in(m, "cross", kCrossKinds, 6)) jset_str(d, c, "cross", mstr(m, "cross", ""));''',
     '''    if (mstr_in(m, "cross", kCrossKinds, 4)) jset_str(d, c, "cross", mstr(m, "cross", ""));''')

# ---- files.cpp: the trace "correlation" from the correlation page's averager ---------------------------------------------
edit(S + "files.cpp", '''#include "measure.h"  // meas_correlation_peak, kCorrLagFraction (the correlation's delay, Section 91)''',
     '''#include "correlation.h"  // kCorrOutput: the correlation page's signals (framework_plan.md, Section 145)
#include "measure.h"''')
edit(S + "files.cpp", '''    // a correlation row is against lag, not frequency: it is a trace of its own (trace_correlation, Section 51)
    const bool correlation = (h.flags & RESF_CROSS) != 0 && (h.cross_form == 3 || h.cross_form == 4);
    const bool cross = (h.flags & RESF_CROSS) != 0 && !correlation;''', '''    const bool cross = (h.flags & RESF_CROSS) != 0;''')
edit(S + "files.cpp", '''    const uint32_t rows = correlation ? h.channels - 1 : h.channels;''', '''    const uint32_t rows = h.channels;''')
edit(S + "files.cpp", '''// The correlation of the input pair against lag (cross forms 3 and 4, framework_plan.md Section 51): the spectrum
// result's cross row holds it from lag -nfft/4 to +nfft/4 frames; a positive lag means the second input is later.
bool trace_correlation(Trace* t) {
    const Result* r = main_files_spectrum_result();
    if (r == nullptr) return false;
    const ResultBuffer& h = r->h;
    if ((h.flags & RESF_CROSS) == 0 || (h.cross_form != 3 && h.cross_form != 4) || h.channels < 1) return false;
    const size_t n = h.points;
    const size_t have = r->values.size() / sizeof(float);
    const size_t at = static_cast<size_t>(h.channels - 1) * n;
    if (at + n > have || h.sample_rate <= 0.0) return false;
    *t = trace_new(TRACE_TIME);
    t->title = h.cross_form == 4
                   ? "Correlation of the input pair with the phase transform (only the cross-spectrum's phase), "
                     "against lag; a positive lag means the second input is later"
                   : "Correlation coefficient of the input pair against lag; a positive lag means the second input "
                     "is later";
    t->unit = "";
    t->x0 = -static_cast<double>(n / 2) / h.sample_rate;
    t->dx = 1.0 / h.sample_rate;
    t->values.assign(1, std::vector<double>(n));
    for (size_t i = 0; i < n; ++i) t->values[0][i] = r->f32()[at + i];
    t->columns = {"correlation"};
    put_str(t, "source", "engine");
    put_str(t, "form", h.cross_form == 4 ? "correlation_phat" : "correlation");
    if (h.flags & RESF_CROSS_INVERTED) put_str(t, "second_input", "inverted");  // plan Section 85.6
    put_int(t, "nfft", h.nfft);
    put_uint(t, "segments", h.segments);
    put_real(t, "sample_rate", h.sample_rate);
    // the pair (from 0, as the readout's a and b), the lags the peak is sought in, and the delay readout from this row,
    // null without a peak; the whole row stays in the file (framework_plan.md, Section 91)
    put_int(t, "a", h.cross_a);
    put_int(t, "b", h.cross_b);
    const double max_lag = kCorrLagFraction * static_cast<double>(h.nfft / 4);
    const MeasCorrelation mc =
        meas_correlation_peak(r->f32() + at, static_cast<uint32_t>(n), h.nfft / 4, h.sample_rate, max_lag);
    put_real(t, "lag_limit_s", max_lag / h.sample_rate);
    put(t, "lag_frames", mc.valid ? yyjson_mut_real(t->doc.get(), mc.lag_frames) : yyjson_mut_null(t->doc.get()));
    put(t, "delay_s", mc.valid ? yyjson_mut_real(t->doc.get(), mc.delay_s) : yyjson_mut_null(t->doc.get()));
    put(t, "peak", mc.valid ? yyjson_mut_real(t->doc.get(), mc.peak) : yyjson_mut_null(t->doc.get()));
    put(t, "settings", spectrum_settings(t->doc.get()));
    return true;
}''', '''// A correlation page's signal as the page names it: "in1", "out2" (framework_plan.md, Section 145).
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
}''')
edit(S + "files.cpp", '''        const ResultBuffer& h = main_spectrum_result()->h;
        if ((h.flags & RESF_CROSS) != 0 && (h.cross_form == 3 || h.cross_form == 4)) out.insert("correlation");
    }''', '''    }
    {
        const Result* cr = nullptr;  // the correlation page's rows (framework_plan.md, Section 145)
        if (correlation_latest(&cr)) out.insert("correlation");
    }''')

# ---- server.h / server.cpp: the view and the binary kind -----------------------------------------------------------------
edit(S + "server.h", '''    V_FILTER, V_CALIBRATION, V_PERSIST, V_SWEEP, V_READOUT, V_HISTOGRAM, V_XY_PERSIST, V_ZOOM, V_COUNT''',
     '''    V_FILTER, V_CALIBRATION, V_PERSIST, V_SWEEP, V_READOUT, V_HISTOGRAM, V_XY_PERSIST, V_ZOOM, V_CORRELATION, V_COUNT''')
edit(S + "server.cpp", '''                                         "calibration", "persist", "sweep", "readout", "histogram", "xy_persist",
                                         "zoom"};''', '''                                         "calibration", "persist", "sweep", "readout", "histogram", "xy_persist",
                                         "zoom", "correlation"};''')
edit(S + "server.cpp", '''                                         "zoom",      "zoom_rows"};''',
     '''                                         "zoom",      "zoom_rows",    "correlation"};''')

# ---- modules.h, gw_core.cpp: the part's hooks ----------------------------------------------------------------------------
edit(S + "modules.h", '''#include <string>

#include "json.h"
''', '''#include <cstdint>
#include <string>
#include <vector>

#include "json.h"

struct MeasCorrelation;  // measure.h
struct Result;           // engine_link.h
''')
edit(S + "modules.h", '''// ---- the frequency response (fra.cpp) -------------------------------------------------------------------------------------''',
     '''// ---- the correlation page and the active channels (correlation.cpp; interfaces.md, Section 41) -------------------------
void correlation_init();
bool correlation_handle(const char* kind, const Msg* m);  // correlation, active_channels
void correlation_engine_setup();   // a results mapping just found: the entries as set, again
void correlation_results_closed();
void correlation_tick();           // the entries again on a change of the streams; the newest rows to the pages
void correlation_state(yyjson_mut_doc* d, yyjson_mut_val* m);
// The newest result while entries run, for the Files page's and the REST front end's trace "correlation" (files.cpp).
bool correlation_latest(const Result** r);
// A row's automatic peak (framework_plan.md, Section 145.8): a pair's of largest magnitude within the search limit, an
// autocorrelation's largest value past its first zero crossing after lag 0.
MeasCorrelation correlation_row_peak(const float* r, uint32_t lags, uint32_t center, double fs, uint32_t nfft,
                                     uint32_t estimator, bool autoc);
// For a preset (preset.cpp): the settings as stored (null when none) and merged from a preset's section; the active
// list of the device open in a direction, and set from a preset's.
yyjson_mut_val* correlation_settings_value();
void correlation_load_settings(yyjson_val* src, std::vector<std::string>* refused);
std::vector<int64_t> correlation_active(bool input);
bool correlation_load_active(bool input, yyjson_val* channels);

// ---- the frequency response (fra.cpp) -------------------------------------------------------------------------------------''')
edit(S + "gw_core.cpp", '''    lockin_results_closed();
    zoom_results_closed();''', '''    lockin_results_closed();
    zoom_results_closed();
    correlation_results_closed();''')
edit(S + "gw_core.cpp", '''    zoom_engine_setup();
    filter_engine_setup();''', '''    zoom_engine_setup();
    correlation_engine_setup();
    filter_engine_setup();''')
edit(S + "gw_core.cpp", '''    zoom_state(d, m);
    filter_state(d, m);''', '''    zoom_state(d, m);
    correlation_state(d, m);
    filter_state(d, m);''')
edit(S + "gw_core.cpp", '''                            zoom_tick();  // the zoom runs on without a page; its rows are kept for one to come''',
     '''                            zoom_tick();  // the zoom runs on without a page; its rows are kept for one to come
                            correlation_tick();  // the entries as the streams allow; the newest rows to the pages''')
edit(S + "gw_core.cpp", '''               histogram_handle(kind, m) || zoom_handle(kind, m) ||''',
     '''               histogram_handle(kind, m) || zoom_handle(kind, m) || correlation_handle(kind, m) ||''')
edit(S + "gw_core.cpp", '''    lockin_init();
    zoom_init();''', '''    lockin_init();
    zoom_init();
    correlation_init();''')
edit(S + "gw_core.cpp", '''static int r_fra(mg_connection* c, void*) { return page_file(c, "fra.html"); }''',
     '''static int r_fra(mg_connection* c, void*) { return page_file(c, "fra.html"); }
static int r_correlation(mg_connection* c, void*) { return page_file(c, "correlation.html"); }''')
edit(S + "gw_core.cpp", '''    server_route("/fra$", r_fra);''', '''    server_route("/fra$", r_fra);
    server_route("/correlation$", r_correlation);''')

# ---- state_defaults.inc: the store's defaults ----------------------------------------------------------------------------
edit(S + "state_defaults.inc", '''      R"json("accent_source":"UISettings",)json"''', '''      R"json("accent_source":"UISettings",)json"
      R"json("active":{"input_device":"","inputs":[],"output_device":"","outputs":[]},)json"
      R"json("active_channels":null,)json"''')
edit(S + "state_defaults.inc", '''      R"json("counters_message":"",)json"''', '''      R"json("correlation":{)json"
        R"json("complete":false,"entries_dropped":0,"entries_running":0,"generation":0,"held":false,)json"
        R"json("level":"ok","max_entries":0,"message":"","state":"off")json"
      R"json(},)json"
      R"json("correlation_settings":null,)json"
      R"json("counters_message":"",)json"''')


# ---- preset.cpp: the section "correlation" and each direction's active channels (Section 145.13) --------------------------
edit(S + "preset.cpp", """                                 {"impedance", "Impedance"}};""",
     """                                 {"impedance", "Impedance"},
                                 {"correlation", "Correlation"}};""")
edit(S + "preset.cpp", """        jset_val(d, s, "input", o);""",
     """        // the device's active channels as the gateway holds them (framework_plan.md, Section 145.13)
        if (yyjson_val* l = st("/active/inputs"); l && yyjson_is_arr(l)) jset_val(d, o, "active", jcopy_imm(d, l));
        jset_val(d, s, "input", o);""")
edit(S + "preset.cpp", """        jset_val(d, s, "output", o);""",
     """        if (yyjson_val* l = st("/active/outputs"); l && yyjson_is_arr(l)) jset_val(d, o, "active", jcopy_imm(d, l));
        jset_val(d, s, "output", o);""")
edit(S + "preset.cpp", """V sec_impedance(D d, const State& st) {""",
     """// The correlation page's settings as the gateway holds them (framework_plan.md, Section 145; interfaces.md, Section
// 41.3), its entries' signals named "in<k>" and "out<k>" from 1.
V sec_correlation(D d, const State& st) {
    yyjson_val* w = st("/correlation_settings");
    if (!w || !yyjson_is_obj(w)) return nullptr;
    V s = yyjson_mut_obj(d);
    keys(d, s, w, {"nfft", "estimator", "overlap", "average", "length_by", "count", "seconds", "reject_overload",
                   "offset", "entries"});
    return s;
}

V sec_impedance(D d, const State& st) {""")
edit(S + "preset.cpp", """                          {"fra", sec_fra}, {"sweeps", sec_sweeps}, {"impedance", sec_impedance}};""",
     """                          {"fra", sec_fra}, {"sweeps", sec_sweeps}, {"impedance", sec_impedance},
                          {"correlation", sec_correlation}};""")
edit(S + "preset.cpp", """            unknown("audio_interface", want, {"name", "mode", "rate", "buffer"}, std::string("the ") + dir);""",
     """            unknown("audio_interface", want, {"name", "mode", "rate", "buffer", "active"}, std::string("the ") + dir);""")
edit(S + "preset.cpp", """        if (yyjson_val* a = section("audio_interface")) load_audio(a);""",
     """        if (yyjson_val* a = section("audio_interface")) {
            load_audio(a);
            load_active(a);  // after the streams, so that every later item is checked against the list (Section 145.13)
        }""")
edit(S + "preset.cpp", """        if (yyjson_val* x = section("impedance"); x || (paths_ && get(paths_, "impedance_set"))) load_impedance(x);""",
     """        if (yyjson_val* x = section("impedance"); x || (paths_ && get(paths_, "impedance_set"))) load_impedance(x);
        if (yyjson_val* x = section("correlation")) load_correlation(x);""")
edit(S + "preset.cpp", """    void load_impedance(yyjson_val* x) {""",
     """    // Each direction's active channels (framework_plan.md, Section 145.13): set for the device open, when it is the
    // device the preset names.
    void load_active(yyjson_val* a) {
        for (const char* dir : {"input", "output"}) {
            yyjson_val* want = get(a, dir);
            yyjson_val* list = want && yyjson_is_obj(want) ? get(want, "active") : nullptr;
            if (!list) continue;
            const bool in = std::strcmp(dir, "input") == 0;
            const State st;
            yyjson_val* cur = st(in ? "/input" : "/output");
            const std::string open =
                cur ? (on_asio(cur) ? str(get(cur, "device_id")).substr(5) : str(get(cur, "device"))) : "";
            std::string how;
            std::vector<std::string> others;
            if (open.empty() || preset_match_device(str(get(want, "name")), {open}, &how, &others) != 0) {
                skip("audio_interface", std::string("the ") + dir + "'s active channels: its device is not open");
                continue;
            }
            if (!correlation_load_active(in, list)) {
                skip("audio_interface", std::string("the ") + dir + "'s active channels: a list of channels from 1");
                continue;
            }
            std::string chs;
            size_t i, n;
            yyjson_val* v;
            yyjson_arr_foreach(list, i, n, v) { chs += (chs.empty() ? "" : ", ") + std::to_string(inum(v, 0)); }
            add("audio_interface", "set", std::string("Audio interface: the ") + dir + "'s active channels " +
                                              (chs.empty() ? std::string("none") : chs));
        }
    }
    // The correlation page's settings (framework_plan.md, Section 145): merged as a page's, a field refused named.
    void load_correlation(yyjson_val* x) {
        unknown("correlation", x, {"nfft", "estimator", "overlap", "average", "length_by", "count", "seconds",
                                   "reject_overload", "offset", "entries"});
        std::vector<std::string> refused;
        correlation_load_settings(x, &refused);
        for (const std::string& r : refused) note("correlation", "the field " + r + " was refused and kept as it was");
        done("correlation", 1);
    }
    void load_impedance(yyjson_val* x) {""")


# ---- gateway/checks/main_check.cpp: the peak rule over a range of lags (measure.h) ---------------------------------------
_OLD_PEAK = '    // The correlation readout\'s peak (Section 51): a parabola through the largest point and its neighbours finds the\n    // vertex of a sampled parabola exactly; lags count from the centre index, a positive lag meaning the second input\n    // is later.\n    {\n        const double fs = 48000.0;\n        const uint32_t nr = 201, centre = 100;\n        for (double lag : {37.3, -12.75, 0.0}) {\n            std::vector<float> r(nr);\n            for (uint32_t k = 0; k < nr; ++k) {\n                const double dk = static_cast<double>(k) - centre - lag;\n                r[k] = static_cast<float>(std::max(0.8 - 0.01 * dk * dk, -0.2));\n            }\n            const MeasCorrelation m = meas_correlation_peak(r.data(), nr, centre, fs, 1e9);  // the whole row\n            const std::string nm = "correlation peak of a parabola at lag " + num_text(lag);\n            check_num(nm + ": valid", m.valid ? 1.0 : 0.0, 1.0, 0);\n            check_num(nm + ": lag (frames)", m.lag_frames, lag, 1e-5);\n            check_num(nm + ": delay (s)", m.delay_s, lag / fs, 1e-5 / fs);\n            check_num(nm + ": peak", m.peak, 0.8, 1e-6);\n        }\n        // An inverted pair (plan Section 85.6): the value of largest magnitude is the negative parabola\'s vertex, and\n        // the height keeps its sign.\n        for (double lag : {37.3, -12.75}) {\n            std::vector<float> r(nr);\n            for (uint32_t k = 0; k < nr; ++k) {\n                const double dk = static_cast<double>(k) - centre - lag;\n                r[k] = static_cast<float>(-std::max(0.8 - 0.01 * dk * dk, -0.2));\n            }\n            const MeasCorrelation m = meas_correlation_peak(r.data(), nr, centre, fs, 1e9);\n            const std::string nm = "correlation peak of a negative parabola at lag " + num_text(lag);\n            check_num(nm + ": valid", m.valid ? 1.0 : 0.0, 1.0, 0);\n            check_num(nm + ": lag (frames)", m.lag_frames, lag, 1e-5);\n            check_num(nm + ": peak, negative", m.peak, -0.8, 1e-6);\n        }\n        std::vector<float> zero(nr, 0.0f);\n        check_num("correlation peak of a row of zeros: valid (0 = no)",\n                  meas_correlation_peak(zero.data(), nr, centre, fs, 1e9).valid ? 1.0 : 0.0, 0.0, 0);\n        std::vector<float> edge(nr, 0.0f);\n        edge[0] = 1.0f;\n        const MeasCorrelation e = meas_correlation_peak(edge.data(), nr, centre, fs, 1e9);\n        check_num("correlation peak at the first lag: lag (frames, no interpolation)", e.lag_frames, -100.0, 0);\n        // The lags sought (framework_plan.md, Section 91): artifacts of larger magnitude at the row\'s edges, beyond\n        // 0.7 of its 100 lags each side, are left out, and the peak inside is found as before; over the whole row the\n        // larger artifact wins.\n        std::vector<float> art(nr);\n        for (uint32_t k = 0; k < nr; ++k) {\n            const double dk = static_cast<double>(k) - centre - 20.4;\n            art[k] = static_cast<float>(std::max(0.6 - 0.01 * dk * dk, -0.2));\n        }\n        art[0] = 0.95f;        // lag -100\n        art[nr - 1] = -0.99f;  // lag +100\n        const MeasCorrelation in = meas_correlation_peak(art.data(), nr, centre, fs, kCorrLagFraction * 100.0);\n        check_num("correlation peak within 0.7 of the lags, artifacts at the edges: lag (frames)", in.lag_frames, 20.4,\n                  1e-5);\n        check_num("  its height", in.peak, 0.6, 1e-6);\n        const MeasCorrelation all = meas_correlation_peak(art.data(), nr, centre, fs, 1e9);\n        check_num("  over the whole row, the artifact at lag +100 instead (frames)", all.lag_frames, 100.0, 0);\n        // a magnitude still rising at the limit: the value there, no parabola reaching past it\n        std::vector<float> ramp(nr);\n        for (uint32_t k = 0; k < nr; ++k) ramp[k] = 0.001f * static_cast<float>(k);\n        const MeasCorrelation lim = meas_correlation_peak(ramp.data(), nr, centre, fs, 70.0);\n        check_num("correlation rising at the limit of 70 lags: lag (frames, no interpolation)", lim.lag_frames, 70.0,\n                  0);\n        check_num("  its height, the value there", lim.peak, 0.170, 1e-6);\n        check_num("correlation within a limit below one lag: lag 0 only (frames)",\n                  meas_correlation_peak(art.data(), nr, centre, fs, 0.5).lag_frames, 0.0, 0);\n    }\n'
_NEW_PEAK = (_OLD_PEAK.replace("    // The correlation readout's peak (Section 51):",
                               "    // The correlation peak (Sections 51, 145.8):")
             .replace("    {\n        const double fs = 48000.0;",
                      "    {\n        auto meas_correlation_peak = [](const float* r, uint32_t n, uint32_t c, double fs, double lim) {\n"
                      "            return meas_correlation_peak_range(r, n, c, fs, -lim, lim, false);\n        };\n"
                      "        const double fs = 48000.0;", 1)
             .replace("kCorrLagFraction * 100.0", "kCorrSearchFraction * 100.0")
             .replace("meas_correlation_peak(art.data(), nr, centre, fs, 0.5).lag_frames, 0.0, 0);\n    }\n",
                      "meas_correlation_peak(art.data(), nr, centre, fs, 0.5).lag_frames, 0.0, 0);\n"
                      "        // a range of lags on one side, and the largest value instead of the largest magnitude (an\n"
                      "        // autocorrelation's echo past its first zero crossing, Section 145.8)\n"
                      "        const MeasCorrelation one = meas_correlation_peak_range(art.data(), nr, centre, fs, 10.0, 60.0, false);\n"
                      "        check_num(\"correlation peak within lags 10 to 60: lag (frames)\", one.lag_frames, 20.4, 1e-5);\n"
                      "        check_num(\"a ramp within lags -50 to -20: the edge's lag, no parabola past it (frames)\",\n"
                      "                  meas_correlation_peak_range(ramp.data(), nr, centre, fs, -50.0, -20.0, false).lag_frames, -20.0, 0);\n"
                      "        std::vector<float> echo(nr, 0.0f);\n"
                      "        echo[centre + 10] = -0.9f;  // a trough larger in magnitude\n"
                      "        echo[centre + 40] = 0.5f;   // the echo\n"
                      "        const MeasCorrelation pos = meas_correlation_peak_range(echo.data(), nr, centre, fs, 1.0, 70.0, true);\n"
                      "        check_num(\"largest value past a deeper trough: lag (frames)\", pos.lag_frames, 40.0, 0);\n"
                      "        check_num(\"  its height\", pos.peak, 0.5, 1e-6);\n"
                      "        check_num(\"largest magnitude there instead: the trough's lag (frames)\",\n"
                      "                  meas_correlation_peak_range(echo.data(), nr, centre, fs, 1.0, 70.0, false).lag_frames, 10.0, 0);\n"
                      "        std::vector<float> neg(nr, -0.1f);\n"
                      "        check_num(\"no value above zero, largest value sought: valid (0 = no)\",\n"
                      "                  meas_correlation_peak_range(neg.data(), nr, centre, fs, 1.0, 70.0, true).valid ? 1.0 : 0.0, 0.0, 0);\n"
                      "    }\n"))
edit("gateway/checks/main_check.cpp", _OLD_PEAK, _NEW_PEAK)
edit("gateway/checks/main_check.cpp", '''#include "arb_table.h"
''', '''#include "arb_table.h"
#include "correlation.h"  // kCorrSearchFraction (framework_plan.md, Section 145.17)
''')

# ---- gateway/checks/files_check.cpp, preset_check.cpp: no correlation from the spectrum; the active lists saved ----------
edit("gateway/checks/files_check.cpp", """    const Reply r = http(port, "GET", "/api/trace/correlation.csv");
    check_int("correlation.csv: HTTP status", r.status, 200);
    if (r.status != 200) return;""", """    const Reply r = http(port, "GET", "/api/trace/correlation.csv");
    // the spectrum's correlation forms are gone (framework_plan.md, Section 145.9): the trace "correlation" is the
    // correlation page's alone (correlation_check.cpp), and a spectrum holding form 3 gives none
    check_int("correlation.csv of a spectrum marked with the old form 3: HTTP status", r.status, 404);
    if (r.status != 200) return;""")
edit("gateway/checks/files_check.cpp", """    check_int("  correlation.csv of the held copy: HTTP status", http(port, "GET", "/api/trace/correlation.csv").status,
              200);""", """    check_int("  correlation.csv of the held copy: HTTP status (the correlation page's alone)",
              http(port, "GET", "/api/trace/correlation.csv").status, 404);""")
edit("gateway/checks/preset_check.cpp", """               jfield(r, "/sections/audio_interface/input"),
               R"({"name":"TOPPING Pro USB Audio Device","mode":"asio","rate":192000,"buffer":256})");
    check_text("  the output the same", jfield(r, "/sections/audio_interface/output"),
               R"({"name":"TOPPING Pro USB Audio Device","mode":"asio","rate":192000,"buffer":256})");""",
     """               jfield(r, "/sections/audio_interface/input"),
               R"({"name":"TOPPING Pro USB Audio Device","mode":"asio","rate":192000,"buffer":256,"active":[1,2]})");
    check_text("  the output the same, with its active channels (Section 145.13)",
               jfield(r, "/sections/audio_interface/output"),
               R"({"name":"TOPPING Pro USB Audio Device","mode":"asio","rate":192000,"buffer":256,"active":[1,2]})");""")


def apply(root):
    root = Path(root)
    done, already = 0, 0
    cache = {}
    for path, old, new in E:
        if path not in cache:
            raw = (root / path).read_bytes().decode("utf-8")
            cache[path] = [raw, "\r\n" in raw]
        text = cache[path][0].replace("\r\n", "\n")
        n = text.count(old)
        if old in new:  # an insertion keeps its anchor: made already when the new text is there
            state = "made" if text.count(new) == 1 else "make" if n == 1 else "bad"
        else:  # a replacement or a removal: to make while the old text is there
            state = "make" if n == 1 else "made" if (not new or text.count(new) >= 1) else "bad"
        if state == "made":
            already += 1
        elif state == "make":
            text = text.replace(old, new)
            done += 1
        else:
            raise SystemExit(f"{path}: the anchor is there {n} times: {old[:70]!r}")
        cache[path][0] = text
    for path, (text, crlf) in cache.items():
        (root / path).write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print(f"{done} replacements made, {already} found made already, in {len(cache)} files")


if __name__ == "__main__":
    apply(sys.argv[1])
