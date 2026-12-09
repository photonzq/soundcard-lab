// Single-frequency demodulation against an exact reference phase (framework plan, Sections 17 and 18): the
// correlation at the heart of a lock-in and of a stepped-sine frequency response.
//
// The reference phase of frame n is phi(n) = 2 pi (phase0 + (n - index0) step) / 2^64 + extra_rad, the 64-bit
// oscillator of nco.h, so it is exact at any index. For a reference taken from the output index (Eq. 15 of the plan),
// index0 is the input index at which the output frame of phase0 arrives (the output index plus the offset Delta) and
// extra_rad holds the fraction of a frame in Delta. For a reference recorded on a second input, both inputs are
// demodulated against the same phi and divided, so phi need not be exact.
#pragma once

#include <cstdint>

struct DemodRef {
    uint64_t index0;
    uint64_t phase0;
    uint64_t step;
    double extra_rad;
};

struct Demod {
    double sum_c;  // sum of w x cos(phi)
    double sum_s;  // sum of w x sin(phi)
    double sum_w;
    double cc, ss, cs;  // weighted Gram matrix of the cosine and sine basis
    uint64_t frames;
};

void demod_reset(Demod* d);

// Add the samples x[k * stride] of frames first .. first + n - 1, weighted by a Hann window over the frames
// [win_start, win_start + win_len); frames outside the window are ignored.
void demod_add(Demod* d, const float* x, uint32_t stride, uint64_t first, uint64_t n, const DemodRef* ref,
               uint64_t win_start, uint64_t win_len);

// The amplitude A and phase theta of the weighted fit to A sin(phi + theta), both zero for an unresolved basis.
void demod_result(const Demod* d, double* amplitude, double* phase_rad);
