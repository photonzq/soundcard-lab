// Loops written with vector instructions: see vector_kernels.h.
#include "vector_kernels.h"

#include <cmath>

#if defined(__x86_64__) || defined(_M_X64)
#define VK_HAVE_X86 1
#include <immintrin.h>
// The AVX and FMA functions are compiled for those instructions while the rest of the file stays at the baseline
// (SSE2 on x86-64), and run only after have_avx / have_fma have found them on the processor and the system. With GCC
// and Clang the function attribute target("avx") or target("avx,fma") lets one function use the intrinsics of that
// extension without compiling the whole file for it. MSVC needs no attribute: its /arch option governs the compiler's
// own code generation ("/arch only affects code generation for native functions", Microsoft, "/arch (x64)",
// https://learn.microsoft.com/en-us/cpp/build/reference/arch-x64, which also says to test for an extension with
// __cpuid before executing code that uses it), while an intrinsic names its instruction explicitly and is emitted
// as written.
#if defined(_MSC_VER) && !defined(__clang__)
#include <intrin.h>
#define VK_TARGET_AVX  // MSVC accepts explicit AVX instructions without /arch:AVX
#define VK_TARGET_AVX_FMA
#else
#define VK_TARGET_AVX __attribute__((target("avx")))
#define VK_TARGET_AVX_FMA __attribute__((target("avx,fma")))
#endif
#elif defined(__aarch64__) || defined(_M_ARM64)
#define VK_HAVE_NEON 1
#if defined(_MSC_VER) && !defined(__clang__)
#include <arm64_neon.h>
#else
#include <arm_neon.h>
#endif
#endif

namespace {

// The plain loop, the reference of every other kind (persistence.cpp's loop as it was).
void sqrt_u8_scalar(const double* buf, uint64_t n, double scale, uint8_t* out) {
    for (uint64_t i = 0; i < n; ++i) {
        const double s = buf[i] * scale;
        out[i] = s > 0.0 ? static_cast<uint8_t>(255.0 * std::sqrt(s > 1.0 ? 1.0 : s) + 0.5) : 0;
    }
}

#if defined(VK_HAVE_X86)
// Sixteen values of 0 to 255 in four vectors of four 32-bit integers, as sixteen bytes: two narrowing packs that
// saturate, which never act since every value is within 0 to 255.
// (PACKSSDW, _mm_packs_epi32, narrows signed 32-bit integers to 16 bits "using signed saturation", and PACKUSWB,
// _mm_packus_epi16, narrows signed 16-bit integers to unsigned bytes, storing FFH or 00H for a value "greater than
// FFH or less than 00H": Intel SDM, 325462-093US, Vol. 2B, PACKSSWB/PACKSSDW, p. 4-183, and PACKUSWB, p. 4-196.
// Both keep their operands' order, a and b then c and d, so the bytes come out in the order of the values.)
inline __m128i pack16(__m128i a, __m128i b, __m128i c, __m128i d) {
    return _mm_packus_epi16(_mm_packs_epi32(a, b), _mm_packs_epi32(c, d));
}

// Two values: s = buf * scale held in [0, 1] (max, then min), then 255 sqrt(s) + 0.5 truncated, as the plain loop: a
// value s <= 0 gives sqrt(0) = 0, 0.5, truncated 0, the plain loop's 0.
// The operations are the plain loop's, in its order and in double, so the bytes are its bytes. A NaN product also
// gives 0, as in the plain loop (where s > 0.0 is false for NaN): MAXPD returns its second operand when one operand is
// a NaN ("If only one value is a NaN (SNaN or QNaN) for this instruction, the second operand (source operand) ... is
// written to the result", Intel SDM, Vol. 2B, MAXPD, p. 4-5), and the second operand here is 0. The conversion is
// CVTTPD2DQ, which truncates ("When a conversion is inexact, a truncated (round toward zero) value is returned",
// Vol. 2A, CVTTPD2DQ, p. 3-244), as static_cast<uint8_t> of a double does; the value lies in [0.5, 255.5].
inline __m128i two_sse2(const double* p, __m128d k) {
    __m128d s = _mm_mul_pd(_mm_loadu_pd(p), k);
    s = _mm_min_pd(_mm_max_pd(s, _mm_setzero_pd()), _mm_set1_pd(1.0));
    return _mm_cvttpd_epi32(_mm_add_pd(_mm_mul_pd(_mm_sqrt_pd(s), _mm_set1_pd(255.0)), _mm_set1_pd(0.5)));
}

inline __m128i four_sse2(const double* p, __m128d k) { return _mm_unpacklo_epi64(two_sse2(p, k), two_sse2(p + 2, k)); }

void sqrt_u8_sse2(const double* buf, uint64_t n, double scale, uint8_t* out) {
    const __m128d k = _mm_set1_pd(scale);
    uint64_t i = 0;
    for (; i + 16 <= n; i += 16) {
        // Traces occupy only part of most rows. OR the raw bits so even a very small
        // nonzero hit keeps the full precision path. Reuse the loads for the conversion.
        // (All sixteen doubles have all bits zero, that is +0.0, exactly when the OR of their bits is zero; the byte
        // compare with zero then sets all 16 mask bits, 0xffff. A -0.0, whose sign bit is set, takes the full path
        // and gives 0 there too.)
        const double* q = buf + i;
        const auto a = _mm_or_pd(_mm_loadu_pd(q), _mm_loadu_pd(q + 2));
        const auto b = _mm_or_pd(_mm_loadu_pd(q + 4), _mm_loadu_pd(q + 6));
        const auto c = _mm_or_pd(_mm_loadu_pd(q + 8), _mm_loadu_pd(q + 10));
        const auto d = _mm_or_pd(_mm_loadu_pd(q + 12), _mm_loadu_pd(q + 14));
        const auto bits = _mm_castpd_si128(_mm_or_pd(_mm_or_pd(a, b), _mm_or_pd(c, d)));
        if (_mm_movemask_epi8(_mm_cmpeq_epi8(bits, _mm_setzero_si128())) == 0xffff) {
            _mm_storeu_si128(reinterpret_cast<__m128i*>(out + i), _mm_setzero_si128());
            continue;
        }
        _mm_storeu_si128(reinterpret_cast<__m128i*>(out + i),
                         pack16(four_sse2(buf + i, k), four_sse2(buf + i + 4, k), four_sse2(buf + i + 8, k),
                                four_sse2(buf + i + 12, k)));
    }
    sqrt_u8_scalar(buf + i, n - i, scale, out + i);
}

// Four values at a time in 32-byte vectors. Helpers rather than lambdas: GCC gives a lambda's body the target of its
// own, not of the function around it.
VK_TARGET_AVX inline __m128i four_avx(const double* p, __m256d k) {
    __m256d s = _mm256_mul_pd(_mm256_loadu_pd(p), k);
    s = _mm256_min_pd(_mm256_max_pd(s, _mm256_setzero_pd()), _mm256_set1_pd(1.0));
    return _mm256_cvttpd_epi32(_mm256_add_pd(_mm256_mul_pd(_mm256_sqrt_pd(s), _mm256_set1_pd(255.0)),
                                             _mm256_set1_pd(0.5)));
}

// Normalize in double BEFORE narrowing: the hits can approach exp(600). In [0,1]
// try eight float square roots together. For a normal input the relative error
// contributions of conversion, sqrt, multiply and add are at most (1/2 + 1 + 1 + 1)
// float ulps at 1. Even 4 * 2^-23 * 255.5 < 2^-13 in byte units. Subnormal floats
// are far below the first nonzero code. If any lane comes within 2^-13 of an integer
// after adding 0.5, redo the group in double so truncation gives the original byte.
//
// The same argument written out. Single precision has 24 bits of precision (Intel SDM, Vol. 1, Table 4-2, p. 4-5), so
// a float near 1 is spaced 2^-23 apart (one ulp at 1) and a correctly rounded operation errs by at most half of
// that, relative. Counted relative to the result, the conversion of s to float errs by at most 1/2 ulp, which the
// square root halves; the square root, the multiply by 255 and the add of 0.5 are allowed 1 ulp each, which is
// generous. The value u = 255 sqrt(s) + 0.5 is at most 255.5, so its total error is below
// (1/2 + 1 + 1 + 1) * 2^-23 * 255.5 < 4 * 2^-23 * 255.5 = 1022 * 2^-23 < 1024 * 2^-23 = 2^-13. If the float u is
// farther than 2^-13 from every integer, the exact value lies strictly between the same two integers, and so does the
// double the plain loop computes (its own error is about 2^-53 * 256, far smaller), so the truncations agree; if any
// lane is within 2^-13 of an integer the group takes the double path. The first nonzero byte needs u >= 1, that is
// s >= (0.5 / 255)^2 = 3.8e-6, while floats become subnormal only below 2^-126 = 1.2e-38, so a flush of subnormals
// to zero can only turn a 0 into a 0.
VK_TARGET_AVX inline __m256 eight_avx(const double* q, __m256d k) {
    const __m128 lo = _mm256_cvtpd_ps(_mm256_mul_pd(_mm256_loadu_pd(q), k));
    const __m128 hi = _mm256_cvtpd_ps(_mm256_mul_pd(_mm256_loadu_pd(q + 4), k));
    __m256 x = _mm256_insertf128_ps(_mm256_castps128_ps256(lo), hi, 1);
    x = _mm256_min_ps(_mm256_max_ps(x, _mm256_setzero_ps()), _mm256_set1_ps(1.0f));
    return _mm256_add_ps(_mm256_mul_ps(_mm256_sqrt_ps(x), _mm256_set1_ps(255.0f)), _mm256_set1_ps(0.5f));
}

// The lanes within 2^-13 of an integer: |round_to_nearest(x) - x| <= 2^-13, the absolute value taken by clearing
// the sign bit (andnot with -0.0f, whose only set bit is the sign); the compare's mask is all ones in such a lane.
VK_TARGET_AVX inline __m256 close_to_integer(__m256 x) {
    const __m256 nearest = _mm256_round_ps(x, _MM_FROUND_TO_NEAREST_INT | _MM_FROUND_NO_EXC);
    return _mm256_cmp_ps(_mm256_andnot_ps(_mm256_set1_ps(-0.f), _mm256_sub_ps(nearest, x)),
                         _mm256_set1_ps(0x1p-13f), _CMP_LE_OQ);
}

// Never inline an AVX instruction into the baseline dispatch code (including link-time optimization).
#if defined(_MSC_VER)
__declspec(noinline)
#endif
VK_TARGET_AVX void sqrt_u8_avx(const double* buf, uint64_t n, double scale, uint8_t* out) {
    const __m256d k = _mm256_set1_pd(scale);
    uint64_t i = 0;
    for (; i + 16 <= n; i += 16) {
        const double* q = buf + i;
        const auto a = _mm256_or_pd(_mm256_loadu_pd(q), _mm256_loadu_pd(q + 4));
        const auto b = _mm256_or_pd(_mm256_loadu_pd(q + 8), _mm256_loadu_pd(q + 12));
        const auto bits = _mm256_castpd_si256(_mm256_or_pd(a, b));
        if (_mm256_testz_si256(bits, bits)) {
            _mm_storeu_si128(reinterpret_cast<__m128i*>(out + i), _mm_setzero_si128());
            continue;
        }
        const auto u = eight_avx(q, k), v = eight_avx(q + 8, k);
        if (!_mm256_movemask_ps(_mm256_or_ps(close_to_integer(u), close_to_integer(v)))) {
            const auto x = _mm256_cvttps_epi32(u), y = _mm256_cvttps_epi32(v);
            _mm_storeu_si128(reinterpret_cast<__m128i*>(out + i),
                             pack16(_mm256_castsi256_si128(x), _mm256_extractf128_si256(x, 1),
                                    _mm256_castsi256_si128(y), _mm256_extractf128_si256(y, 1)));
            continue;
        }
        _mm_storeu_si128(reinterpret_cast<__m128i*>(out + i),
                         pack16(four_avx(buf + i, k), four_avx(buf + i + 4, k), four_avx(buf + i + 8, k),
                                four_avx(buf + i + 12, k)));
    }
    sqrt_u8_scalar(buf + i, n - i, scale, out + i);
}

// AVX needs the processor's instruction and the system's saving of the 32-byte registers (OSXSAVE, and XCR0's SSE and
// AVX state bits).
// This is Intel's procedure, Intel SDM, 325462-093US, Vol. 1, Section 14.3 "Detection of Intel AVX Instructions",
// p. 14-15: "1) Detect CPUID.01H:ECX.OSXSAVE[27] = 1 (XGETBV enabled for application use). 2) Issue XGETBV and verify
// that XCR0[2:1] = '11b' (XMM state and YMM state are enabled by OS). 3) detect CPUID.01H:ECX.AVX[28] = 1 (AVX
// instructions supported)", with the same masks in its Example 14-1, p. 14-16 (and 018000000H = bits 27 and 28, then
// XGETBV's EAX and 06H). Without step 2 an AVX instruction would raise #UD on a system that does not save the YMM
// state ("Intel AVX instructions will #UD regardless of CPUID.01H:ECX.AVX[28]", p. 14-16). In the MSVC branch, r[2]
// is ECX of leaf 1, (1 << 28) the AVX bit, (1 << 27) OSXSAVE, and (_xgetbv(0) & 6) == 6 XCR0 bits 1 and 2. In the GCC
// and Clang branch, __builtin_cpu_supports("avx") makes the same test: libgcc sets FEATURE_AVX only when XGETBV shows
// (XSTATE_SSE | XSTATE_YMM) (GCC 14.2.0, gcc/common/config/i386/cpuinfo.h, get_available_features, lines 696-748 and
// 800-803; GPL-3.0 with the GCC Runtime Library Exception), and compiler-rt likewise requires bits 27 and 28 and
// (EAX & 0x6) == 0x6 (LLVM 19.1.0, compiler-rt/lib/builtins/cpu_model/x86.c, lines 875-881 and 896-897; Apache-2.0
// with LLVM exception).
bool have_avx() {
#if defined(_MSC_VER) && !defined(__clang__)
    int r[4];
    __cpuid(r, 1);
    const bool avx = (r[2] & (1 << 28)) != 0, osxsave = (r[2] & (1 << 27)) != 0;
    return avx && osxsave && (_xgetbv(0) & 6) == 6;
#else
    __builtin_cpu_init();
    return __builtin_cpu_supports("avx") != 0;  // libgcc and compiler-rt check the system's support too
#endif
}

// FMA3 (fused multiply-add on the 32-byte registers): the processor's instruction, on top of AVX's register saving.
// Intel SDM, Vol. 1, Section 14.5.3 "Detection of FMA", p. 14-24: "Hardware support for FMA is indicated by
// CPUID.01H:ECX.FMA[12]=1. Application Software must identify that hardware supports AVX, after that it must also
// detect support for FMA". The AVX test comes first here because the FMA bit alone says nothing of the system's
// register saving: compiler-rt sets FEATURE_FMA from that bit alone (LLVM 19.1.0, x86.c, lines 856-857), while libgcc
// sets it only when AVX is usable (GCC 14.2.0, cpuinfo.h, lines 800-806); (1 << 12) is the FMA bit (GCC 14.2.0,
// gcc/config/i386/cpuid.h, line 32, bit_FMA).
bool have_fma() {
    if (!have_avx()) return false;
#if defined(_MSC_VER) && !defined(__clang__)
    int r[4];
    __cpuid(r, 1);
    return (r[2] & (1 << 12)) != 0;
#else
    __builtin_cpu_init();
    return __builtin_cpu_supports("fma") != 0;
#endif
}
#endif

#if defined(VK_HAVE_NEON)
// Two vectors of two doubles at a time: held in [0, 1], 255 sqrt(s) + 0.5 truncated toward zero (FCVTZS), narrowed
// to four 32-bit integers.
// The operations are the plain loop's, in double and in its order, so the bytes are its bytes. vmaxnmq_f64 (FMAXNM)
// is used rather than vmaxq_f64 (FMAX) because it returns the number when the other operand is a quiet NaN, so a NaN
// product becomes 0 as in the plain loop and in the x86 paths, where FMAX would pass the NaN on. vmovn_s64 keeps the
// low 32 bits of each value, exact for 0 .. 255.
inline int32x4_t four_neon(const double* p, float64x2_t k) {
    const float64x2_t zero = vdupq_n_f64(0.0), one = vdupq_n_f64(1.0), m = vdupq_n_f64(255.0), h = vdupq_n_f64(0.5);
    float64x2_t a = vminq_f64(vmaxnmq_f64(vmulq_f64(vld1q_f64(p), k), zero), one);
    float64x2_t b = vminq_f64(vmaxnmq_f64(vmulq_f64(vld1q_f64(p + 2), k), zero), one);
    a = vaddq_f64(vmulq_f64(vsqrtq_f64(a), m), h);
    b = vaddq_f64(vmulq_f64(vsqrtq_f64(b), m), h);
    return vcombine_s32(vmovn_s64(vcvtq_s64_f64(a)), vmovn_s64(vcvtq_s64_f64(b)));
}

void sqrt_u8_neon(const double* buf, uint64_t n, double scale, uint8_t* out) {
    const float64x2_t k = vdupq_n_f64(scale);
    uint64_t i = 0;
    for (; i + 16 <= n; i += 16) {
        // The OR of the sixteen doubles' bits, as in the SSE2 path; its largest 32-bit lane is 0 exactly when every
        // double is +0.0.
        uint32x4_t bits = vdupq_n_u32(0);
        for (int j = 0; j < 16; j += 2)
            bits = vorrq_u32(bits, vreinterpretq_u32_f64(vld1q_f64(buf + i + j)));
        if (vmaxvq_u32(bits) == 0) {
            vst1q_u8(out + i, vdupq_n_u8(0));
            continue;
        }
        const uint16x8_t lo = vcombine_u16(vqmovun_s32(four_neon(buf + i, k)), vqmovun_s32(four_neon(buf + i + 4, k)));
        const uint16x8_t hi =
            vcombine_u16(vqmovun_s32(four_neon(buf + i + 8, k)), vqmovun_s32(four_neon(buf + i + 12, k)));
        vst1q_u8(out + i, vcombine_u8(vqmovn_u16(lo), vqmovn_u16(hi)));
    }
    sqrt_u8_scalar(buf + i, n - i, scale, out + i);
}
#endif

// ---- the FIRs' sum (plan Section 64) -------------------------------------------------------------------------------

double dot_scalar(const double* a, const double* b, uint32_t n) {
    double s = 0.0;
    for (uint32_t i = 0; i < n; ++i) s += a[i] * b[i];
    return s;
}

// The vector sums keep several partial sums: lane l of accumulator s0 adds the terms i = l, l + 4, l + 8, ...
// (SSE2: s0 holds i mod 4 = 0, 1 and s1 holds 2, 3), and they are added together at the end, then the remainder of
// fewer than 4 (8 for AVX) terms by the plain loop. That changes the order of the additions, hence the rounding, by at
// most the bound in vector_kernels.h, and lets consecutive additions proceed without waiting for each other.
#if defined(VK_HAVE_X86)
double dot_sse2(const double* a, const double* b, uint32_t n) {
    __m128d s0 = _mm_setzero_pd(), s1 = _mm_setzero_pd();
    uint32_t i = 0;
    for (; i + 4 <= n; i += 4) {
        s0 = _mm_add_pd(s0, _mm_mul_pd(_mm_loadu_pd(a + i), _mm_loadu_pd(b + i)));
        s1 = _mm_add_pd(s1, _mm_mul_pd(_mm_loadu_pd(a + i + 2), _mm_loadu_pd(b + i + 2)));
    }
    s0 = _mm_add_pd(s0, s1);
    double t[2];
    _mm_storeu_pd(t, s0);
    return t[0] + t[1] + dot_scalar(a + i, b + i, n - i);
}

VK_TARGET_AVX double dot_avx(const double* a, const double* b, uint32_t n) {
    __m256d s0 = _mm256_setzero_pd(), s1 = _mm256_setzero_pd();
    uint32_t i = 0;
    for (; i + 8 <= n; i += 8) {
        s0 = _mm256_add_pd(s0, _mm256_mul_pd(_mm256_loadu_pd(a + i), _mm256_loadu_pd(b + i)));
        s1 = _mm256_add_pd(s1, _mm256_mul_pd(_mm256_loadu_pd(a + i + 4), _mm256_loadu_pd(b + i + 4)));
    }
    s0 = _mm256_add_pd(s0, s1);
    double t[4];
    _mm256_storeu_pd(t, s0);
    // VZEROUPPER "is recommended when transitioning between AVX and legacy SSE code; it will eliminate performance
    // penalties caused by false dependencies" (Intel SDM, 325462-093US, Vol. 2C, VZEROUPPER, p. 5-776); the code after
    // it, and the callers, are compiled for SSE2.
    _mm256_zeroupper();  // no AVX-to-SSE transition penalty in the code after it
    return (t[0] + t[1]) + (t[2] + t[3]) + dot_scalar(a + i, b + i, n - i);
}
#endif

#if defined(VK_HAVE_NEON)
double dot_neon(const double* a, const double* b, uint32_t n) {
    float64x2_t s0 = vdupq_n_f64(0.0), s1 = vdupq_n_f64(0.0);
    uint32_t i = 0;
    for (; i + 4 <= n; i += 4) {
        s0 = vaddq_f64(s0, vmulq_f64(vld1q_f64(a + i), vld1q_f64(b + i)));
        s1 = vaddq_f64(s1, vmulq_f64(vld1q_f64(a + i + 2), vld1q_f64(b + i + 2)));
    }
    s0 = vaddq_f64(s0, s1);
    return vgetq_lane_f64(s0, 0) + vgetq_lane_f64(s0, 1) + dot_scalar(a + i, b + i, n - i);
}
#endif

// ---- the FIR over a block (plan Section 71) -------------------------------------------------------------------------
// y[j] = sum over k < L of h[k] x[j - k]; each output's terms added in tap order. A pass holds a group of consecutive
// outputs in the lanes of several accumulators, broadcasts one tap at a time and multiplies it into all of them, so that
// a tap is loaded once per group instead of once per output and the accumulators' additions do not wait on each other.
// The outputs past the last whole group take narrower groups and then one at a time, with the same operations per lane.
// In a pass, lane l of accumulator a_r holds output j + (lane width) r + l, and the load at q + (lane width) r takes
// x[j + (lane width) r + l - k] for tap k, since q = p - k = x + j - k: each lane follows its own output's sum
// s = s + h[k] x[j - k] for k = 0, 1, ..., L - 1, the plain loop's order (vector_kernels.h explains why that gives its
// bits). Eight accumulators let eight independent additions run at once, so the latency of one addition does not
// hold the next; the choice of eight and of 32 (AVX) or 16 (SSE2, NEON) outputs per pass is plan Section 71.1's.

void fir_scalar(const double* h, uint32_t L, const double* x, double* y, uint32_t n) {
    for (uint32_t j = 0; j < n; ++j) {
        const double* p = x + j;
        double s = 0.0;
        for (uint32_t k = 0; k < L; ++k) s += h[k] * *(p - k);
        y[j] = s;
    }
}

#if defined(VK_HAVE_X86)
// Sixteen outputs per pass in eight 2-lane accumulators, then two at a time, then the plain loop.
void fir_sse2(const double* h, uint32_t L, const double* x, double* y, uint32_t n) {
    uint32_t j = 0;
    for (; j + 16 <= n; j += 16) {
        __m128d a0 = _mm_setzero_pd(), a1 = _mm_setzero_pd(), a2 = _mm_setzero_pd(), a3 = _mm_setzero_pd();
        __m128d a4 = _mm_setzero_pd(), a5 = _mm_setzero_pd(), a6 = _mm_setzero_pd(), a7 = _mm_setzero_pd();
        const double* p = x + j;
        for (uint32_t k = 0; k < L; ++k) {
            const __m128d hk = _mm_set1_pd(h[k]);
            const double* q = p - k;
            a0 = _mm_add_pd(a0, _mm_mul_pd(hk, _mm_loadu_pd(q)));
            a1 = _mm_add_pd(a1, _mm_mul_pd(hk, _mm_loadu_pd(q + 2)));
            a2 = _mm_add_pd(a2, _mm_mul_pd(hk, _mm_loadu_pd(q + 4)));
            a3 = _mm_add_pd(a3, _mm_mul_pd(hk, _mm_loadu_pd(q + 6)));
            a4 = _mm_add_pd(a4, _mm_mul_pd(hk, _mm_loadu_pd(q + 8)));
            a5 = _mm_add_pd(a5, _mm_mul_pd(hk, _mm_loadu_pd(q + 10)));
            a6 = _mm_add_pd(a6, _mm_mul_pd(hk, _mm_loadu_pd(q + 12)));
            a7 = _mm_add_pd(a7, _mm_mul_pd(hk, _mm_loadu_pd(q + 14)));
        }
        _mm_storeu_pd(y + j, a0);
        _mm_storeu_pd(y + j + 2, a1);
        _mm_storeu_pd(y + j + 4, a2);
        _mm_storeu_pd(y + j + 6, a3);
        _mm_storeu_pd(y + j + 8, a4);
        _mm_storeu_pd(y + j + 10, a5);
        _mm_storeu_pd(y + j + 12, a6);
        _mm_storeu_pd(y + j + 14, a7);
    }
    for (; j + 2 <= n; j += 2) {
        __m128d a = _mm_setzero_pd();
        const double* p = x + j;
        for (uint32_t k = 0; k < L; ++k) a = _mm_add_pd(a, _mm_mul_pd(_mm_set1_pd(h[k]), _mm_loadu_pd(p - k)));
        _mm_storeu_pd(y + j, a);
    }
    fir_scalar(h, L, x + j, y + j, n - j);
}

// Thirty-two outputs per pass in eight 4-lane accumulators, then four at a time, then the plain loop.
#if defined(_MSC_VER)
__declspec(noinline)
#endif
VK_TARGET_AVX void fir_avx(const double* h, uint32_t L, const double* x, double* y, uint32_t n) {
    uint32_t j = 0;
    for (; j + 32 <= n; j += 32) {
        __m256d a0 = _mm256_setzero_pd(), a1 = _mm256_setzero_pd(), a2 = _mm256_setzero_pd(), a3 = _mm256_setzero_pd();
        __m256d a4 = _mm256_setzero_pd(), a5 = _mm256_setzero_pd(), a6 = _mm256_setzero_pd(), a7 = _mm256_setzero_pd();
        const double* p = x + j;
        for (uint32_t k = 0; k < L; ++k) {
            const __m256d hk = _mm256_broadcast_sd(h + k);
            const double* q = p - k;
            a0 = _mm256_add_pd(a0, _mm256_mul_pd(hk, _mm256_loadu_pd(q)));
            a1 = _mm256_add_pd(a1, _mm256_mul_pd(hk, _mm256_loadu_pd(q + 4)));
            a2 = _mm256_add_pd(a2, _mm256_mul_pd(hk, _mm256_loadu_pd(q + 8)));
            a3 = _mm256_add_pd(a3, _mm256_mul_pd(hk, _mm256_loadu_pd(q + 12)));
            a4 = _mm256_add_pd(a4, _mm256_mul_pd(hk, _mm256_loadu_pd(q + 16)));
            a5 = _mm256_add_pd(a5, _mm256_mul_pd(hk, _mm256_loadu_pd(q + 20)));
            a6 = _mm256_add_pd(a6, _mm256_mul_pd(hk, _mm256_loadu_pd(q + 24)));
            a7 = _mm256_add_pd(a7, _mm256_mul_pd(hk, _mm256_loadu_pd(q + 28)));
        }
        _mm256_storeu_pd(y + j, a0);
        _mm256_storeu_pd(y + j + 4, a1);
        _mm256_storeu_pd(y + j + 8, a2);
        _mm256_storeu_pd(y + j + 12, a3);
        _mm256_storeu_pd(y + j + 16, a4);
        _mm256_storeu_pd(y + j + 20, a5);
        _mm256_storeu_pd(y + j + 24, a6);
        _mm256_storeu_pd(y + j + 28, a7);
    }
    for (; j + 4 <= n; j += 4) {
        __m256d a = _mm256_setzero_pd();
        const double* p = x + j;
        for (uint32_t k = 0; k < L; ++k)
            a = _mm256_add_pd(a, _mm256_mul_pd(_mm256_broadcast_sd(h + k), _mm256_loadu_pd(p - k)));
        _mm256_storeu_pd(y + j, a);
    }
    _mm256_zeroupper();  // no AVX-to-SSE transition penalty in the code after it
    fir_scalar(h, L, x + j, y + j, n - j);
}

// The same with fused multiply-adds, one rounding per term; the last outputs one at a time with the scalar fused
// multiply-add, so that every output is the same chain of fused operations wherever it falls.
// (_mm256_fmadd_pd(a, b, c) is a b + c rounded once; _mm_fmadd_sd is the same on the low lane alone, so the tail
// repeats each lane's operations exactly. The plain fir_scalar cannot serve as the tail here, since it rounds the
// product and the sum separately.)
#if defined(_MSC_VER)
__declspec(noinline)
#endif
VK_TARGET_AVX_FMA void fir_avx_fma(const double* h, uint32_t L, const double* x, double* y, uint32_t n) {
    uint32_t j = 0;
    for (; j + 32 <= n; j += 32) {
        __m256d a0 = _mm256_setzero_pd(), a1 = _mm256_setzero_pd(), a2 = _mm256_setzero_pd(), a3 = _mm256_setzero_pd();
        __m256d a4 = _mm256_setzero_pd(), a5 = _mm256_setzero_pd(), a6 = _mm256_setzero_pd(), a7 = _mm256_setzero_pd();
        const double* p = x + j;
        for (uint32_t k = 0; k < L; ++k) {
            const __m256d hk = _mm256_broadcast_sd(h + k);
            const double* q = p - k;
            a0 = _mm256_fmadd_pd(hk, _mm256_loadu_pd(q), a0);
            a1 = _mm256_fmadd_pd(hk, _mm256_loadu_pd(q + 4), a1);
            a2 = _mm256_fmadd_pd(hk, _mm256_loadu_pd(q + 8), a2);
            a3 = _mm256_fmadd_pd(hk, _mm256_loadu_pd(q + 12), a3);
            a4 = _mm256_fmadd_pd(hk, _mm256_loadu_pd(q + 16), a4);
            a5 = _mm256_fmadd_pd(hk, _mm256_loadu_pd(q + 20), a5);
            a6 = _mm256_fmadd_pd(hk, _mm256_loadu_pd(q + 24), a6);
            a7 = _mm256_fmadd_pd(hk, _mm256_loadu_pd(q + 28), a7);
        }
        _mm256_storeu_pd(y + j, a0);
        _mm256_storeu_pd(y + j + 4, a1);
        _mm256_storeu_pd(y + j + 8, a2);
        _mm256_storeu_pd(y + j + 12, a3);
        _mm256_storeu_pd(y + j + 16, a4);
        _mm256_storeu_pd(y + j + 20, a5);
        _mm256_storeu_pd(y + j + 24, a6);
        _mm256_storeu_pd(y + j + 28, a7);
    }
    for (; j + 4 <= n; j += 4) {
        __m256d a = _mm256_setzero_pd();
        const double* p = x + j;
        for (uint32_t k = 0; k < L; ++k) a = _mm256_fmadd_pd(_mm256_broadcast_sd(h + k), _mm256_loadu_pd(p - k), a);
        _mm256_storeu_pd(y + j, a);
    }
    _mm256_zeroupper();  // before the 16-byte-register code below and the caller's
    for (; j < n; ++j) {
        __m128d a = _mm_setzero_pd();
        const double* p = x + j;
        for (uint32_t k = 0; k < L; ++k) a = _mm_fmadd_sd(_mm_set_sd(h[k]), _mm_set_sd(*(p - k)), a);
        y[j] = _mm_cvtsd_f64(a);
    }
}
#endif

#if defined(VK_HAVE_NEON)
// Sixteen outputs per pass in eight 2-lane accumulators with fused multiply-adds (every 64-bit ARM processor has
// them), then two at a time, then one at a time with the scalar fused multiply-add.
// (vfmaq_f64(a, b, c) is a + b c rounded once, and std::fma(x, y, z) computes x y + z with a single rounding, so the
// tail repeats each lane's operations exactly; -ffp-contract=off keeps the compiler from changing anything else.)
void fir_neon(const double* h, uint32_t L, const double* x, double* y, uint32_t n) {
    uint32_t j = 0;
    for (; j + 16 <= n; j += 16) {
        float64x2_t a0 = vdupq_n_f64(0.0), a1 = a0, a2 = a0, a3 = a0, a4 = a0, a5 = a0, a6 = a0, a7 = a0;
        const double* p = x + j;
        for (uint32_t k = 0; k < L; ++k) {
            const float64x2_t hk = vdupq_n_f64(h[k]);
            const double* q = p - k;
            a0 = vfmaq_f64(a0, hk, vld1q_f64(q));
            a1 = vfmaq_f64(a1, hk, vld1q_f64(q + 2));
            a2 = vfmaq_f64(a2, hk, vld1q_f64(q + 4));
            a3 = vfmaq_f64(a3, hk, vld1q_f64(q + 6));
            a4 = vfmaq_f64(a4, hk, vld1q_f64(q + 8));
            a5 = vfmaq_f64(a5, hk, vld1q_f64(q + 10));
            a6 = vfmaq_f64(a6, hk, vld1q_f64(q + 12));
            a7 = vfmaq_f64(a7, hk, vld1q_f64(q + 14));
        }
        vst1q_f64(y + j, a0);
        vst1q_f64(y + j + 2, a1);
        vst1q_f64(y + j + 4, a2);
        vst1q_f64(y + j + 6, a3);
        vst1q_f64(y + j + 8, a4);
        vst1q_f64(y + j + 10, a5);
        vst1q_f64(y + j + 12, a6);
        vst1q_f64(y + j + 14, a7);
    }
    for (; j + 2 <= n; j += 2) {
        float64x2_t a = vdupq_n_f64(0.0);
        const double* p = x + j;
        for (uint32_t k = 0; k < L; ++k) a = vfmaq_f64(a, vdupq_n_f64(h[k]), vld1q_f64(p - k));
        vst1q_f64(y + j, a);
    }
    for (; j < n; ++j) {
        const double* p = x + j;
        double s = 0.0;
        for (uint32_t k = 0; k < L; ++k) s = std::fma(h[k], *(p - k), s);
        y[j] = s;
    }
}
#endif

// ---- the cross-spectrum's accumulation (plan Section 182) -----------------------------------------------------------
// One bin: its powers and its cross-spectrum, stored or folded into the averages, in the order vector_kernels.h gives.
// It is the plain loop (xspectrum.cpp's accumulate as it was) and the vector kinds' last bins.
inline void xspec_bin(const double* xs, const double* ys, double* gxx, double* gyy, double* gxy, uint32_t k, double w,
                      bool replace) {
    const double xr = xs[2 * k], xi = xs[2 * k + 1], yr = ys[2 * k], yi = ys[2 * k + 1];
    const double pxx = xr * xr + xi * xi, pyy = yr * yr + yi * yi;
    const double cr = xr * yr + xi * yi, ci = xr * yi - xi * yr;
    if (replace) {
        gxx[k] = pxx, gyy[k] = pyy, gxy[2 * k] = cr, gxy[2 * k + 1] = ci;
    } else {
        gxx[k] += (pxx - gxx[k]) * w;
        gyy[k] += (pyy - gyy[k]) * w;
        gxy[2 * k] += (cr - gxy[2 * k]) * w;
        gxy[2 * k + 1] += (ci - gxy[2 * k + 1]) * w;
    }
}

void xspec_scalar(const double* xs, const double* ys, double* gxx, double* gyy, double* gxy, uint32_t bins, double w,
                  bool replace) {
    for (uint32_t k = 0; k < bins; ++k) xspec_bin(xs, ys, gxx, gyy, gxy, k, w, replace);
}

#if defined(VK_HAVE_X86)
// SSE2: bins k and k + 1 in each vector. UNPCKLPD takes the low double of each of its two sources and UNPCKHPD the
// high one (Intel SDM, 325462-093US, Vol. 2B, UNPCKLPD and UNPCKHPD), so that from two bins' pairs they give the two
// real parts and the two imaginary parts; the cross-spectrum's two parts go back side by side the same way, so that its
// average works in gxy's own layout, one bin's pair a vector. Each lane performs the plain loop's operations in its
// order.
void xspec_sse2(const double* xs, const double* ys, double* gxx, double* gyy, double* gxy, uint32_t bins, double w,
                bool replace) {
    const __m128d vw = _mm_set1_pd(w);
    uint32_t k = 0;
    for (; k + 2 <= bins; k += 2) {
        const __m128d x0 = _mm_loadu_pd(xs + 2 * k), x1 = _mm_loadu_pd(xs + 2 * k + 2);
        const __m128d y0 = _mm_loadu_pd(ys + 2 * k), y1 = _mm_loadu_pd(ys + 2 * k + 2);
        const __m128d xr = _mm_unpacklo_pd(x0, x1), xi = _mm_unpackhi_pd(x0, x1);
        const __m128d yr = _mm_unpacklo_pd(y0, y1), yi = _mm_unpackhi_pd(y0, y1);
        const __m128d pxx = _mm_add_pd(_mm_mul_pd(xr, xr), _mm_mul_pd(xi, xi));
        const __m128d pyy = _mm_add_pd(_mm_mul_pd(yr, yr), _mm_mul_pd(yi, yi));
        const __m128d cr = _mm_add_pd(_mm_mul_pd(xr, yr), _mm_mul_pd(xi, yi));
        const __m128d ci = _mm_sub_pd(_mm_mul_pd(xr, yi), _mm_mul_pd(xi, yr));
        const __m128d c0 = _mm_unpacklo_pd(cr, ci), c1 = _mm_unpackhi_pd(cr, ci);  // bin k's pair, bin k + 1's
        if (replace) {
            _mm_storeu_pd(gxx + k, pxx);
            _mm_storeu_pd(gyy + k, pyy);
            _mm_storeu_pd(gxy + 2 * k, c0);
            _mm_storeu_pd(gxy + 2 * k + 2, c1);
        } else {
            const __m128d a = _mm_loadu_pd(gxx + k), b = _mm_loadu_pd(gyy + k);
            const __m128d g0 = _mm_loadu_pd(gxy + 2 * k), g1 = _mm_loadu_pd(gxy + 2 * k + 2);
            _mm_storeu_pd(gxx + k, _mm_add_pd(a, _mm_mul_pd(_mm_sub_pd(pxx, a), vw)));
            _mm_storeu_pd(gyy + k, _mm_add_pd(b, _mm_mul_pd(_mm_sub_pd(pyy, b), vw)));
            _mm_storeu_pd(gxy + 2 * k, _mm_add_pd(g0, _mm_mul_pd(_mm_sub_pd(c0, g0), vw)));
            _mm_storeu_pd(gxy + 2 * k + 2, _mm_add_pd(g1, _mm_mul_pd(_mm_sub_pd(c1, g1), vw)));
        }
    }
    for (; k < bins; ++k) xspec_bin(xs, ys, gxx, gyy, gxy, k, w, replace);
}

// AVX: bins k to k + 3 in each vector. The 32-byte UNPCKLPD and UNPCKHPD act within each 128-bit half on its own, so
// VPERM2F128 first gathers bins k and k + 2 into one register and k + 1 and k + 3 into the other: bits 1:0 of its
// immediate choose the result's low half and bits 5:4 its high half, 0 and 1 being the first source's low and high
// halves and 2 and 3 the second's, so that 20H joins the two sources' low halves and 31H their high halves (Intel SDM,
// 325462-093US, Vol. 2C, VPERM2F128). The unpacks then give the parts in bin order, and the cross-spectrum goes back by
// the same two steps in reverse. Each lane performs the plain loop's operations in its order.
#if defined(_MSC_VER)
__declspec(noinline)
#endif
VK_TARGET_AVX void xspec_avx(const double* xs, const double* ys, double* gxx, double* gyy, double* gxy, uint32_t bins,
                             double w, bool replace) {
    const __m256d vw = _mm256_set1_pd(w);
    uint32_t k = 0;
    for (; k + 4 <= bins; k += 4) {
        const __m256d xa = _mm256_loadu_pd(xs + 2 * k), xb = _mm256_loadu_pd(xs + 2 * k + 4);
        const __m256d ya = _mm256_loadu_pd(ys + 2 * k), yb = _mm256_loadu_pd(ys + 2 * k + 4);
        const __m256d x02 = _mm256_permute2f128_pd(xa, xb, 0x20), x13 = _mm256_permute2f128_pd(xa, xb, 0x31);
        const __m256d y02 = _mm256_permute2f128_pd(ya, yb, 0x20), y13 = _mm256_permute2f128_pd(ya, yb, 0x31);
        const __m256d xr = _mm256_unpacklo_pd(x02, x13), xi = _mm256_unpackhi_pd(x02, x13);
        const __m256d yr = _mm256_unpacklo_pd(y02, y13), yi = _mm256_unpackhi_pd(y02, y13);
        const __m256d pxx = _mm256_add_pd(_mm256_mul_pd(xr, xr), _mm256_mul_pd(xi, xi));
        const __m256d pyy = _mm256_add_pd(_mm256_mul_pd(yr, yr), _mm256_mul_pd(yi, yi));
        const __m256d cr = _mm256_add_pd(_mm256_mul_pd(xr, yr), _mm256_mul_pd(xi, yi));
        const __m256d ci = _mm256_sub_pd(_mm256_mul_pd(xr, yi), _mm256_mul_pd(xi, yr));
        const __m256d lo = _mm256_unpacklo_pd(cr, ci), hi = _mm256_unpackhi_pd(cr, ci);  // bins k, k + 2; k + 1, k + 3
        const __m256d c01 = _mm256_permute2f128_pd(lo, hi, 0x20), c23 = _mm256_permute2f128_pd(lo, hi, 0x31);
        if (replace) {
            _mm256_storeu_pd(gxx + k, pxx);
            _mm256_storeu_pd(gyy + k, pyy);
            _mm256_storeu_pd(gxy + 2 * k, c01);
            _mm256_storeu_pd(gxy + 2 * k + 4, c23);
        } else {
            const __m256d a = _mm256_loadu_pd(gxx + k), b = _mm256_loadu_pd(gyy + k);
            const __m256d g0 = _mm256_loadu_pd(gxy + 2 * k), g1 = _mm256_loadu_pd(gxy + 2 * k + 4);
            _mm256_storeu_pd(gxx + k, _mm256_add_pd(a, _mm256_mul_pd(_mm256_sub_pd(pxx, a), vw)));
            _mm256_storeu_pd(gyy + k, _mm256_add_pd(b, _mm256_mul_pd(_mm256_sub_pd(pyy, b), vw)));
            _mm256_storeu_pd(gxy + 2 * k, _mm256_add_pd(g0, _mm256_mul_pd(_mm256_sub_pd(c01, g0), vw)));
            _mm256_storeu_pd(gxy + 2 * k + 4, _mm256_add_pd(g1, _mm256_mul_pd(_mm256_sub_pd(c23, g1), vw)));
        }
    }
    _mm256_zeroupper();  // no AVX-to-SSE transition penalty in the code after it
    for (; k < bins; ++k) xspec_bin(xs, ys, gxx, gyy, gxy, k, w, replace);
}
#endif

#if defined(VK_HAVE_NEON)
// NEON: bins k and k + 1 in each vector. LD2 loads a run of pairs split into their first and their second members, the
// real and the imaginary parts, and ST2 stores two vectors interleaved the same way (the Arm A64 instructions LD2 and
// ST2, multiple structures, behind vld2q_f64 and vst2q_f64), so the cross-spectrum's average works on the parts of gxy
// directly. Separate multiplies and adds, as the plain loop's, not the fused FMLA: every kind gives the plain loop's
// bits (vector_kernels.h).
void xspec_neon(const double* xs, const double* ys, double* gxx, double* gyy, double* gxy, uint32_t bins, double w,
                bool replace) {
    const float64x2_t vw = vdupq_n_f64(w);
    uint32_t k = 0;
    for (; k + 2 <= bins; k += 2) {
        const float64x2x2_t x = vld2q_f64(xs + 2 * k), y = vld2q_f64(ys + 2 * k);
        const float64x2_t xr = x.val[0], xi = x.val[1], yr = y.val[0], yi = y.val[1];
        const float64x2_t pxx = vaddq_f64(vmulq_f64(xr, xr), vmulq_f64(xi, xi));
        const float64x2_t pyy = vaddq_f64(vmulq_f64(yr, yr), vmulq_f64(yi, yi));
        const float64x2_t cr = vaddq_f64(vmulq_f64(xr, yr), vmulq_f64(xi, yi));
        const float64x2_t ci = vsubq_f64(vmulq_f64(xr, yi), vmulq_f64(xi, yr));
        float64x2x2_t c;
        if (replace) {
            vst1q_f64(gxx + k, pxx);
            vst1q_f64(gyy + k, pyy);
            c.val[0] = cr;
            c.val[1] = ci;
        } else {
            const float64x2_t a = vld1q_f64(gxx + k), b = vld1q_f64(gyy + k);
            const float64x2x2_t g = vld2q_f64(gxy + 2 * k);
            vst1q_f64(gxx + k, vaddq_f64(a, vmulq_f64(vsubq_f64(pxx, a), vw)));
            vst1q_f64(gyy + k, vaddq_f64(b, vmulq_f64(vsubq_f64(pyy, b), vw)));
            c.val[0] = vaddq_f64(g.val[0], vmulq_f64(vsubq_f64(cr, g.val[0]), vw));
            c.val[1] = vaddq_f64(g.val[1], vmulq_f64(vsubq_f64(ci, g.val[1]), vw));
        }
        vst2q_f64(gxy + 2 * k, c);
    }
    for (; k < bins; ++k) xspec_bin(xs, ys, gxx, gyy, gxy, k, w, replace);
}
#endif

VkFirKind detect_fir() {
#if defined(VK_HAVE_X86)
    return have_avx() ? (have_fma() ? VKF_AVX_FMA : VKF_AVX) : VKF_SSE2;
#elif defined(VK_HAVE_NEON)
    return VKF_NEON;
#else
    return VKF_SCALAR;
#endif
}

VectorKind detect() {
#if defined(VK_HAVE_X86)
    return have_avx() ? VK_AVX : VK_SSE2;
#elif defined(VK_HAVE_NEON)
    return VK_NEON;
#else
    return VK_SCALAR;
#endif
}

}  // namespace

// "Thread-safe since C++11": a block-scope static is initialised the first time control passes its declaration, and
// "if control enters the declaration concurrently while the variable is being initialized, the concurrent execution
// shall wait for completion of the initialization" (ISO/IEC 14882:2011, working draft N3337, Section 6.7
// [stmt.dcl], paragraph 4, p. 131, https://www.open-std.org/jtc1/sc22/wg21/docs/papers/2012/n3337.pdf). The same
// holds for vk_dot, vk_fir_best and vk_fir_block below.
VectorKind vk_best() {
    static const VectorKind kind = detect();  // once; thread-safe since C++11
    return kind;
}

const char* vk_name(VectorKind kind) {
    switch (kind) {
    case VK_SSE2: return "SSE2";
    case VK_AVX: return "AVX";
    case VK_NEON: return "NEON";
    default: return "scalar";
    }
}

bool vk_sqrt_u8_kind(VectorKind kind, const double* buf, uint64_t n, double scale, uint8_t* out) {
    switch (kind) {
    case VK_SCALAR: sqrt_u8_scalar(buf, n, scale, out); return true;
#if defined(VK_HAVE_X86)
    case VK_SSE2: sqrt_u8_sse2(buf, n, scale, out); return true;
    case VK_AVX:
        if (vk_best() != VK_AVX) return false;
        sqrt_u8_avx(buf, n, scale, out);
        return true;
#endif
#if defined(VK_HAVE_NEON)
    case VK_NEON: sqrt_u8_neon(buf, n, scale, out); return true;
#endif
    default: return false;
    }
}

void vk_sqrt_u8(const double* buf, uint64_t n, double scale, uint8_t* out) {
    vk_sqrt_u8_kind(vk_best(), buf, n, scale, out);
}

bool vk_dot_kind(VectorKind kind, const double* a, const double* b, uint32_t n, double* out) {
    switch (kind) {
    case VK_SCALAR: *out = dot_scalar(a, b, n); return true;
#if defined(VK_HAVE_X86)
    case VK_SSE2: *out = dot_sse2(a, b, n); return true;
    case VK_AVX:
        if (vk_best() != VK_AVX) return false;
        *out = dot_avx(a, b, n);
        return true;
#endif
#if defined(VK_HAVE_NEON)
    case VK_NEON: *out = dot_neon(a, b, n); return true;
#endif
    default: return false;
    }
}

namespace {
typedef double (*DotFn)(const double*, const double*, uint32_t);
DotFn dot_choice() {
    switch (vk_best()) {
#if defined(VK_HAVE_X86)
    case VK_AVX: return dot_avx;
    case VK_SSE2: return dot_sse2;
#endif
#if defined(VK_HAVE_NEON)
    case VK_NEON: return dot_neon;
#endif
    default: return dot_scalar;
    }
}
}  // namespace

double vk_dot(const double* a, const double* b, uint32_t n) {
    static const DotFn fn = dot_choice();  // once; thread-safe since C++11, and nothing allocates
    return fn(a, b, n);
}

VkFirKind vk_fir_best() {
    static const VkFirKind kind = detect_fir();  // once; thread-safe since C++11
    return kind;
}

const char* vk_fir_name(VkFirKind kind) {
    switch (kind) {
    case VKF_SSE2: return "SSE2";
    case VKF_AVX: return "AVX";
    case VKF_AVX_FMA: return "AVX with FMA";
    case VKF_NEON: return "NEON with FMA";
    default: return "scalar";
    }
}

bool vk_fir_block_kind(VkFirKind kind, const double* h, uint32_t L, const double* x, double* y, uint32_t n) {
    switch (kind) {
    case VKF_SCALAR: fir_scalar(h, L, x, y, n); return true;
#if defined(VK_HAVE_X86)
    case VKF_SSE2: fir_sse2(h, L, x, y, n); return true;
    case VKF_AVX:
        if (vk_best() != VK_AVX) return false;
        fir_avx(h, L, x, y, n);
        return true;
    case VKF_AVX_FMA:
        if (vk_fir_best() != VKF_AVX_FMA) return false;
        fir_avx_fma(h, L, x, y, n);
        return true;
#endif
#if defined(VK_HAVE_NEON)
    case VKF_NEON: fir_neon(h, L, x, y, n); return true;
#endif
    default: return false;
    }
}

namespace {
typedef void (*FirFn)(const double*, uint32_t, const double*, double*, uint32_t);
FirFn fir_choice() {
    switch (vk_fir_best()) {
#if defined(VK_HAVE_X86)
    case VKF_AVX_FMA: return fir_avx_fma;
    case VKF_AVX: return fir_avx;
    case VKF_SSE2: return fir_sse2;
#endif
#if defined(VK_HAVE_NEON)
    case VKF_NEON: return fir_neon;
#endif
    default: return fir_scalar;
    }
}
}  // namespace

void vk_fir_block(const double* h, uint32_t L, const double* x, double* y, uint32_t n) {
    static const FirFn fn = fir_choice();  // once; thread-safe since C++11, and nothing allocates
    fn(h, L, x, y, n);
}

bool vk_xspec_accumulate_kind(VectorKind kind, const double* xs, const double* ys, double* gxx, double* gyy,
                              double* gxy, uint32_t bins, double w, bool replace) {
    switch (kind) {
    case VK_SCALAR: xspec_scalar(xs, ys, gxx, gyy, gxy, bins, w, replace); return true;
#if defined(VK_HAVE_X86)
    case VK_SSE2: xspec_sse2(xs, ys, gxx, gyy, gxy, bins, w, replace); return true;
    case VK_AVX:
        if (vk_best() != VK_AVX) return false;
        xspec_avx(xs, ys, gxx, gyy, gxy, bins, w, replace);
        return true;
#endif
#if defined(VK_HAVE_NEON)
    case VK_NEON: xspec_neon(xs, ys, gxx, gyy, gxy, bins, w, replace); return true;
#endif
    default: return false;
    }
}

namespace {
typedef void (*XspecFn)(const double*, const double*, double*, double*, double*, uint32_t, double, bool);
XspecFn xspec_choice() {
    switch (vk_best()) {
#if defined(VK_HAVE_X86)
    case VK_AVX: return xspec_avx;
    case VK_SSE2: return xspec_sse2;
#endif
#if defined(VK_HAVE_NEON)
    case VK_NEON: return xspec_neon;
#endif
    default: return xspec_scalar;
    }
}
}  // namespace

void vk_xspec_accumulate(const double* xs, const double* ys, double* gxx, double* gyy, double* gxy, uint32_t bins,
                         double w, bool replace) {
    static const XspecFn fn = xspec_choice();  // once; thread-safe since C++11, and nothing allocates
    fn(xs, ys, gxx, gyy, gxy, bins, w, replace);
}
