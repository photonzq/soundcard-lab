// Before-and-after benchmark of plan Section 104's engine parts (performance_review.md, C1, C2 and C4), built against
// the engine library of main and against the same with the changes (opt_bench_c104.sh; -DAFTER for the latter, which
// sets the Welch's skip_before and skip_ahead as live.cpp does). Run on the Linux test machine only.
//   latest-frame: 192 kHz, eight channels, 1024 points and 8192 points at 96.875 % overlap, fed in packets of 1920
//     frames (10 ms) for 5 s and published by live.cpp's rule (the newest segment once it ends 6400 frames, a thirtieth
//     of a second, after the end last published): the feed's time, the publications and a hash of every published row.
//   rejection: a linear average of 8192 points at 96.875 % with overload rejection, eight channels at 192 kHz for 5 s,
//     with no clipped sample and with one every 50 000 frames: the feed's time, the segments rejected, the rows' hash.
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <vector>

#include "spectrum.h"

static uint64_t fnv(uint64_t h, const void* p, size_t n) {
    const unsigned char* b = static_cast<const unsigned char*>(p);
    for (size_t i = 0; i < n; ++i) h = (h ^ b[i]) * 1099511628211ull;
    return h;
}

static double now_s() {
    return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

static std::vector<float> signal(uint64_t frames, uint32_t ch, uint64_t clip_every) {
    std::vector<float> x(frames * ch);
    uint64_t lcg = 2024;
    for (uint64_t i = 0; i < frames; ++i)
        for (uint32_t c = 0; c < ch; ++c) {
            lcg = lcg * 6364136223846793005ull + 1442695040888963407ull;
            const double noise = static_cast<double>(lcg >> 11) / 4503599627370496.0 - 1.0;
            double v = 0.3 * std::sin(0.0327 * (c + 1) * static_cast<double>(i)) + 1e-3 * noise;
            if (clip_every > 0 && i % clip_every == 1234 && c == 3) v = 1.0;
            x[i * ch + c] = static_cast<float>(v);
        }
    return x;
}

static void latest_frame(uint32_t n, const char* name) {
    const uint32_t ch = 8, hop = n / 32;
    const uint64_t frames = 5 * 192000, packet = 1920, P = 6400;
    WelchConfig wc = {n, hop, ch, WIN_HANN, 192000.0, true, AVG_NONE, 0, false, false};
    const std::vector<float> x = signal(frames, ch, 0);
    double best = 1e300;
    uint64_t hash = 1469598103934665603ull, pubs = 0;
    for (int rep = 0; rep < 3; ++rep) {
        Welch w;
        welch_init(&w, &wc);
        uint64_t last = 0, h = 1469598103934665603ull, np = 0;
        std::vector<double> p(n / 2 + 1);
        double t = 0.0;
        for (uint64_t f = 0; f < frames; f += packet) {
#ifdef AFTER
            w.skip_before = last > 0 ? last + P : 0;
            w.skip_ahead = true;
#endif
            const double t0 = now_s();
            welch_feed(&w, x.data() + f * ch, packet, f);
            t += now_s() - t0;
            if (w.segments > 0 && w.acc_end_index != last && w.acc_end_index >= last + P) {
                for (uint32_t c = 0; c < ch; ++c) {
                    welch_power(&w, c, p.data());
                    h = fnv(h, p.data(), p.size() * sizeof(double));
                }
                last = w.acc_end_index;
                ++np;
            }
        }
        best = std::min(best, t);
        hash = h;
        pubs = np;
        welch_free(&w);
    }
    std::printf("%-56s best %10.3f ms for 5 s  (%llu publications)  hash %016llx\n", name, 1e3 * best,
                static_cast<unsigned long long>(pubs), static_cast<unsigned long long>(hash));
}

static void rejection(uint64_t clip_every, const char* name) {
    const uint32_t ch = 8, n = 8192, hop = 256;
    const uint64_t frames = 5 * 192000, packet = 1920;
    WelchConfig wc = {n, hop, ch, WIN_HANN, 192000.0, true, AVG_LINEAR, 0, true, false};
    const std::vector<float> x = signal(frames, ch, clip_every);
    double best = 1e300;
    uint64_t hash = 0, rejected = 0;
    for (int rep = 0; rep < 3; ++rep) {
        Welch w;
        welch_init(&w, &wc);
        double t = 0.0;
        for (uint64_t f = 0; f < frames; f += packet) {
            const double t0 = now_s();
            welch_feed(&w, x.data() + f * ch, packet, f);
            t += now_s() - t0;
        }
        std::vector<double> p(n / 2 + 1);
        uint64_t h = 1469598103934665603ull;
        for (uint32_t c = 0; c < ch; ++c) {
            welch_power(&w, c, p.data());
            h = fnv(h, p.data(), p.size() * sizeof(double));
        }
        best = std::min(best, t);
        hash = h;
        rejected = w.rejected;
        welch_free(&w);
    }
    std::printf("%-56s best %10.3f ms for 5 s  (%llu rejected)  hash %016llx\n", name, 1e3 * best,
                static_cast<unsigned long long>(rejected), static_cast<unsigned long long>(hash));
}

int main() {
    std::printf("plan Section 104 engine benchmark\n");
    latest_frame(1024, "C1/C2 latest frame, 1024 points, 96.875 %, 8 ch, 192 kHz");
    latest_frame(8192, "C1/C2 latest frame, 8192 points, 96.875 %, 8 ch, 192 kHz");
    rejection(0, "C4 rejection, 8192 points, 96.875 %, no clipped sample");
    rejection(50000, "C4 rejection, 8192 points, 96.875 %, a clip every 50 000");
    return 0;
}
