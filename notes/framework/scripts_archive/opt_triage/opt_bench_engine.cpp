// Before-and-after benchmark of the engine's parts named in performance_review.md, "Suggested optimizations": built
// twice, against the engine library of main and against the same library with the fixes (opt_bench.sh), and run on the
// Linux computer only. Every case prints its median time over its repetitions and a hash of what it computed (FNV-1a
// over the bytes), so that the two builds can be compared for speed and for identical output.
//   C5   welch_init + welch_free at 524 288 points and 8 channels, and at 8192 and 2, HFT144D (a spectrum restart)
//   C6   welch_clear at those sizes (the zeroing every restart does)
//   C13  gf_prepare of a filtered 1 Hz square at 192 kHz (3 sections, 4095 taps), then 1 s rendered
//   C14  gen_render of filtered squares (one section): 100 Hz and 1 kHz at 192 kHz, 100 Hz at 48 kHz, 10 s each
//   C21  vector-averaged segments of 524 288 points, 2 and 8 channels
//   C22  welch_correlation, plain and with the phase transform, at 524 288 points
//   FFT  forward real transforms at 1024 to 8 388 608 points, and the inverse at 524 288 (C1, C2, C15, C16, C25)
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>

#include "fft.h"
#include "gen_filter.h"
#include "generator.h"
#include "spectrum.h"

static uint64_t fnv(uint64_t h, const void* p, size_t n) {
    const unsigned char* b = static_cast<const unsigned char*>(p);
    for (size_t i = 0; i < n; ++i) h = (h ^ b[i]) * 1099511628211ull;
    return h;
}
static const uint64_t kFnv0 = 1469598103934665603ull;

static double now_s() {
    return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

static double median(std::vector<double> v) {
    std::sort(v.begin(), v.end());
    return v[v.size() / 2];
}

static void report(const char* name, const std::vector<double>& t, uint64_t hash) {
    std::printf("%-44s median %12.4f ms  (min %12.4f, %zu runs)  hash %016llx\n", name, 1e3 * median(t),
                1e3 * *std::min_element(t.begin(), t.end()), t.size(), static_cast<unsigned long long>(hash));
}

// A deterministic noise source (a 64-bit LCG), uniform in -1 .. 1.
struct Lcg {
    uint64_t s;
    double next() {
        s = s * 6364136223846793005ull + 1442695040888963407ull;
        return static_cast<double>(s >> 11) / 4503599627370496.0 - 1.0;
    }
};

static GenFilter* make_filter(double fs, uint32_t sections, uint32_t taps) {
    GenFilter* f = static_cast<GenFilter*>(std::calloc(1, sizeof(GenFilter)));
    f->fs = fs;
    // a gentle low-pass section (b0, b1, b2, a1, a2), repeated
    const double sos[5] = {0.2, 0.4, 0.2, -0.5, 0.3};
    for (uint32_t j = 0; j < sections; ++j) std::memcpy(f->sos[j], sos, sizeof(sos));
    f->sections = sections;
    f->parallel = 0;
    Lcg r{12345};
    for (uint32_t m = 0; m < taps; ++m) f->fir[m] = r.next() / taps;
    f->taps = taps;
    return f;
}

static void bench_welch_restart(uint32_t nfft, uint32_t channels, const char* name_init, const char* name_clear) {
    WelchConfig wc = {};
    wc.nfft = nfft;
    wc.hop = nfft / 2;
    wc.channels = channels;
    wc.window = WIN_HFT144D;
    wc.sample_rate = 48000.0;
    wc.detrend_mean = true;
    wc.average = AVG_LINEAR;
    std::vector<double> t, tc;
    uint64_t h = kFnv0;
    for (int r = 0; r < 7; ++r) {
        Welch w;
        const double t0 = now_s();
        const bool ok = welch_init(&w, &wc);
        const double t1 = now_s();
        if (ok) {
            h = fnv(h, &w.sum_w, sizeof(double));
            const double t2 = now_s();
            welch_clear(&w);
            tc.push_back(now_s() - t2);
        }
        const double t3 = now_s();
        welch_free(&w);
        t.push_back((t1 - t0) + (now_s() - t3));
    }
    report(name_init, t, h);
    report(name_clear, tc, 0);
}

static void bench_wave_prepare() {
    const uint32_t fs = 192000;
    std::vector<double> t;
    uint64_t h = kFnv0;
    GenFilter* F = make_filter(fs, 3, 4095);
    for (int r = 0; r < 3; ++r) {
        Generator* g = new Generator();
        gen_init(g, 1, fs);
        gen_add_wave(g, 1, WAVE_SQUARE, 1.0, 0.5, 0.5, 0.0, 0, UINT64_MAX, 480);
        const double t0 = now_s();
        const char* why = gf_prepare(F, &g->src[0], 480);
        t.push_back(now_s() - t0);
        if (r == 0) {
            std::vector<float> out(fs);
            for (uint32_t b = 0; b < fs; b += 480) gen_render(g, b, 480, out.data() + b);
            h = fnv(h, out.data(), out.size() * sizeof(float));
            h = fnv(h, why ? why : "", why ? std::strlen(why) : 0);
        }
        gen_free(g);
        delete g;
    }
    std::free(F);
    report("C13 gf_prepare 1 Hz square 192 kHz 4095 taps", t, h);
}

static void bench_wave_render(double f, uint32_t fs, const char* name) {
    GenFilter* F = make_filter(fs, 1, 0);
    Generator* g = new Generator();
    gen_init(g, 1, fs);
    gen_add_wave(g, 1, WAVE_SQUARE, f, 0.5, 0.5, 0.0, 0, UINT64_MAX, 480);
    gf_prepare(F, &g->src[0], 480);
    const uint32_t block = 480, total = 10 * fs;
    std::vector<float> out(block);
    std::vector<double> t;
    uint64_t h = kFnv0;
    for (int r = 0; r < 3; ++r) {
        const double t0 = now_s();
        for (uint64_t b = 0; b < total; b += block) {
            gen_render(g, static_cast<uint64_t>(r) * total + b, block, out.data());
            if (r == 0) h = fnv(h, out.data(), block * sizeof(float));
        }
        t.push_back(now_s() - t0);
    }
    gen_free(g);
    delete g;
    std::free(F);
    report(name, t, h);
}

static void feed_segments(Welch* w, uint32_t channels, uint32_t segments, bool shift, std::vector<double>* t,
                          uint64_t* h) {
    const uint32_t n = w->cfg.nfft;
    std::vector<sample_t> x(static_cast<size_t>(n) * channels);
    Lcg r{777};
    for (uint32_t k = 0; k < segments; ++k) {
        for (size_t i = 0; i < x.size(); ++i) x[i] = static_cast<float>(0.1 * r.next());
        if (shift) welch_set_shift(w, 0.37 + 0.01 * k);
        const double t0 = now_s();
        welch_feed(w, x.data(), n, static_cast<uint64_t>(k) * n);
        if (t != nullptr) t->push_back(now_s() - t0);
    }
    if (h != nullptr) {
        std::vector<double> p(n / 2 + 1);
        for (uint32_t c = 0; c < channels; ++c) {
            welch_power(w, c, p.data());
            *h = fnv(*h, p.data(), p.size() * sizeof(double));
        }
    }
}

static void bench_vector(uint32_t channels, const char* name) {
    WelchConfig wc = {};
    wc.nfft = 524288;
    wc.hop = 524288;
    wc.channels = channels;
    wc.window = WIN_HANN;
    wc.sample_rate = 192000.0;
    wc.detrend_mean = true;
    wc.average = AVG_LINEAR;
    wc.vector = true;
    Welch w;
    if (!welch_init(&w, &wc)) {
        std::printf("%s: welch_init failed\n", name);
        return;
    }
    std::vector<double> t;
    uint64_t h = kFnv0;
    feed_segments(&w, channels, 7, true, &t, &h);
    welch_free(&w);
    report(name, t, h);
}

static void bench_correlation() {
    WelchConfig wc = {};
    wc.nfft = 524288;
    wc.hop = 524288;
    wc.channels = 2;
    wc.window = WIN_HANN;
    wc.sample_rate = 48000.0;
    wc.detrend_mean = true;
    wc.average = AVG_LINEAR;
    Welch w;
    if (!welch_init(&w, &wc) || !welch_set_cross(&w, CROSS_CORRELATION, 0, 1, false)) {
        std::printf("correlation: setup failed\n");
        return;
    }
    feed_segments(&w, 2, 3, false, nullptr, nullptr);
    std::vector<double> out(wc.nfft / 2 + 1);
    for (int phat = 0; phat < 2; ++phat) {
        std::vector<double> t;
        uint64_t h = kFnv0;
        for (int r = 0; r < 9; ++r) {
            const double t0 = now_s();
            welch_correlation(&w, phat != 0, out.data());
            t.push_back(now_s() - t0);
            if (r == 0) h = fnv(h, out.data(), out.size() * sizeof(double));
        }
        report(phat ? "C22 welch_correlation PHAT 524288" : "C22 welch_correlation plain 524288", t, h);
    }
    welch_free(&w);
}

static void bench_fft() {
    for (uint32_t n : {1024u, 8192u, 65536u, 524288u, 8388608u}) {
        FftRealD* p = fft_reald_create(n);
        std::vector<double> in(n), out(n + 2), work(n), back(n);
        Lcg r{99};
        for (auto& v : in) v = r.next();
        std::vector<double> t;
        const int reps = n <= 65536 ? 201 : (n <= 524288 ? 21 : 5);
        for (int k = 0; k < reps; ++k) {
            const double t0 = now_s();
            fft_reald_forward(p, in.data(), out.data(), work.data());
            t.push_back(now_s() - t0);
        }
        char name[64];
        std::snprintf(name, sizeof(name), "FFT forward %u", n);
        report(name, t, fnv(kFnv0, out.data(), out.size() * sizeof(double)));
        if (n == 524288u) {
            std::vector<double> ti;
            for (int k = 0; k < reps; ++k) {
                const double t0 = now_s();
                fft_reald_inverse(p, out.data(), back.data());
                ti.push_back(now_s() - t0);
            }
            report("C16 FFT inverse 524288", ti, fnv(kFnv0, back.data(), back.size() * sizeof(double)));
            // what the FFTW inverse does besides the transform: a temporary of n + 2 doubles, the spectrum copied into it
            std::vector<double> tcopy;
            double sink = 0.0;
            for (int k = 0; k < reps; ++k) {
                const double t0 = now_s();
                double* tmp = static_cast<double*>(std::malloc((static_cast<size_t>(n) + 2) * sizeof(double)));
                std::memcpy(tmp, out.data(), (static_cast<size_t>(n) + 2) * sizeof(double));
                sink += tmp[k];
                std::free(tmp);
                tcopy.push_back(now_s() - t0);
            }
            report("C16 malloc+copy+free of 524290 doubles", tcopy, fnv(kFnv0, &sink, sizeof sink));
        }
        fft_reald_destroy(p);
    }
}

int main() {
    std::printf("engine benchmark (performance_review.md, Suggested optimizations)\n");
    bench_fft();
    bench_welch_restart(524288, 8, "C5  welch_init+free 524288 x 8 HFT144D", "C6  welch_clear 524288 x 8");
    bench_welch_restart(8192, 2, "C5  welch_init+free 8192 x 2 HFT144D", "C6  welch_clear 8192 x 2");
    bench_wave_prepare();
    bench_wave_render(100.0, 192000, "C14 render filtered 100 Hz square 192 kHz 10 s");
    bench_wave_render(1000.0, 192000, "C14 render filtered 1 kHz square 192 kHz 10 s");
    bench_wave_render(100.0, 48000, "C14 render filtered 100 Hz square 48 kHz 10 s");
    bench_vector(2, "C21 vector segment 524288 x 2");
    bench_vector(8, "C21 vector segment 524288 x 8");
    bench_correlation();
    return 0;
}
