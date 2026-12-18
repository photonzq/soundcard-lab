"""The main page's correlation (delay) within 0.7 of the lags the record gives, and the delay in the snapshot
(framework_plan.md, Section 91; the user: "the correlation display in the side bar and the peak finding shall be limited
into 0.7x current range, to exclude artifacts on the edges", "current range means the length of the record used for
computing this", and "the snapshot should save the cross-correlation function and the delay readout if available"; their
choices: +-0.7 N/4, the whole row saved with the limit noted, the delay in the correlation trace's header):
- gateway/src/measure.h, measure.cpp: kCorrLagFraction = 0.7; meas_correlation_peak seeks the peak among the lags within
  max_lag frames, and fits the parabola only at a local maximum;
- gateway/src/main_page.cpp: the readout's peak sought within 0.7 N/4, and its limit as correlation.lag_limit_s;
- gateway/src/files.cpp: the correlation trace's header gains the pair (a, b), lag_limit_s and the delay readout
  (lag_frames, delay_s, peak; null without a peak); the whole row stays;
- frontend/web/app.js: the plot's Whole range is +-0.7 N/4, the shorter lag ranges within it, and no lag beyond it drawn;
- gateway/checks/main_check.cpp: the calls with the whole row; an artifact beyond the limit left out; no parabola at the
  limit when the neighbour beyond is larger;
- gateway/checks/files_check.cpp: the spectrum slot holds 33 points; the correlation trace's CSV with its header.
Usage: python edit_corr_lag_limit.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            raise SystemExit(f"{rel}: {s.count(old)} occurrences of {old[:70]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(rel, "edited;", "CRLF" if crlf else "LF")


edit("gateway/src/measure.h", [
    ("""// The peak of a correlation against lag (values r[0 .. n-1], value i at lag i - center frames): its lag to a fraction
// of a frame by a parabola through the value of largest magnitude and its neighbours, the delay lag / fs, and the
// parabola's height with the peak's sign, negative when one input inverts the other (Section 51; plan Section 85.6).
// Not valid for a row that is zero throughout.
struct MeasCorrelation {
    bool valid;
    double lag_frames, delay_s, peak;
};
MeasCorrelation meas_correlation_peak(const float* r, uint32_t n, uint32_t center, double fs);""",
     """// The peak of a correlation against lag (values r[0 .. n-1], value i at lag i - center frames), sought among the lags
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
constexpr double kCorrLagFraction = 0.7;"""),
])

edit("gateway/src/measure.cpp", [
    ("""MeasCorrelation meas_correlation_peak(const float* r, uint32_t n, uint32_t center, double fs) {
    MeasCorrelation m = {false, kNaN, kNaN, kNaN};
    if (r == nullptr || n < 3 || !(fs > 0)) return m;
    // the value of largest magnitude: an input that inverts the other gives a negative peak at the true lag (plan
    // Section 85.3); the parabola is fitted to s r, s the peak's sign, and the height keeps the sign
    uint32_t i = 0;
    for (uint32_t k = 1; k < n; ++k)
        if (std::fabs(r[k]) > std::fabs(r[i])) i = k;
    if (!(std::fabs(r[i]) > 0.0f)) return m;
    const double s = r[i] < 0.0f ? -1.0 : 1.0;
    double delta = 0.0, peak = s * r[i];
    if (i > 0 && i + 1 < n) {
        const double a = s * r[i - 1], b = s * r[i], c = s * r[i + 1], den = a - 2.0 * b + c;
        if (den < 0.0) {""",
     """MeasCorrelation meas_correlation_peak(const float* r, uint32_t n, uint32_t center, double fs, double max_lag) {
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
    const double s = r[i] < 0.0f ? -1.0 : 1.0;
    double delta = 0.0, peak = s * r[i];
    if (i > 0 && i + 1 < n) {
        const double a = s * r[i - 1], b = s * r[i], c = s * r[i + 1], den = a - 2.0 * b + c;
        // a local maximum only: at the limit, a larger neighbour beyond it would carry the fit outside the lags sought
        if (den < 0.0 && b >= a && b >= c) {"""),
])

edit("gateway/src/main_page.cpp", [
    ("""        // the correlation form's delay: the peak's lag to a fraction of a frame, its height (Section 51)
        if ((h.flags & RESF_CROSS) && (h.cross_form == 3 || h.cross_form == 4) && h.channels >= 1) {
            const MeasCorrelation mc = meas_correlation_peak(g_spec_res.f32() + static_cast<size_t>(h.channels - 1) * h.points,
                                                             h.points, h.nfft / 4, h.sample_rate);""",
     """        // the correlation form's delay: the peak's lag to a fraction of a frame, its height (Section 51), sought within
        // kCorrLagFraction of the lags the record gives (framework_plan.md, Section 91)
        if ((h.flags & RESF_CROSS) && (h.cross_form == 3 || h.cross_form == 4) && h.channels >= 1) {
            const double max_lag = kCorrLagFraction * static_cast<double>(h.nfft / 4);
            const MeasCorrelation mc = meas_correlation_peak(g_spec_res.f32() + static_cast<size_t>(h.channels - 1) * h.points,
                                                             h.points, h.nfft / 4, h.sample_rate, max_lag);"""),
    ("""            jset_num_or_null(d, co, "peak", mc.valid ? mc.peak : kNaN);
            jset_int(d, co, "a", h.cross_a);""",
     """            jset_num_or_null(d, co, "peak", mc.valid ? mc.peak : kNaN);
            jset_num_or_null(d, co, "lag_limit_s", h.sample_rate > 0.0 ? max_lag / h.sample_rate : kNaN);
            jset_int(d, co, "a", h.cross_a);"""),
])

edit("gateway/src/files.cpp", [
    ("""#include "main_page.h"
#include "preset.h"
#include "meters.h"
""", """#include "main_page.h"
#include "measure.h"  // meas_correlation_peak, kCorrLagFraction (the correlation's delay, Section 91)
#include "preset.h"
#include "meters.h"
"""),
    ("""    put_int(t, "nfft", h.nfft);
    put_uint(t, "segments", h.segments);
    put_real(t, "sample_rate", h.sample_rate);
    put(t, "settings", spectrum_settings(t->doc.get()));
    return true;
}""",
     """    put_int(t, "nfft", h.nfft);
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
}"""),
])

edit("frontend/web/app.js", [
    ("""function drawCorrelation() {
    const P = corrPlot, c = P.ctx;
    if (!P.visible) return;  // the box folded, or a form that is not a correlation
    P.begin();
    const f = specFrame, rate = inputRate();
    const row = f && (f.flags & FLAG_CROSS) && corrShown() ? f.channels - 1 : -1;
    const n = row >= 0 ? f.points : 0, half = (n - 1) / 2;
    const whole = n > 1 && rate > 0 ? half / rate : 0.01;""",
     """// The correlation from a record of N frames holds the lags -N/4 to +N/4; the plot, as the gateway's peak search, stops
// at this fraction of them, the edges carrying artifacts (framework_plan.md, Section 91; gateway/src/measure.h,
// kCorrLagFraction).
const CORR_LAG_FRACTION = 0.7;

function drawCorrelation() {
    const P = corrPlot, c = P.ctx;
    if (!P.visible) return;  // the box folded, or a form that is not a correlation
    P.begin();
    const f = specFrame, rate = inputRate();
    const row = f && (f.flags & FLAG_CROSS) && corrShown() ? f.channels - 1 : -1;
    const n = row >= 0 ? f.points : 0, half = (n - 1) / 2;
    const limit = CORR_LAG_FRACTION * half;  // frames
    const whole = n > 1 && rate > 0 ? limit / rate : 0.01;"""),
    ("""        // the lags in the view, from the one at or left of its left edge to the one at or right of its right edge
        const j0 = Math.max(0, Math.floor(half + x0 * rate)), j1 = Math.min(n - 1, Math.ceil(half + x1 * rate));""",
     """        // the lags in the view, from the one at or left of its left edge to the one at or right of its right edge, none
        // beyond the limit (a view kept from a longer record may reach past it)
        const j0 = Math.max(0, Math.ceil(half - limit - 1e-9), Math.floor(half + x0 * rate));
        const j1 = Math.min(n - 1, Math.floor(half + limit + 1e-9), Math.ceil(half + x1 * rate));"""),
])

edit("gateway/checks/main_check.cpp", [
    ("""            const MeasCorrelation m = meas_correlation_peak(r.data(), nr, centre, fs);
            const std::string nm = "correlation peak of a parabola at lag " + num_text(lag);""",
     """            const MeasCorrelation m = meas_correlation_peak(r.data(), nr, centre, fs, 1e9);  // the whole row
            const std::string nm = "correlation peak of a parabola at lag " + num_text(lag);"""),
    ("""            const MeasCorrelation m = meas_correlation_peak(r.data(), nr, centre, fs);
            const std::string nm = "correlation peak of a negative parabola at lag " + num_text(lag);""",
     """            const MeasCorrelation m = meas_correlation_peak(r.data(), nr, centre, fs, 1e9);
            const std::string nm = "correlation peak of a negative parabola at lag " + num_text(lag);"""),
    ("""                  meas_correlation_peak(zero.data(), nr, centre, fs).valid ? 1.0 : 0.0, 0.0, 0);
        std::vector<float> edge(nr, 0.0f);
        edge[0] = 1.0f;
        const MeasCorrelation e = meas_correlation_peak(edge.data(), nr, centre, fs);
        check_num("correlation peak at the first lag: lag (frames, no interpolation)", e.lag_frames, -100.0, 0);
    }""",
     """                  meas_correlation_peak(zero.data(), nr, centre, fs, 1e9).valid ? 1.0 : 0.0, 0.0, 0);
        std::vector<float> edge(nr, 0.0f);
        edge[0] = 1.0f;
        const MeasCorrelation e = meas_correlation_peak(edge.data(), nr, centre, fs, 1e9);
        check_num("correlation peak at the first lag: lag (frames, no interpolation)", e.lag_frames, -100.0, 0);
        // The lags sought (framework_plan.md, Section 91): artifacts of larger magnitude at the row's edges, beyond
        // 0.7 of its 100 lags each side, are left out, and the peak inside is found as before; over the whole row the
        // larger artifact wins.
        std::vector<float> art(nr);
        for (uint32_t k = 0; k < nr; ++k) {
            const double dk = static_cast<double>(k) - centre - 20.4;
            art[k] = static_cast<float>(std::max(0.6 - 0.01 * dk * dk, -0.2));
        }
        art[0] = 0.95f;        // lag -100
        art[nr - 1] = -0.99f;  // lag +100
        const MeasCorrelation in = meas_correlation_peak(art.data(), nr, centre, fs, kCorrLagFraction * 100.0);
        check_num("correlation peak within 0.7 of the lags, artifacts at the edges: lag (frames)", in.lag_frames, 20.4,
                  1e-5);
        check_num("  its height", in.peak, 0.6, 1e-6);
        const MeasCorrelation all = meas_correlation_peak(art.data(), nr, centre, fs, 1e9);
        check_num("  over the whole row, the artifact at lag +100 instead (frames)", all.lag_frames, 100.0, 0);
        // a magnitude still rising at the limit: the value there, no parabola reaching past it
        std::vector<float> ramp(nr);
        for (uint32_t k = 0; k < nr; ++k) ramp[k] = 0.001f * static_cast<float>(k);
        const MeasCorrelation lim = meas_correlation_peak(ramp.data(), nr, centre, fs, 70.0);
        check_num("correlation rising at the limit of 70 lags: lag (frames, no interpolation)", lim.lag_frames, 70.0,
                  0);
        check_num("  its height, the value there", lim.peak, 0.170, 1e-6);
        check_num("correlation within a limit below one lag: lag 0 only (frames)",
                  meas_correlation_peak(art.data(), nr, centre, fs, 0.5).lag_frames, 0.0, 0);
    }"""),
])

edit("gateway/checks/files_check.cpp", [
    ("""                                       {RES_SPECTRUM, 0, 3, 8, "spectrum"},""",
     """                                       {RES_SPECTRUM, 0, 3, 33, "spectrum"},  // 33: the correlation's row"""),
    ("""static void close_parts(Mappings* mp) {""",
     """// The correlation's trace (framework_plan.md, Section 91): the whole row against lag, and in its header the pair, the
// lags the peak is sought in (0.7 of the record's N/4 each side) and the delay readout, artifacts beyond them left out.
// Run last: it replaces the spectrum the other checks read.
static void check_correlation_trace(int port, Mappings* mp) {
    const double fs = 48000.0;
    const uint32_t nfft = 64, n = nfft / 2 + 1, centre = nfft / 4;  // 33 lags, -16 to +16 frames
    ResultBuffer* b = results_begin(mp->results.base, 1);
    b->kind = RES_SPECTRUM;
    b->channels = 3;
    b->points = n;
    b->flags = RESF_CROSS;
    b->cross_form = 3;
    b->cross_a = 0;
    b->cross_b = 1;
    b->x0 = 0.0;
    b->dx = fs / nfft;
    b->nfft = nfft;
    b->window = 1;
    b->segments = 4;
    b->enbw_bins = 1.5;
    b->sample_rate = fs;
    float* v = results_values(b);
    for (uint32_t i = 0; i < 2 * n; ++i) v[i] = 1e-6f;  // the two channels' rows
    float* row = v + 2 * n;
    for (uint32_t i = 0; i < n; ++i) {
        const double dk = static_cast<double>(i) - centre - 5.3;
        row[i] = static_cast<float>(std::max(0.6 - 0.01 * dk * dk, -0.2));
    }
    row[0] = 0.9f;        // lag -16, beyond 0.7 x 16 = 11.2
    row[n - 1] = -0.95f;  // lag +16
    results_publish(mp->results.base, 1, b);
    gw_lock();
    main_send_traces();
    gw_unlock();
    const Reply r = http(port, "GET", "/api/trace/correlation.csv");
    check_int("correlation.csv: HTTP status", r.status, 200);
    if (r.status != 200) return;
    const CsvText c = csv_parse(r.body);
    check_int("correlation.csv: the whole row kept, from lag -16 to +16 (rows)", static_cast<int64_t>(c.rows.size()),
              n);
    check_num("correlation.csv: the first row's lag (s)", c.rows.empty() ? NAN : c.rows[0][0], -16.0 / fs, 1e-12);
    check_num("correlation.csv: lag_limit_s, 0.7 x 16 frames (s)", info_num(c, "lag_limit_s"), 11.2 / fs, 1e-12);
    check_num("correlation.csv: the delay readout's lag_frames, the parabola's, not an edge's",
              info_num(c, "lag_frames"), 5.3, 1e-4);
    check_num("correlation.csv: delay_s", info_num(c, "delay_s"), 5.3 / fs, 1e-4 / fs);
    check_num("correlation.csv: peak", info_num(c, "peak"), 0.6, 1e-5);
    check_num("correlation.csv: the pair, a", info_num(c, "a"), 0.0, 0.0);
    check_num("correlation.csv: the pair, b", info_num(c, "b"), 1.0, 0.0);
}

static void close_parts(Mappings* mp) {"""),
    ("""        check_int("an overwritten scope trace: HTTP status", http(port, "GET", "/api/trace/scope.csv").status, 404);
        close_parts(&mp);""",
     """        check_int("an overwritten scope trace: HTTP status", http(port, "GET", "/api/trace/scope.csv").status, 404);
        check_correlation_trace(port, &mp);
        close_parts(&mp);"""),
])
