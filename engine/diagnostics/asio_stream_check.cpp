// The ASIO stream on a real driver (asio_stream.h; framework_plan.md, Section 110.12, step 5): opens the driver with
// buffers for every channel, feeds an ingest and an output in memory, as the engine's stream slots are, for a few
// seconds, serving the driver's reset and latency requests from this thread, and reports what the callbacks and the
// rings show: the callbacks and their work against the half, the jumps of the position, the frames in each ring, the
// time stamps of Eq. (446) against a straight line through them, and the driver's messages. The outputs are silent
// unless --noise asks for uniform white noise at an rms level in dBFS, a different sequence on each output; then the
// delay from each output to each input is measured by cross-correlation (xcorr.h) and set against
// D = L_in + L_out (Eq. 447). Windows, with ENGINE_WITH_ASIO only.
//
//   asio_stream_check [--driver NAME] [--rate HZ (0: the driver's)] [--size N (0: preferred)] [--seconds S]
//                     [--noise DBFS]
#include <windows.h>

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <new>
#include <string>
#include <vector>

#include "asio_host.h"
#include "asio_stream.h"
#include "block_log.h"
#include "events.h"
#include "generator.h"
#include "ingest.h"
#include "output.h"
#include "ring.h"
#include "shm_layout.h"
#include "xcorr.h"

namespace {

struct Args {
    std::string driver;  // empty: the first one registered
    double rate = 0.0;
    int32_t size = 0;
    double seconds = 3.0;
    bool noise = false;
    double noise_dbfs = -40.0;
};

bool parse(int argc, char** argv, Args* a) {
    for (int i = 1; i < argc; ++i) {
        const bool more = i + 1 < argc;
        if (!std::strcmp(argv[i], "--driver") && more) a->driver = argv[++i];
        else if (!std::strcmp(argv[i], "--rate") && more) a->rate = std::atof(argv[++i]);
        else if (!std::strcmp(argv[i], "--size") && more) a->size = std::atoi(argv[++i]);
        else if (!std::strcmp(argv[i], "--seconds") && more) a->seconds = std::atof(argv[++i]);
        else if (!std::strcmp(argv[i], "--noise") && more) {
            a->noise = true;
            a->noise_dbfs = std::atof(argv[++i]);
        } else return false;
    }
    return a->rate >= 0 && a->size >= 0 && a->seconds >= 1.0 && a->seconds <= 60.0 && a->noise_dbfs <= -6.0;
}

struct Block {
    void* p = nullptr;
    uint64_t bytes = 0;
};
Block block_alloc(uint64_t bytes) {
    Block b = {::operator new(static_cast<size_t>(bytes), std::align_val_t(4096)), bytes};
    std::memset(b.p, 0, static_cast<size_t>(bytes));
    return b;
}
void block_free(Block* b) {
    if (b->p) ::operator delete(b->p, std::align_val_t(4096));
    b->p = nullptr;
}

uint64_t pow2_at_least(uint64_t n) {
    uint64_t p = 1;
    while (p < n) p <<= 1;
    return p;
}

// A straight line t = a + b x through the records' (position, time) pairs, and the spread of the times about it.
struct Line {
    uint64_t n = 0;
    double rate = 0.0;              // frames per second of the performance counter: 1e7 / b
    double rms_ms = 0.0, max_ms = 0.0;  // residuals
    double step_min_ms = 0.0, step_max_ms = 0.0;  // between consecutive times
};
Line fit(const std::vector<BlockRecord>& recs, bool skip_untimed) {
    Line L;
    std::vector<double> x, y;
    for (const BlockRecord& r : recs) {
        if (r.flags & BLK_GAP) continue;
        if (skip_untimed && r.qpc_100ns == 0) continue;
        x.push_back(static_cast<double>(r.device_position));
        y.push_back(static_cast<double>(r.qpc_100ns));
    }
    L.n = x.size();
    if (L.n < 3) return L;
    const double x0 = x[0], y0 = y[0];
    double sx = 0, sy = 0, sxx = 0, sxy = 0;
    for (size_t i = 0; i < x.size(); ++i) {
        const double u = x[i] - x0, v = y[i] - y0;
        sx += u;
        sy += v;
        sxx += u * u;
        sxy += u * v;
    }
    const double n = static_cast<double>(L.n);
    const double b = (n * sxy - sx * sy) / (n * sxx - sx * sx);
    const double a = (sy - b * sx) / n;
    L.rate = 1e7 / b;
    double ss = 0;
    for (size_t i = 0; i < x.size(); ++i) {
        const double r = (y[i] - y0) - (a + b * (x[i] - x0));
        ss += r * r;
        L.max_ms = std::max(L.max_ms, std::fabs(r) * 1e-4);
        if (i > 0) {
            const double d = (y[i] - y[i - 1]) * 1e-4;
            if (i == 1 || d < L.step_min_ms) L.step_min_ms = d;
            if (i == 1 || d > L.step_max_ms) L.step_max_ms = d;
        }
    }
    L.rms_ms = std::sqrt(ss / n) * 1e-4;
    return L;
}

std::vector<BlockRecord> records_of(const BlockRing& b) {
    std::vector<BlockRecord> out(static_cast<size_t>(b.capacity));
    uint64_t first = 0;
    const uint64_t n = blocks_copy_recent(&b, b.capacity - 1, out.data(), &first);
    out.resize(static_cast<size_t>(n));
    return out;
}

}  // namespace

int main(int argc, char** argv) {
    Args a;
    if (!parse(argc, argv, &a)) {
        std::printf("usage: asio_stream_check [--driver NAME] [--rate HZ] [--size N] [--seconds S (1 to 60)] "
                    "[--noise DBFS (-6 or lower)]\n");
        return 2;
    }
    AsioControl ctl;
    char err[512] = {};
    if (!ctl.start(err, sizeof(err))) {
        std::printf("%s\n", err);
        return 1;
    }
    std::vector<std::string> names;
    ctl.run([&] { names = asio_driver_names(); });
    if (names.empty()) {
        std::printf("no ASIO driver is registered\n");
        return 1;
    }
    const std::string driver = a.driver.empty() ? names[0] : a.driver;
    AsioStream s;
    bool ok = false;
    ctl.run([&] { ok = asio_stream_open(&s, driver.c_str(), ctl.window(), a.rate, a.size, err, sizeof(err)); });
    if (!ok) {
        std::printf("%s\n", err);
        return 1;
    }
    AsioCore& c = s.core;
    const uint32_t fs = static_cast<uint32_t>(std::lround(s.rate));
    const uint32_t N = static_cast<uint32_t>(s.size);
    const double half_ms = 1000.0 * N / s.rate;
    std::printf("driver \"%s\" (\"%s\", version %d): %.0f Hz, buffers of %u frames (%.3f ms), %u inputs, %u outputs\n",
                driver.c_str(), s.desc.name, s.desc.driver_version, s.rate, N, half_ms, c.inputs, c.outputs);
    for (const AsioChannelDesc& ch : s.desc.channels)
        std::printf("  %s %d: %s (%s)\n", ch.input ? "in " : "out", ch.index + 1, ch.name, asio_sample_type_name(ch.type));
    std::printf("  latencies: input %d frames, output %d frames, D = %d frames (%.3f ms); ASIOOutputReady: %s; the "
                "ingest takes %s\n",
                s.in_latency, s.out_latency, s.in_latency + s.out_latency, 1000.0 * (s.in_latency + s.out_latency) / s.rate,
                s.output_ready ? "supported" : "not supported", c.ingest_format == FMT_F32 ? "floats" : "32-bit words");

    // The rings, as the engine's slots would hold them: room for two seconds, the largest write at least a half.
    const uint64_t cap = pow2_at_least(2ull * fs), K = std::max<uint64_t>(N, 1024);
    const uint64_t blocks = pow2_at_least(static_cast<uint64_t>(a.seconds * s.rate / N) * 3 + 4096);
    Block in_mem, out_mem, ctl_mem;
    StreamViews iv{}, ov{};
    ControlViews cv{};
    {
        StreamLayout Li = stream_layout(cap, c.inputs, blocks), Lo = stream_layout(cap, c.outputs, blocks);
        in_mem = block_alloc(Li.total_bytes);
        out_mem = block_alloc(Lo.total_bytes);
        ControlLayout Lc = control_layout(1u << 14);
        ctl_mem = block_alloc(Lc.total_bytes);
        if (!stream_init(in_mem.p, in_mem.bytes, 1, fs, c.inputs, cap, K, blocks, &iv) ||
            !stream_init(out_mem.p, out_mem.bytes, 1, fs, c.outputs, cap, K, blocks, &ov) ||
            !control_init(ctl_mem.p, ctl_mem.bytes, 1u << 14, 1, 0, 100, &cv)) {
            std::printf("the rings could not be set up\n");
            return 1;
        }
    }
    Ingest in{};
    Output out{};
    Generator gen{};
    if (!ingest_init(&in, &iv.ring, &iv.blocks, &cv.events, c.ingest_format, c.inputs, fs, K, fs)) return 1;
    ingest_set_policy(&in, 0, false);  // asio_core.h: exact positions, every half kept, no time rule
    ingest_set_time_tolerance(&in, 0);
    gen_init(&gen, c.outputs, fs);
    const double rms = std::pow(10.0, a.noise_dbfs / 20.0);
    if (a.noise)
        for (uint32_t k = 0; k < c.outputs; ++k) gen_add_noise(&gen, 1u << k, rms, 1000 + k, false, 0, UINT64_MAX, 0);
    if (!output_init(&out, &ov.ring, &ov.blocks, &cv.events, 1, c.outputs, fs, K, &gen, 0.0)) return 1;
    std::printf("  outputs: %s\n", a.noise ? "uniform white noise, a different sequence on each" : "silent");
    if (a.noise) std::printf("  noise level: %.1f dBFS rms (%.4f), peaks %.4f\n", a.noise_dbfs, rms, rms * std::sqrt(3.0));

    ctl.run([&] { ok = asio_stream_start(&s, &in, &out, err, sizeof(err)); });
    if (!ok) {
        std::printf("%s\n", err);
        ctl.run([&] { asio_stream_close(&s); });
        return 1;
    }
    uint32_t resets_served = 0, latencies_served = 0, reopen_failures = 0;
    const ULONGLONG end = GetTickCount64() + static_cast<ULONGLONG>(a.seconds * 1000.0);
    while (GetTickCount64() < end) {  // the driver's requests, served as the engine's main thread will
        Sleep(20);
        if (s.reset_requests.load() != resets_served) {
            resets_served = s.reset_requests.load();
            ctl.run([&] { ok = asio_stream_reopen(&s, ctl.window(), err, sizeof(err)); });
            if (!ok) {
                ++reopen_failures;
                std::printf("  reopening after a reset request: %s\n", err);
                break;
            }
        }
        if (s.latency_requests.load() != latencies_served) {
            latencies_served = s.latency_requests.load();
            ctl.run([&] { asio_stream_update_latencies(&s, err, sizeof(err)); });
        }
    }
    ctl.run([&] { asio_stream_stop(&s); });

    // ---- the report ----
    const AsioStreamCounts& k = s.counts;
    const uint64_t calls = k.callbacks.load();
    std::printf("run of %.1f s\n", a.seconds);
    std::printf("  callbacks: %llu (%.1f expected from the rate), without time information %llu, without a position "
                "%llu\n",
                static_cast<unsigned long long>(calls), a.seconds * s.rate / N,
                static_cast<unsigned long long>(k.without_time_info.load()),
                static_cast<unsigned long long>(k.without_position.load()));
    std::printf("  the callback's work: mean %.4f ms, longest %.4f ms, against a half of %.4f ms; longer than a half: "
                "%llu\n",
                calls ? k.work_sum_100ns.load() * 1e-4 / static_cast<double>(calls) : 0.0, k.work_max_100ns.load() * 1e-4,
                half_ms, static_cast<unsigned long long>(k.late.load()));
    std::printf("  positions: jumps %llu (%llu frames), back %llu, restarts %llu\n",
                static_cast<unsigned long long>(c.jumps.load()), static_cast<unsigned long long>(c.jumped_frames.load()),
                static_cast<unsigned long long>(c.backs.load()), static_cast<unsigned long long>(c.restarts.load()));
    std::printf("  the driver's messages: reset requests %llu, resyncs %llu, overloads %llu, latencies changed %llu, "
                "rate changes %llu; reopenings %u (%u failed)\n",
                static_cast<unsigned long long>(k.resets.load()), static_cast<unsigned long long>(k.resyncs.load()),
                static_cast<unsigned long long>(k.overloads.load()),
                static_cast<unsigned long long>(k.latency_changes.load()),
                static_cast<unsigned long long>(k.rate_changes.load()), resets_served, reopen_failures);
    const IngestCounters& ic = in.counters;
    const uint64_t wi = ring_write_count(&iv.ring), wo = ring_write_count(&ov.ring);
    std::printf("  input ring: %llu frames; packets %llu, gaps %llu (%llu frames), sessions %llu, discontinuities %llu, "
                "refused %llu, repeats dropped %llu, clipped samples %llu\n",
                static_cast<unsigned long long>(wi), static_cast<unsigned long long>(ic.packets.load()),
                static_cast<unsigned long long>(ic.gap_events.load()), static_cast<unsigned long long>(ic.gap_frames.load()),
                static_cast<unsigned long long>(ic.sessions.load()),
                static_cast<unsigned long long>(ic.discontinuities.load()),
                static_cast<unsigned long long>(ic.refused_packets.load()),
                static_cast<unsigned long long>(ic.repeats_dropped.load()),
                static_cast<unsigned long long>(ic.clipped_samples.load()));
    std::printf("  output ring: %llu frames; renders %llu, underruns %llu (%llu frames skipped), clipped samples %llu\n",
                static_cast<unsigned long long>(wo), static_cast<unsigned long long>(out.counters.packets.load()),
                static_cast<unsigned long long>(out.counters.underruns.load()),
                static_cast<unsigned long long>(out.counters.skipped_frames.load()),
                static_cast<unsigned long long>(out.counters.clipped_samples.load()));
    const std::vector<BlockRecord> ir = records_of(iv.blocks), orc = records_of(ov.blocks);
    const Line li = fit(ir, true), lo = fit(orc, true);
    std::printf("  input times (Eq. 446) against a line through %llu records: rate %.3f frames/s, residuals rms %.4f "
                "ms, largest %.4f ms; steps between them from %.4f to %.4f ms\n",
                static_cast<unsigned long long>(li.n), li.rate, li.rms_ms, li.max_ms, li.step_min_ms, li.step_max_ms);
    std::printf("  output times (play position n0 - L_out) through %llu records: rate %.3f frames/s, residuals rms "
                "%.4f ms, largest %.4f ms\n",
                static_cast<unsigned long long>(lo.n), lo.rate, lo.rms_ms, lo.max_ms);

    // The delay from each output to each input, over the last second but the final 0.2 s.
    if (a.noise && c.inputs > 0 && c.outputs > 0) {
        const uint64_t M = fs / 2, max_lag = fs / 10, margin = fs / 5;
        const uint64_t w = std::min(wi, wo);
        if (w > M + max_lag + margin + fs / 2) {
            const uint64_t a0 = w - margin - max_lag - M;
            std::vector<float> x(M), y(M + max_lag);
            std::printf("  delay from output to input over %llu frames (lags 0 to %llu), D = %d frames:\n",
                        static_cast<unsigned long long>(M), static_cast<unsigned long long>(max_lag),
                        s.in_latency + s.out_latency);
            for (uint32_t ki = 0; ki < c.inputs; ++ki) {
                for (uint64_t m = 0; m < M + max_lag; ++m) y[m] = ring_frame(&iv.ring, a0 + m)[ki];
                double best_q = 0.0;
                DelayEstimate best{};
                uint32_t best_o = 0;
                for (uint32_t ko = 0; ko < c.outputs; ++ko) {
                    for (uint64_t m = 0; m < M; ++m) x[m] = ring_frame(&ov.ring, a0 + m)[ko];
                    const DelayEstimate d = estimate_delay(x.data(), M, y.data(), M + max_lag, 0,
                                                           static_cast<int64_t>(max_lag));
                    if (d.ok && std::fabs(d.quality) > best_q) {
                        best_q = std::fabs(d.quality);
                        best = d;
                        best_o = ko;
                    }
                }
                double ss = 0;
                for (uint64_t m = 0; m < M; ++m) ss += static_cast<double>(y[m]) * y[m];
                const double in_dbfs = ss > 0 ? 10.0 * std::log10(ss / M) : -400.0;
                if (best_q > 0.1)
                    std::printf("    in %u: from out %u, lag %.2f frames (D %+.2f), quality %.4f, gain %+.2f dB, level "
                                "%.1f dBFS rms\n",
                                ki + 1, best_o + 1, best.lag, best.lag - (s.in_latency + s.out_latency), best.quality,
                                20.0 * std::log10(std::sqrt(ss / M) / rms), in_dbfs);
                else
                    std::printf("    in %u: no output found in it (best quality %.4f), level %.1f dBFS rms\n", ki + 1,
                                best_q, in_dbfs);
            }
        } else {
            std::printf("  too few frames for the delay\n");
        }
    }

    const bool pass = calls > 0 && c.switches.load() == calls && k.without_position.load() == 0 && c.jumps.load() == 0 &&
                      c.backs.load() == 0 && ic.refused_packets.load() == 0 && reopen_failures == 0 &&
                      wi == calls * N + ic.gap_frames.load() && wo == calls * N + out.counters.skipped_frames.load();
    std::printf("%s: every callback served, its frames in both rings, no jump, no refusal\n", pass ? "PASS" : "FAIL");
    ctl.run([&] { asio_stream_close(&s); });
    ctl.stop();
    ingest_free(&in);
    output_free(&out);
    gen_free(&gen);
    block_free(&in_mem);
    block_free(&out_mem);
    block_free(&ctl_mem);
    return pass ? 0 : 1;
}
