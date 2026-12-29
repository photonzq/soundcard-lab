// Room-acoustic parameters from a measured impulse response (room_acoustics.h; interfaces.md, Section 13.4;
// framework_plan.md, Section 47).
#include "room_acoustics.h"

#include <algorithm>
#include <cmath>
#include <complex>
#include <limits>

#include "filter_design.h"

namespace {

const double kPi = 3.14159265358979323846;
const double kNaN = std::numeric_limits<double>::quiet_NaN();
// The decay curve sent to the page every 5 ms, 200 points per second, a design choice (framework_plan.md,
// Section 47, Table 91, "Decay curve transport").
const double kDecayStepMs = 5.0;
// Zeros placed before the start: the backward band-pass moves each sample's band energy ahead of it, so the direct
// sound's band energy lands in them; it is counted at the start (framework_plan.md, Section 109, Eq. 445, the
// user's choices). 0.3 s leaves under 1e-9 of the energy of every octave band-pass of order 3; the slowest, 63 Hz,
// after 208 ms.
// (Section 109: without them the octaves' C50, D50, Ts and EDT left out the direct sound's band energy, the share
// g[0]^2 / sum g[i]^2 of it that stays at the start being under 3e-3 for these 3rd-order band-passes; with them the
// octave C50 of a response with a direct sound and an echo changed by 3.6 to 6.4 dB.)
const double kZerosBeforeStartS = 0.3;
// The nominal labels of the base-10 octaves 63 Hz to 8 kHz (m = -4 .. 3 below), the nominal octave centres that
// python-acoustics v0.2.6 lists for IEC 61260-1:2014 (acoustics/standards/iec_61260_1_2014.py, line 31,
// NOMINAL_OCTAVE_CENTER_FREQUENCIES).
const char* kLabels[] = {"63", "125", "250", "500", "1k", "2k", "4k", "8k"};

// A 3rd-order Butterworth octave band-pass (six poles) from f1 to f2, its edges prewarped for the bilinear transform.
// The same design as sti.cpp's sti_octave_sos (SciPy 1.18.1's iirfilter, the prewarp, lp2bp_zpk with the geometric
// centre and the edges' difference, bilinear_zpk, zpk2sos; see the comment there) at order 3, a design choice
// (Section 47, Table 91, "Octave filter"). By Eq. 437 an order-3 band-pass is only 19.7 dB down at the adjacent
// octaves' centres, too shallow for the STI (Section 106.5); a steeper filter of the same width would ring longer,
// which raises the shortest decay it can measure (the B T >= 4 note below).
std::vector<Biquad> octave_sos(double f1, double f2, double fs) {
    const double w1 = 2.0 * fs * std::tan(kPi * f1 / fs), w2 = 2.0 * fs * std::tan(kPi * f2 / fs);
    return zpk2sos(bilinear_zpk(lp2bp_zpk(buttap(3), std::sqrt(w1 * w2), w2 - w1), fs));
}

struct Line {
    double a = kNaN, b = kNaN, r = kNaN;  // y = a + b t; correlation coefficient
};

// The ordinary least-squares line through the points i0 .. i1 - 1, in centred form: with the means t_bar and y_bar,
// S_tt = sum (t - t_bar)^2, S_ty = sum (t - t_bar)(y - y_bar) and S_yy = sum (y - y_bar)^2, the slope is
// b = S_ty / S_tt, the intercept a = y_bar - b t_bar, and Pearson's correlation coefficient r = S_ty / sqrt(S_tt S_yy).
// Centring first avoids the cancellation of the raw sums sum t^2 - n t_bar^2 when the times lie far from 0. pyrato
// fits the same line with numpy.linalg.lstsq (parameters.py, reverberation_time_linear_regression, lines 97-101). At
// least three points are needed for r to say anything about the fit (two always lie on a line); fewer give NaN.
Line fit(const std::vector<double>& t, const std::vector<double>& y, size_t i0, size_t i1) {
    Line l;
    const size_t n = i1 > i0 ? i1 - i0 : 0;
    if (n < 3) return l;
    double st = 0, sy = 0;
    for (size_t i = i0; i < i1; ++i) {
        st += t[i];
        sy += y[i];
    }
    const double mt = st / n, my = sy / n;
    double stt = 0, sty = 0, syy = 0;
    for (size_t i = i0; i < i1; ++i) {
        stt += (t[i] - mt) * (t[i] - mt);
        sty += (t[i] - mt) * (y[i] - my);
        syy += (y[i] - my) * (y[i] - my);
    }
    if (!(stt > 0)) return l;
    l.b = sty / stt;
    l.a = my - l.b * mt;
    l.r = syy > 0 ? sty / std::sqrt(stt * syy) : kNaN;
    return l;
}

// The squared response averaged over intervals of `len` samples: levels (dB) at the intervals' centres (s).
// (Lundeby's smoothing of the squared response into blocks; pyrato v1.1.0 does it in pyrato/dsp.py, _smooth_rir,
// lines 133-184. A block of
// exact zeros would give log10(0); the floor 1e-300, near the smallest normal double, maps it to -3000 dB instead,
// far below any noise level, so that it can neither start nor stop a range by accident.)
void envelope(const std::vector<double>& e, size_t len, double fs, std::vector<double>* t, std::vector<double>* db) {
    t->clear();
    db->clear();
    for (size_t i = 0; i + len <= e.size(); i += len) {
        double s = 0.0;
        for (size_t j = i; j < i + len; ++j) s += e[j];
        t->push_back((static_cast<double>(i) + 0.5 * static_cast<double>(len)) / fs);
        db->push_back(10.0 * std::log10(std::max(s / static_cast<double>(len), 1e-300)));
    }
}

// The mean of e from `from` to the end, NaN for an empty range: the noise power of Lundeby's first estimate and of
// each later one (lundeby below).
double mean_from(const std::vector<double>& e, size_t from) {
    if (from >= e.size()) return kNaN;
    double s = 0.0;
    for (size_t i = from; i < e.size(); ++i) s += e[i];
    return s / static_cast<double>(e.size() - from);
}

struct Lundeby {
    size_t crossing = 0;      // the truncation point (samples from the start)
    double compensation = 0;  // the energy past it, from the late decay's line (sum of e)
    double moment = 0;        // its first moment (sum of t e, t in s)
    double noise_db = kNaN;   // the noise's mean square (dB)
    double start_db = kNaN;   // the envelope's highest level (dB)
    bool reached = false;     // the decay reached the noise inside the response
};

// Lundeby noise-floor and truncation-point estimator (A. Lundeby, T. E. Vigran, H. Bietz & M. Vorlander,
// "Uncertainties of Measurements in Room Acoustics", Acustica 81(4), 344-355, 1995; framework_plan.md, Section 47):
// estimates the background noise floor from the tail's last tenth, fits a decay line from the peak down to 10 dB above
// the noise to locate the initial crossing, then refines up to 5 times using averaging windows of 1/5 the time to fall
// 10 dB, noise averaged starting 10 dB below the crossing (at least the last tenth), and late decay fitted over
// 5..25 dB above the noise until the crossing shifts by less than one window. Beyond the crossing, the truncated tail
// energy and its first time moment are compensated analytically from the fitted exponential decay.
// (The paper is cited as pyrato cites it, edc.py, lines 432-434: Acta Acust. united Ac. 81(4), 344-355, July 1995;
// it has no DOI.)
// Open-source counterpart: pyrato `intersection_time_lundeby`
// (pyrato v1.1.0, MIT, https://github.com/pyfar/pyrato/blob/v1.1.0/pyrato/edc.py, intersection_time_lundeby, lines
// 862-1139, and _intersection_time_lundby, lines 1142-1367, whose comments number the steps (1) SMOOTH to (9) FIND
// CROSSPOINT at lines 1018-1348; the step numbers in the code below are pyrato's), the
// same steps with other settings: a first window of
// 30 ms (or 800/f + 10 ms per band) against 10 ms here, the first fit ending at the last block above the noise + 10 dB
// (here at the block before the first one within 10 dB of the noise), the late fit from 30 to 10 dB above the noise
// (here from the first block within 25 dB of the noise to the block before the first one within 5 dB), and a stop
// when the crossing moves by less than 10 ms, after at most 30 passes (here less than one window, at most 5 passes).
// pyrato's lines for those settings: 989 and 998 (the windows; its docstring, line 885, calls 30 ms "the mean of
// the 10 to 50 ms recommended by Lundeby"), 968 (five blocks per 10 dB of decay), 970 and 972 (10 dB above the noise
// and a range of 20 dB for the late fit), 1209-1211 (the first fit's end), 1290 (the noise from 10 dB below the
// crossing, "5...10 dB"), 1291 (the last tenth) and 1355-1358 (the stop rules, with pyrato's remark that the paper
// finds 5 iterations sufficient in all cases).
Lundeby lundeby(const std::vector<double>& e, double fs, double bandwidth_hz) {
    Lundeby L;
    const size_t n = e.size();
    L.crossing = n;
    // At least 64 samples (1.3 ms at 48 kHz), a design choice of the shortest record analysed.
    if (n < 64) return L;
    std::vector<double> t, db;
    // Step 1: blocks of 10 ms, the short end of the 10 to 50 ms that pyrato's docstring (edc.py, line 885) says
    // Lundeby recommends; a design choice. At least one sample, for very low rates.
    size_t len = std::max<size_t>(1, static_cast<size_t>(std::llround(0.010 * fs)));
    envelope(e, len, fs, &t, &db);
    // At least four blocks, a design choice (the fit needs three points, fit above).
    if (db.size() < 4) return L;
    const size_t kmax = static_cast<size_t>(std::max_element(db.begin(), db.end()) - db.begin());
    L.start_db = db[kmax];
    // Step 2: the first noise estimate, the mean square of the record's last tenth (pyrato: "the last 10 percent of
    // the RIR", edc.py, lines 892-893), at least one block long.
    double noise = mean_from(e, n - std::max<size_t>(len, n / 10));
    double ndb = 10.0 * std::log10(std::max(noise, 1e-300));
    // Step 3: a line from the peak block to the block before the first one within 10 dB of the noise, since fit leaves
    // out its end index (pyrato's dB_above_noise = 10, edc.py, line 970), and (step 4) its crossing with the noise
    // level, t_c = (L_n - a) / b.
    size_t kend = kmax;
    while (kend < db.size() && db[kend] > ndb + 10.0) ++kend;
    Line line = fit(t, db, kmax, kend);
    if (!(line.b < 0)) {
        L.noise_db = ndb;
        return L;
    }
    double tc = (ndb - line.a) / line.b;
    // Steps 5 to 9, at most five passes (pyrato's remark at edc.py, line 1358, that the paper finds 5 iterations
    // sufficient in all cases).
    for (int it = 0; it < 5; ++it) {
        // Step 5: a new block length, five blocks per 10 dB of decay (pyrato's n_intervals_per_10dB = 5, edc.py,
        // line 968): the line falls 10 dB in 10 / (-b) seconds, a fifth of that is one block.
        len = std::max<size_t>(1, static_cast<size_t>(std::llround(fs * (10.0 / -line.b) / 5.0)));
        // Step 6: the squared response averaged again in blocks of that length.
        envelope(e, len, fs, &t, &db);
        if (db.size() < 4) break;
        // Step 7: the noise from where the line lies 10 dB below the noise level (pyrato: corresponding_decay = 10,
        // "5...10 dB", edc.py, line 1290), but over at least the last tenth (pyrato: the smaller of that index and
        // the one at 90 % of the record, lines 1291-1301), so that the estimate keeps enough samples.
        const double t_noise = (ndb - 10.0 - line.a) / line.b;  // the line 10 dB below the noise
        size_t from = static_cast<size_t>(std::max(0.0, t_noise * fs));
        from = std::min(from, n - std::max<size_t>(len, n / 10));
        noise = mean_from(e, from);
        ndb = 10.0 * std::log10(std::max(noise, 1e-300));
        // Step 8: the late decay's line, fitted from the first block within 25 dB of the noise to the block before the
        // first one within 5 dB of it, since fit leaves out its end index. The range is a design choice; pyrato fits
        // from 30 to 10 dB above the noise (edc.py, lines 970 and 972, dB_above_noise = 10 and
        // use_dyn_range_for_regression = 20).
        const size_t kpk = static_cast<size_t>(std::max_element(db.begin(), db.end()) - db.begin());
        size_t k0 = kpk, k1;
        while (k0 < db.size() && db[k0] > ndb + 25.0) ++k0;
        k1 = k0;
        while (k1 < db.size() && db[k1] > ndb + 5.0) ++k1;
        const Line late = fit(t, db, k0, k1);
        if (!(late.b < 0)) break;
        line = late;
        // Step 9: the new crossing; the passes stop when it moves by less than one block, a design choice (pyrato
        // stops below 10 ms, edc.py, line 1355).
        const double tc_new = (ndb - line.a) / line.b;
        const bool settled = std::fabs(tc_new - tc) * fs < static_cast<double>(len);
        tc = tc_new;
        if (settled) break;
    }
    L.noise_db = ndb;
    if (tc * fs < static_cast<double>(n) && tc > 0) {
        L.crossing = static_cast<size_t>(tc * fs);
        L.reached = true;
    }
    // A record that ends while the response still decays gives a "noise" that is the decay itself: then the last
    // tenth's first half stands above its second by more than 1 dB and by more than three standard deviations of the
    // difference of the two halves' mean squares. A mean of squared noise of bandwidth B over a time T_h scatters by
    // 4.34 / sqrt(B T_h) dB (B at most fs/2), the difference of two by sqrt(2) times that (Section 47). Only a note:
    // the truncation and the compensation stay as found.
    // Derivation of the scatter: a Gaussian noise band-limited to B carries 2 B T_h independent samples in T_h (the
    // sampling theorem), and the mean of the squares of N independent zero-mean Gaussian samples has the relative
    // variance 2/N (each square is sigma^2 times a chi-square variable of one degree of freedom, of mean 1 and variance
    // 2), so the relative standard deviation is sqrt(2 / (2 B T_h)) = 1 / sqrt(B T_h). In decibels a small relative
    // change eps moves 10 log10(1 + eps) by about (10 / ln 10) eps = 4.343 eps, hence 4.34 / sqrt(B T_h) dB; two
    // independent halves differ by sqrt(2) times that. The bound max(1 dB, 3 sigma) is a design choice: 3 sigma keeps
    // false alarms from noise near 0.13 % for a Gaussian scatter (one-sided tail), and the 1 dB floor keeps a wide
    // band, whose sigma is tiny, from flagging a drift of a fraction of a decibel. B T_h is held at 1 or more so that
    // the formula, which assumes many independent samples, is not pushed past its range.
    {
        const size_t from = n - std::max<size_t>(2, n / 10), mid = from + (n - from) / 2;
        double first = 0, second = 0;
        for (size_t i = from; i < mid; ++i) first += e[i];
        for (size_t i = mid; i < n; ++i) second += e[i];
        first /= static_cast<double>(std::max<size_t>(1, mid - from));
        second /= static_cast<double>(std::max<size_t>(1, n - mid));
        const double half_s = static_cast<double>(n - from) / 2.0 / fs;
        const double bt = std::max(1.0, std::min(bandwidth_hz, fs / 2.0) * half_s);
        const double drop = second > 0 && first > 0 ? 10.0 * std::log10(first / second) : 0.0;
        if (drop > std::max(1.0, 3.0 * std::sqrt(2.0) * 4.34 / std::sqrt(bt))) L.reached = false;
    }
    // the exponential past the crossing: e(t) = 10^((a + b t)/10), k = -b ln 10 / 10 per second
    // Derivation (framework_plan.md, Eq. 175): 10^((a + b t)/10) = e(t_c) exp(-k (t - t_c)) with k = -b ln(10) / 10,
    // so the energy past t_c is int_{t_c}^inf e(t) dt = e(t_c) / k seconds, times fs to count it in samples as the
    // sums of e do: C = fs e(t_c) / k. Its first moment is int t e(t) dt = e(t_c) (t_c / k + 1 / k^2) = C (t_c + 1/k)
    // in the same units. This is pyrato's correction p_i^2 T_late fs / (6 ln 10) (edc.py, energy_decay_curve_lundeby,
    // lines 383-387 and 506-511): with T_late = 60 / (-b) the late decay's reverberation time, 1 / k = 10 / (-b ln 10)
    // = T_late / (6 ln 10), and p_i^2 the noise power, which pyrato takes from its noise estimate (line 504) and which
    // is e(t_c), the line's value where it meets the noise. pyrato adds C to every sample of the truncated integral
    // (line 517), as E below starts from it.
    const double k = -line.b * std::log(10.0) / 10.0;
    if (k > 0) {
        const double tcs = static_cast<double>(L.crossing) / fs;
        const double ec = std::pow(10.0, (line.a + line.b * tcs) / 10.0);
        L.compensation = fs * ec / k;
        L.moment = L.compensation * (tcs + 1.0 / k);
    }
    return L;
}

// A fit to the decay curve between `top` and `bottom` dB (ISO 3382-1: EDT 0 to -10, T20 -5 to -25, T30 -5 to -35):
// the time to fall 60 dB, NaN if the curve does not reach `bottom` before the truncation.
// The ranges are those pyrato's reverberation_time_linear_regression takes "according to the ISO standard 3382"
// (parameters.py, lines 73-84: EDT from -0.1 to -10.1 dB, there shifted by 0.1 dB; T20 and T30 from -5 dB to 20 or
// 30 dB below it). The fit runs from the first sample at or below `top` through the first at or below `bottom`
// (both found on the measured curve itself, as framework_plan.md, Section 47, says ISO 3382-1 places them), and the
// decay rate b in dB/s is extrapolated to 60 dB: T = -60 / b, the reverberation time's definition as a 60 dB fall,
// the same as pyrato's -60 / gradient (line 102). r is the fit's correlation coefficient, for the user to judge
// linearity.
double decay_time(const std::vector<double>& t, const std::vector<double>& d, double top, double bottom, double* r) {
    size_t i0 = 0;
    while (i0 < d.size() && d[i0] > top) ++i0;
    size_t i1 = i0;
    while (i1 < d.size() && d[i1] > bottom) ++i1;
    *r = kNaN;
    if (i1 >= d.size()) return kNaN;
    const Line l = fit(t, d, i0, i1 + 1);
    *r = l.r;
    return l.b < 0 ? -60.0 / l.b : kNaN;
}

std::string join_note(const std::string& a, const std::string& b) { return a.empty() ? b : a + "; " + b; }

}  // namespace

RoomBand room_band(const std::vector<double>& e, double fs, double bandwidth_hz, double decay_step_ms) {
    RoomBand b;
    b.edt_s = b.t20_s = b.t30_s = b.r_edt = b.r_t20 = b.r_t30 = b.curvature_pct = kNaN;
    b.c50_db = b.c80_db = b.d50 = b.ts_ms = b.inr_db = b.crossing_ms = kNaN;
    // The same shortest record as lundeby's, 64 samples (a design choice).
    if (e.size() < 64 || !(fs > 0)) {
        b.note = "too short to analyse";
        return b;
    }
    const Lundeby L = lundeby(e, fs, bandwidth_hz);
    // The impulse-to-noise ratio: the highest block level of Lundeby's 10 ms envelope over the noise level it found.
    b.inr_db = L.start_db - L.noise_db;
    b.crossing_ms = 1000.0 * static_cast<double>(L.crossing) / fs;
    if (!L.reached) b.note = "the decay does not reach the noise inside the record";
    // Schroeder's backward energy integration (M. R. Schroeder, "New Method of Measuring Reverberation Time",
    // J. Acoust. Soc. Am. 37(3), 409-412, 1965, https://doi.org/10.1121/1.1909343, as pyrato cites it, parameters.py,
    // lines 1138-1140; ISO 3382-1:2009):
    // E(t) = int_t^{t_cross} h^2(u) du + E_tail_comp, where E_tail_comp is Lundeby's analytical tail integral.
    // Open-source counterparts (pyrato v1.1.0, MIT, https://github.com/pyfar/pyrato/blob/v1.1.0/pyrato/edc.py): this
    // compensated curve is pyrato's `energy_decay_curve_lundeby` (lines 367-533), whose correction
    // p_i^2 T_late fs / (6 ln 10) is L.compensation, the line meeting the noise at the crossing; pyrato's
    // `energy_decay_curve_truncation` (lines 194-360) truncates at the crossing without the compensation.
    // pyroomacoustics `measure_rt60` (pyroomacoustics v0.11.1, MIT,
    // https://github.com/LCAV/pyroomacoustics/blob/v0.11.1/pyroomacoustics/experimental/rt60.py, lines 75-160, the
    // backward sum at line 121) integrates the whole record by default (energy_thres = 1.0), with neither truncation
    // nor compensation. In samples: E[i] = C + sum_{j = i}^{n_c - 1} e[j] (framework_plan.md, Eq. 176), accumulated
    // from the crossing backward so that each E[i] costs one addition (pyrato's _schroeder_integration does the same
    // with a reversed cumulative sum, edc.py, lines 181-182), and the curve in dB relative to its start,
    // D[i] = 10 log10(E[i] / E[0]), so that it starts at 0 dB.
    const size_t nc = std::max<size_t>(1, std::min(L.crossing, e.size()));
    std::vector<double> E(nc);
    double acc = L.compensation;
    for (size_t i = nc; i-- > 0;) {
        acc += e[i];
        E[i] = acc;
    }
    const double e0 = E[0];
    if (!(e0 > 0)) {
        b.note = "no energy";
        return b;
    }
    std::vector<double> t(nc), d(nc);
    for (size_t i = 0; i < nc; ++i) {
        t[i] = static_cast<double>(i) / fs;
        d[i] = 10.0 * std::log10(std::max(E[i] / e0, 1e-300));
    }
    // dynamic range: the bottom of each evaluation range at least 10 dB above the noise (Section 47)
    // Each gate is the range's bottom below the start plus that 10 dB margin, which the plan (Section 47) takes from
    // ISO 3382-1:2009 [AC1]: EDT 10 + 10 = 20 dB, T20 25 + 10 = 35 dB, T30 35 + 10 = 45 dB.
    double r;
    const double edt = decay_time(t, d, 0.0, -10.0, &r);
    if (b.inr_db >= 20.0) { b.edt_s = edt; b.r_edt = r; } else b.note = join_note(b.note, "INR under 20 dB: no EDT");
    const double t20 = decay_time(t, d, -5.0, -25.0, &r);
    if (b.inr_db >= 35.0) { b.t20_s = t20; b.r_t20 = r; } else b.note = join_note(b.note, "INR under 35 dB: no T20");
    const double t30 = decay_time(t, d, -5.0, -35.0, &r);
    if (b.inr_db >= 45.0) { b.t30_s = t30; b.r_t30 = r; } else b.note = join_note(b.note, "INR under 45 dB: no T30");
    if (std::isfinite(b.t20_s) && std::isfinite(b.t30_s)) b.curvature_pct = 100.0 * (b.t30_s / b.t20_s - 1.0);
    // clarity, definition and centre time from the energy, the compensation included
    // (framework_plan.md, Eq. 177.) With E_tau the energy of the first tau seconds and E_tot all of it, the tail's C
    // included: C50 = 10 log10(E_50 / (E_tot - E_50)) dB, C80 the same at 80 ms, D50 = E_50 / E_tot, and
    // Ts = sum t e / E_tot, the tail's moment M_C included. These are pyrato's definitions, each cited there to
    // ISO 3382: clarity, parameters.py, lines 110-199 (C_te = 10 log10 of the energy before t_e over the energy after
    // it, "typically" 50 or 80 ms); definition, lines 277-362 (early over total energy, 50 ms); center_time, lines
    // 1088-1163 (the time of the squared response's centroid). The 50 ms and 80 ms limits are those definitions'
    // early-time limits; the sample counts are rounded to the nearest sample and stop at the truncation.
    const size_t n50 = std::min(nc, static_cast<size_t>(std::llround(0.050 * fs)));
    const size_t n80 = std::min(nc, static_cast<size_t>(std::llround(0.080 * fs)));
    double total = L.compensation, early50 = 0, early80 = 0, moment = L.moment;
    for (size_t i = 0; i < nc; ++i) {
        total += e[i];
        moment += t[i] * e[i];
        if (i < n50) early50 += e[i];
        if (i < n80) early80 += e[i];
    }
    if (total > 0.0) {
        if (early50 > 0.0 && total > early50) b.c50_db = 10.0 * std::log10(early50 / (total - early50));
        if (early80 > 0.0 && total > early80) b.c80_db = 10.0 * std::log10(early80 / (total - early80));
        b.d50 = early50 / total;
        b.ts_ms = 1000.0 * moment / total;
    }
    // The decay curve every decay_step_ms (kDecayStepMs, 5 ms), sampled at the nearest sample below each step's time
    // (the step kept as a fraction of samples, so that it does not drift at rates where 5 ms is not a whole number of
    // samples), up to the truncation.
    const double step = std::max(1.0, decay_step_ms * fs / 1000.0);
    for (double x = 0.0; x < static_cast<double>(nc); x += step) b.decay_db.push_back(d[static_cast<size_t>(x)]);
    return b;
}

RoomResult room_acoustics(const FraImpulse& imp) {
    RoomResult R;
    if (imp.partial || imp.samples.empty() || imp.sample_rate <= 0) return R;
    const double fs = static_cast<double>(imp.sample_rate);
    R.ok = true;
    R.run = imp.run;
    R.sample_rate = imp.sample_rate;
    R.decay_step_ms = kDecayStepMs;
    // the start (ISO 3382-1): the first sample within 0.1 s before the peak that reaches 20 dB below it
    // The 20 dB is the threshold pyfar takes from ISO 3382-1:2009, p. 22 (pyfar v0.8.1, MIT, pyfar/dsp/dsp.py,
    // find_impulse_response_start, lines 1568-1706, the threshold at lines 1570, 1575 and 1604-1605); in amplitude
    // |h| >= 0.1 |h_peak|, since 20 log10(0.1) = -20 dB. pyfar returns the sample just before the first one at or
    // above the threshold, searching from the record's first sample up to the peak (lines 1686-1693); here the first
    // sample at or above it is taken, and only within 0.1 s before the peak, a design choice; it also keeps noise or
    // a sweep's harmonic responses lying further ahead (Section 102) from setting the start. The peak is the FRA's
    // peak_frame when it lies inside the kept samples, else the largest |h| found here.
    const int64_t end_avail = imp.first_frame + static_cast<int64_t>(imp.samples.size());
    const auto at = [&](int64_t f) { return static_cast<double>(imp.samples[static_cast<size_t>(f - imp.first_frame)]); };
    int64_t peak_frame = imp.peak_frame;
    if (peak_frame < imp.first_frame || peak_frame >= end_avail) {
        peak_frame = imp.first_frame;
        double best = 0.0;
        for (int64_t f = imp.first_frame; f < end_avail; ++f) {
            const double v = std::fabs(at(f));
            if (v > best) {
                best = v;
                peak_frame = f;
            }
        }
    }
    const double peak = std::fabs(at(peak_frame));
    if (!(peak > 0.0)) {
        R.message = "No room parameters: the impulse response is zero.";
        return R;
    }
    int64_t start = peak_frame;
    const int64_t look = std::max<int64_t>(imp.first_frame, peak_frame - static_cast<int64_t>(0.1 * fs));
    for (int64_t f = look; f <= peak_frame; ++f)
        if (std::fabs(at(f)) >= 0.1 * peak) {
            start = f;
            break;
        }
    // the end: a sweep's response is covered at every frequency up to the tail's end after the origin (Section 46)
    // (Excitation 0 is the synchronized logarithmic sweep and 1 the linear sweep, interfaces.md, Section 13; past
    // tail_s after the origin a sweep's deconvolution no longer holds the response at every frequency,
    // framework_plan.md, Section 46.)
    int64_t end = std::min(imp.end_frame, end_avail);
    if ((imp.excitation == 0 || imp.excitation == 1) && imp.tail_s > 0)
        end = std::min(end, static_cast<int64_t>(std::llround(imp.tail_s * fs)));
    R.start_ms = 1000.0 * static_cast<double>(start) / fs;
    R.end_ms = 1000.0 * static_cast<double>(end) / fs;
    // At least 50 ms after the start, a design choice (Section 47); it is also C50's early-time limit.
    if (end - start < static_cast<int64_t>(0.05 * fs)) {
        R.message = "No room parameters: less than 50 ms of response after its start.";
        return R;
    }
    const size_t n = static_cast<size_t>(end - start);
    std::vector<double> x(n);
    for (size_t i = 0; i < n; ++i) x[i] = at(start + static_cast<int64_t>(i));
    // The band measured. Every run states one, an external trigger's too, whose Start the engine requires above 0 Hz
    // and its Stop above the Start (engine/src/fra_run.cpp). For a response that states none, 20 Hz to 0.45 fs, and
    // the top never above 0.45 fs: design choices (Section 47, Table 91, "Bands").
    // The broadband analysis below filters nothing; the band only sets the bandwidth B of its end-of-record test.
    double lo = imp.low_hz, hi = imp.high_hz;
    if (!(lo > 0) || !(hi > lo)) {
        lo = 20.0;
        hi = 0.45 * fs;
    }
    hi = std::min(hi, 0.45 * fs);
    std::vector<double> e(n);
    for (size_t i = 0; i < n; ++i) e[i] = x[i] * x[i];
    RoomBand bb = room_band(e, fs, hi - lo, kDecayStepMs);
    bb.label = "broadband";
    bb.low_hz = lo;
    bb.high_hz = hi;
    R.bands.push_back(bb);
    // octave bands with base-10 midbands 1000 x 10^(0.3 m), edges at 10^(+-0.15), inside the band measured, each
    // filtered on the time-reversed response so that the filter's own decay falls before the start; rev[n .. np) stay
    // zero, the silence before the start, and the band energy the filter moves into it is the direct sound's, added to
    // the start's sample (Section 109)
    // (The midbands and edges are IEC 61260-1:2014's base-10 octaves, f_m = 1000 x 10^(0.3 m) and f_m 10^(+-0.15),
    // framework_plan.md, Eq. 174, as python-acoustics v0.2.6 implements its Eqs. 1, 2, 4 and 5; see sti.cpp, sti_mtf,
    // for the file and lines. m = -4 .. 3 gives 63.1 Hz to 7943 Hz, nominally 63 Hz to 8 kHz. The backward filtering
    // is the time-reversed filtering that the plan takes from ISO 3382-2:2008 [AC2], Section 47.)
    const size_t np = n + static_cast<size_t>(std::ceil(kZerosBeforeStartS * fs));
    std::vector<double> rev(np, 0.0), y(np);
    for (int m = -4; m <= 3; ++m) {
        const double fm = 1000.0 * std::pow(10.0, 0.3 * m);
        const double f1 = fm * std::pow(10.0, -0.15), f2 = fm * std::pow(10.0, 0.15);
        if (f1 < lo || f2 > hi) continue;
        const std::vector<Biquad> sos = octave_sos(f1, f2, fs);
        for (size_t i = 0; i < n; ++i) rev[i] = x[n - 1 - i];
        sosfilt(sos, rev.data(), np, y.data(), nullptr);
        // y[0 .. n) is the filtered response backward (its last sample first), so y[n - 1 - i] is forward sample i
        // from the start; y[n .. np) is what fell into the zeros before the start, the direct sound's band energy
        // moved ahead of it (Eq. 445), counted in the start's sample as the user chose (Section 109).
        for (size_t i = 0; i < n; ++i) e[i] = y[n - 1 - i] * y[n - 1 - i];
        double before = 0.0;
        for (size_t i = n; i < np; ++i) before += y[i] * y[i];
        e[0] += before;
        RoomBand b = room_band(e, fs, f2 - f1, kDecayStepMs);
        b.label = kLabels[m + 4];
        b.centre_hz = fm;
        b.low_hz = f1;
        b.high_hz = f2;
        // ISO 3382-2 (time-reversed filtering): the band's width times the reverberation time at least 4 (Section 47)
        // (The plan takes the limit B T >= 4 for time-reversed filtering from ISO 3382-2:2008 [AC2]. A band-pass of
        // width B has its own decay, of the order of 1/B, which limits the shortest room decay it can measure
        // (Section 47); for an octave B = 0.7046 f_m, so at 125 Hz, B = 88.7 Hz, the limit means T >= 45 ms. T20 is
        // used, or EDT where T20 is not given.)
        const double T = std::isfinite(b.t20_s) ? b.t20_s : b.edt_s;
        if (std::isfinite(T) && (f2 - f1) * T < 4.0)
            b.note = join_note(b.note, "bandwidth times T under 4: the filter shortens the decay");
        R.bands.push_back(std::move(b));
    }
    if (R.bands.size() == 1) R.message = "No octave band lies inside the band measured; widen the sweep's band.";
    return R;
}

yyjson_mut_val* room_acoustics_json(yyjson_mut_doc* d, const RoomResult& r) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_str(d, o, "type", "fra_room");
    jset_int(d, o, "run", static_cast<int64_t>(r.run));
    jset_int(d, o, "sample_rate", r.sample_rate);
    jset_num(d, o, "start_ms", r.start_ms);
    jset_num(d, o, "end_ms", r.end_ms);
    jset_num(d, o, "decay_step_ms", r.decay_step_ms);
    yyjson_mut_val* bands = yyjson_mut_arr(d);
    for (const RoomBand& b : r.bands) {
        yyjson_mut_val* e = yyjson_mut_obj(d);
        jset_str(d, e, "label", b.label);
        jset_num(d, e, "centre_hz", b.centre_hz);
        jset_num(d, e, "low_hz", b.low_hz);
        jset_num(d, e, "high_hz", b.high_hz);
        jset_num_or_null(d, e, "edt_s", b.edt_s);
        jset_num_or_null(d, e, "t20_s", b.t20_s);
        jset_num_or_null(d, e, "t30_s", b.t30_s);
        jset_num_or_null(d, e, "r_edt", b.r_edt);
        jset_num_or_null(d, e, "r_t20", b.r_t20);
        jset_num_or_null(d, e, "r_t30", b.r_t30);
        jset_num_or_null(d, e, "curvature_pct", b.curvature_pct);
        jset_num_or_null(d, e, "c50_db", b.c50_db);
        jset_num_or_null(d, e, "c80_db", b.c80_db);
        jset_num_or_null(d, e, "d50", b.d50);
        jset_num_or_null(d, e, "ts_ms", b.ts_ms);
        jset_num_or_null(d, e, "inr_db", b.inr_db);
        jset_num_or_null(d, e, "crossing_ms", b.crossing_ms);
        jset_str(d, e, "note", b.note);
        // The decay curve rounded to 0.01 dB (Section 47, Table 91, "Decay curve transport", a design choice).
        yyjson_mut_val* dc = yyjson_mut_arr(d);
        for (double v : b.decay_db) yyjson_mut_arr_append(dc, yyjson_mut_real(d, std::round(v * 100.0) / 100.0));
        jset_val(d, e, "decay_db", dc);
        yyjson_mut_arr_append(bands, e);
    }
    jset_val(d, o, "bands", bands);
    jset_str(d, o, "message", r.message);
    return o;
}
