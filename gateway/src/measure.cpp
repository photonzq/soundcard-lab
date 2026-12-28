// Basic measurements of a waveform and of a spectrum (interfaces.md, Section 15): a port of
// frontend/scm_client/measure.py (see measure.h). numpy's argmax takes the first of equal values, as the loops here do.
#include "measure.h"

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <limits>

#include "fft.h"
#include "processing.h"

static const double kNaN = std::numeric_limits<double>::quiet_NaN();
static const double kPi = 3.14159265358979323846;

static double db10(double x) { return x > 0 ? 10.0 * std::log10(x) : kNaN; }
// Python's truth value of a power that may be None (NaN): neither None nor zero.
static bool truthy(double x) { return !std::isnan(x) && x != 0.0; }

int meas_lobe_by_code(int code, int def) {
    // the engine's window codes are the gateway's window kinds in the same order (spectrum.h, WindowKind; kWindowNames)
    return code >= 0 && code < kProcWindows ? kLobeHalfWidth[code] : def;
}

// A-weighting: the analytic expression of IEC 61672-1:2013, Annex E ("Analytical expressions for frequency-weightings
// C, A, and Z"), normalised to 0 dB at 1 kHz. Annex E defines the exact pole frequencies from f_r = 1000 Hz,
// f_L = 10^1.5 Hz, f_H = 10^3.9 Hz, f_A = 10^2.45 Hz, D = sqrt(1/2) via:
//   b = (1 / (1 - D)) * [f_r^2 + (f_L^2 * f_H^2) / f_r^2 - D * (f_L^2 + f_H^2)],  c = f_L^2 * f_H^2,
//   f_1 = sqrt((-b - sqrt(b^2 - 4c)) / 2) ~= 20.598997 Hz,  f_4 = sqrt((-b + sqrt(b^2 - 4c)) / 2) ~= 12194.217 Hz,
//   f_2 = ((3 - sqrt(5)) / 2) * f_A ~= 107.65265 Hz,        f_3 = ((3 + sqrt(5)) / 2) * f_A ~= 737.86223 Hz.
// The constants are these expressions' values rounded to eight significant figures (within 1.3e-8 of them, 1.5e-7 dB
// in the weighting from 10 Hz to 20 kHz); they stay literal so that main_check compares the same numbers
// (framework_plan.md, Section 167).
// Open-source code that computes the same: endolith's waveform-analysis (MIT licence), commit
// 3875474a60d0744e06c930dc8485663b6a63bd25, waveform_analysis/weighting_filters/ABC_weighting.py, function
// _derive_coefficients (lines 171-216), evaluates exactly these expressions for b, c and f_1 .. f_4 (with the 2002
// edition's clause numbers 5.4.6 to 5.4.11 in its comments), and ABC_weighting (lines 68-83) uses their values
// 20.598997057568145, 107.65264864304628, 737.8622307362899 and 12194.21714799801 Hz as its poles; rounded to eight
// figures these are the constants below. python-acoustics v0.2.6 (BSD-3-Clause licence),
// acoustics/standards/iec_61672_1_2013.py, weighting_function_a (lines 249-269), evaluates the same ratio,
// f_4^2 f^4 / ((f^2 + f_1^2) sqrt((f^2 + f_2^2)(f^2 + f_3^2)) (f^2 + f_4^2)), which its docstring labels equation E.6,
// with the rounded poles 20.60, 107.7, 737.9 and 12194.0 Hz (lines 228-236, its "section E.4.1") and a fixed
// normalisation of -2.000 dB (lines 239-245, "section E.4.2"); the code here normalises by dividing by the ratio's
// own value at 1 kHz instead (a_weighting_power), which makes the gain exactly 1 there.
static double a_ratio(double f) {
    constexpr double f1 = 20.598997, f2 = 107.65265, f3 = 737.86223, f4 = 12194.217;
    const double s = f * f;
    return (f4 * f4 * s * s) / ((s + f1 * f1) * std::sqrt((s + f2 * f2) * (s + f3 * f3)) * (s + f4 * f4));
}

double a_weighting_power(double f) {
    static const double a1k = a_ratio(1000.0);
    const double r = a_ratio(f) / a1k;
    return r * r;
}

// The A-weighting's power gains at bins 0 to n - 1 of spacing df, kept by each thread for the spacing they were made
// for: the rows of a spectrum, and the spectra that follow at the same settings, share them instead of evaluating the
// weighting per bin and row, about 0.7 of a row's 6.3 ms at 262 145 bins on the Linux test computer
// (performance_review.md, C8; meters_csv_and_dsp_review.md, row 22; framework_plan.md, Section 137). Each gain is
// a_weighting_power's value, so the results do not change.
static const double* a_weighting_bins(double df, int64_t n) {
    thread_local std::vector<double> gains;
    thread_local double gains_df = -1.0;
    if (!(gains_df == df) || static_cast<int64_t>(gains.size()) < n) {
        gains.resize(static_cast<size_t>(std::max<int64_t>(n, 0)));
        for (size_t i = 0; i < gains.size(); ++i) gains[i] = a_weighting_power(static_cast<double>(i) * df);
        gains_df = df;
    }
    return gains.data();
}

static int64_t argmax(const double* v, int64_t n) {
    int64_t k = 0;
    for (int64_t i = 1; i < n; ++i)
        if (v[i] > v[k]) k = i;
    return k;
}

static double sum_range(const double* p, int64_t a, int64_t b) {
    double s = 0.0;
    for (int64_t i = a; i < b; ++i) s += p[i];
    return s;
}

// Power of the line at bin k: the sum over its main lobe of 2 h + 1 bins, inside the band, over the window's equivalent
// noise bandwidth; NaN (None) if the lobe leaves the band. (Why the lobe's sum over NENBW is the line's power, from
// Parseval's relation and Heinzel's Eq. 21: processing.h, spectrum_peak.)
static double lobe_power(const double* p, int64_t k, int h, int64_t k_lo, int64_t k_hi, double enbw_bins) {
    const int64_t a = k - h, b = k + h + 1;
    if (a < k_lo || b > k_hi + 1) return kNaN;
    return sum_range(p, a, b) / enbw_bins;
}

// The band's bins from f_lo to f_hi, starting above DC's main lobe: bins 0 to lobe hold the segment's DC (an offset,
// and the mean the spectrum removes from each segment, spread by the window), which is no part of an audio band; with
// wide bins (8192 points at 192 kHz: 23.4 Hz) a band from 20 Hz would otherwise take DC's lobe in as noise.
static void band_limits(uint32_t n_bins, double fs, double nfft, double f_lo, double f_hi, int lobe, double* df,
                        int64_t* k_lo, int64_t* k_hi) {
    *df = fs / nfft;
    *k_lo = std::max<int64_t>(static_cast<int64_t>(lobe) + 1, static_cast<int64_t>(std::ceil(f_lo / *df)));
    *k_hi = std::min<int64_t>(static_cast<int64_t>(n_bins) - 1, static_cast<int64_t>(std::floor(std::min(f_hi, fs / 2) / *df)));
}

static void zero_slice(std::vector<double>* v, int64_t a, int64_t b) {  // v[a:b] = 0 with Python's clipping, a >= 0
    const int64_t n = static_cast<int64_t>(v->size());
    for (int64_t i = std::max<int64_t>(0, a); i < std::min(b, n); ++i) (*v)[i] = 0.0;
}

// Intermodulation of the two largest tones in the band (measure.py, intermod). With f_a < f_b the two tones and P_a,
// P_b their powers, the method follows the frequency ratio f_b / f_a, as in ARTA's automatic choice:
//
// - above 7, modulation distortion (SMPTE 60 Hz and 7 kHz, DIN 250 Hz and 8 kHz, AES17 41 Hz and 7993 Hz, all 4:1):
//   the sidebands f_b +- f_a (second order) and f_b +- 2 f_a (third order); IMD = sqrt(sum of the four sideband powers
//   / P_b), and d2, d3 the same over the two sidebands of each order (root-sum-square, as REW, Multi-Instrument and
//   the R&S analysers report; adding the two sideband amplitudes instead reads 3 dB higher for equal sidebands);
// - below 2, difference-frequency distortion (CCIF twin tone, 19 and 20 kHz, 1:1): d2 = A(f_b - f_a) / (A_a + A_b),
//   d3 = (A(2 f_a - f_b) + A(2 f_b - f_a)) / (A_a + A_b) with A = sqrt(2 P) the amplitudes, and IMD the
//   root-sum-square of the three products over sqrt(P_a + P_b);
// - in between, the power method: IMD = sqrt(sum of the products of orders 2 and 3, f_b +- f_a, 2 f_a +- f_b and
//   2 f_b +- f_a, over P_a + P_b).
//
// A product whose lobe leaves the band or overlaps a tone's lobe is left out and listed with dbc None.
//
// The sources (copies kept in notes/framework/sources/distortion/):
// - The choice by the ratio: I. Mateljan, ARTA User Manual, version 1.9.8, ARTALABS, December 2024, Section 2.8.1,
//   "Calculation and report of intermodulation distortion in ARTA", p. 50: below f2/f1 = 2 the CCIF method (DFD2 and
//   DFD3), above 7 the DIN (SMPTE) method, between 2 and 7 the power method. The thresholds 2 and 7 are ARTA's.
// - The modulation distortion: "the squares of the four intermodulation products formed by the 2nd-order
//   intermodulation distortion (f2 + f1 and f2 - f1) and the 3rd-order intermodulation distortion (f2 + 2f1 and
//   f2 - 2f1) are added up and the result referred to the level of signal f2" (K. Schiffner, Rohde & Schwarz
//   application note 1GA64_1E, 2014, Section 5.3, p. 18, after IEC 60268-3); the same page gives AES17's pair, 41 Hz
//   and 7993 Hz at 4:1. ARTA's IMD_DIN (Section 2.8.1, p. 49) instead adds the two sidebands of an order as
//   amplitudes, (I(f2 + n f1) + I(f2 - n f1))^2, before the root of the sum over the orders; for two equal sidebands
//   that reads sqrt(2) times (3 dB) higher than the sum of powers used here (framework_plan.md, Section 21).
// - The difference-frequency distortion: DFD2 = I(f2 - f1) / (I(f1) + I(f2)) and DFD3 = (I(2 f2 - f1) +
//   I(2 f1 - f2)) / (I(f1) + I(f2)) with I the amplitudes, as ARTA gives them after IEC 60268-3 (Section 2.8.1,
//   p. 49), for the CCIF pair of 19 and 20 kHz at 1:1 (the same page).
// - The power method: ARTA's IMD_power (Section 2.8.1, p. 48) is the root of the products' power over the total
//   power, I(f1)^2 + I(f2)^2 plus the products; the code here divides by P_a + P_b alone, which reads higher by a
//   factor of sqrt(1 + products / (P_a + P_b)), a difference below 0.05 dB while the products stay below -20 dB.
MeasIntermod meas_intermod(const double* p, uint32_t n_bins, double fs, double nfft, double enbw_bins, int lobe,
                           double f_lo, double f_hi, double within_db) {
    MeasIntermod out{};
    out.valid = false;
    double df;
    int64_t k_lo, k_hi;
    band_limits(n_bins, fs, nfft, f_lo, f_hi, lobe, &df, &k_lo, &k_hi);
    const int h = lobe;
    // room for two lobes with their guards (4 h + 4 bins), a design choice of measure.py
    if (k_hi - k_lo < 4 * h + 4) return out;
    const int64_t nb = k_hi - k_lo + 1;
    const int64_t i1 = argmax(p + k_lo, nb);
    const int64_t k1 = k_lo + i1;
    std::vector<double> masked(p + k_lo, p + k_hi + 1);
    // the largest tone's lobe and a guard of h bins on each side hidden before the second search
    zero_slice(&masked, std::max<int64_t>(0, i1 - 2 * h), i1 + 2 * h + 1);
    // its harmonics 2 to 5 hidden too (their lobes, k n +- h), a design choice of measure.py
    for (int n = 2; n < 6; ++n) {  // harmonics of the largest tone are not a second tone
        const int64_t kn = static_cast<int64_t>(round_half_even(static_cast<double>(n * k1)));
        const int64_t a = kn - h - k_lo, b = kn + h + 1 - k_lo;
        if (a >= 0 && a < nb) zero_slice(&masked, a, std::max<int64_t>(0, b));
    }
    const int64_t k2 = k_lo + argmax(masked.data(), nb);
    const double p1 = lobe_power(p, k1, h, k_lo, k_hi, enbw_bins);
    const double p2 = lobe_power(p, k2, h, k_lo, k_hi, enbw_bins);
    if (!truthy(p1) || !truthy(p2) || 10.0 * std::log10(p2 / p1) < -within_db) return out;

    auto centre = [&](int64_t k) {
        double s = 0.0, m = 0.0;
        for (int64_t i = k - h; i < k + h + 1; ++i) {
            s += p[i];
            m += static_cast<double>(i) * p[i];
        }
        return m / s * df;
    };
    int64_t ka = k1, kb = k2;
    double pa = p1, pb = p2, fa = centre(k1), fb = centre(k2);
    if (fb < fa) {  // sorted by frequency
        std::swap(ka, kb);
        std::swap(pa, pb);
        std::swap(fa, fb);
    }
    const double ratio = fb / fa;
    // A product's power at its nearest bin, or NaN when its lobe would overlap a tone's (centres within 2 h bins:
    // two lobes of half width h touch at a distance of 2 h).
    auto product = [&](double f) {
        const int64_t k = static_cast<int64_t>(round_half_even(f / df));
        if (std::llabs(k - ka) <= 2 * h || std::llabs(k - kb) <= 2 * h) return kNaN;
        return lobe_power(p, k, h, k_lo, k_hi, enbw_bins);
    };
    out.valid = true;
    out.f_low_hz = fa;
    out.f_high_hz = fb;
    out.level_low_dbfs = db10(2 * pa);
    out.level_high_dbfs = db10(2 * pb);
    auto add = [&](double f, int order, double pw, double ref) {
        out.products.push_back({f, order, truthy(pw) ? db10(pw / ref) : kNaN});
    };
    auto or0 = [](double x) { return truthy(x) ? x : 0.0; };
    if (ratio > 7) {
        out.method = IMD_MODULATION;
        const double s2[2] = {product(fb - fa), product(fb + fa)};
        const double s3[2] = {product(fb - 2 * fa), product(fb + 2 * fa)};
        add(fb - fa, 2, s2[0], pb);
        add(fb + fa, 2, s2[1], pb);
        add(fb - 2 * fa, 3, s3[0], pb);
        add(fb + 2 * fa, 3, s3[1], pb);
        const double d2 = or0(s2[0]) + or0(s2[1]);
        const double d3 = or0(s3[0]) + or0(s3[1]);
        out.d2_pct = 100.0 * std::sqrt(d2 / pb);
        out.d3_pct = 100.0 * std::sqrt(d3 / pb);
        out.imd_pct = 100.0 * std::sqrt((d2 + d3) / pb);
        out.imd_db = db10((d2 + d3) / pb);
    } else if (ratio < 2) {
        out.method = IMD_DIFFERENCE;
        // the amplitudes from the powers, A = sqrt(2 P) (a sine of peak A has the power A^2 / 2), for ARTA's DFD2 and
        // DFD3, which refer the products' amplitudes to I(f1) + I(f2)
        const double amp = std::sqrt(2 * pa) + std::sqrt(2 * pb);
        const double q2 = product(fb - fa);
        const double q3[2] = {product(2 * fa - fb), product(2 * fb - fa)};
        add(fb - fa, 2, q2, pa + pb);
        add(2 * fa - fb, 3, q3[0], pa + pb);
        add(2 * fb - fa, 3, q3[1], pa + pb);
        out.d2_pct = truthy(q2) ? 100.0 * std::sqrt(2 * q2) / amp : 0.0;
        double s = 0.0;
        for (double x : q3)
            if (truthy(x)) s += std::sqrt(2 * x);
        out.d3_pct = 100.0 * s / amp;
        const double tot = or0(q2) + or0(q3[0]) + or0(q3[1]);
        out.imd_pct = 100.0 * std::sqrt(tot / (pa + pb));
        out.imd_db = db10(tot / (pa + pb));
    } else {
        out.method = IMD_POWER;
        const double fs6[6] = {fb - fa, fb + fa, std::fabs(2 * fa - fb), 2 * fa + fb, 2 * fb - fa, 2 * fb + fa};
        const int ord[6] = {2, 2, 3, 3, 3, 3};
        double tot = 0.0;
        for (int i = 0; i < 6; ++i) {
            const double pw = product(fs6[i]);
            add(fs6[i], ord[i], pw, pa + pb);
            tot += or0(pw);
        }
        out.d2_pct = out.d3_pct = kNaN;
        out.imd_pct = 100.0 * std::sqrt(tot / (pa + pb));
        out.imd_db = db10(tot / (pa + pb));
    }
    return out;
}

// Total distortion + noise (TD+N) of a multitone signal in the band f_lo .. f_hi (measure.py, multitone_tdn). Finds
// all tones within `within_db` of the strongest tone (and at least 20 dB above the band's median bin power so broadband
// noise is not mistaken for tones), sums their main-lobe powers P_tones, and reports
// TD+N = sqrt((P_band - P_tones) / P_tones) in % and dB.
// The median of n values (the mean of the two middle ones for an even n), found by selection in linear time
// rather than by sorting them all: the readout's measurements take it five times a second over every bin of a
// band, and the full sort was the gateway's largest single cost with a page open (performance_review.md, The server
// on a small board). nth_element places the value that a sort would put at a position there, so the result is the
// sort's to the last bit. numpy.median, which measure.py calls, works the same way: numpy 2.3.5,
// numpy/lib/_function_base_impl.py, _median (lines 4025-4072, BSD-3-Clause licence), partitions the array at the
// middle index or the two middle indices (kth = [n/2 - 1, n/2] for an even n) and takes the mean of the one or two
// values there.
static double median_of(const double* v, int64_t n) {
    std::vector<double> s(v, v + n);
    const auto mid = s.begin() + n / 2;
    std::nth_element(s.begin(), mid, s.end());
    if (n % 2) return *mid;
    const double below = *std::max_element(s.begin(), mid);  // the largest of the lower half: the sort's [n/2 - 1]
    return 0.5 * (below + *mid);
}

MeasMultitone meas_multitone_tdn(const double* p, uint32_t n_bins, double fs, double nfft, double enbw_bins, int lobe,
                                 double f_lo, double f_hi, double within_db, int min_tones, int max_tones) {
    MeasMultitone out{};
    out.valid = false;
    double df;
    int64_t k_lo, k_hi;
    band_limits(n_bins, fs, nfft, f_lo, f_hi, lobe, &df, &k_lo, &k_hi);
    const int h = lobe;
    // at least room for three lobes with their guards (6 h + 6 bins), the least a multitone of min_tones = 3 needs;
    // a design choice of measure.py
    if (k_hi - k_lo < 6 * h + 6) return out;
    const int64_t nb = k_hi - k_lo + 1;
    const double med = median_of(p + k_lo, nb);
    std::vector<double> masked(p + k_lo, p + k_hi + 1);
    std::vector<double> tones;
    double p_max = kNaN;
    // The tones are taken largest first; each one found has its lobe and a guard of h bins on each side (2 h either
    // side of its peak) zeroed so that the next search finds another. A bin counts as a tone only above 100 times the
    // band's median bin (20 dB, the threshold the comment above states, a design choice of measure.py). For Gaussian
    // noise in a single segment each bin's power is exponentially distributed, P(X > x) = exp(-x / mean), with the
    // median ln 2 times the mean; a bin above 100 medians then has the probability exp(-100 ln 2) = 2^-100, so the
    // threshold passes no noise bin (averaging narrows the distribution further).
    for (int t = 0; t < max_tones; ++t) {
        const int64_t i = argmax(masked.data(), nb);
        const double peak_val = masked[i];
        if (peak_val <= 0 || (med > 0 && peak_val < 100.0 * med)) break;
        const double pk = lobe_power(p, k_lo + i, h, k_lo, k_hi, enbw_bins);
        zero_slice(&masked, std::max<int64_t>(0, i - 2 * h), i + 2 * h + 1);
        if (!truthy(pk)) continue;
        if (std::isnan(p_max))
            p_max = pk;
        else if (10.0 * std::log10(pk / p_max) < -within_db)
            break;
        tones.push_back(pk);
    }
    if (static_cast<int>(tones.size()) < min_tones) return out;
    double p_tones = 0.0;
    for (double x : tones) p_tones += x;
    const double p_band = sum_range(p, k_lo, k_hi + 1) / enbw_bins;
    const double p_tdn = std::max(0.0, p_band - p_tones);
    out.valid = true;
    out.tones = static_cast<int>(tones.size());
    out.total_dbfs = db10(2.0 * p_tones);
    out.tdn_pct = p_tdn > 0 ? 100.0 * std::sqrt(p_tdn / p_tones) : 0.0;
    out.tdn_db = p_tdn > 0 ? db10(p_tdn / p_tones) : kNaN;
    return out;
}

// Dynamic intermodulation (DIM 30, DIM 100): 3.15 kHz square wave through a single pole at 30 or 100 kHz, plus a
// 15 kHz sine at a quarter of its amplitude (framework_plan.md, Section 21, Table 33). Reads the nine products from
// 0.75 to 13.35 kHz (5 fq - fs .. 9 fq - fs and fs - 4 fq .. fs - fq) and reports their root-sum-square over the
// 15 kHz sine, together with d2 (the 5 products of odd square harmonics beating with fs) and d3 (the 4 products of
// even differences of square harmonics beating with fs).
// The source: K. Schiffner, Rohde & Schwarz application note 1GA64_1E, 2014, Section 5.5, "Dynamic Intermodulation
// (DIM)", pp. 20-21, after IEC 60268-3: a rectangular signal of 3.15 kHz band-limited by a single-pole low-pass at
// 30 kHz (100 kHz also permissible) and a 15 kHz sine "12 dB below that of the rectangular signal" (4:1 in amplitude,
// 20 log10 4 = 12.04 dB); the nine products of its Fig. 10 table, 5fq - fs (0.75 kHz) to 9fq - fs (13.35 kHz); "the
// sum of the squares of the products is formed, referred to the RMS value of the sinusoidal signal" (p. 21). The
// split into d2 and d3 is measure.py's own grouping, which the note does not give.
// The tolerances below (the search windows, the frequency and level limits) are design choices of measure.py, each
// set around the level the method's signal gives; their derivations are next to them.
MeasDim meas_dim(const double* p, uint32_t n_bins, double fs, double nfft, double enbw_bins, int lobe, double f_lo,
                 double f_hi) {
    MeasDim out{};
    out.valid = false;
    double df;
    int64_t k_lo, k_hi;
    band_limits(n_bins, fs, nfft, f_lo, f_hi, lobe, &df, &k_lo, &k_hi);
    const int h = lobe;
    const double f_top = std::min(f_hi, 0.5 * fs);
    // the band must hold the 3.15 kHz fundamental's lobe and the 15 kHz sine's lobe (the method's frequencies)
    if (k_hi - k_lo < 6 * h + 6 || f_lo > 3150.0 - h * df || f_top < 15000.0 + h * df) return out;
    // Require enough frequency resolution to separate 15000 Hz from 5 * 3150 = 15750 Hz (750 Hz gap).
    // A main lobe is (2 h + 1) df wide; if it reaches 750 Hz the sine's lobe and the fifth harmonic's overlap.
    if ((2 * h + 1) * df >= 750.0) return out;

    const int64_t nb = k_hi - k_lo + 1;
    const double p_band_max = p[k_lo + argmax(p + k_lo, nb)];
    if (!(p_band_max > 0.0)) return out;
    const double med = median_of(p + k_lo, nb);

    auto peak_in = [&](double f_a, double f_b) -> int64_t {
        const int64_t ka = std::max<int64_t>(k_lo, static_cast<int64_t>(std::floor(f_a / df)));
        const int64_t kb = std::min<int64_t>(k_hi, static_cast<int64_t>(std::ceil(f_b / df)));
        if (ka > kb) return -1;
        return ka + argmax(p + ka, kb - ka + 1);
    };
    // the largest bins within +-100 Hz of 3.15 kHz and +-300 Hz of 15 kHz (design choices), each 20 dB above the
    // band's median bin as in meas_multitone_tdn
    const int64_t kq = peak_in(3050.0, 3250.0);
    const int64_t ks = peak_in(14700.0, 15300.0);
    if (kq < 0 || ks < 0 || std::llabs(ks - kq) <= 2 * h) return out;
    if (med > 0.0 && (p[kq] < 100.0 * med || p[ks] < 100.0 * med)) return out;

    const double pq = lobe_power(p, kq, h, k_lo, k_hi, enbw_bins);
    const double ps = lobe_power(p, ks, h, k_lo, k_hi, enbw_bins);
    if (!truthy(pq) || !truthy(ps)) return out;

    auto centre = [&](int64_t k) {
        double s = 0.0, m = 0.0;
        for (int64_t i = k - h; i <= k + h; ++i) {
            s += p[i];
            m += static_cast<double>(i) * p[i];
        }
        return s > 0.0 ? m / s * df : static_cast<double>(k) * df;
    };
    const double fq = centre(kq);
    const double fs_tone = centre(ks);
    // the centres within 30 Hz of 3.15 kHz and 80 Hz of 15 kHz, or two bins where the bins are wider (design choices)
    if (std::fabs(fq - 3150.0) > std::max(30.0, 2.0 * df) ||
        std::fabs(fs_tone - 15000.0) > std::max(80.0, 2.0 * df))
        return out;

    // The 3.15 kHz fundamental must be near the top of the band (within 6 dB of the strongest bin), and the 15 kHz
    // sine at roughly 1/4 of the square amplitude (-14 dB below fq fundamental, allowing +-14 dB DUT variation).
    // Derivation of the -14 dB: a square wave of peak A has the fundamental 4 A / pi; the sine of peak A / 4 then lies
    // at 20 log10((A / 4) / (4 A / pi)) = 20 log10(pi / 16) = -14.14 dB below it. The 0.25 in power is 6.02 dB. The
    // window from -28 to +3 dB is a design choice.
    if (p[kq] < 0.25 * p_band_max) return out;
    const double s_rel = db10(ps / pq);
    if (std::isnan(s_rel) || s_rel < -28.0 || s_rel > 3.0) return out;

    // Require the square wave's 3rd harmonic (~9450 Hz) and, when in band, 5th harmonic (~15750 Hz), so two pure
    // sines at 3.15 kHz and 15 kHz are not mistaken for DIM.
    // The expected levels: an ideal square wave's odd harmonic n has the amplitude 1/n of the fundamental's,
    // 20 log10(1/3) = -9.54 dB and 20 log10(1/5) = -13.98 dB; the single pole of 30 kHz lowers them further by
    // 20 log10(|H(n fq)| / |H(fq)|) with |H(f)| = 1 / sqrt(1 + (f / 30 kHz)^2), to -9.91 dB and -14.99 dB (with
    // 100 kHz: -9.58 dB and -14.08 dB). The windows, -22 to -3 dB for the third and -28 to -6 dB for the fifth, are
    // design choices around these.
    const int64_t k3 = static_cast<int64_t>(round_half_even(3.0 * fq / df));
    const double p3 = lobe_power(p, k3, h, k_lo, k_hi, enbw_bins);
    if (!truthy(p3) || (med > 0.0 && p[k3] < 100.0 * med)) return out;
    const double h3_rel = db10(p3 / pq);
    if (std::isnan(h3_rel) || h3_rel < -22.0 || h3_rel > -3.0) return out;

    if (5.0 * fq <= f_top - h * df) {
        const int64_t k5 = static_cast<int64_t>(round_half_even(5.0 * fq / df));
        if (std::llabs(k5 - ks) <= 2 * h) return out;
        const double p5 = lobe_power(p, k5, h, k_lo, k_hi, enbw_bins);
        if (!truthy(p5) || (med > 0.0 && p[k5] < 100.0 * med)) return out;
        const double h5_rel = db10(p5 / pq);
        if (std::isnan(h5_rel) || h5_rel < -28.0 || h5_rel > -6.0) return out;
    }

    const int64_t block[6] = {
        kq,
        static_cast<int64_t>(round_half_even(2.0 * fq / df)),
        k3,
        static_cast<int64_t>(round_half_even(4.0 * fq / df)),
        static_cast<int64_t>(round_half_even(5.0 * fq / df)),
        ks,
    };
    auto product = [&](double f) {
        const int64_t k = static_cast<int64_t>(round_half_even(f / df));
        for (int64_t kb : block)
            if (std::llabs(k - kb) <= 2 * h) return kNaN;
        return lobe_power(p, k, h, k_lo, k_hi, enbw_bins);
    };

    // The nine products in the order of 1GA64_1E's Fig. 10 table (p. 20), U5, U4, U6, U3, U7, U2, U8, U1, U9; the
    // order numbers 2 and 3 are measure.py's grouping (odd square harmonics with fs: 2; even ones: 3). The products
    // read are those of the tones found, fq and fs_tone, not of the nominal 3150 and 15000 Hz.
    const struct { double f; int order; } specs[9] = {
        {5.0 * fq - fs_tone, 2},   // 0.75 kHz
        {fs_tone - 4.0 * fq, 3},   // 2.40 kHz
        {6.0 * fq - fs_tone, 3},   // 3.90 kHz
        {fs_tone - 3.0 * fq, 2},   // 5.55 kHz
        {7.0 * fq - fs_tone, 2},   // 7.05 kHz
        {fs_tone - 2.0 * fq, 3},   // 8.70 kHz
        {8.0 * fq - fs_tone, 3},   // 10.20 kHz
        {fs_tone - fq, 2},         // 11.85 kHz
        {9.0 * fq - fs_tone, 2},   // 13.35 kHz
    };
    out.valid = true;
    out.fq_hz = fq;
    out.fs_hz = fs_tone;
    out.level_q_dbfs = db10(2.0 * pq);
    out.level_s_dbfs = db10(2.0 * ps);
    double tot2 = 0.0, tot3 = 0.0;
    for (const auto& sp : specs) {
        const double pw = product(sp.f);
        out.products.push_back({sp.f, sp.order, truthy(pw) ? db10(pw / ps) : kNaN});
        if (truthy(pw)) {
            if (sp.order == 2) tot2 += pw;
            else tot3 += pw;
        }
    }
    const double tot = tot2 + tot3;
    out.d2_pct = 100.0 * std::sqrt(tot2 / ps);
    out.d3_pct = 100.0 * std::sqrt(tot3 / ps);
    out.dim_pct = 100.0 * std::sqrt(tot / ps);
    out.dim_db = db10(tot / ps);
    return out;
}

std::vector<MeasCrosstalk> meas_crosstalk(const double* p, uint32_t channels, uint32_t n_bins, double fs, double nfft,
                                          double enbw_bins, int lobe, double f_lo, double f_hi,
                                          double min_separation_db) {
    // Crosstalk: the power that the loudest channel's tone leaves in each other channel's lobe at the same bins, over
    // the tone's power (a level in dB below it). A channel's reading is given only when it lies at least
    // min_separation_db below the tone (20 dB by default, measure.py's design choice), so that a second driven
    // channel is not reported as crosstalk.
    std::vector<MeasCrosstalk> out(channels);
    for (MeasCrosstalk& x : out) x.valid = false;
    if (channels < 2) return out;
    double df;
    int64_t k_lo, k_hi;
    band_limits(n_bins, fs, nfft, f_lo, f_hi, lobe, &df, &k_lo, &k_hi);
    const int h = lobe;
    if (k_hi - k_lo < 2 * h + 2) return out;
    int best_ch = -1;
    int64_t best_k = -1;
    double best_p = 0.0;
    for (uint32_t c = 0; c < channels; ++c) {
        const double* row = p + static_cast<size_t>(c) * n_bins;
        const int64_t k = k_lo + argmax(row + k_lo, k_hi - k_lo + 1);
        const double pk = lobe_power(row, k, h, k_lo, k_hi, enbw_bins);
        if (truthy(pk) && pk > best_p) {
            best_ch = static_cast<int>(c);
            best_k = k;
            best_p = pk;
        }
    }
    if (best_ch < 0 || best_p <= 0) return out;
    const double* src = p + static_cast<size_t>(best_ch) * n_bins;
    double s = 0.0, m = 0.0;
    for (int64_t i = best_k - h; i < best_k + h + 1; ++i) {
        s += src[i];
        m += static_cast<double>(i) * src[i];
    }
    const double f_src = m / s * df;
    for (uint32_t c = 0; c < channels; ++c) {
        if (static_cast<int>(c) == best_ch) continue;
        const double p_leak = lobe_power(p + static_cast<size_t>(c) * n_bins, best_k, h, k_lo, k_hi, enbw_bins);
        if (std::isnan(p_leak)) continue;
        const double ratio_db = p_leak > 0 ? db10(p_leak / best_p) : kNaN;
        if (!std::isnan(ratio_db) && ratio_db <= -min_separation_db) out[c] = {true, best_ch, f_src, ratio_db};
    }
    return out;
}

// The J-test's lines relative to its tone (framework_plan.md, Section 48.3, Eq. 187): the line k as a sine's peak,
// 20 log10(4 a / (P sin(pi k / P))) dBFS with a = 2^-b and P = 192, less the tone's 20 log10(sqrt(2) / 2) dBFS.
// Derivation of the line: the J-test adds to its fs/4 tone a square wave of one LSB, 2 a in full-scale units, that
// is 0 for 96 samples and -2a for the next 96 (P = 192, the J-test's period; arb_table.cpp, arb_preset). The DFT of a
// sampled square wave of period P and step 2a has, at the odd harmonics k, the magnitude
// |X_k| = 2a |1 - e^(-j pi k)| / |1 - e^(-j 2 pi k / P)| = 4a / (2 sin(pi k / P)), and as a sine's peak the line
// is 2 |X_k| / P = 4a / (P sin(pi k / P)). The tone's samples, +-1/2 FS, are those of a sine at fs/4 of peak
// sqrt(2) / 2 (Section 48.3), -3.01 dBFS.
double jtest_expected_dbc(int k, int bits) {
    const double a = std::ldexp(1.0, -bits);
    const double line = 20.0 * std::log10(4.0 * a / (192.0 * std::sin(kPi * k / 192.0)));
    return line - 20.0 * std::log10(std::sqrt(2.0) / 2.0);
}

// The J-test reading (framework_plan.md, Section 87; interfaces.md, Section 18.1). The tone is the largest line above
// DC's lobe and f_t the power-weighted centre of its lobe, so the lines follow the J-test's own clock: the line k lies
// at k f_t / 48 (k f_J / 192 with f_J = 4 f_t the rate the J-test was played at), whatever the input's rate. For each
// line of Stereophile's band (k = 35 to 61, within 13 f_J / 192 of the tone) and the LSB square wave's lowest two
// (k = 1, 3):
// - its power M: the main lobe's sum over the noise bandwidth, as meas_intermod reads a product, relative to the
//   tone's power; left out where its lobe leaves the spectrum or lies within 2 h bins of the tone's or another odd
//   line's centre;
// - the floor F: the median bin of the bins between the neighbouring odd lines (k - 2 to k + 2) outside every odd
//   line's and the tone's lobe and a guard of h bins, times the lobe's 2 h + 1 bins over the noise bandwidth: the power
//   the floor puts in a line's lobe. The median reads up to 1.6 dB below the mean bin for a single FFT frame (ln 2 for
//   an exponential distribution) and approaches it as frames are averaged; a spur between the lines moves it little;
//   (the bin power of Gaussian noise in one frame is exponentially distributed, whose median is ln 2 times its mean,
//   10 log10(ln 2) = -1.59 dB; the mean of N frames tends to a normal distribution whose median equals its mean)
// - above: M exceeds F by margin_db;
// - Eq. (325): a jitter sideband S adds to the line E of Eq. (187) as a vector of unknown phase, so with amplitudes
//   relative to the tone |M - E| <= S <= M + E, and by Eq. (188) the jitter, peak to peak, J = 4 S / omega_t. The
//   noise in the line's lobe adds to M too, by up to f_a = sqrt(10^(margin/10) F) as an amplitude, the floor and the
//   margin: the bounds taken are max(0, |M - E| - f_a) <= S <= M + E + f_a. Without f_a a 24-bit J-test's line k = 1,
//   11.4 dB above white noise at 120 dB, claimed 0.26 ps that the signal did not hold (gateway/checks/main_check.cpp,
//   check_jtest; framework_plan.md, Section 87.6). A line within the floor proves nothing (no lower bound), and its
//   true amplitude is at most f_a.
MeasJtest meas_jtest(const double* p, uint32_t n_bins, double fs, double nfft, double enbw_bins, int lobe, int bits,
                     double margin_db) {
    MeasJtest out{};
    out.valid = false;
    out.bits = bits;
    out.margin_db = margin_db;
    out.jitter_s = kNaN;
    out.bound_s = kNaN;
    const int h = lobe;
    const double df = fs / nfft;
    const int64_t k_lo = static_cast<int64_t>(h) + 1, k_hi = static_cast<int64_t>(n_bins) - 1;
    if (k_hi - k_lo < 4 * h + 4 || !(df > 0.0) || !(enbw_bins > 0.0)) return out;
    const int64_t kt = k_lo + argmax(p + k_lo, k_hi - k_lo + 1);
    const double pt = lobe_power(p, kt, h, k_lo, k_hi, enbw_bins);
    if (!truthy(pt) || pt < 0.0) return out;
    double s = 0.0, m = 0.0;
    for (int64_t i = kt - h; i <= kt + h; ++i) {
        s += p[i];
        m += static_cast<double>(i) * p[i];
    }
    const double ft = m / s * df;
    // the tone lies at f_J / 4, so the J-test's line spacing f_J / 192 is f_t / 48 (192 / 4 = 48)
    const double u = ft / 48.0;  // f_J / 192
    const double omega = 2.0 * kPi * ft;
    out.valid = true;
    out.tone_hz = ft;
    out.tone_dbfs = db10(2.0 * pt);
    out.rate_hz = 4.0 * ft;
    const double thr = std::pow(10.0, margin_db / 10.0);
    auto centre = [&](int k) { return static_cast<int64_t>(round_half_even(k * u / df)); };
    // The lines read (the comment above the function): k = 1 and 3, the LSB square wave's lowest, and the odd k from
    // 35 to 61, the lines within 13 line spacings of the tone at k = 48 (48 - 13 = 35, 48 + 13 = 61), Stereophile's
    // band about the tone (framework_plan.md, Sections 48.3 and 87).
    static const int kLines[16] = {1, 3, 35, 37, 39, 41, 43, 45, 47, 49, 51, 53, 55, 57, 59, 61};
    // Odd lines lie 2 u apart, so the floor's bins are sought within 2 u on either side of the line.
    const int64_t span = static_cast<int64_t>(std::ceil(2.0 * u / df));  // to the neighbouring odd lines
    std::vector<double> free_bins;
    for (int k : kLines) {
        MeasJtestLine ln{};
        ln.k = k;
        ln.freq_hz = k * u;
        ln.expected_dbc = jtest_expected_dbc(k, bits);
        ln.dbc = ln.floor_dbc = ln.jitter_lo_s = ln.jitter_hi_s = kNaN;
        ln.above = false;
        const int64_t c = centre(k);
        // the centres near this line: the odd lines k - 4 to k + 4 and the tone (48 u)
        int64_t near[6];
        int nn = 0;
        for (int j = k - 4; j <= k + 4; j += 2)
            if (j > 0) near[nn++] = centre(j);
        near[nn++] = kt;
        bool clear = c - h >= k_lo && c + h <= k_hi;
        for (int i = 0; i < nn && clear; ++i)
            if (near[i] != c && std::llabs(near[i] - c) <= 2 * h) clear = false;
        // the floor beside the line
        free_bins.clear();
        for (int64_t i = std::max(k_lo, c - span); i <= std::min(k_hi, c + span); ++i) {
            bool in_lobe = false;
            for (int j = 0; j < nn && !in_lobe; ++j) in_lobe = std::llabs(i - near[j]) <= 2 * h;
            if (!in_lobe) free_bins.push_back(p[i]);
        }
        double fp = kNaN;
        // at least 8 free bins for the median (a design choice)
        if (free_bins.size() >= 8) {
            fp = (2 * h + 1) * median_of(free_bins.data(), static_cast<int64_t>(free_bins.size())) / enbw_bins;
            ln.floor_dbc = fp > 0.0 ? db10(fp / pt) : kNaN;
        }
        const double e = std::pow(10.0, ln.expected_dbc / 20.0);
        if (clear) {
            const double mp = lobe_power(p, c, h, k_lo, k_hi, enbw_bins);
            if (!std::isnan(mp)) {
                ln.dbc = mp > 0.0 ? db10(mp / pt) : kNaN;
                const double ma = std::sqrt(std::max(0.0, mp) / pt);
                ln.above = !std::isnan(fp) && mp > thr * fp;
                const double fa = std::isnan(fp) ? 0.0 : std::sqrt(thr * fp / pt);  // the noise a lobe may hold
                if (ln.above) {
                    ln.jitter_lo_s = 4.0 * std::max(0.0, std::fabs(ma - e) - fa) / omega;
                    ln.jitter_hi_s = 4.0 * (ma + e + fa) / omega;
                } else if (!std::isnan(fp)) {
                    ln.jitter_hi_s = 4.0 * (fa + e) / omega;
                }
            }
        }
        if (!std::isnan(ln.jitter_lo_s) && (std::isnan(out.jitter_s) || ln.jitter_lo_s > out.jitter_s))
            out.jitter_s = ln.jitter_lo_s;
        if (!std::isnan(ln.jitter_hi_s) && (std::isnan(out.bound_s) || ln.jitter_hi_s > out.bound_s))
            out.bound_s = ln.jitter_hi_s;
        out.lines.push_back(ln);
    }
    return out;
}

// Frequency of the largest line of y, from a Hann-windowed FFT zero-padded four times, with a parabola through the
// logarithms of the three highest bins; lines below two periods per record are ignored. NaN if y is too short or holds
// no line.
// The parabola: with alpha, beta, gamma the log magnitudes of bins k - 1, k, k + 1, the peak lies at
// k + p, p = (alpha - gamma) / (2 (alpha - 2 beta + gamma)) (J. O. Smith III, Spectral Audio Signal Processing, W3K
// Publishing, 2011, ISBN 978-0-9745607-3-1, "Quadratic Interpolation of Spectral Peaks",
// https://ccrma.stanford.edu/~jos/sasp/Quadratic_Interpolation_Spectral_Peaks.html, first boxed equation). Smith fits
// the dB magnitude; the natural logarithm used here is the dB value times ln(10) / 20, and p does not change when all
// three values are scaled alike. The zero padding to four times the next power of two puts four bins in each bin of
// the unpadded transform, so that the parabola spans a narrow part of the main lobe, where the fit is close; the
// factor 4, the minimum of 16 frames and the limit of two periods are design choices of measure.py.
double meas_peak_frequency(const double* y, uint64_t n, double fs) {
    if (n < 16) return kNaN;
    uint64_t pow2 = 1;
    while (pow2 < n) pow2 <<= 1;
    const uint64_t nfft = 4 * pow2;
    double mean = 0.0, mx = y[0], mn = y[0];
    for (uint64_t i = 0; i < n; ++i) {
        mean += y[i];
        mx = std::max(mx, y[i]);
        mn = std::min(mn, y[i]);
    }
    // A constant trace, digital silence among them, holds no line: NaN without the transform and its arrays, 224 MiB
    // for 10 s at 192 kHz (performance_review.md, "Suggested optimizations", C9).
    if (mx == mn) return kNaN;
    mean /= static_cast<double>(n);
    std::vector<double> x(nfft, 0.0), X(nfft + 2), work(nfft);
    // numpy 2.3.5, numpy/lib/_function_base_impl.py, hanning (lines 3286-3384, BSD-3-Clause licence): with
    // n' = 1 - M, 3 - M, .. M - 1 it returns 0.5 + 0.5 cos(pi n' / (M - 1)), which is 0.5 - 0.5 cos(2 pi i / (M - 1))
    // for i = (n' + M - 1) / 2 = 0 .. M - 1: the symmetric window, zero at both ends, as written below
    for (uint64_t i = 0; i < n; ++i)  // numpy.hanning: the symmetric Hann window
        x[i] = (y[i] - mean) * (0.5 - 0.5 * std::cos(2.0 * kPi * static_cast<double>(i) / static_cast<double>(n - 1)));
    FftRealD* plan = fft_plan_d(static_cast<uint32_t>(nfft));
    if (plan == nullptr) return kNaN;
    fft_reald_forward(plan, x.data(), X.data(), work.data());
    const int64_t B = static_cast<int64_t>(nfft / 2 + 1);
    // two periods in the n frames is the frequency 2 fs / n, the bin 2 nfft / n of the padded transform
    const int64_t k_min = static_cast<int64_t>(std::ceil(2.0 * static_cast<double>(nfft) / static_cast<double>(n)));
    if (k_min + 2 >= B) return kNaN;
    // The largest bin by its squared magnitude, the first of equals as argmax takes it; only the parabola's three bins
    // take a hypot, so no array of magnitudes is kept (performance_review.md, "Suggested optimizations", C10). The bin
    // is the one the magnitudes give unless two agree to within a few parts in 10^16.
    const auto sq = [&](int64_t i) { return X[2 * i] * X[2 * i] + X[2 * i + 1] * X[2 * i + 1]; };
    const auto mag = [&](int64_t i) { return std::hypot(X[2 * i], X[2 * i + 1]); };
    int64_t k = k_min;
    double best = sq(k_min);
    for (int64_t i = k_min + 1; i < B - 1; ++i) {
        const double s = sq(i);
        if (s > best) {
            best = s;
            k = i;
        }
    }
    const double mk = mag(k);
    if (mk <= 0) return kNaN;
    // 1e-300, near the smallest normal double (2.2e-308), keeps the logarithm of an empty neighbour finite
    const double a = std::log(std::max(mag(k - 1), 1e-300)), b = std::log(std::max(mk, 1e-300)),
                 c = std::log(std::max(mag(k + 1), 1e-300));
    const double den = a - 2 * b + c;
    const double off = den != 0 ? 0.5 * (a - c) / den : 0.0;
    return (static_cast<double>(k) + off) * fs / static_cast<double>(nfft);
}

// Frequency from the rising crossings of the mean with a hysteresis of a tenth of the half peak-to-peak value, each
// crossing located between frames by linear interpolation: (crossings - 1) periods over the time from the first
// crossing to the last. NaN with fewer than two crossings.
// The hysteresis is that of a frequency counter's input or a Schmitt trigger: a crossing counts only after the signal
// has gone below m - h since the last one, so that noise around the mean does not count extra crossings. Its size, a
// tenth of the half peak-to-peak value, is a design choice of measure.py. Measuring from the first to the last
// crossing, rather than counting crossings in the whole record, keeps the fraction of a period at each end out.
static double crossings(const double* y, int64_t n, double fs) {
    if (n < 3) return kNaN;
    double m = 0.0, mx = y[0], mn = y[0];
    for (int64_t i = 0; i < n; ++i) {
        m += y[i];
        mx = std::max(mx, y[i]);
        mn = std::min(mn, y[i]);
    }
    m /= static_cast<double>(n);
    const double h = 0.1 * 0.5 * (mx - mn);
    if (h <= 0) return kNaN;
    // A rising crossing between frames i - 1 and i counts if the signal was below m - h at some frame since the
    // previous crossing (counted or not), or since the start for the first one: the hysteresis.
    int64_t last_lo = -1;  // the latest frame below m - h
    int64_t prev = 0;      // the previous candidate crossing (0 before the first)
    int64_t count = 0;
    double t_first = 0.0, t_last = 0.0;
    for (int64_t i = 1; i < n; ++i) {
        if (y[i - 1] < m - h) last_lo = i - 1;
        if (!(y[i - 1] < m && y[i] >= m)) continue;
        const bool keep = last_lo >= prev;
        prev = i;
        if (!keep) continue;
        const double a = y[i - 1], d = y[i] - a;
        const double t = static_cast<double>(i - 1) + (d != 0 ? (m - a) / d : 1.0);
        if (count == 0) t_first = t;
        t_last = t;
        ++count;
    }
    // numpy's version needs two candidates before the hysteresis and two crossings after; with one candidate there
    // is at most one crossing, so counting the kept ones gives the same answer.
    if (count < 2) return kNaN;
    return static_cast<double>(count - 1) * fs / (t_last - t_first);
}

// Frequency of a line of the trace from its rising crossings (crossings, whose hysteresis rule is kept as it is),
// after the components slower than that line are removed. The line is f_hint when given (the gateway passes the
// averaged spectrum's fundamental), otherwise the trace's own largest line (meas_peak_frequency); a moving average over
// one period of it, round(fs / f0) frames, is subtracted. The moving average passes everything well below f0 and
// nothing at f0 and its harmonics, so a slow disturbance no longer moves the crossings: a 1 kHz tone at -43 dBFS
// beside room noise below 60 Hz gained or lost a cycle per 60 ms trace without it. Falls back to f0 when fewer than two
// crossings remain, and returns NaN when the trace holds fewer than two periods of any line.
// Why the moving average does that: an L-point moving average has the frequency response
// H(f) = sin(pi f L / fs) / (L sin(pi f / fs)) (S. W. Smith, The Scientist and Engineer's Guide to Digital Signal
// Processing, Chapter 15, Eq. 15-2, p. 280, https://www.dspguide.com/ch15/3.htm), which is 1 at f = 0, falls off
// slowly, and is zero at f = k fs / L for k = 1, 2, ...; with L = round(fs / f0) these zeros fall on f0 and its
// harmonics (exactly when fs / f0 is a whole number). y minus its moving average is then a high-pass, 1 - H(f), that
// passes f0 and its harmonics whole and removes what lies well below f0.
double meas_crossing_frequency(const double* y, uint64_t n, double fs, double f_hint) {
    double f0;
    // the hint is used when the trace holds at least two of its periods (n f / fs >= 2), the same limit as
    // meas_peak_frequency's
    if (!std::isnan(f_hint) && f_hint > 0 && static_cast<double>(n) * f_hint / fs >= 2)
        f0 = f_hint;
    else
        f0 = meas_peak_frequency(y, n, fs);
    if (std::isnan(f0) || f0 <= 0) return crossings(y, static_cast<int64_t>(n), fs);
    const int64_t L = static_cast<int64_t>(round_half_even(fs / f0));
    const int64_t N = static_cast<int64_t>(n);
    double f;
    // the filter needs at least 2 points to do anything, and fewer than half the trace so that some crossings remain
    if (L >= 2 && L < N / 2) {
        // z = y[L/2 + i] - mean(y[i .. i + L - 1]), centred, so that the subtraction adds no delay. The window's sum
        // runs along and is summed afresh every 4096 frames, so that its rounding does not build up.
        // (The running sum adds and subtracts one sample per frame, and each step can leave a rounding error of half
        // a unit in the last place; summing afresh bounds the error to that of at most 4096 steps. The interval 4096
        // is a design choice.)
        const int64_t nm = N - L + 1;
        std::vector<double> z(nm);
        double s = 0.0;
        for (int64_t i = 0; i < nm; ++i) {
            if (i % 4096 == 0) {
                s = 0.0;
                for (int64_t j = 0; j < L; ++j) s += y[i + j];
            } else {
                s += y[i + L - 1] - y[i - 1];
            }
            z[i] = y[L / 2 + i] - s / static_cast<double>(L);
        }
        f = crossings(z.data(), nm, fs);
    } else {
        f = crossings(y, N, fs);
    }
    return std::isnan(f) ? f0 : f;
}

// The pulse measurements of one channel's trace y (Section 51), written into w (freq_hz already set). The state
// levels are IEEE 181's: the modes of the lower and upper halves of a 100-bin histogram of the trace. The edges are the
// first rising crossing of 10 % of the step followed by 90 %, and the first falling one of 90 % followed by 10 %, each
// interpolated between frames; the width runs from the first rising crossing of 50 % to the next falling one. A
// trace is a pulse train only when at least half of its samples lie within a tenth of the step from one of the two
// levels (a square wave or pulses, not a sine or noise); otherwise every value, the levels too, is none.
//
// The equations are framework_plan.md, Section 51.5, Eqs. (199) to (202). The state levels follow the histogram-mode
// method of IEEE Std 181 as MATLAB implements it (Signal Processing Toolbox R2026a, MathWorks, proprietary code read
// in the installed product): toolbox/signal/signal/statelevels.m takes 100 bins by default (line 20) and the method
// 'Histogram mode' (line 27) over the range from the minimum to the maximum (lines 36-37);
// toolbox/shared/measure/+signal/+internal/getLevelsByHistogram.m (lines 27-42) splits the histogram halfway between
// its first and last non-empty bins and returns the centre of the fullest bin of each half, ymin + dy (i - 1/2) in
// its 1-based count. Here the halves are bins 0 .. 49 and 50 .. 99 of the range from the minimum to the maximum, which
// is MATLAB's split except that MATLAB's upper half also takes bin 49; equal counts pick the first bin in both. The
// 10, 50 and 90 % reference levels are those of MATLAB's getTransitions.m, which its comment cites as IEEE Std
// 181-2003, Section 5.3 (lines 4-6 and 21-25). The overshoot is (max - high) / (high - low) 100 %: MATLAB's
// getPostshoots.m, which cites IEEE Std 181-2003, Section 5.3.5 (lines 19-20), computes (above - state) /
// (upperState - lowerState) with `above` the largest sample after each transition (line 83); here the trace's
// largest sample stands for it. The pulse-train test of Eq. (202) is this program's (plan Table 102, a design
// choice there); a sine
// fails it because |sin| >= 0.8 holds for only 1 - (2 / pi) arcsin 0.8 = 0.41 of its samples (Section 51.5).
static void meas_pulse(const double* y, uint64_t n, double fs, MeasWaveform* w) {
    w->low = w->high = w->rise_s = w->fall_s = w->overshoot_pct = w->width_s = w->duty_pct = kNaN;
    // at least 8 frames (a design choice) and a trace that is not constant
    if (n < 8 || !(w->pp > 0.0) || !(fs > 0)) return;
    // 100 bins: MATLAB statelevels' default number of bins (see above); plan Eq. (199)
    const int bins = 100;
    std::vector<uint64_t> hist(bins, 0);
    for (uint64_t i = 0; i < n; ++i) {
        int b = static_cast<int>((y[i] - w->min) / w->pp * bins);
        hist[static_cast<size_t>(std::min(std::max(b, 0), bins - 1))]++;
    }
    int lo = 0, hi = bins / 2;
    for (int b = 0; b < bins / 2; ++b) if (hist[b] > hist[lo]) lo = b;
    for (int b = bins / 2; b < bins; ++b) if (hist[b] > hist[hi]) hi = b;
    // the bin centres, x_min + (b + 1/2) Delta with Delta = pp / 100 (plan Eq. 199)
    const double low = w->min + (lo + 0.5) * w->pp / bins, high = w->min + (hi + 0.5) * w->pp / bins;
    const double step = high - low;
    // the levels more than a tenth of the peak to peak apart, and at least half of the samples within a tenth of the
    // step from one of them (plan Section 51.5 and Eq. 202; the tenths and the half are design choices, Table 102)
    if (!(step > 0.1 * w->pp)) return;  // no two states: not a pulse
    uint64_t settled = 0;
    for (uint64_t i = 0; i < n; ++i)
        if (std::fabs(y[i] - low) <= 0.1 * step || std::fabs(y[i] - high) <= 0.1 * step) ++settled;
    if (2 * settled < n) return;  // mostly between the levels: not a pulse train
    w->low = low;
    w->high = high;
    const auto level = [&](double frac) { return low + frac * step; };
    // the time (frames, fractional) of the first crossing of level v in direction up (or down) at or after frame from,
    // interpolated linearly between the two frames, t = i + (v - y_i) / (y_{i+1} - y_i) (plan Eq. 200)
    const auto cross = [&](double v, bool up, double from) -> double {
        for (uint64_t i = static_cast<uint64_t>(std::max(from, 0.0)); i + 1 < n; ++i) {
            const bool hit = up ? (y[i] < v && y[i + 1] >= v) : (y[i] > v && y[i + 1] <= v);
            if (hit) return static_cast<double>(i) + (v - y[i]) / (y[i + 1] - y[i]);
        }
        return -1.0;
    };
    const double r10 = cross(level(0.1), true, 0.0);
    const double r90 = r10 >= 0 ? cross(level(0.9), true, r10) : -1.0;
    if (r90 >= 0) w->rise_s = (r90 - r10) / fs;
    const double f90 = cross(level(0.9), false, 0.0);
    const double f10 = f90 >= 0 ? cross(level(0.1), false, f90) : -1.0;
    if (f10 >= 0) w->fall_s = (f10 - f90) / fs;
    w->overshoot_pct = std::max(0.0, (w->max - high) / step * 100.0);
    const double up50 = cross(level(0.5), true, 0.0);
    const double down50 = up50 >= 0 ? cross(level(0.5), false, up50) : -1.0;
    if (down50 >= 0) {
        w->width_s = (down50 - up50) / fs;
        // the width of the first pulse over the period from the frequency estimate; a value beyond 100 % means the
        // two do not belong to one pulse train (a wrong hint, or not a pulse train at all), so none is given
        const double duty = w->freq_hz > 0.0 ? w->width_s * w->freq_hz * 100.0 : kNaN;
        if (duty > 0.0 && duty <= 100.0) w->duty_pct = duty;
    }
}

std::vector<MeasWaveform> meas_waveform(const float* x, uint64_t frames, uint32_t channels, double fs,
                                        const double* hints, uint32_t n_hints) {
    std::vector<MeasWaveform> out(channels);
    std::vector<double> y(frames);
    for (uint32_t c = 0; c < channels; ++c) {
        const double hint = hints != nullptr && c < n_hints ? hints[c] : kNaN;
        double sum = 0.0, sq = 0.0;
        double mx = -std::numeric_limits<double>::infinity(), mn = std::numeric_limits<double>::infinity();
        for (uint64_t i = 0; i < frames; ++i) {
            y[i] = static_cast<double>(x[i * channels + c]);
            sum += y[i];
            sq += y[i] * y[i];
            mx = std::max(mx, y[i]);
            mn = std::min(mn, y[i]);
        }
        MeasWaveform& w = out[c];
        // mean and rms over the trace; ac_rms = sqrt(rms^2 - mean^2) is the rms of y - mean, since
        // mean((y - m)^2) = mean(y^2) - m^2 (clamped at 0 against rounding when the trace is nearly constant). The
        // crest factor is "the ratio of a signal's peak amplitude to its rms amplitude" (Metzler, Audio Measurement
        // Handbook, glossary, p. 146), the peak being the largest magnitude; rms_dbfs refers the rms to a full-scale
        // sine's 1/sqrt(2) (measure.h).
        w.mean = sum / static_cast<double>(frames);
        w.rms = std::sqrt(sq / static_cast<double>(frames));
        w.ac_rms = std::sqrt(std::max(w.rms * w.rms - w.mean * w.mean, 0.0));
        w.max = mx;
        w.min = mn;
        w.pp = mx - mn;
        const double peak = std::max(std::fabs(mx), std::fabs(mn));
        w.crest = w.rms > 0 ? peak / w.rms : kNaN;
        w.rms_dbfs = w.rms > 0 ? 20.0 * std::log10(w.rms * std::sqrt(2.0)) : kNaN;
        w.freq_hz = meas_crossing_frequency(y.data(), frames, fs, hint);
        meas_pulse(y.data(), frames, fs, &w);
    }
    return out;
}

MeasCorrelation meas_correlation_peak_range(const float* r, uint32_t n, uint32_t center, double fs, double lo_lag,
                                            double hi_lag, bool positive_only) {
    MeasCorrelation m = {false, kNaN, kNaN, kNaN};
    if (r == nullptr || n < 3 || !(fs > 0) || !(lo_lag <= hi_lag)) return m;
    // the lags sought, lo_lag <= i - center <= hi_lag (framework_plan.md, Sections 91 and 145.8); the 1e-9 of a frame
    // lets a lag limit that is a whole number up to rounding include that frame (a design choice)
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
    const double s = r[i] < 0.0f ? -1.0 : 1.0;
    double delta = 0.0, peak = s * r[i];
    if (i > 0 && i + 1 < n) {
        const double a = s * r[i - 1], b = s * r[i], c = s * r[i + 1], den = a - 2.0 * b + c;
        // a local maximum only: at the limit, a larger neighbour beyond it would carry the fit outside the lags sought
        // Smith's parabola (measure.h): delta = (a - c) / (2 (a - 2b + c)), height b - (a - c) delta / 4; den < 0 is a
        // parabola that opens downwards, and b >= a, c keeps delta within [-1/2, 1/2]
        if (den < 0.0 && b >= a && b >= c) {
            delta = 0.5 * (a - c) / den;
            peak = b - 0.25 * (a - c) * delta;
        }
    }
    peak *= s;
    m.valid = true;
    m.lag_frames = static_cast<double>(i) - static_cast<double>(center) + delta;
    m.delay_s = m.lag_frames / fs;
    m.peak = peak;
    return m;
}

// Measurements of one channel's power spectrum p (bins 0 .. nfft/2) in the band f_lo .. f_hi (limited to fs/2):
//
// - the fundamental: the largest line in the band, its frequency (power-weighted centre of its main lobe) and its
//   level in dBFS;
// - harmonics 2 .. harmonics + 1 that lie in the band, each as the power in a main lobe around n f1, in dB relative to
//   the fundamental (dBc);
// - THD = sqrt(sum of harmonic powers / P1), in % and dB;
// - THD+N = sqrt((band power - P1) / P1), in % and dB, and SINAD = -THD+N in dB;
// - SNR = P1 / noise power, the noise being the mean power of the band's bins outside the fundamental's and the
//   harmonics' lobes and a guard of one more lobe half width on each side, times the band's bins (the window's leakage
//   just outside a strong line is not noise; SciPy's flat top's far sidelobes can still lie above a low noise floor,
//   so a window with continuous ends, HFT144D or the 7-term Blackman-Harris, suits noise, SNR and THD+N next to a
//   strong tone);
// - ENOB = (SINAD_FS - 1.76) / 6.02, with SINAD_FS the ratio of a full-scale sine's power (0.5) to the band power
//   outside the fundamental: the effective resolution referred to full scale (equal to the usual ENOB for a full-scale
//   tone);
// - the noise as an rms level in the band (dBFS) and as a mean one-sided density in dBFS/sqrt(Hz): dB relative to a
//   full-scale sine's power (0.5 FS^2) in 1 Hz, the reference of converter datasheets' noise spectral density and of
//   the spectrum's density view (framework_plan.md, Section 60);
// - the same noise A-weighted (every bin's power times the A-weighting's power gain), and the SNR against it with the
//   fundamental weighted too;
// - the dynamic range of AES17, measured with a tone at -60 dBFS: 10 log10(0.5 / (band power - P1)), which is THD+N
//   in dB plus 60 dB referred to full scale, unweighted and A-weighted; None unless the fundamental lies within 1 dB of
//   -60 dBFS;
// - the intermodulation of the two largest tones (meas_intermod), None with a single tone.
//
// Invalid if the band holds too few bins.
//
// The definitions and their sources (copies in notes/framework/sources/distortion/):
// - THD: "the scaled square root of the sum-of-squares of a specified set of harmonic distortion components ...
//   expressed relative to the amplitude of the applied signal" (IEEE Std 1241-2010, IEEE Standard for Terminology
//   and Test Methods for Analog-to-Digital Converters, https://doi.org/10.1109/IEEESTD.2011.5692956, clause 8.8.1,
//   p. 51); here harmonics 2 to 10 by default (harmonics = 9, measure.py's design choice), those within the band.
// - SINAD: the rms signal over the rms noise and distortion (IEEE Std 1241-2010, clause 9.2, Eq. (66), p. 65), here
//   with everything in the band outside the fundamental's lobe as noise and distortion, so SINAD = -THD+N in dB.
// - ENOB: IEEE Std 1241-2010, clause 9.4.2, Eq. (71), p. 67, ENOB = log2(SINAD) - (1/2) log2(1.5) - log2(2 A / FSR)
//   with SINAD an amplitude ratio; in dB, with FSR = 2 (-1 .. 1 FS), this is
//   ENOB = (SINAD_dB - 10 log10 1.5 + 20 log10(1 / A)) / (20 log10 2) = (SINAD_FS - 1.7609) / 6.0206, where
//   SINAD_FS = SINAD_dB - 20 log10 A refers the signal to full scale, the same as W. Kester, "Understand SINAD, ENOB,
//   SNR, THD, THD + N, and SFDR so You Don't Get Lost in the Noise Floor", Analog Devices tutorial MT-003, Rev. A,
//   2008, Eq. 2, p. 6. The constants: 6.02 = 20 log10 2 = 6.0206 dB per bit and 1.76 = 10 log10(3/2) = 1.7609 dB,
//   the SNR of an ideal N-bit converter, 6.02 N + 1.76 dB, from a full-scale sine's rms q 2^N / (2 sqrt 2) over the
//   quantisation noise's q / sqrt 12 (W. Kester, MT-001, "Taking the Mystery out of the Infamous Formula,
//   'SNR = 6.02N + 1.76dB'", Analog Devices, Eqs. 5-9, p. 3). The code keeps MT-003's rounded 1.76 and 6.02; against
//   the exact values they read 0.0017 bits high at 16 bits. MT-001's Eq. 9 holds over the band from DC to fs / 2,
//   whereas SINAD here is taken over f_lo .. f_hi; a band narrower than fs / 2 gains MT-001's process gain,
//   10 log10(fs / (2 BW)) (Eq. 10), and so reads a higher ENOB than a measurement over the whole Nyquist band.
// - Dynamic range: the THD+N "made on a signal 60 dB below full scale", with "the 60 dB value ... then used to
//   correct the measured value" (B. Metzler, Audio Measurement Handbook, 2nd ed., Audio Precision, 2005, "Dynamic
//   Range Testing", pp. 137-138); that is SINAD_FS of a -60 dBFS tone. The window of +-1 dB around -60 dBFS is a
//   design choice of measure.py.
MeasSpectrum meas_spectrum(const double* p, uint32_t n_bins, double fs, double nfft, double enbw_bins, int lobe,
                           double f_lo, double f_hi, int harmonics) {
    MeasSpectrum out{};
    out.valid = false;
    out.has_crosstalk = false;
    out.has_jtest = false;
    double df;
    int64_t k_lo, k_hi;
    band_limits(n_bins, fs, nfft, f_lo, f_hi, lobe, &df, &k_lo, &k_hi);
    const int h = lobe;
    const int64_t np = static_cast<int64_t>(n_bins);
    if (k_hi - k_lo < 2 * h + 2) return out;
    const int64_t nb = k_hi - k_lo + 1;
    const int64_t k1 = k_lo + argmax(p + k_lo, nb);
    std::vector<char> used(n_bins, 0), guarded(n_bins, 0);  // guarded: lobes and guards, left out of the noise
    auto mark = [&](std::vector<char>* v, int64_t a, int64_t b) {
        for (int64_t i = std::max<int64_t>(0, a); i < std::min(b, np); ++i) (*v)[i] = 1;
    };
    // the guard: the lobe (k +- h) and one more half width on each side (k +- 2h), where the window's leakage just
    // beyond the first zero is still well above a low floor (the comment above the function); a design choice
    mark(&guarded, k1 - 2 * h, k1 + 2 * h + 1);
    int64_t a = std::max<int64_t>(0, k1 - h), b = std::min<int64_t>(np, k1 + h + 1);
    double s1 = 0.0, m1 = 0.0;
    for (int64_t i = a; i < b; ++i) {
        s1 += p[i];
        m1 += static_cast<double>(i) * p[i];
    }
    if (s1 <= 0) return out;
    // The power-weighted bin centroid estimates the tone frequency between FFT bins. Windowing spreads
    // an isolated tone over the lobe, whose summed power is ENBW times its RMS power in this scaling.
    const double p1 = s1 / enbw_bins;
    const double f1 = m1 / s1 * df;
    mark(&used, a, b);
    double p_h = 0.0;
    for (int n = 2; n < harmonics + 2; ++n) {
        const double fn = n * f1;
        if (fn > std::min(f_hi, fs / 2)) break;
        const int64_t k = static_cast<int64_t>(round_half_even(fn / df));
        a = std::max<int64_t>(k_lo, k - h);
        b = std::min<int64_t>(k_hi + 1, k + h + 1);
        if (a >= b) continue;  // outside the band
        bool overlap = false;  // its lobe overlaps one already counted
        for (int64_t i = a; i < b; ++i) overlap = overlap || used[i];
        if (overlap) continue;
        const double pn = sum_range(p, a, b) / enbw_bins;
        mark(&used, a, b);
        mark(&guarded, k - 2 * h, k + 2 * h + 1);
        p_h += pn;
        out.harmonics.push_back({n, fn, db10(pn / p1)});
    }
    const double p_band = sum_range(p, k_lo, k_hi + 1) / enbw_bins;
    double free_sum = 0.0;
    int64_t n_free = 0;
    for (int64_t i = k_lo; i <= k_hi; ++i)
        if (!guarded[i]) {
            free_sum += p[i];
            ++n_free;
        }
    // Estimate the floor from the unguarded bins, then extend that mean over the measurement band.
    // This extrapolation models a flat floor. p_band - p1 separately includes everything outside the tone lobe.
    const double p_noise = n_free ? free_sum / enbw_bins * (static_cast<double>(nb) / static_cast<double>(n_free)) : 0.0;
    const double p_rest = p_band - p1;  // harmonics and noise outside the fundamental's lobe
    const double bw = static_cast<double>(nb) * df;
    const double sinad_fs = p_rest > 0 ? db10(0.5 / p_rest) : kNaN;
    // A-weighted: every bin's power times the weighting's power gain at its frequency, the gains made once for the bin
    // spacing and shared by every row and every spectrum after it at the same spacing (a_weighting_bins).
    const double* gain_a = a_weighting_bins(df, np);
    double band_a = 0.0, lobe_a = 0.0, free_a = 0.0, wa_band = 0.0, w_free = 0.0;
    for (int64_t i = k_lo; i <= k_hi; ++i) {
        const double wa = gain_a[i];
        band_a += p[i] * wa;
        wa_band += wa;
        if (!guarded[i]) {
            free_a += p[i] * wa;
            w_free += wa;
        }
    }
    for (int64_t i = std::max<int64_t>(0, k1 - h); i < std::min<int64_t>(np, k1 + h + 1); ++i)
        lobe_a += p[i] * gain_a[i];
    const double p_rest_a = (band_a - lobe_a) / enbw_bins;
    // The lobes and guards left out of the noise lie where the weighting is high (1 to 10 kHz for a 1 kHz tone), so
    // the weighted noise is scaled up by the weighting's share of the band, not by the count of bins: exact for a white
    // floor, where scaling by the count read 0.12 dB low.
    const double p_noise_a = w_free > 0 ? free_a / enbw_bins * (wa_band / w_free) : 0.0;
    const double level = db10(2.0 * p1);
    // the dynamic range only for a fundamental within 1 dB of -60 dBFS (the method's level, Metzler pp. 137-138; the
    // tolerance of 1 dB is a design choice)
    const bool near_60 = !std::isnan(level) && level >= -61.0 && level <= -59.0;  // AES17: a tone at -60 dBFS
    out.valid = true;
    out.f1_hz = f1;
    out.level_dbfs = level;
    out.thd_pct = 100.0 * std::sqrt(p_h / p1);
    out.thd_db = db10(p_h / p1);
    out.thdn_pct = p_rest > 0 ? 100.0 * std::sqrt(p_rest / p1) : kNaN;
    out.thdn_db = p_rest > 0 ? db10(p_rest / p1) : kNaN;
    out.sinad_db = p_rest > 0 ? db10(p1 / p_rest) : kNaN;
    out.snr_db = p_noise > 0 ? db10(p1 / p_noise) : kNaN;
    // ENOB = (SINAD_FS - 1.76) / 6.02 (MT-003, Eq. 2; IEEE Std 1241-2010, Eq. (71); see above)
    out.enob = !std::isnan(sinad_fs) ? (sinad_fs - 1.76) / 6.02 : kNaN;
    out.noise_dbfs = p_noise > 0 ? db10(2.0 * p_noise) : kNaN;
    // the noise power over the band's width in Hz is a mean density in FS^2/Hz; referred to a full-scale sine's
    // 0.5 FS^2 in 1 Hz it is 10 log10(P / BW / 0.5) = 10 log10(P / BW) + 10 log10 2
    out.noise_density_db = p_noise > 0 ? db10(p_noise / bw) + db10(2.0) : kNaN;  // re 0.5 FS^2/Hz (Section 60)
    out.noise_a_dbfs = p_noise_a > 0 ? db10(2.0 * p_noise_a) : kNaN;
    out.snr_a_db = p_noise_a > 0 ? db10(p1 * a_weighting_power(f1) / p_noise_a) : kNaN;
    out.dynamic_range_db = near_60 ? sinad_fs : kNaN;
    out.dynamic_range_a_db = near_60 && p_rest_a > 0 ? db10(0.5 / p_rest_a) : kNaN;
    out.dim = meas_dim(p, n_bins, fs, nfft, enbw_bins, lobe, f_lo, f_hi);
    out.intermod = out.dim.valid ? MeasIntermod{} : meas_intermod(p, n_bins, fs, nfft, enbw_bins, lobe, f_lo, f_hi);
    out.multitone = meas_multitone_tdn(p, n_bins, fs, nfft, enbw_bins, lobe, f_lo, f_hi);
    out.band_lo_hz = static_cast<double>(k_lo) * df;
    out.band_hi_hz = static_cast<double>(k_hi) * df;
    return out;
}

// ---- JSON ---------------------------------------------------------------------------------------------------------------

yyjson_mut_val* meas_intermod_json(yyjson_mut_doc* d, const MeasIntermod* m) {
    if (!m->valid) return yyjson_mut_null(d);
    static const char* const kMethods[3] = {"modulation", "difference", "power"};
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_num_or_null(d, o, "f_low_hz", m->f_low_hz);
    jset_num_or_null(d, o, "f_high_hz", m->f_high_hz);
    jset_num_or_null(d, o, "level_low_dbfs", m->level_low_dbfs);
    jset_num_or_null(d, o, "level_high_dbfs", m->level_high_dbfs);
    yyjson_mut_val* a = yyjson_mut_arr(d);
    for (const MeasProduct& pr : m->products) {
        yyjson_mut_val* q = yyjson_mut_obj(d);
        jset_num(d, q, "freq_hz", pr.freq_hz);
        jset_int(d, q, "order", pr.order);
        jset_num_or_null(d, q, "dbc", pr.dbc);
        yyjson_mut_arr_append(a, q);
    }
    jset_val(d, o, "products", a);
    jset_str(d, o, "method", kMethods[m->method]);
    jset_num_or_null(d, o, "d2_pct", m->d2_pct);
    jset_num_or_null(d, o, "d3_pct", m->d3_pct);
    jset_num_or_null(d, o, "imd_pct", m->imd_pct);
    jset_num_or_null(d, o, "imd_db", m->imd_db);
    return o;
}

yyjson_mut_val* meas_multitone_json(yyjson_mut_doc* d, const MeasMultitone* m) {
    if (!m->valid) return yyjson_mut_null(d);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_int(d, o, "tones", m->tones);
    jset_num_or_null(d, o, "total_dbfs", m->total_dbfs);
    jset_num_or_null(d, o, "tdn_pct", m->tdn_pct);
    jset_num_or_null(d, o, "tdn_db", m->tdn_db);
    return o;
}

yyjson_mut_val* meas_dim_json(yyjson_mut_doc* d, const MeasDim* m) {
    if (!m->valid) return yyjson_mut_null(d);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_num_or_null(d, o, "fq_hz", m->fq_hz);
    jset_num_or_null(d, o, "fs_hz", m->fs_hz);
    jset_num_or_null(d, o, "level_q_dbfs", m->level_q_dbfs);
    jset_num_or_null(d, o, "level_s_dbfs", m->level_s_dbfs);
    yyjson_mut_val* a = yyjson_mut_arr(d);
    for (const MeasProduct& pr : m->products) {
        yyjson_mut_val* q = yyjson_mut_obj(d);
        jset_num(d, q, "freq_hz", pr.freq_hz);
        jset_int(d, q, "order", pr.order);
        jset_num_or_null(d, q, "dbc", pr.dbc);
        yyjson_mut_arr_append(a, q);
    }
    jset_val(d, o, "products", a);
    jset_num_or_null(d, o, "d2_pct", m->d2_pct);
    jset_num_or_null(d, o, "d3_pct", m->d3_pct);
    jset_num_or_null(d, o, "dim_pct", m->dim_pct);
    jset_num_or_null(d, o, "dim_db", m->dim_db);
    return o;
}

yyjson_mut_val* meas_crosstalk_json(yyjson_mut_doc* d, const MeasCrosstalk* m) {
    if (!m->valid) return yyjson_mut_null(d);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_int(d, o, "from_channel", m->from_channel);
    jset_num_or_null(d, o, "freq_hz", m->freq_hz);
    jset_num_or_null(d, o, "db", m->db);
    return o;
}

yyjson_mut_val* meas_spectrum_json(yyjson_mut_doc* d, const MeasSpectrum* m) {
    if (!m->valid) return yyjson_mut_null(d);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_num_or_null(d, o, "f1_hz", m->f1_hz);
    jset_num_or_null(d, o, "level_dbfs", m->level_dbfs);
    yyjson_mut_val* hs = yyjson_mut_arr(d);
    for (const MeasHarmonic& h : m->harmonics) {
        yyjson_mut_val* q = yyjson_mut_obj(d);
        jset_int(d, q, "n", h.n);
        jset_num(d, q, "freq_hz", h.freq_hz);
        jset_num_or_null(d, q, "dbc", h.dbc);
        yyjson_mut_arr_append(hs, q);
    }
    jset_val(d, o, "harmonics", hs);
    jset_num_or_null(d, o, "thd_pct", m->thd_pct);
    jset_num_or_null(d, o, "thd_db", m->thd_db);
    jset_num_or_null(d, o, "thdn_pct", m->thdn_pct);
    jset_num_or_null(d, o, "thdn_db", m->thdn_db);
    jset_num_or_null(d, o, "sinad_db", m->sinad_db);
    jset_num_or_null(d, o, "snr_db", m->snr_db);
    jset_num_or_null(d, o, "enob", m->enob);
    jset_num_or_null(d, o, "noise_dbfs", m->noise_dbfs);
    jset_num_or_null(d, o, "noise_density_db", m->noise_density_db);
    jset_num_or_null(d, o, "noise_a_dbfs", m->noise_a_dbfs);
    jset_num_or_null(d, o, "snr_a_db", m->snr_a_db);
    jset_num_or_null(d, o, "dynamic_range_db", m->dynamic_range_db);
    jset_num_or_null(d, o, "dynamic_range_a_db", m->dynamic_range_a_db);
    jset_val(d, o, "intermod", meas_intermod_json(d, &m->intermod));
    jset_val(d, o, "multitone", meas_multitone_json(d, &m->multitone));
    if (m->dim.valid) jset_val(d, o, "dim", meas_dim_json(d, &m->dim));
    yyjson_mut_val* band = yyjson_mut_arr(d);
    yyjson_mut_arr_append(band, yyjson_mut_real(d, m->band_lo_hz));
    yyjson_mut_arr_append(band, yyjson_mut_real(d, m->band_hi_hz));
    jset_val(d, o, "band_hz", band);
    if (m->has_crosstalk) jset_val(d, o, "crosstalk", meas_crosstalk_json(d, &m->crosstalk));
    if (m->has_jtest) jset_val(d, o, "jtest", meas_jtest_json(d, &m->jtest));
    return o;
}

yyjson_mut_val* meas_jtest_json(yyjson_mut_doc* d, const MeasJtest* m) {
    if (!m->valid) return yyjson_mut_null(d);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_int(d, o, "bits", m->bits);
    jset_num_or_null(d, o, "margin_db", m->margin_db);
    jset_num_or_null(d, o, "tone_hz", m->tone_hz);
    jset_num_or_null(d, o, "tone_dbfs", m->tone_dbfs);
    jset_num_or_null(d, o, "rate_hz", m->rate_hz);
    yyjson_mut_val* a = yyjson_mut_arr(d);
    for (const MeasJtestLine& ln : m->lines) {
        yyjson_mut_val* q = yyjson_mut_obj(d);
        jset_int(d, q, "k", ln.k);
        jset_num(d, q, "freq_hz", ln.freq_hz);
        jset_num_or_null(d, q, "dbc", ln.dbc);
        jset_num_or_null(d, q, "expected_dbc", ln.expected_dbc);
        jset_num_or_null(d, q, "floor_dbc", ln.floor_dbc);
        jset_bool(d, q, "above", ln.above);
        jset_num_or_null(d, q, "jitter_lo_s", ln.jitter_lo_s);
        jset_num_or_null(d, q, "jitter_hi_s", ln.jitter_hi_s);
        yyjson_mut_arr_append(a, q);
    }
    jset_val(d, o, "lines", a);
    jset_num_or_null(d, o, "jitter_s", m->jitter_s);
    jset_num_or_null(d, o, "bound_s", m->bound_s);
    return o;
}

yyjson_mut_val* meas_waveform_json(yyjson_mut_doc* d, const MeasWaveform* m) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_num_or_null(d, o, "mean", m->mean);
    jset_num_or_null(d, o, "rms", m->rms);
    jset_num_or_null(d, o, "ac_rms", m->ac_rms);
    jset_num_or_null(d, o, "max", m->max);
    jset_num_or_null(d, o, "min", m->min);
    jset_num_or_null(d, o, "pp", m->pp);
    jset_num_or_null(d, o, "crest", m->crest);
    jset_num_or_null(d, o, "rms_dbfs", m->rms_dbfs);
    jset_num_or_null(d, o, "freq_hz", m->freq_hz);
    jset_num_or_null(d, o, "low", m->low);
    jset_num_or_null(d, o, "high", m->high);
    jset_num_or_null(d, o, "rise_s", m->rise_s);
    jset_num_or_null(d, o, "fall_s", m->fall_s);
    jset_num_or_null(d, o, "overshoot_pct", m->overshoot_pct);
    jset_num_or_null(d, o, "width_s", m->width_s);
    jset_num_or_null(d, o, "duty_pct", m->duty_pct);
    return o;
}
