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
inline double fra_harmonic_delay(double L, uint32_t k) { return L * std::log(static_cast<double>(k)); }

// Frequency response from part of an impulse response: the frames centre - pre .. centre + post - 1 of the circular
// response `ir` (n_fft values), with half-Hann tapers of `taper` frames at both ends, zero-padded to `n_out` frames
// (a power of two), transformed; out receives n_out / 2 + 1 complex values (re, im) with the delay of `centre` frames
// removed, so a pure delay of centre frames gives H = 1.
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
bool fra_stepped_pair(const float* x, const float* y, uint32_t stride, uint64_t frames, uint64_t step,
                      SteppedPair* out);
