#include "spectrum.h"

#include <cmath>
#include <cstdlib>
#include <cstring>

static const double kPi = 3.14159265358979323846;

const char* window_name(WindowKind w) {
    switch (w) {
    case WIN_RECT: return "rectangular";
    case WIN_HANN: return "hann";
    case WIN_BLACKMAN_HARRIS: return "blackman-harris";
    case WIN_FLATTOP: return "flattop";
    case WIN_BLACKMAN_HARRIS_7: return "blackman-harris-7";
    case WIN_HFT90D: return "hft90d";
    case WIN_HFT116D: return "hft116d";
    case WIN_HFT144D: return "hft144d";
    case WIN_ALBRECHT7: return "albrecht-7";
    default: return "unknown";
    }
}

// Sum of cosines a0 - a1 cos(x) + a2 cos(2x) - ..., x = 2 pi n / N (periodic, as scipy.signal.get_window with
// fftbins=True).
// SciPy's form and this one are the same window with the same coefficients. SciPy's _general_cosine_impl
// (scipy/signal/windows/_windows.py at v1.18.1, lines 55-65) evaluates w = sum_k a_k cos(k fac) with
// fac = linspace(-pi, pi, M) (line 60), and for a periodic window first takes M + 1 points and drops the last
// (_extend and _truncate, lines 30-43). Point i of the periodic window of length N therefore has
// fac = -pi + 2 pi i / N = x - pi, and cos(k (x - pi)) = (-1)^k cos(k x), which is the alternating sign applied
// below. The window is periodic ("DFT-even", w[i] = w[N - i], [H] Eq. 18, p. 12), not symmetric: its period is the
// segment, so its transform vanishes at every whole bin offset of K bins or more for K terms (plan Section 63.4,
// Eq. 250), and its noise bandwidth is (a0^2 + sum_{k>=1} a_k^2 / 2) / a0^2 bins at every length N > 2 (K - 1)
// (Eq. 249), the values [H] prints. The cosine of k x is computed directly rather than by a recursion,
// so the error does not grow with k.
static void cosine_sum(const double* a, int terms, uint32_t n, double* w) {
    for (uint32_t i = 0; i < n; ++i) {
        double x = 2.0 * kPi * i / n, v = 0.0;
        for (int k = 0; k < terms; ++k) v += ((k % 2) ? -a[k] : a[k]) * std::cos(k * x);
        w[i] = v;
    }
}

// The windows' coefficients and their sources (framework_plan.md, Section 63). Each window is a periodic cosine sum
// (cosine_sum above), w[i] = a0 - a1 cos(x) + a2 cos(2x) - ..., x = 2 pi i / N, i = 0 .. N-1, every a_k >= 0. A
// source that writes w_j = sum_k c_k cos(k z), z = 2 pi j / N, with signed c_k ([H] Eqs. 84, 85 and 159, 160) gives
// a_k = (-1)^k c_k: its digits without the alternating signs. The scale is free, since the spectrum divides by
// sum(w) and sum(w^2) ([H] Eqs. 23 and 24, pp. 15 and 16), so Heinzel's flat tops keep their c_0 = 1.
// ([H] says so itself: "we can multiply the window values w_j with any convenient constant factor", p. 12, below
// Eq. 20, and footnote 11, p. 45, for the flat tops' c_0 = 1.)
//
// [H] G. Heinzel, A. Ruediger, R. Schilling, "Spectrum and spectral density estimation by the Discrete Fourier
//     transform (DFT), including a comprehensive list of window functions and some new flat-top windows",
//     Max-Planck-Institut fuer Gravitationsphysik (Albert-Einstein-Institut), Teilinstitut Hannover, 15 February 2002;
//     no DOI, handle hdl:11858/00-001M-0000-0013-557A-5 (it resolves to https://pure.mpg.de/pubman/item/item_152164);
//     the PDF that SciPy's general_cosine docstring cites is https://holometer.fnal.gov/GH_FFT.pdf, and a copy is kept
//     in notes/framework/sources/distortion/heinzel2/GH_FFT.pdf. Pages are the report's printed page numbers.
// [S] SciPy 1.18.1, scipy/signal/windows/_windows.py (BSD-3-Clause licence),
//     https://github.com/scipy/scipy/blob/v1.18.1/scipy/signal/windows/_windows.py; line numbers at that tag.
// [K] A. Kapitanov, https://github.com/hukenovs/blackman_harris_win (GPL-3.0 licence), README.md at commit
//     c40ce8078ebe962a15b3f82b6f933950a98685b7, lines 45 to 51 (the heading "Example: 7-term Blackman-Harris window
//     coefficients" at line 43, "it gives you up to 180 dB side lobe level." at line 53).
// [A] H.-H. Albrecht, "A family of cosine-sum windows for high-resolution measurements", Proc. IEEE ICASSP 2001,
//     vol. 5, pp. 3081-3084, https://doi.org/10.1109/ICASSP.2001.940309 (a scan that prints no minus signs).
bool window_fill_d(WindowKind kind, uint32_t n, double* w) {
    // Hann: [H] Section C.4, p. 31, Eq. 70, w_j = (1 - cos z) / 2; [S] hann, line 876, general_hamming(M, 0.5).
    // ([H] p. 31 also gives NENBW = 1.5000 bins, Eq. 71, the first zero at 2.00 bins, the highest sidelobe -31.5 dB
    // at 2.36 bins and a fall of f^-3; general_hamming(M, alpha) passes the coefficients [alpha, 1 - alpha] to
    // _general_cosine_impl, [S] lines 1116-1118, so alpha = 0.5 gives a0 = a1 = 0.5.)
    static const double hann[2] = {0.5, 0.5};
    // Blackman-Harris, 4 terms ("BH92"): [H] Section C.6, p. 32, Eq. 80, w_j = 0.35875 - 0.48829 cos z
    // + 0.14128 cos 2z - 0.01168 cos 3z, which [H] takes from F. J. Harris, "On the use of windows for harmonic
    // analysis with the discrete Fourier transform", Proc. IEEE 66(1), 51-83 (1978),
    // https://doi.org/10.1109/PROC.1978.10837 ([H]'s reference [Harris78]); [S] blackmanharris, line 613.
    // ([H] pp. 32-33: NENBW 2.0044 bins, Eq. 81; first zero at 4.00 bins; highest sidelobe -92.0 dB at 4.52 bins; a
    // fall of only f^-1, since w(0) = 0.35875 - 0.48829 + 0.14128 - 0.01168 = 6.0e-5 is not 0.)
    static const double bh[4] = {0.35875, 0.48829, 0.14128, 0.01168};
    // SciPy's flat top: [S] flattop, line 682, whose docstring cites G. D'Antona, A. Ferrero, "Digital Signal
    // Processing for Measurement Systems", Springer (2006), ISBN 978-0-387-24966-7, p. 70,
    // https://doi.org/10.1007/0-387-28666-7 ([S] lines 650-652). Its ends step: w(0) = a0 - a1 + a2 - a3 + a4 =
    // 0.21557895 - 0.41663158 + 0.277263158 - 0.083578947 + 0.006947368 = -4.21051e-4. A window with a step at its
    // boundary has sidelobes that fall only as 1/f ([H] Section 8.2, p. 15: "A window function with a step
    // discontinuity drops as 1/f"), 20 log10 2 = 6.02 dB per octave.
    static const double ft[5] = {0.21557895, 0.41663158, 0.277263158, 0.083578947, 0.006947368};
    // Blackman-Harris, 7 terms: [K], "Example: 7-term Blackman-Harris window coefficients", printed with their signs
    // (a1 = -0.43329793923448, ...) and "up to 180 dB side lobe level"; its highest sidelobe is -180.05 dB at
    // 7.29 bins (framework_plan.md, Section 63). It is not Albrecht's minimum-sidelobe window (albrecht7 below):
    // [A] cites "the 7-term Blackman-Harris window" as its reference [3], O. M. Solomon Jr., "The use of DFT
    // windows in signal-to-noise ratio and harmonic distortion computations", IEEE Trans. Instrum. Meas. 43(2),
    // 194-199 (1994), https://doi.org/10.1109/19.293419. The sidelobe figure is computed from these coefficients by
    // plan Eq. 250 (Section 63.4, Table 123).
    static const double bh7[7] = {0.27105140069342, 0.43329793923448, 0.21812299954311, 0.06592544638803,
                                  0.01081174209837, 0.00077658482522, 0.00001388721735};
    // Heinzel's flat tops, continuous at the ends (1 + sum c_k = 0, [H] Eq. 161, p. 45, so the sidelobes fall as
    // f^-3): HFT90D, [H] Section D.3.3, p. 46, Eq. 170 (NENBW 3.8832 bins, Eq. 171; first zero at 5.00 bins; highest
    // sidelobe -90.2 dB at 5.58 bins); HFT116D, Section D.3.4, p. 47, Eq. 174 (4.2186 bins, Eq. 175; 6.00 bins;
    // -116.8 dB at 7.52 bins); HFT144D, Section D.3.5, p. 47, Eq. 178 (4.5386 bins, Eq. 179; 7.00 bins; -144.1 dB
    // at 7.07 bins).
    // Why continuity gives f^-3: [H] p. 45, below Eq. 161, the condition "ensures that the function is continuous at
    // the boundary but at the same time implies that is also differentiable once and hence has a sidelobe dropping
    // rate (SLDR) of f^-3", which is 60 log10 2 = 18.06 dB per octave. The recommended overlaps [H] prints with them
    // are 76.0 %, 78.2 % and 79.9 % (pp. 46-47).
    static const double hft90d[5] = {1.0, 1.942604, 1.340318, 0.440811, 0.043097};
    static const double hft116d[6] = {1.0, 1.9575375, 1.4780705, 0.6367431, 0.1228389, 0.0066288};
    static const double hft144d[7] = {1.0,        1.96760033, 1.57983607, 0.81123644,
                                      0.22583558, 0.02773848, 0.00090360};
    // Albrecht's minimum-sidelobe window, 7 terms: [A], Table 1, p. 3084, "7-term window", A_0 to A_6 as printed, for
    // w(t) = sum_p (-1)^p A_p cos(2 pi p t / T_w), [A] Eq. (1), p. 3081, so a_k = A_k (the scan prints "( 1)^p": its
    // minus signs are lost, and framework_plan.md, Section 63, derives them back). [A], Table 2, p. 3084, row "7-term":
    // highest sidelobe -180.468 dB, coherent gain -11.33355 dB, scallop loss 0.48523 dB, ENBW 2.63025 bins (the dB
    // values printed without their minus signs); its zeros lie at every whole Q >= G + 1 = 7 bins ([A], Section 2,
    // p. 3082). The same window, to 22 digits: H.-H. Albrecht, "Tailored Minimum Sidelobe and Minimum Sidelobe
    // Cosine-Sum Windows. A Catalog", Version 1.0, PTB (2012), doi:10.7795/110.20121022AA, p. 161, window
    // w-06-00-18046.
    // The catalog (Physikalisch-Technische Bundesanstalt, 2012, https://doi.org/10.7795/110.20121022AA, a DataCite
    // DOI that resolves to https://oar.ptb.de/resources/show/10.7795/110.20121022AA; Chapter 3 "Window
    // Coefficients", p. 161) prints A_0 to A_6 of window w-06-00-18046 to 22 digits, from A_0 =
    // 2.712203605850387605610E-01 on. These 16-digit values of [A]'s Table 1 differ from them by at most 8.7e-16
    // relative: rounded to 14 significant digits all seven agree, and to 15 digits all but A_5 (7.700127105808260 in
    // the catalog against 7.700127105808265 here), as a double-precision and an extended-precision computation of the
    // same window would differ (plan Section 63.8). The code keeps [A]'s digits.
    static const double albrecht7[7] = {2.712203605850388e-001, 4.334446123274422e-001, 2.180041228929303e-001,
                                        6.578534329560609e-002, 1.076186730534183e-002, 7.700127105808265e-004,
                                        1.368088305992921e-005};
    switch (kind) {
    case WIN_RECT:  // [H] Section C.1, p. 30, Eq. 55: w_j = 1
        for (uint32_t i = 0; i < n; ++i) w[i] = 1.0;
        return true;
    case WIN_HANN: cosine_sum(hann, 2, n, w); return true;
    case WIN_BLACKMAN_HARRIS: cosine_sum(bh, 4, n, w); return true;
    case WIN_FLATTOP: cosine_sum(ft, 5, n, w); return true;
    case WIN_BLACKMAN_HARRIS_7: cosine_sum(bh7, 7, n, w); return true;
    case WIN_HFT90D: cosine_sum(hft90d, 5, n, w); return true;
    case WIN_HFT116D: cosine_sum(hft116d, 6, n, w); return true;
    case WIN_HFT144D: cosine_sum(hft144d, 7, n, w); return true;
    case WIN_ALBRECHT7: cosine_sum(albrecht7, 7, n, w); return true;
    default: return false;
    }
}

bool window_fill(WindowKind kind, uint32_t n, float* w) {
    double* d = static_cast<double*>(std::malloc(size_t{n} * sizeof(double)));
    bool ok = d && window_fill_d(kind, n, d);
    if (ok)
        for (uint32_t i = 0; i < n; ++i) w[i] = static_cast<float>(d[i]);
    std::free(d);
    return ok;
}

uint32_t welch_hop_from_overlap(uint32_t nfft, double overlap) {
    double h = std::round(nfft * (1.0 - overlap));
    if (h < 1.0) h = 1.0;
    if (h > nfft) h = nfft;
    return static_cast<uint32_t>(h);
}

bool welch_init(Welch* s, const WelchConfig* cfg) {
    std::memset(s, 0, sizeof(*s));
    if (cfg->nfft < 2 || cfg->hop == 0 || cfg->hop > cfg->nfft || cfg->channels == 0 || cfg->sample_rate <= 0)
        return false;
    s->cfg = *cfg;
    const uint32_t n = cfg->nfft, bins = n / 2 + 1;
    s->fft = fft_reald_create_reused(n);  // a transform per segment: measured when planning is configured (fft.h)
    s->window = static_cast<double*>(std::malloc(n * sizeof(double)));
    s->segment = static_cast<float*>(std::malloc(size_t{n} * cfg->channels * sizeof(float)));
    s->buf = static_cast<double*>(std::malloc(n * sizeof(double)));
    s->work = static_cast<double*>(std::malloc(n * sizeof(double)));
    s->spec = static_cast<double*>(std::malloc((n + 2) * sizeof(double)));
    s->spec_a = static_cast<double*>(std::malloc((n + 2) * sizeof(double)));
    s->spec_b = static_cast<double*>(std::malloc((n + 2) * sizeof(double)));
    s->acc = static_cast<double*>(std::calloc(size_t{bins} * cfg->channels, sizeof(double)));
    s->xacc = static_cast<double*>(std::calloc(2 * size_t{bins}, sizeof(double)));
    s->vacc = static_cast<double*>(std::calloc(2 * size_t{bins} * cfg->channels, sizeof(double)));
    if (cfg->vector) s->rot = static_cast<double*>(std::malloc(2 * size_t{bins} * sizeof(double)));
    if (!s->fft || !s->window || !s->segment || !s->buf || !s->work || !s->spec || !s->spec_a || !s->spec_b ||
        !s->acc || !s->xacc || !s->vacc || (cfg->vector && !s->rot) || !window_fill_d(cfg->window, n, s->window)) {
        welch_free(s);
        return false;
    }
    for (uint32_t i = 0; i < n; ++i) {
        s->sum_w += s->window[i];
        s->sum_w2 += s->window[i] * s->window[i];
    }
    // The square of the overlap correlation of segments j hops apart, for the equivalent count (spectrum.h):
    // OC(s) = sum_n w[n] w[n + s] / sum_n w[n]^2 over the n where both lie in the segment ([H] Eq. 27, p. 19).
    s->ovl_lags = (n - 1) / cfg->hop;
    if (s->ovl_lags > kOverlapLagsMax) s->ovl_lags = kOverlapLagsMax;
    if (s->ovl_lags > 0) {
        s->ovl_rho = static_cast<double*>(std::malloc(s->ovl_lags * sizeof(double)));
        s->ovl_w = static_cast<double*>(std::malloc(s->ovl_lags * sizeof(double)));
        s->ovl_t = static_cast<uint64_t*>(std::malloc(s->ovl_lags * sizeof(uint64_t)));
        if (!s->ovl_rho || !s->ovl_w || !s->ovl_t) {
            welch_free(s);
            return false;
        }
        for (uint32_t j = 1; j <= s->ovl_lags; ++j) {
            const uint32_t d = j * cfg->hop;
            double l = 0.0;
            for (uint32_t i = 0; i + d < n; ++i) l += s->window[i] * s->window[i + d];
            const double oc = s->sum_w2 > 0.0 ? l / s->sum_w2 : 0.0;
            s->ovl_rho[j - 1] = oc * oc;
        }
    }
    return true;
}

void welch_free(Welch* s) {
    fft_reald_destroy(s->fft);
    std::free(s->window);
    std::free(s->segment);
    std::free(s->buf);
    std::free(s->work);
    std::free(s->spec);
    std::free(s->spec_a);
    std::free(s->spec_b);
    std::free(s->acc);
    std::free(s->xacc);
    std::free(s->vacc);
    std::free(s->rot);
    std::free(s->ovl_rho);
    std::free(s->ovl_w);
    std::free(s->ovl_t);
    std::memset(s, 0, sizeof(*s));
}

void welch_clear(Welch* s) {
    std::memset(s->acc, 0, size_t{welch_bins(s)} * s->cfg.channels * sizeof(double));
    std::memset(s->xacc, 0, 2 * size_t{welch_bins(s)} * sizeof(double));
    std::memset(s->vacc, 0, 2 * size_t{welch_bins(s)} * s->cfg.channels * sizeof(double));
    s->segments = 0;
    s->rejected = 0;
    s->clip_end = 0;
    s->skip_before = 0;
    s->skipped = 0;
    s->fill = 0;
    s->have_index = false;
    s->ovl_extra = 0.0;
    s->ovl_n = 0;
}

// The segments after a break hold data from another time than those before: the equivalent count takes them as
// independent of those (spectrum.h).
void welch_break(Welch* s) {
    s->fill = 0;
    s->clip_end = 0;  // the samples before a break are in no later segment
    s->ovl_n = 0;
}

// Window, transform and accumulate the full segment of every channel (and the cross-spectrum of the pair).
static void process_segment(Welch* s) {
    const uint32_t n = s->cfg.nfft, bins = n / 2 + 1;
    const AverageMode mode = s->cfg.average;
    // Weight of the new segment: 1/(m + 1) for the mean of m + 1 segments, at least 1/N for the exponential.
    // The update used below, A' = A + (P - A) w, is the running mean when w = 1/(m + 1): with A = (1/m) sum_{j<m} P_j,
    // A + (P_m - A)/(m + 1) = (m A + P_m)/(m + 1) = (1/(m + 1)) sum_{j<=m} P_j. Once m + 1 exceeds N, w stays 1/N and
    // the update is the exponential mean A' = (1 - a) A + a P with a = 1/N, each older segment's weight shrinking by
    // (1 - a) per new segment, a time constant of about N segments; starting as the mean avoids the bias towards the
    // initial zero that an exponential mean started at once would carry for its first N segments.
    double w = 1.0 / static_cast<double>(s->segments + 1);
    if (mode == AVG_EXPONENTIAL && s->cfg.average_count > 0 && s->segments + 1 > s->cfg.average_count)
        w = 1.0 / s->cfg.average_count;
    const bool replace = mode == AVG_NONE || s->segments == 0;
    if (s->cfg.vector) {  // the rotation to the trigger, exp(-i 2 pi k shift / n): the same for every channel
        const double step = -2.0 * 3.14159265358979323846 * s->shift / n;
        for (uint32_t k = 0; k < bins; ++k) {
            s->rot[2 * k] = std::cos(step * k);
            s->rot[2 * k + 1] = std::sin(step * k);
        }
    }
    for (uint32_t c = 0; c < s->cfg.channels; ++c) {
        const float* x = s->segment + size_t{c} * n;
        double mean = 0.0;
        // The segment's own mean, removed before the window ([H] Section 11, procedure 4, p. 20; SciPy's
        // detrend='constant'), so that a DC offset does not leak through the window's main lobe into the lowest bins.
        if (s->cfg.detrend_mean) {
            for (uint32_t i = 0; i < n; ++i) mean += x[i];
            mean /= n;
        }
        for (uint32_t i = 0; i < n; ++i) s->buf[i] = (x[i] - mean) * s->window[i];
        fft_reald_forward(s->fft, s->buf, s->spec, s->work);
        double* a = s->acc + size_t{c} * bins;
        if (s->cfg.vector) {
            // the complex spectrum rotated to the trigger, X_k exp(-i 2 pi k shift / n), averaged as a complex
            // number; the power row is the power of that mean (Section 52)
            double* v = s->vacc + 2 * size_t{c} * bins;
            for (uint32_t k = 0; k < bins; ++k) {
                const double cr = s->rot[2 * k], ci = s->rot[2 * k + 1];
                const double re = s->spec[2 * k] * cr - s->spec[2 * k + 1] * ci;
                const double im = s->spec[2 * k] * ci + s->spec[2 * k + 1] * cr;
                if (replace) { v[2 * k] = re; v[2 * k + 1] = im; }
                else { v[2 * k] += (re - v[2 * k]) * w; v[2 * k + 1] += (im - v[2 * k + 1]) * w; }
                a[k] = v[2 * k] * v[2 * k] + v[2 * k + 1] * v[2 * k + 1];
            }
        } else {
            for (uint32_t k = 0; k < bins; ++k) {
                double re = s->spec[2 * k], im = s->spec[2 * k + 1], p = re * re + im * im;
                if (replace) a[k] = p;
                else if (mode == AVG_PEAK_HOLD) a[k] = p > a[k] ? p : a[k];
                else a[k] += (p - a[k]) * w;
            }
        }
        if (s->cross_form != CROSS_OFF && (c == s->cross_a || c == s->cross_b))
            std::memcpy(c == s->cross_a ? s->spec_a : s->spec_b, s->spec, (n + 2) * sizeof(double));
    }
    if (s->cross_form != CROSS_OFF) {  // conj(X_a) X_b, averaged linearly under peak hold; with b inverted, its negative
        // (ar - i ai)(br + i bi) = (ar br + ai bi) + i (ar bi - ai br): the cross-spectrum with the conjugate on
        // channel a, as SciPy's csd (spectrum.h), Herlufsen's S_AB = E[A* B] (Technical Review 1984-1, Eq. 2.7, p. 9)
        // and Rubiola and Vernotte's Y X* (spectrum.h) write it; b delayed by d samples behind a gives the phase
        // -2 pi k d / N at bin k.
        const double sign = s->cross_invert ? -1.0 : 1.0;
        for (uint32_t k = 0; k < bins; ++k) {
            const double ar = s->spec_a[2 * k], ai = s->spec_a[2 * k + 1], br = s->spec_b[2 * k], bi = s->spec_b[2 * k + 1];
            const double gr = sign * (ar * br + ai * bi), gi = sign * (ar * bi - ai * br);
            if (replace) {
                s->xacc[2 * k] = gr;
                s->xacc[2 * k + 1] = gi;
            } else {
                s->xacc[2 * k] += (gr - s->xacc[2 * k]) * w;
                s->xacc[2 * k + 1] += (gi - s->xacc[2 * k + 1]) * w;
            }
        }
    }
    // The equivalent count (spectrum.h). The segment enters with weight w and the others scale by 1 - w, so
    // q' = (1 - w)^2 q + w^2 + 2 w (1 - w) sum_i v_i rho(t - t_i), the sum over the earlier segments it overlaps, with
    // their weights before this one; the overlap's share, ovl_extra, follows the same rule without the w^2 terms.
    {
        const uint64_t t = s->seg_first_index, hop = s->cfg.hop;
        if (replace) {
            s->ovl_extra = 0.0;
            s->ovl_n = 0;
        } else {
            double near = 0.0;
            for (uint32_t i = 0; i < s->ovl_n; ++i) {
                const uint64_t d = t - s->ovl_t[i], j = d / hop;
                if (d % hop == 0 && j >= 1 && j <= s->ovl_lags) near += s->ovl_w[i] * s->ovl_rho[j - 1];
                s->ovl_w[i] *= 1.0 - w;
            }
            s->ovl_extra = (1.0 - w) * (1.0 - w) * s->ovl_extra + 2.0 * w * (1.0 - w) * near;
        }
        if (s->ovl_lags > 0) {
            if (s->ovl_n == s->ovl_lags) {  // the oldest can overlap no later segment
                std::memmove(s->ovl_w, s->ovl_w + 1, (s->ovl_n - 1) * sizeof(double));
                std::memmove(s->ovl_t, s->ovl_t + 1, (s->ovl_n - 1) * sizeof(uint64_t));
                --s->ovl_n;
            }
            s->ovl_w[s->ovl_n] = replace ? 1.0 : w;
            s->ovl_t[s->ovl_n] = t;
            ++s->ovl_n;
        }
    }
    if (s->segments == 0 || mode == AVG_NONE) s->acc_first_index = s->seg_first_index;
    s->acc_end_index = s->seg_first_index + n;
    if (mode == AVG_NONE) s->segments = 1;
    else ++s->segments;
}

uint32_t welch_feed(Welch* s, const sample_t* frames, uint64_t n_frames, uint64_t first_index) {
    if (s->have_index && first_index != s->next_index) welch_break(s);
    s->have_index = true;
    s->next_index = first_index + n_frames;
    const uint32_t n = s->cfg.nfft, ch = s->cfg.channels;
    uint32_t done = 0;
    // With skip_ahead, the frame at which this feed's last segment completes: only that one can stay in acc after the
    // feed, so the segments completing before it are not transformed (framework_plan.md, Section 104). The first
    // completes when fill reaches n, the others every hop frames after it.
    uint64_t f_last = UINT64_MAX;
    if (s->skip_ahead && s->cfg.average == AVG_NONE && !s->cfg.reject_overload && s->fill + n_frames >= n) {
        const uint64_t f0 = n - s->fill - 1;
        f_last = f0 + (n_frames - 1 - f0) / s->cfg.hop * s->cfg.hop;
    }
    for (uint64_t f = 0; f < n_frames; ++f) {
        if (s->fill == 0) s->seg_first_index = first_index + f;
        const sample_t* fr = frames + f * ch;
        for (uint32_t c = 0; c < ch; ++c) s->segment[size_t{c} * n + s->fill] = fr[c];
        // The threshold 0.999 FS is spectrum.h's (plan Section 51.2, Eq. 196). The test is written !(|x| < 0.999) so
        // that a NaN sample, for which every comparison is false, counts as clipped too.
        if (s->cfg.reject_overload)  // the newest clipped sample, so that a segment's test is one comparison
            for (uint32_t c = 0; c < ch; ++c)
                if (!(std::fabs(fr[c]) < 0.999f)) s->clip_end = first_index + f + 1;
        if (++s->fill == n) {
            if (!s->held && !welch_complete(s)) {
                // a segment that clipped is counted and left out, when the user asks for it (Section 51): it holds
                // a clipped sample exactly when the newest one lies at or after its first frame (framework_plan.md,
                // Section 104), where every sample of the segment used to be read again
                const bool clipped = s->cfg.reject_overload && s->clip_end > s->seg_first_index;
                if (clipped) {
                    ++s->rejected;
                } else if (s->cfg.average == AVG_NONE &&
                           (s->seg_first_index + n < s->skip_before || (f_last != UINT64_MAX && f != f_last))) {
                    ++s->skipped;  // a later segment is published first: this one's transform would go unseen
                } else {
                    process_segment(s);
                    ++done;
                }
            }
            // Keep the last nfft - hop samples: the segments stay on the hop grid whether or not they were added.
            const uint32_t keep = n - s->cfg.hop;
            for (uint32_t c = 0; c < ch; ++c) {
                float* x = s->segment + size_t{c} * n;
                std::memmove(x, x + s->cfg.hop, keep * sizeof(float));
            }
            s->fill = keep;
            s->seg_first_index += s->cfg.hop;
        }
    }
    return done;
}

// The one-sided spectrum folds the negative frequencies onto the positive ones: bin k and bin N - k carry the same
// power for real input, so every bin is doubled except those that have no mirror, DC and, for even N, Nyquist
// (Herlufsen, Technical Review 1984-1, Eqs. 2.8 and 2.9, p. 10; SciPy 1.18.1, _spectral_py.py, csd, line 947,
// Pxy[..., 1:-1 if nfft % 2 == 0 else None] *= 2).
static double one_sided(const Welch* s, uint32_t k) {
    const uint32_t n = s->cfg.nfft;
    return ((k == 0) || (n % 2 == 0 && k == n / 2)) ? 1.0 : 2.0;  // DC and Nyquist are not doubled
}

static void spectrum_out(const Welch* s, uint32_t channel, double scale, double* out) {
    const uint32_t bins = welch_bins(s);
    if (s->segments == 0) {
        std::memset(out, 0, bins * sizeof(double));
        return;
    }
    const double* a = s->acc + size_t{channel} * bins;
    for (uint32_t k = 0; k < bins; ++k) out[k] = a[k] * scale * one_sided(s, k);
}

void welch_density(const Welch* s, uint32_t channel, double* out) {
    // The forward FFT has no 1/N factor. With bin width fs/N, summing the one-sided PSD times that width gives
    // sum((w x)^2) / sum(w^2) by Parseval, where x is the segment after any detrending.
    // ([H] Eq. 24, p. 16, PSD = 2 |y_m|^2 / (fs S2). The step: Parseval for the unnormalised DFT is
    // sum_k |X_k|^2 = N sum_n |w_n x_n|^2, the sum over all N bins; the one-sided sum with the doubling covers the same
    // N bins, so sum_k PSD_k fs / N = (1 / (N S2)) N sum_n (w_n x_n)^2 = sum_n (w_n x_n)^2 / S2, the mean square of
    // x weighted by w^2, which for stationary noise is its variance.)
    spectrum_out(s, channel, 1.0 / (s->cfg.sample_rate * s->sum_w2), out);
}

void welch_power(const Welch* s, uint32_t channel, double* out) {
    // For an isolated, bin-centred sinusoid, the positive-frequency coefficient has magnitude A sum(w)/2.
    // Squaring, dividing by sum(w)^2 and folding the negative-frequency bin gives the sinusoid's RMS power A^2/2.
    // ([H] Eq. 23, p. 15, PS = 2 |y_m|^2 / S1^2. A cos(2 pi k0 n / N + theta) = (A/2)(e^{i(...)} + e^{-i(...)}), and
    // the windowed sum of the first term at bin k0 is (A/2) e^{i theta} sum_n w_n.)
    spectrum_out(s, channel, 1.0 / (s->sum_w * s->sum_w), out);
}

bool welch_complete(const Welch* s) {
    return s->cfg.average == AVG_LINEAR && s->cfg.average_count > 0 && s->segments >= s->cfg.average_count;
}

// Power spectrum / density = fs sum(w^2) / sum(w)^2, the window's equivalent noise bandwidth in Hz.
// Divide that bandwidth by the bin spacing fs/N to express it in bins.
double welch_enbw_bins(const Welch* s) { return s->cfg.nfft * s->sum_w2 / (s->sum_w * s->sum_w); }

// Counted independent: the reciprocal of the sum of squared weights.
// The closed form below: the mean of the first N segments has N weights of 1/N, a squared-weight sum q_N = N / N^2 =
// 1/N = a. Each exponential step scales the old weights by (1 - a) and adds one of weight a, so q' = (1 - a)^2 q + a^2,
// whose fixed point is q* = a^2 / (1 - (1 - a)^2) = a^2 / (2a - a^2) = a / (2 - a) = 1 / (2N - 1); the distance from
// it shrinks by (1 - a)^2 per step, q_m = q* + (a - q*) (1 - a)^(2 (m - N)). The count 1/q_m tends to 2N - 1.
static double independent_segments(const Welch* s) {
    const uint64_t m = s->segments, N = s->cfg.average_count;
    if (s->cfg.average != AVG_EXPONENTIAL || N == 0 || m <= N) return static_cast<double>(m);
    const double a = 1.0 / N, steady = a / (2.0 - a);
    // Each EMA update scales the previous squared-weight sum by (1-a)^2 and adds a^2.
    // It starts at 1/N after the initial arithmetic mean of N segments.
    const double remaining = std::pow(1.0 - a, 2.0 * static_cast<double>(m - N));
    return 1.0 / (steady + (a - steady) * remaining);
}

// 1/q (spectrum.h): the closed form above while no segment overlaps another, exactly as before; with overlap, fewer.
double welch_equivalent_segments(const Welch* s) {
    const double independent = independent_segments(s);
    if (!(s->ovl_extra > 0.0) || !(independent > 0.0)) return independent;
    return 1.0 / (1.0 / independent + s->ovl_extra);
}

void welch_hold(Welch* s, bool held) { s->held = held; }

bool welch_set_cross(Welch* s, CrossForm form, uint32_t a, uint32_t b, bool invert) {
    if (!cross_form_ok(form)) return false;
    if (form != CROSS_OFF && (a >= s->cfg.channels || b >= s->cfg.channels || a == b)) return false;
    s->cross_form = form;
    s->cross_a = a;
    s->cross_b = b;
    s->cross_invert = form != CROSS_OFF && invert;
    welch_clear(s);
    return true;
}

void welch_cross(const Welch* s, bool density, double* out) {
    const uint32_t bins = welch_bins(s);
    const double scale = density ? 1.0 / (s->cfg.sample_rate * s->sum_w2) : 1.0 / (s->sum_w * s->sum_w);
    for (uint32_t k = 0; k < bins; ++k) {
        const double f = (s->segments == 0 || s->cross_form == CROSS_OFF) ? 0.0 : scale * one_sided(s, k);
        out[2 * k] = s->xacc[2 * k] * f;
        out[2 * k + 1] = s->xacc[2 * k + 1] * f;
    }
}
