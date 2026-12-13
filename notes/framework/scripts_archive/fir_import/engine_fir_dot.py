"""The FIRs' sums with the processor's vector instructions (plan Section 64, the cost of any taps): vk_dot in
vector_kernels (the plain loop, SSE2, AVX chosen at run time, NEON), used by the generator's streaming FIR
(gf_stream_run) and the input filter's FIR; simd_checks compares every kind with the plain loop and times them at 31 to
4095 taps. Run once from the repository's root; refuses if an anchor is missing."""

import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")


def patch(rel, pairs):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        if s.count(a) != 1:
            raise SystemExit(f"{rel}: anchor found {s.count(a)} times: {a[:70]!r}")
        s = s.replace(a, b)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("patched", rel)


patch("engine/src/vector_kernels.h", [
    ("""// The kind vk_sqrt_u8 uses on this processor, and a kind's name.""",
     """// The FIRs' sum (gen_filter.cpp, gf_stream_run; input_filter.cpp, the FIR; plan Section 64): sum over i < n of
// a[i] b[i] in double. The vector kinds keep four (SSE2, NEON) or eight (AVX) partial sums, without fused multiply-adds,
// so their result differs from the plain loop's only by rounding, at most about n eps times the sum of |a[i] b[i]|.
double vk_dot(const double* a, const double* b, uint32_t n);
// The same with the given kind, for the checks and the benchmark: false when this processor or build has no such kind.
bool vk_dot_kind(VectorKind kind, const double* a, const double* b, uint32_t n, double* out);

// The kind vk_sqrt_u8 uses on this processor, and a kind's name."""),
])

patch("engine/src/vector_kernels.cpp", [
    ("""VectorKind detect() {""",
     """// ---- the FIRs' sum (plan Section 64) -------------------------------------------------------------------------------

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

VectorKind detect() {"""),
    ("""void vk_sqrt_u8(const double* buf, uint64_t n, double scale, uint8_t* out) {
    vk_sqrt_u8_kind(vk_best(), buf, n, scale, out);
}""",
     """void vk_sqrt_u8(const double* buf, uint64_t n, double scale, uint8_t* out) {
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
}"""),
])

patch("engine/src/gen_filter.cpp", [
    ("""        const double* h = s->hist + s->pos;  // h[m] = x[n - m]
        double y = 0.0;
        for (uint32_t m = 0; m < L; ++m) y += s->fir[m] * h[m];
        x = y;""",
     """        const double* h = s->hist + s->pos;  // h[m] = x[n - m]
        x = vk_dot(s->fir, h, L);  // with the processor's vector instructions (plan Section 64)"""),
])
patch("engine/src/input_filter.cpp", [
    ("""        const double* h = s->hist + s->pos;  // h[k] = x[t - k]
        double y = 0.0;
        for (uint32_t k = 0; k < n; ++k) y += s->taps[k] * h[k];
        x = y;""",
     """        const double* h = s->hist + s->pos;  // h[k] = x[t - k]
        x = vk_dot(s->taps, h, n);  // with the processor's vector instructions (plan Section 64)"""),
])

patch("engine/src/gen_filter.cpp", [
    ("""#include "nco.h"
""", """#include "nco.h"
#include "vector_kernels.h"
"""),
])

patch("engine/src/input_filter.cpp", [
    ("""#include <thread>
""", """#include <thread>

#include "vector_kernels.h"
"""),
])
