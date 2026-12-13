// Loops written with vector instructions: see vector_kernels.h.
#include "vector_kernels.h"

#include <cmath>

#if defined(__x86_64__) || defined(_M_X64)
#define VK_HAVE_X86 1
#include <immintrin.h>
#if defined(_MSC_VER) && !defined(__clang__)
#include <intrin.h>
#define VK_TARGET_AVX  // MSVC accepts explicit AVX instructions without /arch:AVX
#else
#define VK_TARGET_AVX __attribute__((target("avx")))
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
inline __m128i pack16(__m128i a, __m128i b, __m128i c, __m128i d) {
    return _mm_packus_epi16(_mm_packs_epi32(a, b), _mm_packs_epi32(c, d));
}

// Two values: s = buf * scale held in [0, 1] (max, then min), then 255 sqrt(s) + 0.5 truncated, as the plain loop: a
// value s <= 0 gives sqrt(0) = 0, 0.5, truncated 0, the plain loop's 0.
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
VK_TARGET_AVX inline __m256 eight_avx(const double* q, __m256d k) {
    const __m128 lo = _mm256_cvtpd_ps(_mm256_mul_pd(_mm256_loadu_pd(q), k));
    const __m128 hi = _mm256_cvtpd_ps(_mm256_mul_pd(_mm256_loadu_pd(q + 4), k));
    __m256 x = _mm256_insertf128_ps(_mm256_castps128_ps256(lo), hi, 1);
    x = _mm256_min_ps(_mm256_max_ps(x, _mm256_setzero_ps()), _mm256_set1_ps(1.0f));
    return _mm256_add_ps(_mm256_mul_ps(_mm256_sqrt_ps(x), _mm256_set1_ps(255.0f)), _mm256_set1_ps(0.5f));
}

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
#endif

#if defined(VK_HAVE_NEON)
// Two vectors of two doubles at a time: held in [0, 1], 255 sqrt(s) + 0.5 truncated toward zero (FCVTZS), narrowed
// to four 32-bit integers.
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

// ---- the FIRs' sum (plan Section 63) -------------------------------------------------------------------------------

double dot_scalar(const double* a, const double* b, uint32_t n) {
    double s = 0.0;
    for (uint32_t i = 0; i < n; ++i) s += a[i] * b[i];
    return s;
}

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
