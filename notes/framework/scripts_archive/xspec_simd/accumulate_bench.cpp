// The cross-spectrum's accumulation (engine/src/xspectrum.cpp, accumulate; framework_plan.md, Section 182) timed as MSVC
// builds it, against two vector forms written for this comparison: SSE2, two bins a vector, and AVX, four. The plain
// form is the engine's loop copied word for word, with the members of XSpectrum it reads, so that the compiler sees
// the same loop it sees in the engine. The vector forms perform each bin's operations in the plain loop's order,
// without fused multiply-adds, so that they must give its bits exactly: checked first, on random spectra, for the first
// segment (replace) and the running and exponential means, at every length here, before anything is timed.
// Prints, for each transform length N (bins = N/2 + 1): the time of one call of each form, its time per bin, and the
// share of one core it takes in the external mode's free run at 48 kHz and 192 kHz, where a segment comes every
// N/2 frames (hop = N/2, engine/src/fra_run.cpp), that is fs / (N/2) calls a second.
// Build and run: accumulate_bench_msvc.cmd <repository root> <scratch folder>
#include <immintrin.h>
#include <intrin.h>  // __cpuid, _xgetbv

#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>

enum AvgMode { AVG_NONE = 0, AVG_LINEAR = 1, AVG_EXPONENTIAL = 2 };
struct Config {
    uint32_t nfft;
    AvgMode average;
    uint32_t average_count;
};
struct S {  // the members accumulate() reads, as XSpectrum holds them
    Config cfg;
    double* xs;
    double* ys;
    double* gxx;
    double* gyy;
    double* gxy;
    uint64_t segments;
};

// engine/src/xspectrum.cpp at 1938ebfd, accumulate(), lines 111 to 134, word for word
__declspec(noinline) static void accumulate(S* s) {
    const uint32_t bins = s->cfg.nfft / 2 + 1;
    double w = 1.0 / static_cast<double>(s->segments + 1);
    if (s->cfg.average == AVG_EXPONENTIAL && s->cfg.average_count > 0 && s->segments + 1 > s->cfg.average_count)
        w = 1.0 / s->cfg.average_count;
    const bool replace = s->cfg.average == AVG_NONE || s->segments == 0;
    for (uint32_t k = 0; k < bins; ++k) {
        double xr = s->xs[2 * k], xi = s->xs[2 * k + 1], yr = s->ys[2 * k], yi = s->ys[2 * k + 1];
        double pxx = xr * xr + xi * xi, pyy = yr * yr + yi * yi;
        double cr = xr * yr + xi * yi, ci = xr * yi - xi * yr;
        if (replace) {
            s->gxx[k] = pxx, s->gyy[k] = pyy, s->gxy[2 * k] = cr, s->gxy[2 * k + 1] = ci;
        } else {
            s->gxx[k] += (pxx - s->gxx[k]) * w;
            s->gyy[k] += (pyy - s->gyy[k]) * w;
            s->gxy[2 * k] += (cr - s->gxy[2 * k]) * w;
            s->gxy[2 * k + 1] += (ci - s->gxy[2 * k + 1]) * w;
        }
    }
    if (s->cfg.average == AVG_NONE) s->segments = 1;
    else ++s->segments;
}

// The weight and the replace flag as accumulate() sets them, and its segment count after it.
static void weight_of(const S* s, double* w, bool* replace) {
    *w = 1.0 / static_cast<double>(s->segments + 1);
    if (s->cfg.average == AVG_EXPONENTIAL && s->cfg.average_count > 0 && s->segments + 1 > s->cfg.average_count)
        *w = 1.0 / s->cfg.average_count;
    *replace = s->cfg.average == AVG_NONE || s->segments == 0;
}
static void count(S* s) {
    if (s->cfg.average == AVG_NONE) s->segments = 1;
    else ++s->segments;
}

static inline void tail(const S* s, uint32_t k, double w, bool replace) {  // one bin, the plain loop's operations
    const double xr = s->xs[2 * k], xi = s->xs[2 * k + 1], yr = s->ys[2 * k], yi = s->ys[2 * k + 1];
    const double pxx = xr * xr + xi * xi, pyy = yr * yr + yi * yi;
    const double cr = xr * yr + xi * yi, ci = xr * yi - xi * yr;
    if (replace) {
        s->gxx[k] = pxx, s->gyy[k] = pyy, s->gxy[2 * k] = cr, s->gxy[2 * k + 1] = ci;
    } else {
        s->gxx[k] += (pxx - s->gxx[k]) * w;
        s->gyy[k] += (pyy - s->gyy[k]) * w;
        s->gxy[2 * k] += (cr - s->gxy[2 * k]) * w;
        s->gxy[2 * k + 1] += (ci - s->gxy[2 * k + 1]) * w;
    }
}

// SSE2: two bins a vector. The spectra are split into their real and imaginary parts by UNPCKLPD and UNPCKHPD; the
// cross-spectrum's new real and imaginary parts are put back side by side the same way, so that its average runs in
// G_xy's own layout. Each lane performs the plain loop's operations in its order.
__declspec(noinline) static void accumulate_sse2(S* s) {
    const uint32_t bins = s->cfg.nfft / 2 + 1;
    double w;
    bool replace;
    weight_of(s, &w, &replace);
    const double *xs = s->xs, *ys = s->ys;
    double *gxx = s->gxx, *gyy = s->gyy, *gxy = s->gxy;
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
        const __m128d c0 = _mm_unpacklo_pd(cr, ci), c1 = _mm_unpackhi_pd(cr, ci);  // (cr, ci) of bin k, of bin k + 1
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
    for (; k < bins; ++k) tail(s, k, w, replace);
    count(s);
}

// AVX: four bins a vector. VPERM2F128 gathers bins k and k + 2 into one vector and k + 1 and k + 3 into the other, so
// that UNPCKLPD and UNPCKHPD, which act within each 128-bit half, give the real and imaginary parts in bin order; the
// cross-spectrum goes back by the same two steps in reverse.
__declspec(noinline) static void accumulate_avx(S* s) {
    const uint32_t bins = s->cfg.nfft / 2 + 1;
    double w;
    bool replace;
    weight_of(s, &w, &replace);
    const double *xs = s->xs, *ys = s->ys;
    double *gxx = s->gxx, *gyy = s->gyy, *gxy = s->gxy;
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
        const __m256d lo = _mm256_unpacklo_pd(cr, ci), hi = _mm256_unpackhi_pd(cr, ci);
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
    _mm256_zeroupper();
    for (; k < bins; ++k) tail(s, k, w, replace);
    count(s);
}

struct Arrays {
    std::vector<double> xs, ys, gxx, gyy, gxy;
    explicit Arrays(uint32_t n) : xs(n + 2), ys(n + 2), gxx(n / 2 + 1), gyy(n / 2 + 1), gxy(n + 2) {}
};

static uint64_t rng = 0x9E3779B97F4A7C15ULL;
static double uniform() {  // in [-1, 1)
    rng = rng * 6364136223846793005ULL + 1442695040888963407ULL;
    return static_cast<double>(static_cast<int64_t>(rng >> 11)) / 4503599627370496.0 - 1.0;
}

static S bind(Arrays& a, uint32_t n, AvgMode mode, uint32_t count_) {
    return S{{n, mode, count_}, a.xs.data(), a.ys.data(), a.gxx.data(), a.gyy.data(), a.gxy.data(), 0};
}

// Twelve segments of random spectra into all three forms, the mode and count given: every output bit the same.
static bool same_bits(uint32_t n, AvgMode mode, uint32_t count_) {
    Arrays a(n), b(n), c(n);
    S sa = bind(a, n, mode, count_), sb = bind(b, n, mode, count_), sc = bind(c, n, mode, count_);
    for (int seg = 0; seg < 12; ++seg) {
        for (size_t i = 0; i < a.xs.size(); ++i) a.xs[i] = b.xs[i] = c.xs[i] = uniform() * 1e3;
        for (size_t i = 0; i < a.ys.size(); ++i) a.ys[i] = b.ys[i] = c.ys[i] = uniform() * 1e-3;
        accumulate(&sa);
        accumulate_sse2(&sb);
        accumulate_avx(&sc);
    }
    const auto eq = [](const std::vector<double>& u, const std::vector<double>& v) {
        return std::memcmp(u.data(), v.data(), u.size() * sizeof(double)) == 0;
    };
    return eq(a.gxx, b.gxx) && eq(a.gyy, b.gyy) && eq(a.gxy, b.gxy) && eq(a.gxx, c.gxx) && eq(a.gyy, c.gyy) &&
           eq(a.gxy, c.gxy) && sa.segments == sb.segments && sa.segments == sc.segments;
}

template <class F> static double ns_per_call(F fn, size_t iterations) {
    double t[7];
    fn();
    for (double& v : t) {
        const auto start = std::chrono::steady_clock::now();
        for (size_t i = 0; i < iterations; ++i) fn();
        v = std::chrono::duration<double, std::nano>(std::chrono::steady_clock::now() - start).count() / iterations;
    }
    std::sort(t, t + 7);
    return t[3];
}

int main() {
    int checked = 0;
    for (uint32_t n : {4u, 8u, 16u, 64u, 1024u, 4096u, 65536u, 262144u})
        for (auto [mode, cnt] : {std::pair{AVG_LINEAR, 0u}, std::pair{AVG_EXPONENTIAL, 4u}, std::pair{AVG_NONE, 0u}}) {
            if (!same_bits(n, mode, cnt)) {
                std::printf("FAIL: the vector forms differ from the plain loop at N = %u, mode %d\n", n, mode);
                return 1;
            }
            ++checked;
        }
    int cpu[4];
    __cpuid(cpu, 1);
    const bool avx = (cpu[2] & (1 << 28)) && (cpu[2] & (1 << 27)) && (_xgetbv(0) & 6) == 6;
    std::printf("the SSE2 and AVX forms equal the plain loop bit for bit in %d cases (AVX %s here)\n", checked,
                avx ? "present" : "ABSENT: its timings are not valid");
    std::printf("%8s %8s | %10s %10s %10s | %7s %7s %7s | %s\n", "N", "bins", "plain ns", "SSE2 ns", "AVX ns",
                "ns/bin", "SSE2", "AVX", "share of one core, plain / AVX, at 48 kHz and 192 kHz");
    for (uint32_t n : {1024u, 4096u, 16384u, 65536u, 262144u}) {
        Arrays a(n);
        for (double& v : a.xs) v = uniform();
        for (double& v : a.ys) v = uniform();
        S s = bind(a, n, AVG_LINEAR, 0);
        s.segments = 5;  // the averaging path
        const uint32_t bins = n / 2 + 1;
        const size_t it = std::max<size_t>(8, 200000000 / (size_t{bins} * 16));
        const double t0 = ns_per_call([&] { s.segments = 5; accumulate(&s); }, it);
        const double t1 = ns_per_call([&] { s.segments = 5; accumulate_sse2(&s); }, it);
        const double t2 = ns_per_call([&] { s.segments = 5; accumulate_avx(&s); }, it);
        // fs / (n / 2) calls a second; the share of one core = calls/s * ns per call * 1e-9
        const double c48 = 48000.0 / (n / 2), c192 = 192000.0 / (n / 2);
        std::printf("%8u %8u | %10.0f %10.0f %10.0f | %7.3f %7.3f %7.3f | %.4f%% / %.4f%%, %.4f%% / %.4f%%\n", n, bins,
                    t0, t1, t2, t0 / bins, t1 / bins, t2 / bins, 100 * c48 * t0 * 1e-9, 100 * c48 * t2 * 1e-9,
                    100 * c192 * t0 * 1e-9, 100 * c192 * t2 * 1e-9);
    }
    return 0;
}
