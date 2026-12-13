// Engine kernels on small machines. Run simd_checks for correctness, simd_checks --time
// for timings of the actual release code. No audio device, files or special privileges.
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <vector>

#include "lockin.h"
#include "persistence.h"
#include "vector_kernels.h"

static void require(bool ok, const char* test) {
    if (!ok) {
        std::fprintf(stderr, "FAIL: %s\n", test);
        std::exit(1);
    }
}

// Keep the two rounding steps of the original loop, even if the test is built with FMA.
static uint8_t pixel(double hit, double scale) {
    const double s = hit * scale;
    if (!(s > 0)) return 0;
    volatile double intensity = 255.0 * std::sqrt(std::min(s, 1.0));
    return static_cast<uint8_t>(intensity + 0.5);
}

static void check_pixels() {
    const double inf = std::numeric_limits<double>::infinity();
    std::vector<double> hits = {0, 0, -0.0, -1, 1, 2, inf, -inf, std::nan(""), 1e-300, 1e260};
    for (int i = 0; i < 255; ++i) {
        const double v = (i + 0.5) / 255.0;
        hits.push_back(std::nextafter(v * v, 0.0));
        hits.push_back(v * v);
        hits.push_back(std::nextafter(v * v, 1.0));
    }
    for (auto kind : {VK_SCALAR, VK_SSE2, VK_AVX, VK_NEON}) {
        std::vector<uint8_t> out(hits.size() + 2, 123);
        if (!vk_sqrt_u8_kind(kind, hits.data(), 16, 1, out.data())) {
            require(std::all_of(out.begin(), out.end(), [](uint8_t b) { return b == 123; }), "unsupported ISA wrote");
            continue;
        }
        for (double scale : {0.0, 1e-260, 0.002, 0.5, 1.0, 10.0}) {
            // Unaligned loads and stores, short inputs and every tail length.
            for (size_t i = 0; i < 48; ++i) {
                const size_t n = i < 32 ? i : hits.size() - 1 - (i - 32);
                std::fill(out.begin(), out.end(), 123);
                require(vk_sqrt_u8_kind(kind, hits.data() + 1, n, scale, out.data() + 1), "dispatch");
                require(out[0] == 123 && out[n + 1] == 123, "output guard");
                for (size_t j = 1; j <= n; ++j) require(out[j] == pixel(hits[j], scale), "half-code or tail");
            }
        }
        // One borderline value per group among random intensities. Include large
        // unnormalised hits that would overflow if narrowed before scaling.
        uint64_t seed = 13;
        std::vector<double> input(65536);
        out.resize(input.size());
        for (double scale : {1.0, 1e-250}) {
            for (size_t i = 0; i < input.size(); ++i) {
                seed = seed * 6364136223846793005ULL + 1;
                const double v = (double((seed >> 32) % 255) + 0.5) / 255.0;
                input[i] = (i % 31 == 0 ? v * v : (seed >> 11) * 0x1p-53) / scale;
            }
            require(vk_sqrt_u8_kind(kind, input.data(), input.size(), scale, out.data()), "normalization");
            for (size_t j = 0; j < input.size(); ++j)
                require(out[j] == pixel(input[j], scale), "normalized intensity");
        }
        std::printf("%s: exact pixel bytes\n", vk_name(kind));
    }
}

static void check_image() {
    Persist p{};
    PersistConfig cfg{68, 39, PERSIST_ON, 1.0, {-1, -1}, {1, 1}};
    auto bad = cfg;
    bad.length = std::nan("");
    require(!persist_set(&p, &bad, 2), "NaN setting");
    bad = cfg;
    bad.y_max[1] = std::numeric_limits<float>::infinity();
    require(!persist_set(&p, &bad, 2), "infinite setting");
    const size_t px = cfg.width * cfg.height;
    std::vector<uint8_t> out(px);
    for (unsigned mode = 0; mode < 4; ++mode) {
        cfg.flags = PERSIST_ON | (mode & 1 ? PERSIST_PER_SAMPLE : 0u) | (mode & 2 ? PERSIST_SECONDS : 0u);
        require(persist_set(&p, &cfg, 2), "settings");
        for (int i = 0; i < 230; ++i) {
            const int n = 1 + i % 61;
            std::vector<float> samples(n * 2);
            for (int j = 0; j < n; ++j) {
                samples[2*j] = static_cast<float>((i < 120 ? 0.05 : 1.3) * std::sin(j * 0.12 + i));
                samples[2*j+1] = i < 115 ? 2.0f : -0.25f;
            }
            // Every record advances one second, crossing the rescale threshold twice.
            const uint64_t first = 48000ULL * i;
            require(persist_add(&p, samples.data(), 2, first, n, double(first), 0, n, 48000), "trace");
            for (int ch = 0; ch < 2; ++ch) {
                const double* buf = p.hits + ch * px;
                const double peak = *std::max_element(buf, buf + px);
                require(p.extent[ch].peak == peak, "tracked peak");
                const double fade = i % 5 == 0 ? 0.0 : 0.85;
                std::fill(out.begin(), out.end(), 123);
                persist_encode(&p, ch, fade, out.data());
                for (size_t j = 0; j < px; ++j)
                    require(out[j] == (peak ? pixel(buf[j], fade / peak) : 0), "full image");
            }
        }
        persist_clear(&p);
        persist_encode(&p, 0, 1.0, out.data());
        require(std::all_of(out.begin(), out.end(), [](uint8_t b) { return b == 0; }), "clear");
    }
    persist_free(&p);
}

static void check_rotation() {
    double worst = 0;
    for (uint64_t step : {0ULL, 1ULL, 0x0123456789abcdefULL, 0x7fffffffffffffffULL,
                          0x99abcdef01234567ULL, 0xffffffffffffffffULL}) {
        NcoRotator r{};
        uint64_t phase = UINT64_MAX - 10;
        for (unsigned i = 0; i < 200000; ++i) {
            if (i == 10000) phase += 0x3049480200000000ULL;
            if (i == 20000) nco_rotator_reset(&r);
            if (i >= 50000 && i < 70000) step += 0x100000000ULL;
            double c, s, ref_c, ref_s;
            nco_cos_sin_rotating(&r, phase, &c, &s);
            nco_cos_sin_exact(phase, &ref_c, &ref_s);
            const double err = std::hypot(c - ref_c, s - ref_s);
            require(err < 1e-12, "oscillator phasor error");
            if (i == 10000 || i == 20000 || (i > 50001 && i < 70000)) require(err == 0, "re-anchor");
            worst = std::max(worst, err);
            phase += step;
        }
    }
    std::printf("1.2M phases: maximum complex error %.3g\n", worst);
}

template<class F> static double ns_per(size_t iterations, F fn) {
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

static void timing() {
    constexpr size_t width = 1024, height = 512, px = width * height;
    std::vector<double> hits(px);
    std::vector<uint8_t> bytes(px);
    uint64_t r = 12345;
    for (size_t i = 0; i < px; ++i) {
        r = r * 6364136223846793005ULL + 1442695040888963407ULL;
        const size_t y = i / width;
        hits[i] = y > height / 3 && y < 2 * height / 3 ? double((r >> 33) % 400) : double((r >> 40) % 50 == 0);
    }
    for (auto kind : {VK_SSE2, VK_AVX, VK_NEON}) {
        auto encode = [&] { return vk_sqrt_u8_kind(kind, hits.data(), px, 1.0/399, bytes.data()); };
        if (!encode()) continue;
        std::printf("%s 1024x512 full image: %.3f ms\n", vk_name(kind), ns_per(64, encode) / 1e6);
        for (size_t i = 0; i < px; ++i) require(bytes[i] == pixel(hits[i], 1.0/399), "timed picture");
    }
    Persist p{};
    PersistConfig cfg{width, height, PERSIST_ON, 0.0, {-1}, {1}};
    require(persist_set(&p, &cfg, 1), "timed settings");
    float signal[1024];
    for (int j = 0; j < 1024; ++j) signal[j] = static_cast<float>(0.25 * std::sin(0.01 * j));
    require(persist_add(&p, signal, 1, 0, 1024, 0, 0, 1024, 192000), "timed trace");
    const double ms = ns_per(64, [&] { persist_encode(&p, 0, 1.0, bytes.data()); }) / 1e6;
    std::printf("%s 1024x512 trace spanning %u rows: %.3f ms\n", vk_name(vk_best()), p.extent[0].end-p.extent[0].first, ms);
    persist_free(&p);

    NcoRotator osc{};
    uint64_t phase = 0;
    double sum = 0.0;
    const auto mix = [&] {
        for (int j = 0; j < 1024; ++j) {
            double cs, sn;
            nco_cos_sin_rotating(&osc, phase, &cs, &sn);
            sum += cs * signal[j] - sn * signal[(j + 7) & 1023];
            phase += 0x0123456789abcdefULL;
        }
    };
    const double ns = ns_per(2048, mix) / 1024;
    std::printf("rotator + mix: %.3f ns/frame (checksum %.8g)\n", ns, sum);

    LockinBank bank{};
    lockin_init(&bank, 192000, 1);
    DemodConfig c{};
    c.ref = REF_OSCILLATOR;
    c.harmonic = 1;
    c.poles = 2;
    c.tau = 0.01;
    c.ratio_to = -1;
    for (uint32_t j = 0; j < kMaxDemods; ++j) {
        c.freq = 1000.0 + 137 * j;
        require(lockin_set_demod(&bank, j, &c, nullptr, nullptr), "demodulator");
    }
    lockin_set_rate(&bank, 100);
    LockinOutput output[1024];
    const auto feed = [&] { lockin_feed(&bank, signal, bank.next_index, 1024, output, 1024); };
    const double full = ns_per(256, feed) / 1024;
    std::printf("8 demodulators, 2 poles, 192 kHz: %.2f ns/input frame, %.2f%% of one core\n", full, full * 0.0192);
    lockin_free(&bank);
}

int main(int argc, char** argv) {
    check_pixels();
    check_image();
    check_rotation();
    std::puts("SIMD checks passed");
    if (argc == 2 && std::strcmp(argv[1], "--time") == 0) timing();
}
