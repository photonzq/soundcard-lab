// The sweeper's pure functions (sweep_calc.h): a port of the first part of frontend/scm_client/sweeper.py.
#include "sweep_calc.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <limits>
#include <memory>
#include <mutex>

#include "engine_link.h"
#include "fft.h"
#include "processing.h"

static const double kNaN = std::numeric_limits<double>::quiet_NaN();
static const double kPi = 3.14159265358979323846;

const char* const kSweepStimuli[STIM_COUNT] = {"tone", "smpte", "din", "aes17", "ccif"};

int sweep_stimulus_code(const std::string& name) {
    for (int i = 0; i < STIM_COUNT; ++i)
        if (name == kSweepStimuli[i]) return i;
    return -1;
}

std::string sweep_fmt_g(double v, int prec) {
    if (std::isnan(v)) return "nan";
    if (std::isinf(v)) return v > 0 ? "inf" : "-inf";
    char buf[64];
    std::snprintf(buf, sizeof(buf), "%.*g", prec, v);
    return buf;
}

double sweep_py_mod(double x, double m) {
    // CPython's float_rem: the C remainder moved to the divisor's sign, a zero result with the divisor's sign
    double r = std::fmod(x, m);
    if (r != 0.0) {
        if ((m < 0) != (r < 0)) r += m;
    } else {
        r = std::copysign(0.0, m);
    }
    return r;
}

// ---- the block's spectrum ------------------------------------------------------------------------------------------

// engine/src/spectrum.cpp's 7-term Blackman-Harris coefficients, whose source is A. Kapitanov,
// https://github.com/hukenovs/blackman_harris_win, README.md at commit c40ce8078ebe962a15b3f82b6f933950a98685b7,
// lines 45 to 51. Not Albrecht's minimum-sidelobe window (ICASSP 2001, Table 1): Albrecht credits "the 7-term
// Blackman-Harris window" to O. M. Solomon Jr., IEEE Trans. Instrum. Meas. 43(2), 194-199 (1994),
// doi:10.1109/19.293419, which was not read (framework_plan.md, Section 63).
static const double kBh7[7] = {0.27105140069342, 0.43329793923448, 0.21812299954311, 0.06592544638803,
                               0.01081174209837, 0.00077658482522, 0.00001388721735};

void sweep_window(size_t n, std::vector<double>* w) {
    w->assign(n, 0.0);
    for (size_t i = 0; i < n; ++i) {
        const double x = 2.0 * kPi * static_cast<double>(i) / static_cast<double>(n);
        double s = 0.0;  // Python's sum over k, in the same order
        for (int k = 0; k < 7; ++k) s += ((k % 2) ? -1.0 : 1.0) * kBh7[k] * std::cos(k * x);
        (*w)[i] = s;
    }
}

// The window of the last length asked for, with its sum and the sum of its squares (taken in the order the blocks'
// spectra took them), kept for the next block of that length: the Calibration page's reading measures up to ten blocks
// of one length in a row, 6.7 million cosines a window at 5 s and 192 kHz (performance_review.md, "Suggested
// optimizations", C23). Shared by the threads that measure; the mutex is held only to look it up or replace it.
struct SweepWindowSums {
    std::vector<double> w;
    double s = 0.0, s2 = 0.0;
};

static std::shared_ptr<const SweepWindowSums> sweep_window_for(size_t n) {
    static std::mutex mu;
    static std::shared_ptr<const SweepWindowSums> last;
    {
        std::lock_guard<std::mutex> lock(mu);
        if (last != nullptr && last->w.size() == n) return last;
    }
    auto made = std::make_shared<SweepWindowSums>();
    sweep_window(n, &made->w);
    for (size_t i = 0; i < n; ++i) {
        made->s += made->w[i];
        made->s2 += made->w[i] * made->w[i];
    }
    std::lock_guard<std::mutex> lock(mu);
    last = made;
    return made;
}

void sweep_power_spectrum(const double* x, size_t n, std::vector<double>* p, double* enbw) {
    const std::shared_ptr<const SweepWindowSums> ws = sweep_window_for(n);
    const std::vector<double>& w = ws->w;
    const double s = ws->s, s2 = ws->s2;
    double mean = 0.0;
    for (size_t i = 0; i < n; ++i) mean += x[i];
    mean = n ? mean / static_cast<double>(n) : 0.0;
    const size_t bins = n / 2 + 1;
    p->assign(bins, 0.0);
    *enbw = n ? static_cast<double>(n) * s2 / (s * s) : 0.0;
    if (n == 0) return;
    std::vector<double> in(n), out(2 * bins), work(n);
    for (size_t i = 0; i < n; ++i) in[i] = (x[i] - mean) * w[i];
    FftRealD* plan = fft_plan_d(static_cast<uint32_t>(n));
    if (plan == nullptr || fft_reald_forward(plan, in.data(), out.data(), work.data()) != 0) return;
    for (size_t k = 0; k < bins; ++k) {
        const double re = out[2 * k], im = out[2 * k + 1];
        (*p)[k] = 2.0 * (re * re + im * im) / (s * s);
    }
    (*p)[0] *= 0.5;
    if (n % 2 == 0) (*p)[bins - 1] *= 0.5;
}

bool sweep_measure_point(const double* x, size_t n, double fs, double freq_hz, double f_lo, double f_hi,
                         int harmonics, MeasSpectrum* out) {
    std::vector<double> p;
    double enbw = 0.0;
    sweep_power_spectrum(x, n, &p, &enbw);
    *out = meas_spectrum(p.data(), static_cast<uint32_t>(p.size()), fs, static_cast<double>(n), enbw, kSweepLobe, f_lo,
                         f_hi, harmonics);
    if (!out->valid) return false;
    if (std::fabs(out->f1_hz - freq_hz) > 2 * kSweepLobe * fs / static_cast<double>(n)) return false;
    return true;
}

// ---- the steps -----------------------------------------------------------------------------------------------------

bool sweep_level_list(double start, double stop, double step, std::vector<double>* out, std::string* err) {
    out->clear();
    if (!std::isfinite(start) || !std::isfinite(stop)) {
        *err = "the levels must be numbers";
        return false;
    }
    if (start > stop) {
        *err = "the start level must not lie above the stop level";
        return false;
    }
    if (stop > kSweepLevelMax) {
        *err = "the levels must lie at or below " + sweep_fmt_g(kSweepLevelMax) + " dBFS (full scale)";
        return false;
    }
    if (start == stop) {
        out->push_back(start);
        return true;
    }
    if (!(std::isfinite(step) && step > 0)) {
        *err = "the level step must be above 0 dB";
        return false;
    }
    const double nf = std::floor((stop - start) / step + 1e-9) + 1;
    if (nf > kSweepMaxSteps) {
        *err = "at most " + std::to_string(kSweepMaxSteps) + " levels (a memory guard)";
        return false;
    }
    const int64_t n = static_cast<int64_t>(nf);
    for (int64_t k = 0; k < n; ++k) out->push_back(start + static_cast<double>(k) * step);
    return true;
}

bool sweep_freq_list(double start, bool has_stop, double stop, double per_decade, std::vector<double>* out,
                     std::string* err) {
    out->clear();
    if (!(std::isfinite(start) && start > 0)) {
        *err = "the start frequency must be above 0 Hz";
        return false;
    }
    if (!has_stop || stop == start) {
        out->push_back(start);
        return true;
    }
    if (!(std::isfinite(stop) && stop > start)) {
        *err = "the stop frequency must lie above the start frequency";
        return false;
    }
    if (!(std::isfinite(per_decade) && per_decade >= 1)) {
        *err = "at least 1 point per decade";
        return false;
    }
    const double decades = std::log10(stop / start);
    const double nf = std::max(2.0, std::ceil(per_decade * decades - 1e-9) + 1);
    if (nf > kSweepMaxSteps) {
        *err = "at most " + std::to_string(kSweepMaxSteps) + " frequencies (a memory guard)";
        return false;
    }
    const int64_t n = static_cast<int64_t>(nf);
    for (int64_t k = 0; k < n; ++k)
        out->push_back(start * std::pow(stop / start, static_cast<double>(k) / static_cast<double>(n - 1)));
    return true;
}

std::string sweep_effective_order(size_t n_levels, size_t n_freqs, const std::string& order) {
    if (n_freqs == 1) return "levels_inner";
    if (n_levels == 1) return "freqs_inner";
    return order;
}

bool sweep_step_list(const std::vector<double>& levels, const std::vector<double>& freqs, const std::string& order,
                     std::vector<SweepStep>* out, std::string* err) {
    out->clear();
    const size_t total = levels.size() * freqs.size();
    if (total > static_cast<size_t>(kSweepMaxSteps)) {
        *err = std::to_string(levels.size()) + " levels by " + std::to_string(freqs.size()) + " frequencies make " +
               std::to_string(total) + " steps; at most " + std::to_string(kSweepMaxSteps) + " (a memory guard)";
        return false;
    }
    if (order == "levels_inner") {
        for (size_t j = 0; j < freqs.size(); ++j)
            for (double lv : levels) out->push_back({static_cast<int64_t>(j), lv, freqs[j]});
    } else {
        for (size_t j = 0; j < levels.size(); ++j)
            for (double f : freqs) out->push_back({static_cast<int64_t>(j), levels[j], f});
    }
    return true;
}

int64_t sweep_twin_period(double fs) {
    return int64_t{1} << static_cast<int>(std::ceil(std::log2(std::max(fs, 16.0))));
}

double sweep_bin_lock(double f, double fs, int64_t period) {
    return std::floor(f * static_cast<double>(period) / fs + 0.5) * fs / static_cast<double>(period);
}

void sweep_twin_tones(int stimulus, double f, double level_dbfs, double fs, double freq[2], double amp[2]) {
    // Twin tones (framework_plan.md, Table 66; interfaces.md, Section 26.3): in a sweep of frequency the upper tone of
    // the modulation methods (SMPTE, DIN, AES17) is f and the lower stays at the method's frequency, so that the
    // sidebands stay f +- f_low; the CCIF pair is f and f + 1 kHz.
    double lo = f, hi = f + 1000.0, ratio = 1.0;
    if (stimulus == STIM_SMPTE) lo = 60.0, hi = f, ratio = 4.0;
    if (stimulus == STIM_DIN) lo = 250.0, hi = f, ratio = 4.0;
    if (stimulus == STIM_AES17) lo = 41.0, hi = f, ratio = 4.0;
    const int64_t period = sweep_twin_period(fs);
    freq[0] = sweep_bin_lock(lo, fs, period);
    freq[1] = sweep_bin_lock(hi, fs, period);
    const double a = std::pow(10.0, level_dbfs / 20.0);
    amp[0] = a * ratio / (ratio + 1.0);
    amp[1] = a / (ratio + 1.0);
}

double sweep_stimulus_rms(int stimulus, double level_dbfs, double freq_hz, double fs) {
    const double a = std::pow(10.0, level_dbfs / 20.0);
    if (stimulus == STIM_TONE) return a / std::sqrt(2.0);
    double tf[2], ta[2];
    sweep_twin_tones(stimulus, freq_hz, level_dbfs, fs, tf, ta);
    double s = 0.0;  // Python's sum starts from the integer 0
    s += ta[0] * ta[0];
    s += ta[1] * ta[1];
    return std::sqrt(s / 2.0);
}

double sweep_step_dwell_s(int stimulus, double dwell_s, double freq_hz, double fs) {
    double lowest = freq_hz;
    if (stimulus != STIM_TONE) {
        double tf[2], ta[2];
        sweep_twin_tones(stimulus, freq_hz, 0.0, fs, tf, ta);
        lowest = std::min(tf[0], tf[1]);
    }
    return std::max(dwell_s, 16.0 / lowest);
}

// ---- the harmonics slot --------------------------------------------------------------------------------------------

int64_t sweep_harmonics_iarg(uint32_t mask, int window_code, bool filtered) {
    return static_cast<int64_t>(mask) + kSweepWindowUnit * window_code + (filtered ? kSweepInputFilteredBit : 0);
}

bool sweep_harmonics_rows(const Result* r, uint64_t request, std::vector<SweepHarmRow>* out) {
    out->clear();
    if (r == nullptr) return false;
    uint64_t req = 0;
    std::memcpy(&req, r->raw_header + kSweepHarmInfoOffset, 8);
    if (req != request) return false;
    const uint32_t channels = r->h.channels, points = r->h.points;
    const size_t have = r->values.size() / sizeof(double);
    for (uint32_t c = 0; c < channels; ++c) {
        double v[kSweepHarmColumns];
        for (uint32_t j = 0; j < static_cast<uint32_t>(kSweepHarmColumns); ++j) {
            const size_t at = static_cast<size_t>(c) * points + j;
            v[j] = (j < points && at < have) ? r->f64()[at] : 0.0;
        }
        SweepHarmRow row;
        row.valid = v[0] == 1.0;
        row.freq_hz = v[1];
        row.frames = static_cast<int64_t>(v[2]);
        row.periods = static_cast<int64_t>(v[3]);
        row.thd = v[4];
        for (int k = 0; k < 10; ++k) {
            row.amps[k] = v[5 + 2 * k];
            row.phases[k] = v[6 + 2 * k];
        }
        row.brk = false;
        out->push_back(row);
    }
    return true;
}

// ---- points and readings -------------------------------------------------------------------------------------------

static double db20(double x) { return std::isfinite(x) && x > 0 ? 20.0 * std::log10(x) : kNaN; }

static double wrap_deg(double d) { return sweep_py_mod(d + 180.0, 360.0) - 180.0; }

SweepPoint sweep_blank_point(int64_t index, int64_t outer, double level_dbfs, double freq_hz, int k) {
    SweepPoint p;
    p.index = index;
    p.outer = outer;
    p.level_dbfs = level_dbfs;
    p.freq_hz = freq_hz;
    p.has_tones = false;
    p.tones_hz[0] = p.tones_hz[1] = kNaN;
    p.input_dbfs = p.gain_db = p.phase_deg = p.thdn_db = p.thdn_pct = p.thd_db = p.thd_pct = p.snr_db = p.noise_dbfs =
        kNaN;
    p.hd_dbc.assign(k > 1 ? static_cast<size_t>(k - 1) : 0, kNaN);
    p.imd_pct = p.d2_pct = p.d3_pct = p.ref_dbfs = kNaN;
    p.clipped = false;
    p.frames = -1;
    p.brk = false;
    p.auto_mark = -1;
    return p;
}

void sweep_fill_harmonics(SweepPoint* rec, const double* amps, double phase_rad, int k, double fs, double f) {
    const double a1 = amps[0];
    rec->input_dbfs = db20(a1);
    if (!std::isnan(rec->input_dbfs)) rec->gain_db = rec->input_dbfs - rec->level_dbfs;
    rec->phase_deg = (std::isnan(phase_rad) || a1 <= 0) ? kNaN : wrap_deg(phase_rad * (180.0 / kPi));
    double p = 0.0;
    bool counted = false;
    for (int n = 2; n <= k; ++n) {
        if (n * f >= 0.49 * fs || a1 <= 0) continue;
        const double a = amps[n - 1];
        rec->hd_dbc[static_cast<size_t>(n - 2)] = a > 0 ? db20(a / a1) : kNaN;
        p += a * a;
        counted = true;
    }
    if (counted && a1 > 0) {
        const double thd = std::sqrt(p) / a1;
        rec->thd_pct = 100.0 * thd;
        rec->thd_db = db20(thd);
    }
}

void sweep_fill_spectrum(SweepPoint* rec, const MeasSpectrum* m) {
    if (m == nullptr || !m->valid) return;
    rec->thdn_db = m->thdn_db;
    rec->thdn_pct = m->thdn_pct;
    rec->snr_db = m->snr_db;
    rec->noise_dbfs = m->noise_dbfs;
}

void sweep_fill_intermod(SweepPoint* rec, const MeasIntermod* im) {
    if (im == nullptr || !im->valid) return;
    rec->imd_pct = im->imd_pct;
    rec->d2_pct = im->d2_pct;
    rec->d3_pct = im->d3_pct;
}

static double at_line(double x0, double y0, double x1, double y1, double x) {
    return x1 == x0 ? y0 : y0 + (x - x0) * (y1 - y0) / (x1 - x0);
}

bool sweep_clear(const SweepPoint& p) {
    if (std::isnan(p.gain_db) || p.clipped) return false;
    return !std::isnan(p.snr_db) ? p.snr_db > kSweepSnrSmallSignalDb : p.has_tones;
}

double sweep_median(std::vector<double> v) {
    std::sort(v.begin(), v.end());
    const size_t n = v.size();
    if (n == 0) return kNaN;
    if (n % 2 == 1) return v[n / 2];
    return (v[n / 2 - 1] + v[n / 2]) / 2.0;
}

double sweep_small_signal_gain(const std::vector<SweepPoint>& points) {
    std::vector<double> g;
    for (const SweepPoint& p : points)
        if (sweep_clear(p)) g.push_back(p.gain_db);
    return g.empty() ? kNaN : sweep_median(g);
}

SweepReadings sweep_readings(const std::vector<SweepPoint>& points, const std::string& kind, double thdn_target_pct,
                             int64_t outer, double outer_value) {
    std::vector<SweepPoint> pts;
    for (const SweepPoint& p : points)
        if (p.outer == outer) pts.push_back(p);
    // in the order of the inner sweep, which rises: the order measured, but for the steps the automatic refinement
    // inserted between two measured ones (framework_plan.md, Section 108.10)
    std::stable_sort(pts.begin(), pts.end(), [&](const SweepPoint& a, const SweepPoint& b) {
        return kind == "level" ? a.level_dbfs < b.level_dbfs : a.freq_hz < b.freq_hz;
    });
    SweepReadings out;
    out.outer = outer;
    out.kind = kind;
    out.freq_hz = kind == "level" ? outer_value : kNaN;
    out.level_dbfs = kind == "frequency" ? outer_value : kNaN;
    out.steps = static_cast<int64_t>(pts.size());
    out.small_signal_gain_db = out.compression_dbfs = out.compression_input_dbfs = kNaN;
    out.thdn_target_pct = thdn_target_pct;
    out.thdn_target_dbfs = out.least_thdn_db = out.least_thdn_pct = out.least_thdn_dbfs = out.least_thdn_hz = kNaN;
    out.dynamic_range_db = out.largest_unclipped_dbfs = out.clipped_dbfs = kNaN;
    for (const SweepPoint& p : pts)
        if (!p.stopped_by.empty()) out.stopped_by = p.stopped_by;
    std::vector<SweepPoint> unclipped;
    bool first_clip = true;
    for (const SweepPoint& p : pts) {
        if (p.clipped) {
            if (first_clip) out.clipped_dbfs = p.level_dbfs;
            first_clip = false;
        } else {
            unclipped.push_back(p);
        }
    }
    for (size_t i = 0; i < unclipped.size(); ++i)
        if (i == 0 || unclipped[i].level_dbfs > out.largest_unclipped_dbfs)
            out.largest_unclipped_dbfs = unclipped[i].level_dbfs;
    std::vector<SweepPoint> with_thdn;
    for (const SweepPoint& p : unclipped)
        if (!std::isnan(p.thdn_db)) with_thdn.push_back(p);
    if (!with_thdn.empty()) {
        size_t best = 0;  // min() keeps the first of equal values
        for (size_t i = 1; i < with_thdn.size(); ++i)
            if (with_thdn[i].thdn_db < with_thdn[best].thdn_db) best = i;
        out.least_thdn_db = with_thdn[best].thdn_db;
        out.least_thdn_pct = with_thdn[best].thdn_pct;
        out.least_thdn_dbfs = with_thdn[best].level_dbfs;
        out.least_thdn_hz = with_thdn[best].freq_hz;
    }
    out.small_signal_gain_db = sweep_small_signal_gain(unclipped);
    if (kind != "level") return out;
    std::vector<SweepPoint> ordered = unclipped;
    std::stable_sort(ordered.begin(), ordered.end(),
                     [](const SweepPoint& a, const SweepPoint& b) { return a.level_dbfs < b.level_dbfs; });
    // the 1 dB compression point: going up from the lowest step clear of the noise, the first step whose gain lies 1 dB
    // or more below the small-signal gain, and the step before it; the levels at -1 dB between them. Steps below that
    // lowest one are left out, as their gain scatters with the noise; steps above it count whatever their SNR, since
    // a device driven hard may spread its distortion into the noise's bins.
    const double g0 = out.small_signal_gain_db;
    double clear0 = kNaN;
    for (const SweepPoint& q : ordered)
        if (sweep_clear(q)) {
            clear0 = q.level_dbfs;
            break;
        }
    if (!std::isnan(g0) && !std::isnan(clear0)) {
        const SweepPoint* prev = nullptr;
        for (const SweepPoint& p : ordered) {
            if (std::isnan(p.gain_db) || !(p.level_dbfs >= clear0)) continue;
            const double dd = p.gain_db - g0;
            if (dd <= -1.0) {
                if (prev != nullptr) {
                    const double dp = prev->gain_db - g0;
                    out.compression_dbfs = at_line(dp, prev->level_dbfs, dd, p.level_dbfs, -1.0);
                    out.compression_input_dbfs = at_line(dp, prev->input_dbfs, dd, p.input_dbfs, -1.0);
                }
                break;
            }
            prev = &p;
        }
    }
    // the level at the THD+N target: going up from the least THD+N, the first step at or above the target
    if (!with_thdn.empty() && !std::isnan(thdn_target_pct) && thdn_target_pct != 0 && thdn_target_pct > 0) {
        const double target = 20.0 * std::log10(thdn_target_pct / 100.0);
        std::vector<const SweepPoint*> rising;
        for (const SweepPoint& p : ordered)
            if (!std::isnan(p.thdn_db) && p.level_dbfs >= out.least_thdn_dbfs) rising.push_back(&p);
        for (size_t i = 0; i + 1 < rising.size(); ++i) {
            const SweepPoint* a = rising[i];
            const SweepPoint* b = rising[i + 1];
            if (a->thdn_db < target && target <= b->thdn_db) {
                out.thdn_target_dbfs = at_line(a->thdn_db, a->level_dbfs, b->thdn_db, b->level_dbfs, target);
                break;
            }
        }
    }
    // the dynamic range of plan Eq. (104): -L - THD+N(L) at the step nearest -60 dBFS, within 1 dB of it
    const SweepPoint* near = nullptr;
    for (const SweepPoint& p : with_thdn) {
        const double dist = std::fabs(p.level_dbfs - kSweepDrLevelDbfs);
        if (dist <= 1.0 + 1e-9 && (near == nullptr || dist < std::fabs(near->level_dbfs - kSweepDrLevelDbfs))) near = &p;
    }
    if (near != nullptr) out.dynamic_range_db = -near->level_dbfs - near->thdn_db;
    return out;
}

std::vector<SweepReadings> sweep_all_readings(const std::vector<SweepPoint>& points, const std::string& order,
                                              const std::vector<double>& levels, const std::vector<double>& freqs,
                                              double thdn_target_pct) {
    const char* kind = (order == "levels_inner" && levels.size() > 1)  ? "level"
                       : (order == "freqs_inner" && freqs.size() > 1) ? "frequency"
                                                                       : "level";
    const std::vector<double>& outer_values = order == "levels_inner" ? freqs : levels;
    std::vector<int64_t> outers;
    for (const SweepPoint& p : points) outers.push_back(p.outer);
    std::sort(outers.begin(), outers.end());
    outers.erase(std::unique(outers.begin(), outers.end()), outers.end());
    std::vector<SweepReadings> out;
    for (int64_t j : outers)
        out.push_back(sweep_readings(points, kind, thdn_target_pct, j,
                                     j >= 0 && static_cast<size_t>(j) < outer_values.size() ? outer_values[j] : kNaN));
    return out;
}

std::string sweep_stop_rule(const SweepStops& stops, const SweepPoint& rec, const std::vector<SweepPoint>& earlier,
                            bool level_kind) {
    if (rec.clipped) return "clip";
    if (!std::isnan(stops.thdn_db) && !std::isnan(rec.thdn_db) && rec.thdn_db > stops.thdn_db) return "thdn";
    if (!std::isnan(stops.compression_db) && level_kind && !std::isnan(rec.gain_db)) {
        std::vector<double> base;
        for (const SweepPoint& p : earlier)
            if (sweep_clear(p)) base.push_back(p.gain_db);
        if (base.size() >= 3 && rec.gain_db - sweep_median(base) < -stops.compression_db) return "compression";
    }
    return "";
}

const char* sweep_rule_words(const std::string& rule) {
    if (rule == "clip") return "clipping";
    if (rule == "thdn") return "the THD+N limit";
    if (rule == "compression") return "the compression limit";
    return rule.c_str();
}

std::string sweep_output_limit_refusal(const SweepStops& stops, uint32_t outputs, int stimulus,
                                       const std::vector<SweepStep>& steps, const double* k_out, double fs) {
    const double max_v = stops.max_vrms, max_w = stops.max_w, load = stops.load_ohm;
    if (std::isnan(max_v) && std::isnan(max_w)) return "";
    std::vector<int> outs, lacking;
    for (int c = 0; c < 32; ++c)
        if (outputs >> c & 1u) {
            outs.push_back(c);
            if (!(k_out[c] != 0.0 && !std::isnan(k_out[c]))) lacking.push_back(c + 1);
        }
    if (!lacking.empty()) {
        std::string list;
        for (size_t i = 0; i < lacking.size(); ++i) list += (i ? ", " : "") + std::to_string(lacking[i]);
        return std::string("The output limit needs the calibration of output") + (lacking.size() > 1 ? "s" : "") + " " +
               list + " (the Calibration page).";
    }
    if (!std::isnan(max_w) && !(load != 0.0 && !std::isnan(load) && load > 0))
        return "The power limit needs the load's resistance.";
    double k = 0.0;
    for (size_t i = 0; i < outs.size(); ++i)
        if (i == 0 || k_out[outs[i]] > k) k = k_out[outs[i]];
    for (size_t i = 0; i < steps.size(); ++i) {
        const double level = steps[i].level_dbfs, f = steps[i].freq_hz;
        const double v = k * sweep_stimulus_rms(stimulus, level, f, fs);
        const std::string where = "Step " + std::to_string(i + 1) + " (" + sweep_fmt_g(level) + " dBFS at " +
                                  sweep_fmt_g(f) + " Hz)";
        if (!std::isnan(max_v) && v > max_v)
            return where + " would put " + sweep_fmt_g(v, 4) + " V rms on the output, above the limit of " +
                   sweep_fmt_g(max_v) + " V rms.";
        if (!std::isnan(max_w) && v * v / load > max_w)
            return where + " would put " + sweep_fmt_g(v * v / load, 4) + " W into " + sweep_fmt_g(load) +
                   " \xCE\xA9, above the limit of " + sweep_fmt_g(max_w) + " W.";  // the ohm sign, U+03A9
    }
    return "";
}

// ---- messages ------------------------------------------------------------------------------------------------------

yyjson_mut_val* sweep_point_json(yyjson_mut_doc* d, const SweepPoint& p) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_int(d, o, "index", p.index);
    jset_int(d, o, "outer", p.outer);
    jset_num_or_null(d, o, "level_dbfs", p.level_dbfs);
    jset_num_or_null(d, o, "freq_hz", p.freq_hz);
    if (p.has_tones) {
        yyjson_mut_val* t = yyjson_mut_arr(d);
        yyjson_mut_arr_append(t, yyjson_mut_real(d, p.tones_hz[0]));
        yyjson_mut_arr_append(t, yyjson_mut_real(d, p.tones_hz[1]));
        jset_val(d, o, "tones_hz", t);
    } else {
        jset_null(d, o, "tones_hz");
    }
    jset_num_or_null(d, o, "input_dbfs", p.input_dbfs);
    jset_num_or_null(d, o, "gain_db", p.gain_db);
    jset_num_or_null(d, o, "phase_deg", p.phase_deg);
    jset_num_or_null(d, o, "thdn_db", p.thdn_db);
    jset_num_or_null(d, o, "thdn_pct", p.thdn_pct);
    jset_num_or_null(d, o, "thd_db", p.thd_db);
    jset_num_or_null(d, o, "thd_pct", p.thd_pct);
    jset_num_or_null(d, o, "snr_db", p.snr_db);
    jset_num_or_null(d, o, "noise_dbfs", p.noise_dbfs);
    yyjson_mut_val* hd = yyjson_mut_arr(d);
    for (double v : p.hd_dbc) yyjson_mut_arr_append(hd, std::isfinite(v) ? yyjson_mut_real(d, v) : yyjson_mut_null(d));
    jset_val(d, o, "hd_dbc", hd);
    jset_num_or_null(d, o, "imd_pct", p.imd_pct);
    jset_num_or_null(d, o, "d2_pct", p.d2_pct);
    jset_num_or_null(d, o, "d3_pct", p.d3_pct);
    jset_num_or_null(d, o, "ref_dbfs", p.ref_dbfs);
    jset_bool(d, o, "clipped", p.clipped);
    if (p.stopped_by.empty()) jset_null(d, o, "stopped_by");
    else jset_str(d, o, "stopped_by", p.stopped_by);
    if (p.frames < 0) jset_null(d, o, "frames");
    else jset_int(d, o, "frames", p.frames);
    jset_bool(d, o, "break", p.brk);
    if (p.auto_mark >= 0) jset_int(d, o, "auto_level_mark", p.auto_mark);  // only under the automatic level
    return o;
}

yyjson_mut_val* sweep_readings_json(yyjson_mut_doc* d, const SweepReadings& r) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_int(d, o, "outer", r.outer);
    jset_str(d, o, "kind", r.kind);
    jset_num_or_null(d, o, "freq_hz", r.freq_hz);
    jset_num_or_null(d, o, "level_dbfs", r.level_dbfs);
    jset_int(d, o, "steps", r.steps);
    jset_num_or_null(d, o, "small_signal_gain_db", r.small_signal_gain_db);
    jset_num_or_null(d, o, "compression_dbfs", r.compression_dbfs);
    jset_num_or_null(d, o, "compression_input_dbfs", r.compression_input_dbfs);
    jset_num_or_null(d, o, "thdn_target_pct", r.thdn_target_pct);
    jset_num_or_null(d, o, "thdn_target_dbfs", r.thdn_target_dbfs);
    jset_num_or_null(d, o, "least_thdn_db", r.least_thdn_db);
    jset_num_or_null(d, o, "least_thdn_pct", r.least_thdn_pct);
    jset_num_or_null(d, o, "least_thdn_dbfs", r.least_thdn_dbfs);
    jset_num_or_null(d, o, "least_thdn_hz", r.least_thdn_hz);
    jset_num_or_null(d, o, "dynamic_range_db", r.dynamic_range_db);
    jset_num_or_null(d, o, "largest_unclipped_dbfs", r.largest_unclipped_dbfs);
    jset_num_or_null(d, o, "clipped_dbfs", r.clipped_dbfs);
    if (r.stopped_by.empty()) jset_null(d, o, "stopped_by");
    else jset_str(d, o, "stopped_by", r.stopped_by);
    return o;
}
