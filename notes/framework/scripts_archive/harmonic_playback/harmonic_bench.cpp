// The harmonic playback's sum, Re(sum_{k=1..K} C_k z^k) with z = exp(i phi), timed as generator.cpp's harmonic_value
// evaluates it, by one Horner chain, against M interleaved chains (framework_plan.md, Section 133): with k = r + jM,
// r = 1..M, the sum is sum_r z^r A_r with A_r = sum_j C_{r+jM} w^j, w = z^M, each A_r by its own Horner chain in w, so
// that the M chains do not wait for each other. Random coefficients, a fixed frequency, a frame at a time as the
// render thread plays them; the time per harmonic and frame, and the largest difference from a long double reference
// relative to the sum of |C_k|. Standalone; build as the engine's release build does (g++ -O3, no -march):
//   g++ -O3 -std=c++20 -o harmonic_bench harmonic_bench.cpp
// Arguments: none. Prints one row per method and K.
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <random>
#include <vector>

static double horner1(const double* c, uint32_t K, double zr, double zi) {
    double ar = 0.0, ai = 0.0;
    for (uint32_t k = K; k >= 1; --k) {
        const double cr = c[2 * (k - 1)], ci = c[2 * (k - 1) + 1];
        const double tr = ar * zr - ai * zi + cr, ti = ar * zi + ai * zr + ci;
        ar = tr;
        ai = ti;
    }
    return ar * zr - ai * zi;
}

template <uint32_t M>
static double hornerM(const double* c, uint32_t K, double zr, double zi) {
    // z^1 .. z^M by multiplication, w = z^M
    double pr[M], pi[M];
    pr[0] = zr;
    pi[0] = zi;
    for (uint32_t r = 1; r < M; ++r) {
        pr[r] = pr[r - 1] * zr - pi[r - 1] * zi;
        pi[r] = pr[r - 1] * zi + pi[r - 1] * zr;
    }
    const double wr = pr[M - 1], wi = pi[M - 1];
    double ar[M] = {}, ai[M] = {};
    const uint32_t J = (K + M - 1) / M;  // terms of the longest chain
    for (uint32_t j = J; j >= 1; --j) {
        for (uint32_t r = 1; r <= M; ++r) {
            const uint32_t k = r + (j - 1) * M;
            const double cr = k <= K ? c[2 * (k - 1)] : 0.0, ci = k <= K ? c[2 * (k - 1) + 1] : 0.0;
            const double tr = ar[r - 1] * wr - ai[r - 1] * wi + cr, ti = ar[r - 1] * wi + ai[r - 1] * wr + ci;
            ar[r - 1] = tr;
            ai[r - 1] = ti;
        }
    }
    double s = 0.0;
    for (uint32_t r = 0; r < M; ++r) s += ar[r] * pr[r] - ai[r] * pi[r];
    return s;
}

static long double reference(const double* c, uint32_t K, long double phi) {
    long double s = 0.0L;
    for (uint32_t k = 1; k <= K; ++k) s += c[2 * (k - 1)] * cosl(k * phi) - c[2 * (k - 1) + 1] * sinl(k * phi);
    return s;
}

int main() {
    const double fs = 192000.0;
    std::mt19937_64 rng(7);
    std::uniform_real_distribution<double> u(-1.0, 1.0);
    std::vector<double> c(2 * 2047);
    double l1 = 0.0;
    for (size_t i = 0; i < c.size(); ++i) c[i] = u(rng) / (1.0 + static_cast<double>(i / 2));
    std::printf("method      K   ns per harmonic and frame   largest difference / sum |C|\n");
    for (uint32_t K : {864u, 1728u, 2047u}) {
        l1 = 0.0;
        for (uint32_t k = 0; k < K; ++k) l1 += std::hypot(c[2 * k], c[2 * k + 1]);
        const double f = 0.45 * fs / K;  // the frequency whose harmonics below 0.45 fs are K
        const uint32_t frames = 192000;  // one second of frames at 192 kHz
        auto run = [&](const char* name, double (*fn)(const double*, uint32_t, double, double)) {
            double sink = 0.0;
            const auto t0 = std::chrono::steady_clock::now();
            for (uint32_t n = 0; n < frames; ++n) {
                const double phi = 2.0 * M_PI * std::fmod(f * n / fs, 1.0);
                sink += fn(c.data(), K, std::cos(phi), std::sin(phi));
            }
            const double s = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
            double worst = 0.0;
            for (uint32_t n = 0; n < frames; n += 997) {
                const long double phil = 2.0L * 3.141592653589793238462643383279502884L * fmodl(f * n / fs, 1.0L);
                const double phi = static_cast<double>(phil);
                const double v = fn(c.data(), K, std::cos(phi), std::sin(phi));
                worst = std::fmax(worst, std::fabs(static_cast<double>(static_cast<long double>(v) -
                                                                       reference(c.data(), K, phil))));
            }
            std::printf("%-8s %5u   %8.3f                    %.3g   (sink %.3g)\n", name, K, 1e9 * s / (frames * K),
                        worst / l1, sink);
        };
        run("chain 1", horner1);
        run("chains 2", hornerM<2>);
        run("chains 4", hornerM<4>);
        run("chains 8", hornerM<8>);
    }
    return 0;
}
