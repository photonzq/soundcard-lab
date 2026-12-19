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
//
// [H] G. Heinzel, A. Ruediger, R. Schilling, "Spectrum and spectral density estimation by the Discrete Fourier
//     transform (DFT), including a comprehensive list of window functions and some new flat-top windows",
//     Max-Planck-Institut fuer Gravitationsphysik (Albert-Einstein-Institut), Teilinstitut Hannover, 15 February 2002;
//     no DOI, handle hdl:11858/00-001M-0000-0013-557A-5. Pages are the report's printed page numbers.
// [S] SciPy 1.18.1, scipy/signal/windows/_windows.py (BSD-3-Clause licence).
// [K] A. Kapitanov, https://github.com/hukenovs/blackman_harris_win (GPL-3.0 licence), README.md at commit
//     c40ce8078ebe962a15b3f82b6f933950a98685b7, lines 45 to 51.
// [A] H.-H. Albrecht, "A family of cosine-sum windows for high-resolution measurements", Proc. IEEE ICASSP 2001,
//     vol. 5, pp. 3081-3084, doi:10.1109/ICASSP.2001.940309 (a scan that prints no minus signs).
bool window_fill_d(WindowKind kind, uint32_t n, double* w) {
    // Hann: [H] Section C.4, p. 31, Eq. 70, w_j = (1 - cos z) / 2; [S] hann, line 876, general_hamming(M, 0.5).
    static const double hann[2] = {0.5, 0.5};
    // Blackman-Harris, 4 terms ("BH92"): [H] Section C.6, p. 32, Eq. 80, w_j = 0.35875 - 0.48829 cos z
    // + 0.14128 cos 2z - 0.01168 cos 3z, which [H] takes from F. J. Harris, Proc. IEEE 66(1), 51-83 (1978),
    // doi:10.1109/PROC.1978.10837; [S] blackmanharris, line 613.
    static const double bh[4] = {0.35875, 0.48829, 0.14128, 0.01168};
    // SciPy's flat top: [S] flattop, line 682, whose docstring cites G. D'Antona, A. Ferrero, "Digital Signal
    // Processing for Measurement Systems", Springer (2006), p. 70, doi:10.1007/0-387-28666-7 (not checked against
    // the book). Its ends step: w(0) = a0 - a1 + a2 - a3 + a4 = -4.21051e-4.
    static const double ft[5] = {0.21557895, 0.41663158, 0.277263158, 0.083578947, 0.006947368};
    // Blackman-Harris, 7 terms: [K], "Example: 7-term Blackman-Harris window coefficients", printed with their signs
    // (a1 = -0.43329793923448, ...) and "up to 180 dB side lobe level"; its highest sidelobe is -180.05 dB at
    // 7.29 bins (framework_plan.md, Section 63). It is not Albrecht's minimum-sidelobe window (albrecht7 below):
    // [A] cites "the 7-term Blackman-Harris window" as its reference [3], O. M. Solomon Jr., "The use of DFT
    // windows in signal-to-noise ratio and harmonic distortion computations", IEEE Trans. Instrum. Meas. 43(2),
    // 194-199 (1994), doi:10.1109/19.293419, which was not read.
    static const double bh7[7] = {0.27105140069342, 0.43329793923448, 0.21812299954311, 0.06592544638803,
                                  0.01081174209837, 0.00077658482522, 0.00001388721735};
    // Heinzel's flat tops, continuous at the ends (1 + sum c_k = 0, [H] Eq. 161, p. 45, so the sidelobes fall as
    // f^-3): HFT90D, [H] Section D.3.3, p. 46, Eq. 170 (NENBW 3.8832 bins, Eq. 171; first zero at 5.00 bins; highest
    // sidelobe -90.2 dB at 5.58 bins); HFT116D, Section D.3.4, p. 47, Eq. 174 (4.2186 bins, Eq. 175; 6.00 bins;
    // -116.8 dB at 7.52 bins); HFT144D, Section D.3.5, p. 47, Eq. 178 (4.5386 bins, Eq. 179; 7.00 bins; -144.1 dB
    // at 7.07 bins).
    static const double hft90d[5] = {1.0, 1.942604, 1.340318, 0.440811, 0.043097};
    static const double hft116d[6] = {1.0, 1.9575375, 1.4780705, 0.6367431, 0.1228389, 0.0066288};
    static const double hft144d[7] = {1.0,        1.96760033, 1.57983607, 0.81123644,
                                      0.22583558, 0.02773848, 0.00090360};
    // Albrecht's minimum-sidelobe window, 7 terms: [A], Table 1, p. 3084, "7-term window", A_0 to A_6 as printed, for
    // w(t) = sum_p (-1)^p A_p cos(2 pi p t / T_w), [A] Eq. (1), p. 3081, so a_k = A_k (the scan prints "( 1)^p": its
    // minus signs are lost, and framework_plan.md, Section 63, derives them back). [A], Table 2, p. 3084, row "7-term":
    // highest sidelobe -180.468 dB, coherent gain -11.33355 dB, scallop loss 0.48523 dB, ENBW 2.63025 bins (the dB
    // values printed without their minus signs); its zeros lie at every whole Q >= G + 1 = 7 bins ([A], Section 2,
    // p. 3082). The same digits to 15 places: H.-H. Albrecht, "Tailored Minimum Sidelobe and Minimum Sidelobe
    // Cosine-Sum Windows. A Catalog", Version 1.0, PTB (2012), doi:10.7795/110.20121022AA, p. 161, window
    // w-06-00-18046.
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
    std::free(s->wcorr);
    std::free(s->ovl_rho);
    std::free(s->corr_window);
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
    s->xpow_a = s->xpow_b = 0.0;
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
    double w = 1.0 / static_cast<double>(s->segments + 1);
    if (mode == AVG_EXPONENTIAL && s->cfg.average_count > 0 && s->segments + 1 > s->cfg.average_count)
        w = 1.0 / s->cfg.average_count;
    const bool replace = mode == AVG_NONE || s->segments == 0;
    double energy_a = 0.0, energy_b = 0.0;  // the cross channels' segment energies, set in the loop below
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
        if (s->cfg.detrend_mean) {
            for (uint32_t i = 0; i < n; ++i) mean += x[i];
            mean /= n;
        }
        for (uint32_t i = 0; i < n; ++i) s->buf[i] = (x[i] - mean) * s->window[i];
        // a cross channel's segment energy sum((w x)^2), for the plain correlation's normalisation (welch_correlation)
        double energy = 0.0;
        if (s->cross_form != CROSS_OFF && (c == s->cross_a || c == s->cross_b))
            for (uint32_t i = 0; i < n; ++i) energy += s->buf[i] * s->buf[i];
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
        if (s->cross_form != CROSS_OFF && (c == s->cross_a || c == s->cross_b)) {
            double* dst = c == s->cross_a ? s->spec_a : s->spec_b;
            const bool corr = s->cross_form == CROSS_CORRELATION || s->cross_form == CROSS_CORRELATION_PHAT;
            if (corr && s->corr_window != nullptr) {
                // the correlation forms' own frame, with Hann (welch_set_cross); the spectrum's transform is done
                // with, so its buffer takes the frame
                energy = 0.0;
                for (uint32_t i = 0; i < n; ++i) {
                    s->buf[i] = (x[i] - mean) * s->corr_window[i];
                    energy += s->buf[i] * s->buf[i];
                }
                fft_reald_forward(s->fft, s->buf, dst, s->work);
            } else {
                std::memcpy(dst, s->spec, (n + 2) * sizeof(double));
            }
            (c == s->cross_a ? energy_a : energy_b) = energy;
        }
    }
    if (s->cross_form != CROSS_OFF) {  // conj(X_a) X_b, averaged linearly under peak hold; with b inverted, its negative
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
        // the energies with the products' own weights, so that the correlation's normalisation matches its numerator
        // in every mode (framework_plan.md, Section 101)
        if (replace) {
            s->xpow_a = energy_a;
            s->xpow_b = energy_b;
        } else {
            s->xpow_a += (energy_a - s->xpow_a) * w;
            s->xpow_b += (energy_b - s->xpow_b) * w;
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
    spectrum_out(s, channel, 1.0 / (s->cfg.sample_rate * s->sum_w2), out);
}

void welch_power(const Welch* s, uint32_t channel, double* out) {
    // For an isolated, bin-centred sinusoid, the positive-frequency coefficient has magnitude A sum(w)/2.
    // Squaring, dividing by sum(w)^2 and folding the negative-frequency bin gives the sinusoid's RMS power A^2/2.
    spectrum_out(s, channel, 1.0 / (s->sum_w * s->sum_w), out);
}

bool welch_complete(const Welch* s) {
    return s->cfg.average == AVG_LINEAR && s->cfg.average_count > 0 && s->segments >= s->cfg.average_count;
}

// Power spectrum / density = fs sum(w^2) / sum(w)^2, the window's equivalent noise bandwidth in Hz.
// Divide that bandwidth by the bin spacing fs/N to express it in bins.
double welch_enbw_bins(const Welch* s) { return s->cfg.nfft * s->sum_w2 / (s->sum_w * s->sum_w); }

// Counted independent: the reciprocal of the sum of squared weights.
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
    if (form != CROSS_OFF && (a >= s->cfg.channels || b >= s->cfg.channels || a == b || form > CROSS_REAL_SIGNED))
        return false;
    // The correlation forms transform the pair again with Hann, unless the spectrum's window is Hann already
    // (framework_plan.md, Section 101.3): a narrow window, such as the default HFT144D, holds little of a delay near
    // the edge of the lags in a frame.
    const bool corr = form == CROSS_CORRELATION || form == CROSS_CORRELATION_PHAT;
    if (corr && s->cfg.window != WIN_HANN && s->corr_window == nullptr) {
        s->corr_window = static_cast<double*>(std::malloc(s->cfg.nfft * sizeof(double)));
        if (s->corr_window == nullptr || !window_fill_d(WIN_HANN, s->cfg.nfft, s->corr_window)) {
            std::free(s->corr_window);
            s->corr_window = nullptr;
            return false;
        }
    }
    s->cross_form = form;
    s->cross_a = a;
    s->cross_b = b;
    s->cross_invert = form != CROSS_OFF && invert;
    welch_clear(s);
    return true;
}

void welch_correlation(Welch* s, bool phat, double* out) {
    const uint32_t n = s->cfg.nfft, bins = n / 2 + 1, quarter = n / 4;
    if (s->segments == 0 || s->cross_form == CROSS_OFF) {
        for (uint32_t i = 0; i < bins; ++i) out[i] = 0.0;
        return;
    }
    // The circular autocorrelation of the correlation forms' window, Hann, once: |W_k|^2 transformed back, over its
    // value at lag 0. The windowed segments' correlation is the signals' correlation times this, which lowers the plain
    // form's peak at large lags and pulls it towards lag 0; dividing by it removes both. The phase transform is not
    // divided: a pure delay makes it 1 at its lag once the frames are many, and the division would only raise the noise
    // at large lags (framework_plan.md, Section 101.3).
    if (s->wcorr == nullptr) {
        s->wcorr = static_cast<double*>(std::malloc(n * sizeof(double)));
        if (s->wcorr == nullptr) {
            for (uint32_t i = 0; i < bins; ++i) out[i] = 0.0;
            return;
        }
        fft_reald_forward(s->fft, s->corr_window != nullptr ? s->corr_window : s->window, s->spec, s->work);
        for (uint32_t k = 0; k < bins; ++k) {
            s->spec[2 * k] = s->spec[2 * k] * s->spec[2 * k] + s->spec[2 * k + 1] * s->spec[2 * k + 1];
            s->spec[2 * k + 1] = 0.0;
        }
        fft_reald_inverse(s->fft, s->spec, s->wcorr);
        const double w0 = s->wcorr[0] > 0.0 ? s->wcorr[0] : 1.0;
        for (uint32_t i = 0; i < n; ++i) s->wcorr[i] /= w0;
    }
    if (phat) {  // unit magnitude; a bin far below the largest carries no phase worth keeping
        // each bin's magnitude once, kept in buf until the inverse overwrites it; the plain correlation needs none
        // (performance_review.md, "Suggested optimizations", C22)
        double big = 0.0;
        for (uint32_t k = 0; k < bins; ++k) {
            s->buf[k] = std::hypot(s->xacc[2 * k], s->xacc[2 * k + 1]);
            big = std::fmax(big, s->buf[k]);
        }
        for (uint32_t k = 0; k < bins; ++k) {
            double re = s->xacc[2 * k], im = s->xacc[2 * k + 1];
            const double m = s->buf[k];
            if (m > 1e-12 * big) { re /= m; im /= m; } else { re = 0.0; im = 0.0; }
            s->spec[2 * k] = re;
            s->spec[2 * k + 1] = im;
        }
    } else {
        std::memcpy(s->spec, s->xacc, 2 * size_t{bins} * sizeof(double));
    }
    fft_reald_inverse(s->fft, s->spec, s->buf);  // x_n = (1/N) sum_k X_k e^{+2 pi i k n / N}
    double norm = 1.0;
    if (!phat) {
        // Each channel's segment energy sum((w x)^2), the inverse transform at lag 0 of its two-sided |X_k|^2
        // (Parseval), averaged with the products' own weights in every mode. The displayed power rows would not do:
        // under Peak hold they hold each bin's largest value and under the vector average the power of the complex
        // mean, so that one signal on both channels read below or far above 1 (framework_plan.md, Section 101.1).
        norm = std::sqrt(s->xpow_a * s->xpow_b);
        if (!(norm > 0.0)) norm = 1.0;
    }
    for (uint32_t i = 0; i < bins; ++i) {
        const uint32_t j = (i + n - quarter) % n;  // lag i - n/4, modulo n
        const double c = phat ? 1.0 : (s->wcorr[j] > 1e-3 ? s->wcorr[j] : 1e-3);
        out[i] = s->buf[j] / norm / c;
    }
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
