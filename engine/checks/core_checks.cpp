// Plain check runner for the engine's portable core (ring buffer and oscillator). Each check prints its value,
// reference, error and tolerance; the program returns 1 if any check fails.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <thread>
#include <vector>

#include "nco.h"
#include "ring.h"

static int g_failures = 0;

static void check(const char* name, double value, double reference, double tolerance) {
    double error = std::fabs(value - reference);
    bool ok = error <= tolerance;
    if (!ok) ++g_failures;
    std::printf("  %s %s: value %.9g, reference %.9g, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL", name, value,
                reference, error, tolerance);
}

// Ring with one thread: wrap-around, refusal of a packet that does not fit, counts above 2^32.
static void check_ring_single_thread() {
    std::printf("ring, one thread\n");
    SampleRing r;
    const uint64_t start = (uint64_t{1} << 32) - 100;  // the counts cross 2^32 during the check
    ring_init(&r, 256, 2, start);
    std::vector<float> in(2 * 200), out(2 * 300);
    for (int i = 0; i < 400; ++i) in[i] = static_cast<float>(i);

    bool w1 = ring_write(&r, in.data(), 200);
    uint64_t n1 = ring_read(&r, out.data(), 150);
    bool w2 = ring_write(&r, in.data(), 200);  // 50 unread + 200 = 250 frames, fits in 256 and wraps
    bool w3 = ring_write(&r, in.data(), 10);   // 260 frames would not fit: refused
    check("first packet accepted", w1, 1, 0);
    check("frames read", static_cast<double>(n1), 150, 0);
    check("wrapping packet accepted", w2, 1, 0);
    check("packet that does not fit refused", w3, 0, 0);
    check("write count past 2^32 (frames)", static_cast<double>(r.write_count.load() - (uint64_t{1} << 32)), 300, 0);

    uint64_t n2 = ring_read(&r, out.data(), 300);
    check("frames read after the wrap", static_cast<double>(n2), 250, 0);
    double worst = 0.0;
    for (int f = 0; f < 250; ++f) {
        int src = f < 50 ? 150 + f : f - 50;  // the last 50 frames of the first packet, then the second packet
        for (int c = 0; c < 2; ++c) worst = std::max(worst, std::fabs(out[2 * f + c] - in[2 * src + c]));
    }
    check("content after the wrap (largest difference)", worst, 0, 0);
}

// Gap filling keeps the write count equal to the device index.
static void check_gap_fill() {
    std::printf("gap filling\n");
    SampleRing r;
    ring_init(&r, 1024, 1);
    std::vector<float> packet(100, 1.0f), out(1024);
    const uint64_t device_position[] = {0, 100, 250, 350};  // 50 frames lost before 250
    for (uint64_t p : device_position) {
        uint64_t w = r.write_count.load();
        if (p > w) ring_write_zeros(&r, p - w);
        ring_write(&r, packet.data(), 100);
    }
    check("write count equals the device index after the last packet", static_cast<double>(r.write_count.load()), 450,
          0);
    ring_read(&r, out.data(), 450);
    int zeros = 0;
    for (int i = 200; i < 250; ++i) zeros += out[i] == 0.0f;
    check("frames in the gap are zero", zeros, 50, 0);
}

// Two threads: every frame arrives exactly once, in order, with packets of random length.
static void check_ring_two_threads() {
    std::printf("ring, two threads\n");
    SampleRing r;
    ring_init(&r, 4096, 1);
    const uint64_t total = 5000000;
    std::thread producer([&r, total] {
        std::vector<float> packet(480);
        uint64_t next = 0;
        uint32_t seed = 1;
        while (next < total) {
            seed = seed * 1664525u + 1013904223u;
            uint64_t n = std::min<uint64_t>(1 + (seed >> 23) % 480, total - next);
            for (uint64_t i = 0; i < n; ++i) packet[i] = static_cast<float>((next + i) & 0xFFFFFF);
            if (ring_write(&r, packet.data(), n))
                next += n;
            else
                std::this_thread::yield();  // only in this check: the capture thread drops instead of retrying
        }
    });
    std::vector<float> buffer(1000);
    uint64_t received = 0, wrong = 0;
    while (received < total) {
        uint64_t n = ring_read(&r, buffer.data(), buffer.size());
        for (uint64_t i = 0; i < n; ++i)
            if (buffer[i] != static_cast<float>((received + i) & 0xFFFFFF)) ++wrong;
        received += n;
        if (n == 0) std::this_thread::yield();
    }
    producer.join();
    check("frames received", static_cast<double>(received), static_cast<double>(total), 0);
    check("frames out of order or corrupted", static_cast<double>(wrong), 0, 0);
}

// Oscillator frequency and the interpolated table against exact sine and cosine.
static void check_oscillator() {
    std::printf("oscillator and table\n");
    const double fs = 192000.0, f = 1234.5678;
    uint64_t step = nco_step(f, fs);
    check("oscillator frequency (Hz)", static_cast<double>(step) * fs / kTwoTo64, f, 1e-9);
    CosTable table;
    cos_table_init(&table);
    double worst = 0.0;
    uint64_t a = 0x0123456789ABCDEFull;
    for (int n = 0; n < 1000000; ++n) {
        double c, s, ce, se;
        nco_cos_sin(&table, a, &c, &s);
        nco_cos_sin_exact(a, &ce, &se);
        worst = std::max(worst, std::max(std::fabs(c - ce), std::fabs(s - se)));
        a += step;
    }
    double bound = (kTwoPi / 4096) * (kTwoPi / 4096) / 8;
    check("interpolated table error, against (2 pi / 4096)^2 / 8", worst, 0, bound * 1.01);
}

int main() {
    std::printf("checks of the engine core\n");
    check_ring_single_thread();
    check_gap_fill();
    check_ring_two_threads();
    check_oscillator();
    std::printf("%s\n", g_failures ? "SOME CHECKS FAILED" : "all checks passed");
    return g_failures ? 1 : 0;
}
