#include "xspectrum.h"

#include <cmath>
#include <cstdlib>
#include <cstring>

static const double kPi = 3.14159265358979323846;

bool xspec_init(XSpectrum* s, const WelchConfig* cfg) {
    std::memset(s, 0, sizeof(*s));
    // The shortest segment, 4 frames (three bins), is a design choice; the hop must lie between 1 and nfft, as for the
    // spectrum (welch_init).
    if (cfg->nfft < 4 || cfg->hop == 0 || cfg->hop > cfg->nfft) return false;
    s->cfg = *cfg;
    const uint32_t n = cfg->nfft, bins = n / 2 + 1;
    s->fft = fft_reald_create_reused(n);  // a transform per segment: measured when planning is configured (fft.h)
    s->window = static_cast<double*>(std::malloc(n * sizeof(double)));
    s->xseg = static_cast<float*>(std::malloc(n * sizeof(float)));
    s->yseg = static_cast<float*>(std::malloc(n * sizeof(float)));
    s->buf = static_cast<double*>(std::malloc(n * sizeof(double)));
    s->work = static_cast<double*>(std::malloc(n * sizeof(double)));
    s->xs = static_cast<double*>(std::malloc((n + 2) * sizeof(double)));
    s->ys = static_cast<double*>(std::malloc((n + 2) * sizeof(double)));
    s->gxx = static_cast<double*>(std::calloc(bins, sizeof(double)));
    s->gyy = static_cast<double*>(std::calloc(bins, sizeof(double)));
    s->gxy = static_cast<double*>(std::calloc(2 * size_t{bins}, sizeof(double)));
    if (!s->fft || !s->window || !s->xseg || !s->yseg || !s->buf || !s->work || !s->xs || !s->ys || !s->gxx ||
        !s->gyy || !s->gxy || !window_fill_d(cfg->window, n, s->window)) {
        xspec_free(s);
        return false;
    }
    for (uint32_t i = 0; i < n; ++i) s->sum_w2 += s->window[i] * s->window[i];
    // rho(j hop) = OC(j hop)^2 for the hops at which two segments overlap, OC(d) = sum_n w[n] w[n + d] / sum_n w[n]^2
    // over the n where both lie in the segment (spectrum.h, the equivalent count; Heinzel's Eq. 27, p. 19, cited in
    // spectrum.cpp as [H]); their running sums for xspec_equivalent
    s->rho_terms = (n - 1) / cfg->hop;
    s->rho_prefix = static_cast<double*>(std::calloc(s->rho_terms + 1, sizeof(double)));
    if (!s->rho_prefix) {
        xspec_free(s);
        return false;
    }
    for (uint32_t j = 1; j <= s->rho_terms; ++j) {
        const uint32_t d = j * cfg->hop;
        double c = 0.0;
        for (uint32_t i = 0; i + d < n; ++i) c += s->window[i] * s->window[i + d];
        const double oc = c / s->sum_w2;
        s->rho_prefix[j] = s->rho_prefix[j - 1] + oc * oc;
    }
    return true;
}

void xspec_free(XSpectrum* s) {
    fft_reald_destroy(s->fft);
    std::free(s->window);
    std::free(s->xseg);
    std::free(s->yseg);
    std::free(s->buf);
    std::free(s->work);
    std::free(s->xs);
    std::free(s->ys);
    std::free(s->gxx);
    std::free(s->gyy);
    std::free(s->gxy);
    std::free(s->rho_prefix);
    std::memset(s, 0, sizeof(*s));
}

void xspec_clear(XSpectrum* s) {
    const uint32_t bins = xspec_bins(s);
    std::memset(s->gxx, 0, bins * sizeof(double));
    std::memset(s->gyy, 0, bins * sizeof(double));
    std::memset(s->gxy, 0, 2 * size_t{bins} * sizeof(double));
    s->segments = 0;
    s->fill = 0;
    s->have_index = false;
    s->have_over = false;
    s->rejected = 0;
    s->run_len = 0;
    s->have_last = false;
    s->eq_den = 0.0;
    s->first_start = 0;
}

void xspec_break(XSpectrum* s) {
    s->fill = 0;
    s->have_index = false;
    s->run_len = 0;
    s->have_last = false;
}

double xspec_equivalent(const XSpectrum* s) {
    if (!(s->eq_den > 0.0)) return 0.0;
    const double m = static_cast<double>(s->segments);
    return m * m / s->eq_den;
}

// One segment: its own mean removed when asked, windowed and transformed, as spectrum.cpp's process_segment does
// (Heinzel's procedure 4 and SciPy's detrend='constant'; spectrum.h).
static void transform(XSpectrum* s, const float* seg, double* out) {
    const uint32_t n = s->cfg.nfft;
    double mean = 0.0;
    if (s->cfg.detrend_mean) {
        for (uint32_t i = 0; i < n; ++i) mean += seg[i];
        mean /= n;
    }
    for (uint32_t i = 0; i < n; ++i) s->buf[i] = (seg[i] - mean) * s->window[i];
    fft_reald_forward(s->fft, s->buf, out, s->work);
}

// The spectra in xs and ys folded into the averages.
static void accumulate(XSpectrum* s) {
    const uint32_t bins = s->cfg.nfft / 2 + 1;
    // The running mean, then the exponential mean of time constant average_count segments (derived in spectrum.cpp,
    // process_segment).
    double w = 1.0 / static_cast<double>(s->segments + 1);
    if (s->cfg.average == AVG_EXPONENTIAL && s->cfg.average_count > 0 && s->segments + 1 > s->cfg.average_count)
        w = 1.0 / s->cfg.average_count;
    const bool replace = s->cfg.average == AVG_NONE || s->segments == 0;
    for (uint32_t k = 0; k < bins; ++k) {
        double xr = s->xs[2 * k], xi = s->xs[2 * k + 1], yr = s->ys[2 * k], yi = s->ys[2 * k + 1];
        double pxx = xr * xr + xi * xi, pyy = yr * yr + yi * yi;
        double cr = xr * yr + xi * yi, ci = xr * yi - xi * yr;  // conj(X) Y = (xr - i xi)(yr + i yi), Herlufsen Eq. 2.7
        if (replace) {
            s->gxx[k] = pxx, s->gyy[k] = pyy, s->gxy[2 * k] = cr, s->gxy[2 * k + 1] = ci;
        } else {
            s->gxx[k] += (pxx - s->gxx[k]) * w;
            s->gyy[k] += (pyy - s->gyy[k]) * w;
            s->gxy[2 * k] += (cr - s->gxy[2 * k]) * w;
            s->gxy[2 * k + 1] += (ci - s->gxy[2 * k + 1]) * w;
        }
    }
    if (s->cfg.average == AVG_NONE) s->segments = 1;
    else ++s->segments;
}

static void process_segment(XSpectrum* s) {
    transform(s, s->xseg, s->xs);
    transform(s, s->yseg, s->ys);
    accumulate(s);
}

bool xspec_add_record(XSpectrum* s, const float* x, uint32_t x_stride, const float* y, uint32_t y_stride, uint32_t n,
                      const double* wx, const double* wy, uint64_t first_index) {
    const uint32_t nfft = s->cfg.nfft;
    if (n == 0 || n > nfft) return false;
    // each input weighted by its own window and padded with zeros to the transform's length
    for (uint32_t i = 0; i < n; ++i) s->buf[i] = x[size_t{i} * x_stride] * (wx ? wx[i] : 1.0);
    for (uint32_t i = n; i < nfft; ++i) s->buf[i] = 0.0;
    fft_reald_forward(s->fft, s->buf, s->xs, s->work);
    for (uint32_t i = 0; i < n; ++i) s->buf[i] = y[size_t{i} * y_stride] * (wy ? wy[i] : 1.0);
    for (uint32_t i = n; i < nfft; ++i) s->buf[i] = 0.0;
    fft_reald_forward(s->fft, s->buf, s->ys, s->work);
    // a record is independent of the others: it adds 1 to the equivalent count's denominator and ends any run
    if (s->segments == 0) s->first_start = first_index;
    s->eq_den += 1.0;
    s->run_len = 0;
    s->have_last = false;
    s->last_start = first_index;
    s->fill = 0;
    s->have_index = false;
    accumulate(s);
    return true;
}

uint32_t xspec_feed(XSpectrum* s, const float* x, uint32_t x_stride, const float* y, uint32_t y_stride, uint64_t n,
                    uint64_t first_index) {
    if (s->have_index && first_index != s->next_index) s->fill = 0;
    s->have_index = true;
    s->next_index = first_index + n;
    const uint32_t N = s->cfg.nfft, keep = N - s->cfg.hop;
    const bool full = s->cfg.average == AVG_LINEAR && s->cfg.average_count > 0;
    uint32_t done = 0;
    for (uint64_t i = 0; i < n; ++i) {
        const float xv = x[i * x_stride], yv = y[i * y_stride];
        if (s->over > 0.0 && (std::fabs(xv) >= s->over || std::fabs(yv) >= s->over)) {
            s->have_over = true;
            s->last_over = first_index + i;
        }
        s->xseg[s->fill] = xv;
        s->yseg[s->fill] = yv;
        if (++s->fill == N) {
            const uint64_t start = first_index + i + 1 - N;  // the segment's first frame
            if (s->have_over && s->last_over >= start) {
                // left out: an input reached the overload level inside it; the run of segments a hop apart ends
                ++s->rejected;
                s->run_len = 0;
                s->have_last = false;
            } else if (!(full && s->segments >= s->cfg.average_count)) {
                // the equivalent count's denominator (xspec_equivalent): a segment a hop after the last adds
                // 1 + 2 sum_{j=1}^{min(r, terms)} rho(j hop) to D, r the run's segments so far, which raises the run's
                // r + 2 sum_{j=1}^{r-1} (r - j) rho(j hop) to that of r + 1 segments; another starts a run, adding 1
                if (s->have_last && start == s->last_start + s->cfg.hop) {
                    const uint64_t m = s->run_len < s->rho_terms ? s->run_len : s->rho_terms;
                    s->eq_den += 1.0 + 2.0 * s->rho_prefix[m];
                    ++s->run_len;
                } else {
                    s->eq_den += 1.0;
                    s->run_len = 1;
                }
                if (s->segments == 0) s->first_start = start;
                s->last_start = start;
                s->have_last = true;
                process_segment(s);
                ++done;
            }
            std::memmove(s->xseg, s->xseg + s->cfg.hop, keep * sizeof(float));
            std::memmove(s->yseg, s->yseg + s->cfg.hop, keep * sizeof(float));
            s->fill = keep;
        }
    }
    return done;
}

void xspec_response(const XSpectrum* s, double delay_frames, double* h1, double* h2, double* coherence, double* gxx,
                    double* gyy) {
    const uint32_t n = s->cfg.nfft, bins = n / 2 + 1;
    const double dens = 1.0 / (s->cfg.sample_rate * s->sum_w2);
    // For Y = H X, Gxy = H Gxx and Gyy = |H|^2 Gxx. Both quotients recover H, and coherence is one.
    // Uncorrelated response noise adds to Gyy, so H1 avoids that bias. Uncorrelated reference noise adds to Gxx,
    // so H2 avoids the corresponding bias. Common one-sided and window factors cancel in all three ratios.
    // (Herlufsen, Technical Review 1984-1, Sections 4.1 to 4.3, pp. 28-32, Eqs. 4.12, 4.13, 4.16 and 4.17; xspectrum.h.
    // The one-sided factor 2 and the scale 1 / (fs sum w^2) multiply numerator and denominator alike, so the averages
    // are kept unscaled and only the densities gxx and gyy are scaled, by dens and the one-sided factor.)
    for (uint32_t k = 0; k < bins; ++k) {
        const double pxx = s->gxx[k], pyy = s->gyy[k], cr = s->gxy[2 * k], ci = s->gxy[2 * k + 1];
        // exp(+2 pi i k d / n) removes a delay of d frames from y relative to x
        const double a = 2.0 * kPi * k * delay_frames / n, er = std::cos(a), ei = std::sin(a);
        if (h1) {
            double r = pxx > 0.0 ? cr / pxx : 0.0, i = pxx > 0.0 ? ci / pxx : 0.0;
            h1[2 * k] = r * er - i * ei;
            h1[2 * k + 1] = r * ei + i * er;
        }
        if (h2) {  // G_yy / G_yx with G_yx = conj(G_xy): G_yy G_xy / |G_xy|^2
            double m = cr * cr + ci * ci;
            double r = m > 0.0 ? pyy * cr / m : 0.0, i = m > 0.0 ? pyy * ci / m : 0.0;
            h2[2 * k] = r * er - i * ei;
            h2[2 * k + 1] = r * ei + i * er;
        }
        // |G_xy|^2 / (G_xx G_yy) (Herlufsen p. 16; SciPy's coherence, xspectrum.h); 0 where either power is 0.
        if (coherence) coherence[k] = (pxx > 0.0 && pyy > 0.0) ? (cr * cr + ci * ci) / (pxx * pyy) : 0.0;
        // DC and, for even n, Nyquist are not doubled (spectrum.cpp, one_sided).
        const bool edge = (k == 0) || (n % 2 == 0 && k == n / 2);
        if (gxx) gxx[k] = pxx * dens * (edge ? 1.0 : 2.0);
        if (gyy) gyy[k] = pyy * dens * (edge ? 1.0 : 2.0);
    }
}
