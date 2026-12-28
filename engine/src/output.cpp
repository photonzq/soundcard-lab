#include "output.h"

#include "feedback.h"
#include "gen_commands.h"
#include "passthrough.h"

#include <chrono>
#include <cmath>
#include <cstdlib>
#include <cstring>

bool output_init(Output* o, Ring* ring, BlockRing* blocks, EventRing* events, uint32_t stream_id, uint32_t channels,
                 uint32_t sample_rate, uint64_t largest_write, Generator* gen, double level_limit_dbfs) {
    o->ring = ring;
    o->feedback = nullptr;
    o->blocks = blocks;
    o->events = events;
    o->stream_id = stream_id;
    o->channels = channels;
    o->sample_rate = sample_rate;
    o->largest_write = largest_write;
    o->gen = gen;
    // dBFS of an amplitude: L = 20 log10(a), so a = 10^(L / 20); 0 dBFS (the default, the user's choice in
    // framework_plan.md, Section 15) gives a limit of exactly 1, full scale
    o->limit = static_cast<float>(std::pow(10.0, level_limit_dbfs / 20.0));
    o->scratch = static_cast<float*>(std::malloc(static_cast<size_t>(largest_write) * channels * sizeof(float)));
    o->clip_reported = false;
    o->session = 0;
    o->commands = nullptr;
    o->stop_requested = o->stop_resumed = nullptr;
    o->pass = nullptr;
    std::atomic<uint64_t>* all[] = {&o->counters.packets, &o->counters.frames, &o->counters.underruns,
                                    &o->counters.skipped_frames, &o->counters.clipped_samples};
    for (std::atomic<uint64_t>* a : all) a->store(0, std::memory_order_relaxed);
    for (auto& a : o->counters.clipped_channel) a.store(0, std::memory_order_relaxed);
    o->counters.reset_request.store(0, std::memory_order_relaxed);
    o->counters.reset_done.store(0, std::memory_order_relaxed);
    o->counters.slow_renders.store(0, std::memory_order_relaxed);
    o->counters.slow_worst_ppm.store(0, std::memory_order_relaxed);
    o->counters.slow_harmonics.store(0, std::memory_order_relaxed);
    output_new_session(o);
    return o->scratch != nullptr;
}

void output_free(Output* o) {
    std::free(o->scratch);
    o->scratch = nullptr;
}

void output_new_session(Output* o) {
    ++o->session;
    if (o->pass != nullptr) pass_render_restart(o->pass);  // the output's indices start again: measure again
}

// The control outputs (SRC_CONTROL, generator.h): each takes the newest value of its fast demodulator or of the
// controller at this block; a value that is not valid keeps the last one. Until a first value comes, a control output
// plays nothing.
static void control_block(Output* o) {
    Generator* g = o->gen;
    const Controller* c = o->feedback;
    for (uint32_t i = 0; i < g->n_sources; ++i) {
        Source* s = &g->src[i];
        if (s->kind != SRC_CONTROL) continue;
        double x = 0.0;
        bool ok = false;
        if (c != nullptr && s->ctl_quantity == CQ_CONTROLLER) {
            ok = c->cfg.on && c->started;
            x = c->u;
        } else if (c != nullptr && c->fast != nullptr && s->ctl_demod < kFastDemods) {
            FastOut f;
            if (fast_latest(c->fast, s->ctl_demod, &f) && f.valid) {
                ok = true;
                switch (s->ctl_quantity) {
                case CQ_X: x = f.x; break;
                case CQ_Y: x = f.y; break;
                case CQ_R: x = std::hypot(f.x, f.y); break;
                default: x = std::atan2(f.y, f.x); break;
                }
            }
        }
        s->ctl_held = ok ? 0u : 1u;
        if (!s->ctl_have) {
            if (!ok) continue;
            s->ctl_from = s->ctl_to = x;
            s->ctl_have = 1;
            continue;
        }
        s->ctl_from = s->ctl_to;
        if (ok) s->ctl_to = x;
    }
}

// A counter with a single writer (the render thread) and any number of readers: a relaxed load and store instead of
// fetch_add, since no other thread writes it; readers see each value whole because the variable is atomic, but no
// ordering with other memory is implied, which a counter for display does not need.
static void bump(std::atomic<uint64_t>* a, uint64_t n = 1) {
    a->store(a->load(std::memory_order_relaxed) + n, std::memory_order_relaxed);  // one writer
}

// A reset of the counters asked for by another thread, applied here by their one writer; the first clip after it is
// reported again.
static void apply_counter_reset(Output* o) {
    OutputCounters* c = &o->counters;
    const uint32_t rq = c->reset_request.load(std::memory_order_acquire);
    if (rq == c->reset_done.load(std::memory_order_relaxed)) return;
    std::atomic<uint64_t>* reset[] = {&c->packets, &c->underruns, &c->skipped_frames, &c->clipped_samples};
    for (std::atomic<uint64_t>* a : reset) a->store(0, std::memory_order_relaxed);
    for (auto& a : c->clipped_channel) a.store(0, std::memory_order_relaxed);
    o->clip_reported = false;
    c->reset_done.store(rq, std::memory_order_release);
}

const float* output_render(Output* o, uint32_t frames, uint64_t play_position, uint64_t qpc_100ns, uint32_t flags) {
    apply_counter_reset(o);
    if (frames > o->largest_write) frames = static_cast<uint32_t>(o->largest_write);
    const uint64_t n0 = ring_write_count(o->ring);
    if (o->commands != nullptr) gen_commands_apply(o->commands, o->gen, n0);
    if (o->feedback != nullptr) ctl_render(o->feedback, o->gen, n0, frames);
    if (o->pass != nullptr) pass_block(o->pass, o->gen, n0, frames, o->events, o->stream_id, o->session, qpc_100ns);
    control_block(o);
    const auto stopped = [&]() {
        if (!o->stop_requested || !o->commands) return false;
        const uint64_t generation = o->stop_requested->load(std::memory_order_acquire);
        if (generation == o->commands->stop_seen.load(std::memory_order_relaxed)) return false;
        gen_commands_stop(o->commands, o->gen, n0, generation);
        return true;
    };
    bool muted = stopped();
    if (!muted) {
        // timed: a block that takes longer to render than it lasts is counted, the longest kept with its harmonics a
        // frame, for the console (framework_plan.md, Section 133.4)
        const auto t0 = std::chrono::steady_clock::now();
        gen_render(o->gen, n0, frames, o->scratch);
        const double ns = static_cast<double>(
            std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now() - t0).count());
        // the block lasts frames / fs seconds; the render time is kept as millionths of that (1e6 = 100 %), clamped
        // to 4e9 (4000 times the block's length), which still fits a uint32_t (largest 4 294 967 295), so the
        // conversion cannot overflow
        const double block_ns = o->sample_rate > 0 ? 1e9 * frames / o->sample_rate : 0.0;
        if (block_ns > 0.0 && ns > block_ns) {
            o->counters.slow_renders.fetch_add(1, std::memory_order_relaxed);
            const double ppm = 1e6 * ns / block_ns;
            const uint32_t q = ppm < 4e9 ? static_cast<uint32_t>(ppm) : 4000000000u;
            if (q > o->counters.slow_worst_ppm.load(std::memory_order_relaxed)) {
                o->counters.slow_harmonics.store(o->gen->harmonics_frame, std::memory_order_relaxed);
                o->counters.slow_worst_ppm.store(q, std::memory_order_relaxed);
            }
        }
        muted = stopped();
    }
    if (muted) std::memset(o->scratch, 0, static_cast<size_t>(frames) * o->channels * sizeof(float));
    // Both paths are done with the borrowed pass-through samples, including a stop before gen_render.
    if (o->pass != nullptr) pass_finish_block(o->pass, o->gen);
    // The level limit: no sample leaves beyond it, whatever the settings.
    // A hard clip (each sample clamped to [-limit, +limit]), counted per sample and per channel; it is a protection,
    // not a signal path, so its distortion is reported (EV_CLIPPED, the counters) rather than avoided.
    uint64_t clipped = 0;
    uint64_t per_channel[kClipChannels] = {};
    const uint32_t C = o->channels;
    for (uint32_t f = 0; f < frames; ++f) {
        float* row = o->scratch + static_cast<size_t>(f) * C;
        for (uint32_t ch = 0; ch < C; ++ch) {
            const float v = row[ch];
            if (v > o->limit) row[ch] = o->limit;
            else if (v < -o->limit) row[ch] = -o->limit;
            else continue;
            ++clipped;
            if (ch < kClipChannels) ++per_channel[ch];
        }
    }
    if (clipped > 0) {
        bump(&o->counters.clipped_samples, clipped);
        for (uint32_t ch = 0; ch < kClipChannels; ++ch)
            if (per_channel[ch]) bump(&o->counters.clipped_channel[ch], per_channel[ch]);
        if (!o->clip_reported)
            event_write(o->events, o->stream_id, EV_CLIPPED, n0, qpc_100ns, o->session, clipped, 0, nullptr);
        o->clip_reported = true;
    }
    if (n0 == 0) flags |= BLK_SESSION_START;
    BlockRecord rec = {n0, play_position, qpc_100ns, frames, flags};
    blocks_append(o->blocks, &rec);
    ring_write(o->ring, o->scratch, frames);
    bump(&o->counters.packets);
    bump(&o->counters.frames, frames);
    return o->scratch;
}

void output_note_interruptions(Output* o, uint64_t count) {
    if (count > 0) bump(&o->counters.underruns, count);
}

void output_skip(Output* o, uint64_t frames, uint64_t play_position, uint64_t qpc_100ns) {
    const uint64_t n0 = ring_write_count(o->ring);
    // the record's frame count is 32 bits: a longer gap is recorded as 0xFFFFFFFF (2^32 - 1, the largest value), while
    // the ring below still moves on by the full count
    BlockRecord rec = {n0, play_position, qpc_100ns,
                       static_cast<uint32_t>(frames < 0xFFFFFFFFu ? frames : 0xFFFFFFFFu), BLK_GAP};
    blocks_append(o->blocks, &rec);
    uint64_t left = frames;
    // (Eq. 7 of framework_plan.md, Section 5: a reader trusts frames up to C - K behind the published count, K being
    // the largest single write, so no single publication may exceed K frames)
    while (left > 0) {  // in pieces of at most K, each published (Eq. 7)
        uint64_t piece = left < o->largest_write ? left : o->largest_write;
        ring_write_zeros(o->ring, piece);
        left -= piece;
    }
    bump(&o->counters.underruns);
    bump(&o->counters.skipped_frames, frames);
    event_write(o->events, o->stream_id, EV_UNDERRUN, n0, qpc_100ns, o->session, frames, play_position, nullptr);
}
