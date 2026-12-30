// Plain check runner for the command path (notes/framework/interfaces.md, Sections 4 to 6): the command ring with
// several clients, abandoned records, the client table, tone changes applied by the render thread, and the harmonic
// commands 97 and 82 (Section 26). Each check prints its value, reference, error and tolerance; the program returns 1
// if any check fails.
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

#include "command_ring.h"
#include "engine_dir.h"
#include "gen_commands.h"
#include "generator.h"
#include "harmonics_command.h"
#include "live.h"
#include "meters.h"
#include "nco.h"
#include "playback.h"
#include "results_layout.h"
#include "shm_layout.h"

static int g_failures = 0;
static int g_checks = 0;
static const double kPiD = 3.14159265358979323846;

static void check(const char* name, double value, double reference, double tolerance) {
    double error = std::fabs(value - reference);
    bool ok = error <= tolerance;
    ++g_checks;
    if (!ok) ++g_failures;
    std::printf("  %s %s: value %.9g, reference %.9g, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL", name, value,
                reference, error, tolerance);
}

static uint64_t now_ms() {
    return static_cast<uint64_t>(
        std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now().time_since_epoch())
            .count());
}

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

static void check_layout() {
    std::printf("layout\n");
    check("command record (bytes)", sizeof(CommandRecord), 320, 0);
    check("  the reply at offset 224, 64 bytes (offset + 1000 x bytes)",
          offsetof(CommandRecord, reply) + 1000.0 * sizeof(CommandRecord::reply), 224 + 64000, 0);
    check("client slot (bytes)", sizeof(ClientSlot), 64, 0);
    check("reserved count at offset 64", offsetof(CommandHeader, reserved_count), 64, 0);
    check("done count at offset 128", offsetof(CommandHeader, done_count), 128, 0);
    check("directory entry (bytes)", sizeof(EngineDirectory), 224, 0);
    check("directory: control mapping name at offset 32", offsetof(EngineDirectory, control_mapping), 32, 0);
}

// Two clients send commands at once; the engine thread executes them in order and doubles an integer argument.
static void check_ring() {
    std::printf("command ring, two clients and the engine\n");
    Block mem = block_alloc(command_total_bytes());
    CommandViews v;
    command_init(mem.p, mem.bytes, &v);
    const int per_client = 3000;
    std::atomic<int> stop{0};
    std::atomic<uint64_t> executed{0}, out_of_order{0};
    std::thread engine([&] {
        uint64_t since = 0, last = 0;
        bool first = true;
        while (stop.load() == 0) {
            uint64_t number = 0;
            while (CommandRecord* r = command_next(&v, now_ms(), 1000, &since, &number)) {
                if (!first && number != last + 1) out_of_order.fetch_add(1);
                first = false;
                last = number;
                r->results[0] = 2.0 * static_cast<double>(r->iargs[0]);
                std::snprintf(r->reply, sizeof(r->reply), "ok");
                command_finish(&v, r, number, CS_DONE);
                executed.fetch_add(1);
            }
            std::this_thread::yield();
        }
    });
    std::atomic<int> wrong{0}, timeouts{0}, lost{0};
    auto client = [&](int id) {
        int slot = command_claim_client(&v, 1000 + id, id ? "client b" : "client a");
        for (int k = 0; k < per_client; ++k) {
            CommandRecord proto = {};
            proto.code = CMD_PING;
            proto.iargs[0] = id * 100000 + k;
            uint64_t number;
            while (!command_submit(&v, static_cast<uint32_t>(slot), &proto, &number)) std::this_thread::yield();
            CommandRecord out = {};
            uint64_t t0 = now_ms();
            uint32_t st;
            while ((st = command_poll(&v, number, &out)) == CS_PENDING) {
                if (now_ms() - t0 > 2000) {
                    timeouts.fetch_add(1);
                    break;
                }
                std::this_thread::yield();
            }
            if (st == CS_LOST) {  // ran; its record taken by the other client's 256th command after it (RACE-12)
                lost.fetch_add(1);
                continue;
            }
            if (st != CS_DONE || out.results[0] != 2.0 * proto.iargs[0]) wrong.fetch_add(1);
        }
        command_release_client(&v, slot);
    };
    std::thread a(client, 0), b(client, 1);
    a.join();
    b.join();
    stop.store(1);
    engine.join();
    check("commands executed", static_cast<double>(executed.load()), 2.0 * per_client, 0);
    check("commands with a wrong or missing result", wrong.load(), 0, 0);
    check("commands that timed out", timeouts.load(), 0, 0);
    // a client held up while the other runs 256 commands loses its result, which the poll says at once (RACE-12);
    // counted, not a fault, as it depends on how busy the machine is
    std::printf("  info results lost to a later command (RACE-12): %d\n", lost.load());
    check("records executed out of order", static_cast<double>(out_of_order.load()), 0, 0);
    check("done count equals reserved count", static_cast<double>(v.hdr->done_count.load()),
          static_cast<double>(v.hdr->reserved_count.load()), 0);
    block_free(&mem);
}

// A client reserves a record and never writes it: the engine marks it abandoned and goes on with the next one.
static void check_abandoned() {
    std::printf("an abandoned record\n");
    Block mem = block_alloc(command_total_bytes());
    CommandViews v;
    command_init(mem.p, mem.bytes, &v);
    v.hdr->reserved_count.fetch_add(1);  // reserved, never written
    CommandRecord proto = {};
    proto.code = CMD_PING;
    uint64_t number;
    command_submit(&v, 0, &proto, &number);
    uint64_t since = 0, n = 0, t0 = now_ms();
    CommandRecord* r = nullptr;
    while (!r && now_ms() - t0 < 1000) {
        r = command_next(&v, now_ms(), 50, &since, &n);
        std::this_thread::sleep_for(std::chrono::milliseconds(5));
    }
    check("the record after the abandoned one is executed", r != nullptr && n == 1, 1, 0);
    check("the abandoned record is marked", v.recs[0].status.load() == CS_ABANDONED, 1, 0);
    if (r) command_finish(&v, r, n, CS_DONE);
    block_free(&mem);
}

// A finished command's record taken by the 256th command after it before its result was read (race_audit.md,
// RACE-12): the poll answers "lost" at once, also while the later command is still writing the record.
static void check_lost_result() {
    std::printf("RACE-12: a result whose record a later command has taken\n");
    Block mem = block_alloc(command_total_bytes());
    CommandViews v;
    command_init(mem.p, mem.bytes, &v);
    const uint64_t cap = v.hdr->record_capacity;
    uint64_t since = 0;
    auto run_one = [&](int64_t arg, uint64_t* number) {  // send one command and execute it, as the engine does
        CommandRecord proto = {};
        proto.code = CMD_PING;
        proto.iargs[0] = arg;
        if (!command_submit(&v, 0, &proto, number)) return false;
        uint64_t n = 0;
        CommandRecord* r = command_next(&v, now_ms(), 1000, &since, &n);
        if (r == nullptr || n != *number) return false;
        r->results[0] = static_cast<double>(r->iargs[0]);
        command_finish(&v, r, n, CS_DONE);
        return true;
    };
    uint64_t first = 0, number = 0;
    bool ok = run_one(7, &first);
    CommandRecord out = {};
    check("RACE-12: a finished command, read in time: done", command_poll(&v, first, &out), CS_DONE, 0);
    check("RACE-12: ... with its result", out.results[0], 7, 0);
    for (uint64_t k = 1; ok && k < cap; ++k) ok = run_one(static_cast<int64_t>(k), &number);
    check("RACE-12: 255 more commands leave its record alone: still done", command_poll(&v, first, &out), CS_DONE,
          0);
    ok = ok && run_one(1000, &number);
    check("RACE-12: the 256th after it ran in its record (1 = yes)", ok && (number & (cap - 1)) == (first & (cap - 1)),
          1, 0);
    check("RACE-12: its result is then lost, said at once", command_poll(&v, first, &out), CS_LOST, 0);
    check("RACE-12: the newest command's own result is read", command_poll(&v, number, &out) == CS_DONE &&
          out.results[0] == 1000.0, 1, 0);
    v.recs[number & (cap - 1)].seq.store(0);  // a later reservation of that record, not yet written
    check("RACE-12: a record being taken by a later command: lost, not pending", command_poll(&v, number, &out),
          CS_LOST, 0);
    block_free(&mem);
}

static void check_clients() {
    std::printf("client table\n");
    Block mem = block_alloc(command_total_bytes());
    CommandViews v;
    command_init(mem.p, mem.bytes, &v);
    int claimed = 0;
    for (uint32_t i = 0; i < kClientSlots; ++i) claimed += command_claim_client(&v, 1, "c") >= 0;
    check("all client slots can be claimed", claimed, kClientSlots, 0);
    check("one more claim is refused", command_claim_client(&v, 1, "c"), -1, 0);
    command_release_client(&v, 5);
    check("a released slot is claimed again", command_claim_client(&v, 1, "c"), 5, 0);
    block_free(&mem);
}

// Render in blocks of 480 frames, applying the queue at each block's first index, as output_render does.
static void render_blocks(GenCommandQueue* q, Generator* g, uint64_t* n, uint32_t blocks, std::vector<float>* out) {
    std::vector<float> buf(480);
    for (uint32_t b = 0; b < blocks; ++b) {
        gen_commands_apply(q, g, *n);
        gen_render(g, *n, 480, buf.data());
        out->insert(out->end(), buf.begin(), buf.end());
        *n += 480;
    }
}

static double largest_step(const std::vector<float>& x, size_t from, size_t to) {
    double m = 0;
    for (size_t i = from + 1; i < to; ++i) m = std::fmax(m, std::fabs(double{x[i]} - x[i - 1]));
    return m;
}

static double peak(const std::vector<float>& x, size_t from, size_t to) {
    double m = 0;
    for (size_t i = from; i < to; ++i) m = std::fmax(m, std::fabs(double{x[i]}));
    return m;
}

static int crossings(const std::vector<float>& x, size_t from, size_t to) {
    int c = 0;
    for (size_t i = from + 1; i < to; ++i) c += (x[i - 1] < 0) != (x[i] < 0);
    return c;
}

static void check_tones() {
    std::printf("tone changes applied by the render thread\n");
    const uint32_t fs = 48000;
    Generator g;
    gen_init(&g, 1, fs);
    GenCommandQueue q;
    gen_commands_init(&q, 480);  // 10 ms ramps
    uint64_t n = 0;
    std::vector<float> x;
    GenCommand c = {GC_TONE_SET, 0, 1, 0, 1000.0, 0.5};
    gen_commands_post(&q, &c);
    render_blocks(&q, &g, &n, 20, &x);  // 0.2 s
    check("peak after the ramp-in", peak(x, 4800, 9600), 0.5, 1e-3);
    check("zero crossings at 1 kHz in 0.1 s", crossings(x, 4800, 9600), 200, 2);
    c.freq_hz = 1500.0;  // a retune by command: cross-faded into the tone at its phase from the origin (Section 8.6)
    gen_commands_post(&q, &c);
    render_blocks(&q, &g, &n, 20, &x);
    double bound = 2 * kPiD * 1500.0 * 0.5 / fs * 1.05;
    check("largest step across the retune, against 2 pi f A / fs", largest_step(x, 9000, 10600), 0, bound);
    check("zero crossings at 1.5 kHz in 0.1 s", crossings(x, 14400, 19200), 300, 2);
    c.amplitude = 0.25;  // cross-faded level change
    gen_commands_post(&q, &c);
    render_blocks(&q, &g, &n, 20, &x);
    check("largest step across the level change", largest_step(x, 18800, 20800), 0, bound);
    check("peak after the level change", peak(x, 24000, 28800), 0.25, 1e-3);
    check("generator sources during the cross-fade or after it", g.n_sources <= 2, 1, 0);
    GenCommand off = {GC_TONE_OFF, 0, 0, 0, 0.0, 0.0};
    gen_commands_post(&q, &off);
    render_blocks(&q, &g, &n, 20, &x);
    check("largest step across the switch-off", largest_step(x, 28400, 30000), 0, bound);
    check("silence after the ramp-out", peak(x, 33600, 38400), 0, 0);
    check("finished tone sources removed", static_cast<double>(g.n_sources), 0, 0);
    gen_free(&g);
}

static double rms(const std::vector<float>& x, size_t from, size_t to) {
    double s = 0;
    for (size_t i = from; i < to; ++i) s += double{x[i]} * x[i];
    return std::sqrt(s / static_cast<double>(to - from));
}

// Build a source on the staging generator and post it as source number k.
static bool post_source(GenCommandQueue* q, Generator* staging, uint32_t k, const SourceRequest& r, double* info) {
    Source s;
    const char* why = "";
    double inf = 0;
    if (!gen_commands_build(staging, &r, q->ramp_frames, &s, &inf, &why)) return false;
    if (info) *info = inf;
    GenCommand c = {};
    c.kind = GC_SOURCE_SET;
    c.tone = k;
    c.source = s;
    if (!gen_commands_post(q, &c)) {
        gen_source_release(&s);
        return false;
    }
    return true;
}

static void check_sources() {
    std::printf("sources started, replaced, gated and stopped by the render thread\n");
    const uint32_t fs = 48000;
    Generator g, staging;
    gen_init(&g, 1, fs);
    gen_init(&staging, 1, fs);
    GenCommandQueue q;
    gen_commands_init(&q, 480);  // 10 ms ramps
    uint64_t n = 0;
    std::vector<float> x;
    uint32_t freed = 0;

    // A square wave on source 0: starts with a ramp, plays at its frequency.
    SourceRequest w = {};
    w.kind = SRK_WAVE;
    w.sub = WAVE_SQUARE;
    w.channel_mask = 1;
    w.freq = 1000.0;
    w.amplitude = 0.25;
    w.duty = 0.5;
    check("square wave built and posted (1 = yes)", post_source(&q, &staging, 0, w, nullptr), 1, 0);
    render_blocks(&q, &g, &n, 20, &x);  // 0.2 s
    check("square: zero crossings at 1 kHz in 0.1 s", crossings(x, 4800, 9600), 200, 2);
    check("square: rms after the ramp-in (A for a square)", rms(x, 4800, 9600), 0.25, 0.25 * 0.02);
    check("square: first frame of the ramp-in is silent", std::fabs(double{x[0]}), 0, 1e-6);
    check("source 0 reported playing (bit 0)", q.slot_playing.load() & 1, 1, 0);

    // Replaced by a multitone (a table built by the command thread): the two cross-fade, then the square is removed.
    SourceRequest m = {};
    m.kind = SRK_MULTITONE;
    m.sub = PHASES_SCHROEDER;
    m.channel_mask = 1;
    m.period = 4096;
    m.n_tones = 2;
    m.seed = 1;
    m.tone_freq[0] = 1000.0;
    m.tone_freq[1] = 3000.0;
    m.tone_amp[0] = m.tone_amp[1] = 0.1;
    double crest = 0;
    check("multitone built and posted (1 = yes)", post_source(&q, &staging, 0, m, &crest), 1, 0);
    check("multitone crest factor reported (> 1)", crest > 1.0, 1, 0);
    render_blocks(&q, &g, &n, 1, &x);
    check("sources during the cross-fade (square ramping out, multitone ramping in)", g.n_sources, 2, 0);
    render_blocks(&q, &g, &n, 19, &x);
    check("sources after the cross-fade (the square removed)", g.n_sources, 1, 0);
    // Two tones of amplitude 0.1: rms sqrt(2 * 0.1^2 / 2) = 0.1.
    check("multitone rms (two tones of 0.1)", rms(x, 14400, 19200), 0.1, 0.002);

    // Stopped: ramps out, is removed, and its table comes back to the command thread, which frees it.
    GenCommand off = {};
    off.kind = GC_SOURCE_OFF;
    off.tone = 0;
    gen_commands_post(&q, &off);
    render_blocks(&q, &g, &n, 20, &x);
    check("silence after the multitone's ramp-out", peak(x, 24000, 28800), 0, 0);
    check("sources after the stop", g.n_sources, 0, 0);
    freed += gen_commands_reclaim(&q);
    check("blocks of memory handed back and freed (the multitone's table)", freed, 1, 0);
    check("source 0 no longer playing", q.slot_playing.load() & 1, 0, 0);

    // White noise on source 1, gated: 50 ms on in every 100 ms.
    SourceRequest wn = {};
    wn.kind = SRK_WHITE_NOISE;
    wn.sub = 1;  // Gaussian
    wn.channel_mask = 1;
    wn.amplitude = 0.1;
    wn.seed = 7;
    post_source(&q, &staging, 1, wn, nullptr);
    GenCommand burst = {};
    burst.kind = GC_SOURCE_BURST;
    burst.tone = 1;
    burst.burst_period = 4800;
    burst.burst_on = 2400;
    gen_commands_post(&q, &burst);
    const size_t at = x.size();
    render_blocks(&q, &g, &n, 40, &x);  // 0.4 s
    // The gate starts at the source's first frame; the second period lies at at + 4800 .. at + 9600.
    check("burst: rms in the middle of an on time (0.1)", rms(x, at + 4800 + 600, at + 4800 + 1800), 0.1, 0.02);
    check("burst: silent in the middle of an off time", peak(x, at + 4800 + 3000, at + 4800 + 4200), 0, 0);
    gen_commands_post(&q, &(off = {GC_SOURCE_OFF, 1}));
    render_blocks(&q, &g, &n, 20, &x);

    // A sweep played once ends by itself: its source number is freed and the source removed.
    SourceRequest sw = {};
    sw.kind = SRK_SWEEP;
    sw.sub = SWEEP_EXPONENTIAL;
    sw.channel_mask = 1;
    sw.freq = 100.0;
    sw.freq2 = 10000.0;
    sw.length_s = 0.05;
    sw.fade_s = 0.005;
    sw.amplitude = 0.2;
    double len = 0;
    post_source(&q, &staging, 2, sw, &len);
    check("sweep length reported (s)", len, 0.05, 1e-3);
    render_blocks(&q, &g, &n, 2, &x);
    check("sweep playing (bit 2)", (q.slot_playing.load() >> 2) & 1, 1, 0);
    render_blocks(&q, &g, &n, 10, &x);
    check("sweep once: source number freed after its end", (q.slot_playing.load() >> 2) & 1, 0, 0);
    check("sweep once: source removed", g.n_sources, 0, 0);

    // A repeated sweep stopped in the middle finishes the sweep it is in, with its fade, and then stays silent.
    sw.period_s = 0.05;
    post_source(&q, &staging, 2, sw, nullptr);
    const size_t s0 = x.size();
    render_blocks(&q, &g, &n, 7, &x);  // into the second sweep (at 70 ms of 50 ms sweeps)
    gen_commands_post(&q, &(off = {GC_SOURCE_OFF, 2}));
    render_blocks(&q, &g, &n, 10, &x);
    const double bound = 2 * kPiD * 10000.0 * 0.2 / fs * 1.1;
    check("repeated sweep stopped: no step larger than the sweep's own", largest_step(x, s0 + 3000, s0 + 6000), 0,
          bound);
    check("repeated sweep stopped: silent after the sweep in progress", peak(x, s0 + 4900, s0 + 8000), 0, 0);

    // The tone reference that the generator trigger reads.
    GenCommand tone = {GC_TONE_SET, 0, 1, 0, 1000.0, 0.5};
    gen_commands_post(&q, &tone);
    render_blocks(&q, &g, &n, 1, &x);
    uint64_t i0 = 0, p0 = 0, st = 0;
    check("tone reference published (1 = yes)", gen_commands_tone_reference(&q, 0, &i0, &p0, &st), 1, 0);
    check("tone reference: step of 1 kHz", static_cast<double>(st), static_cast<double>(nco_step(1000.0, fs)), 0);
    check("tone reference: phase at index0 equals the tone's", static_cast<double>(p0 - gen_tone_phase(&g, q.source[0], i0)),
          0, 0);
    tone.freq_hz = 1250.0;
    gen_commands_post(&q, &tone);
    render_blocks(&q, &g, &n, 1, &x);
    gen_commands_tone_reference(&q, 0, &i0, &p0, &st);
    check("tone reference after a retune: step of 1.25 kHz", static_cast<double>(st),
          static_cast<double>(nco_step(1250.0, fs)), 0);
    const uint64_t later = i0 + 1000;
    check("tone reference after a retune: phase 1000 frames on equals the tone's",
          static_cast<double>(p0 + 1000 * st - gen_tone_phase(&g, q.source[0], later)), 0, 0);
    gen_commands_post(&q, &(tone = {GC_TONE_OFF, 0}));
    render_blocks(&q, &g, &n, 1, &x);
    check("tone reference after the switch-off (0 = not playing)", gen_commands_tone_reference(&q, 0, &i0, &p0, &st),
          0, 0);

    // The source slots' phase references, which the preview's phase trigger reads (interfaces.md, Section 8.9): a
    // waveform source keeps a phase, a table (the multitone) does not, an empty slot has none.
    SourceRequest sq = w;  // the square wave of 1 kHz above
    check("square on source 5 posted (1 = yes)", post_source(&q, &staging, 5, sq, nullptr), 1, 0);
    render_blocks(&q, &g, &n, 1, &x);
    check("source reference published for a waveform (1 = yes)", gen_commands_source_reference(&q, 5, &i0, &p0, &st), 1,
          0);
    check("source reference: step of 1 kHz", static_cast<double>(st), static_cast<double>(nco_step(1000.0, fs)), 0);
    check("source reference: phase at index0 equals the source's",
          static_cast<double>(p0 - gen_tone_phase(&g, q.slot_source[5], i0)), 0, 0);
    check("source reference: phase 2400 frames on equals the source's",
          static_cast<double>(p0 + 2400 * st - gen_tone_phase(&g, q.slot_source[5], i0 + 2400)), 0, 0);
    SourceRequest mt = {};
    mt.kind = SRK_MULTITONE;
    mt.sub = PHASES_SCHROEDER;
    mt.channel_mask = 1;
    mt.period = 4096;
    mt.n_tones = 2;
    mt.seed = 1;
    mt.tone_freq[0] = 1000.0;
    mt.tone_freq[1] = 3000.0;
    mt.tone_amp[0] = mt.tone_amp[1] = 0.1;
    if (post_source(&q, &staging, 6, mt, nullptr)) {
        render_blocks(&q, &g, &n, 1, &x);
        check("no source reference for a table (0 = none)", gen_commands_source_reference(&q, 6, &i0, &p0, &st), 0, 0);
    } else {
        check("the multitone for the reference check was built (1 = yes)", 0, 1, 0);
    }
    check("no source reference for an empty slot (0 = none)", gen_commands_source_reference(&q, 7, &i0, &p0, &st), 0, 0);
    check("no source reference past the slots (0 = none)", gen_commands_source_reference(&q, 8, &i0, &p0, &st), 0, 0);
    GenCommand soff = {GC_SOURCE_OFF, 5};
    gen_commands_post(&q, &soff);
    gen_commands_post(&q, &(soff = {GC_SOURCE_OFF, 6}));
    render_blocks(&q, &g, &n, 1, &x);
    check("source reference after the switch-off (0 = not playing)", gen_commands_source_reference(&q, 5, &i0, &p0, &st),
          0, 0);

    // Requests the build refuses.
    SourceRequest bad = w;
    bad.freq = 30000.0;  // above fs / 2
    Source s;
    double info;
    const char* why;
    check("wave above half the sample rate refused (0 = refused)", gen_commands_build(&staging, &bad, 480, &s, &info, &why),
          0, 0);
    bad = m;
    bad.n_tones = 0;
    check("multitone without tones refused", gen_commands_build(&staging, &bad, 480, &s, &info, &why), 0, 0);
    bad = {};
    bad.kind = SRK_MLS;
    bad.order = 21;
    bad.amplitude = 0.1;
    check("maximum-length sequence of order 21 refused", gen_commands_build(&staging, &bad, 480, &s, &info, &why), 0, 0);
    // a duty of 0 or 1 refused with its own reason (framework_plan.md, Section 126.7), once "no room for another source"
    for (double duty : {0.0, 1.0}) {
        bad = w;
        bad.duty = duty;
        why = "";
        const bool built = gen_commands_build(&staging, &bad, 480, &s, &info, &why);
        char name[96];
        std::snprintf(name, sizeof(name), "wave of duty %g refused, saying why (1 = refused with that reason)", duty);
        check(name, !built && std::strcmp(why, "duty not between 0 and 100 %") == 0 ? 1 : 0, 1, 0);
    }
    render_blocks(&q, &g, &n, 20, &x);
    gen_commands_reclaim(&q);
    gen_commands_free(&q);
    gen_free(&g);
    gen_free(&staging);
}

// A start taken before a Stop that the render thread applies while the start is built or queued (race_audit.md,
// RACE-3): the render thread drops it, whatever the timing; a start taken after the Stop plays.
static void check_stop_wins() {
    std::printf("RACE-3: starts taken before a Stop are dropped once the Stop has been applied\n");
    const uint32_t fs = 48000;
    Generator g, staging;
    gen_init(&g, 1, fs);
    gen_init(&staging, 1, fs);
    GenCommandQueue* q = new GenCommandQueue;
    gen_commands_init(q, 480);
    uint64_t n = 0;
    std::vector<float> x;
    SourceRequest w = {};
    w.kind = SRK_WAVE;
    w.sub = WAVE_SQUARE;
    w.channel_mask = 1;
    w.freq = 1000.0;
    w.amplitude = 0.25;
    w.duty = 0.5;
    gen_commands_accept(q);          // the command thread takes the starts: no stop applied yet
    gen_commands_stop(q, &g, n, 1);  // the render thread applies Stop 1 while they are built
    check("RACE-3: a source start built and posted (1 = yes)", post_source(q, &staging, 0, w, nullptr), 1, 0);
    GenCommand t = {};
    t.kind = GC_TONE_SET;
    t.tone = 0;
    t.channel_mask = 1;
    t.freq_hz = 1000.0;
    t.amplitude = 0.25;
    check("RACE-3: a tone start posted (1 = yes)", gen_commands_post(q, &t), 1, 0);
    Source fra_src;
    double info = 0.0;
    const char* why = "";
    GenCommand f = {};
    f.kind = GC_FRA_SET;
    f.tone = kFraSourceSlot;
    f.ticket = 7;
    check("RACE-3: an FRA start built and posted (1 = yes)",
          gen_commands_build(&staging, &w, 480, &fra_src, &info, &why) && (f.source = fra_src, gen_commands_post(q, &f)),
          1, 0);
    render_blocks(q, &g, &n, 4, &x);
    check("RACE-3: nothing plays after the Stop (generator sources)", g.n_sources, 0, 0);
    check("RACE-3: source 0 is not reported playing", q->slot_playing.load() & 1u, 0, 0);
    check("RACE-3: the output is silent (peak)", peak(x, 0, x.size()), 0.0, 0.0);
    check("RACE-3: the FRA hears its start refused (ticket 7, no start index)",
          q->fra_ticket.load() == 7 && q->fra_start.load() == UINT64_MAX ? 1 : 0, 1, 0);
    check("RACE-3: three starts dropped by the Stop", static_cast<double>(q->dropped_by_stop.load()), 3, 0);
    gen_commands_reclaim(q);
    gen_commands_accept(q);  // a start taken after the Stop
    check("RACE-3: a source start taken after the Stop posted (1 = yes)", post_source(q, &staging, 0, w, nullptr), 1, 0);
    render_blocks(q, &g, &n, 4, &x);
    check("RACE-3: ... plays (source 0 reported playing)", q->slot_playing.load() & 1u, 1, 0);
    check("RACE-3: ... and is not counted as dropped", static_cast<double>(q->dropped_by_stop.load()), 3, 0);
    render_blocks(q, &g, &n, 1, &x);
    gen_commands_reclaim(q);
    gen_commands_free(q);
    delete q;
    gen_free(&g);
    gen_free(&staging);
}

// Code 43 right after a start or a stop (race_audit.md, RACE-4): the starts and stops the command thread has posted but
// the render thread has not yet applied count as done, so a client does not see a source it just started as ended.
static void check_posted_playing() {
    std::printf("RACE-4: the sources reported playing count the starts and stops posted but not yet applied\n");
    const uint32_t fs = 48000;
    Generator g, staging;
    gen_init(&g, 1, fs);
    gen_init(&staging, 1, fs);
    GenCommandQueue* q = new GenCommandQueue;
    gen_commands_init(q, 480);
    uint64_t n = 0;
    std::vector<float> x;
    SourceRequest w = {};
    w.kind = SRK_WAVE;
    w.sub = WAVE_SQUARE;
    w.channel_mask = 1;
    w.freq = 1000.0;
    w.amplitude = 0.25;
    w.duty = 0.5;
    gen_commands_accept(q);
    check("RACE-4: source 2 started (1 = yes)", post_source(q, &staging, 2, w, nullptr), 1, 0);
    check("RACE-4: before the render thread's block, the render thread's own bits lack it", q->slot_playing.load(), 0, 0);
    check("RACE-4: ... and code 43's bits have it (bit 2)", gen_commands_playing(q), 4, 0);
    render_blocks(q, &g, &n, 2, &x);
    check("RACE-4: after the block, both have it", q->slot_playing.load() * 10 + gen_commands_playing(q), 44, 0);
    GenCommand off = {};
    off.kind = GC_SOURCE_OFF;
    off.tone = 2;
    check("RACE-4: source 2 switched off (1 = yes)", gen_commands_post(q, &off), 1, 0);
    check("RACE-4: before the block, code 43's bits lack it while the render thread's still have it",
          q->slot_playing.load() * 10 + gen_commands_playing(q), 40, 0);
    render_blocks(q, &g, &n, 4, &x);
    check("RACE-4: after the ramp, neither has it", q->slot_playing.load() * 10 + gen_commands_playing(q), 0, 0);
    check("RACE-4: source 5 started again (1 = yes)", post_source(q, &staging, 5, w, nullptr), 1, 0);
    gen_commands_forget_posted(q);  // an urgent stop seen by the command thread
    check("RACE-4: after an urgent stop the posted start no longer counts", gen_commands_playing(q), 0, 0);
    render_blocks(q, &g, &n, 4, &x);
    gen_commands_stop(q, &g, n, 1);
    render_blocks(q, &g, &n, 1, &x);
    gen_commands_reclaim(q);
    gen_commands_free(q);
    delete q;
    gen_free(&g);
    gen_free(&staging);
}

// Code 43's tones (race_audit.md, RACE-5): from the tones' phase references, with the posted starts and stops counted.
static void check_posted_tones() {
    std::printf("RACE-5: the tones reported playing, with the tone starts and stops posted but not yet applied\n");
    const uint32_t fs = 48000;
    Generator g;
    gen_init(&g, 1, fs);
    GenCommandQueue* q = new GenCommandQueue;
    gen_commands_init(q, 480);
    uint64_t n = 0;
    std::vector<float> x;
    GenCommand t = {};
    t.kind = GC_TONE_SET;
    t.tone = 1;
    t.channel_mask = 1;
    t.freq_hz = 1000.0;
    t.amplitude = 0.25;
    check("RACE-5: tone 1 started (1 = yes)", gen_commands_post(q, &t), 1, 0);
    check("RACE-5: before the render thread's block, tone 1 is reported (bit 1)", gen_commands_tones_playing(q), 2, 0);
    render_blocks(q, &g, &n, 2, &x);
    check("RACE-5: after it, from its phase reference", gen_commands_tones_playing(q), 2, 0);
    GenCommand off = {};
    off.kind = GC_TONE_OFF;
    off.tone = 1;
    check("RACE-5: tone 1 switched off (1 = yes)", gen_commands_post(q, &off), 1, 0);
    check("RACE-5: before the block, no longer reported", gen_commands_tones_playing(q), 0, 0);
    render_blocks(q, &g, &n, 4, &x);
    check("RACE-5: after the block and the ramp, still not", gen_commands_tones_playing(q), 0, 0);
    gen_commands_reclaim(q);
    gen_commands_free(q);
    delete q;
    gen_free(&g);
}

// A source's ramp (code 40's args[5]): 0 takes the queue's ramp, so a DC source starts from silence; a negative value
// means none, so the DC value plays from its first frame (the page's ramp of 0 ms).
static void check_no_ramp() {
    std::printf("a source with no ramp, and one with the queue's ramp\n");
    const uint32_t fs = 48000;
    for (int none = 0; none < 2; ++none) {
        Generator g, staging;
        gen_init(&g, 1, fs);
        gen_init(&staging, 1, fs);
        GenCommandQueue q;
        gen_commands_init(&q, 480);  // 10 ms ramps
        uint64_t n = 0;
        std::vector<float> x;
        SourceRequest d = {};
        d.kind = SRK_DC;
        d.channel_mask = 1;
        d.amplitude = 0.3;
        d.fade_s = none ? -1.0 : 0.0;
        post_source(&q, &staging, 0, d, nullptr);
        render_blocks(&q, &g, &n, 2, &x);
        if (none) {
            check("ramp -1 (none): the first frame holds the DC value", x[0], 0.3, 1e-6);
            check("ramp -1 (none): and the 100th", x[99], 0.3, 1e-6);
        } else {
            check("ramp 0 (the queue's 10 ms): the first frame is silent", std::fabs(double{x[0]}), 0.0, 1e-6);
            check("ramp 0: the value is reached after the ramp, at frame 480", x[480], 0.3, 1e-6);
        }
        gen_free(&g);
        gen_free(&staging);
    }
}

// Phases counted from output frame 0 (interfaces.md, Section 8.6): two tones of one frequency started at different
// frames keep the difference of their phases; a stopped and restarted tone returns to it; a new phase or frequency by
// command lands on the phase from the origin; two copies of one multitone table started at different frames agree.
static void check_coherence() {
    std::printf("phases counted from output frame 0\n");
    const uint32_t fs = 48000;
    const double f = 1100.0;  // 43.6 frames a period: no start frame below falls on a whole number of periods
    Generator g, staging;
    gen_init(&g, 2, fs);
    gen_init(&staging, 2, fs);
    GenCommandQueue q;
    gen_commands_init(&q, 480);
    uint64_t n = 0;
    std::vector<float> buf(2 * 480);
    const auto render = [&](uint32_t blocks) {
        for (uint32_t b = 0; b < blocks; ++b) {
            gen_commands_apply(&q, &g, n);
            gen_render(&g, n, 480, buf.data());
            n += 480;
        }
    };
    const auto diff = [&](uint64_t at) {  // tone 1's phase minus tone 0's, as a fraction of a cycle
        const uint64_t d = gen_tone_phase(&g, q.source[1], at) - gen_tone_phase(&g, q.source[0], at);
        return static_cast<double>(d) / 18446744073709551616.0;
    };
    GenCommand a = {GC_TONE_SET, 0, 1, 0, f, 0.3, 0.0};
    gen_commands_post(&q, &a);
    render(7);  // tone 1 starts 3360 frames later, 77.0 cycles of 1100 Hz: not a whole number of 43.6-frame periods
    GenCommand b = {GC_TONE_SET, 1, 2, 0, f, 0.3, kPiD / 2};
    gen_commands_post(&q, &b);
    render(10);
    check("two tones of one frequency started 3360 frames apart: phase difference (cycles)", diff(n), 0.25, 1e-15);
    check("the same difference much later (cycles)", diff(n + 48000000), 0.25, 1e-15);
    const uint64_t step = gen_tone_phase(&g, q.source[0], 1) - gen_tone_phase(&g, q.source[0], 0);
    check("tone 0's phase at frame n is n steps from phase 0 at frame 0 (difference, 64-bit units)",
          static_cast<double>(gen_tone_phase(&g, q.source[0], n) - n * step), 0, 0);
    GenCommand off = {GC_TONE_OFF, 1, 0, 0, 0.0, 0.0};
    gen_commands_post(&q, &off);
    render(5);
    gen_commands_post(&q, &b);  // started again, 2400 frames after it stopped
    render(5);
    check("stopped and started again: the same difference (cycles)", diff(n), 0.25, 1e-15);
    b.phase_rad = kPiD;  // a new phase for tone 1, cross-faded
    gen_commands_post(&q, &b);
    render(5);
    check("after a phase change to 180 degrees: the difference (cycles)", diff(n), 0.5, 1e-15);
    check("generator sources after the cross-fade: the two tones", static_cast<double>(g.n_sources), 2, 0);
    a.freq_hz = 2200.0;  // a new frequency for tone 0 by command
    gen_commands_post(&q, &a);
    render(5);
    const uint64_t step2 = gen_tone_phase(&g, q.source[0], 1) - gen_tone_phase(&g, q.source[0], 0);
    check("tone 0 retuned by command: phase at frame n is n steps of the new frequency from 0 (difference)",
          static_cast<double>(gen_tone_phase(&g, q.source[0], n) - n * step2), 0, 0);
    GenCommand off0 = {GC_TONE_OFF, 0, 0, 0, 0.0, 0.0};
    gen_commands_post(&q, &off0);
    off.tone = 1;
    gen_commands_post(&q, &off);
    render(5);

    // Two copies of one multitone table, on outputs 1 and 2, started 3360 frames apart.
    SourceRequest m = {};
    m.kind = SRK_MULTITONE;
    m.sub = PHASES_SCHROEDER;
    m.channel_mask = 1;
    m.period = 4096;
    m.n_tones = 2;
    m.seed = 1;
    m.tone_freq[0] = 1000.0;
    m.tone_freq[1] = 3000.0;
    m.tone_amp[0] = m.tone_amp[1] = 0.1;
    check("multitone 1 posted (1 = yes)", post_source(&q, &staging, 2, m, nullptr), 1, 0);
    render(7);
    m.channel_mask = 2;
    check("multitone 2 posted 3360 frames later (1 = yes)", post_source(&q, &staging, 3, m, nullptr), 1, 0);
    render(10);  // both ramped in
    double largest = 0;
    for (int blk = 0; blk < 10; ++blk) {
        gen_commands_apply(&q, &g, n);
        gen_render(&g, n, 480, buf.data());
        for (uint32_t i = 0; i < 480; ++i) largest = std::fmax(largest, std::fabs(double{buf[2 * i]} - buf[2 * i + 1]));
        n += 480;
    }
    check("two copies of one table started 3360 frames apart agree sample by sample (largest difference)", largest, 0,
          1e-7);
    // Two square waves of one frequency and phase, on outputs 1 and 2, started 2400 frames apart, the tables off.
    GenCommand stop = {};
    stop.kind = GC_SOURCE_OFF;
    for (uint32_t k : {2u, 3u}) { stop.tone = k; gen_commands_post(&q, &stop); }
    render(5);
    SourceRequest w = {};
    w.kind = SRK_WAVE;
    w.sub = WAVE_SQUARE;
    w.channel_mask = 1;
    w.freq = 1100.0;
    w.amplitude = 0.2;
    w.duty = 0.5;
    check("square 1 posted (1 = yes)", post_source(&q, &staging, 4, w, nullptr), 1, 0);
    render(5);
    w.channel_mask = 2;
    check("square 2 posted 2400 frames later (1 = yes)", post_source(&q, &staging, 5, w, nullptr), 1, 0);
    render(10);
    largest = 0;
    for (int blk = 0; blk < 10; ++blk) {
        gen_commands_apply(&q, &g, n);
        gen_render(&g, n, 480, buf.data());
        for (uint32_t i = 0; i < 480; ++i) largest = std::fmax(largest, std::fabs(double{buf[2 * i]} - buf[2 * i + 1]));
        n += 480;
    }
    check("two square waves started 2400 frames apart agree sample by sample (largest difference)", largest, 0, 1e-7);
    gen_free(&g);
    gen_free(&staging);
}

// A knob's step (framework_plan.md, Section 154): a change of frequency marked continuous keeps the phase running,
// with no cross-fade, and the tone stays counted from frame 0, at p(n_k) - n_k s' there (Eq. 542); a change of level
// sent with the phase last set keeps the running phase; a typed phase lands the tone on its frame-0 grid again; several
// commands for the tone in one batch keep the mark when the later ones keep the frequency and phase.
static void check_knob_step() {
    std::printf("a knob's step: the phase runs on through a change of frequency\n");
    const uint32_t fs = 48000;
    const double two64 = 18446744073709551616.0;
    Generator g;
    gen_init(&g, 1, fs);
    GenCommandQueue q;
    gen_commands_init(&q, 480);
    uint64_t n = 0;
    std::vector<float> buf(480), out;
    const auto render = [&](uint32_t blocks) {
        for (uint32_t b = 0; b < blocks; ++b) {
            gen_commands_apply(&q, &g, n);
            gen_render(&g, n, 480, buf.data());
            out.insert(out.end(), buf.begin(), buf.end());
            n += 480;
        }
    };
    const auto cycles = [&](uint64_t d) {  // a 64-bit phase difference as a signed fraction of a cycle
        return static_cast<double>(static_cast<int64_t>(d)) / two64;
    };
    const double f1 = 1000.0, f2 = 1001.0, a = 0.5, phi = kPiD / 3;
    GenCommand on = {GC_TONE_SET, 0, 1, 0, f1, a, phi};
    gen_commands_post(&q, &on);
    render(10);
    const uint64_t nk = n, s1 = nco_step(f1, fs), s2 = nco_step(f2, fs);
    const uint64_t p_old = gen_tone_phase(&g, q.source[0], nk);  // the old grid's phase at the step's frame
    const uint32_t sources = g.n_sources;
    GenCommand step = {GC_TONE_SET, 0, 1, 1, f2, a, 0.0};  // marked continuous; its phase is not used
    gen_commands_post(&q, &step);
    render(10);
    check("the step adds no source, so no cross-fade (sources)", g.n_sources, sources, 0);
    uint64_t i0 = 0, p0 = 0, st = 0;
    gen_commands_tone_reference(&q, 0, &i0, &p0, &st);
    check("the published reference holds at the step's frame (frames after it)", static_cast<double>(i0 - nk), 0, 0);
    check("the phase there is the old grid's: no jump (64-bit units)", static_cast<double>(p0 - p_old), 0, 0);
    check("the step is the new frequency's (64-bit units)", static_cast<double>(st - s2), 0, 0);
    const uint64_t origin = p0 - i0 * st;  // Eq. (542), as code 77's kind 4 gives it
    const uint64_t later = nk + 4800123;
    check("Eq. (542): a later frame's phase is the origin's plus n steps (64-bit units)",
          static_cast<double>(gen_tone_phase(&g, q.source[0], later) - (origin + later * s2)), 0, 0);
    check("the commanded phase stays the one last set (rad)", q.phase[0], phi, 0);
    double worst = 0;  // the samples through the step against one sine whose phase runs on
    for (uint64_t k = nk - 960; k < nk + 2880; ++k) {
        const uint64_t ph = k < nk ? p_old - (nk - k) * s1 : p_old + (k - nk) * s2;
        worst = std::fmax(worst, std::fabs(out[k] - a * std::sin(nco_radians(ph))));
    }
    check("the samples through the step against one sine whose phase runs on (largest difference)", worst, 0, 1e-7);
    // a change of level sent with the phase last set, as the gateway sends it before it has read the new phase back
    const uint64_t nl = n, p_l = gen_tone_phase(&g, q.source[0], n);
    GenCommand level = {GC_TONE_SET, 0, 1, 0, f2, 0.25, phi};
    gen_commands_post(&q, &level);
    render(5);
    check("a change of level with the phase last set keeps the running phase (cycles)",
          cycles(gen_tone_phase(&g, q.source[0], nl + 10000) - (p_l + 10000 * s2)), 0, 1e-15);
    // a typed phase lands the tone on its frame-0 grid: pi/2 at frame 0 is a quarter cycle, 2^62 exactly
    GenCommand typed = {GC_TONE_SET, 0, 1, 0, f2, 0.25, kPiD / 2};
    gen_commands_post(&q, &typed);
    render(5);
    check("a typed phase: a quarter cycle plus n steps from frame 0 again (cycles)",
          cycles(gen_tone_phase(&g, q.source[0], n) - ((uint64_t{1} << 62) + n * s2)), 0, 1e-15);
    // two marked steps in one batch: the later one's frequency, the phase running on
    const uint64_t nb = n, pb = gen_tone_phase(&g, q.source[0], n);
    const uint32_t sb = g.n_sources;
    GenCommand s3 = {GC_TONE_SET, 0, 1, 1, 1003.0, 0.25, kPiD / 2};
    GenCommand s4 = {GC_TONE_SET, 0, 1, 1, 1004.0, 0.25, kPiD / 2};
    gen_commands_post(&q, &s3);
    gen_commands_post(&q, &s4);
    render(3);
    gen_commands_tone_reference(&q, 0, &i0, &p0, &st);
    check("two marked steps in one batch: no source added (sources)", g.n_sources, sb, 0);
    check("  the later one's frequency (64-bit units)", static_cast<double>(st - nco_step(1004.0, fs)), 0, 0);
    check("  no jump at the batch's frame (64-bit units)", static_cast<double>(p0 - pb), 0, 0);
    check("  at the batch's frame (frames after it)", static_cast<double>(i0 - nb), 0, 0);
    // a marked step and a change of level in one batch: the step stays continuous, the level cross-fades at its phase
    const uint64_t nc = n, pc = gen_tone_phase(&g, q.source[0], n);
    GenCommand s5 = {GC_TONE_SET, 0, 1, 1, 1005.0, 0.25, kPiD / 2};
    GenCommand lv = {GC_TONE_SET, 0, 1, 0, 1005.0, 0.2, kPiD / 2};
    gen_commands_post(&q, &s5);
    gen_commands_post(&q, &lv);
    render(3);
    check("a marked step and a change of level in one batch: the phase at the batch's frame runs on (cycles)",
          cycles(gen_tone_phase(&g, q.source[0], nc) - pc), 0, 1e-15);
    check("  the new level (peak)", q.amplitude[0], 0.2, 0);
    check("  the new frequency (Hz)", q.freq[0], 1005.0, 0);
    gen_free(&g);
}

// The filter on each generator source (interfaces.md, Section 25.3): codes 93 to 96 as the command thread runs them
// (gen_filter.h, GfBank; engine_main.cpp only adds the stream and slot checks), with the queue and the render thread's
// side applied block by block as output_render applies it.
static bool said(const char* why, const char* expect) { return why != nullptr && std::strcmp(why, expect) == 0; }

// Render blocks as output_render does, and free what the render thread hands back, as the engine's command loop does.
static void gf_render(GenCommandQueue* q, Generator* g, uint64_t* n, uint32_t blocks, std::vector<float>* out) {
    for (uint32_t b = 0; b < blocks; ++b) {
        render_blocks(q, g, n, 1, out);
        gen_commands_reclaim(q);
    }
}

static void check_gen_filter_commands() {
    std::printf("generator filter: staging, refusals, status bits, rebuilt and streaming sources, a new output\n");
    const uint32_t fs = 48000, R = 480;
    Generator g, staging;
    gen_init(&g, 1, fs);
    gen_init(&staging, 1, fs);
    GenCommandQueue* q = new GenCommandQueue;
    gen_commands_init(q, R);
    GfBank b;
    gf_bank_init(&b);
    gf_bank_reset(&b, fs, R);
    uint64_t n = 0;
    std::vector<float> x;
    int code = 0;
    const double sec[5] = {0.5, 0.2, 0.1, -0.5, 0.25};  // poles of modulus 0.5
    // Audio EQ Cookbook peaking section, 1 kHz, Q 2, +6 dB at 48 kHz (gen_filter_coefficients.py)
    const double pk[5] = {1.0224727682198582, -1.938116580557223, 0.9323677439107332, -1.938116580557223,
                          0.9548405121305915};
    double t8[8];
    for (double& t : t8) t = 1.0 / 15.0;  // a 15-tap mean, staged eight taps at a time

    // Staging under a load number, then applying it (slot 4 = source 0, where nothing plays).
    check("section 0 staged (1 = yes)", gf_bank_load_section(&b, 4, 0, 7, pk) == nullptr, 1, 0);
    check("section 1 staged (1 = yes)", gf_bank_load_section(&b, 4, 1, 7, sec) == nullptr, 1, 0);
    check("taps 0 to 7 staged (1 = yes)", gf_bank_load_taps(&b, 4, 0, 7, t8) == nullptr, 1, 0);
    check("taps 8 to 15 staged, the 16th past the FIR's length (1 = yes)", gf_bank_load_taps(&b, 4, 8, 7, t8) == nullptr,
          1, 0);
    check("2 sections and 15 taps applied (1 = yes)",
          gf_bank_apply(&b, q, &staging, 4, fs, 2, 7, 0, 15, false, true, &code) == nullptr, 1, 0);
    gf_render(q, &g, &n, 1, &x);
    check("the render thread holds the slot's filter: sections", q->filter[4] ? q->filter[4]->sections : 0, 2, 0);
    check("the render thread holds the slot's filter: taps", q->filter[4] ? q->filter[4]->taps : 0, 15, 0);
    check("code 43's results[2]: bit 4", gf_bank_bits(&b), 1u << 4, 0);
    check("the same staging applies again, to slot 4 only (1 = yes)",
          gf_bank_apply(&b, q, &staging, 4, fs, 2, 7, 0, 15, false, true, &code) == nullptr, 1, 0);
    // A new load number starts the staging afresh.
    gf_bank_load_section(&b, 4, 0, 8, pk);
    check("new load number: section 1 is no longer staged",
          said(gf_bank_apply(&b, q, &staging, 4, fs, 2, 8, 0, 0, false, true, &code), "not all staged under this load"),
          1, 0);
    check("new load number: refused with result code 3", code, 3, 0);
    gf_bank_load_taps(&b, 4, 0, 8, t8);
    check("a tap not staged under the load",
          said(gf_bank_apply(&b, q, &staging, 4, fs, 1, 8, 0, 15, false, true, &code), "not all staged under this load"),
          1, 0);
    check("an apply under another load number",
          said(gf_bank_apply(&b, q, &staging, 4, fs, 1, 9, 0, 0, false, true, &code), "not all staged under this load"),
          1, 0);
    // Each refusal names its reason (at most 63 characters, the reply field).
    check("section index 48", said(gf_bank_load_section(&b, 4, 48, 8, sec), "section index out of range"), 1, 0);
    check("section index -1", said(gf_bank_load_section(&b, 4, -1, 8, sec), "section index out of range"), 1, 0);
    check("tap index -1", said(gf_bank_load_taps(&b, 4, -1, 8, t8), "tap index out of range"), 1, 0);
    check("49 sections", said(gf_bank_apply(&b, q, &staging, 4, fs, 49, 8, 0, 0, false, true, &code), "sections: 0 to 48"),
          1, 0);
    check("9 parallel sections",
          said(gf_bank_apply(&b, q, &staging, 4, fs, 12, 8, 9, 0, false, true, &code), "parallel sections: 0 to 8"), 1, 0);
    check("2 parallel of 1 section",
          said(gf_bank_apply(&b, q, &staging, 4, fs, 1, 8, 2, 0, false, true, &code), "more parallel than sections"), 1,
          0);
    // any number of taps (plan Section 64): 10, of which 8 and 9 are not staged, passes the length rule and is
    // refused only as not staged, so slot 4 keeps its filter
    check("10 taps (even): refused only as not staged",
          said(gf_bank_apply(&b, q, &staging, 4, fs, 1, 8, 0, 10, false, true, &code), "not all staged under this load"),
          1, 0);
    check("4097 taps",
          said(gf_bank_apply(&b, q, &staging, 4, fs, 1, 8, 0, 4097, false, true, &code), "taps: 0 to 4095"), 1, 0);
    check("designed for 44.1 kHz on a 48 kHz output",
          said(gf_bank_apply(&b, q, &staging, 4, 44100.0, 1, 8, 0, 0, false, true, &code), "designed for another rate"),
          1, 0);
    const double unstable[5] = {1.0, 0.0, 0.0, 0.0, 1.2}, nan_sec[5] = {1.0, std::nan(""), 0.0, 0.0, 0.0};
    gf_bank_load_section(&b, 4, 1, 8, unstable);
    check("a pole outside the unit circle",
          said(gf_bank_apply(&b, q, &staging, 4, fs, 2, 8, 0, 0, false, true, &code), "section not finite or stable"), 1,
          0);
    gf_bank_load_section(&b, 4, 1, 8, nan_sec);
    check("a coefficient not a number",
          said(gf_bank_apply(&b, q, &staging, 4, fs, 2, 8, 0, 0, false, true, &code), "section not finite or stable"), 1,
          0);
    double inf8[8] = {0.1, 0.1, 0.1, INFINITY, 0.1, 0.1, 0.1, 0.1};
    gf_bank_load_taps(&b, 4, 0, 8, inf8);
    check("a tap not finite",
          said(gf_bank_apply(&b, q, &staging, 4, fs, 1, 8, 0, 7, false, true, &code), "an FIR tap is not finite"), 1, 0);
    check("filter slot 13", said(gf_bank_apply(&b, q, &staging, 13, fs, 0, 8, 0, 0, false, true, &code),
                                 "filter slot out of range"), 1, 0);
    check("filter slot 13: result code 2", code, 2, 0);
    check("the FRA's slot while it runs",
          said(gf_bank_apply(&b, q, &staging, 12, fs, 0, 8, 0, 0, true, true, &code), "the FRA runs in this slot"), 1, 0);
    check("the slots' filters after the refusals: bit 4 only", gf_bank_bits(&b), 1u << 4, 0);

    // A streaming source plays in slot 5 (source 1): an FIR longer than 1023 taps is refused for it.
    std::vector<double> long_fir(1025, 1.0 / 1025.0);
    for (uint32_t i = 0; i < 1025; i += 8) gf_bank_load_taps(&b, 5, i, 20, long_fir.data() + std::min<uint32_t>(i, 1017));
    SourceRequest noise = {};
    noise.kind = SRK_WHITE_NOISE;
    noise.channel_mask = 1;
    noise.amplitude = 0.1;
    noise.seed = 5;
    {
        Source s;
        double info;
        const char* why;
        gen_commands_build(&staging, &noise, R, &s, &info, &why);
        gf_bank_prepare(&b, 5, &s);
        GenCommand c = {};
        c.kind = GC_SOURCE_SET;
        c.tone = 1;
        c.source = s;
        gen_commands_post(q, &c);
        gf_bank_started(&b, 5, &noise, q);
    }
    check("1025 taps for a playing white noise", said(gf_bank_apply(&b, q, &staging, 5, fs, 0, 20, 0, 1025, false, true,
                                                                     &code), "streaming kind: over 1023 taps"), 1, 0);
    gf_render(q, &g, &n, 2, &x);
    check("... and still refused once the render thread has started it",
          said(gf_bank_apply(&b, q, &staging, 5, fs, 0, 20, 0, 1025, false, true, &code),
               "streaming kind: over 1023 taps"), 1, 0);
    // Slot 6 (nothing plays) takes 1025 taps; a streaming source started there is refused (code 40), a wave is not.
    for (uint32_t i = 0; i < 1025; i += 8) gf_bank_load_taps(&b, 6, i, 21, long_fir.data() + std::min<uint32_t>(i, 1017));
    check("1025 taps where nothing plays (1 = yes)",
          gf_bank_apply(&b, q, &staging, 6, fs, 0, 21, 0, 1025, false, true, &code) == nullptr, 1, 0);
    {
        Source s;
        double info;
        const char* why;
        gen_commands_build(&staging, &noise, R, &s, &info, &why);
        check("code 40: white noise in a slot with 1025 taps", said(gf_bank_prepare(&b, 6, &s), "streaming kind: over 1023 taps"),
              1, 0);
        gen_source_release(&s);
        SourceRequest w = {};
        w.kind = SRK_WAVE;
        w.sub = WAVE_SQUARE;
        w.channel_mask = 1;
        w.freq = 1000.0;
        w.amplitude = 0.25;
        w.duty = 0.5;
        gen_commands_build(&staging, &w, R, &s, &info, &why);
        check("code 40: a wave in that slot (1 = accepted)", gf_bank_prepare(&b, 6, &s) == nullptr, 1, 0);
        gen_source_release(&s);
        // the FRA's sweep (codes 70, 73) in slot 12 with 1025 taps
        for (uint32_t i = 0; i < 1025; i += 8)
            gf_bank_load_taps(&b, 12, i, 22, long_fir.data() + std::min<uint32_t>(i, 1017));
        gf_bank_apply(&b, q, &staging, 12, fs, 0, 22, 0, 1025, false, true, &code);
        const int k = gen_add_sweep(&staging, 1, SWEEP_SYNCHRONIZED, 20.0, 20000.0, 48000, 0.5, 960, 0, 0);
        check("code 73: the FRA's sweep in a slot with 1025 taps",
              said(gf_bank_prepare(&b, 12, &staging.src[k]), "streaming kind: over 1023 taps"), 1, 0);
        gen_source_release(&staging.src[k]);
        staging.n_sources = 0;
        // the FRA's periodic excitations stream through the filter too (fra_start), so the same limit holds for them
        const int m = gen_add_mls(&staging, 1, 12, 0.25, 0, 8 * 4095 - 240, 240);
        check("code 73: the FRA's MLS in a slot with 1025 taps",
              said(gf_bank_prepare_stream(&b, 12, &staging.src[m]), "streaming kind: over 1023 taps"), 1, 0);
        gen_source_release(&staging.src[m]);
        staging.n_sources = 0;
        gf_bank_load_section(&b, 12, 0, 25, sec);
        gf_bank_apply(&b, q, &staging, 12, fs, 1, 25, 0, 0, false, true, &code);
        const int m2 = gen_add_mls(&staging, 1, 12, 0.25, 0, 8 * 4095 - 240, 240);
        std::vector<float> table_before(staging.src[m2].table, staging.src[m2].table + staging.src[m2].table_len);
        const bool streamed = gf_bank_prepare_stream(&b, 12, &staging.src[m2]) == nullptr &&
                              staging.src[m2].gf.stream != nullptr &&
                              std::equal(table_before.begin(), table_before.end(), staging.src[m2].table);
        check("code 73: the FRA's MLS takes the streaming filter, its table unfiltered (1 = yes)", streamed, 1, 0);
        gen_source_release(&staging.src[m2]);
        staging.n_sources = 0;
        check("the FRA's slot, its filter switched off while the FRA runs",
              said(gf_bank_off(&b, q, &staging, 12, true, true, &code), "the FRA runs in this slot"), 1, 0);
    }
    // 15 taps and a section for the playing noise: it is given a stream, and cross-fades into it.
    gf_bank_load_section(&b, 5, 0, 23, sec);
    gf_bank_load_taps(&b, 5, 0, 23, t8);
    gf_bank_load_taps(&b, 5, 8, 23, t8);
    check("a section and 15 taps for the playing noise (1 = yes)",
          gf_bank_apply(&b, q, &staging, 5, fs, 1, 23, 0, 15, false, true, &code) == nullptr, 1, 0);
    gf_render(q, &g, &n, 1, &x);
    const int ns = q->slot_source[1];
    check("the playing noise took a stream (1 = yes)", ns >= 0 && g.src[ns].gf.stream != nullptr, 1, 0);
    check("... and cross-fades into it from its unfiltered value (frames)", ns >= 0 ? g.src[ns].gf.fade_frames : 0, R, 0);
    // Code 43's bits: slots 4, 5, 6 and 12.
    check("code 43's results[2]: bits 4, 5, 6 and 12", gf_bank_bits(&b), (1u << 4) | (1u << 5) | (1u << 6) | (1u << 12),
          0);

    // The queue full: result code 4, and the slot's filter is not changed.
    {
        GenCommand none = {};
        uint32_t posted = 0;
        while (gen_commands_post(q, &none)) ++posted;
        gf_bank_load_section(&b, 4, 0, 24, sec);
        const char* why = gf_bank_apply(&b, q, &staging, 4, fs, 1, 24, 0, 0, false, true, &code);
        check("output queue full", said(why, "output queue full"), 1, 0);
        check("output queue full: result code 4", code, 4, 0);
        check("output queue full: slot 4 keeps 2 sections", b.filter[4] ? b.filter[4]->sections : 0, 2, 0);
        gf_render(q, &g, &n, 1, &x);
        (void)posted;
    }

    // A playing wave (slot 7, source 3) built again with a new filter: a replacement in phase, cross-faded.
    {
        SourceRequest w = {};
        w.kind = SRK_WAVE;
        w.sub = WAVE_TRIANGLE;
        w.channel_mask = 1;
        w.freq = 1000.0;
        w.amplitude = 0.25;
        w.duty = 0.5;
        Source s;
        double info;
        const char* why;
        GenCommandQueue* q2 = new GenCommandQueue;  // a generator with only this wave, to measure its output
        gen_commands_init(q2, R);
        Generator g2;
        gen_init(&g2, 1, fs);
        GfBank b2;
        gf_bank_init(&b2);
        gf_bank_reset(&b2, fs, R);
        gen_commands_build(&staging, &w, R, &s, &info, &why);
        gf_bank_prepare(&b2, 7, &s);
        GenCommand c = {};
        c.kind = GC_SOURCE_SET;
        c.tone = 3;
        c.source = s;
        gen_commands_post(q2, &c);
        gf_bank_started(&b2, 7, &w, q2);
        uint64_t n2 = 0;
        std::vector<float> y;
        gf_render(q2, &g2, &n2, 20, &y);
        gf_bank_load_section(&b2, 7, 0, 1, pk);
        const uint64_t head = q2->head.load();
        check("filter applied to a playing wave (1 = yes)",
              gf_bank_apply(&b2, q2, &staging, 7, fs, 1, 1, 0, 0, false, true, &code) == nullptr, 1, 0);
        check("... posted with the wave built again (commands)", static_cast<double>(q2->head.load() - head), 2, 0);
        const size_t at = y.size();
        gf_render(q2, &g2, &n2, 1, &y);
        int fresh = -1, old = -1;
        for (uint32_t i = 0; i < g2.n_sources; ++i)
            (g2.src[i].kind == SRC_TABLE ? fresh : old) = static_cast<int>(i);
        check("the new wave plays by harmonic synthesis (1 = yes)",
              fresh >= 0 && g2.src[fresh].table_play == TABLE_HARMONIC, 1, 0);
        check("the new wave's phase equals the old one's (2^-64 cycles)",
              fresh >= 0 && old >= 0 ? static_cast<double>(gen_tone_phase(&g2, fresh, n2) - gen_tone_phase(&g2, old, n2))
                                     : 1.0, 0, 0);
        gf_render(q2, &g2, &n2, 20, &y);
        const double s_old = largest_step(y, at - 2400, at), s_new = largest_step(y, at + 2 * R, at + 2 * R + 2400);
        const double p_old = peak(y, at - 2400, at), p_new = peak(y, at + 2 * R, at + 2 * R + 2400);
        // (1 - w) a + w b steps by at most max(|da|, |db|) + (pi / (2R)) |b - a|
        check("largest step across the replacement, against max(steps) + pi / (2R) (peak old + peak new)",
              largest_step(y, at - 2, at + R + 2), 0, std::max(s_old, s_new) + kPiD / (2.0 * R) * (p_old + p_new));
        check("the old wave removed after the cross-fade (sources)", g2.n_sources, 1, 0);
        // switched off again: built again without the filter, the band-limited wave
        check("filter off for the playing wave (1 = yes)",
              gf_bank_off(&b2, q2, &staging, 7, false, true, &code) == nullptr, 1, 0);
        gf_render(q2, &g2, &n2, 3, &y);
        check("after the filter is off the wave plays with its band-limited edges (1 = yes)",
              g2.n_sources == 1 && g2.src[0].kind == SRC_WAVE, 1, 0);
        gen_commands_free(q2);
        delete q2;
        gen_free(&g2);
        gf_bank_free(&b2);
    }

    // The noise's end: its free response plays on for 14 frames (15 taps) and fades over the ramp, then it is removed.
    {
        GenCommand off = {};
        off.kind = GC_SOURCE_OFF;
        off.tone = 1;
        gen_commands_post(q, &off);
        gf_bank_stopped(&b, 5);
        const uint64_t E = n + R;  // the ramp-out ends here
        gf_render(q, &g, &n, 2, &x);  // to E + 480: inside the tail of 14 + 480 frames
        bool present = false;
        for (uint32_t i = 0; i < g.n_sources; ++i) present = present || g.src[i].kind == SRC_NOISE;
        check("the stopped noise plays on in its filter's tail (1 = yes)", present, 1, 0);
        gf_render(q, &g, &n, 2, &x);
        present = false;
        for (uint32_t i = 0; i < g.n_sources; ++i) present = present || g.src[i].kind == SRC_NOISE;
        check("removed after the tail (1 = yes)", !present, 1, 0);
        check("silent after the tail (largest, FS)", peak(x, static_cast<size_t>(E + 14 + R), x.size()), 0, 0);
    }

    // A new output stream: every filter removed, the staging emptied.
    gen_commands_reclaim(q);
    gf_bank_reset(&b, 44100.0, R);
    check("new output stream: code 43's results[2]", gf_bank_bits(&b), 0, 0);
    check("new output stream: the old staging is gone",
          said(gf_bank_apply(&b, q, &staging, 4, 44100.0, 1, 24, 0, 0, false, true, &code), "not all staged under this load"),
          1, 0);
    gen_commands_free(q);
    uint32_t held = 0;
    for (GenFilter* f : q->filter) held += f != nullptr;
    check("new output stream: the render thread's filters freed with the queue", held, 0, 0);
    delete q;
    gen_free(&g);
    gen_free(&staging);
    gf_bank_free(&b);
}

// ---- code 97, the harmonics of a range of input frames, and code 82 (interfaces.md, Sections 26.2 and 26.6) ----------

static void check_harmonics_command() {
    std::printf("code 97: the harmonics of a range of input frames, its slot and its refusals\n");
    const uint32_t fs = 48000, C = 2;
    const uint64_t capacity = uint64_t{1} << 16, largest = 480, records = 1024;
    const StreamLayout L = stream_layout(capacity, C, records);
    Block raw_mem = block_alloc(L.total_bytes), flt_mem = block_alloc(L.total_bytes);
    StreamViews raw, flt;
    check("capture stream laid out (1 = yes)",
          stream_init(raw_mem.p, raw_mem.bytes, 1, fs, C, capacity, largest, records, &raw), 1, 0);
    check("filtered stream laid out (1 = yes)",
          stream_init(flt_mem.p, flt_mem.bytes, 1, fs, C, capacity, largest, records, &flt), 1, 0);
    ResultSlotRequest req[kLiveSlots];
    live_slot_requests(0, C, 1024, 1024, req);
    Block res = block_alloc(results_layout_bytes(req, kLiveSlots));
    check("results mapping of fifteen slots laid out (1 = yes)", results_init(res.p, res.bytes, req, kLiveSlots, 1), 1, 0);
    const ResultsHeader* rh = static_cast<const ResultsHeader*>(res.p);
    // fifteen since slot 14, the FRA's external mode (results layout version 18; interfaces.md, Section 13.14)
    check("slots in the mapping", rh->slot_count, 15, 0);
    check("slot 8: kind 9, harmonics", rh->slots[kHarmonicsSlot].kind, RES_HARMONICS, 0);
    check("slot 8: max_channels, the stream's", rh->slots[kHarmonicsSlot].max_channels, C, 0);
    check("slot 8: max_points, 25 64-bit values in 32-bit units", rh->slots[kHarmonicsSlot].max_points, 50, 0);
    check("slot 8 starts where slot 7 ends, so that no other slot moved (offset)",
          static_cast<double>(rh->slots[kHarmonicsSlot].offset),
          static_cast<double>(rh->slots[kPersistSlot].offset + 64 + 2 * rh->slots[kPersistSlot].buffer_bytes), 0);
    // slot 9, the scope's triggered average at full rate (plan Section 52), after the others
    check("slot 9: kind 10, the scope's average", rh->slots[kScopeAvgSlot].kind, RES_SCOPE_AVG, 0);
    check("slot 9 starts where slot 8 ends, so that no other slot moved (offset)",
          static_cast<double>(rh->slots[kScopeAvgSlot].offset),
          static_cast<double>(rh->slots[kHarmonicsSlot].offset + 64 + 2 * rh->slots[kHarmonicsSlot].buffer_bytes), 0);
    // slot 10, the X-Y picture (plan Section 76.7), after the others
    check("slot 10: kind 11, the X-Y picture", rh->slots[kXyPersistSlot].kind, RES_XY_PERSIST, 0);
    check("slot 10: one picture", rh->slots[kXyPersistSlot].max_channels, 1, 0);
    check("slot 10: 1600 x 800 bytes in 32-bit units", rh->slots[kXyPersistSlot].max_points, 320000, 0);
    check("slot 10 starts where slot 9 ends, so that no other slot moved (offset)",
          static_cast<double>(rh->slots[kXyPersistSlot].offset),
          static_cast<double>(rh->slots[kScopeAvgSlot].offset + 64 + 2 * rh->slots[kScopeAvgSlot].buffer_bytes), 0);
    // slot 11, the recording trigger (recording.md, Section 7), after the others
    check("slot 11: kind 12, the recording trigger", rh->slots[kRecTriggerSlot].kind, RES_REC_TRIGGER, 0);
    check("slot 11: one row", rh->slots[kRecTriggerSlot].max_channels, 1, 0);
    check("slot 11: 64 records of two 64-bit values in 32-bit units", rh->slots[kRecTriggerSlot].max_points, 256, 0);
    check("slot 11 starts where slot 10 ends, so that no other slot moved (offset)",
          static_cast<double>(rh->slots[kRecTriggerSlot].offset),
          static_cast<double>(rh->slots[kXyPersistSlot].offset + 64 + 2 * rh->slots[kXyPersistSlot].buffer_bytes), 0);
    // slot 12, the zoom spectrum (framework_plan.md, Section 99), after the others
    check("slot 12: kind 13, the zoom spectrum", rh->slots[kZoomSlot].kind, RES_ZOOM, 0);
    check("slot 12: its values laid out flat (one row)", rh->slots[kZoomSlot].max_channels, 1, 0);
    check("slot 12: 2^19 values of 32 bits", rh->slots[kZoomSlot].max_points, 524288, 0);
    check("slot 12 starts where slot 11 ends, so that no other slot moved (offset)",
          static_cast<double>(rh->slots[kZoomSlot].offset),
          static_cast<double>(rh->slots[kRecTriggerSlot].offset + 64 + 2 * rh->slots[kRecTriggerSlot].buffer_bytes), 0);
    // slot 13, the correlation page's averager (framework_plan.md, Section 145), after the others
    check("slot 13: kind 14, the correlation", rh->slots[kCorrSlot].kind, RES_CORRELATION, 0);
    check("slot 13: its values laid out flat (one row)", rh->slots[kCorrSlot].max_channels, 1, 0);
    check("slot 13: 2^22 values of 32 bits (plan Section 145.17)", rh->slots[kCorrSlot].max_points, 4194304, 0);
    check("slot 13 starts where slot 12 ends, so that no other slot moved (offset)",
          static_cast<double>(rh->slots[kCorrSlot].offset),
          static_cast<double>(rh->slots[kZoomSlot].offset + 64 + 2 * rh->slots[kZoomSlot].buffer_bytes), 0);
    // slot 14, the FRA's external mode (framework_plan.md, Sections 176.9 and 176.10), after the others: seven rows of
    // 2^17 + 1 bins, the bins of the longest segment, 2^18 frames (results_layout.h, kXRows and kXMaxBins)
    check("slot 14: kind 15, the FRA's external mode", rh->slots[kXResponseSlot].kind, RES_XRESPONSE, 0);
    check("slot 14: seven rows", rh->slots[kXResponseSlot].max_channels, 7, 0);
    check("slot 14: 2^17 + 1 bins", rh->slots[kXResponseSlot].max_points, 131073, 0);
    check("slot 14 starts where slot 13 ends, so that no other slot moved (offset)",
          static_cast<double>(rh->slots[kXResponseSlot].offset),
          static_cast<double>(rh->slots[kCorrSlot].offset + 64 + 2 * rh->slots[kCorrSlot].buffer_bytes), 0);

    // Tone 0 at 1 kHz, 0.5 FS, rendered as the render thread renders it and recorded with Delta = 0: input 0 is the
    // tone, input 1 is y = 0.25 x + 0.02 x^2, whose fundamental is 0.125 in phase with the tone and whose second
    // harmonic is -0.0025 cos(2 phi) = 0.0025 sin(2 phi - pi / 2). 2 s are written; the ring keeps the last 1.37 s.
    Generator g;
    gen_init(&g, 1, fs);
    GenCommandQueue* q = new GenCommandQueue;
    gen_commands_init(q, 480);
    GenCommand tone = {GC_TONE_SET, 0, 1, 0, 1000.0, 0.5};
    gen_commands_post(q, &tone);
    uint64_t n_out = 0;
    std::vector<float> out;
    render_blocks(q, &g, &n_out, 200, &out);
    std::vector<float> frames(out.size() * C);
    for (size_t i = 0; i < out.size(); ++i) {
        const double x = out[i];
        frames[C * i] = out[i];
        frames[C * i + 1] = static_cast<float>(0.25 * x + 0.02 * x * x);
    }
    for (size_t i = 0; i < out.size(); i += 480) {
        ring_write(&raw.ring, frames.data() + i * C, 480);
        ring_write(&flt.ring, frames.data() + i * C, 480);
    }
    const uint64_t written = ring_write_count(&raw.ring);
    HarmonicsSources s = {&raw, &flt, false, res.p, q, static_cast<double>(fs), 0.0};
    uint64_t requests = 0;
    const char* why = "";
    CommandRecord r;  // one record, filled afresh for each request (its atomics make it not copyable)
    auto request = [&](double f, double K, int64_t first, int64_t n, int64_t packed, int64_t ref,
                       int32_t* code) -> CommandRecord& {
        r.code = CMD_HARMONICS_MEASURE;
        for (double& a : r.args) a = 0.0;
        for (double& a : r.results) a = 0.0;
        r.args[0] = f;
        r.args[1] = K;
        r.iargs[0] = first;
        r.iargs[1] = n;
        r.iargs[2] = packed;
        r.iargs[3] = ref;
        *code = harmonics_command(&s, &r, &requests, &why);
        return r;
    };
    ResultBuffer hdr;
    std::vector<float> raw_vals(2 * C * kHarmonicsColumns);
    const double* v = reinterpret_cast<const double*>(raw_vals.data());
    HarmonicsResultInfo info;
    auto read_slot = [&]() {
        const uint64_t num = results_read(res.p, kHarmonicsSlot, &hdr, raw_vals.data(), raw_vals.size());
        std::memcpy(&info, reinterpret_cast<const uint8_t*>(&hdr) + 152, sizeof(info));
        return num;
    };
    const int64_t first = 48000, n = 24000;
    int32_t code = -1;

    // Both inputs, whole periods, against tone 0.
    request(1000.0, 0, first, n, 3, 0, &code);
    check("inputs 0 and 1, whole periods, tone 0: accepted (result code)", code, 0, 0);
    check("results[0], the request's number", r.results[0], 1, 0);
    check("results[1], frames used (500 periods)", r.results[1], 24000, 0);
    check("results[2], a_1 of input 0, the lowest in the mask (FS)", r.results[2], 0.5, 1e-6);
    check("results[3], THD of input 0 (the generator's tone)", r.results[3], 0.0, 1e-6);
    check("slot: result number", static_cast<double>(read_slot()), 1, 0);
    check("slot: kind", hdr.kind, RES_HARMONICS, 0);
    check("slot: channels, one row per input", hdr.channels, C, 0);
    check("slot: points, 25 values per row", hdr.points, kHarmonicsColumns, 0);
    check("slot: first_index", static_cast<double>(hdr.first_index), static_cast<double>(first), 0);
    check("slot: end_index, after the frames used", static_cast<double>(hdr.end_index), first + 24000.0, 0);
    check("slot: flags, none (raw input, no break)", hdr.flags, 0, 0);
    check("slot: sample_rate (Hz)", hdr.sample_rate, fs, 0);
    check("info: the request's number", static_cast<double>(info.request), 1, 0);
    check("info: first input index", static_cast<double>(info.first_index), static_cast<double>(first), 0);
    check("info: frame count of the request", static_cast<double>(info.frames), static_cast<double>(n), 0);
    check("info: window (0 whole periods)", info.window, 0, 0);
    check("info: input (0 raw)", info.input, 0, 0);
    check("info: reference tone", info.reference, 0, 0);
    check("info: mask", info.mask, 3, 0);
    check("info: K (0 asked for: 10)", info.harmonics, 10, 0);
    check("info: f (Hz)", info.frequency, 1000.0, 0);
    check("row 0: column 0, a result of this request", v[HC_VALID], 1, 0);
    check("row 0: f demodulated, the tone's own (Hz)", v[HC_FREQ], 1000.0, 1e-9);
    check("row 0: frames used", v[HC_FRAMES], 24000, 0);
    check("row 0: periods used", v[HC_PERIODS], 500, 0);
    check("row 0: a_1 (FS)", v[HC_HARMONIC], 0.5, 1e-6);
    check("row 0: theta_1 against the tone's phase (rad)", v[HC_HARMONIC + 1], 0.0, 1e-6);
    const double* v1 = v + kHarmonicsColumns;
    check("row 1: a_1, 0.25 x 0.5 (FS)", v1[HC_HARMONIC], 0.125, 1e-6);
    check("row 1: theta_1 (rad)", v1[HC_HARMONIC + 1], 0.0, 1e-5);
    check("row 1: a_2, 0.02 x 0.5^2 / 2 (FS)", v1[HC_HARMONIC + 2], 0.0025, 1e-7);
    check("row 1: theta_2, -pi/2 against twice the tone's phase (rad)", v1[HC_HARMONIC + 3], -kPiD / 2.0, 1e-4);
    check("row 1: THD, 0.0025 / 0.125", v1[HC_THD], 0.02, 1e-5);

    // Input 1 alone, Hann, no reference: theta_1 is then the phase at the range's first frame.
    request(1000.0, 0, first, n, 2 + 65536, -1, &code);
    check("input 1, Hann, no reference: accepted (result code)", code, 0, 0);
    check("results[0], the second request", r.results[0], 2, 0);
    check("results[1], frames used (Hann: the range)", r.results[1], 24000, 0);
    check("results[2], a_1 of input 1, the lowest in the mask (FS)", r.results[2], 0.125, 1e-6);
    read_slot();
    double row0 = 0.0;
    for (uint32_t k = 0; k < kHarmonicsColumns; ++k) row0 += std::fabs(v[k]);
    check("row 0, outside the mask: all zero (sum of magnitudes)", row0, 0, 0);
    check("row 1: column 0", v1[HC_VALID], 1, 0);
    check("row 1: periods used (Hann: 0)", v1[HC_PERIODS], 0, 0);
    uint64_t g0 = 0, p0 = 0, st = 0;
    gen_commands_tone_reference(q, 0, &g0, &p0, &st);
    const double phase_first = nco_radians(p0 + (static_cast<uint64_t>(first) - g0) * st);
    check("row 1: theta_1 without a reference, the tone's phase at the range's first frame (rad)",
          std::remainder(v1[HC_HARMONIC + 1] - phase_first, 2.0 * kPiD), 0.0, 1e-5);
    check("info: window (1 Hann), reference (-1 none), mask (2)", info.window * 100 + (info.reference + 1) * 10 + info.mask,
          100 + 0 + 2, 0);

    // The filtered input while a filter is set; K = 3.
    s.filter_set = true;
    request(1000.0, 3, first, n, 1 + 1048576, -1, &code);
    s.filter_set = false;
    check("input 0 of the filtered stream, K = 3: accepted (result code)", code, 0, 0);
    read_slot();
    check("slot: flags, RESF_FILTERED (bit 7)", hdr.flags, RESF_FILTERED, 0);
    check("info: input (1 filtered), K (3)", info.input * 10 + info.harmonics, 13, 0);
    check("row 0: a_4, above K (0)", v[HC_HARMONIC + 6], 0, 0);
    check("row 0: a_3 read (FS, the tone's own, below 1e-6)", v[HC_HARMONIC + 4] < 1e-6, 1, 0);

    // A gap in the range is a break; a range after it is not.
    const BlockRecord gap = {static_cast<uint64_t>(first + 1000), 0, 0, 480, BLK_GAP};
    blocks_append(&raw.blocks, &gap);
    request(1000.0, 0, first, n, 1, 0, &code);
    read_slot();
    check("a gap in the range: flags, RESF_BREAK (bit 2)", hdr.flags, RESF_BREAK, 0);
    request(1000.0, 0, first + 2000, n, 1, 0, &code);
    read_slot();
    check("a range after the gap: flags, none", hdr.flags, 0, 0);

    // The FRA's delay kept in place of Delta (bit 21; framework_plan.md, Section 89.7): with Delta wrong by 1234 frames
    // and the delay kept 0 (the recording's own), a request with bit 21 reads the tone's phase as recorded and records
    // the delay it used; one without it uses Delta.
    s.delta = 1234.0;
    s.kept_delta = 0.0;
    request(1000.0, 0, first, n, 1 + 2097152, 0, &code);
    check("bit 21, the delay kept: accepted (result code)", code, 0, 0);
    read_slot();
    check("bit 21: theta_1 of input 0 against the tone, by the delay kept 0 (rad)",
          std::remainder(v[HC_HARMONIC + 1], 2.0 * kPiD), 0.0, 1e-6);
    check("bit 21: info's delta, the delay kept (frames)", info.delta, 0.0, 0);
    request(1000.0, 0, first, n, 1, 0, &code);
    read_slot();
    check("without bit 21: info's delta, Delta (frames)", info.delta, 1234.0, 0);
    check("without bit 21: theta_1 turned by Delta's 1234 frames at 1 kHz (rad)",
          std::remainder(v[HC_HARMONIC + 1] - 2.0 * kPiD * 1000.0 * 1234.0 / fs, 2.0 * kPiD), 0.0, 1e-6);
    s.delta = 0.0;
    s.kept_delta = std::numeric_limits<double>::quiet_NaN();

    // Refusals: result code 3 and the reason, and nothing published.
    const uint64_t before = results_control(res.p, kHarmonicsSlot)->published.load();
    struct Refusal {
        const char* what;
        double f, K;
        int64_t first, n, packed, ref;
        const char* reason;
    };
    const Refusal refusals[] = {
        {"f 0", 0.0, 0, first, n, 1, -1, "f not in (0, 0.49 fs)"},
        {"f 0.49 fs", 0.49 * fs, 0, first, n, 1, -1, "f not in (0, 0.49 fs)"},
        {"95 frames at 1 kHz, 1.98 periods", 1000.0, 0, first, 95, 1, -1, "fewer than two periods"},
        {"no frames", 1000.0, 0, first, 0, 1, -1, "fewer than two periods"},
        {"an empty mask", 1000.0, 0, first, n, 65536, -1, "empty channel mask"},
        {"input 2 of a stream of two", 1000.0, 0, first, n, 4, -1, "channel not in the input"},
        {"window 2", 1000.0, 0, first, n, 1 + 2 * 65536, -1, "unknown window"},
        {"input selector 4 (bit 22; bit 21 asks for the delay kept)", 1000.0, 0, first, n, 1 + 4 * 1048576, -1,
         "unknown input"},
        {"the delay kept asked for, none kept, tone 0", 1000.0, 0, first, n, 1 + 2097152, 0,
         "no delay kept: align first"},
        {"K 11", 1000.0, 11, first, n, 1, -1, "harmonics: 1 to 10, 0 for 10"},
        {"K 2.5", 1000.0, 2.5, first, n, 1, -1, "harmonics: 1 to 10, 0 for 10"},
        {"reference tone 4", 1000.0, 0, first, n, 1, 4, "reference tone: 0 to 3 or -1"},
        {"reference tone 1, which does not play", 1000.0, 0, first, n, 1, 1, "reference tone does not play"},
        {"f 1000.1 Hz against tone 0 at 1000 Hz", 1000.1, 0, first, n, 1, 0, "f is not the tone's frequency"},
        {"a range not yet written", 1000.0, 0, static_cast<int64_t>(written) - 100, n, 1, -1, "frames not in the ring"},
        {"a range overwritten", 1000.0, 0, 0, n, 1, -1, "frames not in the ring"},
        {"a range longer than the ring", 1000.0, 0, 0, static_cast<int64_t>(capacity), 1, -1, "frames not in the ring"},
        {"a negative first index", 1000.0, 0, -1, n, 1, -1, "frames not in the ring"},
    };
    for (const Refusal& x : refusals) {
        request(x.f, x.K, x.first, x.n, x.packed, x.ref, &code);
        char name[200];
        std::snprintf(name, sizeof name, "refused, %s: result code 3, \"%s\" (1 = yes)", x.what, x.reason);
        check(name, code == 3 && said(why, x.reason), 1, 0);
    }
    s.filtered = nullptr;
    request(1000.0, 0, first, n, 1 + 1048576, -1, &code);
    check("refused, the filtered input without a filter stream: \"no filtered input stream\" (1 = yes)",
          code == 3 && said(why, "no filtered input stream"), 1, 0);
    s.filtered = &flt;
    s.fs_out = 44100.0;
    request(1000.0, 0, first, n, 1, 0, &code);
    check("refused, tone 0 played at 44.1 kHz: \"output and input rates differ\" (1 = yes)",
          code == 3 && said(why, "output and input rates differ"), 1, 0);
    s.fs_out = fs;
    s.raw = nullptr;
    request(1000.0, 0, first, n, 1, -1, &code);
    check("refused, no capture stream: result code 1 (1 = yes)", code == 1 && said(why, "no input stream"), 1, 0);
    s.raw = &raw;
    // The tone retuned after the range: its reference no longer holds there.
    tone.freq_hz = 1500.0;
    gen_commands_post(q, &tone);
    render_blocks(q, &g, &n_out, 1, &out);
    request(1500.0, 0, first, n, 1, 0, &code);
    check("refused, tone 0 retuned after the range: \"tone changed in or after range\" (1 = yes)",
          code == 3 && said(why, "tone changed in or after range"), 1, 0);
    check("refusals publish nothing (results published since)",
          static_cast<double>(results_control(res.p, kHarmonicsSlot)->published.load() - before), 0, 0);
    check("refusals take no request number", static_cast<double>(requests), 7, 0);

    gen_free(&g);
    gen_commands_free(q);
    delete q;
    block_free(&raw_mem);
    block_free(&flt_mem);
    block_free(&res);

    std::printf("code 82: the meters' harmonic readings, its refusals\n");
    int32_t c82 = -1;
    check("no meters: refused with result code 1, \"no meters\" (1 = yes)",
          said(meters_harmonics_problem(1, 0, 0, false, false, &c82), "no meters") && c82 == 1, 1, 0);
    check("tone 4: refused with result code 3 (1 = yes)",
          said(meters_harmonics_problem(1, 4, 0, true, true, &c82), "tone out of range (0 to 3)") && c82 == 3, 1, 0);
    check("tone -1: refused with result code 3 (1 = yes)",
          said(meters_harmonics_problem(1, -1, 0, true, true, &c82), "tone out of range (0 to 3)") && c82 == 3, 1, 0);
    check("window 2: refused with result code 3 (1 = yes)",
          said(meters_harmonics_problem(1, 0, 2, true, true, &c82), "window: 0 periods, 1 Hann") && c82 == 3, 1, 0);
    check("on while the meters are off (code 80): refused with result code 1 (1 = yes)",
          said(meters_harmonics_problem(1, 0, 0, true, false, &c82), "meters are off (code 80)") && c82 == 1, 1, 0);
    check("on, tone 3, Hann: accepted (1 = yes)", meters_harmonics_problem(1, 3, 1, true, true, &c82) == nullptr, 1, 0);
    check("off while the meters are off: accepted (1 = yes)",
          meters_harmonics_problem(0, 9, 9, true, false, &c82) == nullptr, 1, 0);
}

static void check_arb_table() {
    std::printf("SRK_TABLE: cycle harmonic, native loop, native one-shot, filter rebuild\n");
    const uint32_t fs = 48000, R = 480;
    Generator staging, g;
    gen_init(&staging, 1, fs);
    gen_init(&g, 1, fs);
    GenCommandQueue* q = new GenCommandQueue;
    gen_commands_init(q, R);
    GfBank b;
    gf_bank_init(&b);
    gf_bank_reset(&b, fs, R);

    // Validation checks
    {
        SourceRequest r = {};
        r.kind = SRK_TABLE;
        r.sub = 0;
        r.channel_mask = 1;
        r.freq = 1000.0;
        r.amplitude = 0.5;
        Source s = {};
        double info = 0.0;
        const char* why = "";
        check("SRK_TABLE without data refused (1 = yes)",
              !gen_commands_build(&staging, &r, R, &s, &info, &why) && said(why, "no table loaded"), 1, 0);
        std::vector<float> two(2, 0.1f);
        r.table_data = two.data();
        r.table_len = 2;
        check("SRK_TABLE cycle of 2 samples refused (1 = yes)",
              !gen_commands_build(&staging, &r, R, &s, &info, &why) && said(why, "cycle table: at least 3 samples"), 1, 0);
        std::vector<float> big(5000, 0.1f);  // any length now (plan Section 57); each frame sums at most 2047 harmonics
        r.table_data = big.data();
        r.table_len = static_cast<uint32_t>(big.size());
        {
            Source t = {};
            check("SRK_TABLE cycle of 5000 samples built (1 = yes)", gen_commands_build(&staging, &r, R, &t, &info, &why),
                  1, 0);
            check("  its harmonics kept, (5000 - 1) / 2", static_cast<double>(t.n_coef), 2499, 0);
            gen_source_release(&t);
        }
        r.sub = 3;
        check("SRK_TABLE sub=3 refused (1 = yes)",
              !gen_commands_build(&staging, &r, R, &s, &info, &why) && said(why, "table play mode out of range"), 1, 0);
    }

    // Cycle mode (sub=0, TABLE_HARMONIC) with phase pi/2: sine table becomes cosine; publishes phase reference;
    // survives a live filter change via GfBank's owned table copy.
    {
        const uint32_t L = 64;
        std::vector<float> tbl(L);
        for (uint32_t i = 0; i < L; ++i) tbl[i] = static_cast<float>(std::sin(2.0 * kPiD * i / L));
        SourceRequest r = {};
        r.kind = SRK_TABLE;
        r.sub = 0;
        r.channel_mask = 1;
        r.freq = 1000.0;
        r.amplitude = 0.5;
        r.fade_s = -1.0;  // no ramp
        r.phase_rad = 0.5 * kPiD;
        r.table_data = tbl.data();
        r.table_len = L;
        Source s = {};
        double info = 0.0;
        const char* why = "";
        check("SRK_TABLE cycle build succeeds (1 = yes)", gen_commands_build(&staging, &r, R, &s, &info, &why), 1, 0);
        GenCommand c = {};
        c.kind = GC_SOURCE_SET;
        c.tone = 0;
        c.source = s;
        gen_commands_post(q, &c);
        gf_bank_started(&b, kGfSourceSlot0 + 0, &r, q);
        // Overwrite caller's vector to confirm GfBank owns its own copy.
        std::fill(tbl.begin(), tbl.end(), 0.0f);
        uint64_t n = 0;
        std::vector<float> y;
        gf_render(q, &g, &n, 1, &y);
        // Frame 0: 0.5 * sin(0 + pi/2) = 0.5; Frame 12 (quarter cycle at 1 kHz / 48 kHz): 0.0.
        check("SRK_TABLE cycle phase pi/2 at frame 0", y[0], 0.5, 1e-5);
        check("SRK_TABLE cycle phase pi/2 at frame 12", y[12], 0.0, 1e-5);
        uint64_t idx0 = 0, ph0 = 0, step = 0;
        check("SRK_TABLE cycle publishes phase reference (1 = yes)",
              gen_commands_source_reference(q, 0, &idx0, &ph0, &step) && step > 0, 1, 0);
        // Apply a 0.5 gain section via gf_bank_apply and verify rebuild uses GfBank's copy.
        double half[5] = {0.5, 0.0, 0.0, 0.0, 0.0};
        int code = 0;
        gf_bank_load_section(&b, kGfSourceSlot0 + 0, 0, 1, half);
        check("SRK_TABLE filter applied (1 = yes)",
              gf_bank_apply(&b, q, &staging, kGfSourceSlot0 + 0, fs, 1, 1, 0, 0, false, true, &code) == nullptr, 1, 0);
        gf_render(q, &g, &n, 4, &y);
        // After cross-fade (4 * 480 frames), peak should be ~0.25 (half of 0.5).
        check("SRK_TABLE filtered peak is 0.25", peak(y, y.size() - 480, y.size()), 0.25, 1e-4);
        // Switch off source and filter.
        GenCommand off = {};
        off.kind = GC_SOURCE_OFF;
        off.tone = 0;
        gen_commands_post(q, &off);
        gf_bank_stopped(&b, kGfSourceSlot0 + 0);
        gf_bank_off(&b, q, &staging, kGfSourceSlot0 + 0, false, true, &code);
        gf_render(q, &g, &n, 3, &y);
    }

    // Native loop (sub=1) and one-shot (sub=2) start from sample 0 even at a non-zero output frame.
    {
        const uint32_t L = 200;
        std::vector<float> ramp_tbl(L);
        for (uint32_t i = 0; i < L; ++i) ramp_tbl[i] = static_cast<float>(i + 1) / static_cast<float>(L);
        uint64_t n = 12345;  // non-zero start index
        // Native loop
        SourceRequest r = {};
        r.kind = SRK_TABLE;
        r.sub = 1;
        r.channel_mask = 1;
        r.amplitude = 0.5;
        r.fade_s = -1.0;
        r.table_data = ramp_tbl.data();
        r.table_len = L;
        Source s = {};
        double info = 0.0;
        const char* why = "";
        check("SRK_TABLE native loop build succeeds (1 = yes)", gen_commands_build(&staging, &r, R, &s, &info, &why), 1, 0);
        GenCommand c = {};
        c.kind = GC_SOURCE_SET;
        c.tone = 1;
        c.source = s;
        gen_commands_post(q, &c);
        std::vector<float> y;
        gf_render(q, &g, &n, 1, &y);  // 480 frames
        check("SRK_TABLE native loop starts at sample 0", y[0], 0.5 * ramp_tbl[0], 1e-6);
        check("SRK_TABLE native loop wraps at L", y[L], 0.5 * ramp_tbl[0], 1e-6);
        check("SRK_TABLE native loop sample L-1", y[L - 1], 0.5 * ramp_tbl[L - 1], 1e-6);
        GenCommand off = {};
        off.kind = GC_SOURCE_OFF;
        off.tone = 1;
        gen_commands_post(q, &off);
        gf_render(q, &g, &n, 2, &y);

        // Native one-shot (sub=2): plays L samples from sample 0, then silence and clears slot_playing.
        r.sub = 2;
        check("SRK_TABLE native one-shot build succeeds (1 = yes)",
              gen_commands_build(&staging, &r, R, &s, &info, &why), 1, 0);
        c.tone = 2;
        c.source = s;
        gen_commands_post(q, &c);
        y.clear();
        gf_render(q, &g, &n, 1, &y);  // 480 frames (> L=200)
        check("SRK_TABLE one-shot sample 0", y[0], 0.5 * ramp_tbl[0], 1e-6);
        check("SRK_TABLE one-shot sample L-1", y[L - 1], 0.5 * ramp_tbl[L - 1], 1e-6);
        check("SRK_TABLE one-shot silent after L", peak(y, L, y.size()), 0.0, 0.0);
        gf_render(q, &g, &n, 1, &y);  // collect removes the ended source
        check("SRK_TABLE one-shot clears slot_playing (1 = yes)",
              (q->slot_playing.load() & (1u << 2)) == 0, 1, 0);
    }

    gen_commands_free(q);
    delete q;
    gen_free(&g);
    gen_free(&staging);
    gf_bank_free(&b);
}

// The streaming source (SRC_STREAM, SRK_STREAM; playback.h, Section 48.2): a playback ring in process memory standing
// in for the client's mapping, written between blocks as the gateway's feeder writes it, and rendered block by block as
// output_render renders it.
struct StreamRig {
    Block mem;
    PlaybackView view;
    std::vector<float> src;  // the client's frames (interleaved), written in order
    uint64_t written = 0;    // frames of src written so far
};

static void stream_rig(StreamRig* r, uint64_t capacity, uint32_t channels, uint32_t fs) {
    const uint64_t bytes = playback_bytes(capacity, channels);
    r->mem = block_alloc(bytes);
    std::memset(r->mem.p, 0, bytes);
    r->view.map = SharedMapping{};
    playback_init(r->mem.p, bytes, capacity, channels, fs, &r->view.ring);
    Ring check_view;
    check("the client's header is accepted (1 = yes)", playback_attach(r->mem.p, bytes, &check_view) == nullptr, 1, 0);
    r->view.hdr = static_cast<PlaybackHeader*>(r->mem.p);
    for (uint32_t c = 0; c < channels; ++c) playback_set_mask(r->view.hdr, c, 1u << c);  // channel c on output c + 1
    r->view.users.store(0);
    r->view.open_id = 1;
    r->view.slot = 0;
}

// Write as many of the client's frames as the ring has room for, at most `most`.
static uint64_t stream_feed(StreamRig* r, uint64_t most = UINT64_MAX) {
    const uint32_t C = r->view.ring.channels;
    const uint64_t left = r->src.size() / C - r->written;
    uint64_t n = std::min({ring_space(&r->view.ring), left, most});
    if (n == 0) return 0;
    ring_write(&r->view.ring, r->src.data() + r->written * C, n);
    r->written += n;
    return n;
}

static void stream_blocks(GenCommandQueue* q, Generator* g, uint64_t* n, uint32_t blocks, std::vector<float>* out,
                          StreamRig* feed = nullptr) {
    const uint32_t C = g->channels;
    std::vector<float> buf(480 * C);
    for (uint32_t b = 0; b < blocks; ++b) {
        if (feed != nullptr) stream_feed(feed);
        gen_commands_apply(q, g, *n);
        gen_render(g, *n, 480, buf.data());
        out->insert(out->end(), buf.begin(), buf.end());
        *n += 480;
        gen_commands_reclaim(q);
    }
}

static bool stream_start(GenCommandQueue* q, Generator* staging, StreamRig* r, uint32_t mask, double gain,
                         double fade_s, const char** why) {
    SourceRequest sr = {};
    sr.kind = SRK_STREAM;
    sr.channel_mask = mask;
    sr.amplitude = gain;
    sr.fade_s = fade_s;
    sr.play = &r->view;
    Source s = {};
    double info = 0.0;
    if (!gen_commands_build(staging, &sr, 480, &s, &info, why)) return false;
    s.play->users.fetch_add(1);  // as engine_main.cpp does after the build
    GenCommand c = {};
    c.kind = GC_SOURCE_SET;
    c.tone = 0;
    c.source = s;
    if (!gen_commands_post(q, &c)) {
        gen_source_release(&c.source);
        return false;
    }
    return true;
}

static void check_stream() {
    std::printf("SRK_STREAM: exact frames through the ring, pause, underrun, flush, gain, end of file, stereo\n");
    const uint32_t fs = 48000, R = 480;
    const double kSine = 2.0 * kPiD * 1000.0 / fs;
    {  // refusals
        Generator staging;
        gen_init(&staging, 1, fs);
        SourceRequest sr = {};
        sr.kind = SRK_STREAM;
        sr.channel_mask = 1;
        sr.amplitude = 1.0;
        Source s = {};
        double info = 0.0;
        const char* why = "";
        check("a stream without a ring is refused (1 = yes)",
              !gen_commands_build(&staging, &sr, R, &s, &info, &why) && said(why, "no stream opened"), 1, 0);
        gen_free(&staging);
    }
    // one channel, no ramp at the start, gain 1: every output frame is the client's frame, through 3 ring lengths
    {
        Generator staging, g;
        gen_init(&staging, 1, fs);
        gen_init(&g, 1, fs);
        GenCommandQueue* q = new GenCommandQueue;
        gen_commands_init(q, R);
        StreamRig rig;
        stream_rig(&rig, 1u << 14, 1, fs);
        const uint64_t total = 200000;
        rig.src.resize(total);
        for (uint64_t k = 0; k < total; ++k)  // distinct values, so that a frame read twice or skipped shows
            rig.src[k] = static_cast<float>(0.5 * std::sin(kSine * k) + 1e-6 * static_cast<double>(k % 97));
        stream_feed(&rig);
        const char* why = "";
        check("the stream source starts (1 = yes)", stream_start(q, &staging, &rig, 1, 1.0, -1.0, &why), 1, 0);
        check("its view has one user", rig.view.users.load(), 1, 0);
        uint64_t n = 0;
        std::vector<float> y;
        stream_blocks(q, &g, &n, 100, &y, &rig);  // 48000 frames > 3 ring lengths
        const uint64_t s0 = rig.view.hdr->start_index.load();
        check("the first frame plays at the source's start (output index 0)", static_cast<double>(s0), 0, 0);
        double worst = 0.0;
        for (uint64_t i = 0; i < y.size(); ++i) worst = std::max(worst, std::fabs(double{y[i]} - rig.src[i]));
        check("every frame of 48000 equals the client's frame (largest difference)", worst, 0.0, 0.0);
        check("the read count is the frames played", static_cast<double>(rig.view.ring.counts->read_count.load()),
              static_cast<double>(y.size()), 0);
        check("state: playing", rig.view.hdr->state.load(), PLAY_PLAYING, 0);
        check("no underrun with the ring kept full", static_cast<double>(rig.view.hdr->underruns.load()), 0, 0);

        // pause: a ramp of R frames, then nothing read; play again: the frames go on where they stopped
        rig.view.hdr->command.store(PLAY_PAUSE);
        const uint64_t before = rig.view.ring.counts->read_count.load();
        std::vector<float> p;
        stream_blocks(q, &g, &n, 4, &p, &rig);
        const uint64_t paused_at = rig.view.ring.counts->read_count.load();
        check("a pause reads the ramp's frames, then none", static_cast<double>(paused_at - before), R, 0);
        check("state: paused", rig.view.hdr->state.load(), PLAY_PAUSED, 0);
        check("silent after the ramp (peak of the last 3 blocks)", peak(p, R, p.size()), 0.0, 0.0);
        check("the ramp out has no click (largest step; a 1 kHz sine of 0.5 steps 0.065)", largest_step(p, 0, R + 2),
              0.0, 0.07);
        rig.view.hdr->command.store(PLAY_RUN);
        std::vector<float> resumed;
        stream_blocks(q, &g, &n, 4, &resumed, &rig);
        check("play again: the ramp in has no click (largest step)", largest_step(resumed, 0, 2 * R), 0.0, 0.07);
        check("after the ramp in, the next frames are the client's, in order (difference at the 2nd block)",
              std::fabs(double{resumed[R]} - rig.src[paused_at + R]), 0.0, 0.0);
        check("state: playing again", rig.view.hdr->state.load(), PLAY_PLAYING, 0);

        // underrun: the client stops writing; the ring runs low, the stream ramps out before it runs dry
        std::vector<float> dry;
        stream_blocks(q, &g, &n, 60, &dry);  // up to 28800 frames without a write: the ring holds 16384
        check("the ring running low counts one underrun", static_cast<double>(rig.view.hdr->underruns.load()), 1, 0);
        check("state: starved", rig.view.hdr->state.load(), PLAY_STARVED, 0);
        check("no frame was played as a gap (the ramp came first)",
              static_cast<double>(rig.view.hdr->starved_frames.load()), 0, 0);
        check("the ramp out on running low has no click (largest step)", largest_step(dry, 0, dry.size()), 0.0, 0.07);
        const uint64_t left = rig.view.ring.counts->write_count.load() - rig.view.ring.counts->read_count.load();
        check("frames are left in the ring for the ramp (fewer than a block and a ramp)",
              left < 2u * R ? 1 : 0, 1, 0);
        std::vector<float> back;
        stream_blocks(q, &g, &n, 4, &back, &rig);  // the client writes again
        check("writing again resumes it: state playing", rig.view.hdr->state.load(), PLAY_PLAYING, 0);
        check("... without a click (largest step)", largest_step(back, 0, back.size()), 0.0, 0.07);

        // flush (a seek): ramp out, the ring emptied once silent, then the new position's frames play
        rig.view.hdr->flush_request.store(1);
        std::vector<float> f;
        stream_blocks(q, &g, &n, 2, &f);  // the client waits for the flush before writing
        check("the flush is done once silent", static_cast<double>(rig.view.hdr->flush_done.load()), 1, 0);
        check("the ring is empty after the flush",
              static_cast<double>(rig.view.ring.counts->write_count.load() - rig.view.ring.counts->read_count.load()),
              0, 0);
        check("state after the flush: waiting for frames (starved)", rig.view.hdr->state.load(), PLAY_STARVED, 0);
        const uint64_t mark = rig.view.ring.counts->read_count.load();
        std::vector<float> fresh(8192);
        for (size_t k = 0; k < fresh.size(); ++k) fresh[k] = 0.25f;
        ring_write(&rig.view.ring, fresh.data(), fresh.size());
        std::vector<float> after;
        stream_blocks(q, &g, &n, 8, &after);
        check("the new position's frames play after their ramp in (value at the 3rd block)", after[2 * R], 0.25, 0.0);
        check("frames read since the flush", static_cast<double>(rig.view.ring.counts->read_count.load() - mark),
              8 * R, 0);
        check("the low-water mark after a flush counts no underrun",
              static_cast<double>(rig.view.hdr->underruns.load()), 1, 0);

        // the client's gain: 0.5, reached linearly over one block
        playback_set_gain(rig.view.hdr, 0, 0.5f);
        std::vector<float> half;
        stream_blocks(q, &g, &n, 2, &half);
        check("gain 0.5: the second block plays 0.125", half[R + 10], 0.125, 0.0);
        check("... reached over the first block (its last frame)", half[R - 1], 0.125, 1e-7);

        // the end of the file: the last frames play, then the source ends and its view loses its user
        std::vector<float> tail(1000, -0.25f);
        ring_write(&rig.view.ring, tail.data(), tail.size());
        rig.view.hdr->eof.store(playback_eof_mark(1));  // written after the flush above
        std::vector<float> end;
        stream_blocks(q, &g, &n, 12, &end);
        check("state: ended", rig.view.hdr->state.load(), PLAY_ENDED, 0);
        check("every frame was read",
              static_cast<double>(rig.view.ring.counts->write_count.load() - rig.view.ring.counts->read_count.load()),
              0, 0);
        check("the source has ended: its slot no longer plays (1 = yes)", (q->slot_playing.load() & 1u) == 0, 1, 0);
        check("its view has no user left", rig.view.users.load(), 0, 0);
        check("the end of the file is no underrun", static_cast<double>(rig.view.hdr->underruns.load()), 1, 0);
        gen_commands_free(q);
        delete q;
        gen_free(&g);
        gen_free(&staging);
        block_free(&rig.mem);
    }
    // A seek while the file's end is in the ring (race_audit.md, RACE-1): the end of file was written before the seek,
    // and the client clears it only once it sees the flush done, which can be several blocks later (it polls every
    // 2 ms, about 15.6 ms on Windows). The playback must not end in between; the new position's frames then play, and
    // the end of file written after the seek's flush ends it.
    {
        Generator staging, g;
        gen_init(&staging, 1, fs);
        gen_init(&g, 1, fs);
        GenCommandQueue* q = new GenCommandQueue;
        gen_commands_init(q, R);
        StreamRig rig;
        stream_rig(&rig, 1u << 13, 1, fs);
        rig.src.assign(2000, 0.5f);  // a short file: all of it in the ring
        stream_feed(&rig);
        rig.view.hdr->eof.store(playback_eof_mark(0));
        const char* why = "";
        check("RACE-1: a short file's stream starts (1 = yes)", stream_start(q, &staging, &rig, 1, 1.0, -1.0, &why), 1,
              0);
        uint64_t n = 0;
        std::vector<float> y;
        stream_blocks(q, &g, &n, 2, &y);  // 960 of its 2000 frames
        check("RACE-1: state: playing", rig.view.hdr->state.load(), PLAY_PLAYING, 0);
        rig.view.hdr->flush_request.store(1);  // the seek; eof stays as it was until the client sees the flush done
        stream_blocks(q, &g, &n, 6, &y);       // the ramp out and the flush, then 5 blocks
        check("RACE-1: the flush is done", static_cast<double>(rig.view.hdr->flush_done.load()), 1, 0);
        check("RACE-1: the ring is empty after it",
              static_cast<double>(rig.view.ring.counts->write_count.load() - rig.view.ring.counts->read_count.load()),
              0, 0);
        check("RACE-1: 5 blocks with the old end of file still set: waiting for frames (starved), not ended",
              rig.view.hdr->state.load(), PLAY_STARVED, 0);
        check("RACE-1: the source still plays (1 = yes)", (q->slot_playing.load() & 1u) != 0, 1, 0);
        rig.view.hdr->eof.store(0);  // the client: the old end of file cleared, the new position's frames, the new end
        std::vector<float> fresh(2000, -0.25f);
        ring_write(&rig.view.ring, fresh.data(), fresh.size());
        rig.view.hdr->eof.store(playback_eof_mark(1));
        std::vector<float> after;
        stream_blocks(q, &g, &n, 10, &after);
        check("RACE-1: the new position's frames play after their ramp in (value at the 3rd block)", after[2 * R],
              -0.25, 0.0);
        check("RACE-1: the end of file written after the seek's flush ends it", rig.view.hdr->state.load(), PLAY_ENDED,
              0);
        check("RACE-1: its slot no longer plays (1 = yes)", (q->slot_playing.load() & 1u) == 0, 1, 0);
        check("RACE-1: its view has no user left", rig.view.users.load(), 0, 0);
        check("RACE-1: no underrun and no frame played as a gap",
              static_cast<double>(rig.view.hdr->underruns.load() + rig.view.hdr->starved_frames.load()), 0, 0);
        gen_commands_free(q);
        delete q;
        gen_free(&g);
        gen_free(&staging);
        block_free(&rig.mem);
    }
    // two channels, each on the outputs its header entry gives (outputs 2 and 3), then channel 1 moved to output 1 while
    // it plays: faded over one block, out on output 2 and in on output 1
    {
        Generator staging, g;
        gen_init(&staging, 3, fs);
        gen_init(&g, 3, fs);
        GenCommandQueue* q = new GenCommandQueue;
        gen_commands_init(q, R);
        StreamRig rig;
        stream_rig(&rig, 1u << 13, 2, fs);
        const uint64_t frames = 4800;
        rig.src.resize(2 * frames);
        for (uint64_t k = 0; k < frames; ++k) {
            rig.src[2 * k] = static_cast<float>(0.3 * std::sin(kSine * k));
            rig.src[2 * k + 1] = static_cast<float>(-0.2 * std::cos(kSine * k));
        }
        stream_feed(&rig);
        rig.view.hdr->eof.store(playback_eof_mark(0));
        playback_set_mask(rig.view.hdr, 0, 0b010);
        playback_set_mask(rig.view.hdr, 1, 0b100);
        const char* why = "";
        check("a two-channel stream on outputs 2 and 3 starts (1 = yes)",
              stream_start(q, &staging, &rig, 0b111, 1.0, -1.0, &why), 1, 0);
        uint64_t n = 0;
        std::vector<float> y;
        stream_blocks(q, &g, &n, 4, &y);  // frames 0 .. 1919 as routed at the start
        playback_set_mask(rig.view.hdr, 0, 0b001);
        stream_blocks(q, &g, &n, 8, &y);  // the 5th block fades, then channel 1 is on output 1
        const uint64_t f0 = 4 * R, f1 = 5 * R;
        double w1 = 0.0, w2 = 0.0, w0 = 0.0, fade = 0.0, after0 = 0.0, after1 = 0.0;
        for (uint64_t k = 0; k < frames; ++k) {
            const double c1 = rig.src[2 * k], c2 = rig.src[2 * k + 1];
            const double o1 = y[3 * k], o2 = y[3 * k + 1], o3 = y[3 * k + 2];
            w2 = std::max(w2, std::fabs(o3 - c2));
            if (k < f0) {
                w0 = std::max(w0, std::fabs(o1));
                w1 = std::max(w1, std::fabs(o2 - c1));
            } else if (k < f1) {
                const double w = static_cast<double>(k - f0 + 1) / R;
                fade = std::max({fade, std::fabs(o1 - c1 * w), std::fabs(o2 - c1 * (1.0 - w))});
            } else {
                after0 = std::max(after0, std::fabs(o1 - c1));
                after1 = std::max(after1, std::fabs(o2));
            }
        }
        check("before the change: output 1 silent", w0, 0.0, 0.0);
        check("before the change: output 2 is channel 1 exactly (largest difference)", w1, 0.0, 0.0);
        check("output 3 is channel 2 exactly throughout (largest difference)", w2, 0.0, 0.0);
        check("the change fades channel 1 in on output 1 and out on output 2 over one block (largest error)", fade,
              0.0, 1e-7);
        check("after the change: output 1 is channel 1 exactly", after0, 0.0, 0.0);
        check("after the change: output 2 silent", after1, 0.0, 0.0);
        check("its view has no user once it ended", rig.view.users.load(), 0, 0);
        gen_commands_free(q);
        delete q;
        gen_free(&g);
        gen_free(&staging);
        block_free(&rig.mem);
    }
}

// A multitone held at the level limit by the peak of its tones' sum (gen_hold_multitone; framework_plan.md, Section
// 123): the sum of the amplitudes is the peak, every tone is scaled alike, and an excess within the gateway's rounding
// is held without a word.
static void check_multitone_hold() {
    std::printf("a multitone held at the level limit by the peak of its tones' sum\n");
    double before = 0.0, after = 0.0;
    double smpte[2] = {0.8, 0.2};  // SMPTE 4:1 at 0 dBFS, the limit 0 dBFS
    bool held = gen_hold_multitone(smpte, 2, 1.0, &before, &after);
    check("4:1 pair at the limit: the sum asked for", before, 1.0, 1e-15);
    check("  played as asked (sum)", after, 1.0, 1e-15);
    check("  not reported held (1 = held)", held ? 1.0 : 0.0, 0.0, 0.0);
    check("  the lower tone unchanged", smpte[0], 0.8, 0.0);
    double three[3] = {0.5, 0.5, 0.5};  // three tones of -6.02 dBFS each against a limit of -6.02 dBFS
    held = gen_hold_multitone(three, 3, 0.5, &before, &after);
    check("three tones of 0.5 against a limit of 0.5: the sum asked for", before, 1.5, 1e-15);
    check("  held at the limit (sum)", after, 0.5, 1e-15);
    check("  reported held (1 = held)", held ? 1.0 : 0.0, 1.0, 0.0);
    check("  each tone a third of the limit", three[2], 0.5 / 3.0, 1e-15);
    double rounded[2] = {0.400002, 0.600001};  // 3e-6 over the limit: the gateway's rounding
    held = gen_hold_multitone(rounded, 2, 1.0, &before, &after);
    check("a sum 3e-6 over the limit: played at the limit (sum)", after, 1.0, 1e-15);
    check("  not reported held (1 = held)", held ? 1.0 : 0.0, 0.0, 0.0);
    check("  the tones' ratio kept", rounded[1] / rounded[0], 0.600001 / 0.400002, 1e-12);
    double negative[2] = {-0.1, 0.3};  // a negative amplitude is left for the build to refuse
    held = gen_hold_multitone(negative, 2, 0.2, &before, &after);
    check("a negative amplitude left out of the sum: the sum asked for", before, 0.3, 1e-15);
    check("  the negative amplitude untouched", negative[0], -0.1, 0.0);
    check("  the other held at the limit", negative[1], 0.2, 1e-15);
}

// The longest period of a periodic noise or a multitone (framework_plan.md, Section 147.5, fix B): 2^25 and 2^31,
// which asked 16 GiB before the bound (Eq. 530), are refused before any table is built, with a reason that fits the
// 63 characters of a command's reply; 4096 is built as before.
static void check_period_limit() {
    std::printf("the periodic sources' longest period\n");
    Generator staging;
    gen_init(&staging, 1, 48000);
    for (uint32_t kind : {static_cast<uint32_t>(SRK_PERIODIC_NOISE), static_cast<uint32_t>(SRK_MULTITONE)}) {
        const char* name = kind == SRK_PERIODIC_NOISE ? "periodic noise" : "multitone";
        for (uint32_t period : {1u << 25, 1u << 31, 4096u}) {
            SourceRequest r = {};
            r.kind = kind;
            r.channel_mask = 1;
            r.seed = 1;
            r.amplitude = 0.1;
            r.period = period;
            if (kind == SRK_PERIODIC_NOISE) {
                r.freq = 100.0;
                r.freq2 = 1000.0;
            } else {
                r.sub = PHASES_SCHROEDER;
                r.n_tones = 1;
                r.tone_freq[0] = 1000.0;
                r.tone_amp[0] = 0.1;
            }
            Source s;
            double info = 0;
            const char* why = "";
            const bool built = gen_commands_build(&staging, &r, 480, &s, &info, &why);
            if (built) gen_source_release(&s);
            const bool want = period <= kMaxPeriod;
            const std::string what = std::string(name) + ", period " + std::to_string(period) + ": " +
                                     (want ? "built (1 = yes)" : "refused, naming 2^24 in 63 characters (1 = yes)");
            check(what.c_str(),
                  want ? built : !built && std::strstr(why, "2^24") != nullptr && std::strlen(why) <= 63, 1, 0);
        }
    }
    gen_free(&staging);
}

// A periodic noise's band with nothing to fill: no bin of the period in the band, or, for the speech spectrum, none of
// the band's bins in the seven octaves, 89.1 Hz to 11.22 kHz (framework_plan.md, Section 106.9). Each is refused with
// its reason in at most 63 characters, where the build once said "no room for another source"; a band that holds such
// bins is built.
static void check_noise_band() {
    std::printf("the periodic noise's band with nothing to fill\n");
    Generator staging;
    gen_init(&staging, 1, 48000);
    const char* empty = "band holds no bin of the period";
    const char* outside = "band holds no bin in the STI octaves, 89.1 Hz to 11.22 kHz";
    struct Case {
        const char* what;
        uint32_t sub, period;
        double lo, hi;
        const char* reason;  // nullptr: built
    };
    // At 48 kHz a period of 16 frames has its bins 3 kHz apart, so 100 to 1000 Hz and 100 to 2000 Hz hold none, and
    // one of 4096 frames 11.72 Hz apart, so 0 to 10 Hz holds only DC, which no noise fills. At 65 536 frames, 0.73 Hz
    // apart, 20 to 80 Hz lies below the 125 Hz octave's lower edge, 89.1 Hz, and 12 to 20 kHz above the 8 kHz octave's
    // upper edge, 11.22 kHz, while 80 to 100 Hz reaches into the 125 Hz octave with its bins 122 to 136
    // (scripts_archive/noise_band_refusal/noise_band_refusal_numbers.py).
    const Case cases[] = {
        {"white noise, period 16, 100 to 1000 Hz", 0, 16, 100.0, 1000.0, empty},
        {"pink noise, period 4096, 0 to 10 Hz", 1, 4096, 0.0, 10.0, empty},
        {"speech noise, period 16, 100 to 2000 Hz", 2, 16, 100.0, 2000.0, empty},
        {"speech noise, period 65536, 20 to 80 Hz", 2, 65536, 20.0, 80.0, outside},
        {"speech noise, period 65536, 12 to 20 kHz", 2, 65536, 12000.0, 20000.0, outside},
        {"speech noise, period 65536, 80 to 100 Hz", 2, 65536, 80.0, 100.0, nullptr},
        {"speech noise, period 65536, 20 Hz to 20 kHz", 2, 65536, 20.0, 20000.0, nullptr},
    };
    for (const Case& c : cases) {
        SourceRequest r = {};
        r.kind = SRK_PERIODIC_NOISE;
        r.sub = c.sub;
        r.channel_mask = 1;
        r.seed = 1;
        r.amplitude = 0.1;
        r.period = c.period;
        r.freq = c.lo;
        r.freq2 = c.hi;
        Source s;
        double info = 0;
        const char* why = "";
        const bool built = gen_commands_build(&staging, &r, 480, &s, &info, &why);
        if (built) gen_source_release(&s);
        const std::string what =
            std::string(c.what) + (c.reason ? ": refused, saying why in 63 characters (1 = yes)" : ": built (1 = yes)");
        check(what.c_str(), c.reason ? !built && said(why, c.reason) && std::strlen(why) <= 63 : built, 1, 0);
    }
    gen_free(&staging);
}

int main() {
    std::printf("checks of the command path\n");
    check_layout();
    check_ring();
    check_abandoned();
    check_lost_result();
    check_clients();
    check_tones();
    check_sources();
    check_stop_wins();
    check_posted_playing();
    check_posted_tones();
    check_no_ramp();
    check_coherence();
    check_knob_step();
    check_gen_filter_commands();
    check_harmonics_command();
    check_arb_table();
    check_stream();
    check_multitone_hold();
    check_period_limit();
    check_noise_band();
    std::printf("%d checks, %d failed\n", g_checks, g_failures);
    std::printf("%s\n", g_failures ? "SOME CHECKS FAILED" : "all checks passed");
    return g_failures ? 1 : 0;
}
