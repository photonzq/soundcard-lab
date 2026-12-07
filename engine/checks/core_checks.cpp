// Plain check runner for the engine's portable core. Each check prints its value, reference, error and tolerance;
// the program returns 1 if any check fails. Nothing here needs an audio device.
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <new>
#include <thread>
#include <vector>

#include "block_log.h"
#include "events.h"
#include "fft.h"
#include "ingest.h"
#include "nco.h"
#include "ring.h"
#include "seqlock.h"
#include "shm_layout.h"
#include "spectrum.h"
#include "stream_reader.h"
#include "test_source.h"

static int g_failures = 0;
static const double kPiD = 3.14159265358979323846;

static void check(const char* name, double value, double reference, double tolerance) {
    double error = std::fabs(value - reference);
    bool ok = error <= tolerance;
    if (!ok) ++g_failures;
    std::printf("  %s %s: value %.9g, reference %.9g, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL", name, value,
                reference, error, tolerance);
}

// A block of zeroed, page-aligned memory standing in for a mapping.
struct Block {
    void* p;
    uint64_t bytes;
};
static Block block_alloc(uint64_t bytes) {
    Block b = {::operator new(static_cast<size_t>(bytes), std::align_val_t(4096)), bytes};
    std::memset(b.p, 0, static_cast<size_t>(bytes));
    return b;
}
static void block_free(Block* b) { ::operator delete(b->p, std::align_val_t(4096)); }

// A stream in heap memory, as the engine lays it out in a mapping.
struct TestStream {
    Block mem;
    StreamViews v;
};
static bool test_stream(TestStream* t, uint64_t capacity, uint32_t channels, uint64_t largest, uint64_t blocks) {
    StreamLayout L = stream_layout(capacity, channels, blocks);
    t->mem = block_alloc(L.total_bytes);
    return stream_init(t->mem.p, t->mem.bytes, 1, 48000, channels, capacity, largest, blocks, &t->v);
}

// ---- ring --------------------------------------------------------------------------------------------------------

static void check_ring_single_thread() {
    std::printf("ring on caller memory, one thread\n");
    TestStream t;
    test_stream(&t, 256, 2, 64, 64);
    Ring* r = &t.v.ring;
    const uint64_t start = (uint64_t{1} << 32) - 100;  // the counts cross 2^32 during the check
    ring_reset(r, start);
    ring_hold_from(r, start);  // a lossless reader holds the writer back from the start
    std::vector<sample_t> in(2 * 200), out(2 * 300);
    for (int i = 0; i < 400; ++i) in[i] = static_cast<sample_t>(i);
    bool w1 = ring_write(r, in.data(), 200);
    uint64_t n1 = ring_read(r, out.data(), 150);
    bool w2 = ring_write(r, in.data(), 200);  // 50 unread + 200 = 250 frames, fits in 256 and wraps
    bool w3 = ring_write(r, in.data(), 10);   // 260 would not fit: refused
    check("first packet accepted", w1, 1, 0);
    check("frames read", static_cast<double>(n1), 150, 0);
    check("wrapping packet accepted", w2, 1, 0);
    check("packet that does not fit refused while held", w3, 0, 0);
    check("write count past 2^32 (frames)", static_cast<double>(ring_write_count(r) - (uint64_t{1} << 32)), 300, 0);
    uint64_t n2 = ring_read(r, out.data(), 300);
    check("frames read after the wrap", static_cast<double>(n2), 250, 0);
    double worst = 0.0;
    for (int f = 0; f < 250; ++f) {
        int src = f < 50 ? 150 + f : f - 50;
        for (int c = 0; c < 2; ++c) worst = std::max(worst, double{std::fabs(out[2 * f + c] - in[2 * src + c])});
    }
    check("content after the wrap (largest difference)", worst, 0, 0);
    ring_release_hold(r);
    bool w4 = ring_write(r, in.data(), 200) && ring_write(r, in.data(), 200);  // overwriting is allowed again
    check("packets accepted without a hold (overwriting)", w4, 1, 0);
    block_free(&t.mem);
}

// ---- ingest ------------------------------------------------------------------------------------------------------

static void check_ingest() {
    std::printf("ingest: index, gaps, sessions, refusal\n");
    TestStream t;
    test_stream(&t, 1024, 1, 128, 256);
    ControlLayout CL = control_layout(64);
    Block cmem = block_alloc(CL.total_bytes);
    ControlViews cv;
    control_init(cmem.p, cmem.bytes, 64, 1, 0, 100, &cv);
    Ingest in;
    ingest_init(&in, &t.v.ring, &t.v.blocks, &cv.events, FMT_F32, 1, 48000, 128, 300);
    ingest_set_policy(&in, 0, false);  // identical packets with made-up time stamps: no repeat test here
    std::vector<float> packet(100, 1.0f);

    // Positions 0, 100, then 250 (50 frames lost), 350.
    const uint64_t pos[] = {1000, 1100, 1250, 1350};  // the device position need not start at 0
    for (uint64_t p : pos) ingest_packet(&in, packet.data(), 100, p, p * 10, 0);
    check("write count after a gap of 50 (frames)", static_cast<double>(ring_write_count(&t.v.ring)), 450, 0);
    check("gap events", static_cast<double>(in.counters.gap_events.load()), 1, 0);
    check("gap frames", static_cast<double>(in.counters.gap_frames.load()), 50, 0);
    std::vector<sample_t> out(1024);
    LossyCopy c = ring_copy_lossy(&t.v.ring, 0, 450, 128, out.data());
    int zeros = 0, ones = 0;
    for (uint64_t i = 0; i < c.frames; ++i) (out[i] == 0.0f ? zeros : ones) += 1;
    check("zero frames in the ring", zeros, 50, 0);
    check("data frames in the ring", ones, 400, 0);
    BlockRecord recs[16];
    bool complete = false;
    uint64_t n = blocks_copy_since(&t.v.blocks, 0, recs, 16, &complete);
    check("block records (4 packets and 1 gap)", static_cast<double>(n), 5, 0);
    check("first record marks the session start", (recs[0].flags & BLK_SESSION_START) != 0, 1, 0);
    check("gap record at index 200, 50 frames", (recs[2].flags & BLK_GAP) && recs[2].first_index == 200 &&
                                                    recs[2].frames == 50, 1, 0);
    DataPiece pc[8];
    uint32_t np = 0;
    uint64_t handled = blocks_pieces(recs, n, 100, 450, false, pc, 8, &np);
    check("pieces of data in [100, 450): [100, 200) and, after the gap, [250, 450)",
          np == 2 && handled == 450 && pc[0].first_index == 100 && pc[0].frames == 100 && !pc[0].after_break &&
              pc[1].first_index == 250 && pc[1].frames == 200 && pc[1].after_break,
          1, 0);

    // The device position steps back: a new session at the current write count.
    ingest_packet(&in, packet.data(), 100, 1300, 0, 0);
    check("position back starts a new session", static_cast<double>(in.counters.sessions.load()), 2, 0);
    check("index continues after the step back (frames)", static_cast<double>(ring_write_count(&t.v.ring)), 550, 0);
    // A gap longer than gap_max (300): a new session, no zeros.
    ingest_packet(&in, packet.data(), 100, 1400 + 500, 0, 0);
    check("long gap starts a new session", static_cast<double>(in.counters.sessions.load()), 3, 0);
    check("no zeros written for the long gap (frames)", static_cast<double>(ring_write_count(&t.v.ring)), 650, 0);

    // Refusal: hold from the current count, fill the ring, refuse, then make room and fill the gap.
    Ring* r = &t.v.ring;
    ring_hold_from(r, ring_write_count(r));
    uint64_t p = 2000;
    int refused = 0;
    for (int k = 0; k < 12; ++k, p += 100)
        if (ingest_packet(&in, packet.data(), 100, p, 0, 0) == INGEST_REFUSED) ++refused;
    check("packets refused once 1024 frames are held", refused, 2, 0);
    std::vector<sample_t> sink(1024);
    ring_read(r, sink.data(), 1024);  // the reader catches up
    uint64_t before = ring_write_count(r);
    ingest_packet(&in, packet.data(), 100, p, 0, 0);
    check("gap filled after the reader made room (frames)", static_cast<double>(ring_write_count(r) - before), 300,
          0);
    n = blocks_copy_since(&t.v.blocks, before, recs, 16, &complete);
    bool after_refusal = false;
    for (uint64_t j = 0; j < n; ++j)
        if (recs[j].first_index == before && (recs[j].flags & BLK_AFTER_REFUSAL)) after_refusal = true;
    check("the gap record says it followed a refusal", after_refusal, 1, 0);

    // A silent packet is written as zeros.
    ring_release_hold(r);
    std::vector<float> loud(100, 0.5f);
    uint64_t at = ring_write_count(r);
    ingest_packet(&in, loud.data(), 100, p + 100, 0, BLK_SILENT);
    c = ring_copy_lossy(r, at, 100, 128, out.data());
    double peak = 0;
    for (uint64_t i = 0; i < c.frames; ++i) peak = std::max(peak, double{std::fabs(out[i])});
    check("silent packet written as zeros (largest value)", peak, 0, 0);
    uint64_t ev = event_count(&cv.events);
    check("events recorded (sessions, gaps, refusal, long gap, step back)", ev >= 7, 1, 0);
    ingest_free(&in);
    block_free(&cmem);
    block_free(&t.mem);
}

// ---- readers the writer does not wait for (Eq. 7) -----------------------------------------------------------------

static void check_lossy_reader() {
    std::printf("lossy reader against a writer that never waits (Eq. 7)\n");
    TestStream t;
    const uint64_t K = 480;
    test_stream(&t, 8192, 1, K, 64);
    Ring* r = &t.v.ring;
    const uint64_t total = 4000000;
    std::atomic<int> done{0};
    std::thread writer([&] {
        std::vector<sample_t> packet(K);
        uint64_t w = 0;
        uint32_t seed = 7;
        while (w < total) {
            seed = seed * 1664525u + 1013904223u;
            uint64_t n = std::min<uint64_t>(1 + (seed >> 22) % K, total - w);
            for (uint64_t i = 0; i < n; ++i) packet[i] = static_cast<sample_t>((w + i) & 0xFFFFFF);
            ring_write(r, packet.data(), n);  // no hold: overwrites, never refuses
            w += n;
        }
        done.store(1);
    });
    std::vector<sample_t> buf(3000);
    uint64_t next = 0, received = 0, missed = 0, wrong = 0, stalls = 0;
    while (true) {
        bool finished = done.load() != 0;
        LossyCopy c = ring_copy_lossy(r, next, buf.size(), K, buf.data());
        if (c.first_index < next) ++wrong;  // never returns frames before the request
        for (uint64_t i = 0; i < c.frames; ++i)
            if (buf[i] != static_cast<sample_t>((c.first_index + i) & 0xFFFFFF)) ++wrong;
        missed += c.missed;
        received += c.frames;
        next = c.first_index + c.frames;
        if (finished && next >= total) break;
        if ((received / 100000) % 7 == 3 && stalls < 50) {  // stall now and then, longer than the ring lasts
            ++stalls;
            std::this_thread::sleep_for(std::chrono::microseconds(500));
        }
    }
    writer.join();
    check("frames received plus frames missed equal frames written", static_cast<double>(received + missed),
          static_cast<double>(total), 0);
    check("frames with a value other than their index", static_cast<double>(wrong), 0, 0);
    std::printf("  (received %llu, missed %llu over %llu stalls)\n", static_cast<unsigned long long>(received),
                static_cast<unsigned long long>(missed), static_cast<unsigned long long>(stalls));
    block_free(&t.mem);
}

// ---- event ring with several writers ------------------------------------------------------------------------------

static void check_events() {
    std::printf("event ring, four writers and one reader\n");
    ControlLayout L = control_layout(1024);
    Block mem = block_alloc(L.total_bytes);
    ControlViews cv;
    control_init(mem.p, mem.bytes, 1024, 1, 0, 100, &cv);
    const int writers = 4;
    const uint64_t per = 200000;
    std::atomic<int> running{writers};
    std::vector<std::thread> th;
    for (int w = 0; w < writers; ++w)
        th.emplace_back([&, w] {
            for (uint64_t k = 0; k < per; ++k)
                event_write(&cv.events, EV_MARK, uint64_t(w) * 1000000000ull + k, 0, 0, uint64_t(w), k, "x");
            running.fetch_sub(1);
        });
    uint64_t read_ok = 0, torn = 0;
    while (running.load() > 0) {
        uint64_t c = event_count(&cv.events);
        for (uint64_t i = c > 512 ? c - 512 : 0; i < c; ++i) {
            EventData e;
            if (!event_read(&cv.events, i, &e)) continue;
            ++read_ok;
            if (e.index != e.arg0 * 1000000000ull + e.arg1 || e.number != i) ++torn;
        }
    }
    for (auto& x : th) x.join();
    check("events reserved", static_cast<double>(event_count(&cv.events)), double(writers * per), 0);
    check("records accepted while writing that were inconsistent", static_cast<double>(torn), 0, 0);
    uint64_t c = event_count(&cv.events), last_ok = 0;
    for (uint64_t i = c - 1024; i < c; ++i) {
        EventData e;
        if (event_read(&cv.events, i, &e) && e.index == e.arg0 * 1000000000ull + e.arg1) ++last_ok;
    }
    check("the last 1024 events all readable after the writers stopped", static_cast<double>(last_ok), 1024, 0);
    std::printf("  (%llu records read while writing)\n", static_cast<unsigned long long>(read_ok));
    block_free(&mem);
}

// ---- seqlock -----------------------------------------------------------------------------------------------------

static void check_seqlock() {
    std::printf("state record with its sequence count\n");
    ControlLayout L = control_layout(64);
    Block mem = block_alloc(L.total_bytes);
    ControlViews cv;
    control_init(mem.p, mem.bytes, 64, 1, 0, 100, &cv);
    std::atomic<int> stop{0};
    std::thread writer([&] {
        StateFields f;
        std::memset(&f, 0, sizeof(f));
        for (uint64_t v = 1; stop.load() == 0; ++v) {
            f.packets = f.gap_events = f.gap_frames = f.refused_packets = f.write_count = v;
            std::snprintf(f.device_name, sizeof(f.device_name), "%llu", static_cast<unsigned long long>(v));
            state_write(cv.state, &f);
        }
    });
    uint64_t reads = 0, mixed = 0, failed = 0;
    auto t_end = std::chrono::steady_clock::now() + std::chrono::milliseconds(300);
    while (std::chrono::steady_clock::now() < t_end) {
        StateFields f;
        if (!state_read(cv.state, &f)) {
            ++failed;
            continue;
        }
        if (f.packets == 0) continue;  // the zeroed record before the writer's first update
        ++reads;
        char expect[128];
        std::snprintf(expect, sizeof(expect), "%llu", static_cast<unsigned long long>(f.packets));
        if (f.gap_events != f.packets || f.gap_frames != f.packets || f.refused_packets != f.packets ||
            f.write_count != f.packets || std::strcmp(expect, f.device_name) != 0)
            ++mixed;
    }
    stop.store(1);
    writer.join();
    check("consistent copies with fields from two updates", static_cast<double>(mixed), 0, 0);
    // The writer here rewrites the record without pause, so a copy nearly always overlaps an update; the engine writes
    // it once per heartbeat. A reader that gives up after 1000 attempts simply reads again later.
    std::printf("  (%llu reads; %llu gave up after 1000 attempts against a writer that never pauses)\n",
                static_cast<unsigned long long>(reads), static_cast<unsigned long long>(failed));
    block_free(&mem);
}

// ---- FFT and spectrum --------------------------------------------------------------------------------------------

static void check_fft() {
    std::printf("real FFT against a direct DFT in double precision\n");
    const uint32_t sizes[] = {64, 60, 97, 1000, 4096};
    for (uint32_t n : sizes) {
        std::vector<float> x(n), out(n + 2), work(n);
        uint32_t seed = n;
        for (uint32_t i = 0; i < n; ++i) {
            seed = seed * 1664525u + 1013904223u;
            x[i] = static_cast<float>((seed >> 8) / 16777216.0 - 0.5);
        }
        FftReal* f = fft_real_create(n);
        fft_real_forward(f, x.data(), out.data(), work.data());
        double worst = 0, largest = 0;
        for (uint32_t k = 0; k <= n / 2; ++k) {
            double re = 0, im = 0;
            for (uint32_t i = 0; i < n; ++i) {
                double a = -2.0 * kPiD * double(k) * double(i) / n;
                re += x[i] * std::cos(a);
                im += x[i] * std::sin(a);
            }
            worst = std::max(worst, std::hypot(out[2 * k] - re, out[2 * k + 1] - im));
            largest = std::max(largest, std::hypot(re, im));
        }
        char name[96];
        std::snprintf(name, sizeof(name), "N = %u: largest error relative to largest |X_k|", n);
        check(name, worst / largest, 0, 1e-5);
        fft_real_destroy(f);
    }
}

// Tone power: the density summed over +-half_width bins around the peak, times the bin width.
static double tone_power(const std::vector<double>& psd, double bin_hz, uint32_t peak, uint32_t half_width) {
    double p = 0;
    for (uint32_t k = peak > half_width ? peak - half_width : 0; k <= peak + half_width && k < psd.size(); ++k)
        p += psd[k] * bin_hz;
    return p;
}

static void check_welch() {
    std::printf("averaged spectrum (Welch)\n");
    const double fs = 48000.0;
    // A bin-centred sine with the Hann window reads A^2 / 2 in the power spectrum.
    {
        WelchConfig cfg = {4096, 2048, 1, WIN_HANN, fs, true};
        Welch w;
        welch_init(&w, &cfg);
        const double A = 0.5, f0 = 100 * fs / 4096;
        std::vector<sample_t> x(4096 * 8);
        for (size_t i = 0; i < x.size(); ++i) x[i] = static_cast<sample_t>(A * std::sin(2 * kPiD * f0 * i / fs));
        welch_feed(&w, x.data(), x.size(), 0);
        std::vector<double> pw(welch_bins(&w));
        welch_power(&w, 0, pw.data());
        check("Hann, bin-centred sine: power at the bin / (A^2/2)", pw[100] / (A * A / 2), 1, 1e-5);
        check("segments for 8 nfft at 50 % overlap", static_cast<double>(w.segments), 15, 0);
        welch_free(&w);
    }
    // Between bins, the flat-top window reads the amplitude within 0.02 dB.
    {
        WelchConfig cfg = {4096, 2048, 1, WIN_FLATTOP, fs, true};
        Welch w;
        welch_init(&w, &cfg);
        const double A = 0.25, f0 = 100.5 * fs / 4096;
        std::vector<sample_t> x(4096 * 4);
        for (size_t i = 0; i < x.size(); ++i) x[i] = static_cast<sample_t>(A * std::sin(2 * kPiD * f0 * i / fs));
        welch_feed(&w, x.data(), x.size(), 0);
        std::vector<double> pw(welch_bins(&w));
        welch_power(&w, 0, pw.data());
        double best = std::max(pw[100], pw[101]);
        check("flat-top, sine half a bin off: level error (dB)", 10 * std::log10(best / (A * A / 2)), 0, 0.02);
        welch_free(&w);
    }
    // White Gaussian noise of standard deviation sigma has a one-sided density 2 sigma^2 / fs.
    {
        WelchConfig cfg = {1024, 512, 1, WIN_HANN, fs, true};
        Welch w;
        welch_init(&w, &cfg);
        const double sigma = 0.1;
        std::vector<sample_t> x(1024 * 1001);
        uint64_t s = 12345;
        for (size_t i = 0; i < x.size(); i += 2) {
            auto u = [&s]() {
                s ^= s >> 12;
                s ^= s << 25;
                s ^= s >> 27;
                return ((s * 2685821657736338717ull) >> 11) * (1.0 / 9007199254740992.0) + 1e-300;
            };
            double u1 = u(), u2 = u(), m = std::sqrt(-2 * std::log(u1));
            x[i] = static_cast<sample_t>(sigma * m * std::cos(2 * kPiD * u2));
            x[i + 1] = static_cast<sample_t>(sigma * m * std::sin(2 * kPiD * u2));
        }
        welch_feed(&w, x.data(), x.size(), 0);
        std::vector<double> psd(welch_bins(&w));
        welch_density(&w, 0, psd.data());
        double mean = 0;
        for (uint32_t k = 1; k < 512; ++k) mean += psd[k];
        mean /= 511;
        check("white noise: mean density / (2 sigma^2 / fs)", mean / (2 * sigma * sigma / fs), 1, 0.01);
        welch_free(&w);
    }
}

// ---- end to end: test source, ingest, reader, spectrum ------------------------------------------------------------

static void check_end_to_end() {
    std::printf("end to end: test source with injected faults, reader, spectrum\n");
    TestSourceConfig cfg;
    std::memset(&cfg, 0, sizeof(cfg));
    cfg.sample_rate = 48000;
    cfg.channels = 2;
    cfg.packet_frames = 480;
    cfg.packet_jitter = 100;
    cfg.tones[0] = {1000.0, 0.25};
    cfg.n_tones = 1;
    cfg.noise_rms = 1e-4;
    cfg.seed = 99;
    cfg.real_time = false;
    cfg.total_frames = 48000 * 4;
    cfg.faults[0] = {48000, FAULT_GAP, 2000};
    cfg.faults[1] = {96000, FAULT_DISCONTINUITY, 0};
    cfg.faults[2] = {144000, FAULT_POSITION_BACK, 300};
    cfg.n_faults = 3;
    const uint64_t K = test_source_largest_packet(&cfg);
    TestStream t;
    test_stream(&t, 1 << 19, 2, K, 4096);  // long enough to hold the whole run
    Ingest in;
    ingest_init(&in, &t.v.ring, &t.v.blocks, nullptr, FMT_F32, 2, 48000, K, 48000);
    test_source_run(&cfg, &in, nullptr);
    check("gap events", static_cast<double>(in.counters.gap_events.load()), 1, 0);
    check("gap frames", static_cast<double>(in.counters.gap_frames.load()), 2000, 0);
    check("sessions (start, step back)", static_cast<double>(in.counters.sessions.load()), 2, 0);
    check("discontinuities", static_cast<double>(in.counters.discontinuities.load()), 1, 0);

    StreamReader rd;
    reader_init(&rd, &t.v, 10000);
    reader_start_at(&rd, 0);
    WelchConfig wc = {4096, 2048, 2, WIN_HANN, 48000.0, true};
    Welch w;
    welch_init(&w, &wc);
    int breaks = 0;
    uint64_t data_frames = 0;
    for (;;) {
        ReadResult res = reader_poll(&rd);
        if (res.frames == 0) break;
        for (uint32_t i = 0; i < res.n_pieces; ++i) {
            const DataPiece* pc = &res.pieces[i];
            if (pc->after_break) {
                ++breaks;
                welch_break(&w);
            }
            welch_feed(&w, rd.buf + (pc->first_index - res.first_index) * 2, pc->frames, pc->first_index);
            data_frames += pc->frames;
        }
    }
    check("breaks the reader found (session start, gap, discontinuity, step back)", breaks, 4, 0);
    check("frames missed by the reader", static_cast<double>(rd.missed_total), 0, 0);
    check("frames of data handed on (all written frames minus the gap)", static_cast<double>(data_frames),
          static_cast<double>(ring_write_count(&t.v.ring) - 2000), 0);
    std::vector<double> psd(welch_bins(&w));
    for (uint32_t c = 0; c < 2; ++c) {
        welch_density(&w, c, psd.data());
        uint32_t peak = 3;
        for (uint32_t k = 3; k < psd.size(); ++k)
            if (psd[k] > psd[peak]) peak = k;
        double level = 10 * std::log10(2 * tone_power(psd, welch_bin_hz(&w), peak, 6));
        double expect = 20 * std::log10(0.25);
        char name[96];
        std::snprintf(name, sizeof(name), "channel %u: peak bin frequency (Hz)", c);
        check(name, peak * welch_bin_hz(&w), 1000.0, welch_bin_hz(&w));
        std::snprintf(name, sizeof(name), "channel %u: tone level (dBFS)", c);
        check(name, level, expect, 0.05);
    }
    welch_free(&w);
    reader_free(&rd);
    ingest_free(&in);
    block_free(&t.mem);
}

// ---- jittering positions and repeated packets --------------------------------------------------------------------

// A source whose reported positions jitter by +-20 frames and which repeats three packets, as the built-in
// microphone did in exclusive event-driven mode. With a tolerance of 48 frames every genuine frame is written once,
// without zeros or new sessions; with a tolerance of 0 the same stream is cut into gaps and sessions.
static uint64_t run_jitter_source(uint64_t tolerance, Ingest* in, TestStream* t) {
    TestSourceConfig cfg;
    std::memset(&cfg, 0, sizeof(cfg));
    cfg.sample_rate = 48000;
    cfg.channels = 2;
    cfg.packet_frames = 480;
    cfg.tones[0] = {1000.0, 0.25};
    cfg.n_tones = 1;
    cfg.noise_rms = 1e-4;
    cfg.position_jitter = 20;
    cfg.seed = 5;
    cfg.total_frames = 48000 * 2;
    cfg.faults[0] = {10000, FAULT_REPEAT, 0};
    cfg.faults[1] = {30000, FAULT_REPEAT, 0};
    cfg.faults[2] = {60000, FAULT_REPEAT, 0};
    cfg.n_faults = 3;
    test_stream(t, 1 << 18, 2, 480, 1024);
    ingest_init(in, &t->v.ring, &t->v.blocks, nullptr, FMT_F32, 2, 48000, 480, 48000);
    ingest_set_policy(in, tolerance, true);
    test_source_run(&cfg, in, nullptr);
    return cfg.total_frames;
}

static void check_jitter_and_repeats() {
    std::printf("jittering positions and repeated packets\n");
    TestStream t;
    Ingest in;
    uint64_t produced = run_jitter_source(48, &in, &t);
    check("repeated packets dropped", static_cast<double>(in.counters.repeats_dropped.load()), 3, 0);
    check("frames written equal frames produced", static_cast<double>(ring_write_count(&t.v.ring)),
          static_cast<double>(produced), 0);
    check("gap events", static_cast<double>(in.counters.gap_events.load()), 0, 0);
    check("sessions", static_cast<double>(in.counters.sessions.load()), 1, 0);
    // Each correction compares two jittered positions, so it can reach twice the jitter.
    check("largest position correction within twice the jitter (frames)",
          in.counters.largest_correction.load() <= 40 && in.counters.largest_correction.load() > 0, 1, 0);
    // The ring holds the tone without a break: its spectrum gives the exact level.
    WelchConfig wc = {4096, 2048, 2, WIN_HANN, 48000.0, true};
    Welch w;
    welch_init(&w, &wc);
    std::vector<sample_t> buf(static_cast<size_t>(produced) * 2);
    LossyCopy c = ring_copy_lossy(&t.v.ring, 0, produced, 480, buf.data());
    welch_feed(&w, buf.data(), c.frames, c.first_index);
    std::vector<double> psd(welch_bins(&w));
    welch_density(&w, 0, psd.data());
    uint32_t peak = 3;
    for (uint32_t k = 3; k < psd.size(); ++k)
        if (psd[k] > psd[peak]) peak = k;
    check("tone level through jitter and repeats (dBFS)",
          10 * std::log10(2 * tone_power(psd, welch_bin_hz(&w), peak, 6)), 20 * std::log10(0.25), 0.05);
    welch_free(&w);
    ingest_free(&in);
    block_free(&t.mem);
    run_jitter_source(0, &in, &t);
    uint64_t cuts = in.counters.gap_events.load() + in.counters.position_back.load();
    std::printf("  (with a tolerance of 0 the same stream gives %llu gaps and %llu steps back)\n",
                static_cast<unsigned long long>(in.counters.gap_events.load()),
                static_cast<unsigned long long>(in.counters.position_back.load()));
    check("a tolerance of 0 cuts the jittering stream", cuts > 10, 1, 0);
    ingest_free(&in);
    block_free(&t.mem);
}

// ---- oscillator --------------------------------------------------------------------------------------------------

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

// ---- layout ------------------------------------------------------------------------------------------------------

static void check_layout() {
    std::printf("shared structures\n");
    check("block record (bytes)", sizeof(BlockRecord), 32, 0);
    check("event record (bytes)", sizeof(EventRecord), 64, 0);
    check("state record (bytes)", sizeof(StateRecord), 736, 0);
    check("ring counts start on 64-byte lines", offsetof(StreamHeader, ring) % 64, 0, 0);
    check("block count on its own 64-byte line", offsetof(StreamHeader, block_count) % 64, 0, 0);
}

int main() {
    std::printf("checks of the engine core\n");
    check_layout();
    check_ring_single_thread();
    check_ingest();
    check_lossy_reader();
    check_events();
    check_seqlock();
    check_fft();
    check_welch();
    check_end_to_end();
    check_jitter_and_repeats();
    check_oscillator();
    std::printf("%s\n", g_failures ? "SOME CHECKS FAILED" : "all checks passed");
    return g_failures ? 1 : 0;
}
