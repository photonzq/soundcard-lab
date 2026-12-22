// The scope's triggered average timed record by record (framework_plan.md, Section 139): scope_average_add, the
// engine's resampling of a record to its trigger's fraction of a frame (2 kAvgHalf = 32 taps) and its addition into the
// average, for spans of 10 ms, 100 ms and 1 s at 48 kHz and two channels, and 100 ms at 192 kHz and eight channels;
// beside it a prototype of case A, the same arithmetic with four output points in one pass, each point's 32 products
// added in the same order, so that its average must equal the engine's bit for bit (checked after the timing). Each
// case prints the median time a record over 9 rounds and the time a frame and channel. Compiled with the engine's own
// scope_average.cpp and nothing else:
//   cl /O2 /EHsc /std:c++20 /I<repo>/engine/src savg_bench.cpp <repo>/engine/src/scope_average.cpp
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <vector>

#include "scope_average.h"

static const double kPi = 3.14159265358979323846;

static double now_s() {
    return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

// A copy of scope_average.cpp's taps (bessel_i0 and taps_for), which are private to it.
static double bessel_i0(double x) {
    double sum = 1.0, term = 1.0;
    const double q = 0.25 * x * x;
    for (int k = 1; k < 60; ++k) {
        term *= q / (static_cast<double>(k) * k);
        sum += term;
        if (term < 1e-17 * sum) break;
    }
    return sum;
}

static void taps_for(double mu, double* taps) {
    const double norm = 1.0 / bessel_i0(kAvgBeta);
    for (int j = -kAvgHalf + 1; j <= kAvgHalf; ++j) {
        const double x = static_cast<double>(j) - mu;
        const double r = x / kAvgHalf, inside = 1.0 - r * r;
        const double win = inside > 0.0 ? bessel_i0(kAvgBeta * std::sqrt(inside)) * norm : 0.0;
        const double sinc = std::fabs(x) < 1e-12 ? 1.0 : std::sin(kPi * x) / (kPi * x);
        taps[j + kAvgHalf - 1] = sinc * win;
    }
}

// Case A's prototype: scope_average_add's arithmetic for an exponential average, four output points per pass.
static void add_four(std::vector<double>* acc, uint64_t span, uint32_t ch, uint64_t records, uint32_t count,
                     const float* x, double trigger_time, uint64_t pre) {
    const double t0 = trigger_time - static_cast<double>(pre);
    const double mu = t0 - std::floor(t0);
    double taps[2 * kAvgHalf];
    taps_for(mu, taps);
    double w = 1.0 / static_cast<double>(records + 1);
    if (records + 1 > count) w = 1.0 / count;
    for (uint32_t c = 0; c < ch; ++c) {
        double* a = acc->data() + static_cast<size_t>(c) * span;
        uint64_t i = 0;
        for (; i + 4 <= span; i += 4) {
            const float* p = x + (i * ch) + c;
            double v0 = 0.0, v1 = 0.0, v2 = 0.0, v3 = 0.0;
            for (int j = 0; j < 2 * kAvgHalf; ++j) {
                const double t = taps[j];
                const float* q = p + static_cast<size_t>(j) * ch;
                v0 += t * q[0];
                v1 += t * q[ch];
                v2 += t * q[2 * ch];
                v3 += t * q[3 * ch];
            }
            const double v[4] = {v0, v1, v2, v3};
            for (int k = 0; k < 4; ++k) {
                if (records == 0) a[i + k] = v[k];
                else a[i + k] += (v[k] - a[i + k]) * w;
            }
        }
        for (; i < span; ++i) {
            const float* p = x + (i * ch) + c;
            double v = 0.0;
            for (int j = 0; j < 2 * kAvgHalf; ++j) v += taps[j] * p[static_cast<size_t>(j) * ch];
            if (records == 0) a[i] = v;
            else a[i] += (v - a[i]) * w;
        }
    }
}

static void bench(uint64_t span, uint32_t ch, double fs) {
    ScopeAverage a;
    if (!scope_average_init(&a, ch, span)) {
        std::printf("span %llu: no memory\n", static_cast<unsigned long long>(span));
        return;
    }
    const uint32_t count = 16;
    const uint64_t pre = span / 4;
    scope_average_set(&a, SAVG_EXPONENTIAL, count, span, pre);  // never complete: every record is added
    const uint64_t need = scope_average_record_frames(&a);
    std::vector<float> rec(static_cast<size_t>(need) * ch);
    uint64_t lcg = 9;
    for (float& v : rec) {
        lcg = lcg * 6364136223846793005ull + 1442695040888963407ull;
        v = static_cast<float>(static_cast<double>(lcg >> 11) / 9007199254740992.0 - 0.5);
    }
    const int records = static_cast<int>(std::max<uint64_t>(4, 2000000 / (span * ch)));
    auto trig = [&](int r) { return 1000.0 + 0.37 * r + static_cast<double>(span); };
    std::vector<double> per, per4;
    std::vector<double> acc4(static_cast<size_t>(span) * ch, 0.0);
    uint64_t done4 = 0;
    for (int round = 0; round < 9; ++round) {
        double t0 = now_s();
        for (int r = 0; r < records; ++r) scope_average_add(&a, rec.data(), trig(r));
        per.push_back((now_s() - t0) / records);
        t0 = now_s();
        for (int r = 0; r < records; ++r) add_four(&acc4, span, ch, done4++, count, rec.data(), trig(r), pre);
        per4.push_back((now_s() - t0) / records);
    }
    // the same records in the same order into both: the averages must be equal bit for bit
    const bool same = std::memcmp(a.acc, acc4.data(), acc4.size() * sizeof(double)) == 0;
    std::sort(per.begin(), per.end());
    std::sort(per4.begin(), per4.end());
    const double t = per[per.size() / 2], t4 = per4[per4.size() / 2];
    std::printf("span %8llu frames (%7.1f ms at %3.0f kHz), %u channels: %8.3f ms a record, %6.2f ns a frame and "
                "channel; four a pass %8.3f ms, %6.2f ns (%.2f times); bit for bit the same: %s\n",
                static_cast<unsigned long long>(span), 1e3 * span / fs, fs / 1e3, ch, 1e3 * t,
                1e9 * t / static_cast<double>(span * ch), 1e3 * t4, 1e9 * t4 / static_cast<double>(span * ch), t / t4,
                same ? "yes" : "NO");
    scope_average_free(&a);
}

int main() {
    bench(480, 2, 48000.0);
    bench(4800, 2, 48000.0);
    bench(48000, 2, 48000.0);
    bench(19200, 8, 192000.0);
    return 0;
}
