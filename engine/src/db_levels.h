// Levels in dB of many powers at once, for the engine's published spectrum (live.cpp, publish_spectrum) and the
// gateway's spectrogram rows (gateway/src/processing.cpp, spectrogram_feed): out[i] = 10 log10(scale p[i]) as a 32-bit
// float, and -300 dB where scale p[i] is not above 1e-30 or is NaN, the floor of the frames (interfaces.md, Section 10,
// "Values"). The floor is applied in db_levels.cpp, built as the rest of the program is; the logarithm then runs in
// db_levels_log.cpp, which GCC and MSVC build with fast-math so that they call their own vector log10, and which holds
// a portable one under clang (notes/framework/performance_review.md, "The dB conversion timed", the user's choice L1).
#pragma once

#include <cstddef>

// q holds n doubles of room for the floored powers and may be p itself, since each power is read before its place
// is written. The powers must be finite: an infinite one would reach fast-math's logarithm, which assumes there is
// none.
void db_levels(const double* p, double scale, size_t n, float* out, double* q);

// The logarithm alone, of powers already floored (finite, at least 1e-30): out[i] = 10 log10(q[i]).
void db_levels_log(const double* q, size_t n, float* out);
