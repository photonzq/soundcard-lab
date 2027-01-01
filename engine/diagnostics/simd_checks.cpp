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

// vk_dot (plan Section 64): each kind against the plain loop, at every length from 0 to 40 and at longer ones with
// every tail, the vector kinds within the bound of any order of summation, gamma_n sum |a b|.
static void check_dot() {
    std::vector<double> a(4100), b(4100);
    uint64_t r = 987654321;
    for (size_t i = 0; i < a.size(); ++i) {
        r = r * 6364136223846793005ULL + 1442695040888963407ULL;
        a[i] = static_cast<double>(static_cast<int64_t>(r >> 11)) / 9007199254740992.0 - 0.25;
        r = r * 6364136223846793005ULL + 1442695040888963407ULL;
        b[i] = static_cast<double>(static_cast<int64_t>(r >> 11)) / 9007199254740992.0 - 0.75;
    }
    std::vector<uint32_t> lengths;
    for (uint32_t n = 0; n <= 40; ++n) lengths.push_back(n);
    for (uint32_t n : {63u, 64u, 65u, 127u, 255u, 256u, 1021u, 1023u, 1024u, 4093u, 4095u, 4096u, 4100u})
        lengths.push_back(n);
    double worst = 0.0;
    int kinds = 0;
    for (auto kind : {VK_SCALAR, VK_SSE2, VK_AVX, VK_NEON}) {
        double out = 0.0;
        if (!vk_dot_kind(kind, a.data(), b.data(), 0, &out)) continue;
        ++kinds;
        for (uint32_t n : lengths) {
            double plain = 0.0, mag = 0.0;
            for (uint32_t i = 0; i < n; ++i) {
                plain += a[i] * b[i];
                mag += std::fabs(a[i] * b[i]);
            }
            require(vk_dot_kind(kind, a.data(), b.data(), n, &out), "dot product");
            const double eps = std::numeric_limits<double>::epsilon() / 2.0;
            const double gamma = 2.0 * n * eps / (1.0 - 2.0 * n * eps);  // two sums' worth: the loop's and the kind's
            if (kind == VK_SCALAR) require(out == plain, "scalar dot product equals the plain loop");
            else require(std::fabs(out - plain) <= gamma * mag + 1e-300, "vector dot product within rounding");
            if (mag > 0.0) worst = std::max(worst, std::fabs(out - plain) / mag);
        }
    }
    require(vk_dot(a.data(), b.data(), 0) == 0.0, "an empty sum");
    std::printf("dot product: %d kinds, %zu lengths, largest error %.3g of sum |a b|\n", kinds, lengths.size(), worst);
}

// vk_fir_block (plan Section 71): every kind against its exact reference at lengths 0 to 40 and longer ones and at
// block sizes around each group's width, x placed after a history of 4100 values. The kinds without fused multiply-add
// must give the plain loop's values exactly, the kinds with it the chain of std::fma in tap order exactly. And the
// kind chosen gives the same outputs for a stream however it is cut into blocks.
static void check_fir_block() {
    const size_t H = 4100;
    std::vector<double> h(4100), x(H + 2000);
    uint64_t r = 192837465;
    for (auto* v : {&h, &x})
        for (double& e : *v) {
            r = r * 6364136223846793005ULL + 1442695040888963407ULL;
            e = static_cast<double>(static_cast<int64_t>(r >> 11)) / 9007199254740992.0 - 0.5;
        }
    std::vector<uint32_t> lengths;
    for (uint32_t L = 0; L <= 40; ++L) lengths.push_back(L);
    for (uint32_t L : {63u, 64u, 65u, 127u, 128u, 129u, 255u, 256u, 1023u, 1024u, 4095u}) lengths.push_back(L);
    const uint32_t sizes[] = {0, 1, 2, 3, 4, 5, 7, 15, 16, 17, 31, 32, 33, 63, 64, 65, 100, 257};
    std::vector<double> y(300), ref(300);
    int kinds = 0;
    size_t cases = 0;
    for (auto kind : {VKF_SCALAR, VKF_SSE2, VKF_AVX, VKF_AVX_FMA, VKF_NEON}) {
        if (!vk_fir_block_kind(kind, h.data(), 1, x.data() + H, y.data(), 1)) continue;
        ++kinds;
        const bool fused = kind == VKF_AVX_FMA || kind == VKF_NEON;
        for (uint32_t L : lengths)
            for (uint32_t n : sizes) {
                const double* xb = x.data() + H;
                for (uint32_t j = 0; j < n; ++j) {
                    double s = 0.0;
                    for (uint32_t k = 0; k < L; ++k) s = fused ? std::fma(h[k], *(xb + j - k), s) : s + h[k] * *(xb + j - k);
                    ref[j] = s;
                }
                std::fill(y.begin(), y.end(), -1.0);
                require(vk_fir_block_kind(kind, h.data(), L, xb, y.data(), n), "FIR block");
                for (uint32_t j = 0; j < n; ++j)
                    require(y[j] == ref[j], fused ? "fused kind equals the std::fma chain in tap order"
                                                  : "kind equals the plain loop in tap order");
                require(y[n] == -1.0, "nothing written past the block");
                ++cases;
            }
    }
    // a stream of 1500 outputs at once and cut into blocks of 1, 7, 31, 32, 33 and 257 frames
    for (uint32_t L : {31u, 255u, 1023u}) {
        std::vector<double> whole(1500), cut(1500);
        vk_fir_block(h.data(), L, x.data() + H, whole.data(), 1500);
        const uint32_t pieces[] = {1, 7, 31, 32, 33, 257};
        for (uint32_t done = 0, c = 0; done < 1500; ++c) {
            const uint32_t m = std::min(pieces[c % 6], 1500u - done);
            vk_fir_block(h.data(), L, x.data() + H + done, cut.data() + done, m);
            done += m;
        }
        require(whole == cut, "the same outputs however the stream is cut");
    }
    std::printf("FIR over blocks: %d kinds, %zu cases exact; this processor uses %s\n", kinds, cases,
                vk_fir_name(vk_fir_best()));
}

// vk_xspec_accumulate (plan Section 182) against the loop that xspectrum.cpp's accumulate held before it, word for word
// in xspec_plain below but for the struct's members as arguments: every kind, every bit. Bin counts 1 to 40 and longer
// ones up to a 262144-point transform's; three sequences of six segments as accumulate makes them (the first stored,
// then the running mean's w = 1/2, 1/3, ...; the exponential mean's w held at 1/3 from the fourth segment; no
// averaging, every segment stored); four kinds of spectra (random, with x and y at different scales; all zero; y equal
// to x; and values near the ends of double's range, whose squares come close to overflowing or fall into subnormals);
// every array one double off its allocation's alignment, with guard values around each that must stay as they were.
static void xspec_plain(const double* xs, const double* ys, double* gxx, double* gyy, double* gxy, uint32_t bins,
                        double w, bool replace) {
    for (uint32_t k = 0; k < bins; ++k) {
        double xr = xs[2 * k], xi = xs[2 * k + 1], yr = ys[2 * k], yi = ys[2 * k + 1];
        double pxx = xr * xr + xi * xi, pyy = yr * yr + yi * yi;
        double cr = xr * yr + xi * yi, ci = xr * yi - xi * yr;
        if (replace) {
            gxx[k] = pxx, gyy[k] = pyy, gxy[2 * k] = cr, gxy[2 * k + 1] = ci;
        } else {
            gxx[k] += (pxx - gxx[k]) * w;
            gyy[k] += (pyy - gyy[k]) * w;
            gxy[2 * k] += (cr - gxy[2 * k]) * w;
            gxy[2 * k + 1] += (ci - gxy[2 * k + 1]) * w;
        }
    }
}

static void check_xspec() {
    std::vector<uint32_t> counts;
    for (uint32_t b = 1; b <= 40; ++b) counts.push_back(b);
    for (uint32_t b : {257u, 513u, 1025u, 2049u, 4097u, 8193u, 32769u, 131073u}) counts.push_back(b);
    const uint32_t most = 131073;
    const double guard = -7.25;
    // each array with one double before it (the one-off alignment) and two after it (the guards past its end)
    std::vector<double> xs(2 * size_t{most} + 3), ys(xs.size());
    std::vector<double> rxx(most + 3), ryy(most + 3), rxy(2 * size_t{most} + 3);  // the plain loop's averages
    std::vector<double> oxx(most + 3), oyy(most + 3), oxy(2 * size_t{most} + 3);  // the kind's
    uint64_t r = 24681357;
    const auto next = [&r] {  // in [-0.5, 0.5)
        r = r * 6364136223846793005ULL + 1442695040888963407ULL;
        return static_cast<double>(static_cast<int64_t>(r >> 11)) / 9007199254740992.0 - 0.5;
    };
    // a segment's spectra of the given kind: 0 random, 1 zero, 2 y equal to x, 3 near the ends of the range
    const auto fill = [&](int data, uint32_t bins) {
        for (size_t i = 1; i <= 2 * size_t{bins}; ++i) {
            double x = 0.0, y = 0.0;
            if (data == 0) x = 1e3 * next(), y = 1e-3 * next();
            if (data == 2) x = y = next();
            if (data == 3) {
                const double big = (i & 1) ? 1e150 : 1e-160;  // squares near 1e300, or below the least normal double
                x = big * next(), y = -big * next();
            }
            xs[i] = x, ys[i] = y;
        }
    };
    // the weights of a sequence, as accumulate sets them: 0 the running mean, 1 the exponential mean of 3 segments,
    // 2 no averaging; a negative weight stands for the segment stored as it is
    const auto weight = [](int mode, int segment) {
        if (mode == 2 || segment == 0) return -1.0;
        return mode == 1 && segment + 1 > 3 ? 1.0 / 3 : 1.0 / (segment + 1);
    };
    int kinds = 0;
    size_t cases = 0;
    for (auto kind : {VK_SCALAR, VK_SSE2, VK_AVX, VK_NEON}) {
        if (!vk_xspec_accumulate_kind(kind, xs.data() + 1, ys.data() + 1, oxx.data() + 1, oyy.data() + 1,
                                      oxy.data() + 1, 0, 1.0, true))
            continue;
        ++kinds;
        for (uint32_t bins : counts)
            for (int data = 0; data < 4; ++data)
                for (int mode = 0; mode < 3; ++mode) {
                    for (auto* v : {&rxx, &ryy, &rxy, &oxx, &oyy, &oxy}) std::fill(v->begin(), v->end(), guard);
                    for (int segment = 0; segment < 6; ++segment) {
                        fill(data, bins);
                        const double w = weight(mode, segment);
                        xspec_plain(xs.data() + 1, ys.data() + 1, rxx.data() + 1, ryy.data() + 1, rxy.data() + 1,
                                    bins, w, w < 0);
                        require(vk_xspec_accumulate_kind(kind, xs.data() + 1, ys.data() + 1, oxx.data() + 1,
                                                         oyy.data() + 1, oxy.data() + 1, bins, w, w < 0),
                                "cross-spectrum accumulation");
                    }
                    const auto same = [](const std::vector<double>& a, const std::vector<double>& b) {
                        return std::memcmp(a.data(), b.data(), a.size() * sizeof(double)) == 0;
                    };
                    require(same(rxx, oxx) && same(ryy, oyy) && same(rxy, oxy),
                            "cross-spectrum accumulation: every bit as the plain loop's, the guards untouched");
                    ++cases;
                }
    }
    // the dispatching call is the kind this processor uses
    fill(0, 1025);
    for (auto* v : {&rxx, &oxx, &ryy, &oyy, &rxy, &oxy}) std::fill(v->begin(), v->end(), guard);
    require(vk_xspec_accumulate_kind(vk_best(), xs.data() + 1, ys.data() + 1, rxx.data() + 1, ryy.data() + 1,
                                     rxy.data() + 1, 1025, 0.5, false), "the best kind");
    vk_xspec_accumulate(xs.data() + 1, ys.data() + 1, oxx.data() + 1, oyy.data() + 1, oxy.data() + 1, 1025, 0.5, false);
    require(rxx == oxx && ryy == oyy && rxy == oxy, "vk_xspec_accumulate is the best kind");
    std::printf("cross-spectrum accumulation: %d kinds, %zu cases, every bit as the plain loop's; this processor uses "
                "%s\n", kinds, cases, vk_name(vk_best()));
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

    // the FIR's sum per output frame (gf_stream_run, the input filter): a window sliding over a history, as they run it
    for (uint32_t taps : {31u, 255u, 1023u, 4095u}) {
        std::vector<double> h(2 * taps + 4096), t(taps);
        for (size_t i = 0; i < h.size(); ++i) h[i] = std::sin(0.001 * static_cast<double>(i));
        for (uint32_t i = 0; i < taps; ++i) t[i] = 1.0 / taps;
        for (auto kind : {VK_SCALAR, VK_SSE2, VK_AVX, VK_NEON}) {
            double out = 0.0;
            if (!vk_dot_kind(kind, t.data(), h.data(), taps, &out)) continue;
            double acc = 0.0;
            const auto run = [&] {
                for (uint32_t k = 0; k < 4096; ++k) {
                    double y = 0.0;
                    vk_dot_kind(kind, t.data(), h.data() + k, taps, &y);
                    acc += y;
                }
            };
            const double fir_ns = ns_per(64, run) / 4096;
            std::printf("FIR of %4u taps, %-6s: %8.2f ns/frame, %6.2f%% of one core at 48 kHz, %6.2f%% at 192 kHz "
                        "(checksum %.6g)\n", taps, vk_name(kind), fir_ns, fir_ns * 0.0048, fir_ns * 0.0192, acc);
        }
    }

    // the FIR over blocks (plan Section 71): 4096 outputs in blocks of 256, as the filters run it
    for (uint32_t taps : {31u, 255u, 1023u, 4095u}) {
        std::vector<double> sig(taps + 4096), t(taps), y(4096);
        for (size_t i = 0; i < sig.size(); ++i) sig[i] = std::sin(0.001 * static_cast<double>(i));
        for (uint32_t i = 0; i < taps; ++i) t[i] = 1.0 / taps;
        for (auto kind : {VKF_SCALAR, VKF_SSE2, VKF_AVX, VKF_AVX_FMA, VKF_NEON}) {
            if (!vk_fir_block_kind(kind, t.data(), taps, sig.data() + taps, y.data(), 1)) continue;
            double acc = 0.0;
            const auto run = [&] {
                for (uint32_t b = 0; b < 4096; b += 256) vk_fir_block_kind(kind, t.data(), taps, sig.data() + taps + b,
                                                                            y.data() + b, 256);
                acc += y[4095];
            };
            const double fir_ns = ns_per(64, run) / 4096;
            std::printf("FIR block of %4u taps, %-13s: %8.2f ns/frame, %6.2f%% of one core at 48 kHz, %6.2f%% at "
                        "192 kHz (checksum %.6g)\n", taps, vk_fir_name(kind), fir_ns, fir_ns * 0.0048, fir_ns * 0.0192,
                        acc);
        }
    }

    // the cross-spectrum's accumulation (plan Section 182): one segment folded into the averages at each transform
    // length N, bins = N/2 + 1, and its share of one core in the external mode's free run, where a segment comes every
    // N/2 frames (hop = N/2, fra_run.cpp): fs / (N/2) segments a second, the share = that times the time of one
    for (uint32_t n : {1024u, 4096u, 16384u, 65536u, 262144u}) {
        const uint32_t bins = n / 2 + 1;
        std::vector<double> xs(n + 2), ys(n + 2), gxx(bins), gyy(bins), gxy(n + 2);
        for (uint32_t i = 0; i < n + 2; ++i) xs[i] = std::sin(0.001 * i), ys[i] = std::cos(0.0013 * i);
        for (auto kind : {VK_SCALAR, VK_SSE2, VK_AVX, VK_NEON}) {
            if (!vk_xspec_accumulate_kind(kind, xs.data(), ys.data(), gxx.data(), gyy.data(), gxy.data(), bins, 1.0,
                                          true))
                continue;
            const double seg_ns = ns_per(std::max<size_t>(8, 10000000 / bins), [&] {
                vk_xspec_accumulate_kind(kind, xs.data(), ys.data(), gxx.data(), gyy.data(), gxy.data(), bins, 0.25,
                                         false);
            });
            const double per_s = 1.0 / (n / 2);  // segments a second per hertz of sample rate
            std::printf("cross-spectrum accumulation, N = %6u, %-6s: %9.0f ns a segment, %6.3f ns a bin, %7.4f%% of "
                        "one core at 48 kHz, %7.4f%% at 192 kHz (checksum %.6g)\n", n, vk_name(kind), seg_ns,
                        seg_ns / bins, 100.0 * 48000.0 * per_s * seg_ns * 1e-9,
                        100.0 * 192000.0 * per_s * seg_ns * 1e-9, gxx[bins / 3]);
        }
    }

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
    check_dot();
    check_fir_block();
    check_xspec();
    std::puts("SIMD checks passed");
    if (argc == 2 && std::strcmp(argv[1], "--time") == 0) timing();
}
