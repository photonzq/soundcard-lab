// Before-and-after benchmark of plan Section 104's gateway part (performance_review.md, C4): the scope history behind
// the Generator page's preview, 2.2 s of every channel, fed 10 s of frames at 48 kHz in stereo and at 192 kHz with
// eight channels, in adds of a thirtieth of a second (the gateway's loop feeds the preview once a pass, 30 passes a
// second by default: gw_core.cpp, G->period) and of 10 ms; the adds' time and a hash of the newest frames at the end.
// Built against the gateway library of main and of main with the change (c104_nuc_run.sh); run on the Linux test
// machine only.
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <vector>

#include "processing.h"

static uint64_t fnv(uint64_t h, const void* p, size_t n) {
    const unsigned char* b = static_cast<const unsigned char*>(p);
    for (size_t i = 0; i < n; ++i) h = (h ^ b[i]) * 1099511628211ull;
    return h;
}

static double now_s() {
    return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

static void run(double rate, uint32_t ch, double adds_per_s, const char* name) {
    const uint64_t packet = static_cast<uint64_t>(rate / adds_per_s), total = static_cast<uint64_t>(rate * 10.0);
    std::vector<float> data(packet * ch);
    double best = 1e300;
    uint64_t hash = 0;
    for (int rep = 0; rep < 3; ++rep) {
        ScopeHistory h;
        history_init(&h, ch, static_cast<uint64_t>(rate * 2.2));
        double t = 0.0;
        for (uint64_t f = 0; f + packet <= total; f += packet) {
            for (uint64_t i = 0; i < packet * ch; ++i) data[i] = static_cast<float>((f * ch + i) % 1000003);
            const double t0 = now_s();
            history_add(&h, f, data.data(), packet, false);
            t += now_s() - t0;
        }
        uint64_t got = 0;
        const float* y = history_newest(&h, h.n, &got);
        hash = fnv(1469598103934665603ull, y, got * ch * sizeof(float));
        best = std::min(best, t);
    }
    std::printf("%-56s best %10.3f ms for 10 s  hash %016llx\n", name, 1e3 * best,
                static_cast<unsigned long long>(hash));
}

int main() {
    std::printf("plan Section 104 gateway benchmark\n");
    run(48000.0, 2, 30.0, "C4 scope history, 48 kHz, 2 channels, adds of 1/30 s");
    run(192000.0, 8, 30.0, "C4 scope history, 192 kHz, 8 channels, adds of 1/30 s");
    run(48000.0, 2, 100.0, "C4 scope history, 48 kHz, 2 channels, adds of 10 ms");
    run(192000.0, 8, 100.0, "C4 scope history, 192 kHz, 8 channels, adds of 10 ms");
    return 0;
}
