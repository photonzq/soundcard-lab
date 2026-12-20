// Plain check runner for the ASIO stream's core (asio_core.h; framework_plan.md, Section 110.3, and Table 269, phase 3):
// a simulated driver, which owns the two halves of every channel, writes known codes into the input halves and hands
// the switches to the core from a thread of its own, with the positions and times a driver gives: switches as they
// should come, a jump of the position over three missed periods, a burst of callbacks 3 us apart with silent inputs, a
// late callback, a change of the latencies, a position two halves back, and a restart after a reset request. After
// every switch it compares the input ring's newest frames with the codes it wrote, the output half with the frames the
// output published, and the block records with Eq. (446) and the play position n0 - L_out. Each check prints its
// value, reference, error and tolerance; the program returns 1 if any check fails.
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <new>
#include <thread>
#include <vector>

#include "asio_core.h"
#include "block_log.h"
#include "events.h"
#include "generator.h"
#include "ingest.h"
#include "output.h"
#include "ring.h"
#include "sample.h"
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

// ---- the codes the simulated driver writes, and what the rings must then hold ----

static uint64_t mix(uint64_t x) {
    x ^= x >> 31;
    x *= 0x7FB5D329728EA185ull;
    x ^= x >> 27;
    x *= 0x81DADEF4BC2DD44Dull;
    x ^= x >> 33;
    return x;
}

static bool is_float_type(int32_t t) { return t == ASIO_T_FLOAT32LSB || t == ASIO_T_FLOAT64LSB; }

// The valid bits of an integer type, from asio.h's descriptions (0 for the floats).
static int bits_of(int32_t t) {
    switch (t) {
        case ASIO_T_INT16LSB:
        case ASIO_T_INT32LSB16: return 16;
        case ASIO_T_INT32LSB18: return 18;
        case ASIO_T_INT32LSB20: return 20;
        case ASIO_T_INT24LSB:
        case ASIO_T_INT32LSB24: return 24;
        case ASIO_T_INT32LSB: return 32;
        default: return 0;
    }
}

// The code of frame p on channel k: the type's least code at every 61st frame and its largest at the frame after,
// otherwise a code spread over its whole range.
static int64_t int_code(uint64_t p, uint32_t k, int bits) {
    const int64_t lo = -(int64_t(1) << (bits - 1));
    if (p % 61 == 0) return lo;
    if (p % 61 == 1) return -lo - 1;
    return lo + static_cast<int64_t>(mix(p * 131 + k) % (uint64_t(1) << bits));
}

// The value of frame p on channel k of a float type: -1 and +1 at the same frames, otherwise within +-1, or with
// `beyond` within +-1.5.
static double float_value(uint64_t p, uint32_t k, bool beyond) {
    if (p % 61 == 0) return -1.0;
    if (p % 61 == 1) return 1.0;
    const double u = static_cast<double>(mix(p * 131 + k) >> 11) * 0x1p-53;  // [0, 1)
    return beyond ? 3.0 * u - 1.5 : 2.0 * u - 1.0;
}

// The driver's sample j of a half of type t, holding frame p of channel k. The words of fewer than 32 bits hold the
// code right-aligned: sign-extended in even frames, with the bits above the code cleared in odd ones.
static void put_sample(int32_t t, void* half, uint32_t j, uint64_t p, uint32_t k, bool silent, bool beyond) {
    uint8_t* b = static_cast<uint8_t*>(half);
    if (is_float_type(t)) {
        const double x = silent ? 0.0 : float_value(p, k, beyond);
        if (t == ASIO_T_FLOAT32LSB) {
            const float f = static_cast<float>(x);
            std::memcpy(b + 4 * static_cast<size_t>(j), &f, 4);
        } else {
            std::memcpy(b + 8 * static_cast<size_t>(j), &x, 8);
        }
        return;
    }
    const int bits = bits_of(t);
    const int64_t c = silent ? 0 : int_code(p, k, bits);
    switch (t) {
        case ASIO_T_INT16LSB: {
            const int16_t v = static_cast<int16_t>(c);
            std::memcpy(b + 2 * static_cast<size_t>(j), &v, 2);
            break;
        }
        case ASIO_T_INT24LSB: {
            const uint32_t u = static_cast<uint32_t>(static_cast<int32_t>(c));
            b[3 * static_cast<size_t>(j)] = static_cast<uint8_t>(u);
            b[3 * static_cast<size_t>(j) + 1] = static_cast<uint8_t>(u >> 8);
            b[3 * static_cast<size_t>(j) + 2] = static_cast<uint8_t>(u >> 16);
            break;
        }
        default: {
            uint32_t u = static_cast<uint32_t>(static_cast<int32_t>(c));
            if (bits < 32 && (p & 1)) u &= (1u << bits) - 1u;
            std::memcpy(b + 4 * static_cast<size_t>(j), &u, 4);
            break;
        }
    }
}

// What the input ring must hold for that sample: an integer code over 2^(bits - 1); a float as it is if the ingest
// takes floats, otherwise as the full-scale 32-bit word it rounds to, held at the largest words.
static float expected_input(int32_t t, uint64_t p, uint32_t k, bool silent, bool beyond, SampleFormat f) {
    if (silent) return 0.0f;
    if (is_float_type(t)) {
        double x = float_value(p, k, beyond);
        if (t == ASIO_T_FLOAT32LSB) x = static_cast<double>(static_cast<float>(x));
        if (f == FMT_F32) return static_cast<float>(x);
        const double w = std::clamp(std::nearbyint(x * 0x1p31), -0x1p31, 0x1p31 - 1.0);
        return static_cast<float>(w * 0x1p-31);
    }
    const int bits = bits_of(t);
    return static_cast<float>(static_cast<double>(int_code(p, k, bits)) / std::ldexp(1.0, bits - 1));
}

// The code an output sample x must become in a half of `bits` bits: x times 2^(bits - 1), rounded to the nearest code,
// held at the least and the largest code.
static double out_code(double x, int bits) {
    const double s = std::ldexp(1.0, bits - 1);
    return std::clamp(std::nearbyint(x * s), -s, s - 1.0);
}

static bool output_matches(int32_t t, const void* half, uint32_t j, float x) {
    const uint8_t* b = static_cast<const uint8_t*>(half);
    switch (t) {
        case ASIO_T_FLOAT32LSB: {
            float v;
            std::memcpy(&v, b + 4 * static_cast<size_t>(j), 4);
            return v == x;
        }
        case ASIO_T_FLOAT64LSB: {
            double v;
            std::memcpy(&v, b + 8 * static_cast<size_t>(j), 8);
            return v == static_cast<double>(x);
        }
        case ASIO_T_INT16LSB: {
            int16_t v;
            std::memcpy(&v, b + 2 * static_cast<size_t>(j), 2);
            return v == out_code(x, 16);
        }
        case ASIO_T_INT24LSB: {
            const size_t i = 3 * static_cast<size_t>(j);
            const int32_t v = static_cast<int32_t>(static_cast<uint32_t>(b[i]) << 8 | static_cast<uint32_t>(b[i + 1]) << 16 |
                                                   static_cast<uint32_t>(b[i + 2]) << 24) >> 8;
            return v == out_code(x, 24);
        }
        default: {  // Int32LSB, and the right-aligned words, whose sign must fill the word
            int32_t v;
            std::memcpy(&v, b + 4 * static_cast<size_t>(j), 4);
            return v == out_code(x, bits_of(t));
        }
    }
}

// ---- the simulated driver ----

struct Sim {
    uint32_t N = 64;
    uint32_t fs = 48000;
    std::vector<int32_t> in_types, out_types;
    std::vector<std::vector<uint64_t>> in_mem, out_mem;  // [2 k + h], 8-byte aligned
    AsioCore core;
    TestStream in_s{}, out_s{};
    Block ctl_mem{};
    ControlViews cv{};
    Generator gen{};
    Ingest in{};
    Output out{};
    bool has_in = false, has_out = false;
    // what the switches showed
    uint64_t in_samples = 0, in_mismatch = 0, in_record_errors = 0, in_gap_records = 0;
    std::vector<uint64_t> out_mismatch;  // per output channel
    uint64_t out_samples = 0, out_record_errors = 0, out_gap_records = 0, out_render_records = 0;
    uint64_t silence_errors = 0;
};

static void* half_of(std::vector<std::vector<uint64_t>>& mem, uint32_t k, int h) { return mem[2 * k + h].data(); }

// Set up the core for the channel types, and the rings: the ingest with exact positions, no dropping of repeats and no
// time rule (asio_core.h), unless `default_policy`; an output whose largest write is out_k frames, with a tone beyond
// full scale on each channel, so that the level limit's +-1 and every code between reach the halves.
static bool sim_init(Sim* s, const std::vector<int32_t>& in_types, const std::vector<int32_t>& out_types,
                     uint32_t in_latency, uint32_t out_latency, bool attach_in, bool attach_out, uint64_t out_k,
                     bool default_policy, double dll_hz = 0.0) {
    s->in_types = in_types;
    s->out_types = out_types;
    const uint32_t I = static_cast<uint32_t>(in_types.size()), O = static_cast<uint32_t>(out_types.size());
    const char* why = nullptr;
    if (!asio_core_init(&s->core, I, in_types.data(), O, out_types.data(), s->N, s->fs, in_latency, out_latency, &why)) {
        std::printf("  asio_core_init: %s\n", why);
        return false;
    }
    // the cases with exact times compare the stamps with them exactly: the time loop is off there (0 Hz)
    s->core.dll_bandwidth_hz = dll_hz;
    // a half's N samples of at most 8 bytes, and 8 bytes beyond them that the core must not write
    s->in_mem.assign(2 * static_cast<size_t>(I), std::vector<uint64_t>(s->N + 1, 0));
    s->out_mem.assign(2 * static_cast<size_t>(O), std::vector<uint64_t>(s->N + 1, 0));
    for (uint32_t k = 0; k < I; ++k) asio_core_set_halves(&s->core, true, k, half_of(s->in_mem, k, 0), half_of(s->in_mem, k, 1));
    for (uint32_t k = 0; k < O; ++k)
        asio_core_set_halves(&s->core, false, k, half_of(s->out_mem, k, 0), half_of(s->out_mem, k, 1));
    s->out_mismatch.assign(O, 0);
    ControlLayout L = control_layout(1u << 12);
    s->ctl_mem = block_alloc(L.total_bytes);
    if (!control_init(s->ctl_mem.p, s->ctl_mem.bytes, 1u << 12, 1, 0, 100, &s->cv)) return false;
    if (attach_in && I > 0) {
        if (!test_stream(&s->in_s, 1u << 15, I, 4096, 1u << 12, s->fs)) return false;
        if (!ingest_init(&s->in, &s->in_s.v.ring, &s->in_s.v.blocks, &s->cv.events, s->core.ingest_format, I, s->fs,
                         4096, s->fs))
            return false;
        if (!default_policy) {
            ingest_set_policy(&s->in, 0, false);
            ingest_set_time_tolerance(&s->in, 0);
        }
        s->core.ingest = &s->in;
        s->has_in = true;
    }
    if (attach_out && O > 0) {
        if (!test_stream(&s->out_s, 1u << 15, O, out_k, 1u << 12, s->fs)) return false;
        gen_init(&s->gen, O, s->fs);
        for (uint32_t k = 0; k < O; ++k) gen_add_tone(&s->gen, 1u << k, 997.0 * (k + 1), 1.25, 0.7 * k, 0, UINT64_MAX, 0);
        if (!output_init(&s->out, &s->out_s.v.ring, &s->out_s.v.blocks, &s->cv.events, 1, O, s->fs, out_k, &s->gen, 0.0))
            return false;
        s->core.output = &s->out;
        s->has_out = true;
    }
    return true;
}

static void sim_free(Sim* s) {
    if (s->has_in) {
        ingest_free(&s->in);
        block_free(&s->in_s.mem);
    }
    if (s->has_out) {
        output_free(&s->out);
        gen_free(&s->gen);
        block_free(&s->out_s.mem);
    }
    block_free(&s->ctl_mem);
}

// One switch as a driver makes it: the input half h filled with the frames from position pos, the core called, and
// what it did compared with what it should have done.
static void sim_switch(Sim* s, int h, uint64_t pos, uint64_t t, bool silent, bool beyond) {
    const uint32_t N = s->N, I = static_cast<uint32_t>(s->in_types.size()), O = static_cast<uint32_t>(s->out_types.size());
    for (uint32_t k = 0; k < I; ++k)
        for (uint32_t j = 0; j < N; ++j) put_sample(s->in_types[k], half_of(s->in_mem, k, h), j, pos + j, k, silent, beyond);
    // what the core must do with this position
    const bool moved = s->core.have_pos && pos != s->core.next_pos;
    const uint64_t skip = s->core.have_pos && pos > s->core.next_pos ? pos - s->core.next_pos : 0;
    const uint64_t in_rec0 = s->has_in ? s->in_s.v.blocks.count->load() : 0;
    const uint64_t out_rec0 = s->has_out ? s->out_s.v.blocks.count->load() : 0;
    const uint64_t n_before = s->has_out ? output_next_index(&s->out) : 0;
    const uint64_t n0 = n_before + skip;
    const uint64_t age = static_cast<uint64_t>(std::llround(s->core.in_latency.load() * 1e7 / s->fs));  // Eq. (446)
    const uint64_t l_out = s->core.out_latency.load();
    if (!s->has_out)  // a half the core must make silent
        for (uint32_t k = 0; k < O; ++k) std::memset(half_of(s->out_mem, k, h), 0xA5, (N + 1) * sizeof(uint64_t));

    asio_core_switch(&s->core, h, pos, t);

    if (s->has_in) {
        const Ring* r = &s->in_s.v.ring;
        const uint64_t w = ring_write_count(r);
        for (uint32_t j = 0; j < N; ++j) {
            const sample_t* f = ring_frame(r, w - N + j);
            for (uint32_t k = 0; k < I; ++k) {
                ++s->in_samples;
                if (f[k] != expected_input(s->in_types[k], pos + j, k, silent, beyond, s->core.ingest_format))
                    ++s->in_mismatch;
            }
        }
        const BlockRing* b = &s->in_s.v.blocks;
        const uint64_t c1 = b->count->load();
        for (uint64_t i = in_rec0; i < c1; ++i) {
            const BlockRecord& rec = b->recs[i & b->mask];
            if (rec.flags & BLK_GAP) {
                ++s->in_gap_records;
                if (rec.frames != skip) ++s->in_record_errors;
                continue;
            }
            const uint64_t want = t > age ? t - age : 0;
            if (rec.qpc_100ns != want || rec.device_position != pos || rec.frames != N ||
                ((rec.flags & BLK_DISCONTINUITY) != 0) != moved)
                ++s->in_record_errors;
        }
    }
    if (s->has_out) {
        const bool timed = n0 >= l_out && t != 0;
        const uint64_t play = timed ? n0 - l_out : 0, tt = timed ? t : 0;
        const BlockRing* b = &s->out_s.v.blocks;
        const uint64_t c1 = b->count->load();
        uint64_t next = n_before, rendered = 0;
        for (uint64_t i = out_rec0; i < c1; ++i) {
            const BlockRecord& rec = b->recs[i & b->mask];
            if (rec.first_index != next) ++s->out_record_errors;
            next = rec.first_index + rec.frames;
            if (rec.flags & BLK_GAP) {
                ++s->out_gap_records;
                if (rec.frames != skip) ++s->out_record_errors;
                continue;
            }
            ++s->out_render_records;
            rendered += rec.frames;
            if (rec.device_position != play || rec.qpc_100ns != tt) ++s->out_record_errors;
        }
        if (rendered != N || output_next_index(&s->out) != n0 + N) ++s->out_record_errors;
        const Ring* r = &s->out_s.v.ring;
        for (uint32_t j = 0; j < N; ++j) {
            const sample_t* f = ring_frame(r, n0 + j);
            for (uint32_t k = 0; k < O; ++k) {
                ++s->out_samples;
                if (!output_matches(s->out_types[k], half_of(s->out_mem, k, h), j, f[k])) ++s->out_mismatch[k];
            }
        }
    } else {
        for (uint32_t k = 0; k < O; ++k) {
            const uint8_t* p = static_cast<const uint8_t*>(half_of(s->out_mem, k, h));
            const size_t bytes = static_cast<size_t>(N) * asio_core_type_bytes(s->out_types[k]);
            for (size_t i = 0; i < bytes; ++i) s->silence_errors += p[i] != 0;
            s->silence_errors += p[bytes] != 0xA5;  // nothing beyond the half's samples is written
        }
    }
}

static uint64_t time_of(uint64_t start, uint64_t pos, uint32_t fs) { return start + pos * 10000000ull / fs; }

// ---- the checks ----

static void check_types() {
    std::printf("the sample types\n");
    const int32_t types[] = {ASIO_T_INT16LSB,   ASIO_T_INT24LSB,   ASIO_T_INT32LSB,   ASIO_T_FLOAT32LSB, ASIO_T_FLOAT64LSB,
                             ASIO_T_INT32LSB16, ASIO_T_INT32LSB18, ASIO_T_INT32LSB20, ASIO_T_INT32LSB24};
    const uint32_t bytes[] = {2, 3, 4, 4, 8, 4, 4, 4, 4};
    uint32_t wrong = 0;
    for (size_t i = 0; i < 9; ++i) wrong += asio_core_type_bytes(types[i]) != bytes[i] || !asio_core_type_supported(types[i]);
    check("supported types with the wrong size in bytes (of 9)", wrong, 0, 0);
    // asio.h: Int32MSB = 2, Float32MSB = 3, Int32MSB24 = 11, DSDInt8LSB1 = 32, DSDInt8NER8 = 40
    const int32_t refused[] = {2, 3, 11, 32, 40};
    uint32_t taken = 0;
    for (int32_t t : refused) taken += asio_core_type_supported(t) || asio_core_type_bytes(t) != 0;
    check("big-endian and DSD types taken (of 5)", taken, 0, 0);
    AsioCore c;
    const char* why = nullptr;
    const int32_t ok_types[] = {ASIO_T_INT32LSB, ASIO_T_INT32LSB};
    const int32_t msb[] = {ASIO_T_INT32LSB, 2};
    const int32_t dsd[] = {32};
    check("set up with an Int32MSB input refused", asio_core_init(&c, 2, msb, 2, ok_types, 64, 48000, 0, 0, &why) ? 0 : 1, 1, 0);
    check("set up with a DSD output refused", asio_core_init(&c, 2, ok_types, 1, dsd, 64, 48000, 0, 0, &why) ? 0 : 1, 1, 0);
    check("set up with a size of 0 refused", asio_core_init(&c, 2, ok_types, 2, ok_types, 0, 48000, 0, 0, &why) ? 0 : 1, 1, 0);
}

// The main schedule, in a thread of its own as a driver's callbacks are, while this thread reads the counts.
static void check_schedule() {
    std::printf("a duplex stream: inputs Int32LSB, Int16LSB, Int24LSB, Int32LSB20; outputs Int32LSB, Int16LSB, Int24LSB, "
                "Float32LSB, Float64LSB, Int32LSB18; 64 frames per half at 48 kHz, L_in 160, L_out 224; the output's "
                "largest write 48 frames, so that each half takes two renders\n");
    Sim s;
    if (!sim_init(&s, {ASIO_T_INT32LSB, ASIO_T_INT16LSB, ASIO_T_INT24LSB, ASIO_T_INT32LSB20},
                  {ASIO_T_INT32LSB, ASIO_T_INT16LSB, ASIO_T_INT24LSB, ASIO_T_FLOAT32LSB, ASIO_T_FLOAT64LSB,
                   ASIO_T_INT32LSB18},
                  160, 224, true, true, 48, false)) {
        check("set up", 0, 1, 0);
        return;
    }
    check("the ingest takes full-scale 32-bit words (FMT_I32 = 4)", s.core.ingest_format, FMT_I32, 0);
    const uint32_t N = s.N;
    std::atomic<int> done{0};
    std::thread driver([&] {
        const uint64_t t1 = 10000000;  // 1 s
        uint64_t p = 0;
        int h = 0;
        const auto normal = [&](int n, uint64_t start) {
            for (int i = 0; i < n; ++i) {
                sim_switch(&s, h, p, time_of(start, p, s.fs), false, false);
                p += N;
                h ^= 1;
            }
        };
        normal(100, t1);
        p += 3 * N;  // three periods missed: the position moves on, the halves alternate on
        h ^= 1;
        normal(21, t1);
        const uint64_t tb = time_of(t1, p, s.fs);
        for (int i = 0; i < 8; ++i) {  // a burst, 3 us apart, of silent halves
            sim_switch(&s, h, p, tb + 30 * static_cast<uint64_t>(i), true, false);
            p += N;
            h ^= 1;
        }
        sim_switch(&s, h, p, time_of(t1, p, s.fs) + 50000, false, false);  // 5 ms late
        p += N;
        h ^= 1;
        asio_core_set_latencies(&s.core, 200, 256);  // kAsioLatenciesChanged
        normal(20, t1);
        p -= 2 * N;  // a position two halves back
        normal(21, t1);
        asio_core_restart(&s.core);  // stopped, opened again after a reset request, started: positions from 0
        p = 0;
        h = 0;
        normal(50, 5 * t1);
        done.store(1);
    });
    uint64_t seen = 0, polls = 0;
    while (done.load() == 0) {  // another thread reads the counts meanwhile, as the engine's main thread will
        seen = std::max(seen, s.core.switches.load(std::memory_order_relaxed));
        ++polls;
        std::this_thread::yield();
    }
    driver.join();
    const uint64_t switches = 100 + 21 + 8 + 1 + 20 + 21 + 50;
    check("switches served", static_cast<double>(s.core.switches.load()), switches, 0);
    check("switches seen from the other thread, at most", seen <= switches ? 0 : 1, 0, 0);
    check("jumps", static_cast<double>(s.core.jumps.load()), 1, 0);
    check("frames jumped (3 halves)", static_cast<double>(s.core.jumped_frames.load()), 3.0 * N, 0);
    check("positions back", static_cast<double>(s.core.backs.load()), 1, 0);
    check("restarts", static_cast<double>(s.core.restarts.load()), 1, 0);
    // the input
    check("input samples that differ from the driver's codes", static_cast<double>(s.in_mismatch), 0, 0);
    check("input samples compared", static_cast<double>(s.in_samples), static_cast<double>(switches) * N * 4, 0);
    check("input records off Eq. (446), the position, the size or the discontinuity mark",
          static_cast<double>(s.in_record_errors), 0, 0);
    check("input gap records", static_cast<double>(s.in_gap_records), 1, 0);
    const IngestCounters& ic = s.in.counters;
    check("input frames in the ring (switches x N + the 3 halves of zeros)",
          static_cast<double>(ring_write_count(&s.in_s.v.ring)), static_cast<double>(switches + 3) * N, 0);
    check("ingest: packets", static_cast<double>(ic.packets.load()), static_cast<double>(switches), 0);
    check("ingest: gap frames", static_cast<double>(ic.gap_frames.load()), 3.0 * N, 0);
    check("ingest: sessions (the start, the position back, the restart)", static_cast<double>(ic.sessions.load()), 3, 0);
    check("ingest: positions back", static_cast<double>(ic.position_back.load()), 1, 0);
    check("ingest: discontinuities (the jump, the position back)", static_cast<double>(ic.discontinuities.load()), 2, 0);
    check("ingest: repeats dropped in the burst", static_cast<double>(ic.repeats_dropped.load()), 0, 0);
    check("ingest: packets refused or dropped by the time rule",
          static_cast<double>(ic.refused_packets.load() + ic.time_mismatches.load()), 0, 0);
    // the output
    uint64_t out_wrong = 0;
    for (uint64_t m : s.out_mismatch) out_wrong += m;
    for (size_t k = 0; k < s.out_mismatch.size(); ++k) {
        char name[96];
        std::snprintf(name, sizeof(name), "output %zu: codes in the half that differ from the published frames", k + 1);
        check(name, static_cast<double>(s.out_mismatch[k]), 0, 0);
    }
    check("output samples compared", static_cast<double>(s.out_samples), static_cast<double>(switches) * N * 6, 0);
    check("output records off n0 - L_out and the switch's time, or out of sequence",
          static_cast<double>(s.out_record_errors), 0, 0);
    check("output gap records", static_cast<double>(s.out_gap_records), 1, 0);
    check("output render records (two per half)", static_cast<double>(s.out_render_records), 2.0 * switches, 0);
    check("output frames in the ring (switches x N + the 3 halves skipped)",
          static_cast<double>(ring_write_count(&s.out_s.v.ring)), static_cast<double>(switches + 3) * N, 0);
    check("output: frames skipped", static_cast<double>(s.out.counters.skipped_frames.load()), 3.0 * N, 0);
    check("output: underruns", static_cast<double>(s.out.counters.underruns.load()), 1, 0);
    check("output: samples held at the level limit, some", s.out.counters.clipped_samples.load() > 0 ? 1 : 0, 1, 0);
    // the first record starts the session and carries no time (its first frame sounds L_out after the switch)
    const BlockRecord& first = s.out_s.v.blocks.recs[0];
    check("output: the first record starts the session", (first.flags & BLK_SESSION_START) ? 1 : 0, 1, 0);
    check("output: the first record's time (none: no frame of the stream sounds yet)",
          static_cast<double>(first.qpc_100ns), 0, 0);
    std::printf("  (the other thread polled the counts %llu times)\n", static_cast<unsigned long long>(polls));
    sim_free(&s);
}

// Floats in: the ingest takes them as they are; no output attached: the core makes the output halves silent.
static void check_floats_no_output() {
    std::printf("inputs Float32LSB and Float64LSB, no output attached (outputs Int24LSB and Float64LSB)\n");
    Sim s;
    if (!sim_init(&s, {ASIO_T_FLOAT32LSB, ASIO_T_FLOAT64LSB}, {ASIO_T_INT24LSB, ASIO_T_FLOAT64LSB}, 96, 96, true, false,
                  0, false)) {
        check("set up", 0, 1, 0);
        return;
    }
    check("the ingest takes floats (FMT_F32 = 5)", s.core.ingest_format, FMT_F32, 0);
    for (int i = 0; i < 20; ++i) sim_switch(&s, i & 1, 1000 + static_cast<uint64_t>(i) * s.N, time_of(10000000, i * 64ull, 48000), false, false);
    check("input samples that differ from the driver's values", static_cast<double>(s.in_mismatch), 0, 0);
    check("input records off Eq. (446) or the position", static_cast<double>(s.in_record_errors), 0, 0);
    check("output bytes not silent, or written beyond the half", static_cast<double>(s.silence_errors), 0, 0);
    sim_free(&s);
}

// Floats beyond full scale with integers: the ingest takes words, the floats held at the largest words; no time known.
static void check_mixed_inputs() {
    std::printf("inputs Float32LSB (to +-1.5) and Int24LSB, no time known, input only\n");
    Sim s;
    if (!sim_init(&s, {ASIO_T_FLOAT32LSB, ASIO_T_INT24LSB}, {}, 64, 0, true, false, 0, false)) {
        check("set up", 0, 1, 0);
        return;
    }
    check("the ingest takes full-scale words (FMT_I32 = 4)", s.core.ingest_format, FMT_I32, 0);
    for (int i = 0; i < 20; ++i) sim_switch(&s, i & 1, static_cast<uint64_t>(i) * s.N, 0, false, true);
    check("input samples that differ (floats held at +-1)", static_cast<double>(s.in_mismatch), 0, 0);
    check("input records with a time or off the position", static_cast<double>(s.in_record_errors), 0, 0);
    sim_free(&s);
}

// Why the ingest needs repeats kept (asio_core.h): its default rule takes identical halves less than half a half apart
// for repeats, and a burst of silent halves is just that.
static void check_default_policy_in_a_burst() {
    std::printf("the ingest's default policy in a burst of 8 silent halves 3 us apart\n");
    Sim s;
    if (!sim_init(&s, {ASIO_T_INT32LSB}, {}, 64, 0, true, false, 0, true)) {
        check("set up", 0, 1, 0);
        return;
    }
    for (int i = 0; i < 8; ++i) sim_switch(&s, i & 1, static_cast<uint64_t>(i) * s.N, 10000000 + 30ull * i, true, false);
    check("repeats dropped with the default policy (all but the first)", static_cast<double>(s.in.counters.repeats_dropped.load()), 7, 0);
    sim_free(&s);
}

// Design C's smoothed times (framework_plan.md, Section 110.19): 30 s of switches of 256 frames at 192 kHz whose device
// clock runs 40 ppm slow against the performance counter, the callbacks' times scattered evenly by +-0.6 ms about the
// true line, as the E2x2's USB service scatters them (Section 110.17), with a jump of three halves at 15 s and one
// callback 5 ms late at 20 s. After the loop has settled (5 s), the input records' times must lie on the true line
// within a few tens of microseconds, where the callbacks' own times scatter by about 0.35 ms rms; and since both rings
// started at the same switch and skip the jump alike, their shift must be 0.
static void check_smoothed_times() {
    std::printf("design C's smoothed times: 30 s at 256 frames and 192 kHz, the device's clock 40 ppm slow, the "
                "callbacks scattered by +-0.6 ms, a jump of three halves at 15 s, a callback 5 ms late at 20 s\n");
    Sim s;
    s.N = 256;
    s.fs = 192000;
    if (!sim_init(&s, {ASIO_T_INT32LSB}, {ASIO_T_INT32LSB}, 544, 672, true, true, 4096, false, 0.5)) {
        check("set up", 0, 1, 0);
        return;
    }
    const double per_frame = 1e7 / s.fs * (1.0 + 40e-6);  // 100 ns per frame of the device's clock
    const uint64_t t_start = 10000000;
    const uint64_t age = static_cast<uint64_t>(std::llround(544 * 1e7 / s.fs));
    uint64_t rng = 0x243F6A8885A308D3ull;
    const auto uniform = [&]() {  // in [-1, 1)
        rng = rng * 6364136223846793005ull + 1442695040888963407ull;
        return static_cast<double>(rng >> 11) * 0x1p-52 - 1.0;
    };
    double ss_smooth = 0, max_smooth = 0, ss_raw = 0;
    uint64_t n = 0, p = 0;
    int h = 0;
    const BlockRing* b = &s.in_s.v.blocks;
    for (int i = 0; p < static_cast<uint64_t>(30.0 * s.fs); ++i) {
        if (i == 15 * 750) p += 3 * s.N;  // the jump: three halves skipped
        const double t_true = static_cast<double>(t_start) + static_cast<double>(p) * per_frame;
        double t_cb = t_true + 6000.0 * uniform();
        if (i == 20 * 750) t_cb += 50000.0;  // 5 ms late
        asio_core_switch(&s.core, h, p, static_cast<uint64_t>(std::llround(t_cb)));
        const BlockRecord& rec = b->recs[(b->count->load() - 1) & b->mask];
        if (t_true > static_cast<double>(t_start) + 5e7 && !(rec.flags & BLK_GAP)) {  // after 5 s
            const double want = t_true - static_cast<double>(age);
            const double d_smooth = static_cast<double>(rec.qpc_100ns) - want;
            const double d_raw = t_cb - static_cast<double>(age) - want;
            ss_smooth += d_smooth * d_smooth;
            ss_raw += d_raw * d_raw;
            max_smooth = std::max(max_smooth, std::fabs(d_smooth));
            ++n;
        }
        p += s.N;
        h ^= 1;
    }
    const double rms_smooth_us = std::sqrt(ss_smooth / static_cast<double>(n)) / 10.0;
    const double rms_raw_us = std::sqrt(ss_raw / static_cast<double>(n)) / 10.0;
    std::printf("  (after 5 s: %llu input records; the callbacks' own times scatter by %.1f us rms)\n",
                static_cast<unsigned long long>(n), rms_raw_us);
    check("smoothed input times off the true line, rms (us)", rms_smooth_us, 0.0, 30.0);
    check("smoothed input times off the true line, largest (us)", max_smooth / 10.0, 0.0, 100.0);
    check("the callbacks' own times scatter about 0.35 ms rms (us)", rms_raw_us, 346.4, 20.0);
    check("the rings' shift is known", s.core.ring_shift_valid.load(), 1, 0);
    check("the rings' shift (frames)", static_cast<double>(s.core.ring_shift.load()), 0, 0);
    sim_free(&s);
}

int main() {
    check_types();
    check_schedule();
    check_floats_no_output();
    check_mixed_inputs();
    check_default_policy_in_a_burst();
    check_smoothed_times();
    std::printf("%s: %d failed\n", g_failures ? "FAIL" : "PASS", g_failures);
    return g_failures ? 1 : 0;
}
