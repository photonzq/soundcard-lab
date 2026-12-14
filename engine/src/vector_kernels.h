// Loops of the engine written with the processor's vector instructions, for the computers it runs on: SSE2, which every
// x86-64 processor has; AVX, chosen at run time where the processor and the system have it; NEON, which every 64-bit
// ARM processor has (a Raspberry Pi, a Banana Pi with a 64-bit system); and the plain loop for anything else and as
// the reference the checks compare with. Intrinsics rather than assembly: the same source builds with MSVC, GCC and
// Clang (MSVC has no inline assembly on x64), and the compiler keeps the register allocation and the scheduling.
// The optional simd_checks target compares each supported implementation with the original scalar formula.
#pragma once

#include <cstdint>

enum VectorKind { VK_SCALAR = 0, VK_SSE2 = 1, VK_AVX = 2, VK_NEON = 3 };

// The persistence picture's bytes (persistence.cpp, persist_encode): out[i] = 255 sqrt(s) + 0.5 truncated, with
// s = buf[i] * scale held between 0 and 1, for i < n. Each kind gives the plain double loop's
// bytes, including at half-code boundaries (the AVX path checks before using a float result).
void vk_sqrt_u8(const double* buf, uint64_t n, double scale, uint8_t* out);

// The same with the given kind, for the checks and the benchmark: false, with out untouched, when this processor or
// this build has no such kind.
bool vk_sqrt_u8_kind(VectorKind kind, const double* buf, uint64_t n, double scale, uint8_t* out);

// The FIRs' sum as plan Section 64 made it, one output at a time (the filters now use vk_fir_block below; this stays
// for the checks and the benchmark's comparison): sum over i < n of
// a[i] b[i] in double. The vector kinds keep four (SSE2, NEON) or eight (AVX) partial sums, without fused multiply-adds,
// so their result differs from the plain loop's only by rounding, at most about n eps times the sum of |a[i] b[i]|.
double vk_dot(const double* a, const double* b, uint32_t n);
// The same with the given kind, for the checks and the benchmark: false when this processor or build has no such kind.
bool vk_dot_kind(VectorKind kind, const double* a, const double* b, uint32_t n, double* out);

// The kind vk_sqrt_u8 uses on this processor, and a kind's name.
VectorKind vk_best();
const char* vk_name(VectorKind kind);

// The FIR over a block (gen_filter.cpp, the streaming filter; input_filter.cpp, the FIR; plan Section 71):
// y[j] = sum over k < L of h[k] x[j - k] for j < n, where x points at the block's first input in a buffer that holds
// the L - 1 inputs before it. Each tap is loaded once per pass and multiplied into many outputs at once: 32 per pass
// with AVX, 16 with SSE2 and NEON (performance_review.md, "The FIR filters' arithmetic"). Every output adds its terms
// in tap order, k = 0 first, so the kinds without fused multiply-add (scalar, SSE2, AVX) give the plain loop's result
// exactly, and the kinds with it (AVX with FMA, NEON) all give the result of fused multiply-adds in that order, wherever
// an output falls in a block: the same input gives the same output however it is cut into blocks.
enum VkFirKind { VKF_SCALAR = 0, VKF_SSE2 = 1, VKF_AVX = 2, VKF_AVX_FMA = 3, VKF_NEON = 4 };
void vk_fir_block(const double* h, uint32_t L, const double* x, double* y, uint32_t n);
// The same with the given kind, for the checks and the benchmark: false when this processor or build has no such kind.
bool vk_fir_block_kind(VkFirKind kind, const double* h, uint32_t L, const double* x, double* y, uint32_t n);
// The kind vk_fir_block uses on this processor (AVX with FMA where both are there), and a kind's name.
VkFirKind vk_fir_best();
const char* vk_fir_name(VkFirKind kind);
