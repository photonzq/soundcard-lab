// Plain check runner for the command path (notes/framework/interfaces.md, Sections 4 to 6): the command ring with
// several clients, abandoned records, the client table, and tone changes applied by the render thread. Each check
// prints its value, reference, error and tolerance; the program returns 1 if any check fails.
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

static int g_failures = 0;
static const double kPiD = 3.14159265358979323846;

static void check(const char* name, double value, double reference, double tolerance) {
    double error = std::fabs(value - reference);
    bool ok = error <= tolerance;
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
    check("command record (bytes)", sizeof(CommandRecord), 256, 0);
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
    std::atomic<int> wrong{0}, timeouts{0};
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
    render_blocks(&q, &g, &n, 20, &x);
    gen_commands_reclaim(&q);
    gen_commands_free(&q);
    gen_free(&g);
    gen_free(&staging);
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
    for (int b = 0; b < 10; ++b) {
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
    for (int b = 0; b < 10; ++b) {
        gen_commands_apply(&q, &g, n);
        gen_render(&g, n, 480, buf.data());
        for (uint32_t i = 0; i < 480; ++i) largest = std::fmax(largest, std::fabs(double{buf[2 * i]} - buf[2 * i + 1]));
        n += 480;
    }
    check("two square waves started 2400 frames apart agree sample by sample (largest difference)", largest, 0, 1e-7);
    gen_free(&g);
    gen_free(&staging);
}

int main() {
    std::printf("checks of the command path\n");
    check_layout();
    check_ring();
    check_abandoned();
    check_clients();
    check_tones();
    check_sources();
    check_no_ramp();
    check_coherence();
    std::printf("%s\n", g_failures ? "SOME CHECKS FAILED" : "all checks passed");
    return g_failures ? 1 : 0;
}
