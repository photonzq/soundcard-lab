// The engine's harmonic demodulator (notes/framework/interfaces.md, Sections 26.1 and 26.6; framework_plan.md, Section
// 35): a range of frames of one or more input channels read coherently at k f, k = 1 to K (K <= 10, and only
// harmonics below 0.49 fs), giving each harmonic's peak amplitude a_k (FS) and phase theta_k (rad), and
// THD = sqrt(a_2^2 + ... + a_K^2) / a_1. The stepped sine of the frequency response (fra.cpp), command 97 (the sweeper's
// harmonics, harmonics_command.h) and the meters' harmonic readings (meters.cpp) all use it, so that the harmonics are
// computed in one place.
//
// The reference phase is a DemodRef (demod.h): phi(n) = 2 pi (phase0 + (n - index0) step) / 2^64 + extra_rad, with
// f = step fs / 2^64. Harmonic k is read against k phi(n), so that the range holds a_k sin(k phi(n) + theta_k), the
// generator's tones being sines of their phase. A reference "none" is phi = 0 at the range's first frame.
//
// The method is a weighted least-squares fit of the frames to a constant and the cosines and sines of k phi(n),
// k = 1 to K, all at once: x(n) ~ d + sum_k (C_k cos k phi(n) + S_k sin k phi(n)), so a_k = hypot(C_k, S_k) and
// theta_k = atan2(C_k, S_k), as demod_result fits one frequency. Two windows (the weights):
//   - whole periods (the default): weight 1 over the largest whole number m of periods of f that the range holds,
//     round(m fs / f) frames from the range's start. Where fs / f is a whole number, the basis is orthogonal over those
//     frames and the fit is exactly the plain mean of 2 x(n) exp(-i k phi(n)), with a noise bandwidth of 1 bin of the
//     frames used (plan, Eq. 113). Where it is not, the frame count rounds by up to half a frame; a plain mean would then
//     leak about a_1 / (2 frames) of the fundamental (and of the constant) onto each harmonic, and the joint fit removes
//     that leakage, at the same noise bandwidth to within the rounding.
//   - Hann: weights 0.5 - 0.5 cos(2 pi i / n) over the whole range of n frames, a noise bandwidth of 1.5 bins, as the
//     stepped sine has always used (demod.h).
// Fitting the constant with the harmonics keeps a DC offset of the input off the harmonics in both windows.
//
// Arithmetic: everything in double; the basis at each frame from one cosine and sine of phi and the angle-addition
// recurrence for k phi; the fit's normal equations (2K + 1 unknowns) by a Cholesky factorisation, which also tells a
// basis that cannot be resolved. The weighted sums of the basis (the Gram matrix) do not depend on the data, so several
// channels share them (harmonics_measure) and a stream can add them frame by frame (HarmonicsFit, as the meters do).
#pragma once

#include <cstdint>

#include "demod.h"

constexpr uint32_t kHarmonicsMax = 10;                       // harmonics 1 to 10
constexpr uint32_t kHarmonicsBasis = 2 * kHarmonicsMax + 1;  // the constant, then cos and sin of each harmonic
constexpr double kHarmonicsLimit = 0.49;                     // only harmonics below 0.49 fs

enum HarmonicsWindow : uint32_t { HARM_PERIODS = 0, HARM_HANN = 1 };

struct HarmonicsResult {
    uint32_t harmonics;               // K: harmonics measured, 1 to 10
    uint64_t frames;                  // frames used, from the range's first frame
    uint64_t periods;                 // whole periods of f in them; 0 for Hann
    double amplitude[kHarmonicsMax];  // a_k at [k - 1], FS peak; 0 above K
    double phase[kHarmonicsMax];      // theta_k at [k - 1], rad, in (-pi, pi]; 0 above K
    double thd;                       // sqrt(a_2^2 + ... + a_K^2) / a_1; 0 when K is 1 or a_1 is 0
    double dc;                        // the constant fitted with them (FS)
};

// The plan for a range of n frames at f = step fs / 2^64 (step < 2^63): the harmonics measured, K = the largest k <= k_max
// (at most 10, 0 meaning 10) with k f < 0.49 fs, and the frames and whole periods the window uses. Returns null, or
// why the range cannot be read: f not above 0 or not below 0.49 fs, or fewer than two periods of f in the range.
const char* harmonics_plan(uint64_t step, uint64_t n, uint32_t k_max, HarmonicsWindow window, uint32_t* harmonics,
                           uint64_t* frames, uint64_t* periods);

// The weight of frame i (0 to frames - 1) of a window of `frames` frames: 1 for whole periods, Hann otherwise.
double harmonics_weight(HarmonicsWindow window, uint64_t i, uint64_t frames);

// The basis at frame n: b[0] = 1, b[2k - 1] = cos(k phi(n)), b[2k] = sin(k phi(n)) for k = 1 to `harmonics`.
void harmonics_basis(const DemodRef* ref, uint32_t harmonics, uint64_t n, double* b);

// The fit's weighted sums of the basis, built frame by frame, then factorised once and used for every channel. A frame
// adds w cos(j phi) for j = 0 to 2K and w sin(j phi) for j = 1 to 2K, 4K + 1 sums, from which the factorisation
// forms the Gram matrix sum w b b^T by the product-to-sum identities, instead of adding its (2K + 1)(2K + 2) / 2
// products, 231 for K = 10, at every frame (performance_review.md, C11; framework_plan.md, Section 137).
struct HarmonicsFit {
    uint32_t harmonics;  // K
    uint32_t basis;      // 2K + 1
    bool factored;
    double sum_cos[2 * kHarmonicsMax + 1];           // sum of w cos(j phi), j = 0 to 2K
    double sum_sin[2 * kHarmonicsMax + 1];           // sum of w sin(j phi), j = 1 to 2K ([0] stays 0)
    double gram[kHarmonicsBasis * kHarmonicsBasis];  // the Gram matrix's lower triangle row by row (stride 21), then
                                                     // its Cholesky factor
    double diag[kHarmonicsBasis];                    // its diagonal before the factorisation
};
void harmonics_fit_start(HarmonicsFit* f, uint32_t harmonics);
void harmonics_fit_frame(HarmonicsFit* f, const double* b, double w);
// A channel's sums: s += w x b, over the same frames and weights as the fit's.
inline void harmonics_project(uint32_t basis, const double* b, double wx, double* s) {
    for (uint32_t i = 0; i < basis; ++i) s[i] += wx * b[i];
}
// Factorise the sums (Cholesky); false if the basis cannot be resolved over the frames given.
bool harmonics_fit_factor(HarmonicsFit* f);
// Solve for a channel's sums and fill out's amplitudes, phases, THD and constant (not frames and periods).
void harmonics_fit_result(const HarmonicsFit* f, const double* s, HarmonicsResult* out);

// The shared function: frames first .. first + n - 1 of the channels in `mask` (bit c: channel c at x[i * stride + c]
// for frame first + i), read at the reference's frequency up to harmonic k_max (0 meaning 10) with the window given.
// out[c] receives channel c's result for each c in the mask (out has at least the highest such c + 1 entries; the
// others are not touched). Returns null, or why the range cannot be read (as harmonics_plan, or a basis that cannot be
// resolved).
const char* harmonics_measure(const float* x, uint32_t stride, uint32_t mask, uint64_t first, uint64_t n,
                              const DemodRef* ref, uint32_t k_max, HarmonicsWindow window, HarmonicsResult* out);

// A generator tone's reference on the input's frame index: the tone's 64-bit phase phase0 holds at output index index0
// and advances by step per frame, and input frame n_in carries output frame n_in - delta (code 35), as the lock-in
// takes it (lockin.cpp, reference_phase). *change_index receives the input index at which the tone's phase reference
// begins, the input frame of its latest change (index0 + floor(delta)); before it the reference does not hold.
DemodRef harmonics_tone_reference(uint64_t index0, uint64_t phase0, uint64_t step, double delta, uint64_t* change_index);
