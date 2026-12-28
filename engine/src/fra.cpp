#include "fra.h"

#include <algorithm>
#include <cmath>
#include <complex>
#include <cstdlib>
#include <cstring>
#include <limits>

#include "demod.h"
#include "fft.h"
#include "harmonics.h"
#include "nco.h"

static const double kPi = 3.14159265358979323846;

// eps of the regularised division at fk Hz: 1e-8 max|X|^2 inside [f_lo, f_hi], max|X|^2 outside (fra.h). The division,
// its noise and the unity path's impulse share it.
static double regulariser_eps(double fk, double f_lo, double f_hi, double xmax) {
    return (fk >= f_lo && fk <= f_hi) ? 1e-8 * xmax : xmax;
}

// The regularised division of fra_sweep_deconvolve and fra_periodic_deconvolve, bin by bin over a transform of n_fft
// values: X becomes Y conj(X) / (|X|^2 + eps). Returns false for a silent or non-finite reference.
static bool regularised_divide(double* X, const double* Y, uint32_t n_fft, double fs, double f_lo, double f_hi) {
    const size_t bins = n_fft / 2 + 1;
    double xmax = 0.0;
    for (size_t k = 0; k < bins; ++k) xmax = std::fmax(xmax, X[2 * k] * X[2 * k] + X[2 * k + 1] * X[2 * k + 1]);
    if (!(xmax > 0.0 && std::isfinite(xmax))) return false;
    // Frequency-domain Tikhonov-regularised deconvolution, as pyfar's `regularized_spectrum_inversion` with
    // `deconvolve` (https://github.com/pyfar/pyfar/blob/main/pyfar/dsp/dsp.py; its docstring's
    // S^-1 = S* / (S* S + eps), citing O. Kirkeby & P. A. Nelson, J. Audio Eng. Soc. 47(7), 1999): the same eps, a
    // fraction of max|X|^2, with 1 outside the band. pyfar's defaults differ in two ways: 1e-10 inside the band (1e-8
    // here), and a raised-cosine cross-fade over the half octave outside each edge (a step at the edges here). pyfar
    // marks both functions for deprecation in 0.10.0 in favour of RegularizedSpectrumInversion. The stimuli whose
    // responses it divides out are those of A. Farina, "Simultaneous Measurement of Impulse Response and Distortion
    // with a Swept-Sine Technique", 108th AES Convention, 2000, Preprint 5093, and A. Novak, P. Lotton & L. Simon,
    // "Synchronized Swept-Sine: Theory, Application, and Implementation", J. Audio Eng. Soc. 63(10), 786-798, 2015,
    // doi:10.17743/jaes.2015.0071; the two papers are cited for the stimuli, not for this division.
    // Solves per bin: min_H |X H - Y|^2 + eps |H|^2 -> H = Y conj(X) / (|X|^2 + eps). In the noiseless case Y = H_true X,
    // the result is H_true times |X|^2/(|X|^2 + eps). Weak reference bins shrink toward zero, and the
    // higher penalty outside the requested band suppresses those bins without a hard frequency cut.
    // Even a unity loopback therefore gives a band-limited impulse with tails on both sides of zero.
    // Cutting those tails unequally can change the phase near each band edge (notes/framework/fra_impulse_review.md).
    for (size_t k = 0; k < bins; ++k) {
        const double fk = static_cast<double>(k) * fs / n_fft;
        const double eps = regulariser_eps(fk, f_lo, f_hi, xmax);
        const double xr = X[2 * k], xi = X[2 * k + 1], yr = Y[2 * k], yi = Y[2 * k + 1];
        const double den = xr * xr + xi * xi + eps;
        // Y conj(X) / (|X|^2 + eps)
        X[2 * k] = (yr * xr + yi * xi) / den;
        X[2 * k + 1] = (yi * xr - yr * xi) / den;
    }
    return true;
}

// The unity path's spectrum of the same division (fra_sweep_unity, fra_periodic_unity): X becomes |X|^2 / (|X|^2 +
// eps), real; the same arithmetic as regularised_divide(X, X), whose imaginary part is then exactly 0. False as
// regularised_divide.
static bool unity_spectrum(double* X, uint32_t n_fft, double fs, double f_lo, double f_hi) {
    const size_t bins = n_fft / 2 + 1;
    double xmax = 0.0;
    for (size_t k = 0; k < bins; ++k) xmax = std::fmax(xmax, X[2 * k] * X[2 * k] + X[2 * k + 1] * X[2 * k + 1]);
    if (!(xmax > 0.0 && std::isfinite(xmax))) return false;
    for (size_t k = 0; k < bins; ++k) {
        const double fk = static_cast<double>(k) * fs / n_fft;
        const double xr = X[2 * k], xi = X[2 * k + 1];
        const double p = xr * xr + xi * xi;
        X[2 * k] = p / (p + regulariser_eps(fk, f_lo, f_hi, xmax));
        X[2 * k + 1] = 0.0;
    }
    return true;
}

bool fra_periodic_deconvolve(const double* x, const double* y, uint32_t n, double fs, double f_lo, double f_hi,
                             double* ir, bool (*cancel)(void*), void* context) {
    const auto cancelled = [&]() { return cancel && cancel(context); };
    if (cancelled()) return false;
    if (!x || !y || !ir || n < 4 || !(f_lo >= 0.0 && f_hi > f_lo && f_hi <= 0.5 * fs) || !std::isfinite(fs))
        return false;
    for (uint32_t i = 0; i < n; ++i)
        if (!std::isfinite(x[i]) || !std::isfinite(y[i])) return false;
    FftRealD* f = fft_reald_create(n);
    const size_t bins = n / 2 + 1;
    double* work = static_cast<double*>(std::malloc(n * sizeof(double)));
    double* X = static_cast<double*>(std::malloc(2 * bins * sizeof(double)));
    double* Y = static_cast<double*>(std::malloc(2 * bins * sizeof(double)));
    bool ok = f && work && X && Y && !cancelled() && fft_reald_forward(f, x, X, work) == 0 &&
              fft_reald_forward(f, y, Y, work) == 0 && !cancelled() &&
              regularised_divide(X, Y, n, fs, f_lo, f_hi) && fft_reald_inverse(f, X, ir) == 0;
    fft_reald_destroy(f);
    std::free(work);
    std::free(X);
    std::free(Y);
    return ok && !cancelled();
}

bool fra_periodic_noise(const double* xm, const double* ym, const double* dx, const double* dy, uint32_t n, double fs,
                        double f_lo, double f_hi, double* noise_ir, bool (*cancel)(void*), void* context) {
    const auto cancelled = [&]() { return cancel && cancel(context); };
    if (cancelled()) return false;
    if (!xm || !ym || !dy || !noise_ir || n < 4 || !(f_lo >= 0.0 && f_hi > f_lo && f_hi <= 0.5 * fs) ||
        !std::isfinite(fs))
        return false;
    for (uint32_t i = 0; i < n; ++i)
        if (!std::isfinite(xm[i]) || !std::isfinite(ym[i]) || !std::isfinite(dy[i]) || (dx && !std::isfinite(dx[i])))
            return false;
    FftRealD* f = fft_reald_create(n);
    const size_t bins = n / 2 + 1;
    double* work = static_cast<double*>(std::malloc(n * sizeof(double)));
    double* X = static_cast<double*>(std::malloc(2 * bins * sizeof(double)));
    double* Y = static_cast<double*>(std::malloc(2 * bins * sizeof(double)));
    double* DX = static_cast<double*>(std::calloc(2 * bins, sizeof(double)));
    double* DY = static_cast<double*>(std::malloc(2 * bins * sizeof(double)));
    bool ok = f && work && X && Y && DX && DY && !cancelled() && fft_reald_forward(f, xm, X, work) == 0 &&
              fft_reald_forward(f, ym, Y, work) == 0 && fft_reald_forward(f, dy, DY, work) == 0 &&
              (!dx || fft_reald_forward(f, dx, DX, work) == 0) && !cancelled();
    if (ok) {
        double xmax = 0.0;
        for (size_t k = 0; k < bins; ++k) xmax = std::fmax(xmax, X[2 * k] * X[2 * k] + X[2 * k + 1] * X[2 * k + 1]);
        ok = xmax > 0.0 && std::isfinite(xmax);
        for (size_t k = 0; ok && k < bins; ++k) {
            // the same regularisation as regularised_divide, so that the noise passes the division as the response
            // does (Eq. 125); to first order in the noise, H = Ym / Xm changes by (dY - H dX) / Xm (Eq. 160)
            const double fk = static_cast<double>(k) * fs / n;
            const double eps = regulariser_eps(fk, f_lo, f_hi, xmax);
            const std::complex<double> xk(X[2 * k], X[2 * k + 1]), yk(Y[2 * k], Y[2 * k + 1]);
            const std::complex<double> dxk(DX[2 * k], DX[2 * k + 1]), dyk(DY[2 * k], DY[2 * k + 1]);
            const double den = std::norm(xk) + eps;
            const std::complex<double> h = yk * std::conj(xk) / den;
            // For a recorded reference this approximates the regularised derivative. With eps fixed it omits
            // yk * eps * conj(dxk) / den^2, negligible for strong bins and zero for a generated reference.
            const std::complex<double> dh = (dyk - h * dxk) * std::conj(xk) / den;
            X[2 * k] = dh.real();
            X[2 * k + 1] = dh.imag();
        }
        ok = ok && fft_reald_inverse(f, X, noise_ir) == 0;
    }
    fft_reald_destroy(f);
    std::free(work);
    std::free(X);
    std::free(Y);
    std::free(DX);
    std::free(DY);
    return ok && !cancelled();
}

bool fra_sweep_deconvolve(const float* x, const float* y, uint32_t n, double fs, double f_lo, double f_hi,
                          uint32_t n_fft, double* ir, bool (*cancel)(void*), void* context) {
    const auto cancelled = [&]() { return cancel && cancel(context); };
    if (cancelled()) return false;
    if (!x || !y || !ir || n == 0 || n_fft < 4 || n > n_fft / 2 || (n_fft & (n_fft - 1)) != 0 ||
        !(f_lo >= 0.0 && f_hi > f_lo && f_hi <= 0.5 * fs) || !std::isfinite(fs)) return false;
    for (uint32_t i = 0; i < n; ++i)
        if (!std::isfinite(x[i]) || !std::isfinite(y[i])) return false;
    FftRealD* f = fft_reald_create(n_fft);
    const size_t bins = n_fft / 2 + 1;
    double* buf = static_cast<double*>(std::calloc(n_fft, sizeof(double)));
    double* work = static_cast<double*>(std::malloc(n_fft * sizeof(double)));
    double* X = static_cast<double*>(std::malloc(2 * bins * sizeof(double)));
    double* Y = static_cast<double*>(std::malloc(2 * bins * sizeof(double)));
    bool ok = f && buf && work && X && Y;
    if (ok && !cancelled()) {
        for (uint32_t i = 0; i < n; ++i) buf[i] = x[i];
        ok = fft_reald_forward(f, buf, X, work) == 0;
    } else ok = false;
    if (ok && !cancelled()) {
        std::memset(buf, 0, n_fft * sizeof(double));
        for (uint32_t i = 0; i < n; ++i) buf[i] = y[i];
        ok = fft_reald_forward(f, buf, Y, work) == 0;
    } else ok = false;
    if (ok && !cancelled()) {
        ok = regularised_divide(X, Y, n_fft, fs, f_lo, f_hi) && !cancelled() && fft_reald_inverse(f, X, ir) == 0;
    } else ok = false;
    fft_reald_destroy(f);
    std::free(buf);
    std::free(work);
    std::free(X);
    std::free(Y);
    return ok && !cancelled();
}

bool fra_sweep_unity(const float* x, uint32_t n, double fs, double f_lo, double f_hi, uint32_t n_fft, double* b,
                     bool (*cancel)(void*), void* context) {
    const auto cancelled = [&]() { return cancel && cancel(context); };
    if (cancelled()) return false;
    if (!x || !b || n == 0 || n_fft < 4 || n > n_fft / 2 || (n_fft & (n_fft - 1)) != 0 ||
        !(f_lo >= 0.0 && f_hi > f_lo && f_hi <= 0.5 * fs) || !std::isfinite(fs)) return false;
    for (uint32_t i = 0; i < n; ++i)
        if (!std::isfinite(x[i])) return false;
    FftRealD* f = fft_reald_create(n_fft);
    const size_t bins = n_fft / 2 + 1;
    double* buf = static_cast<double*>(std::calloc(n_fft, sizeof(double)));
    double* work = static_cast<double*>(std::malloc(n_fft * sizeof(double)));
    double* X = static_cast<double*>(std::malloc(2 * bins * sizeof(double)));
    bool ok = f && buf && work && X && !cancelled();
    if (ok) {
        for (uint32_t i = 0; i < n; ++i) buf[i] = x[i];
        ok = fft_reald_forward(f, buf, X, work) == 0 && !cancelled() && unity_spectrum(X, n_fft, fs, f_lo, f_hi) &&
             fft_reald_inverse(f, X, b) == 0;
    }
    fft_reald_destroy(f);
    std::free(buf);
    std::free(work);
    std::free(X);
    return ok && !cancelled();
}

bool fra_periodic_unity(const double* x, uint32_t n, double fs, double f_lo, double f_hi, double* b,
                        bool (*cancel)(void*), void* context) {
    const auto cancelled = [&]() { return cancel && cancel(context); };
    if (cancelled()) return false;
    if (!x || !b || n < 4 || !(f_lo >= 0.0 && f_hi > f_lo && f_hi <= 0.5 * fs) || !std::isfinite(fs)) return false;
    for (uint32_t i = 0; i < n; ++i)
        if (!std::isfinite(x[i])) return false;
    FftRealD* f = fft_reald_create(n);
    const size_t bins = n / 2 + 1;
    double* work = static_cast<double*>(std::malloc(n * sizeof(double)));
    double* X = static_cast<double*>(std::malloc(2 * bins * sizeof(double)));
    const bool ok = f && work && X && !cancelled() && fft_reald_forward(f, x, X, work) == 0 && !cancelled() &&
                    unity_spectrum(X, n, fs, f_lo, f_hi) && fft_reald_inverse(f, X, b) == 0;
    fft_reald_destroy(f);
    std::free(work);
    std::free(X);
    return ok && !cancelled();
}

bool fra_ir_to_response(const double* ir, uint32_t n_fft, int64_t centre, uint32_t pre, uint32_t post,
                        uint32_t taper, uint32_t n_out, double* out) {
    if ((n_out & (n_out - 1)) != 0 || pre + post > n_out || 2 * taper > pre + post) return false;
    FftRealD* f = fft_reald_create(n_out);
    double* buf = static_cast<double*>(std::calloc(n_out, sizeof(double)));
    double* work = static_cast<double*>(std::malloc(n_out * sizeof(double)));
    bool ok = f && buf && work;
    if (ok) {
        // Frame centre + j for j in [-pre, post) goes to buf[j mod n_out]. In the DFT this advance multiplies
        // the gated spectrum by exp(+i omega centre). Zero-padding samples the same gated spectrum more densely
        // in frequency. The gate length and taper determine the resolution.
        const int64_t len = static_cast<int64_t>(pre) + post;
        for (int64_t m = 0; m < len; ++m) {
            const int64_t j = m - static_cast<int64_t>(pre);
            int64_t src = (centre + j) % static_cast<int64_t>(n_fft);
            if (src < 0) src += n_fft;
            double w = 1.0;
            if (taper > 0 && m < taper) w = 0.5 - 0.5 * std::cos(kPi * (m + 0.5) / taper);
            if (taper > 0 && len - 1 - m < taper) w = 0.5 - 0.5 * std::cos(kPi * (len - 1 - m + 0.5) / taper);
            int64_t dst = j % static_cast<int64_t>(n_out);
            if (dst < 0) dst += n_out;
            buf[dst] = ir[src] * w;
        }
        ok = fft_reald_forward(f, buf, out, work) == 0;
    }
    fft_reald_destroy(f);
    std::free(buf);
    std::free(work);
    return ok;
}

bool fra_stepped_point(const float* x, uint32_t x_stride, const float* y, uint32_t y_stride, uint64_t first,
                       uint64_t n, uint64_t ref_index0, uint64_t ref_phase0, uint64_t ref_step, double ref_amplitude,
                       uint64_t win_start, uint64_t win_len, uint32_t n_harm, SteppedPoint* out) {
    std::memset(out, 0, sizeof(*out));
    if (n_harm > kHarmonicsMax) n_harm = kHarmonicsMax;
    Demod d;
    DemodRef ref = {ref_index0, ref_phase0, ref_step, 0.0};
    double ay, py, ax = ref_amplitude, px = 0.0;
    demod_reset(&d);
    demod_add(&d, y, y_stride, first, n, &ref, win_start, win_len);
    demod_result(&d, &ay, &py);
    if (x) {
        demod_reset(&d);
        demod_add(&d, x, x_stride, first, n, &ref, win_start, win_len);
        demod_result(&d, &ax, &px);
    }
    if (!(ax > 0.0) || !(ay > 0.0)) return false;
    const double g = ay / ax, dp = py - px;
    out->h_re = g * std::cos(dp);
    out->h_im = g * std::sin(dp);
    out->y_amplitude = ay;
    out->harmonics = 1;
    // The harmonics come from the engine's one harmonic demodulator (harmonics.h), with this point's reference and the
    // Hann window over the measuring window, so that the stepped sine, the sweeper and the meters count them alike. The
    // response above keeps its own fit at the fundamental. A frequency whose second harmonic is not below 0.49 fs, or a
    // window of fewer than two periods, has no harmonics.
    const uint64_t a = first > win_start ? first : win_start;
    const uint64_t e = first + n < win_start + win_len ? first + n : win_start + win_len;
    if (n_harm >= 2 && e > a) {
        HarmonicsResult hr;
        if (!harmonics_measure(y + (a - first) * y_stride, y_stride, 1u, a, e - a, &ref, n_harm, HARM_HANN, &hr) &&
            hr.amplitude[0] > 0.0) {
            out->harmonics = hr.harmonics;
            for (uint32_t k = 2; k <= hr.harmonics; ++k) out->harmonic[k - 2] = hr.amplitude[k - 1] / hr.amplitude[0];
            out->thd = hr.thd;
        }
    }
    return true;
}

double fra_stepped_snr(const float* x, uint32_t x_stride, const float* y, uint32_t y_stride, uint64_t first,
                       uint64_t n, uint64_t ref_index0, uint64_t ref_phase0, uint64_t ref_step, double ref_amplitude,
                       uint64_t win_start, uint64_t win_len, uint32_t* segments) {
    const double nan = std::numeric_limits<double>::quiet_NaN();
    // the cycles of the test frequency in the window: the step is the phase advance per frame in units of 2^-64 turns
    const double cycles = static_cast<double>(win_len) * (static_cast<double>(ref_step) / 18446744073709551616.0);
    const uint64_t m_count = static_cast<uint64_t>(std::clamp(std::floor(cycles / 4.0), 4.0, 16.0));
    if (segments) *segments = static_cast<uint32_t>(m_count);
    const uint64_t length = win_len / m_count;
    if (length < 4) return nan;
    const DemodRef ref = {ref_index0, ref_phase0, ref_step, 0.0};
    std::complex<double> h[16];
    std::complex<double> mean = {};
    for (uint64_t m = 0; m < m_count; ++m) {
        // segment m as its own window, Hann-weighted and fitted as fra_stepped_point fits the whole window
        const uint64_t start = win_start + m * length;
        Demod d;
        demod_reset(&d);
        demod_add(&d, y, y_stride, first, n, &ref, start, length);
        double ay, py, ax = ref_amplitude, px = 0.0;
        demod_result(&d, &ay, &py);
        if (x) {
            demod_reset(&d);
            demod_add(&d, x, x_stride, first, n, &ref, start, length);
            demod_result(&d, &ax, &px);
        }
        if (!(ax > 0.0) || !std::isfinite(ay)) return nan;
        h[m] = std::polar(ay / ax, py - px);
        mean += h[m];
    }
    const double count = static_cast<double>(m_count);
    mean /= count;
    double scatter = 0.0;
    for (uint64_t m = 0; m < m_count; ++m) scatter += std::norm(h[m] - mean);
    const double v = scatter / (count * (count - 1.0));  // Eq. (156): the variance of the mean
    const double power = std::norm(mean);
    if (!(v > 0.0) || !std::isfinite(v)) return power > 0.0 ? std::numeric_limits<double>::infinity() : nan;
    return (count - 2.0) / (count - 1.0) * power / v - 1.0;  // Eq. (157)
}

bool fra_stepped_pair(const float* x, const float* y, uint32_t stride, uint64_t frames, uint64_t step,
                      SteppedPair* out) {
    constexpr uint64_t segments = 4;
    const uint64_t length = frames / segments;
    if (length < 4) return false;
    const DemodRef ref = {0, 0, step, 0.0};
    // Form the spectral products from matched windows before taking ratios. Each phasor uses the same
    // oscillator, so its arbitrary reference phase cancels in conj(X) Y. Dividing the three sums by four
    // would leave H1, H2 and magnitude-squared coherence unchanged.
    double xx = 0.0, yy = 0.0;
    std::complex<double> xy = {};
    for (uint64_t k = 0; k < segments; ++k) {
        Demod dx = {}, dy = {};
        demod_add(&dx, x, stride, 0, frames, &ref, k * length, length);
        demod_add(&dy, y, stride, 0, frames, &ref, k * length, length);
        double ax, ay, px, py;
        demod_result(&dx, &ax, &px);
        demod_result(&dy, &ay, &py);
        xx += ax * ax;
        yy += ay * ay;
        xy += std::polar(ax * ay, py - px);
    }
    const double cross = std::norm(xy);
    if (!(xx > 1e-12 * segments && yy > 1e-12 * segments && cross > 0.0) || !std::isfinite(cross))
        return false;
    out->h1 = xy / xx;
    out->h2 = yy / std::conj(xy);
    out->coherence = std::clamp(cross / (xx * yy), 0.0, 1.0);
    return true;
}
