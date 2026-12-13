// What vectorising would give the engine's two inner loops that the profiles point at (performance_review.md, The
// engine on weak computers): the persistence picture's encoding (persistence.cpp, persist_encode: the brightest pixel,
// then 255 sqrt(hits / peak) per pixel) and the lock-in's oscillator (nco.h, nco_cos_sin_exact: cos and sin of the
// phase for every frame and demodulator). Each variant is timed on the same data and checked against the engine's own
// result. Built several times with different flags (engine_simd_bench.sh), so that the flags' share shows.
//   engine_simd_bench [WIDTH HEIGHT]
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>

static double now_s() {
    return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

// ---- the persistence picture --------------------------------------------------------------------------------------
// As the engine: double hits, a pass for the peak, then a pass with sqrt.
static void encode_engine(const double* buf, uint64_t px, double fade, uint8_t* out) {
    double peak = 0.0;
    for (uint64_t i = 0; i < px; ++i) peak = buf[i] > peak ? buf[i] : peak;
    if (!(peak > 0.0)) { std::memset(out, 0, px); return; }
    const double scale = fade / peak;
    for (uint64_t i = 0; i < px; ++i) {
        const double s = buf[i] * scale;
        out[i] = s > 0.0 ? static_cast<uint8_t>(255.0 * std::sqrt(s > 1.0 ? 1.0 : s) + 0.5) : 0;
    }
}

// The same result written so that a compiler can vectorise it: the peak as std::fmax-free max of a branchless select,
// the clamp with fmin/fmax, the square root in single precision (an 8-bit result needs no more), no branch per pixel.
static void encode_vector(const double* buf, uint64_t px, double fade, uint8_t* out) {
    double peak = 0.0;
    for (uint64_t i = 0; i < px; ++i) peak = (buf[i] > peak) ? buf[i] : peak;
    if (!(peak > 0.0)) { std::memset(out, 0, px); return; }
    const float scale = static_cast<float>(fade / peak);
    for (uint64_t i = 0; i < px; ++i) {
        float s = static_cast<float>(buf[i]) * scale;
        s = s < 0.0f ? 0.0f : (s > 1.0f ? 1.0f : s);
        out[i] = static_cast<uint8_t>(255.0f * std::sqrt(s) + 0.5f);
    }
}

// The peak kept as the hits are added (the engine would update it in persist_add), so that only the second pass runs.
static void encode_known_peak(const double* buf, uint64_t px, double fade, double peak, uint8_t* out) {
    const float scale = static_cast<float>(fade / peak);
    for (uint64_t i = 0; i < px; ++i) {
        float s = static_cast<float>(buf[i]) * scale;
        s = s < 0.0f ? 0.0f : (s > 1.0f ? 1.0f : s);
        out[i] = static_cast<uint8_t>(255.0f * std::sqrt(s) + 0.5f);
    }
}

// ---- the lock-in's oscillator ---------------------------------------------------------------------------------------
static constexpr double kTwoPi = 6.283185307179586476925286766559;
static inline double radians(uint64_t a) { return static_cast<double>(a) * (kTwoPi / 18446744073709551616.0); }

// As the engine: cos and sin of the exact phase, for every frame.
static double nco_exact(uint64_t phase, uint64_t step, uint64_t n, double* sink) {
    double acc = 0.0;
    for (uint64_t i = 0; i < n; ++i, phase += step) {
        const double p = radians(phase);
        acc += std::cos(p) * sink[i & 1023] - std::sin(p) * sink[(i + 7) & 1023];
    }
    return acc;
}

// A rotator: (c, s) times the step's (cos, sin) every frame, set again from the exact phase every 1024 frames so that
// rounding cannot accumulate.
static double nco_rotator(uint64_t phase, uint64_t step, uint64_t n, double* sink) {
    const double ws = radians(step), wc = std::cos(ws), wn = std::sin(ws);
    double acc = 0.0, c = 0.0, s = 0.0;
    for (uint64_t i = 0; i < n; ++i, phase += step) {
        if ((i & 1023) == 0) { const double p = radians(phase); c = std::cos(p); s = std::sin(p); }
        acc += c * sink[i & 1023] - s * sink[(i + 7) & 1023];
        const double c2 = c * wc - s * wn;
        s = s * wc + c * wn;
        c = c2;
    }
    return acc;
}

int main(int argc, char** argv) {
    const uint64_t w = argc > 2 ? std::strtoull(argv[1], nullptr, 10) : 1200;
    const uint64_t h = argc > 2 ? std::strtoull(argv[2], nullptr, 10) : 256;
    const uint64_t px = w * h;
    std::vector<double> hits(px);
    uint64_t r = 12345;
    double peak = 0.0;
    for (uint64_t i = 0; i < px; ++i) {  // a trace's band of hits with a sparse spread, as a noisy input gives
        r = r * 6364136223846793005ULL + 1442695040888963407ULL;
        const uint64_t y = i / w;
        hits[i] = (y > h / 3 && y < 2 * h / 3) ? static_cast<double>((r >> 33) % 400) : ((r >> 40) % 50 == 0 ? 1.0 : 0.0);
        peak = hits[i] > peak ? hits[i] : peak;
    }
    std::vector<uint8_t> a(px), b(px), c(px);
    const int reps = 200;
    double t0 = now_s();
    for (int k = 0; k < reps; ++k) encode_engine(hits.data(), px, 1.0, a.data());
    const double te = (now_s() - t0) / reps;
    t0 = now_s();
    for (int k = 0; k < reps; ++k) encode_vector(hits.data(), px, 1.0, b.data());
    const double tv = (now_s() - t0) / reps;
    t0 = now_s();
    for (int k = 0; k < reps; ++k) encode_known_peak(hits.data(), px, 1.0, peak, c.data());
    const double tk = (now_s() - t0) / reps;
    uint64_t diff_b = 0, diff_c = 0;
    for (uint64_t i = 0; i < px; ++i) {
        diff_b += a[i] != b[i];
        diff_c += a[i] != c[i];
    }
    std::printf("persistence picture %llux%llu: engine %.3f ms, vectorisable %.3f ms (%llu of %llu pixels differ by "
                "rounding), peak kept %.3f ms (%llu differ)\n",
                static_cast<unsigned long long>(w), static_cast<unsigned long long>(h), 1e3 * te, 1e3 * tv,
                static_cast<unsigned long long>(diff_b), static_cast<unsigned long long>(px), 1e3 * tk,
                static_cast<unsigned long long>(diff_c));

    std::vector<double> sink(1024);
    for (int i = 0; i < 1024; ++i) sink[i] = std::sin(0.01 * i);
    const uint64_t n = 4800000, step = 0x0123456789ABCDEFULL;
    t0 = now_s();
    const double e1 = nco_exact(0, step, n, sink.data());
    const double tn = (now_s() - t0) / n;
    t0 = now_s();
    const double e2 = nco_rotator(0, step, n, sink.data());
    const double tr = (now_s() - t0) / n;
    std::printf("lock-in oscillator: exact cos and sin %.1f ns a frame, rotator %.1f ns a frame (sums %.9g, %.9g, "
                "relative difference %.2g)\n", 1e9 * tn, 1e9 * tr, e1, e2, std::fabs(e1 - e2) / std::fabs(e1));
    return 0;
}
