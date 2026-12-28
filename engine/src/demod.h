// Single-frequency demodulation against an exact reference phase (framework plan, Sections 17 and 18): the
// correlation at the heart of a lock-in and of a stepped-sine frequency response.
//
// The reference phase of frame n is phi(n) = 2 pi (phase0 + (n - index0) step) / 2^64 + extra_rad, the 64-bit
// oscillator of nco.h, so it is exact at any index. For a reference taken from the output index (Eq. 15 of the plan),
// index0 is the input index at which the output frame of phase0 arrives (the output index plus the offset Delta) and
// extra_rad holds the fraction of a frame in Delta. For a reference recorded on a second input, both inputs are
// demodulated against the same phi and divided, so phi need not be exact.
//
// The fit is the known-frequency least-squares sine fit of IEEE Std 1241-2010, "IEEE Standard for Terminology and
// Test Methods for Analog-to-Digital Converters", Annex B.1, https://doi.org/10.1109/IEEESTD.2011.5692956: Eq. (B.1)
// on p. 108 minimises sum_n (x[n] - A0 cos(2 pi f0 t_n) - B0 sin(2 pi f0 t_n) - C0)^2, and Eq. (B.6) on p. 109 is its
// solution by the normal equations, s0 = (D0^T D0)^(-1) D0^T x, with the columns cos, sin and 1 in D0 (Eq. (B.2)).
// Here the phase 2 pi f0 t_n is phi(n) above, and two things differ. Each squared difference is weighted by the Hann
// window w[n] (its periodic form, demod.cpp), so that the normal equations become D^T W D s = D^T W x with
// W = diag(w): the weighted Gram matrix D^T W D is (cc, cs; cs, ss) of struct Demod and D^T W x is (sum_c, sum_s),
// and other tones of the input leak into the fit only through the Hann window's low side lobes, not through the
// rectangular window's that the unweighted sums of Eq. (B.1) imply. And there is no constant term C0: a constant d
// in x adds d sum w cos(phi) and d sum w sin(phi) to the right-hand side, sums that the window keeps small once it
// spans a few periods of the reference. demod_result solves the 2 x 2 system by Cramer's rule, refusing a nearly
// singular one (demod.cpp).
#pragma once

#include <cstdint>

struct DemodRef {
    uint64_t index0;   // the input frame at which the reference has the phase phase0
    uint64_t phase0;   // the reference's 64-bit phase there (2^64 = one cycle, nco.h)
    uint64_t step;     // its advance per frame, f / fs x 2^64 (nco_step, nco.h)
    double extra_rad;  // a phase in radians added at every frame (for an output reference, Delta's fraction of a frame)
};

struct Demod {
    double sum_c;  // sum of w x cos(phi)
    double sum_s;  // sum of w x sin(phi)
    double sum_w;
    double cc, ss, cs;  // weighted Gram matrix of the cosine and sine basis
    uint64_t frames;  // the frames summed, those inside the window
};

void demod_reset(Demod* d);

// Add the samples x[k * stride] of frames first .. first + n - 1, weighted by a Hann window over the frames
// [win_start, win_start + win_len); frames outside the window are ignored.
void demod_add(Demod* d, const float* x, uint32_t stride, uint64_t first, uint64_t n, const DemodRef* ref,
               uint64_t win_start, uint64_t win_len);

// The amplitude A and phase theta of the weighted fit to A sin(phi + theta), both zero for an unresolved basis.
// A is the peak amplitude, not the rms value, and theta the phase against sin(phi): with the fit's
// C cos(phi) + S sin(phi), A = hypot(C, S) and theta = atan2(C, S) (demod.cpp; IEEE 1241-2010, Eq. (B.9), p. 109, gives
// the same amplitude for its cosine form).
void demod_result(const Demod* d, double* amplitude, double* phase_rad);
