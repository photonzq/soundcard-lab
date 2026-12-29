// Frequency-response methods on recorded stimulus and response (the noise-correlation method is xspectrum.h).
//
// Swept sine: the impulse response is the response divided by the stimulus in the frequency domain, regularised
// outside the swept band,
//
//   H(f) = Y(f) X*(f) / (|X(f)|^2 + eps(f)),   eps = 1e-8 max|X|^2 inside [f_lo, f_hi], max|X|^2 outside,
//
// computed with an FFT of n_fft >= 2 n frames, so that the circular result keeps the causal response at the start and
// the harmonic responses of an exponential sweep, which arrive before it, at the end: the k-th harmonic's response
// lies L ln k seconds before the linear one (Farina; with a synchronized sweep, Novak, also in phase).
//
// The sources of that paragraph:
//   - A. Farina, "Simultaneous Measurement of Impulse Response and Distortion with a Swept-Sine Technique", 108th AES
//     Convention, Paris, 19-22 February 2000, Preprint 5093 (no DOI; http://www.angelofarina.it/Public/Papers/
//     134-AES00.PDF, plan reference [A5]). Section 2, "Theory", printed p. 6: the exponential sweep
//     x(t) = sin[K (e^(t/L) - 1)] with K = T omega_1 / ln(omega_2 / omega_1) and L = T / ln(omega_2 / omega_1), and the
//     delay of the N-th order's response before the linear one, Delta t = T ln(N) / ln(omega_2 / omega_1) = L ln N
//     (unnumbered equations). Printed p. 5: "the use of the linear deconvolution, instead of the circular one, pushes
//     all the distortion artefacts well in advance than the linear response", which is why the transform is at least
//     twice the record (zero padding makes the circular division act as a linear one, and the harmonics' responses,
//     at negative times, wrap to the end of the buffer instead of onto the causal part).
//   - A. Novak, P. Lotton, L. Simon, "Synchronized Swept-Sine: Theory, Application, and Implementation", J. Audio
//     Eng. Soc. 63(10), 786-798 (2015), https://doi.org/10.17743/jaes.2015.0071; equation and page numbers here are
//     those of the authors' manuscript, HAL hal-02504321 (plan reference [A6]). Section 3.2, Eqs. (18), (19) and
//     (22), p. 5/21: the condition sin[n phi(t)] = sin[phi(t + Delta t_n)] and its exponential solution, whose
//     Delta t_n = ln(n) / alpha; Section 3.4, Eqs. (30) to (33), pp. 6-7/21: x(t) = sin[2 pi f1 L exp(t / L)] with
//     L = 1 / alpha = k / f1 and k a whole number.
// Why the harmonics come out in phase (plan Section 46, Eqs. 164 and 165): with phi(t) = 2 pi f1 L (e^(t/L) - 1),
// phi(t + L ln k) = 2 pi f1 L (k e^(t/L) - 1) = k phi(t) + 2 pi f1 L (k - 1), which is k phi(t) plus a whole number
// of turns exactly when f1 L is a whole number, as the synchronised sweep (gen_sweep_frames) makes it.
//
// Stepped sine: the response at one frequency is the ratio of the response's and the stimulus's demodulated
// components over the step's measuring window (demod.h), and the harmonic k is demodulated at k f against the
// stimulus's phase times k.
#pragma once

#include <cmath>
#include <complex>
#include <cstdint>

// Impulse response of `y` against `x` (n frames each, aligned): n_fft real values (a power of two >= 2 n) into ir.
// Returns false for invalid settings, an invalid or silent reference, or insufficient memory.
bool fra_sweep_deconvolve(const float* x, const float* y, uint32_t n, double fs, double f_lo, double f_hi,
                          uint32_t n_fft, double* ir, bool (*cancel)(void*) = nullptr, void* context = nullptr);

// Periodic excitation (periodic noise or an MLS, period n frames): the impulse response from one period of the
// stimulus x and one period of the response y, each the mean of the periods recorded in steady state, by the same
// regularised division as fra_sweep_deconvolve but on the period's own n bins (any n, odd included), so that the
// result is the circular impulse response: ir[j], j = 0 .. n - 1, the response j frames (modulo n) after the stimulus.
// A response longer than the period folds onto its start (time aliasing). Returns false for invalid settings, an
// invalid or silent reference, or insufficient memory.
bool fra_periodic_deconvolve(const double* x, const double* y, uint32_t n, double fs, double f_lo, double f_hi,
                             double* ir, bool (*cancel)(void*) = nullptr, void* context = nullptr);

// The unity path's impulse of the same regularised division (fra_impulse_review.md, finding 1, option D): the inverse
// transform of B = |X|^2 / (|X|^2 + eps), X the reference's spectrum and eps as above, which is the impulse response
// the division gives for y = x: real, even, largest at lag 0. A gate cuts it as it cuts the impulse, which gives the
// gate's own error on a unity path. fra_sweep_unity: x as for fra_sweep_deconvolve, n_fft values into b;
// fra_periodic_unity: one period of n frames as for fra_periodic_deconvolve, n values into b. False as those.
bool fra_sweep_unity(const float* x, uint32_t n, double fs, double f_lo, double f_hi, uint32_t n_fft, double* b,
                     bool (*cancel)(void*) = nullptr, void* context = nullptr);
bool fra_periodic_unity(const double* x, uint32_t n, double fs, double f_lo, double f_hi, double* b,
                        bool (*cancel)(void*) = nullptr, void* context = nullptr);

// The time, in seconds before the linear response, at which harmonic k's response lies, for an exponential sweep of
// rate constant L (gen_sweep_frames).
// Delta t_k = L ln k: Farina 2000, Section 2, printed p. 6, Delta t = T ln(N) / ln(omega_2 / omega_1) with
// L = T / ln(omega_2 / omega_1); Novak et al. 2015, Eq. (22), Delta t_n = ln(n) / alpha with alpha = 1 / L (Eq. 33).
// Both are cited in full in this header's opening comment.
inline double fra_harmonic_delay(double L, uint32_t k) { return L * std::log(static_cast<double>(k)); }

// Frequency response from part of an impulse response: the frames centre - pre .. centre + post - 1 of the circular
// response `ir` (n_fft values), with half-Hann tapers of `taper` frames at both ends, zero-padded to `n_out` frames
// (a power of two), transformed; out receives n_out / 2 + 1 complex values (re, im) with the delay of `centre` frames
// removed, so a pure delay of centre frames gives H = 1.
// The gate with its two half-Hann tapers is a Tukey ("tapered cosine") window; its open-source counterpart is SciPy's
// scipy.signal.windows.tukey (scipy/signal/windows/_windows.py at tag v1.18.1, lines 880-964; BSD-3-Clause), whose
// taper is 0.5 (1 + cos(pi (-1 + 2 n / (alpha (M - 1))))). The two differ in the sampling of the taper: SciPy's
// starts at exactly 0, the code's samples the half-Hann at half-integer points (fra.cpp shows why).
bool fra_ir_to_response(const double* ir, uint32_t n_fft, int64_t centre, uint32_t pre, uint32_t post,
                        uint32_t taper, uint32_t n_out, double* out);

// Stepped sine at one frequency: the complex ratio H = Y / X of the response y and the stimulus x over the frames
// [win_start, win_start + win_len) of the block that starts at index `first`, both demodulated against the reference
// phase (index0, phase0, step) with a Hann window, and the levels of harmonics 2 .. n_harm (at most 10, and only those
// below 0.49 fs) of y relative to its fundamental, read by the engine's harmonic demodulator (harmonics.h) over the
// same frames with the same reference and window. x may be null: the stimulus is then taken as amplitude
// ref_amplitude with the reference's phase.
struct SteppedPoint {
    double h_re, h_im;     // Y / X
    double y_amplitude;    // fundamental of the response, FS
    uint32_t harmonics;    // the harmonics read, K (1: none beyond the fundamental)
    // 9 entries: harmonics 2 to kHarmonicsMax = 10 (harmonics.h), that is kHarmonicsMax - 1.
    double harmonic[9];    // harmonic[k - 2]: amplitude of harmonic k over the fundamental, for k = 2 .. K; 0 above
    double thd;            // sqrt(sum of the harmonics' squares) over the fundamental (harmonics.h)
};
bool fra_stepped_point(const float* x, uint32_t x_stride, const float* y, uint32_t y_stride, uint64_t first,
                       uint64_t n, uint64_t ref_index0, uint64_t ref_phase0, uint64_t ref_step, double ref_amplitude,
                       uint64_t win_start, uint64_t win_len, uint32_t n_harm, SteppedPoint* out);

// The signal-to-noise ratio of a stepped-sine point (plan Section 45.2, Eqs. 156 and 157): the measuring window
// [win_start, win_start + win_len) is cut into M equal segments, M = min(16, max(4, floor(c / 4))) with c the cycles of
// the test frequency in the window, and each is fitted as fra_stepped_point fits the whole window, giving H_m = Y_m / X_m
// (x null: X_m is ref_amplitude at the reference's phase). Returns (M - 2) / (M - 1) |mean H_m|^2 / v - 1, with v the
// variance of the mean estimated from the scatter of the H_m, which estimates |H|^2 / E|dH|^2 of the whole window's fit
// without bias; NaN where a segment's fit fails or the window holds fewer than 4 frames per segment. *segments
// receives M (may be null).
double fra_stepped_snr(const float* x, uint32_t x_stride, const float* y, uint32_t y_stride, uint64_t first,
                       uint64_t n, uint64_t ref_index0, uint64_t ref_phase0, uint64_t ref_step, double ref_amplitude,
                       uint64_t win_start, uint64_t win_len, uint32_t* segments);

// The noise impulse of a periodic run (plan Section 45.3, Eqs. 159 and 160): xm and ym the means of the periods (as
// given to fra_periodic_deconvolve), dx and dy their alternating sums (dx null: a reference without noise, taken from
// the output). Over the N bins, H = Ym conj(Xm) / (|Xm|^2 + eps) as in fra_periodic_deconvolve, and the noise
// dH = (Dy - H Dx) conj(Xm) / (|Xm|^2 + eps), whose inverse transform goes to noise_ir (n values). False as
// fra_periodic_deconvolve.
bool fra_periodic_noise(const double* xm, const double* ym, const double* dx, const double* dy, uint32_t n, double fs,
                        double f_lo, double f_hi, double* noise_ir, bool (*cancel)(void*) = nullptr,
                        void* context = nullptr);

struct SteppedPair {
    std::complex<double> h1, h2;
    double coherence;
};

// Four nonoverlapping time windows at the step frequency. X is the recorded reference and Y the response.
// With X_m and Y_m the complex amplitudes of segment m (each a Hann-weighted fit at the step's frequency, demod.h),
// the averaged auto- and cross-spectra at that one frequency are G_xx = sum |X_m|^2, G_yy = sum |Y_m|^2 and
// G_xy = sum conj(X_m) Y_m, and
//   H1 = G_xy / G_xx,   H2 = G_yy / conj(G_xy) = G_yy / G_yx,   coherence = |G_xy|^2 / (G_xx G_yy) = |H1 / H2|.
// H1 minimises sum_m |Y_m - H X_m|^2 (setting the derivative with respect to conj(H) to zero,
// sum_m conj(X_m) (Y_m - H X_m) = 0), the fit for noise on the response; H2 is 1 / G for the G that minimises
// sum_m |X_m - G Y_m|^2, G = conj(G_xy) / G_yy, the fit for noise on the reference. Open-source
// counterparts: sdypy-FRF (the code that pyFRF re-exports), sdypy/FRF/frf.py at tag v1.6.0, get_H1 (lines 924-946,
// single input H1 = S_FX / S_FF at line 940), get_H2 (lines 949-971, H2 = S_XX / S_XF at line 966) and
// get_coherence (lines 1053-1069, |H1 / H2| for a single input), MIT licence, where F is the excitation (here X) and
// X the response (here Y); and SciPy's scipy.signal.coherence, scipy/signal/_spectral_py.py at tag v1.18.1, lines
// 1924-2043, Cxy = |Pxy|^2 / Pxx / Pyy (line 2041), BSD-3-Clause. With four segments the coherence is coarse and
// biased upwards: two unrelated signals give about 1/4 on average (plan Section 45, opening paragraph).
bool fra_stepped_pair(const float* x, const float* y, uint32_t stride, uint64_t frames, uint64_t step,
                      SteppedPair* out);

// H_r of a stepped-sine point with a reference input (framework_plan.md, Sections 175.3 and 175.7, Figure 502): the
// reference's and the response's fundamentals from one fit over the whole window, frames 0 .. n - 1, of both inputs,
// and their ratio H_r = Y_1 / X_1. The fit is the model the response's distortion is read with (fra_stepped_point):
// the engine's harmonic demodulator (harmonics.h), a weighted least-squares fit of a constant and harmonics 1 to
// kHarmonicsMax of the step's frequency (those below 0.49 fs), all at once, with the Hann window, against the phase
// reference {index0 0, phase0 0, step} that fra_stepped_point and fra_stepped_pair use. One model on both inputs keeps
// a harmonic or an offset of either out of its fundamental alike, and a phase common to both inputs (a turn of the
// stimulus against the reference) cancels in the ratio. frames: interleaved, `stride` channels per frame; x_channel the
// reference input, y_channel the response, both below 32 and below stride. With A_k e^(i theta_k) each input's k-th
// harmonic as harmonics.h writes it, a_k sin(k phi + theta_k), H_r = (a_1y / a_1x) e^(i (theta_1y - theta_1x)).
// False where the fit cannot be made (a frequency not below 0.49 fs, fewer than two periods in the window, a basis
// that cannot be resolved), or the reference's fundamental is not above 1e-6 FS or the response's not above 0.
bool fra_stepped_ratio(const float* frames, uint32_t stride, uint32_t x_channel, uint32_t y_channel, uint64_t n,
                       uint64_t step, std::complex<double>* hr);
