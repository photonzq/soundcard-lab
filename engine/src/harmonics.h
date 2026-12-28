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
//
// The fit's source: the known-frequency ("three-parameter") sine-wave fit of IEEE Std 1241-2010, "IEEE Standard for
// Terminology and Test Methods for Analog-to-Digital Converters", https://doi.org/10.1109/IEEESTD.2011.5692956:
// Clause 5.2, Eq. (16), p. 28, fits x[n] = A0 cos(2 pi f0 t_n) + B0 sin(2 pi f0 t_n) + C0 with f0 known, and
// Annex B.1, Eqs. (B.1) to (B.6), pp. 108-109, solves it as linear least squares, s0 = (D0^T D0)^-1 D0^T x, with the
// columns of D0 the cosine, the sine and 1. The code is that fit with 2K + 1 columns (the constant, then cos k phi and
// sin k phi for every harmonic) and a weight w(n) on each frame: it minimises sum_n w(n) (x(n) - b(n)^T c)^2, whose
// normal equations are (sum_n w b b^T) c = sum_n w x b, the Gram matrix of HarmonicsFit times the coefficients equal to
// the projections of harmonics_project. Symbols: the standard's A0, B0, C0 are C_1, S_1, d here; its amplitude
// sqrt(A0^2 + B0^2) is a_1; its phase is that of a cosine, A cos(2 pi f0 t + phi) (Eq. 17), while theta_k here is
// that of a sine, a sin(k phi + theta), so theta = phi + pi/2. The standard's Clause 5.3, p. 29, adds that with an
// exact whole number of cycles in the record "a DFT will give the same results as a three-parameter sine-wave fit",
// which is the whole-periods case below.
//   - whole periods (the default): weight 1 over the largest whole number m of periods of f that the range holds,
//     round(m fs / f) frames from the range's start. Where fs / f is a whole number, the basis is orthogonal over those
//     frames and the fit is exactly the plain mean of 2 x(n) exp(-i k phi(n)), with a noise bandwidth of 1 bin of the
//     frames used (plan, Eq. 113). Where it is not, the frame count rounds by up to half a frame; a plain mean would then
//     leak about a_1 / (2 frames) of the fundamental (and of the constant) onto each harmonic, and the joint fit removes
//     that leakage, at the same noise bandwidth to within the rounding.
//     (Why: a sum of exp(i m phi(n)), m != 0, over whole periods is 0; over a count that misses a whole number of
//     periods by up to half a frame, about half a term of each of the sine's two exponentials is left over, so the
//     mean (2 / N) sum leaks a fraction of order 1 / N, N the frames used, of a_1 onto harmonic k.)
//   - Hann: weights 0.5 - 0.5 cos(2 pi i / n) over the whole range of n frames, a noise bandwidth of 1.5 bins, as the
//     stepped sine has always used (demod.h).
// Fitting the constant with the harmonics keeps a DC offset of the input off the harmonics in both windows.
//
// The windows' sources: G. Heinzel, A. Ruediger, R. Schilling, "Spectrum and spectral density estimation by the
// Discrete Fourier transform (DFT), including a comprehensive list of window functions and some new flat-top
// windows", Max-Planck-Institut fuer Gravitationsphysik (Albert-Einstein-Institut), Hannover, 15 February 2002 (a
// report without a DOI; handle https://hdl.handle.net/11858/00-001M-0000-0013-557A-5; plan reference [A4]). Its
// Eq. (17), p. 12, defines the Hann ("Hanning") window as w_j = (1 - cos(2 pi j / N)) / 2 for j = 0 .. N - 1, the
// periodic form used here (w_0 = 0, w_N would be 0 again, and w_(N-1) != w_0); Eq. (21), p. 14, defines the normalised
// equivalent noise bandwidth NENBW = N S2 / S1^2 in bins, with S1 = sum w_j and S2 = sum w_j^2 (Eqs. 19, 20); Section
// C.1, Eqs. (55) and (56), p. 30, gives 1.0000 bin for the rectangular window (the whole-periods weights of 1), and
// Section C.4, Eqs. (69) to (71), p. 31, gives 1.5000 bins for the Hann window. The check of Eq. (21) for Hann:
// S1 = N/2 and S2 = 3N/8, so N (3N/8) / (N/2)^2 = 3/2.
//
// Arithmetic: everything in double; the basis at each frame from one cosine and sine of phi and the angle-addition
// recurrence for k phi; the fit's normal equations (2K + 1 unknowns) by a Cholesky factorisation, which also tells a
// basis that cannot be resolved. The weighted sums of the basis (the Gram matrix) do not depend on the data, so several
// channels share them (harmonics_measure) and a stream can add them frame by frame (HarmonicsFit, as the meters do).
// The angle-addition formulas are NIST DLMF Eqs. 4.21.2 and 4.21.3 (https://dlmf.nist.gov/4.21); the Cholesky
// factorisation follows the lower-triangular, column-by-column order of Reference-LAPACK's unblocked DPOTF2
// (SRC/dpotf2.f at tag v3.12.0, lines 191-216, the UPLO = 'L' branch; modified BSD licence), harmonics.cpp gives the
// mapping. IEEE Std 1241-2010's Annex B.1 (p. 109) notes that a QR decomposition is numerically more stable than the
// normal equations; with at most 21 well-separated sinusoids over at least two periods the Gram matrix is well
// conditioned, and harmonics_fit_factor refuses one that is not (its pivot test).
#pragma once

#include <cstdint>

#include "demod.h"

// Ten harmonics: IEEE Std 1241-2010 (https://doi.org/10.1109/IEEESTD.2011.5692956), Clause 8.8.1, p. 52, composes
// THD "unless otherwise specified" of "the lowest nine harmonics, second through tenth inclusive"; plan Table 35's
// row "Harmonics counted" lists it, and interfaces.md, Section 26.1, takes harmonics 1 to 10 for the shared
// demodulator. The limit 0.49 fs: at exactly k f = fs / 2, cos(k phi(n)) and sin(k phi(n)) are both multiples of
// (-1)^n, so their two columns are collinear and the fit cannot separate them; just below fs / 2 they are nearly
// collinear, and the Gram matrix grows ill-conditioned as k f approaches fs / 2. The margin of 0.01 fs below fs / 2
// is the plan's design choice (Section 35.1 already counted the stepped sine's harmonics "below 0.49 fs").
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
// The counts: the lower triangle of a (2K + 1)-square symmetric matrix holds (2K + 1)(2K + 2) / 2 entries,
// 21 * 22 / 2 = 231 for K = 10, against 4K + 1 = 41 sums; the products of two basis functions of orders m and n
// <= K only ever need the orders |m - n| and m + n <= 2K, hence the sums up to 2K (plan Section 137.3, Eq. 520).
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
// The phase is a 64-bit accumulator in units of 2^-64 turn, so a step s is the frequency s fs / 2^64 and the
// arithmetic wraps modulo one turn exactly (interfaces.md, Section 26.2, gives the formula
// P(n) = P0 + s (n - floor(Delta) - n0) - round(s frac(Delta))).
DemodRef harmonics_tone_reference(uint64_t index0, uint64_t phase0, uint64_t step, double delta, uint64_t* change_index);
