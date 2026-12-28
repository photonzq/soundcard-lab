#include "xcorr.h"

#include <cmath>
#include <vector>

#include "fft.h"
#include "delay_fraction.h"

DelayEstimate estimate_delay(const float* x, uint64_t nx, const float* y, uint64_t ny, int64_t min_lag,
                             int64_t max_lag) {
    return estimate_delay_curve(x, nx, y, ny, min_lag, max_lag, nullptr);
}

DelayEstimate estimate_delay_curve(const float* x, uint64_t nx, const float* y, uint64_t ny, int64_t min_lag,
                                   int64_t max_lag, double* curve) {
    DelayEstimate res = {false, 0.0, 0.0, 0.0};
    if (nx == 0 || ny == 0) return res;
    uint64_t n = 1;
    // The transform's length: the lags run from -(nx - 1) to ny - 1, nx + ny - 1 values, so a circular correlation of
    // that many points or more holds every lag without the positive ones wrapping onto the negative ones; SciPy
    // computes the full linear correlation in the same way at the length s1 + s2 - 1 (SciPy 1.18.1,
    // scipy/signal/_signaltools.py, fftconvolve, line 709, which correlate reaches through convolve with the second
    // input reversed and conjugated, line 257). The power of two at or above nx + ny is one sample longer than needed
    // in the worst case, harmless; the cap 2^30 is a design choice that keeps n within fft_real_create's uint32_t and
    // the six float vectors below within 24 GiB.
    while (n < nx + ny) n <<= 1;  // no circular wrap between positive and negative lags
    if (n > (uint64_t{1} << 30)) return res;
    FftReal* f = fft_real_create(static_cast<uint32_t>(n));
    if (!f) return res;
    std::vector<float> xp(n, 0.0f), yp(n, 0.0f), xs(n + 2), ys(n + 2), work(n), r(n);
    double ex = 0.0;
    for (uint64_t i = 0; i < nx; ++i) {
        xp[i] = x[i];
        ex += double{x[i]} * x[i];
    }
    for (uint64_t i = 0; i < ny; ++i) {
        yp[i] = y[i];
    }
    fft_real_forward(f, xp.data(), xs.data(), work.data());
    fft_real_forward(f, yp.data(), ys.data(), work.data());
    // R_k = conj(X_k) Y_k, whose inverse (with its 1/n) is the plain sum r[l] = sum_m x[m] y[m + l] (negative l at
    // n + l).
    // This is the correlation theorem: the DFT of the circular cross-correlation sum_n conj(x(n)) y(n + l) is
    // conj(X(k)) Y(k) (J. O. Smith III, "Mathematics of the Discrete Fourier Transform (DFT), with Audio Applications",
    // 2nd ed., W3K Publishing, 2007, ISBN 978-0-9745607-4-8, section "Cross-Correlation",
    // https://ccrma.stanford.edu/~jos/mdft/Cross_Correlation.html, which defines the sample cross-correlation with
    // the factor 1/N and its DFT as conj(X) Y / N). With the zero padding above the circular sum equals the linear
    // one, and fft_real_inverse's own 1/n cancels the n that the unnormalised forward transforms bring, leaving the
    // plain sum. A positive lag l means y lags x by l samples.
    for (uint64_t k = 0; k <= n / 2; ++k) {
        float xr = xs[2 * k], xi = xs[2 * k + 1], yr = ys[2 * k], yi = ys[2 * k + 1];
        xs[2 * k] = xr * yr + xi * yi;
        xs[2 * k + 1] = xr * yi - xi * yr;
    }
    fft_real_inverse(f, xs.data(), r.data());
    fft_real_destroy(f);
    auto at = [&](int64_t l) -> double { return l >= 0 ? r[static_cast<size_t>(l)] : r[static_cast<size_t>(n + l)]; };
    int64_t lo = min_lag > -static_cast<int64_t>(nx - 1) ? min_lag : -static_cast<int64_t>(nx - 1);
    int64_t hi = max_lag < static_cast<int64_t>(ny - 1) ? max_lag : static_cast<int64_t>(ny - 1);
    // The curve over sqrt(sum x^2 sum y^2), which bounds every lag's sum by the Cauchy-Schwarz inequality, so that it
    // lies between -1 and 1.
    if (curve != nullptr) {
        double ey = 0.0;
        for (uint64_t i = 0; i < ny; ++i) ey += double{y[i]} * y[i];
        double norm = (ex > 0 && ey > 0) ? 1.0 / std::sqrt(ex * ey) : 0.0;
        for (int64_t l = min_lag; l <= max_lag; ++l)
            curve[l - min_lag] = (l >= lo && l <= hi) ? at(l) * norm : 0.0;
    }
    if (lo > hi) return res;
    int64_t best = lo;
    for (int64_t l = lo; l <= hi; ++l)
        if (std::fabs(at(l)) > std::fabs(at(best))) best = l;
    double frac = 0.0;
    if (best > lo && best < hi) {  // parabola through the peak and its neighbours, on the signed correlation
        double sgn = at(best) < 0 ? -1.0 : 1.0;
        double a = sgn * at(best - 1), b = sgn * at(best), c = sgn * at(best + 1);
        // For the quadratic through (-1, a), (0, b), (1, c), the linear coefficient is (c-a)/2
        // and twice the quadratic coefficient is a-2b+c. Setting the derivative to zero gives frac.
        // This is the three-point parabolic interpolation of a sampled peak: with alpha = y(-1), beta = y(0) and
        // gamma = y(1), the vertex lies at p = (1/2) (alpha - gamma) / (alpha - 2 beta + gamma), in [-1/2, 1/2] when
        // beta is the largest of the three (J. O. Smith III, "Spectral Audio Signal Processing", W3K Publishing, 2011,
        // ISBN 978-0-9745607-3-1, section "Quadratic Interpolation of Spectral Peaks",
        // https://ccrma.stanford.edu/~jos/sasp/Quadratic_Interpolation_Spectral_Peaks.html; here a = alpha, b = beta,
        // c = gamma). Smith fits a spectral magnitude; here the samples are the correlation's, multiplied by the sign
        // of its peak so that an inverted copy is found as well, and only a downward parabola (den < 0) is used.
        double den = a - 2.0 * b + c;
        if (den < 0.0) frac = 0.5 * (a - c) / den;
    }
    res.ok = true;
    res.lag = static_cast<double>(best) + frac;
    res.peak = at(best);
    // Quality against the part of y that lines up with x at this lag, so that a scaled, delayed copy gives 1.
    // (|sum_m x[m] y[m + l]| <= sqrt(sum_m x[m]^2 sum_m y[m + l]^2) over the same m, with equality exactly when that
    // part of y is a multiple of x, by the Cauchy-Schwarz inequality.)
    double ey_lag = 0.0;
    for (uint64_t m = 0; m < nx; ++m) {
        int64_t j = static_cast<int64_t>(m) + best;
        if (j >= 0 && j < static_cast<int64_t>(ny)) ey_lag += double{y[j]} * y[j];
    }
    res.quality = (ex > 0 && ey_lag > 0) ? std::fabs(res.peak) / std::sqrt(ex * ey_lag) : 0.0;
    return res;
}

DelayEstimate estimate_pilot_delay(const float* pilot, uint32_t frames, const float* capture, uint64_t length) {
    if (!frames || length < frames) return {};
    const auto search = static_cast<int64_t>(length - frames);
    auto delay = estimate_delay(pilot, frames, capture, length, 0, search);
    if (!delay.ok || !(delay.quality > 0)) return delay;
    const auto peak = std::llround(delay.lag);
    if (peak <= 0 || peak >= search) return delay;

    // The search recording can include later sine steps. Only the aligned pilot
    // shares its spectrum with the reference. Cropping removes the integer lag.
    // The fraction of a frame left over is then read from the phase slope of the cross-spectrum conj(P_k) C_k of the
    // pilot and the capture cut at the rounded peak: by the shift theorem a residual delay frac gives the phase
    // -2 pi k frac / frames at bin k. delta_phase_slope_fraction (delay_fraction.h) fits that slope through the
    // origin; the lag argument is 0 because the integer lag is already cut away, and 0.1 is its threshold `rel`, the
    // bins whose magnitude is at least 10 % of the largest (delay_fraction.h, after plan Section 24.6). The last
    // argument removes a polarity inversion that the correlation peak's sign shows. When the fit is refused (too
    // few bins, or a fraction beyond half a frame), the parabolic fraction from estimate_delay stands.
    const size_t bins = frames / 2 + 1;
    std::vector<float> x(2 * bins), y(2 * bins), work(frames);
    FftReal* plan = fft_real_create(frames);
    if (!plan) return delay;
    const bool ok = fft_real_forward(plan, pilot, x.data(), work.data()) == 0 &&
                    fft_real_forward(plan, capture + peak, y.data(), work.data()) == 0;
    fft_real_destroy(plan);
    if (!ok) return delay;
    std::vector<std::complex<double>> cross(bins);
    for (size_t k = 0; k < bins; ++k)
        cross[k] = std::complex<double>(x[2 * k], -x[2 * k + 1]) * std::complex<double>(y[2 * k], y[2 * k + 1]);
    double frac = 0;
    if (delta_phase_slope_fraction(cross, 0, frames, 0.1, &frac, delay.peak < 0))
        delay.lag = static_cast<double>(peak) + frac;
    return delay;
}
