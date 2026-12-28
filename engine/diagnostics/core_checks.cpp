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
#include "demod.h"
#include "events.h"
#include "fft.h"
#include "generator.h"
#include "ingest.h"
#include "live.h"
#include "nco.h"
#include "output.h"
#include "results_layout.h"
#include "ring.h"
#include "seqlock.h"
#include "shm_layout.h"
#include "spectrum.h"
#include "stream_reader.h"
#include "sysfx_journal.h"
#include "test_source.h"
#include "xcorr.h"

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
    check("full-scale input samples exclude gap fill", double(in.counters.clipped_samples.load()), 400, 0);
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

    // A reset of the counters (CMD_COUNTERS_RESET): asked for, applied by the writer at the next packet.
    const uint64_t frames_before = in.counters.frames.load(), sessions_before = in.counters.sessions.load();
    in.counters.reset_request.fetch_add(1);
    check("reset asked: the counts stay until the next packet (gap events)", in.counters.gap_events.load() > 0, 1, 0);
    ingest_packet(&in, packet.data(), 100, p + 200, 0, 0);
    check("reset at the next packet: gap events", static_cast<double>(in.counters.gap_events.load()), 0, 0);
    check("reset counts only the newest full-scale packet", double(in.counters.clipped_samples.load()), 100, 0);
    check("reset: gap frames", static_cast<double>(in.counters.gap_frames.load()), 0, 0);
    check("reset: refused packets", static_cast<double>(in.counters.refused_packets.load()), 0, 0);
    check("reset: long gaps", static_cast<double>(in.counters.long_gaps.load()), 0, 0);
    check("reset: packets counted again from the packet that applied it", static_cast<double>(in.counters.packets.load()),
          1, 0);
    check("reset: frames written are kept (frames)", static_cast<double>(in.counters.frames.load()),
          static_cast<double>(frames_before + 100), 0);
    check("reset: sessions are kept", static_cast<double>(in.counters.sessions.load()),
          static_cast<double>(sessions_before), 0);
    check("reset acknowledged", in.counters.reset_done.load() == in.counters.reset_request.load(), 1, 0);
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

// Runs of exact zeros on a channel that carried signal (framework_plan.md, Section 77): reported once longer than
// kZeroRunFlag frames (an event with arg1 0 at the run's first frame) and again with the length when the run ends;
// a channel that never carried signal, a run of exactly kZeroRunFlag frames, single zeros at a sine's crossings and
// the ingest's own silent packets are not reported.
static void check_zero_runs() {
    std::printf("ingest: runs of exact zeros\n");
    TestStream t;
    test_stream(&t, 4096, 2, 128, 256);
    ControlLayout CL = control_layout(64);
    Block cmem = block_alloc(CL.total_bytes);
    ControlViews cv;
    control_init(cmem.p, cmem.bytes, 64, 1, 0, 100, &cv);
    Ingest in;
    ingest_init(&in, &t.v.ring, &t.v.blocks, &cv.events, FMT_F32, 2, 48000, 128, 300);
    ingest_set_policy(&in, 0, false);
    in.stream_id = 3;
    // Channel 1 a 1 kHz sine at 48 kHz with runs of exact zeros put in; channel 2 silent throughout. The runs: 48 frames
    // from 190 across two packets (reported), exactly 10 from 250 (not reported), 11 from 310 (reported), 5 at the end of
    // the fifth packet before a silent packet that the ingest fills itself (the silence clears the run), and 20 at the
    // start of the seventh packet, which wait for signal again after that silence (not reported).
    auto zero_at = [](uint64_t k) {
        return (k >= 190 && k < 238) || (k >= 250 && k < 260) || (k >= 310 && k < 321) || (k >= 395 && k < 400) ||
               (k >= 500 && k < 520);
    };
    uint64_t n = 0, p = 0;
    auto packet = [&](uint32_t frames, uint32_t flags) {
        std::vector<float> d(2 * frames, 0.0f);
        for (uint32_t i = 0; i < frames; ++i, ++n)
            d[2 * i] = zero_at(n) ? 0.0f : static_cast<float>(0.5 * std::sin(2.0 * 3.141592653589793 * (n + 0.5) / 48.0));
        ingest_packet(&in, d.data(), frames, p, 0, flags);
        p += frames;
    };
    const uint64_t e0 = event_count(&cv.events);
    for (int k = 0; k < 7; ++k) packet(100, k == 5 ? BLK_SILENT : 0u);
    std::vector<EventData> zr;
    for (uint64_t i = e0; i < event_count(&cv.events); ++i) {
        EventData e;
        if (event_read(&cv.events, i, &e) && e.code == EV_ZERO_RUN) zr.push_back(e);
    }
    check("zero-run events (two runs, each reported twice)", static_cast<double>(zr.size()), 4, 0);
    if (zr.size() == 4) {
        check("first run: its first frame (index)", static_cast<double>(zr[0].index), 190, 0);
        check("first run: channel 1 (0-based 0)", static_cast<double>(zr[0].arg0), 0, 0);
        check("first run: reported when it passed 10 frames (arg1 0)", static_cast<double>(zr[0].arg1), 0, 0);
        check("first run: its length when it ended (frames)", static_cast<double>(zr[1].arg1), 48, 0);
        check("first run: the same first frame in both events", static_cast<double>(zr[1].index), 190, 0);
        check("the stream's slot in the events", static_cast<double>(zr[0].stream), 3, 0);
        check("second run: its first frame", static_cast<double>(zr[2].index), 310, 0);
        check("second run: its length (frames)", static_cast<double>(zr[3].arg1), 11, 0);
    }
    ingest_free(&in);
    block_free(&cmem);
}

// The moment of a frame from the block records (blocks_time_of, block_log.h), which the engine's console gives for each
// drop and each run of zeros (framework_plan.md, Section 110.21): a frame inside a packet takes that packet's time
// stamp moved by the frames before it; the first frame of a gap, whose record has no stamp, the nearer packet's stamp
// moved to it; a frame after the last packet that packet's stamp moved on; a dropped packet's record (frames 0) and gap
// records count for nothing; with no stamped record, 0.
static void check_block_times() {
    std::printf("block records: the moment of a frame\n");
    TestStream t;
    test_stream(&t, 4096, 2, 128, 256);
    ControlLayout CL = control_layout(64);
    Block cmem = block_alloc(CL.total_bytes);
    ControlViews cv;
    control_init(cmem.p, cmem.bytes, 64, 1, 0, 100, &cv);
    Ingest in;
    ingest_init(&in, &t.v.ring, &t.v.blocks, &cv.events, FMT_F32, 2, 48000, 128, 300);
    ingest_set_policy(&in, 0, false);
    const double base = 1.0e9;  // 100 s of the packets' clock, in 100 ns
    auto stamp = [&](uint64_t position) {
        return static_cast<uint64_t>(std::llround(base + static_cast<double>(position) * 1e7 / 48000.0));
    };
    auto at = [&](double index) { return base + index * 1e7 / 48000.0; };
    std::vector<float> d(2 * 100, 0.25f);
    ingest_packet(&in, d.data(), 100, 0, stamp(0), 0);
    ingest_packet(&in, d.data(), 100, 100, stamp(100), 0);
    ingest_packet(&in, d.data(), 100, 250, stamp(250), 0);  // 50 frames lost: a gap from index 200 to 250
    std::vector<BlockRecord> recs(16);
    bool complete = false;
    const uint64_t n = blocks_copy_since(&t.v.blocks, 0, recs.data(), recs.size(), &complete);
    check("records: three packets and the gap", static_cast<double>(n), 4, 0);
    check("a frame inside the second packet (index 130; 100 ns)",
          static_cast<double>(blocks_time_of(recs.data(), n, 130, 48000)), at(130), 1);
    check("the gap's first frame (index 200; 100 ns)",
          static_cast<double>(blocks_time_of(recs.data(), n, 200, 48000)), at(200), 1);
    check("a frame inside the gap, nearer the packet after it (index 240; 100 ns)",
          static_cast<double>(blocks_time_of(recs.data(), n, 240, 48000)), at(240), 1);
    check("a frame after the last packet (index 400; 100 ns)",
          static_cast<double>(blocks_time_of(recs.data(), n, 400, 48000)), at(400), 1);
    BlockRecord only_gap = {0, 0, 0, 10, BLK_GAP};
    check("no record with a stamp: 0", static_cast<double>(blocks_time_of(&only_gap, 1, 5, 48000)), 0, 0);
    BlockRecord dropped[2] = {{500, 500, 123456, 0, BLK_TIME_MISMATCH}, {500, 600, stamp(600), 100, 0}};
    check("a dropped packet's record (frames 0) passed over (100 ns)",
          static_cast<double>(blocks_time_of(dropped, 2, 500, 48000)), static_cast<double>(stamp(600)), 0);
    check("no rate: 0", static_cast<double>(blocks_time_of(recs.data(), n, 130, 0)), 0, 0);
    ingest_free(&in);
    block_free(&cmem);
}

static void check_events() {
    std::printf("event ring, four writers and one reader\n");
    ControlLayout L = control_layout(1024);
    Block mem = block_alloc(L.total_bytes);
    ControlViews cv;
    control_init(mem.p, mem.bytes, 1024, 1, 0, 100, &cv);
    const int writers = 4;
    const uint64_t per = 200000;
    std::atomic<int> running{writers};
    std::atomic<uint64_t> given_up{0};  // events whose slot was busy or held a newer event (framework plan, Section 107)
    std::vector<std::thread> th;
    for (int w = 0; w < writers; ++w)
        th.emplace_back([&, w] {
            for (uint64_t k = 0; k < per; ++k)
                if (!event_write(&cv.events, 0, EV_MARK, uint64_t(w) * 1000000000ull + k, 0, 0, uint64_t(w), k, "x"))
                    given_up.fetch_add(1);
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
    // A writer overtaken by a whole ring gives its event up, so an event of the last 1024 may be missing; never more of
    // them than were given up in the whole run.
    const uint64_t missing = 1024 - last_ok, gave_up = given_up.load();
    check("the last 1024 events readable after the writers stopped, apart from events given up (1 = yes)",
          missing <= gave_up ? 1 : 0, 1, 0);
    std::printf("  (%llu records read while writing; %llu events given up, %llu of the last 1024 missing)\n",
                static_cast<unsigned long long>(read_ok), static_cast<unsigned long long>(gave_up),
                static_cast<unsigned long long>(missing));

    // The claim step by step (framework plan, Section 107.2): writer A holds its slot, its record not yet written, when
    // a writer a whole ring later reaches the same slot. The later writer gives its event up, a reader finds that event
    // missing, and A's record reads whole once A finishes.
    {
        ControlLayout L8 = control_layout(8);
        Block m8 = block_alloc(L8.total_bytes);
        ControlViews v8;
        control_init(m8.p, m8.bytes, 8, 1, 0, 100, &v8);
        EventRing* er = &v8.events;
        const uint64_t i = er->hdr->count.fetch_add(1, std::memory_order_acq_rel);
        EventRecord* r = &er->recs[i & er->hdr->mask];
        r->seq.store(kEventBusy | (i + 1), std::memory_order_relaxed);
        int written = 0;
        for (uint64_t k = 1; k <= 8; ++k)
            written += event_write(er, 0, EV_MARK, 1000000000ull + k, 0, 0, 1, k, "x") ? 1 : 0;
        check("a whole ring later, the event on the held slot is given up (7 of 8 written)", written, 7, 0);
        EventData d;
        check("that event reads as missing (0 = refused)", event_read(er, i + 8, &d) ? 1 : 0, 0, 0);
        r->index = 7000000005ull;
        r->qpc_100ns = 0;
        r->code = EV_MARK;
        r->session = 0;
        r->arg0 = 7;
        r->arg1 = 5;
        r->stream = 0;
        std::memset(r->text, 0, sizeof(r->text));
        r->seq.store(i + 1, std::memory_order_release);
        check("the holding writer's event reads whole once it finishes (1 = yes)",
              event_read(er, i, &d) && d.index == d.arg0 * 1000000000ull + d.arg1 && d.arg0 == 7 ? 1 : 0, 1, 0);
        block_free(&m8);
    }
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
            StreamStatus* a = &f.streams[0];
            a->packets = a->gap_events = a->gap_frames = a->refused_packets = a->write_count = v;
            std::snprintf(a->device_name, sizeof(a->device_name), "%llu", static_cast<unsigned long long>(v));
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
        const StreamStatus* a = &f.streams[0];
        if (a->packets == 0) continue;  // the zeroed record before the writer's first update
        ++reads;
        char expect[128];
        std::snprintf(expect, sizeof(expect), "%llu", static_cast<unsigned long long>(a->packets));
        if (a->gap_events != a->packets || a->gap_frames != a->packets || a->refused_packets != a->packets ||
            a->write_count != a->packets || std::strcmp(expect, a->device_name) != 0)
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
    std::memset(static_cast<void*>(&cfg), 0, sizeof(cfg));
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

// A gap or silent record that ends a poll: the reader carries its break over, so that the first data of the next poll
// start after a break, and the poll after that follows on.
static void check_gap_at_poll_end() {
    std::printf("reader: a gap or a silent packet at the end of a poll\n");
    for (uint32_t flag : {static_cast<uint32_t>(BLK_GAP), static_cast<uint32_t>(BLK_SILENT)}) {
        TestStream t;
        test_stream(&t, 1024, 1, 128, 64);
        StreamReader rd;
        reader_init(&rd, &t.v, 1024);
        reader_start_at(&rd, 0);
        std::vector<sample_t> ones(100, 1.0f), zeros(100, 0.0f);
        const auto put = [&](const std::vector<sample_t>& x, uint32_t n, uint32_t f) {
            BlockRecord rec = {ring_write_count(&t.v.ring), 0, 0, n, f};
            blocks_append(&t.v.blocks, &rec);
            ring_write(&t.v.ring, x.data(), n);
        };
        put(ones, 100, BLK_SESSION_START);
        put(zeros, 50, flag);
        const ReadResult a = reader_poll(&rd);
        put(ones, 100, 0);
        const ReadResult b = reader_poll(&rd);
        put(ones, 100, 0);
        const ReadResult c = reader_poll(&rd);
        const bool gap = flag == BLK_GAP;
        check(gap ? "gap at the end of a poll: one piece of 100 frames before it"
                  : "silent packet at the end of a poll: one piece of 100 frames before it",
              a.n_pieces == 1 && a.pieces[0].frames == 100 ? 1.0 : 0.0, 1.0, 0.0);
        check(gap ? "gap at the end of a poll: the next poll's piece starts at 150 after a break (1 = yes)"
                  : "silent packet at the end of a poll: the next poll's piece starts at 150 after a break (1 = yes)",
              b.n_pieces == 1 && b.pieces[0].first_index == 150 && b.pieces[0].after_break ? 1.0 : 0.0, 1.0, 0.0);
        check(gap ? "gap at the end of a poll: the poll after that follows on (1 = yes)"
                  : "silent packet at the end of a poll: the poll after that follows on (1 = yes)",
              c.n_pieces == 1 && !c.pieces[0].after_break ? 1.0 : 0.0, 1.0, 0.0);
        reader_free(&rd);
        block_free(&t.mem);
    }
}

// ---- jittering positions and repeated packets --------------------------------------------------------------------

// A source whose reported positions jitter by +-20 frames and which repeats three packets, as the built-in
// microphone did in exclusive event-driven mode. With a tolerance of 48 frames every genuine frame is written once,
// without zeros or new sessions; with a tolerance of 0 the same stream is cut into gaps and sessions.
static uint64_t run_jitter_source(uint64_t tolerance, Ingest* in, TestStream* t) {
    TestSourceConfig cfg;
    std::memset(static_cast<void*>(&cfg), 0, sizeof(cfg));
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

// ---- the time rule -------------------------------------------------------------------------------------------------

// A source that delivers a whole stale buffer within 0.12 ms and loses 48 real frames, as the built-in microphone
// does in timer-driven exclusive capture: the stale packet is dropped, the lost frames become a gap of zeros even
// though they are within the position tolerance, and every other frame sits at the index of its device time.
static void check_time_rule() {
    std::printf("the time rule against a stale buffer\n");
    TestSourceConfig cfg;
    std::memset(static_cast<void*>(&cfg), 0, sizeof(cfg));
    cfg.sample_rate = 48000;
    cfg.channels = 1;
    cfg.packet_frames = 480;
    cfg.tones[0] = {1000.0, 0.25};
    cfg.n_tones = 1;
    cfg.total_frames = 48000;
    cfg.faults[0] = {20000, FAULT_STALE_BUFFER, 9728, 48};
    cfg.n_faults = 1;
    TestStream t;
    test_stream(&t, 1 << 17, 1, 480, 1024);
    Ingest in;
    ingest_init(&in, &t.v.ring, &t.v.blocks, nullptr, FMT_F32, 1, 48000, 480, 48000);
    ingest_set_policy(&in, 48, true);     // 1 ms position tolerance, as the probe uses
    ingest_set_time_tolerance(&in, 240);  // 5 ms
    test_source_run(&cfg, &in, nullptr);
    check("stale packets dropped by the time rule", static_cast<double>(in.counters.time_mismatches.load()), 1, 0);
    check("frames written: the real ones and the lost ones", static_cast<double>(ring_write_count(&t.v.ring)), 48048, 0);
    check("zeros written for the lost frames", static_cast<double>(in.counters.gap_frames.load()), 48, 0);
    check("one session", static_cast<double>(in.counters.sessions.load()), 1, 0);
    // Every frame that is not a zero of the gap must be the tone at the device time of its index.
    auto index_error = [&](uint64_t n_frames) {
        std::vector<sample_t> buf(n_frames);
        LossyCopy c = ring_copy_lossy(&t.v.ring, 0, n_frames, 480, buf.data());
        double worst = 0.0;
        for (uint64_t n = 0; n < c.frames; ++n) {
            if (buf[n] == 0.0f) continue;
            double ref = 0.25 * std::sin(2.0 * kPiD * 1000.0 * static_cast<double>(c.first_index + n) / 48000.0);
            worst = std::max(worst, std::fabs(buf[n] - ref));
        }
        return worst;
    };
    check("every frame at the index of its device time (largest error)", index_error(48048), 0, 1e-6);
    ingest_free(&in);
    block_free(&t.mem);
    // Without the rule, the same stream takes the stale frames in, and the frames after them sit at wrong indices.
    test_stream(&t, 1 << 17, 1, 480, 1024);
    ingest_init(&in, &t.v.ring, &t.v.blocks, nullptr, FMT_F32, 1, 48000, 480, 48000);
    ingest_set_policy(&in, 48, true);
    test_source_run(&cfg, &in, nullptr);
    std::printf("  (without the rule: %llu frames written for 48000 real ones)\n",
                static_cast<unsigned long long>(ring_write_count(&t.v.ring)));
    check("without the rule the stale frames get in", ring_write_count(&t.v.ring) > 48048, 1, 0);
    check("without the rule frames sit at wrong indices", index_error(ring_write_count(&t.v.ring)) > 0.1, 1, 0);
    ingest_free(&in);
    block_free(&t.mem);
}

// One packet's time stamp off, mid-stream (late or early), or the first packet's stamp 5 s early, as the built-in
// microphone's exclusive event-driven capture gives it: the time rule drops at most two packets, their frames become
// a gap, every other frame sits at the index of its device time, and the stream goes on in one session. Before the
// rule let go of a wrong reference, each of these dropped every later packet.
static void check_time_stamps() {
    std::printf("the time rule against wrong time stamps\n");
    struct Case {
        const char* name;
        uint64_t at;
        uint32_t frames;
        uint32_t early;
        double dropped_max;
    };
    const Case cases[] = {{"a stamp 20 ms late mid-stream", 20000, 960, 0, 1},
                          {"a stamp 20 ms early mid-stream", 20000, 960, 1, 2},
                          {"the first packet's stamp 5 s early", 0, 240000, 1, 1}};
    for (const Case& k : cases) {
        TestSourceConfig cfg;
        std::memset(static_cast<void*>(&cfg), 0, sizeof(cfg));
        cfg.sample_rate = 48000;
        cfg.channels = 1;
        cfg.packet_frames = 480;
        cfg.tones[0] = {1000.0, 0.25};
        cfg.n_tones = 1;
        cfg.total_frames = 48000;
        cfg.faults[0] = {k.at, FAULT_STAMP_OFFSET, k.frames, k.early};
        cfg.n_faults = 1;
        cfg.qpc_base_100ns = 1000000000;  // 100 s, so that a stamp 5 s early is still a time
        TestStream t;
        test_stream(&t, 1 << 17, 1, 480, 1024);
        Ingest in;
        ingest_init(&in, &t.v.ring, &t.v.blocks, nullptr, FMT_F32, 1, 48000, 480, 48000);
        ingest_set_policy(&in, 48, true);
        ingest_set_time_tolerance(&in, 240);
        test_source_run(&cfg, &in, nullptr);
        std::printf("  %s\n", k.name);
        const double dropped = static_cast<double>(in.counters.time_mismatches.load());
        check("  packets dropped, at most this many", dropped <= k.dropped_max ? dropped : -dropped,
              dropped <= k.dropped_max ? dropped : k.dropped_max, 0);
        check("  frames written: every device frame", static_cast<double>(ring_write_count(&t.v.ring)), 48000, 0);
        check("  zeros for the dropped packets (frames)", static_cast<double>(in.counters.gap_frames.load()),
              480.0 * dropped, 0);
        check("  one session", static_cast<double>(in.counters.sessions.load()), 1, 0);
        std::vector<sample_t> buf(48000);
        LossyCopy c = ring_copy_lossy(&t.v.ring, 0, 48000, 480, buf.data());
        double worst = 0.0;
        for (uint64_t n = 0; n < c.frames; ++n) {
            if (buf[n] == 0.0f) continue;
            double ref = 0.25 * std::sin(2.0 * kPiD * 1000.0 * static_cast<double>(c.first_index + n) / 48000.0);
            worst = std::max(worst, std::fabs(buf[n] - ref));
        }
        check("  every frame at the index of its device time (largest error)", worst, 0, 1e-6);
        ingest_free(&in);
        block_free(&t.mem);
    }
}

// ---- generator ---------------------------------------------------------------------------------------------------

// Largest difference between rendered frames and A sin(2 pi p(n) / 2^64) for a phase function p.
template <typename PhaseFn>
static double tone_error(const std::vector<float>& x, uint64_t first, double amp, PhaseFn phase) {
    double worst = 0;
    for (size_t i = 0; i < x.size(); ++i) {
        double ref = amp * std::sin(static_cast<double>(phase(first + i)) * (2.0 * kPiD / kTwoTo64));
        worst = std::max(worst, std::fabs(x[i] - ref));
    }
    return worst;
}

static void check_generator() {
    std::printf("generator: DDS tone, retune, stepped sine, noise\n");
    const uint32_t fs = 48000;
    {
        Generator g;
        gen_init(&g, 1, fs);
        int t = gen_add_tone(&g, 1, 1234.5678, 0.5, 0.0, 0, UINT64_MAX, 0);
        std::vector<float> x(48000);
        gen_render(&g, 0, 48000, x.data());
        uint64_t step = nco_step(1234.5678, fs);
        check("tone: frequency of the 64-bit step (Hz)", static_cast<double>(step) * fs / kTwoTo64, 1234.5678, 1e-9);
        check("tone: largest difference from the exact sine", tone_error(x, 0, 0.5, [&](uint64_t n) { return n * step; }),
              0, 1e-6);
        // Phase-continuous retune at frame 60 000.
        gen_retune(&g, t, 2000.0, 0.0, 60000);
        std::vector<float> y(48000);
        gen_render(&g, 48000, 48000, y.data());  // spans the change
        uint64_t step2 = nco_step(2000.0, fs), p_at = 60000 * step;
        double err = tone_error(y, 48000, 0.5, [&](uint64_t n) { return n < 60000 ? n * step : p_at + (n - 60000) * step2; });
        check("retune: largest difference from the phase-continuous sine", err, 0, 1e-6);
        check("retune: reference phase after the change equals the rendered one",
              static_cast<double>(gen_tone_phase(&g, t, 90000) - (p_at + 30000 * step2)), 0, 0);
        gen_free(&g);
    }
    {
        Generator g;
        gen_init(&g, 2, fs);
        const double freqs[] = {200.0, 1000.0, 5000.0};
        int s = gen_add_stepped_sine(&g, 2, freqs, 3, 0.3, 2400, 9600, 240, 480, 1000);  // channel 1 only
        uint64_t end = gen_end_index(&g);
        std::vector<float> x(static_cast<size_t>(end) * 2);
        for (uint64_t at = 0; at < end; at += 4800) {
            uint32_t n = static_cast<uint32_t>(std::min<uint64_t>(4800, end - at));
            gen_render(&g, at, n, x.data() + at * 2);
        }
        double worst_amp = 0, worst_phase = 0, gap_peak = 0, ch0_peak = 0;
        for (uint32_t k = 0; k < 3; ++k) {
            double f;
            uint64_t step, st, ws, wl;
            gen_step_info(&g, s, k, &f, &step, &st, &ws, &wl);
            DemodRef ref = {st, 0, step, 0.0};
            Demod d;
            demod_reset(&d);
            demod_add(&d, x.data() + 1, 2, 0, end, &ref, ws, wl);
            double a, ph;
            demod_result(&d, &a, &ph);
            worst_amp = std::max(worst_amp, std::fabs(a - 0.3));
            worst_phase = std::max(worst_phase, std::fabs(ph));
            uint64_t gap0 = st + 2400 + 9600 + 240;
            for (uint64_t n = gap0; n < gap0 + 480; ++n) gap_peak = std::max(gap_peak, double{std::fabs(x[n * 2 + 1])});
        }
        for (uint64_t n = 0; n < end; ++n) ch0_peak = std::max(ch0_peak, double{std::fabs(x[n * 2])});
        check("stepped sine: amplitude in each measuring window (largest error)", worst_amp, 0, 1e-5);
        check("stepped sine: phase against the step's reference (rad, largest)", worst_phase, 0, 1e-5);
        check("stepped sine: silence in the gaps (largest value)", gap_peak, 0, 0);
        check("stepped sine: nothing on the channel outside its mask", ch0_peak, 0, 0);
        gen_free(&g);
    }
    {
        // a dwell per step (framework_plan.md, Section 90): 0.2 s, 0.05 s and 0.1 s, so that each step starts where
        // the lengths before it end and is measured over its own window
        Generator g;
        gen_init(&g, 1, fs);
        const double freqs[] = {100.0, 1000.0, 5000.0};
        const uint64_t dwells[] = {9600, 2400, 4800};
        const uint64_t settle = 2400, ramp = 240, gap = 480, start = 1000;
        int s = gen_add_stepped_sine_dwells(&g, 1, freqs, dwells, 3, 0.3, settle, ramp, gap, start);
        check("stepped sine, a dwell per step: added (1 = yes)", s >= 0 ? 1 : 0, 1, 0);
        const uint64_t end = gen_end_index(&g);
        std::vector<float> x(static_cast<size_t>(end));
        for (uint64_t at = 0; at < end; at += 4800) {
            uint32_t n = static_cast<uint32_t>(std::min<uint64_t>(4800, end - at));
            gen_render(&g, at, n, x.data() + at);
        }
        uint64_t expect_start = start;  // the prelude is 0 here
        double worst_start = 0, worst_window = 0, worst_amp = 0, worst_phase = 0, gap_peak = 0;
        for (uint32_t k = 0; k < 3; ++k) {
            double f;
            uint64_t step, st, ws, wl;
            gen_step_info(&g, s, k, &f, &step, &st, &ws, &wl);
            worst_start = std::max(worst_start, std::fabs(static_cast<double>(st) - static_cast<double>(expect_start)));
            worst_window = std::max(worst_window, std::fabs(static_cast<double>(wl) - static_cast<double>(dwells[k])));
            DemodRef ref = {st, 0, step, 0.0};
            Demod d;
            demod_reset(&d);
            demod_add(&d, x.data(), 1, 0, end, &ref, ws, wl);
            double a, ph;
            demod_result(&d, &a, &ph);
            worst_amp = std::max(worst_amp, std::fabs(a - 0.3));
            worst_phase = std::max(worst_phase, std::fabs(ph));
            const uint64_t gap0 = st + settle + dwells[k] + ramp;
            for (uint64_t n = gap0; n < gap0 + gap; ++n) gap_peak = std::max(gap_peak, double{std::fabs(x[n])});
            expect_start += settle + dwells[k] + ramp + gap;
        }
        check("stepped sine, a dwell per step: each step's start from the lengths before it (frames, largest error)",
              worst_start, 0, 0);
        check("stepped sine, a dwell per step: each window as long as its own dwell (frames, largest error)",
              worst_window, 0, 0);
        check("stepped sine, a dwell per step: amplitude in each window (largest error)", worst_amp, 0, 1e-5);
        check("stepped sine, a dwell per step: phase against the step's reference (rad, largest)", worst_phase, 0, 1e-5);
        check("stepped sine, a dwell per step: silence in the gaps (largest value)", gap_peak, 0, 0);
        check("stepped sine, a dwell per step: the end index after the last gap (frames)",
              static_cast<double>(end), static_cast<double>(expect_start), 0);
        const StepSchedule* sc = g.src[s].steps;
        const uint64_t b1 = sc->begin[1], b3 = sc->begin[3];
        check("gen_step_at: the last frame of step 1 is in step 1", gen_step_at(sc, b1 - 1), 0, 0);
        check("gen_step_at: the first frame of step 2 is in step 2", gen_step_at(sc, b1), 1, 0);
        check("gen_step_at: the frame after the last step is past it (3 of 3)", gen_step_at(sc, b3), 3, 0);
        gen_free(&g);
    }
    {
        Generator g;
        gen_init(&g, 1, fs);
        gen_add_noise(&g, 1, 0.1, 42, false, 0, UINT64_MAX, 0);
        gen_add_noise(&g, 1, 0.0, 0, true, 0, UINT64_MAX, 0);  // a silent second source must not disturb the first
        std::vector<float> a(200000), b(200000);
        gen_render(&g, 0, 200000, a.data());
        for (uint64_t at = 0; at < 200000; at += 777)  // the same frames in other blocks
            gen_render(&g, at, static_cast<uint32_t>(std::min<uint64_t>(777, 200000 - at)), b.data() + at);
        double diff = 0, ss = 0;
        for (size_t i = 0; i < a.size(); ++i) {
            diff = std::max(diff, double{std::fabs(a[i] - b[i])});
            ss += double{a[i]} * a[i];
        }
        check("noise: the same frames whatever the block boundaries", diff, 0, 0);
        check("noise: rms / set rms (uniform)", std::sqrt(ss / a.size()) / 0.1, 1, 0.01);
        gen_free(&g);
        Generator h;
        gen_init(&h, 1, fs);
        gen_add_noise(&h, 1, 0.2, 9, true, 0, UINT64_MAX, 0);
        gen_render(&h, 0, 200000, a.data());
        ss = 0;
        for (float v : a) ss += double{v} * v;
        check("noise: rms / set rms (Gaussian)", std::sqrt(ss / a.size()) / 0.2, 1, 0.01);
        gen_free(&h);
    }
}

// ---- a reset of the output counters -----------------------------------------------------------------------------

// CMD_COUNTERS_RESET on the output: the render thread zeroes packets, underruns, skipped frames and clipped samples at
// its next block. A tone beyond full scale in the first block only, an underrun, then a reset applied by a silent block.
static void check_output_counter_reset() {
    std::printf("output counters: a reset applied at the next block\n");
    const uint32_t fs = 48000;
    const uint64_t K = 480;
    Generator g;
    gen_init(&g, 1, fs);
    gen_add_tone(&g, 1, 100.0, 2.0, 0.0, 0, 480, 10);
    TestStream out;
    test_stream(&out, 1 << 14, 1, K, 256);
    Output o;
    output_init(&o, &out.v.ring, &out.v.blocks, nullptr, 1, 1, fs, K, &g, -1.0);
    output_render(&o, 480, 0, 0, 0);
    output_skip(&o, 1000, 0, 0);
    check("before: samples clipped in the first block", o.counters.clipped_samples.load() > 0, 1, 0);
    check("before: frames skipped", static_cast<double>(o.counters.skipped_frames.load()), 1000, 0);
    o.counters.reset_request.fetch_add(1);
    check("reset asked: the counts stay until the next block", o.counters.clipped_samples.load() > 0, 1, 0);
    output_render(&o, 480, 0, 0, 0);  // the tone has ended: nothing clips
    check("reset at the next block: clipped samples", static_cast<double>(o.counters.clipped_samples.load()), 0, 0);
    check("reset: frames skipped", static_cast<double>(o.counters.skipped_frames.load()), 0, 0);
    check("reset: underruns", static_cast<double>(o.counters.underruns.load()), 0, 0);
    check("reset: the first clip after it is reported again", !o.clip_reported, 1, 0);
    check("reset acknowledged", o.counters.reset_done.load() == o.counters.reset_request.load(), 1, 0);
    output_free(&o);
    gen_free(&g);
    block_free(&out.mem);
}

// ---- output ring and a software loopback ------------------------------------------------------------------------

static void check_output_loopback() {
    std::printf("output ring and a software loopback with both references\n");
    const uint32_t fs = 48000;
    const uint64_t K = 4800, delta = 1234;
    Generator g;
    gen_init(&g, 1, fs);
    gen_add_noise(&g, 1, 0.1, 7, false, 480, 48000, 480);
    const double freqs[] = {200.0, 1000.0, 5000.0, 15000.0};
    int sweep = gen_add_stepped_sine(&g, 1, freqs, 4, 0.3, 2400, 9600, 240, 480, 60000);
    gen_add_tone(&g, 1, 100.0, 2.0, 0.0, 40000, 41000, 100);  // a burst beyond full scale: the limit must hold it
    TestStream out;
    test_stream(&out, 1 << 18, 1, K, 4096);
    Output o;
    output_init(&o, &out.v.ring, &out.v.blocks, nullptr, 1, 1, fs, K, &g, -1.0);  // limit -1 dBFS
    const uint64_t end = gen_end_index(&g);
    while (output_next_index(&o) < end) {
        uint64_t n = output_next_index(&o);
        if (n >= 30000 && n < 30000 + K) output_skip(&o, 1000, 0, 0);  // the device ran dry for 1000 frames
        output_render(&o, static_cast<uint32_t>(std::min<uint64_t>(K, end - output_next_index(&o))), 0, 0, 0);
    }
    const uint64_t n_out = ring_write_count(&out.v.ring);
    std::vector<sample_t> y(static_cast<size_t>(n_out));
    ring_copy_lossy(&out.v.ring, 0, n_out, K, y.data());
    double peak = 0;
    for (float v : y) peak = std::max(peak, double{std::fabs(v)});
    check("level limit holds the burst at -1 dBFS (largest value)", peak, std::pow(10.0, -1.0 / 20.0), 1e-6);
    check("samples held at the limit were counted", o.counters.clipped_samples.load() > 0, 1, 0);
    check("underrun recorded, frames skipped", static_cast<double>(o.counters.skipped_frames.load()), 1000, 0);
    {  // Held samples per channel: a burst beyond full scale on output 2 only, a quiet tone on output 1 (Section 8.5).
        Generator g2;
        gen_init(&g2, 2, fs);
        gen_add_tone(&g2, 1u, 1000.0, 0.1, 0.0, 0, 9600, 100);
        gen_add_tone(&g2, 2u, 100.0, 2.0, 0.0, 0, 9600, 100);
        TestStream out2;
        test_stream(&out2, 1 << 16, 2, K, 4096);
        Output o2;
        output_init(&o2, &out2.v.ring, &out2.v.blocks, nullptr, 1, 2, fs, K, &g2, -1.0);
        while (output_next_index(&o2) < 9600) output_render(&o2, static_cast<uint32_t>(K), 0, 0, 0);
        const uint64_t on1 = output_clipped_on(o2.counters, 1u), on2 = output_clipped_on(o2.counters, 2u);
        check("per channel: output 1 (quiet tone) held no samples", static_cast<double>(on1), 0, 0);
        check("per channel: output 2 (burst) held samples", on2 > 0, 1, 0);
        check("per channel: the two outputs add up to the stream's count",
              static_cast<double>(output_clipped_on(o2.counters, 3u)),
              static_cast<double>(o2.counters.clipped_samples.load()), 0);
        output_free(&o2);
        gen_free(&g2);
    }

    // The "device": input frame n_in records output frame n_in - delta, on input 1 through a gain of 0.5 with a little
    // noise, and on input 2 directly (the recorded reference).
    TestStream in;
    test_stream(&in, 1 << 18, 2, K, 4096);
    Ingest ing;
    ingest_init(&ing, &in.v.ring, &in.v.blocks, nullptr, FMT_F32, 2, fs, K, 48000);
    const uint64_t n_in = n_out + delta;
    std::vector<float> packet(480 * 2);
    uint32_t seed = 3;
    for (uint64_t at = 0; at < n_in; at += 480) {
        uint32_t frames = static_cast<uint32_t>(std::min<uint64_t>(480, n_in - at));
        for (uint32_t i = 0; i < frames; ++i) {
            uint64_t ni = at + i;
            float x = (ni >= delta && ni - delta < n_out) ? y[ni - delta] : 0.0f;
            seed = seed * 1664525u + 1013904223u;
            packet[2 * i] = 0.5f * x + 1e-5f * (static_cast<float>(seed >> 8) / 16777216.0f - 0.5f);
            packet[2 * i + 1] = x;
        }
        ingest_packet(&ing, packet.data(), frames, at, 0, 0);
    }
    std::vector<sample_t> rec(static_cast<size_t>(n_in) * 2);
    ring_copy_lossy(&in.v.ring, 0, n_in, K, rec.data());
    std::vector<float> ch0(static_cast<size_t>(n_in));
    for (uint64_t i = 0; i < n_in; ++i) ch0[i] = rec[i * 2];

    // The offset from the noise burst: output frames 6000 .. 30000 against input frames from 6000 on.
    DelayEstimate de = estimate_delay(y.data() + 6000, 24000, ch0.data() + 6000, 28000, 0, 4000);
    check("offset Delta from the cross-correlation (frames)", de.lag, static_cast<double>(delta), 0.05);
    check("correlation quality of the scaled, delayed copy", de.quality, 1, 0.02);

    // An independently delayed broadband pilot, including the polarity of an
    // inverting analog loop. A following tone must not bias the phase fit.
    {
        constexpr uint32_t n = 8192, whole = 321;
        constexpr double fraction = 0.35;
        std::vector<float> pilot(n), delayed(n + 4096), work(n), half(n + 2);
        for (uint32_t i = 0; i < n; ++i) pilot[i] = y[i + 6000];
        FftReal* plan = fft_real_create(n);
        fft_real_forward(plan, pilot.data(), half.data(), work.data());
        for (uint32_t k = 0; k <= n / 2; ++k) {
            const double a = -6.283185307179586 * k * fraction / n;
            const double re = half[2 * k], im = half[2 * k + 1];
            half[2 * k] = static_cast<float>(re * std::cos(a) - im * std::sin(a));
            half[2 * k + 1] = static_cast<float>(re * std::sin(a) + im * std::cos(a));
        }
        fft_real_inverse(plan, half.data(), delayed.data() + whole);
        fft_real_destroy(plan);
        for (size_t k = n + whole; k < delayed.size(); ++k)
            delayed[k] = static_cast<float>(0.2 * std::sin(0.3 * static_cast<double>(k)));
        for (int sign : {1, -1}) {
            if (sign < 0) for (float& a : delayed) a = -a;
            const auto result = estimate_pilot_delay(pilot.data(), n, delayed.data(), delayed.size());
            check(sign > 0 ? "fractional FRA pilot" : "inverted fractional FRA pilot",
                  result.lag, whole + fraction, 0.005);
        }
    }

    // The stepped sine, after the skip: reference from the output index with Delta, and recorded on input 2.
    double worst_idx_a = 0, worst_idx_p = 0, worst_rec_a = 0, worst_rec_p = 0, worst_wrong = 0;
    for (uint32_t k = 0; k < 4; ++k) {
        double f;
        uint64_t step, st, ws, wl;
        gen_step_info(&g, sweep, k, &f, &step, &st, &ws, &wl);
        DemodRef ref = {st + delta, 0, step, 0.0};
        DemodRef wrong = {st + delta + 7, 0, step, 0.0};  // a Delta wrong by 7 frames
        Demod d0, d1, w0, w1;
        demod_reset(&d0);
        demod_reset(&d1);
        demod_reset(&w0);
        demod_reset(&w1);
        demod_add(&d0, rec.data(), 2, 0, n_in, &ref, ws + delta, wl);
        demod_add(&d1, rec.data() + 1, 2, 0, n_in, &ref, ws + delta, wl);
        demod_add(&w0, rec.data(), 2, 0, n_in, &wrong, ws + delta, wl);
        demod_add(&w1, rec.data() + 1, 2, 0, n_in, &wrong, ws + delta, wl);
        double a0, p0, a1, p1, b0, q0, b1, q1;
        demod_result(&d0, &a0, &p0);
        demod_result(&d1, &a1, &p1);
        demod_result(&w0, &b0, &q0);
        demod_result(&w1, &b1, &q1);
        worst_idx_a = std::max(worst_idx_a, std::fabs(a0 / 0.3 - 0.5));
        worst_idx_p = std::max(worst_idx_p, std::fabs(p0));
        worst_rec_a = std::max(worst_rec_a, std::fabs(b0 / b1 - 0.5));
        worst_rec_p = std::max(worst_rec_p, std::fabs(std::remainder(q0 - q1, 2 * kPiD)));
        worst_wrong = std::max(worst_wrong, std::fabs(q0));
    }
    check("reference from the output index: gain error (largest)", worst_idx_a, 0, 1e-4);
    check("reference from the output index: phase error (rad, largest)", worst_idx_p, 0, 1e-4);
    check("recorded reference with a wrong Delta: gain error (largest)", worst_rec_a, 0, 1e-4);
    check("recorded reference with a wrong Delta: phase error (rad, largest)", worst_rec_p, 0, 1e-4);
    check("a wrong Delta does shift the index reference (largest phase, rad)", worst_wrong > 0.01, 1, 0);
    output_free(&o);
    ingest_free(&ing);
    gen_free(&g);
    block_free(&out.mem);
    block_free(&in.mem);
}

// A finite linear average that completes less than the publication interval after the last publication is published
// all the same (performance_review.md, "Suggested optimizations", C3): one channel at 48 kHz, 4096-point segments every
// 2048 frames, a linear average of two, published at most every 3200 frames. The first segment goes out at the first
// poll; the second completes the average 2048 frames later, short of 3200, at the second poll.
static void check_complete_average_published() {
    std::printf("live spectrum: a completed average published within the publication interval\n");
    TestStream t;
    test_stream(&t, 1 << 16, 1, 512, 256);
    Ingest in;
    ingest_init(&in, &t.v.ring, &t.v.blocks, nullptr, FMT_F32, 1, 48000, 512, 48000);
    ResultSlotRequest req[kLiveSlots];
    live_slot_requests(0, 1, 1000, 4096, req);
    const uint64_t bytes = results_layout_bytes(req, kLiveSlots);
    Block mem = block_alloc(bytes);
    results_init(mem.p, bytes, req, kLiveSlots, 99);
    Live L;
    live_init(&L, &t.v, mem.p, 0, 1, 48000, 4096);
    reader_start_at(&L.reader, 0);
    WelchConfig wc = {4096, 2048, 1, WIN_HANN, 48000.0, true, AVG_LINEAR, 2};
    live_set_spectrum(&L, &wc, SCALE_POWER_DBFS, 3200);
    std::vector<float> packet(512);
    uint64_t pos = 0;
    auto push = [&](uint64_t frames) {
        for (uint64_t end = pos + frames; pos < end; pos += 512) {
            for (uint32_t i = 0; i < 512; ++i)
                packet[i] = static_cast<float>(0.25 * std::sin(2.0 * 3.14159265358979323846 * 1000.0 * (pos + i) / 48000.0));
            ingest_packet(&in, packet.data(), 512, pos, 0, 0);
        }
    };
    std::vector<float> vals(4096);
    ResultBuffer hdr;
    push(4096);
    live_poll(&L);
    uint64_t num = results_read(mem.p, 1, &hdr, vals.data(), vals.size());
    check("first segment published (result number, segments)", static_cast<double>(num) * 10 + hdr.segments, 11, 0);
    push(2048);
    live_poll(&L);
    num = results_read(mem.p, 1, &hdr, vals.data(), vals.size());
    check("the average of two completed 2048 frames later is published (result number, segments)",
          static_cast<double>(num) * 10 + hdr.segments, 22, 0);
    check("  flagged complete (1 = yes)", (hdr.flags & RESF_COMPLETE) != 0, 1, 0);
    push(8192);
    live_poll(&L);
    num = results_read(mem.p, 1, &hdr, vals.data(), vals.size());
    check("  and not published again while it stays complete (result number)", static_cast<double>(num), 2, 0);
    live_free(&L);
    ingest_free(&in);
    block_free(&mem);
    block_free(&t.mem);
}

// The frames the live analysis loses are counted, written into the results mapping's header and started again by
// live_reset_missed, and its lag is the frames that waited at a poll's start (framework_plan.md, Section 134.4). A
// ring of 65 536 frames with writes of up to 512: 4096 frames read, then 73 728 written before the next poll, so that
// the writer stands at w = 77 824 and the oldest frame left intact is w + 512 - 65 536 = 12 800; the reader,
// expecting 4096, has lost 12 800 - 4096 = 8704.
static void check_lost_frames_reported() {
    std::printf("live analysis: its lost frames counted and in the results header, its lag measured\n");
    TestStream t;
    test_stream(&t, 1 << 16, 1, 512, 256);
    Ingest in;
    ingest_init(&in, &t.v.ring, &t.v.blocks, nullptr, FMT_F32, 1, 48000, 512, 48000);
    ResultSlotRequest req[kLiveSlots];
    live_slot_requests(0, 1, 1000, 4096, req);
    const uint64_t bytes = results_layout_bytes(req, kLiveSlots);
    Block mem = block_alloc(bytes);
    results_init(mem.p, bytes, req, kLiveSlots, 99);
    const ResultsHeader* h = static_cast<const ResultsHeader*>(mem.p);
    Live L;
    live_init(&L, &t.v, mem.p, 0, 1, 48000, 4096);
    reader_start_at(&L.reader, 0);
    std::vector<float> packet(512);
    uint64_t pos = 0;
    auto push = [&](uint64_t frames) {  // a tone, so that no packet repeats the one before
        for (uint64_t end = pos + frames; pos < end; pos += 512) {
            for (uint32_t i = 0; i < 512; ++i)
                packet[i] = static_cast<float>(0.25 * std::sin(2.0 * 3.14159265358979323846 * 1000.0 *
                                                               static_cast<double>(pos + i) / 48000.0));
            ingest_packet(&in, packet.data(), 512, pos, 0, 0);
        }
    };
    push(4096);
    live_poll(&L);
    check("4096 frames read: frames lost", static_cast<double>(live_missed_frames(&L)), 0, 0);
    check("  the lag at the poll's start (frames waiting)", static_cast<double>(live_take_lag(&L)), 4096, 0);
    check("  taken: 0 until the next poll", static_cast<double>(live_take_lag(&L)), 0, 0);
    push(73728);
    live_poll(&L);
    check("73 728 frames written before the next poll: frames lost (12 800 - 4096)",
          static_cast<double>(live_missed_frames(&L)), 8704, 0);
    check("  in the results mapping's header", static_cast<double>(h->analysis_missed_frames.load()), 8704, 0);
    check("  the lag at the poll's start (frames)", static_cast<double>(live_take_lag(&L)), 73728, 0);
    live_reset_missed(&L);
    check("reset with the input's counters: the count and the header's (sum)",
          static_cast<double>(live_missed_frames(&L) + h->analysis_missed_frames.load()), 0, 0);
    live_free(&L);
    ingest_free(&in);
    block_free(&mem);
    block_free(&t.mem);
}

// The latest-frame spectrum leaves out the transforms that cannot be published (framework_plan.md, Section 104): two
// Welch fed the same frames, both published by live.cpp's rule (the newest segment, once it ends at least P frames
// after the end last published), one told to skip what cannot be published, publish the same ends and bit for bit the
// same spectra. At 48 kHz, 1024 points, a hop of 32 frames (96.875 %), P = 1600 frames (a thirtieth of a second), two
// channels of a tone in noise, fed in packets of 480 frames for 2 s: a publication at every fourth packet boundary,
// 1920 frames apart, 50 in all. Without overload rejection the skipping one transforms only each feed's last segment
// that can stay, one in 60; with rejection and a clipped sample every 7001 frames it transforms every segment from
// P after the last publication on, 11 in 60, and rejects the same segments.
static void check_latest_frame_skip() {
    std::printf("spectrum: the latest-frame mode skips the transforms it cannot publish\n");
    for (int reject = 0; reject < 2; ++reject) {
        const uint32_t n = 1024, hop = 32, ch = 2;
        const uint64_t P = 1600, total = 96000, packet = 480;
        WelchConfig wc = {n, hop, ch, WIN_HANN, 48000.0, true, AVG_NONE, 0, reject != 0, false};
        Welch a, b;
        welch_init(&a, &wc);
        welch_init(&b, &wc);
        std::vector<float> x(total * ch);
        uint64_t lcg = 99;
        for (uint64_t i = 0; i < total; ++i)
            for (uint32_t c = 0; c < ch; ++c) {
                lcg = lcg * 6364136223846793005ull + 1442695040888963407ull;
                const double noise = static_cast<double>(lcg >> 11) / 4503599627370496.0 - 1.0;
                const double t = static_cast<double>(i) / 48000.0;
                double v = 0.3 * std::sin(2.0 * kPiD * 1000.0 * (c + 1) * t) + 1e-3 * noise;
                if (reject && i % 7001 == 3000 && c == 1) v = 1.0;  // a clipped sample now and then
                x[i * ch + c] = static_cast<float>(v);
            }
        uint64_t last_a = 0, last_b = 0, pubs = 0, same = 0, ends = 0, mismatch = 0, done_a = 0;
        std::vector<double> pa(n / 2 + 1), pb(n / 2 + 1);
        for (uint64_t f = 0; f < total; f += packet) {
            a.skip_before = last_a > 0 ? last_a + P : 0;
            a.skip_ahead = true;
            done_a += welch_feed(&a, x.data() + f * ch, packet, f);
            welch_feed(&b, x.data() + f * ch, packet, f);
            const bool pub_a = a.segments > 0 && a.acc_end_index != last_a && a.acc_end_index >= last_a + P;
            const bool pub_b = b.segments > 0 && b.acc_end_index != last_b && b.acc_end_index >= last_b + P;
            if (pub_a != pub_b) {  // one publishes and the other not
                ++mismatch;
                if (pub_a) last_a = a.acc_end_index;
                if (pub_b) last_b = b.acc_end_index;
                continue;
            }
            if (!pub_a) continue;
            ++pubs;
            ends += a.acc_end_index == b.acc_end_index;
            bool eq = true;
            for (uint32_t c = 0; c < ch; ++c) {
                welch_power(&a, c, pa.data());
                welch_power(&b, c, pb.data());
                eq = eq && std::memcmp(pa.data(), pb.data(), pa.size() * sizeof(double)) == 0;
            }
            same += eq;
            last_a = a.acc_end_index;
            last_b = b.acc_end_index;
        }
        const char* tag = reject ? "with overload rejection" : "without overload rejection";
        char what[160];
        std::snprintf(what, sizeof(what), "%s: packets where only one of the two published", tag);
        check(what, static_cast<double>(mismatch), 0.0, 0);
        std::snprintf(what, sizeof(what), "%s: publications at the same ends (of %llu)", tag,
                      static_cast<unsigned long long>(pubs));
        check(what, static_cast<double>(ends), static_cast<double>(pubs), 0);
        std::snprintf(what, sizeof(what), "%s: published spectra bit for bit the same", tag);
        check(what, static_cast<double>(same), static_cast<double>(pubs), 0);
        if (!reject) {
            std::snprintf(what, sizeof(what), "%s: publications, one every 1920 frames (50)", tag);
            check(what, static_cast<double>(pubs), 50.0, 0);
        }
        std::snprintf(what, sizeof(what), "%s: segments rejected alike", tag);
        check(what, static_cast<double>(a.rejected), static_cast<double>(b.rejected), 0);
        if (!reject) {  // one transform per publication, and one in the packet before the first: 51 of 2969 segments
            std::snprintf(what, sizeof(what), "%s: transforms by the skipping one (51 of 2969 segments)", tag);
            check(what, static_cast<double>(done_a), 51.0, 0);
        } else {  // the segments from P after the last publication to the next packet boundary: at most 11 each
            std::snprintf(what, sizeof(what), "%s: transforms by the skipping one, at most 11 a publication (1 = yes)",
                          tag);
            check(what, done_a <= 11 * pubs + 11 ? 1.0 : 0.0, 1.0, 0);
        }
        std::snprintf(what, sizeof(what), "%s: every segment transformed, skipped or rejected (2969)", tag);
        check(what, static_cast<double>(done_a + a.skipped + a.rejected), 2969.0, 0);
        welch_free(&a);
        welch_free(&b);
    }
}

// Overload rejection by the newest clipped sample (framework_plan.md, Section 104): the segments a linear average of
// 1024 points and a hop of 256 rejects are those holding a sample at or above 0.999 FS, counted directly segment by
// segment; two channels of a tone with a clipped sample at 40 places, fed in packets of 333 frames, a gap of 5000
// frames after frame 20 000, and a restart of the indices at 0 after frame 35 000.
static void check_clip_scan() {
    std::printf("spectrum: overload rejection from the newest clipped sample\n");
    const uint32_t n = 1024, hop = 256, ch = 2;
    WelchConfig wc = {n, hop, ch, WIN_HANN, 48000.0, true, AVG_LINEAR, 0, true, false};
    Welch w;
    welch_init(&w, &wc);
    const uint64_t total = 50000;
    std::vector<float> x(total * ch);
    uint64_t lcg = 5;
    std::vector<bool> clip(total, false);
    for (uint64_t i = 0; i < total; ++i)
        for (uint32_t c = 0; c < ch; ++c) x[i * ch + c] = static_cast<float>(0.5 * std::sin(0.01 * i + c));
    for (int k = 0; k < 40; ++k) {
        lcg = lcg * 6364136223846793005ull + 1442695040888963407ull;
        const uint64_t i = (lcg >> 20) % total;
        x[i * ch + (k & 1)] = (k % 3 == 0) ? -1.0f : 1.0f;
        clip[i] = true;
    }
    // the three runs, as (first frame of the data, its index, frames): the gap and the restart are breaks
    const uint64_t runs[3][3] = {{0, 0, 20000}, {20000, 25000, 15000}, {35000, 0, 15000}};
    uint64_t expected = 0, segs = 0;
    for (const auto& r : runs) {
        for (uint64_t f = 0; f < r[2]; f += 333)
            welch_feed(&w, x.data() + (r[0] + f) * ch, std::min<uint64_t>(333, r[2] - f), r[1] + f);
        for (uint64_t start = 0; start + n <= r[2]; start += hop) {  // the run's segments, tested directly
            bool hit = false;
            for (uint64_t i = start; i < start + n && !hit; ++i) hit = clip[r[0] + i];
            expected += hit;
            ++segs;
        }
    }
    check("segments rejected, against a direct test of each", static_cast<double>(w.rejected),
          static_cast<double>(expected), 0);
    check("segments averaged and rejected, all of them", static_cast<double>(w.segments + w.rejected),
          static_cast<double>(segs), 0);
    check("some segments rejected and some kept (1 = yes)", expected > 0 && expected < segs ? 1.0 : 0.0, 1.0, 0);
    welch_free(&w);
}

// ---- oscillator --------------------------------------------------------------------------------------------------

// ---- live processing into the results mapping -----------------------------------------------------------------------

// A 1 kHz tone of amplitude 0.25 on two channels through the ingest into a stream, then the live processor with a
// triggered scope and an averaged spectrum, publishing into a results mapping in heap memory, read back with the
// readers' protocol.
static void check_live() {
    std::printf("live processing: scope and spectrum into the results mapping\n");
    TestSourceConfig cfg;
    std::memset(static_cast<void*>(&cfg), 0, sizeof(cfg));
    cfg.sample_rate = 48000;
    cfg.channels = 2;
    cfg.packet_frames = 480;
    cfg.tones[0] = {1000.0, 0.25};
    cfg.n_tones = 1;
    cfg.noise_rms = 1e-4;
    cfg.seed = 3;
    cfg.total_frames = 48000;
    TestStream t;
    test_stream(&t, 1 << 17, 2, 480, 1024);
    Ingest in;
    ingest_init(&in, &t.v.ring, &t.v.blocks, nullptr, FMT_F32, 2, 48000, 480, 48000);
    test_source_run(&cfg, &in, nullptr);

    ResultSlotRequest req[kLiveSlots];
    live_slot_requests(0, 2, 1000, 8192, req);
    const uint64_t bytes = results_layout_bytes(req, kLiveSlots);
    Block mem = block_alloc(bytes);
    check("results mapping laid out", results_init(mem.p, bytes, req, kLiveSlots, 1234), 1, 0);
    Live L;
    check("live processor set up", live_init(&L, &t.v, mem.p, 0, 1, 48000, 8192), 1, 0);
    reader_start_at(&L.reader, 0);  // read the stream from its start

    LiveScopeSettings ss;
    std::memset(&ss, 0, sizeof(ss));
    ss.scope.trigger.type = TRIG_EDGE;
    ss.scope.trigger.slope = SLOPE_RISING;
    ss.scope.trigger.level = 0.0;
    ss.scope.trigger.hysteresis = 0.01;
    ss.scope.mode = TRIG_NORMAL;
    ss.scope.span = 480;
    ss.scope.pre_frames = 120;
    ss.scope.auto_timeout = 4800;
    ss.max_points = 1000;
    live_set_scope(&L, &ss);
    WelchConfig wc = {4800, 2400, 2, WIN_HANN, 48000.0, true, AVG_LINEAR, 0};
    live_set_spectrum(&L, &wc, SCALE_POWER_DBFS, 0);
    uint32_t n_pub = live_poll(&L);
    check("results published by one poll (a trace and a spectrum)", n_pub, 2, 0);

    std::vector<float> vals(2 * 8192);
    ResultBuffer hdr;
    uint64_t num = results_read(mem.p, 0, &hdr, vals.data(), vals.size());
    check("scope: result number", static_cast<double>(num), 1, 0);
    check("scope: triggered", (hdr.flags & RESF_TRIGGERED) != 0, 1, 0);
    // sent as samples, the span goes with kScopeMargin frames beyond each end (RESF_MARGIN; plan Section 155.11), the
    // result's first_index, end_index and x0 staying the span's
    check("scope: sent with frames beyond each end (RESF_MARGIN; 1 = yes)", (hdr.flags & RESF_MARGIN) != 0, 1, 0);
    check("scope: points per channel, the span's 480 and kScopeMargin at each end", hdr.points,
          480 + 2 * kScopeMargin, 0);
    check("scope: trace_frames, the span", static_cast<double>(hdr.trace_frames), 480, 0);
    check("scope: end_index - first_index, the span", static_cast<double>(hdr.end_index - hdr.first_index), 480, 0);
    // The rising zero crossings of channel 0 lie at multiples of 48 frames.
    double tt = hdr.trigger_time;
    check("scope: trigger at a rising zero crossing (frames from a multiple of 48)", tt - 48.0 * std::round(tt / 48.0), 0.0,
          0.01);
    check("scope: x0 = (first_index - trigger_time) / fs (s)", hdr.x0,
          (static_cast<double>(hdr.first_index) - tt) / 48000.0, 1e-12);
    check("scope: the trigger lies 119 to 120 frames after the trace's start", (tt - hdr.first_index > 119.0 - 1e-9) &&
                                                                                  (tt - hdr.first_index <= 120.0 + 1e-9),
          1, 0);
    double worst = 0.0;
    const uint32_t P = hdr.points;
    for (uint32_t c = 0; c < 2; ++c)
        for (uint32_t i = 0; i < P; ++i)
            worst = std::max(worst, static_cast<double>(std::fabs(
                                        vals[c * P + i] - ring_frame(&t.v.ring, hdr.first_index - kScopeMargin + i)[c])));
    check("scope: values equal the ring's frames, those beyond each end included", worst, 0.0, 0.0);

    num = results_read(mem.p, 1, &hdr, vals.data(), vals.size());
    check("spectrum: result number", static_cast<double>(num), 1, 0);
    check("spectrum: bins", hdr.points, 2401, 0);
    check("spectrum: bin spacing (Hz)", hdr.dx, 10.0, 1e-12);
    check("spectrum: segments (1 s at a hop of 2400)", static_cast<double>(hdr.segments), 19, 0);
    check("spectrum: channel 0 at 1 kHz (dBFS, 20 log10 0.25)", vals[100], 20.0 * std::log10(0.25), 1e-3);
    check("spectrum: channel 1 at 1 kHz (dBFS)", vals[2401 + 100], 20.0 * std::log10(0.25), 1e-3);

    // A long trace reduced to min-max pairs: 4800 frames into 50 pairs of 96 frames, two periods each.
    ss.scope.span = 4800;
    ss.scope.pre_frames = 0;
    ss.max_points = 100;
    ss.scope.mode = TRIG_FREE;
    L.max_trace_frames = 48000;
    live_set_scope(&L, &ss);
    live_poll(&L);
    num = results_read(mem.p, 0, &hdr, vals.data(), vals.size());
    check("scope, min-max: result number", static_cast<double>(num), 2, 0);
    check("scope, min-max: flagged as pairs", (hdr.flags & RESF_MINMAX) != 0, 1, 0);
    check("scope, min-max: values per channel", hdr.points, 100, 0);
    double lo = 1.0, hi = 0.0;
    for (uint32_t j = 0; j < 50; ++j) {
        lo = std::min(lo, static_cast<double>(-vals[2 * j]));
        hi = std::max(hi, static_cast<double>(vals[2 * j + 1]));
    }
    check("scope, min-max: every pair spans the tone (smallest of -min, FS)", lo, 0.25, 1e-3);
    check("scope, min-max: time per pair (s)", hdr.dx, 96.0 / 48000.0, 1e-12);

    // The cross-spectrum row: the test source puts the tone on channel 1 pi/4 after channel 0, so G_01 = |X|^2 e^(i pi/4);
    // its magnitude reads 20 log10 0.25, its real part 10 log10(cos(pi/4)) = 1.505 dB lower.
    live_scope_off(&L);
    check("cross row set (real part)", live_spectrum_cross(&L, CROSS_REAL, 0, 1), 1, 0);
    reader_start_at(&L.reader, 0);
    live_poll(&L);
    results_read(mem.p, 1, &hdr, vals.data(), vals.size());
    check("spectrum with the cross row: rows", hdr.channels, 3, 0);
    check("spectrum with the cross row: flagged", (hdr.flags & RESF_CROSS) != 0, 1, 0);
    check("cross row, real part at 1 kHz (dB)", vals[2 * 2401 + 100],
          20.0 * std::log10(0.25) + 10.0 * std::log10(std::cos(3.14159265358979323846 / 4.0)), 1e-3);
    check("spectrum with the cross row: channel b as it is (0 = not flagged inverted)",
          (hdr.flags & RESF_CROSS_INVERTED) != 0, 0, 0);
    // Channel b taken with the opposite sign (plan Section 85.6): G_01 = -|X|^2 e^(i pi/4), so the real part is
    // negative and written as -300 dB, the magnitude stays, and the result says so.
    check("cross row set, channel b taken with the opposite sign", live_spectrum_cross(&L, CROSS_REAL, 0, 1, true), 1, 0);
    reader_start_at(&L.reader, 0);
    live_poll(&L);
    results_read(mem.p, 1, &hdr, vals.data(), vals.size());
    check("channel b inverted: flagged", (hdr.flags & RESF_CROSS_INVERTED) != 0, 1, 0);
    check("channel b inverted: real part at 1 kHz, not positive (dB)", vals[2 * 2401 + 100], -300.0, 0);
    // The signed real part (CROSS_REAL_SIGNED, plan Section 96): the linear value 2 Re G_01 = 0.25^2 cos(pi/4), whose
    // 10 log10 the real part above writes, and its negative with channel b inverted.
    const double re_lin = 0.25 * 0.25 * std::cos(3.14159265358979323846 / 4.0);
    check("cross row set (signed real part, channel b inverted)", live_spectrum_cross(&L, CROSS_REAL_SIGNED, 0, 1, true),
          1, 0);
    reader_start_at(&L.reader, 0);
    live_poll(&L);
    results_read(mem.p, 1, &hdr, vals.data(), vals.size());
    check("signed real part: the result's form", hdr.cross_form, 5, 0);
    check("signed real part, channel b inverted: at 1 kHz (FS^2)", vals[2 * 2401 + 100], -re_lin, 1e-6);
    live_spectrum_cross(&L, CROSS_REAL_SIGNED, 0, 1);
    reader_start_at(&L.reader, 0);
    live_poll(&L);
    results_read(mem.p, 1, &hdr, vals.data(), vals.size());
    check("signed real part at 1 kHz (FS^2)", vals[2 * 2401 + 100], re_lin, 1e-6);
    live_spectrum_cross(&L, CROSS_MAGNITUDE, 0, 1, true);
    reader_start_at(&L.reader, 0);
    live_poll(&L);
    results_read(mem.p, 1, &hdr, vals.data(), vals.size());
    check("channel b inverted: magnitude at 1 kHz unchanged (dB)", vals[2 * 2401 + 100], 20.0 * std::log10(0.25), 1e-3);
    live_spectrum_cross(&L, CROSS_MAGNITUDE, 0, 1);
    reader_start_at(&L.reader, 0);
    live_poll(&L);
    results_read(mem.p, 1, &hdr, vals.data(), vals.size());
    check("cross row, magnitude at 1 kHz (dB)", vals[2 * 2401 + 100], 20.0 * std::log10(0.25), 1e-3);
    check("cross row, channel b as it is again (0 = not flagged inverted)", (hdr.flags & RESF_CROSS_INVERTED) != 0, 0, 0);
    // 19 segments of Hann at 50 % overlap: OC(N/2) = (N/16) / (3N/8) = 1/6 for a periodic Hann window, rho_1 = 1/36,
    // and the mean is worth 19 / (1 + 2 (1 - 1/19) / 36) = 19 / (1 + 1/19) = 361/20 independent segments
    // (framework_plan.md, Section 101)
    check("spectrum: equivalent segments of the linear average, overlap counted", hdr.equivalent_segments, 18.05, 1e-9);
    const uint64_t before = hdr.number;
    live_spectrum_hold(&L, true);
    uint64_t after = results_read(mem.p, 1, &hdr, vals.data(), vals.size());
    check("hold: published once more, flagged as held", (after == before + 1) && (hdr.flags & RESF_HELD) != 0, 1, 0);

    WelchConfig triggered = wc;
    triggered.nfft = triggered.hop = 256;
    live_set_spectrum(&L, &triggered, SCALE_POWER_DBFS, 0, true);
    ss.scope.mode = TRIG_NORMAL;
    ss.scope.span = 480;
    ss.scope.pre_frames = 120;
    live_set_scope(&L, &ss);
    reader_start_at(&L.reader, 0);
    live_poll(&L);
    ResultBuffer trace_hdr;
    results_read(mem.p, 0, &trace_hdr, vals.data(), vals.size());
    const uint64_t triggered_number = results_read(mem.p, 1, &hdr, vals.data(), vals.size());
    check("scope edge publishes a new triggered FFT", (trace_hdr.flags & RESF_TRIGGERED) != 0 &&
          triggered_number == after + 1, 1, 0);
    check("triggered FFT starts at the crossing (frames)", static_cast<double>(hdr.first_index),
          std::ceil(trace_hdr.trigger_time), 0);
    for (auto mode : {TRIG_FREE, TRIG_AUTO}) {
        ss.scope.mode = mode;
        ss.scope.trigger.level = 0.9;  // Auto times out because the test tone never crosses this level.
        live_set_scope(&L, &ss);
        reader_start_at(&L.reader, 0);
        live_poll(&L);
        results_read(mem.p, 0, &trace_hdr, vals.data(), vals.size());
        check("scope published an untriggered trace", (trace_hdr.flags & RESF_TRIGGERED) == 0, 1, 0);
        check("untriggered scope trace does not publish a triggered FFT",
              results_read(mem.p, 1, &hdr, vals.data(), vals.size()) == triggered_number, 1, 0);
    }

    // The lock-in: two demodulators on the 1 kHz tone (channel 1 is pi/4 ahead), read from the lock-in stream and the
    // snapshot. The tone is a sine like the oscillator's reference, so channel 0 reads X = R, Y = 0.
    check("lock-in set up in live processing", live_lockin_init(&L, 2), 1, 0);
    DemodConfig dc;
    std::memset(&dc, 0, sizeof(dc));
    dc.ref = REF_OSCILLATOR;
    dc.freq = 1000.0;
    dc.harmonic = 1;
    dc.poles = 4;
    dc.tau = 0.02;
    dc.stats_window = 0.2;
    dc.ratio_to = -1;
    lockin_set_demod(live_lockin(&L), 0, &dc, nullptr, nullptr);
    dc.a = 1;
    lockin_set_demod(live_lockin(&L), 1, &dc, nullptr, nullptr);
    check("lock-in output rate (Hz)", lockin_set_rate(live_lockin(&L), 100.0), 100.0, 0.0);
    TestStream ls;
    test_stream(&ls, 1 << 12, kLockinChannels, 2048, 256);
    live_lockin_stream(&L, &ls.v, "test-lockin", 1);
    reader_start_at(&L.reader, 0);
    live_poll(&L);
    const uint64_t nl = ring_write_count(&ls.v.ring);
    check("lock-in stream: outputs for 1 s at 100 Hz", static_cast<double>(nl), 100, 0);
    const float* lastf = ring_frame(&ls.v.ring, nl - 1);
    // The test source adds noise of 1e-4 rms: S = 2 (1e-4)^2 / 48000 FS^2/Hz, so X and Y scatter by
    // sqrt(S * 5 / (64 * 0.02 s)) = 1.3e-6; the tolerance is five times that.
    check("lock-in stream: X of channel 0 (FS rms)", lastf[0], 0.25 / std::sqrt(2.0), 7e-6);
    check("lock-in stream: Y of channel 0", lastf[1], 0.0, 7e-6);
    check("lock-in stream: phase of channel 1 (rad)", std::atan2(lastf[3], lastf[2]), 3.14159265358979323846 / 4.0, 1e-5);
    BlockRecord lb[4];
    bool complete = false;
    uint64_t nb = blocks_copy_since(&ls.v.blocks, 0, lb, 4, &complete);
    check("lock-in stream: first block starts a session at capture index 0", nb >= 1 && lb[0].device_position == 0 &&
              (lb[0].flags & BLK_SESSION_START) != 0, 1, 0);
    live_lockin_snapshot(&L);
    std::vector<float> sv(2 * kLockinRows * kLockinColumns);
    results_read(mem.p, 2, &hdr, sv.data(), sv.size());
    const double* row = reinterpret_cast<const double*>(sv.data());
    check("lock-in snapshot: kind and rows", hdr.kind == RES_LOCKIN && hdr.channels == kLockinRows, 1, 0);
    check("lock-in snapshot: demodulator 0 enabled and settled (flags)", row[0], 3, 0);
    check("lock-in snapshot: R of demodulator 0 (FS rms)", row[3], 0.25 / std::sqrt(2.0), 7e-6);
    {  // the filter's noise bandwidth with the bank's means before each output (interfaces.md, Section 16.7)
        const LockinBank* kb = live_lockin(&L);
        double chain = 0.0;
        lockin_chain_figures(kb->fs, 1, 4, 0.02, kb->D, kb->K, &chain, nullptr);
        check("lock-in snapshot: noise bandwidth of 4 poles, 20 ms, with the means (Hz)", row[12], chain, 1e-12);
        check("  below the poles' own 5 / (64 tau) by less than 1 % (1 = yes)",
              row[12] < 5.0 / 64.0 / 0.02 && row[12] > 0.99 * 5.0 / 64.0 / 0.02 ? 1.0 : 0.0, 1.0, 0.0);
    }
    check("lock-in snapshot: the stream's name", std::strcmp(reinterpret_cast<const char*>(&hdr) + 160, "test-lockin") == 0, 1, 0);
    // A batch longer than the stream's largest write K: the same 100 outputs again (the bank starts again at index 0)
    // into a stream that advertises K = 32 go in chunks of at most 32 frames, each with its own block record, the
    // chunks continuous and only the first starting a session (ring.h: no writer publishes more than K at once).
    {
        TestStream l2;
        test_stream(&l2, 1 << 12, kLockinChannels, 32, 256);
        live_lockin_stream(&L, &l2.v, "test-lockin-2", 2);
        reader_start_at(&L.reader, 0);
        live_poll(&L);
        check("lock-in batch over K: outputs written (frames)", static_cast<double>(ring_write_count(&l2.v.ring)), 100, 0);
        BlockRecord cb[16];
        bool all = false;
        const uint64_t nc = blocks_copy_since(&l2.v.blocks, 0, cb, 16, &all);
        bool chunks_ok = all && nc == 4, continuous = true, one_start = true;
        uint64_t largest = 0;
        for (uint64_t j = 0; j < nc; ++j) {
            if (cb[j].frames != (j < 3 ? 32u : 4u)) chunks_ok = false;
            largest = std::max<uint64_t>(largest, cb[j].frames);
            if (j > 0 && (cb[j].first_index != cb[j - 1].first_index + cb[j - 1].frames ||
                          cb[j].device_position != cb[j - 1].device_position + cb[j - 1].frames * live_lockin(&L)->D))
                continuous = false;
            if (((cb[j].flags & BLK_SESSION_START) != 0) != (j == 0)) one_start = false;
        }
        check("lock-in batch over K: block records (32, 32, 32 and 4 frames)", chunks_ok ? 1.0 : 0.0, 1.0, 0.0);
        check("lock-in batch over K: the largest record (frames), at most K", static_cast<double>(largest), 32, 0);
        check("lock-in batch over K: records continuous in the ring and in capture indices (1 = yes)",
              continuous ? 1.0 : 0.0, 1.0, 0.0);
        check("lock-in batch over K: only the first record starts a session (1 = yes)", one_start ? 1.0 : 0.0, 1.0, 0.0);
        double diff = 0.0;
        for (uint64_t i = 0; i < 100; ++i)
            for (uint32_t c = 0; c < 2 * kMaxDemods; ++c)
                diff = std::max(diff, std::fabs(static_cast<double>(ring_frame(&l2.v.ring, i)[c]) - ring_frame(&ls.v.ring, i)[c]));
        check("lock-in batch over K: the same outputs as in one write (largest difference)", diff, 0.0, 0.0);
        block_free(&l2.mem);

        TestStream held;
        test_stream(&held, 64, kLockinChannels, 32, 256);
        live_lockin_stream(&L, &held.v, "test-lockin-held", 3);
        ring_hold_from(&held.v.ring, 0);
        reader_start_at(&L.reader, 0);
        live_poll(&L);
        check("lock-in batch too large for a lossless hold: no partial write",
              static_cast<double>(ring_write_count(&held.v.ring)), 0, 0);
        check("lock-in batch too large for a lossless hold: all outputs counted as refused",
              static_cast<double>(L.lockin_refused), 100, 0);
        block_free(&held.mem);

        // A batch longer than the frame buffer the outputs are copied through (kLockinWriteChunk, live.h): at the
        // input's own rate (D = 1, one output per frame) the 48000 frames give 48000 outputs, written into a stream
        // whose K = 2^15 exceeds the buffer, so in ceil(48000 / kLockinWriteChunk) records of at most
        // kLockinWriteChunk frames, continuous, only the first starting a session.
        check("lock-in output rate at the input's rate (Hz)", lockin_set_rate(live_lockin(&L), 48000.0), 48000.0, 0.0);
        TestStream big;
        test_stream(&big, 1 << 16, kLockinChannels, 1 << 15, 256);
        live_lockin_stream(&L, &big.v, "test-lockin-big", 4);
        reader_start_at(&L.reader, 0);
        live_poll(&L);
        check("lock-in batch over the copy buffer: outputs written (frames)",
              static_cast<double>(ring_write_count(&big.v.ring)), 48000, 0);
        BlockRecord gb[64];
        bool gall = false;
        const uint64_t ng = blocks_copy_since(&big.v.blocks, 0, gb, 64, &gall);
        uint64_t glargest = 0, gsum = 0;
        bool gcontinuous = true, gone_start = true;
        for (uint64_t j = 0; j < ng; ++j) {
            glargest = std::max<uint64_t>(glargest, gb[j].frames);
            gsum += gb[j].frames;
            if (j > 0 && gb[j].first_index != gb[j - 1].first_index + gb[j - 1].frames) gcontinuous = false;
            if (((gb[j].flags & BLK_SESSION_START) != 0) != (j == 0)) gone_start = false;
        }
        check("lock-in batch over the copy buffer: block records",
              static_cast<double>(gall ? ng : 0), (48000 + kLockinWriteChunk - 1) / kLockinWriteChunk, 0);
        check("lock-in batch over the copy buffer: the largest record (frames), the buffer's size",
              static_cast<double>(glargest), kLockinWriteChunk, 0);
        check("lock-in batch over the copy buffer: the records' frames add up (frames)", static_cast<double>(gsum),
              48000, 0);
        check("lock-in batch over the copy buffer: records continuous, only the first starting a session (1 = yes)",
              gcontinuous && gone_start ? 1.0 : 0.0, 1.0, 0.0);
        block_free(&big.mem);
    }
    block_free(&ls.mem);
    live_free(&L);
    ingest_free(&in);
    block_free(&mem);
    block_free(&t.mem);
}

// ---- the journal of changed system settings ------------------------------------------------------------------------

// In a file of its own in the working folder, never the real journal: the first value noted stays, a removal removes
// only its endpoint, a missing file is an empty journal, and the file goes when it is empty.
static void check_live_persist() {
    std::printf("live processing: the scope's persistence picture in the results mapping\n");
    // 1 s of a 1 kHz tone of 0.25 FS on two channels (channel 1 pi/4 ahead), as in check_live. A rising trigger at 0 FS
    // with a span of 120 frames (2.5 periods), 30 of them before the trigger: traces do not overlap, so every third
    // crossing gives a trace, at 48 + 144 k frames; the last whose post-trigger frames lie within the second is
    // k = 332, so 333 traces are counted.
    TestSourceConfig cfg;
    std::memset(static_cast<void*>(&cfg), 0, sizeof(cfg));
    cfg.sample_rate = 48000;
    cfg.channels = 2;
    cfg.packet_frames = 480;
    cfg.tones[0] = {1000.0, 0.25};
    cfg.n_tones = 1;
    cfg.noise_rms = 1e-4;
    cfg.seed = 3;
    cfg.total_frames = 48000;
    TestStream t;
    test_stream(&t, 1 << 17, 2, 480, 1024);
    Ingest in;
    ingest_init(&in, &t.v.ring, &t.v.blocks, nullptr, FMT_F32, 2, 48000, 480, 48000);
    test_source_run(&cfg, &in, nullptr);

    ResultSlotRequest req[kLiveSlots];
    live_slot_requests(0, 2, 1000, 8192, req);
    const uint64_t bytes = results_layout_bytes(req, kLiveSlots);
    Block mem = block_alloc(bytes);
    results_init(mem.p, bytes, req, kLiveSlots, 1234);
    Live L;
    check("live processor set up", live_init(&L, &t.v, mem.p, 0, 1, 48000, 8192), 1, 0);
    check("persistence slot found", live_persist_init(&L, kPersistSlot), 1, 0);
    reader_start_at(&L.reader, 0);

    LiveScopeSettings ss;
    std::memset(&ss, 0, sizeof(ss));
    ss.scope.trigger.type = TRIG_EDGE;
    ss.scope.trigger.slope = SLOPE_RISING;
    ss.scope.trigger.level = 0.0;
    ss.scope.trigger.hysteresis = 0.01;
    ss.scope.mode = TRIG_NORMAL;
    ss.scope.span = 120;
    ss.scope.pre_frames = 30;
    ss.scope.auto_timeout = 4800;
    ss.max_points = 1000;
    live_set_scope(&L, &ss);
    // The picture: 240 columns (2 per frame) by 100 rows over -0.5 .. 0.5 FS, a level v on row (0.5 - v) 100.
    PersistConfig pc;
    std::memset(&pc, 0, sizeof(pc));
    pc.width = 240;
    pc.height = 100;
    pc.flags = PERSIST_ON;
    pc.length = 0.0;
    for (uint32_t c = 0; c < kPersistMaxChannels; ++c) {
        pc.y_min[c] = -0.5f;
        pc.y_max[c] = 0.5f;
    }
    check("persistence set", live_set_persist(&L, &pc, 10.0, 42.0), 1, 0);
    const uint32_t n_pub = live_poll(&L);
    check("one poll publishes the newest trace and one picture", n_pub, 2, 0);

    std::vector<float> vals(2 * 240 * 100 / 4);
    ResultBuffer hdr;
    const uint64_t num = results_read(mem.p, kPersistSlot, &hdr, vals.data(), vals.size());
    PersistResultInfo info;
    std::memcpy(&info, reinterpret_cast<const uint8_t*>(&hdr) + 152, sizeof(info));
    check("picture: result number", static_cast<double>(num), 1, 0);
    check("picture: kind", hdr.kind, RES_PERSIST, 0);
    check("picture: channels", hdr.channels, 2, 0);
    check("picture: 32-bit units per channel (240 x 100 / 4)", hdr.points, 6000, 0);
    check("picture: traces counted (every third crossing)", static_cast<double>(info.records), 333, 0);
    check("picture: traces held, with an infinite length every trace counted (plan Section 81)",
          static_cast<double>(info.frames_held), 333, 0);
    check("picture: traces skipped", static_cast<double>(info.skipped), 0, 0);
    check("picture: triggers lost from a full queue", static_cast<double>(info.dropped), 0, 0);
    check("picture: the client's tag", info.tag, 42.0, 0.0);
    check("picture: size (columns, rows)", info.width * 1000.0 + info.height, 240100.0, 0.0);
    check("picture: x0, the left edge 30 frames before the trigger (s)", hdr.x0, -30.0 / 48000.0, 1e-15);
    check("picture: dx, one column (s)", hdr.dx, 120.0 / 240.0 / 48000.0, 1e-15);
    const uint8_t* px = reinterpret_cast<const uint8_t*>(vals.data());
    // Column 60 holds the trigger (30 frames of 120 into 240 columns) and the half frame after it: channel 0 rises
    // from 0 FS (row 50) to 0.0164 FS (row 48.4), channel 1 from 0.25 sin(pi/4) = 0.177 FS (row 32.3) to row 31.2.
    // Every trace passes through these pixels: they read 255.
    check("picture, channel 0: the trigger's column, row 49 (byte)", px[49 * 240 + 60], 255, 0);
    check("picture, channel 1: the trigger's column, row 32 (byte)", px[240 * 100 + 32 * 240 + 60], 255, 0);
    uint32_t above = 0;
    for (uint32_t i = 0; i < 20 * 240; ++i) above += px[i] != 0 ? 1u : 0u;
    check("picture, channel 0: nothing above 0.3 FS (rows 0 .. 19, lit pixels)", above, 0, 0);

    // A setting of the same span and trigger position keeps the picture; another span starts it again.
    check("no new frames: nothing published", live_poll(&L), 0, 0);
    ss.scope.trigger.level = 0.01;
    live_set_scope(&L, &ss);
    check("same span and position: the picture is kept (traces)", static_cast<double>(L.persist.records), 333, 0);
    live_scope_off(&L);  // Stop, then Single or Run with the same settings (plan Section 81.4)
    ss.scope.mode = TRIG_SINGLE;
    live_set_scope(&L, &ss);
    check("the scope off, then set again in single mode, same span and position: the picture is kept (traces)",
          static_cast<double>(L.persist.records), 333, 0);
    ss.scope.mode = TRIG_NORMAL;
    live_set_scope(&L, &ss);
    ss.scope.span = 240;
    live_set_scope(&L, &ss);
    live_poll(&L);
    results_read(mem.p, kPersistSlot, &hdr, vals.data(), vals.size());
    PersistResultInfo info2;
    std::memcpy(&info2, reinterpret_cast<const uint8_t*>(&hdr) + 152, sizeof(info2));
    check("another span: the picture starts again (traces)", static_cast<double>(info2.records), 0, 0);
    check("another span: a new generation", info2.generation, info.generation + 1, 0);
    pc.flags = 0;
    check("persistence off", live_set_persist(&L, &pc, 10.0, 43.0), 1, 0);
    check("persistence off: buffers freed", L.persist.hits == nullptr ? 1 : 0, 1, 0);
    live_free(&L);
    ingest_free(&in);
    block_free(&mem);
    block_free(&t.mem);
}

static void check_sysfx_journal() {
    std::printf("journal of changed system settings\n");
    const char* path = "check_sysfx_journal.txt";
    std::remove(path);
    JournalEntry e[kJournalMax];
    check("missing journal: no entries", journal_load(path, e, kJournalMax), 0, 0);
    journal_add(path, "{0.0.1.00000000}.{aaaa}", 0);
    journal_add(path, "{0.0.1.00000000}.{bbbb}", -1);
    journal_add(path, "{0.0.1.00000000}.{aaaa}", 1);  // a second change of the same endpoint
    int32_t v = 99;
    check("two endpoints noted", journal_load(path, e, kJournalMax), 2, 0);
    check("the first value noted stays", journal_find(path, "{0.0.1.00000000}.{aaaa}", &v) ? v : 99, 0, 0);
    check("\"not set\" is kept as -1", journal_find(path, "{0.0.1.00000000}.{bbbb}", &v) ? v : 99, -1, 0);
    journal_remove(path, "{0.0.1.00000000}.{aaaa}");
    check("removal leaves the other endpoint", journal_load(path, e, kJournalMax), 1, 0);
    check("the removed endpoint is gone", journal_find(path, "{0.0.1.00000000}.{aaaa}", &v), 0, 0);
    journal_remove(path, "{0.0.1.00000000}.{bbbb}");
    FILE* f = std::fopen(path, "rb");
    check("an empty journal leaves no file", f != nullptr, 0, 0);
    if (f) std::fclose(f);
}

static void check_live_xy_persist() {
    std::printf("live processing: the X-Y picture in the results mapping\n");
    // 1 s of the 1 kHz tone of 0.25 FS on two channels, channel 1 pi/4 ahead, as in check_live_persist: channel 1
    // against channel 0 is the ellipse x^2 - 2 x y cos(pi/4) + y^2 = (0.25 sin(pi/4))^2. The picture: 100 x 100 pixels
    // over -0.5 .. 0.5 FS on both axes (100 pixels per FS), infinite length; no scope, so that only it is published.
    TestSourceConfig cfg;
    std::memset(static_cast<void*>(&cfg), 0, sizeof(cfg));
    cfg.sample_rate = 48000;
    cfg.channels = 2;
    cfg.packet_frames = 480;
    cfg.tones[0] = {1000.0, 0.25};
    cfg.n_tones = 1;
    cfg.noise_rms = 1e-4;
    cfg.seed = 3;
    cfg.total_frames = 48000;
    TestStream t;
    test_stream(&t, 1 << 17, 2, 480, 1024);
    Ingest in;
    ingest_init(&in, &t.v.ring, &t.v.blocks, nullptr, FMT_F32, 2, 48000, 480, 48000);
    test_source_run(&cfg, &in, nullptr);

    ResultSlotRequest req[kLiveSlots];
    live_slot_requests(0, 2, 1000, 8192, req);
    const uint64_t bytes = results_layout_bytes(req, kLiveSlots);
    Block mem = block_alloc(bytes);
    results_init(mem.p, bytes, req, kLiveSlots, 1234);
    Live L;
    check("live processor set up", live_init(&L, &t.v, mem.p, 0, 1, 48000, 8192), 1, 0);
    check("X-Y slot found", live_xy_persist_init(&L, kXyPersistSlot), 1, 0);
    reader_start_at(&L.reader, 0);
    PersistConfig pc;
    std::memset(&pc, 0, sizeof(pc));
    pc.width = 100;
    pc.height = 100;
    pc.flags = PERSIST_ON | PERSIST_XY;
    pc.length = 0.0;
    pc.x_channel = 0;
    pc.y_channel = 1;
    pc.x_min = -0.5f;
    pc.x_max = 0.5f;
    pc.y_min[0] = -0.5f;
    pc.y_max[0] = 0.5f;
    check("X-Y picture set", live_set_xy_persist(&L, &pc, 10.0, 7.0), 1, 0);
    check("one poll publishes the X-Y picture", live_poll(&L), 1, 0);

    std::vector<float> vals(100 * 100 / 4);
    ResultBuffer hdr;
    const uint64_t num = results_read(mem.p, kXyPersistSlot, &hdr, vals.data(), vals.size());
    PersistResultInfo info;
    std::memcpy(&info, reinterpret_cast<const uint8_t*>(&hdr) + 152, sizeof(info));
    check("X-Y picture: result number", static_cast<double>(num), 1, 0);
    check("X-Y picture: kind", hdr.kind, RES_XY_PERSIST, 0);
    check("X-Y picture: one picture", hdr.channels, 1, 0);
    check("X-Y picture: 32-bit units (100 x 100 / 4)", hdr.points, 2500, 0);
    check("X-Y picture: frames counted, the whole second", static_cast<double>(info.records), 48000, 0);
    check("X-Y picture: frames held, with an infinite length every frame counted",
          static_cast<double>(info.frames_held), 48000, 0);
    check("X-Y picture: the stream's rate taken for the frames of the last length (frames a second)", L.xy.cfg.rate,
          48000, 0);
    check("X-Y picture: the client's tag", info.tag, 7.0, 0.0);
    check("X-Y picture: flags on, per sample, seconds and X-Y",
          info.flags, PERSIST_ON | PERSIST_PER_SAMPLE | PERSIST_SECONDS | PERSIST_XY, 0);
    check("X-Y picture: x0, the left of X's range (FS)", hdr.x0, -0.5, 1e-7);
    check("X-Y picture: dx, one column (FS)", hdr.dx, 0.01, 1e-9);
    double total = 0.0;
    for (uint32_t i = 0; i < 100 * 100; ++i) total += L.xy.hits[i];
    check("X-Y picture: the hits add up to the second's 47 999 intervals, joined across the pieces", total, 47999.0,
          1e-6);
    // Every lit byte lies on the ellipse: its centre within half a diagonal of it, and a little for the noise
    // (1e-4 FS rms, 0.01 pixels).
    std::vector<double> ex(4096), ey(4096);
    for (int k = 0; k < 4096; ++k) {
        const double th = 2.0 * 3.141592653589793 * k / 4096.0;
        ex[k] = 0.25 * std::sin(th) * 100.0;
        ey[k] = 0.25 * std::sin(th + 3.141592653589793 / 4.0) * 100.0;
    }
    const uint8_t* px = reinterpret_cast<const uint8_t*>(vals.data());
    double worst = 0.0;
    for (uint32_t r = 0; r < 100; ++r)
        for (uint32_t c = 0; c < 100; ++c)
            if (px[r * 100 + c] != 0) {
                const double x = c + 0.5 - 50.0, y = 50.0 - (r + 0.5);
                double d = 1e9;
                for (int k = 0; k < 4096; ++k) d = std::min(d, std::hypot(x - ex[k], y - ey[k]));
                worst = std::max(worst, d);
            }
    check("X-Y picture: each lit pixel's centre from the ellipse (pixels)", worst, 0.0, 0.75);
    check("X-Y picture: the centre dark (byte)", px[50 * 100 + 50], 0, 0);
    pc.flags = 0;
    check("X-Y picture off", live_set_xy_persist(&L, &pc, 10.0, 8.0), 1, 0);
    check("X-Y picture off: buffer freed", L.xy.hits == nullptr ? 1 : 0, 1, 0);
    live_free(&L);
    ingest_free(&in);
    block_free(&mem);
    block_free(&t.mem);
}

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
    check("state record (bytes)", sizeof(StateRecord), 5840, 0);  // layout version 7 (interfaces.md, Section 28.1)
    check("ring counts start on 64-byte lines", offsetof(StreamHeader, ring) % 64, 0, 0);
    check("block count on its own 64-byte line", offsetof(StreamHeader, block_count) % 64, 0, 0);
}

// The generator trigger's new reference written into the running scope (race_audit.md, RACE-2): Stop and Single's held
// trace stay, the detector takes the new grid.
static void check_generator_follow() {
    std::printf("RACE-2: the generator trigger's new grid keeps the scope's Stop and Single\n");
    TestStream t;
    test_stream(&t, 1 << 17, 2, 480, 1024);
    ResultSlotRequest req[kLiveSlots];
    live_slot_requests(0, 2, 1000, 8192, req);
    const uint64_t bytes = results_layout_bytes(req, kLiveSlots);
    Block mem = block_alloc(bytes);
    results_init(mem.p, bytes, req, kLiveSlots, 1234);
    Live L;
    check("RACE-2: live processor set up", live_init(&L, &t.v, mem.p, 0, 1, 48000, 8192), 1, 0);
    LiveScopeSettings ss;
    std::memset(&ss, 0, sizeof(ss));
    ss.scope.trigger.type = TRIG_GENERATOR;
    ss.scope.trigger.ref_step = 0x0555555555555555ull;  // 1 kHz at 48 kHz (2^64 / 48)
    ss.scope.mode = TRIG_SINGLE;
    ss.scope.span = 480;
    ss.scope.pre_frames = 120;
    ss.scope.auto_timeout = 4800;
    ss.max_points = 1000;
    check("RACE-2: a Single scope on the generator trigger set", live_set_scope(&L, &ss), 1, 0);
    L.scope.stopped = true;  // Single has taken its trace
    TriggerConfig moved = ss.scope.trigger;
    moved.ref_step = 0x02AAAAAAAAAAAAAAull;  // 500 Hz
    moved.ref_index0 = 4800;
    moved.ref_phase0 = 123;
    moved.ref_delta = 37.5;
    live_scope_follow_generator(&L, &moved);
    check("RACE-2: Single's held trace stays (stopped)", L.scope.stopped ? 1 : 0, 1, 0);
    check("RACE-2: the scope stays on", L.scope_on ? 1 : 0, 1, 0);
    check("RACE-2: the detector, the scope's settings and the kept settings take the new grid",
          L.scope.det.cfg.ref_step == moved.ref_step && L.scope.cfg.trigger.ref_index0 == 4800 &&
                  L.scope_set.scope.trigger.ref_delta == 37.5 && L.scope.det.cfg.ref_phase0 == 123
              ? 1
              : 0,
          1, 0);
    live_scope_off(&L);
    live_scope_follow_generator(&L, &ss.scope.trigger);
    check("RACE-2: a stopped scope stays stopped", L.scope_on ? 1 : 0, 0, 0);
    live_free(&L);
    block_free(&mem);
    block_free(&t.mem);
}

int main() {
    std::printf("checks of the engine core\n");
    check_layout();
    check_ring_single_thread();
    check_ingest();
    check_zero_runs();
    check_block_times();
    check_lossy_reader();
    check_events();
    check_seqlock();
    check_fft();
    check_welch();
    check_end_to_end();
    check_gap_at_poll_end();
    check_jitter_and_repeats();
    check_time_rule();
    check_time_stamps();
    check_generator();
    check_output_loopback();
    check_output_counter_reset();
    check_live();
    check_complete_average_published();
    check_lost_frames_reported();
    check_latest_frame_skip();
    check_clip_scan();
    check_live_persist();
    check_generator_follow();
    check_live_xy_persist();
    check_oscillator();
    check_sysfx_journal();
    std::printf("%s\n", g_failures ? "SOME CHECKS FAILED" : "all checks passed");
    return g_failures ? 1 : 0;
}
