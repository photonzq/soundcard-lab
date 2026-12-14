// FIR kernel variants for the sound-card engine's direct-form FIR (plan Section 64): the time per output frame and the
// error against an exact reference, on this computer. Variants: the plain loop; the engine's AVX kernel (two
// accumulators, separate multiply and add); two (in the FMA variants' loop, which ends differently), four and eight
// accumulators, without and with FMA; AVX-512 with FMA; the linear-phase fold (half the multiplies) with FMA; and 32
// outputs per pass ("outer product": each tap broadcast once, eight accumulators of four outputs), without and with
// FMA, as a block of frames would allow. Timing as engine/diagnostics/simd_checks
// --time: a window sliding over a history, 4096 outputs, the median of 7 runs after a warm-up run.
//
// Stand-alone; it needs only an x86-64 compiler with the AVX, FMA and AVX-512 intrinsics. Built from a Developer
// PowerShell with MSVC (19.52 for the results in performance_review.md, "The FIR filters' arithmetic"):
//   cl /nologo /O2 /std:c++17 /EHsc notes/framework/scripts_archive/fir_speed/bench_fir.cpp /Fe:bench_fir.exe
// and run five times, each run's output into notes/framework/research_records/fir_speed/bench_run_<i>.txt; then
// bench_medians.py beside this file gives the medians. The processor needs AVX2 and FMA (the fold and the 32-output
// kernel use them unconditionally); the AVX-512 variant is skipped where the processor or the system lacks it.
#include <immintrin.h>
#include <intrin.h>

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <string_view>
#include <utility>
#include <vector>

typedef double (*Dot)(const double*, const double*, uint32_t);

static double dot_plain(const double* a, const double* b, uint32_t n) {
    double s = 0.0;
    for (uint32_t i = 0; i < n; ++i) s += a[i] * b[i];
    return s;
}

static double hsum(__m256d v) {
    __m128d lo = _mm256_castpd256_pd128(v), hi = _mm256_extractf128_pd(v, 1);
    lo = _mm_add_pd(lo, hi);
    return _mm_cvtsd_f64(_mm_add_sd(lo, _mm_unpackhi_pd(lo, lo)));
}

static double dot_avx2acc(const double* a, const double* b, uint32_t n) {  // the engine's kernel
    __m256d s0 = _mm256_setzero_pd(), s1 = _mm256_setzero_pd();
    uint32_t i = 0;
    for (; i + 8 <= n; i += 8) {
        s0 = _mm256_add_pd(s0, _mm256_mul_pd(_mm256_loadu_pd(a + i), _mm256_loadu_pd(b + i)));
        s1 = _mm256_add_pd(s1, _mm256_mul_pd(_mm256_loadu_pd(a + i + 4), _mm256_loadu_pd(b + i + 4)));
    }
    double s = hsum(_mm256_add_pd(s0, s1));
    for (; i < n; ++i) s += a[i] * b[i];
    _mm256_zeroupper();
    return s;
}

template <int K, bool FMA>
static double dot_avxk(const double* a, const double* b, uint32_t n) {
    __m256d s[K];
    for (int k = 0; k < K; ++k) s[k] = _mm256_setzero_pd();
    uint32_t i = 0;
    for (; i + 4 * K <= n; i += 4 * K)
        for (int k = 0; k < K; ++k) {
            const __m256d x = _mm256_loadu_pd(a + i + 4 * k), y = _mm256_loadu_pd(b + i + 4 * k);
            s[k] = FMA ? _mm256_fmadd_pd(x, y, s[k]) : _mm256_add_pd(s[k], _mm256_mul_pd(x, y));
        }
    for (; i + 4 <= n; i += 4) {
        const __m256d x = _mm256_loadu_pd(a + i), y = _mm256_loadu_pd(b + i);
        s[0] = FMA ? _mm256_fmadd_pd(x, y, s[0]) : _mm256_add_pd(s[0], _mm256_mul_pd(x, y));
    }
    for (int w = K; w > 1; w /= 2)
        for (int k = 0; k < w / 2; ++k) s[k] = _mm256_add_pd(s[k], s[k + w / 2]);
    double r = hsum(s[0]);
    for (; i < n; ++i) r += a[i] * b[i];
    _mm256_zeroupper();
    return r;
}

static double dot_avx512_4acc(const double* a, const double* b, uint32_t n) {
    __m512d s0 = _mm512_setzero_pd(), s1 = _mm512_setzero_pd(), s2 = _mm512_setzero_pd(), s3 = _mm512_setzero_pd();
    uint32_t i = 0;
    for (; i + 32 <= n; i += 32) {
        s0 = _mm512_fmadd_pd(_mm512_loadu_pd(a + i), _mm512_loadu_pd(b + i), s0);
        s1 = _mm512_fmadd_pd(_mm512_loadu_pd(a + i + 8), _mm512_loadu_pd(b + i + 8), s1);
        s2 = _mm512_fmadd_pd(_mm512_loadu_pd(a + i + 16), _mm512_loadu_pd(b + i + 16), s2);
        s3 = _mm512_fmadd_pd(_mm512_loadu_pd(a + i + 24), _mm512_loadu_pd(b + i + 24), s3);
    }
    for (; i + 8 <= n; i += 8) s0 = _mm512_fmadd_pd(_mm512_loadu_pd(a + i), _mm512_loadu_pd(b + i), s0);
    double r = _mm512_reduce_add_pd(_mm512_add_pd(_mm512_add_pd(s0, s1), _mm512_add_pd(s2, s3)));
    for (; i < n; ++i) r += a[i] * b[i];
    _mm256_zeroupper();
    return r;
}

// The linear-phase fold: h symmetric, sum over k < L/2 of h[k] (x[k] + x[L-1-k]) plus the middle tap, four FMA
// accumulators, the mirrored history read backwards (a reversing permute per vector).
static double dot_fold_fma(const double* h, const double* x, uint32_t n) {
    const uint32_t half = n / 2;
    __m256d s[4] = {_mm256_setzero_pd(), _mm256_setzero_pd(), _mm256_setzero_pd(), _mm256_setzero_pd()};
    uint32_t k = 0;
    for (; k + 16 <= half; k += 16)
        for (int j = 0; j < 4; ++j) {
            const uint32_t q = k + 4 * j;
            const __m256d fwd = _mm256_loadu_pd(x + q);
            const __m256d rev = _mm256_permute4x64_pd(_mm256_loadu_pd(x + n - 4 - q), 0x1B);
            s[j] = _mm256_fmadd_pd(_mm256_loadu_pd(h + q), _mm256_add_pd(fwd, rev), s[j]);
        }
    double r = hsum(_mm256_add_pd(_mm256_add_pd(s[0], s[1]), _mm256_add_pd(s[2], s[3])));
    for (; k < half; ++k) r += h[k] * (x[k] + x[n - 1 - k]);
    if (n & 1) r += h[half] * x[half];
    _mm256_zeroupper();
    return r;
}

// 32 outputs per pass: y[t] = sum_k h[k] x[t - k] for t = t0 .. t0+31, from a signal array; each tap broadcast once and
// multiplied into eight accumulators of four outputs.
template <bool FMA>
static void block32(const double* h, uint32_t L, const double* sig, uint64_t t0, double* y) {
    __m256d acc[8];
    for (int j = 0; j < 8; ++j) acc[j] = _mm256_setzero_pd();
    for (uint32_t k = 0; k < L; ++k) {
        const __m256d hk = _mm256_broadcast_sd(h + k);
        const double* p = sig + t0 - k;
        for (int j = 0; j < 8; ++j) {
            const __m256d x = _mm256_loadu_pd(p + 4 * j);
            acc[j] = FMA ? _mm256_fmadd_pd(hk, x, acc[j]) : _mm256_add_pd(acc[j], _mm256_mul_pd(hk, x));
        }
    }
    for (int j = 0; j < 8; ++j) _mm256_storeu_pd(y + 4 * j, acc[j]);
    _mm256_zeroupper();
}

static void block32_fma(const double* h, uint32_t L, const double* sig, uint64_t t0, double* y) {
    __m256d acc[8];
    for (int j = 0; j < 8; ++j) acc[j] = _mm256_setzero_pd();
    for (uint32_t k = 0; k < L; ++k) {
        const __m256d hk = _mm256_broadcast_sd(h + k);
        const double* p = sig + t0 - k;
        for (int j = 0; j < 8; ++j) acc[j] = _mm256_fmadd_pd(hk, _mm256_loadu_pd(p + 4 * j), acc[j]);
    }
    for (int j = 0; j < 8; ++j) _mm256_storeu_pd(y + 4 * j, acc[j]);
    _mm256_zeroupper();
}

static bool cpu_has(int leaf, int reg, int bit) {
    int r[4];
    __cpuidex(r, leaf, 0);
    return (r[reg] >> bit) & 1;
}

template <class F>
static double ns_per(size_t iterations, F fn) {
    double times[7];
    fn();
    for (double& ns : times) {
        const auto start = std::chrono::steady_clock::now();
        for (size_t i = 0; i < iterations; ++i) fn();
        ns = std::chrono::duration<double, std::nano>(std::chrono::steady_clock::now() - start).count() / iterations;
    }
    std::sort(times, times + 7);
    return times[3];
}

int main() {
    const bool fma = cpu_has(1, 2, 12), avx512 = cpu_has(7, 1, 16) && ((_xgetbv(0) & 0xE6) == 0xE6);
    std::printf("FMA %s, AVX-512F %s\n", fma ? "yes" : "no", avx512 ? "yes" : "no");
    struct V {
        const char* name;
        Dot f;
        bool need512;
    };
    const V vars[] = {{"plain loop", dot_plain, false},
                      {"AVX, 2 acc (engine)", dot_avx2acc, false},
                      {"AVX, 2 acc, FMA's loop", dot_avxk<2, false>, false},
                      {"AVX, 4 acc", dot_avxk<4, false>, false},
                      {"AVX, 8 acc", dot_avxk<8, false>, false},
                      {"AVX+FMA, 2 acc", dot_avxk<2, true>, false},
                      {"AVX+FMA, 4 acc", dot_avxk<4, true>, false},
                      {"AVX+FMA, 8 acc", dot_avxk<8, true>, false},
                      {"AVX-512+FMA, 4 acc", dot_avx512_4acc, true}};
    uint64_t r = 12345;
    auto rnd = [&] { r = r * 6364136223846793005ULL + 1442695040888963407ULL; return double(int64_t(r >> 11) - (int64_t(1) << 52)) / double(int64_t(1) << 52); };
    for (uint32_t taps : {31u, 255u, 1023u, 4095u}) {
        const uint32_t outs = 4096;
        std::vector<double> t(taps), hist(2 * taps + outs + 64);
        for (auto& v : hist) v = rnd();
        for (uint32_t i = 0; i < taps; ++i) t[i] = rnd() / taps;
        std::vector<double> sym(taps);  // a symmetric FIR for the fold
        for (uint32_t i = 0; i < taps; ++i) sym[i] = t[std::min(i, taps - 1 - i)];
        // exact references for window 0 (long double holds the same 64-bit mantissa on MSVC, so use a two-sum)
        auto exact = [&](const double* a, const double* b) {
            double s = 0, c = 0, mag = 0;
            for (uint32_t i = 0; i < taps; ++i) {
                double p = a[i] * b[i];
                double pe = std::fma(a[i], b[i], -p);  // the product's rounding error
                double y = s + p, z = y - s;
                c += (s - (y - z)) + (p - z) + pe;
                s = y;
                mag += std::fabs(p);
            }
            return std::make_pair(s + c, mag);
        };
        std::printf("\n%u taps\n", taps);
        for (const V& v : vars) {
            if ((v.need512 && !avx512) || (!fma && std::string_view(v.name).find("FMA") != std::string_view::npos)) continue;
            double acc = 0, worst = 0;
            for (uint32_t k = 0; k < 64; ++k) {
                const auto ref = exact(t.data(), hist.data() + 7 * k);
                worst = std::max(worst, std::fabs(v.f(t.data(), hist.data() + 7 * k, taps) - ref.first) / ref.second);
            }
            const double ns = ns_per(64, [&] {
                for (uint32_t k = 0; k < outs; ++k) acc += v.f(t.data(), hist.data() + k, taps);
            }) / outs;
            std::printf("  %-22s %8.2f ns/frame  error %.2e of sum|ab|  (checksum %.6g)\n", v.name, ns, worst, acc);
        }
        {  // the fold, on the symmetric FIR
            double acc = 0, worst = 0;
            for (uint32_t k = 0; k < 64; ++k) {
                const auto ref = exact(sym.data(), hist.data() + 7 * k);
                worst = std::max(worst, std::fabs(dot_fold_fma(sym.data(), hist.data() + 7 * k, taps) - ref.first) / ref.second);
            }
            const double ns = ns_per(64, [&] {
                for (uint32_t k = 0; k < outs; ++k) acc += dot_fold_fma(sym.data(), hist.data() + k, taps);
            }) / outs;
            const double ref_ns = ns_per(64, [&] {
                for (uint32_t k = 0; k < outs; ++k) acc += dot_avxk<4, true>(sym.data(), hist.data() + k, taps);
            }) / outs;
            std::printf("  %-22s %8.2f ns/frame  error %.2e of sum|ab|  (same FIR unfolded, FMA 4 acc: %.2f ns)\n",
                        "fold + FMA, 4 acc", ns, worst, ref_ns);
        }
        {  // 32 outputs per pass, over a signal array
            std::vector<double> sig(outs + taps + 64), y(outs);
            for (auto& v : sig) v = rnd();
            double worst = 0;
            for (uint64_t t0 = taps; t0 + 32 <= outs + taps && t0 < taps + 256; t0 += 32) {
                block32_fma(t.data(), taps, sig.data(), t0, y.data());
                for (int j = 0; j < 32; ++j) {
                    std::vector<double> win(taps);
                    for (uint32_t k = 0; k < taps; ++k) win[k] = sig[t0 + j - k];
                    const auto ref = exact(t.data(), win.data());
                    worst = std::max(worst, std::fabs(y[j] - ref.first) / ref.second);
                }
            }
            double acc = 0;
            const double ns = ns_per(16, [&] {
                for (uint64_t t0 = taps; t0 + 32 <= outs + taps; t0 += 32) {
                    block32_fma(t.data(), taps, sig.data(), t0, y.data());
                    acc += y[0];
                }
            }) / outs;
            std::printf("  %-22s %8.2f ns/frame  error %.2e of sum|ab|  (checksum %.6g)\n", "32 outputs/pass, FMA", ns,
                        worst, acc);
            const double ns_nofma = ns_per(16, [&] {
                for (uint64_t t0 = taps; t0 + 32 <= outs + taps; t0 += 32) {
                    block32<false>(t.data(), taps, sig.data(), t0, y.data());
                    acc += y[0];
                }
            }) / outs;
            const double ns_fma2 = ns_per(16, [&] {
                for (uint64_t t0 = taps; t0 + 32 <= outs + taps; t0 += 32) {
                    block32<true>(t.data(), taps, sig.data(), t0, y.data());
                    acc += y[0];
                }
            }) / outs;
            std::printf("  %-22s %8.2f ns/frame  (the same with FMA, timed again: %.2f ns)\n", "32 outputs/pass, no FMA",
                        ns_nofma, ns_fma2);
        }
    }
    return 0;
}
