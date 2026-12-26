// Plain check runner for the pass-through and the control outputs (framework plan, Section 30; interfaces.md,
// Section 23). A software loopback in memory: a capture stream that the check writes packet by packet, and the render
// path (output_render) with a pass-through source, rendering block by block in between. Each check prints its value,
// reference, error and tolerance; the program returns 1 if any check fails.
//
// The input frames are distinct values (a hash of the index and the channel), so that an output frame that equals
// the gain times input frame n_out - L, exactly, shows the offset to the frame.
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <new>
#include <thread>
#include <vector>

#include "block_log.h"
#include "events.h"
#include "feedback.h"
#include "gen_commands.h"
#include "generator.h"
#include "output.h"
#include "passthrough.h"
#include "ring.h"
#include "shm_layout.h"

static int g_failures = 0;

static void check(const char* name, double value, double reference, double tolerance) {
    const double error = std::fabs(value - reference);
    const bool ok = error <= tolerance;
    if (!ok) ++g_failures;
    std::printf("  %s %s: value %.9g, reference %.9g, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL", name, value,
                reference, error, tolerance);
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

struct TestStream {
    Block mem;
    StreamViews v;
};
static bool test_stream(TestStream* t, uint64_t capacity, uint32_t channels, uint64_t largest, uint64_t blocks,
                        uint32_t rate) {
    StreamLayout L = stream_layout(capacity, channels, blocks);
    t->mem = block_alloc(L.total_bytes);
    return stream_init(t->mem.p, t->mem.bytes, 1, rate, channels, capacity, largest, blocks, &t->v);
}

// A distinct input value for frame n of channel c, in [-0.5, 0.5).
static float input_value(uint64_t n, uint32_t c) {
    uint64_t h = (n + 1) * 0x9E3779B97F4A7C15ull ^ (static_cast<uint64_t>(c) + 1) * 0xC2B2AE3D27D4EB4Full;
    h ^= h >> 29;
    h *= 0xBF58476D1CE4E5B9ull;
    h ^= h >> 32;
    return static_cast<float>(static_cast<double>(h >> 40) / 16777216.0 - 0.5);
}

// The software loopback: a 2-channel input stream, a 2-channel output, a generator and the pass-through.
struct Sim {
    static constexpr uint32_t C = 2;
    static constexpr uint64_t P = 480;  // capture packet
    static constexpr uint64_t B = 480;  // render block
    double fs = 48000.0;
    TestStream in, out;
    Block ctl_mem;
    ControlViews cv;
    Generator gen;
    Output o;
    PassThrough pass;
    PassInput* pin = nullptr;
    uint64_t w = 0;      // input frames written
    uint64_t n_out = 0;  // next output index
    std::vector<float> buf;
};

static bool sim_init(Sim* s, uint32_t in_rate, double margin_s, double latency_s, uint32_t ramp_max) {
    if (!test_stream(&s->in, 1u << 20, Sim::C, 4096, 1u << 14, in_rate)) return false;
    if (!test_stream(&s->out, 1u << 20, Sim::C, 4096, 1u << 14, 48000)) return false;
    ControlLayout L = control_layout(1u << 14);
    s->ctl_mem = block_alloc(L.total_bytes);
    if (!control_init(s->ctl_mem.p, s->ctl_mem.bytes, 1u << 14, 1, 0, 100, &s->cv)) return false;
    gen_init(&s->gen, Sim::C, 48000);
    if (!output_init(&s->o, &s->out.v.ring, &s->out.v.blocks, &s->cv.events, 1, Sim::C, 48000, 4096, &s->gen, 0.0))
        return false;
    pass_init(&s->pass);
    PassConfig c = {margin_s, latency_s, 0.0, ramp_max};
    pass_configure(&s->pass, &c);
    s->o.pass = &s->pass;
    s->pin = pass_input_make(&s->in.v, nullptr, Sim::C, in_rate, 48000);
    PassInput* old = nullptr;
    pass_swap_input(&s->pass, s->pin, false, 0, &old);
    s->buf.resize(8192 * Sim::C);
    return s->pin != nullptr;
}

static void sim_free(Sim* s) {
    PassInput* old = nullptr;
    pass_swap_input(&s->pass, nullptr, false, 0, &old);
    pass_input_free(old);
    output_free(&s->o);
    gen_free(&s->gen);
    block_free(&s->in.mem);
    block_free(&s->out.mem);
    block_free(&s->ctl_mem);
}

static void capture(Sim* s, uint64_t frames, uint32_t flags = 0) {
    for (uint64_t k = 0; k < frames; ++k)
        for (uint32_t c = 0; c < Sim::C; ++c) s->buf[k * Sim::C + c] = input_value(s->w + k, c);
    BlockRecord rec = {s->w, s->w, 1, static_cast<uint32_t>(frames), flags};
    blocks_append(&s->in.v.blocks, &rec);
    ring_write(&s->in.v.ring, s->buf.data(), frames);
    s->w += frames;
}

static void capture_gap(Sim* s, uint64_t frames) {
    BlockRecord rec = {s->w, 0, 0, static_cast<uint32_t>(frames), BLK_GAP};
    blocks_append(&s->in.v.blocks, &rec);
    ring_write_zeros(&s->in.v.ring, frames);
    s->w += frames;
}

// Render one block; returns the need n0 + B - w seen at this block (the quantity whose largest value sets L).
static int64_t render(Sim* s) {
    const int64_t need = static_cast<int64_t>(s->n_out + Sim::B) - static_cast<int64_t>(s->w);
    output_render(&s->o, static_cast<uint32_t>(Sim::B), s->n_out, 0, 0);
    s->n_out += Sim::B;
    return need;
}

static float out_value(const Sim* s, uint64_t m, uint32_t c) { return ring_frame(&s->out.v.ring, m)[c]; }

static int count_events(const Sim* s, uint32_t code, uint64_t* first_index, uint64_t* first_arg0) {
    int n = 0;
    const uint64_t cnt = event_count(&s->cv.events);
    for (uint64_t i = 0; i < cnt; ++i) {
        EventData e;
        if (!event_read(&s->cv.events, i, &e) || e.code != code) continue;
        if (n == 0) {
            if (first_index) *first_index = e.index;
            if (first_arg0) *first_arg0 = e.arg0;
        }
        ++n;
    }
    return n;
}

// The reference output of frame m for gain g when only gate weight wd applies (both ramps reproduced as the render
// thread computes them: the ramp-out weight first as a float, then times the ramp-in weight).
static float ref_out(double g, double w_out, double w_in, float x) {
    const float gate = static_cast<float>(static_cast<double>(static_cast<float>(w_out)) * w_in);
    return static_cast<float>(g * (1.0 * gate) * x);
}

// ---- the offset, the exact copy, a gap, a break and a late capture -----------------------------------------------------

static void check_loopback() {
    std::printf("software loopback: offset, exact copy, gap, break, late capture\n");
    Sim s;
    if (!sim_init(&s, 48000, 0.002, 0.0, 48)) {
        check("set-up", 0, 1, 0);
        return;
    }
    const double gain = 0.5;
    const uint32_t R = 48;        // min(margin 96 frames, ramp_max 48)
    const int64_t m = 96;
    // The output runs ahead of the input: four blocks before the first packet, as a queue would.
    for (int j = 0; j < 4; ++j) render(&s);
    const uint64_t start = s.n_out;
    const int p = gen_add_pass(&s.gen, 0x3u, 0, PASS_RAW, gain, start, UINT64_MAX, 0);
    check("the pass-through source is added", p >= 0 ? 1 : 0, 1, 0);
    // One second and more of packets and blocks, with jitter: every fifth step the capture runs one packet late.
    int64_t least = INT64_MIN;
    bool late = false;
    for (int j = 0; j < 160; ++j) {
        if (j % 5 == 3) {
            late = true;
        } else {
            capture(&s, Sim::P);
            if (late) capture(&s, Sim::P);
            late = false;
        }
        const uint64_t n0 = s.n_out;
        const int64_t need = render(&s);
        if (n0 + Sim::B <= start + 48000 && need > least) least = need;  // the blocks of the measuring second
    }
    PassStatus st;
    pass_status(&s.pass, &st);
    check("state after one second: playing (2)", st.state, PASS_PLAYING, 0);
    check("least offset = largest need over the first second (frames)", static_cast<double>(st.least),
          static_cast<double>(least), 0);
    check("L = least + margin (frames)", static_cast<double>(st.L), static_cast<double>(least + m), 0);
    uint64_t ev_index = 0, ev_arg0 = 0;
    check("one offset event", count_events(&s, EV_PASS_OFFSET, &ev_index, &ev_arg0), 1, 0);
    check("the offset event carries L", static_cast<double>(static_cast<int64_t>(ev_arg0)),
          static_cast<double>(st.L), 0);
    const int64_t L = st.L;
    // silence while measuring
    double largest = 0.0;
    for (uint64_t k = start; k < ev_index; ++k)
        for (uint32_t c = 0; c < Sim::C; ++c) largest = std::fmax(largest, std::fabs(out_value(&s, k, c)));
    check("silence while measuring (largest |output|)", largest, 0.0, 0.0);
    // exact copy after the ramp-in: output m = gain * input (m - L), channel 0 on both outputs
    double worst = 0.0;
    uint64_t compared = 0;
    for (uint64_t k = ev_index + R; k < s.n_out; ++k) {
        const float x = input_value(static_cast<uint64_t>(static_cast<int64_t>(k) - L), 0);
        const float ref = static_cast<float>(gain * x);
        for (uint32_t c = 0; c < Sim::C; ++c) worst = std::fmax(worst, std::fabs(out_value(&s, k, c) - ref));
        ++compared;
    }
    check("output = gain x input(n - L), exactly (largest difference)", worst, 0.0, 0.0);
    check("frames compared after the ramp-in, more than 0.5 s", compared > 24000 ? 1 : 0, 1, 0);
    // the ramp-in: frame ev_index + d has the weight w(d)
    worst = 0.0;
    for (uint32_t d = 0; d < R; ++d) {
        const uint64_t k = ev_index + d;
        const float x = input_value(static_cast<uint64_t>(static_cast<int64_t>(k) - L), 0);
        worst = std::fmax(worst, std::fabs(out_value(&s, k, 0) - ref_out(gain, 1.0, pass_ramp_weight(d, R), x)));
    }
    check("ramp-in over R frames as raised cosine (largest difference)", worst, 0.0, 0.0);
    check("no missing frames in steady running", static_cast<double>(st.missing), 0.0, 0.0);

    // A gap of 100 frames in the input, 130 frames into a packet's worth: silence at its frames, ramps either side.
    const uint64_t miss0 = st.missing;
    const int ev_miss0 = count_events(&s, EV_PASS_MISSING, nullptr, nullptr);
    capture(&s, 130);
    const uint64_t g0 = s.w;
    capture_gap(&s, 100);
    capture(&s, Sim::P - 230);
    render(&s);
    for (int j = 0; j < 11; ++j) {
        capture(&s, Sim::P);
        render(&s);
    }
    pass_status(&s.pass, &st);
    check("gap: missing frames counted", static_cast<double>(st.missing - miss0), 100.0, 0.0);
    uint64_t ev_gap = 0;
    int k_ev = 0;
    for (uint64_t i = 0, cnt = event_count(&s.cv.events); i < cnt; ++i) {
        EventData e;
        if (event_read(&s.cv.events, i, &e) && e.code == EV_PASS_MISSING && k_ev++ == ev_miss0) ev_gap = e.index;
    }
    check("gap: one missing-frames event", count_events(&s, EV_PASS_MISSING, nullptr, nullptr) - ev_miss0, 1, 0);
    check("gap: the event's output index = first gap frame + L", static_cast<double>(ev_gap),
          static_cast<double>(static_cast<int64_t>(g0) + L), 0);
    largest = 0.0;
    for (uint64_t k = g0 + L; k < g0 + L + 100; ++k) largest = std::fmax(largest, std::fabs(out_value(&s, k, 0)));
    check("gap: silence on its frames (largest |output|)", largest, 0.0, 0.0);
    worst = 0.0;
    for (uint32_t d = 0; d < R; ++d) {
        const uint64_t before = g0 + L - 1 - d, after = g0 + L + 100 + d;
        const float xb = input_value(before - L, 0), xa = input_value(after - L, 0);
        worst = std::fmax(worst, std::fabs(out_value(&s, before, 0) - ref_out(gain, pass_ramp_weight(d, R), 1.0, xb)));
        worst = std::fmax(worst, std::fabs(out_value(&s, after, 0) - ref_out(gain, 1.0, pass_ramp_weight(d, R), xa)));
    }
    check("gap: raised-cosine ramps of R frames before and after (largest difference)", worst, 0.0, 0.0);

    // A break (a discontinuity at a packet's first frame): that frame is cut, with ramps either side.
    const uint64_t b0 = s.w;
    capture(&s, Sim::P, BLK_DISCONTINUITY);
    render(&s);
    for (int j = 0; j < 11; ++j) {
        capture(&s, Sim::P);
        render(&s);
    }
    check("break: its first frame silent", std::fabs(out_value(&s, b0 + L, 0)), 0.0, 0.0);
    worst = 0.0;
    for (uint32_t d = 0; d < R; ++d) {
        const uint64_t before = b0 + L - 1 - d, after = b0 + L + 1 + d;
        worst = std::fmax(worst, std::fabs(out_value(&s, before, 0) -
                                           ref_out(gain, pass_ramp_weight(d, R), 1.0, input_value(before - L, 0))));
        worst = std::fmax(worst, std::fabs(out_value(&s, after, 0) -
                                           ref_out(gain, 1.0, pass_ramp_weight(d, R), input_value(after - L, 0))));
    }
    check("break: ramps either side (largest difference)", worst, 0.0, 0.0);

    // A late capture: three blocks rendered without new packets, then the packets catch up.
    pass_status(&s.pass, &st);
    const uint64_t miss1 = st.missing;
    uint64_t expect = 0;
    const uint64_t late_start = s.n_out;
    for (int j = 0; j < 3; ++j) {
        const int64_t first_in = static_cast<int64_t>(s.n_out) - L;
        const int64_t avail = static_cast<int64_t>(s.w) - first_in;  // frames of this block already there
        expect += avail >= static_cast<int64_t>(Sim::B) ? 0 : static_cast<uint64_t>(static_cast<int64_t>(Sim::B) - (avail > 0 ? avail : 0));
        render(&s);
    }
    for (int j = 0; j < 3; ++j) capture(&s, Sim::P);
    for (int j = 0; j < 12; ++j) {
        capture(&s, Sim::P);
        render(&s);
    }
    pass_status(&s.pass, &st);
    check("late capture: missing frames = frames not arrived when their block was rendered",
          static_cast<double>(st.missing - miss1), static_cast<double>(expect), 0.0);
    check("late capture: some frames were missing", expect > 0 ? 1 : 0, 1, 0);
    worst = 0.0;
    for (uint64_t k = late_start + 3 * Sim::B + R + Sim::B; k < s.n_out; ++k)
        worst = std::fmax(worst, std::fabs(out_value(&s, k, 0) - static_cast<float>(gain * input_value(k - L, 0))));
    check("late capture: exact again after the ramp-in (largest difference)", worst, 0.0, 0.0);
    sim_free(&s);
}

// ---- render between publication of the raw and filtered packets ---------------------------------------------------------

static void check_ring_timing() {
    std::printf("pass-through timing with separate raw and filtered publications\n");
    Sim s;
    sim_init(&s, 48000, 0.002, 0.0, 48);
    TestStream filtered;
    test_stream(&filtered, 1u << 20, Sim::C, 4096, 1u << 14, 48000);
    s.pin->rings[PASS_FILTERED] = &filtered.v;
    auto packet = [&](bool between) {
        capture(&s, Sim::P);
        if (between) render(&s);
        // Invert the filtered samples so a read from the wrong ring cannot pass the sample checks.
        for (uint64_t i = 0; i < Sim::P * Sim::C; ++i) s.buf[i] = -s.buf[i];
        BlockRecord rec = {s.w - Sim::P, s.w - Sim::P, 1, static_cast<uint32_t>(Sim::P), 0};
        blocks_append(&filtered.v.blocks, &rec);
        ring_write(&filtered.v.ring, s.buf.data(), Sim::P);
        if (!between) render(&s);
    };
    constexpr int packets_per_second = 48000 / Sim::B;
    auto run = [&]() {
        for (int j = 0; j < packets_per_second + 10; ++j) packet(j % 10 == 9);
        PassStatus st = {};
        pass_status(&s.pass, &st);
        return st;
    };
    gen_add_pass(&s.gen, 0x1u, 0, PASS_RAW, 0.5, 0, UINT64_MAX, 0);
    PassStatus st = run();
    check("raw alone ignores the late filtered packet", static_cast<double>(st.L), 96, 0);
    check("raw alone: minimum headroom", static_cast<double>(st.headroom_min), 96, 0);

    // On the block adding the second route both rings are current. The lag appears nine blocks later.
    gen_add_pass(&s.gen, 0x2u, 1, PASS_FILTERED, 0.5, s.n_out, UINT64_MAX, 0);
    st = run();
    check("mixed: least includes the late packet", static_cast<double>(st.least), 480, 0);
    check("mixed: one shared offset with 2 ms margin", static_cast<double>(st.L), 576, 0);
    check("mixed: minimum headroom", static_cast<double>(st.headroom_min), 96, 0);
    check("mixed: no missing frames", static_cast<double>(st.missing), 0, 0);
    const uint64_t k = s.n_out - 1;
    check("mixed: raw at n - L", out_value(&s, k, 0), 0.5 * input_value(k - 576, 0), 0);
    check("mixed: filtered at n - L", out_value(&s, k, 1), -0.5 * input_value(k - 576, 1), 0);

    s.gen.src[0].pass_ring = PASS_FILTERED;
    packet(true);
    pass_status(&s.pass, &st);
    check("dropping raw keeps filtered playback running", st.state, PASS_PLAYING, 0);
    PassConfig cfg = {0.002, 0.005, 0.0, 48};
    pass_configure(&s.pass, &cfg);
    st = run();
    check("filtered: 5 ms is too short for a late packet", st.state, PASS_REFUSED, 0);
    check("filtered: no headroom reported while refused", static_cast<double>(st.headroom_min), 0, 0);
    cfg.latency_s = 0.0;
    pass_configure(&s.pass, &cfg);
    st = run();
    check("filtered: automatic offset", static_cast<double>(st.L), 576, 0);
    check("filtered: no missing frames", static_cast<double>(st.missing), 0, 0);

    // With no lag during measurement, a later delay must show up in the live figures without changing L.
    pass_configure(&s.pass, &cfg);
    // The last measurement block is also the first block of the first headroom window.
    for (int j = 0; j < 3 * packets_per_second - 2; ++j) packet(false);
    packet(true);
    pass_status(&s.pass, &st);
    check("filtered: steady offset", static_cast<double>(st.L), 96, 0);
    check("filtered: live deficit", static_cast<double>(st.headroom), -384, 0);
    check("filtered: minimum includes deficit", static_cast<double>(st.headroom_min), -384, 0);
    check("filtered: drift from the first window", static_cast<double>(st.drift), -480, 0);
    check("filtered: missing frames match the deficit", static_cast<double>(st.missing), 384, 0);

    s.gen.src[0].pass_ring = s.gen.src[1].pass_ring = PASS_RAW;
    st = run();
    check("back to raw: measured again", static_cast<double>(st.missing), 0, 0);
    check("back to raw: no extra packet of delay", static_cast<double>(st.L), 96, 0);

    // The only reader of the filtered ring is now an amplitude modulator.
    gen_mod_attach(&s.gen, 48);
    s.gen.src[0].slot = 0;
    ModSet mod = {};
    mod.am.kind = AM_ON;
    mod.am.from = MOD_INPUT;
    mod.am.ring = PASS_FILTERED;
    mod.am.depth = 0.5;
    gen_mod_set(&s.gen, 0, &mod, s.n_out);
    st = run();
    check("filtered modulator sets the shared offset", static_cast<double>(st.L), 576, 0);
    check("filtered modulator: no missing frames", static_cast<double>(st.missing), 0, 0);
    sim_free(&s);
    block_free(&filtered.mem);
}

// ---- the latency set by the user, a rate that differs, a drifting clock ------------------------------------------------

static void check_settings() {
    std::printf("settings: a latency set, refused, rates differ, a drifting input clock\n");
    {  // a latency the interface allows
        Sim s;
        sim_init(&s, 48000, 0.002, 0.0, 48);
        for (int j = 0; j < 4; ++j) render(&s);
        gen_add_pass(&s.gen, 0x1u, 1, PASS_FILTERED, 1.0, s.n_out, UINT64_MAX, 0);  // no filtered stream: the raw one
        for (int j = 0; j < 110; ++j) {
            capture(&s, Sim::P);
            render(&s);
        }
        PassStatus st;
        pass_status(&s.pass, &st);
        const int64_t Lset = st.least + 96 + 500;  // 500 frames above the least plus the margin
        PassConfig c = {0.002, static_cast<double>(Lset) / 48000.0, 0.0, 48};
        pass_configure(&s.pass, &c);
        for (int j = 0; j < 110; ++j) {
            capture(&s, Sim::P);
            render(&s);
        }
        pass_status(&s.pass, &st);
        check("latency set: playing", st.state, PASS_PLAYING, 0);
        check("latency set: L = latency x fs - Delta (Delta 0)", static_cast<double>(st.L), static_cast<double>(Lset),
              0);
        const uint64_t k = s.n_out - 10;
        check("latency set: output 1 = input channel 2 at n - L", out_value(&s, k, 0), input_value(k - st.L, 1), 0.0);
        check("latency set: output 2 untouched (mask 1)", out_value(&s, k, 1), 0.0, 0.0);
        c.latency_s = static_cast<double>(st.least + 10) / 48000.0;  // below the least plus the margin
        pass_configure(&s.pass, &c);
        for (int j = 0; j < 110; ++j) {
            capture(&s, Sim::P);
            render(&s);
        }
        pass_status(&s.pass, &st);
        check("latency below the least plus the margin: refused (3)", st.state, PASS_REFUSED, 0);
        check("refused: silence", std::fabs(out_value(&s, s.n_out - 10, 0)), 0.0, 0.0);
        sim_free(&s);
    }
    {  // the input's rate differs from the output's
        Sim s;
        sim_init(&s, 44100, 0.002, 0.0, 48);
        gen_add_pass(&s.gen, 0x1u, 0, PASS_RAW, 1.0, 0, UINT64_MAX, 0);
        capture(&s, Sim::P);
        render(&s);
        PassStatus st;
        pass_status(&s.pass, &st);
        check("rates differ: state 5", st.state, PASS_RATE_DIFFERS, 0);
        sim_free(&s);
    }
    {  // an input clock 208 ppm fast: one extra frame every ten packets
        Sim s;
        sim_init(&s, 48000, 0.0005, 0.0, 24);
        for (int j = 0; j < 4; ++j) render(&s);
        gen_add_pass(&s.gen, 0x1u, 0, PASS_RAW, 1.0, s.n_out, UINT64_MAX, 0);
        int j_play = -1;
        uint64_t extra_after = 0;  // extra frames captured after the first block that played
        PassStatus st;
        for (int j = 0; j < 1000; ++j) {
            const bool extra = j % 10 == 9;
            capture(&s, Sim::P + (extra ? 1 : 0));
            if (j_play >= 0 && extra) ++extra_after;
            render(&s);
            pass_status(&s.pass, &st);
            if (j_play < 0 && st.state == PASS_PLAYING) j_play = j;
        }
        uint64_t idx = 0, arg0 = 0;
        check("drifting clock: one drift event", count_events(&s, EV_PASS_DRIFT, &idx, &arg0), 1, 0);
        check("drifting clock: drift reported above the margin (frames)", static_cast<double>(st.drift) > 24 ? 1 : 0, 1,
              0);
        // the drift compares one-second minima, so it lags the extra frames by up to a second's worth (10 frames)
        check("drifting clock: drift in the status = extra input frames since L was chosen, within a second's",
              static_cast<double>(st.drift), static_cast<double>(extra_after), 11);
        sim_free(&s);
    }
    {  // jitter on one clock: packets of 240 and 720 frames in turn, as a timer-driven capture gives them
        Sim s;
        sim_init(&s, 48000, 0.0005, 0.0, 24);
        for (int j = 0; j < 4; ++j) render(&s);
        gen_add_pass(&s.gen, 0x1u, 0, PASS_RAW, 1.0, s.n_out, UINT64_MAX, 0);
        for (int j = 0; j < 1000; ++j) {
            capture(&s, j % 2 ? 720 : 240);
            render(&s);
        }
        PassStatus st;
        pass_status(&s.pass, &st);
        check("jitter on one clock: no drift event", count_events(&s, EV_PASS_DRIFT, nullptr, nullptr), 0, 0);
        check("jitter on one clock: drift 0 (frames)", static_cast<double>(st.drift), 0.0, 0);
        check("jitter on one clock: no missing frames", static_cast<double>(st.missing), 0.0, 0);
        sim_free(&s);
    }
}

// ---- the first block after an idle interval ---------------------------------------------------------------------------

static void check_resume() {
    std::printf("reusing the pass-through offset after idle\n");
    auto run = [](uint64_t lag, double latency_s, bool remeasure, uint32_t expected_state, int64_t expected_L) {
        Sim s;
        sim_init(&s, 48000, 0.002, latency_s, 48);
        gen_add_pass(&s.gen, 1, 0, PASS_RAW, 0.5, 0, UINT64_MAX, 0);
        auto packet = [&]() {
            capture(&s, Sim::P);
            render(&s);
        };
        for (int j = 0; j < 110; ++j) packet();
        // Remove the only reader for one second. Capture loses 'lag' frames and stays that far behind.
        s.gen.n_sources = 0;
        if (lag < Sim::P) capture(&s, Sim::P - lag);
        render(&s);
        for (int j = 1; j < 100; ++j) packet();
        s.gen.n_sources = 1;
        packet();
        PassStatus st = {};
        pass_status(&s.pass, &st);
        if (!remeasure) {
            check("resume: feasible offset plays immediately", st.state, PASS_PLAYING, 0);
            const uint64_t k = s.n_out - 1;
            check("resume: first block has the right sample", out_value(&s, k, 0), 0.5 * input_value(k - expected_L, 0), 0);
        } else {
            check("resume: insufficient margin starts a new measurement", st.state, PASS_MEASURING, 0);
            check("resume: no stale samples while measuring", out_value(&s, s.n_out - Sim::B, 0), 0, 0);
        }
        for (int j = 1; j < 110; ++j) packet();
        pass_status(&s.pass, &st);
        check("resume: state after checking the offset", st.state, expected_state, 0);
        check("resume: offset in frames", static_cast<double>(st.L), static_cast<double>(expected_L), 0);
        check("resume: no missing frames", static_cast<double>(st.missing), 0, 0);
        check("resume: offset events", count_events(&s, EV_PASS_OFFSET, nullptr, nullptr), remeasure ? 2 : 1, 0);
        check("resume: no missing events", count_events(&s, EV_PASS_MISSING, nullptr, nullptr), 0, 0);
        sim_free(&s);
    };
    run(0, 0, false, PASS_PLAYING, 96);
    run(48, 0.005, false, PASS_PLAYING, 240);  // a longer fixed delay can absorb the shift
    run(48, 0, true, PASS_PLAYING, 144);       // the old offset covers the block but loses half the margin
    run(Sim::P, 0, true, PASS_PLAYING, 576);
    run(Sim::P, 0.005, true, PASS_REFUSED, 240);
}

static void check_render_restart() {
    Sim s;
    sim_init(&s, 48000, 0.002, 0.0, 48);
    gen_add_pass(&s.gen, 1, 0, PASS_RAW, 0.5, 0, UINT64_MAX, 0);
    for (int j = 0; j < 110; ++j) {
        capture(&s, Sim::P);
        render(&s);
    }
    // The new output counts from zero but keeps the same input. Its origin is now ahead by s.w frames.
    const int64_t origin = static_cast<int64_t>(s.w);
    pass_render_restart(&s.pass);
    for (uint64_t j = 0; j < 100; ++j) {
        capture(&s, Sim::P);
        pass_block(&s.pass, &s.gen, j * Sim::B, Sim::B, &s.cv.events, 1, 2, 0);
        if (j == 0) check("output restart: silence while measuring", s.gen.pass.frames, 0, 0);
        pass_finish_block(&s.pass, &s.gen);
    }
    PassStatus st = {};
    pass_status(&s.pass, &st);
    check("output restart: playing", st.state, PASS_PLAYING, 0);
    check("output restart: signed offset from the new origin", static_cast<double>(st.L), 96.0 - origin, 0);
    check("output restart: margin preserved", static_cast<double>(st.headroom), 96, 0);
    sim_free(&s);
}

// ---- the input handed over and taken back ----------------------------------------------------------------------------

static void check_swap() {
    std::printf("the input handed to the render thread and taken back\n");
    PassThrough p;
    pass_init(&p);
    PassInput* a = reinterpret_cast<PassInput*>(0x1000);
    PassInput* old = nullptr;
    check("no render thread: the swap returns at once", pass_swap_input(&p, a, false, 0, &old) ? 1 : 0, 1, 0);
    check("the first swap returns no old input", old == nullptr ? 1 : 0, 1, 0);
    check("a render thread that finishes no block: the swap gives up", pass_swap_input(&p, nullptr, true, 20, &old) ? 1 : 0,
          0, 0);
    check("... and returns the old input, still in use", old == a ? 1 : 0, 1, 0);
    // RACE-9: the engine then puts the old input back at once, so that the render thread finds it where it was
    PassInput* none = reinterpret_cast<PassInput*>(0x2000);
    check("RACE-9: the old input put back at once (no wait)", pass_swap_input(&p, old, true, 0, &none) ? 1 : 0, 1, 0);
    check("RACE-9: ... in place of none", none == nullptr ? 1 : 0, 1, 0);
    check("RACE-9: ... and the render thread's input is the old one again", p.input.load() == a ? 1 : 0, 1, 0);
}

static void check_live_swap(bool detach) {
    std::printf("%s during a block still using the previous buffers\n", detach ? "detach" : "replacement");
    Sim s;
    sim_init(&s, 48000, 0.002, 0.0, 48);
    gen_add_pass(&s.gen, 1, 0, PASS_RAW, 0.5, 0, UINT64_MAX, 0);
    for (int j = 0; j < 110; ++j) {
        capture(&s, Sim::P);
        render(&s);
    }
    const uint64_t initial = s.pass.input_generation.load();
    check("output_render acknowledged the first input", s.pass.finished_generation.load() == initial, 1, 0);
    check("output_render cleared the borrowed samples", s.gen.pass.data[PASS_RAW] == nullptr, 1, 0);

    // A full render followed by preparation could satisfy the old two-block wait before the exchange.
    capture(&s, Sim::P);
    render(&s);
    capture(&s, Sim::P);
    auto prepare = [&]() { pass_block(&s.pass, &s.gen, s.n_out, Sim::B, &s.cv.events, 1, 1, 0); };
    prepare();
    PassInput* next = detach ? nullptr : pass_input_make(&s.in.v, nullptr, Sim::C, 48000, 4096);
    if (!detach) check("replacement allocated", next != nullptr, 1, 0);
    PassInput* old = nullptr;
    bool ok = false;
    std::atomic<bool> done{false};
    std::thread swapper([&]() {
        ok = pass_swap_input(&s.pass, next, true, 2000, &old);
        done.store(true);
    });
    // Synchronize on publication. Keep old alive even if the test fails.
    while (s.pass.input_generation.load() == initial && !done.load()) std::this_thread::yield();
    const uint64_t request = s.pass.input_generation.load();
    check("swap published a new generation", request != initial, 1, 0);
    const bool borrowed = s.gen.pass.data[PASS_RAW] == s.pin->data[PASS_RAW] &&
                          s.gen.pass.gate[PASS_RAW] == s.pin->gate[PASS_RAW];
    check("swap pending with borrowed data and gate", !done.load() && borrowed, 1, 0);
    gen_render(&s.gen, s.n_out, Sim::B, s.o.scratch);
    check("generator consumed the old buffer after the exchange", s.o.scratch[0], 0.5 * input_value(s.n_out - 96, 0), 0);
    pass_finish_block(&s.pass, &s.gen);
    check("old block cannot acknowledge a newer request", s.pass.finished_generation.load() == initial, 1, 0);
    check("old block released the gate", s.gen.pass.gate[PASS_RAW] == nullptr, 1, 0);
    s.n_out += Sim::B;
    prepare();
    check("next block observed the replacement", s.pass.seen_input == next, 1, 0);
    check("detaching or measuring a new input contributes no samples", s.gen.pass.frames, 0, 0);
    check("preparation alone does not acknowledge", s.pass.finished_generation.load() == initial && !done.load(), 1, 0);
    gen_render(&s.gen, s.n_out, Sim::B, s.o.scratch);
    pass_finish_block(&s.pass, &s.gen);
    swapper.join();
    check("completed handover returns the previous input", ok && old == s.pin, 1, 0);
    check("new block acknowledged its own generation", s.pass.finished_generation.load() == request, 1, 0);
    pass_input_free(old);
    sim_free(&s);
}

static void check_muted_swap() {
    Sim s;
    sim_init(&s, 48000, 0.002, 0.0, 48);
    gen_add_pass(&s.gen, 1, 0, PASS_RAW, 0.5, 0, UINT64_MAX, 0);
    for (int j = 0; j < 110; ++j) {
        capture(&s, Sim::P);
        render(&s);
    }
    // Simulate a timed-out detach followed by the engine's immediate rollback. Even though the
    // pointer is the same, the previous acknowledgement cannot cover the restored input.
    const uint64_t before = s.pass.finished_generation.load();
    PassInput* old = nullptr;
    PassInput* none = nullptr;
    check("detach times out without a new block", pass_swap_input(&s.pass, nullptr, true, 0, &old), 0, 0);
    const uint64_t detach = s.pass.input_generation.load();
    check("timeout preserves the old buffers", old == s.pin, 1, 0);
    check("restore after timeout", pass_swap_input(&s.pass, old, true, 0, &none) && !none, 1, 0);
    const uint64_t restored = s.pass.input_generation.load();
    check("restore requires a fresh acknowledgement", restored != detach && restored != before &&
          s.pass.finished_generation.load() == before, 1, 0);

    auto* queue = new GenCommandQueue;
    gen_commands_init(queue, 48);
    std::atomic<uint64_t> stop{1};
    s.o.commands = queue;
    s.o.stop_requested = &stop;
    capture(&s, Sim::P);
    render(&s);
    check("urgent stop skipped generation", queue->stop_seen.load() == 1, 1, 0);
    check("pass-through prepared live samples before mute", s.pass.state, PASS_PLAYING, 0);
    check("muted block acknowledged the restored input", s.pass.finished_generation.load() == restored, 1, 0);
    check("mute cleared data and gate", !s.gen.pass.data[PASS_RAW] && !s.gen.pass.gate[PASS_RAW], 1, 0);
    check("muted block is silent", out_value(&s, s.n_out - 1, 0), 0, 0);
    s.o.commands = nullptr;
    s.o.stop_requested = nullptr;
    gen_commands_free(queue);
    delete queue;
    sim_free(&s);
}

// ---- the control outputs ------------------------------------------------------------------------------------------------

static void check_control() {
    std::printf("control outputs\n");
    Generator g;
    gen_init(&g, 1, 48000);
    const int n = gen_add_control(&g, 0x1u, CQ_X, 0, 0.5, 0.1, 0, UINT64_MAX, 0);
    check("a control source is added", n >= 0 ? 1 : 0, 1, 0);
    std::vector<float> out(480);
    gen_render(&g, 0, 480, out.data());
    check("no value yet: silence", std::fabs(out[100]), 0.0, 0.0);
    g.src[n].ctl_have = 1;
    g.src[n].ctl_from = 0.0;
    g.src[n].ctl_to = 1.0;
    gen_render(&g, 480, 480, out.data());
    double worst = 0.0;
    for (uint32_t i = 0; i < 480; ++i)
        worst = std::fmax(worst, std::fabs(out[i] - static_cast<float>(0.5 * ((i + 1) / 480.0) + 0.1)));
    check("linear from the last value to the newest over the block, scale and offset (largest difference)", worst, 0.0,
          0.0);
    gen_free(&g);

    // Through the render path: the fast demodulator's newest X, Y, R and phase.
    TestStream out_s;
    test_stream(&out_s, 1u << 16, 4, 4096, 1u << 12, 48000);
    Generator g4;
    gen_init(&g4, 4, 48000);
    Output o;
    output_init(&o, &out_s.v.ring, &out_s.v.blocks, nullptr, 1, 4, 48000, 4096, &g4, 0.0);
    FastLockin* f = new FastLockin;
    fast_init(f, 48000.0, nullptr);
    Controller* c = new Controller;
    ctl_init(c, 48000.0, f, nullptr);
    o.feedback = c;
    const uint32_t q[4] = {CQ_X, CQ_Y, CQ_R, CQ_PHASE};
    for (uint32_t k = 0; k < 4; ++k) gen_add_control(&g4, 1u << k, q[k], 1, 1.0, 0.0, 0, UINT64_MAX, 0);
    auto publish = [&](double x, double y, bool valid) {
        const uint64_t s0 = f->out_seq.load();
        f->out_seq.store(s0 + 1);
        f->out[1].x = x;
        f->out[1].y = y;
        f->out[1].valid = valid;
        f->out_seq.store(s0 + 2);
    };
    publish(0.3, 0.4, true);
    output_render(&o, 480, 0, 0, 0);
    output_render(&o, 480, 480, 0, 0);
    const float* last = ring_frame(&out_s.v.ring, 959);
    check("X of demodulator 2", last[0], static_cast<float>(0.3), 0.0);
    check("Y", last[1], static_cast<float>(0.4), 0.0);
    check("R", last[2], static_cast<float>(0.5), 1e-7);
    check("phase (rad)", last[3], static_cast<float>(std::atan2(0.4, 0.3)), 1e-7);
    publish(0.0, 0.0, false);  // not valid: the last value is held
    output_render(&o, 480, 960, 0, 0);
    check("an invalid value holds the last (X)", ring_frame(&out_s.v.ring, 1439)[0], static_cast<float>(0.3), 0.0);
    publish(0.1, 0.4, true);
    output_render(&o, 480, 1440, 0, 0);
    check("a new value is reached at the block's last frame (X)", ring_frame(&out_s.v.ring, 1919)[0],
          static_cast<float>(0.1), 1e-7);
    check("... and halfway at its middle (X)", ring_frame(&out_s.v.ring, 1440 + 239)[0], static_cast<float>(0.2), 1e-7);
    output_free(&o);
    gen_free(&g4);
    delete c;
    delete f;
    block_free(&out_s.mem);
}

// ---- the source requests of code 40 ------------------------------------------------------------------------------------

static void check_requests() {
    std::printf("source requests (code 40, kinds 11 and 12)\n");
    Generator st;
    gen_init(&st, 2, 48000);
    auto build = [&](uint32_t kind, uint32_t sub, double amplitude, double offset) {
        SourceRequest r = {};
        r.kind = kind;
        r.sub = sub;
        r.channel_mask = 0x3u;
        r.amplitude = amplitude;
        r.offset = offset;
        r.input = 1;
        Source out;
        double info = 0.0;
        const char* why = "";
        const bool ok = gen_commands_build(&st, &r, 240, &out, &info, &why);
        if (ok) gen_source_release(&out);
        return ok ? (out.kind == (kind == SRK_PASS ? SRC_PASS : SRC_CONTROL) && out.pass_input + out.ctl_demod == 1 ? 1 : 2)
                  : 0;
    };
    check("pass-through from the filtered ring, gain 10: built", build(SRK_PASS, PASS_FILTERED, 10.0, 0.0), 1, 0);
    check("pass-through from ring 2: refused", build(SRK_PASS, 2, 1.0, 0.0), 0, 0);
    check("pass-through with a negative gain: refused", build(SRK_PASS, PASS_RAW, -1.0, 0.0), 0, 0);
    check("control output of the controller: built", build(SRK_CONTROL, CQ_CONTROLLER, 0.1, 0.05), 1, 0);
    check("control output of quantity 5: refused", build(SRK_CONTROL, 5, 0.1, 0.0), 0, 0);
    check("control output with an offset not a number: refused", build(SRK_CONTROL, CQ_X, 1.0, std::nan("")), 0, 0);
    gen_free(&st);
}

// ---- an input of the same callback: the margin left out (framework_plan.md, Section 160.3, case C) ------------------

// The order of an ASIO buffer switch: the input packet of the frames n to n + P - 1 is ingested, then the output block
// from n renders, with the output's index equal to the input's. The shortfall is then 0 in every block. With the input
// marked as of the same callback the offset is that shortfall alone; unmarked, it adds the margin, as for two threads.
// A latency set is refused only below the shortfall when marked, and below the shortfall plus the margin otherwise.
static void run_callback_order(Sim* s, double gain, uint64_t steps) {
    gen_add_pass(&s->gen, 0x3u, 0, PASS_RAW, gain, s->n_out, UINT64_MAX, 0);
    for (uint64_t j = 0; j < steps; ++j) {
        capture(s, Sim::P);
        render(s);
    }
}

static void check_same_callback() {
    std::printf("an input of the same callback (ASIO): the margin left out of the offset\n");
    const double gain = 0.5;
    const uint32_t R = 48;  // min(margin 96 frames, ramp_max 48): the ramps keep the margin
    {
        Sim s;
        if (!sim_init(&s, 48000, 0.002, 0.0, 48)) {
            check("set-up", 0, 1, 0);
            return;
        }
        s.pin->same_callback = true;
        run_callback_order(&s, gain, 160);  // 1.6 s
        PassStatus st;
        pass_status(&s.pass, &st);
        check("same callback: playing (2)", st.state, PASS_PLAYING, 0);
        check("same callback: least offset 0 (frames)", static_cast<double>(st.least), 0, 0);
        check("same callback: L = least, the margin left out (frames)", static_cast<double>(st.L), 0, 0);
        check("same callback: headroom 0 (frames)", static_cast<double>(st.headroom_min), 0, 0);
        check("same callback: no missing frames", static_cast<double>(st.missing), 0, 0);
        check("same callback: no drift (frames)", static_cast<double>(st.drift), 0, 0);
        uint64_t ev_index = 0;
        check("same callback: one offset event", count_events(&s, EV_PASS_OFFSET, &ev_index, nullptr), 1, 0);
        double worst = 0.0;
        uint64_t compared = 0;
        for (uint64_t k = ev_index + R; k < s.n_out; ++k) {
            const float ref = static_cast<float>(gain * input_value(k, 0));
            for (uint32_t c = 0; c < Sim::C; ++c) worst = std::fmax(worst, std::fabs(out_value(&s, k, c) - ref));
            ++compared;
        }
        check("same callback: output = gain x input(n), the same frame (largest difference)", worst, 0.0, 0.0);
        check("same callback: frames compared after the ramp-in, more than 0.5 s", compared > 24000 ? 1 : 0, 1, 0);
        sim_free(&s);
    }
    {
        Sim s;
        if (!sim_init(&s, 48000, 0.002, 0.0, 48)) {
            check("set-up", 0, 1, 0);
            return;
        }
        run_callback_order(&s, gain, 160);
        PassStatus st;
        pass_status(&s.pass, &st);
        check("two threads, same schedule: L = least + margin (frames)", static_cast<double>(st.L), 96, 0);
        sim_free(&s);
    }
    // a latency of 0.5 ms (24 frames), below the least plus the margin of 2 ms but not below the least
    for (int marked = 1; marked >= 0; --marked) {
        Sim s;
        if (!sim_init(&s, 48000, 0.002, 0.0005, 48)) {
            check("set-up", 0, 1, 0);
            return;
        }
        s.pin->same_callback = marked != 0;
        run_callback_order(&s, gain, 160);
        PassStatus st;
        pass_status(&s.pass, &st);
        if (marked) {
            check("same callback: a latency of 24 frames plays (2)", st.state, PASS_PLAYING, 0);
            check("same callback: L = the latency set (frames)", static_cast<double>(st.L), 24, 0);
        } else {
            check("two threads: a latency of 24 frames is refused (3)", st.state, PASS_REFUSED, 0);
        }
        sim_free(&s);
    }
}

// ---- an offset beyond what the ring holds (framework_plan.md, Section 160.6) -------------------------------------------

// Before Section 160.6 such an offset made read_ring move the frames the lossy reader found from the ring's oldest
// intact frame to their place in the window, far past the buffer's end: a heap overflow in the renderer.
static void check_beyond_ring() {
    std::printf("an offset beyond what the ring holds: refused, or measured again\n");
    const double gain = 0.5;
    {
        // a latency set against a stale Delta: L = round(0.0005 fs - Delta) = 24 + 2 000 000 frames, beyond the
        // ring's 1 048 576
        Sim s;
        if (!sim_init(&s, 48000, 0.002, 0.0005, 48)) {
            check("set-up", 0, 1, 0);
            return;
        }
        PassConfig c = {0.002, 0.0005, -2000000.0, 48};
        pass_configure(&s.pass, &c);
        run_callback_order(&s, gain, 160);
        PassStatus st;
        pass_status(&s.pass, &st);
        check("a latency beyond the ring is refused (3)", st.state, PASS_REFUSED, 0);
        double largest = 0.0;
        for (uint64_t k = 0; k < s.n_out; ++k) largest = std::fmax(largest, std::fabs(out_value(&s, k, 0)));
        check("  and plays silence (largest |output|)", largest, 0.0, 0.0);
        sim_free(&s);
    }
    {
        // the input runs ahead by more than the ring while the pass-through plays with an automatic offset
        Sim s;
        if (!sim_init(&s, 48000, 0.002, 0.0, 48)) {
            check("set-up", 0, 1, 0);
            return;
        }
        run_callback_order(&s, gain, 160);
        PassStatus st;
        pass_status(&s.pass, &st);
        check("playing before the input runs ahead (2)", st.state, PASS_PLAYING, 0);
        for (int j = 0; j < 2200; ++j) capture(&s, Sim::P);  // 1 056 000 frames, more than the ring's 1 048 576
        render(&s);
        pass_status(&s.pass, &st);
        check("an offset the ring no longer holds is measured again (1)", st.state, PASS_MEASURING, 0);
        for (int j = 0; j < 160; ++j) {
            capture(&s, Sim::P);
            render(&s);
        }
        pass_status(&s.pass, &st);
        check("  playing again after its second (2)", st.state, PASS_PLAYING, 0);
        const int64_t L = st.L;
        check("  with L = the new least + margin (frames)", static_cast<double>(L), static_cast<double>(st.least + 96), 0);
        uint64_t ev_index = 0;
        int offsets = 0;
        const uint64_t cnt = event_count(&s.cv.events);
        for (uint64_t i = 0; i < cnt; ++i) {
            EventData e;
            if (event_read(&s.cv.events, i, &e) && e.code == EV_PASS_OFFSET) {
                ev_index = e.index;
                ++offsets;
            }
        }
        check("  two offset events, the first choice and the new one", offsets, 2, 0);
        double worst = 0.0;
        for (uint64_t k = ev_index + 48; k < s.n_out; ++k) {
            const float ref = static_cast<float>(gain * input_value(static_cast<uint64_t>(static_cast<int64_t>(k) - L), 0));
            worst = std::fmax(worst, std::fabs(out_value(&s, k, 0) - ref));
        }
        check("  output = gain x input(n - L) after the ramp-in (largest difference)", worst, 0.0, 0.0);
        sim_free(&s);
    }
}

int main() {
    std::printf("checks of the pass-through and the control outputs\n");
    check_loopback();
    check_ring_timing();
    check_settings();
    check_resume();
    check_render_restart();
    check_swap();
    check_live_swap(true);
    check_live_swap(false);
    check_muted_swap();
    check_control();
    check_requests();
    check_same_callback();
    check_beyond_ring();
    std::printf("%s\n", g_failures ? "SOME CHECKS FAILED" : "all checks passed");
    return g_failures ? 1 : 0;
}
