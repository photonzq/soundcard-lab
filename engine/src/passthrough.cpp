#include "passthrough.h"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdlib>
#include <cstring>
#include <thread>

static_assert(std::atomic<PassInput*>::is_always_lock_free, "The render thread must borrow its input without locking");

static const double kPiP = 3.14159265358979323846;
// kFar stands for "no missing frame within the window": any value of at least the longest ramp R gives the weight 1
// (pass_ramp_weight), and a quarter of the 64-bit range leaves room for the + 1 steps of make_gate, which stop at kFar,
// without any risk of wrapping around.
static const uint64_t kFar = UINT64_MAX / 4;  // "no missing frame within the window"

// ---- the input ------------------------------------------------------------------------------------------------------

PassInput* pass_input_make(StreamViews* raw, StreamViews* filtered, uint32_t channels, uint32_t sample_rate,
                           uint64_t cap_frames) {
    if (raw == nullptr || channels == 0 || cap_frames == 0) return nullptr;
    PassInput* in = static_cast<PassInput*>(std::calloc(1, sizeof(PassInput)));
    if (in == nullptr) return nullptr;
    in->rings[PASS_FILTERED] = filtered;
    in->rings[PASS_RAW] = raw;
    in->channels = channels;
    in->sample_rate = sample_rate;
    in->largest_write = raw->hdr->largest_write_frames;
    in->cap = cap_frames;
    in->recs_cap = raw->blocks.capacity;
    bool ok = true;
    for (int r = 0; r < 2; ++r) {
        in->data[r] = static_cast<float*>(std::calloc(static_cast<size_t>(cap_frames) * channels, sizeof(float)));
        in->gate[r] = static_cast<float*>(std::calloc(static_cast<size_t>(cap_frames), sizeof(float)));
        in->status[r] = static_cast<uint8_t*>(std::calloc(static_cast<size_t>(cap_frames), 1));
        ok = ok && in->data[r] && in->gate[r] && in->status[r];
    }
    in->recs = static_cast<BlockRecord*>(std::calloc(static_cast<size_t>(in->recs_cap), sizeof(BlockRecord)));
    if (!ok || in->recs == nullptr) {
        pass_input_free(in);
        return nullptr;
    }
    return in;
}

void pass_input_free(PassInput* in) {
    if (in == nullptr) return;
    for (int r = 0; r < 2; ++r) {
        std::free(in->data[r]);
        std::free(in->gate[r]);
        std::free(in->status[r]);
    }
    std::free(in->recs);
    std::free(in);
}

// ---- set-up and hand-over -------------------------------------------------------------------------------------------

static void reset_timing(PassThrough* p) {
    p->resume_pending = false;
    p->state = PASS_OFF;
    p->L = p->least = 0;
    p->headroom_min = 0;
    p->since_bad[0] = p->since_bad[1] = 0;
    p->in_missing_run = false;
    p->have_headroom0 = p->drift_reported = false;
    p->drift = 0;
    p->missing = 0;
}

void pass_init(PassThrough* p) {
    p->input.store(nullptr, std::memory_order_relaxed);
    p->input_generation.store(0, std::memory_order_relaxed);
    p->finished_generation.store(0, std::memory_order_relaxed);
    p->block_generation = 0;
    // The settings before any code 44: a margin T_m of 2 ms (framework_plan.md, Section 30.5, Table 60: "a setting of
    // 0.5, 1, 2 or 5 ms, 2 ms at start"; interfaces.md, Section 23.2: "The engine starts with 2 ms, 0 and 0 dB"),
    // latency 0 (the least offset plus the margin), Delta 0 (none measured yet), and ramps capped at 240 frames. The
    // 240 is a design choice, 5 ms at 48 kHz, that holds only until the output opens: engine_main.cpp then sets the
    // cap to the generator queue's ramp (pass_set_ramp_max; --ramp-ms, 10 ms by default) at the rate opened, and code
    // 44 sets it the same way (CMD_PASS_SET). Before that change the cap stayed at 240 frames until a code 44, which
    // the gateway sends only for settings other than the defaults, so that above 120 kHz, where the 2 ms margin
    // exceeds 240 frames, the ramps were shorter than the margin and than the generator's ramp.
    p->pending = PassConfig{0.002, 0.0, 0.0, 240};
    p->cfg_seq.store(0, std::memory_order_relaxed);
    p->cfg_seen = 0;
    p->cfg = p->pending;
    p->seen_input = nullptr;
    p->timed_filtered = false;
    reset_timing(p);
    p->measure_end = 0;
    p->headroom0 = 0;
    p->win_min = INT64_MAX;
    p->win_end = 0;
    p->st_seq.store(0, std::memory_order_relaxed);
    std::memset(&p->st, 0, sizeof(p->st));
}

// The seqlock's writer (passthrough.h, Threads): the count made odd, a release fence so that the odd count is visible
// before any of the new data, the data, and the even count stored with release so that the data are visible before it.
void pass_configure(PassThrough* p, const PassConfig* c) {
    const uint64_t s = p->cfg_seq.load(std::memory_order_relaxed);
    p->cfg_seq.store(s + 1, std::memory_order_relaxed);
    std::atomic_thread_fence(std::memory_order_release);
    p->pending = *c;
    p->cfg_seq.store(s + 2, std::memory_order_release);
}

    // The command thread is the seqlock's only writer, so it may read `pending` directly: no write can be in progress.
void pass_set_ramp_max(PassThrough* p, uint32_t ramp_max) {
    PassConfig c = p->pending;
    c.ramp_max = ramp_max;
    pass_configure(p, &c);
}

bool pass_swap_input(PassThrough* p, PassInput* in, bool render_running, uint32_t wait_ms, PassInput** old) {
    *old = p->input.exchange(in, std::memory_order_acq_rel);
    // Publish after the exchange. A renderer that acquires this generation must see at least this input
    // update. Blocks that ran while the main thread was preempted before the exchange cannot count.
    const uint64_t generation = p->input_generation.fetch_add(1, std::memory_order_release) + 1;
    if (!render_running || *old == nullptr) return true;
    const auto deadline = std::chrono::steady_clock::now() + std::chrono::milliseconds(wait_ms);
    // The main thread polls every millisecond (a design choice; it sets how soon after the render thread's
    // acknowledgement the main thread sees it). The engine passes a wait of up to 1 s (interfaces.md,
    // Section 23.4). Only the main thread waits; the render thread never does.
    while (p->finished_generation.load(std::memory_order_acquire) != generation) {
        if (std::chrono::steady_clock::now() >= deadline) return false;
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
    }
    return true;
}

void pass_render_restart(PassThrough* p) {
    p->seen_input = nullptr;  // the next block starts again as for a new input
}

// The seqlock's reader (passthrough.h, Threads; Boehm 2012, Figure 6): an acquire load of the count, a copy, an acquire
// fence, a relaxed load of the count; the copy is kept when the count was even and did not change. The render thread
// writes the status once per block. 1000 tries is a design choice, after which the caller reports "status busy, ask
// again" (interfaces.md, Section 23.2, code 45).
bool pass_status(const PassThrough* p, PassStatus* out) {
    for (int tries = 0; tries < 1000; ++tries) {
        const uint64_t s1 = p->st_seq.load(std::memory_order_acquire);
        if (s1 & 1) continue;
        PassStatus copy = p->st;
        std::atomic_thread_fence(std::memory_order_acquire);
        if (p->st_seq.load(std::memory_order_relaxed) != s1) continue;
        *out = copy;
        return true;
    }
    return false;
}

// The rising half of a Hann window sampled at half-frame offsets (passthrough.h, the derivation and its source).
double pass_ramp_weight(uint64_t d, uint32_t R) {
    if (R == 0 || d >= R) return 1.0;
    return 0.5 - 0.5 * std::cos(kPiP * (static_cast<double>(d) + 0.5) / R);
}

// ---- render thread --------------------------------------------------------------------------------------------------

// The render thread's seqlock reader for the settings: it never waits; a count that is odd or changes during the copy
// leaves the old settings in force until the next block.
static void take_config(PassThrough* p, bool* changed) {
    const uint64_t s1 = p->cfg_seq.load(std::memory_order_acquire);
    if (s1 == p->cfg_seen || (s1 & 1)) return;
    PassConfig c = p->pending;
    std::atomic_thread_fence(std::memory_order_acquire);
    if (p->cfg_seq.load(std::memory_order_relaxed) != s1) return;  // being written: take it at the next block
    p->cfg = c;
    p->cfg_seen = s1;
    *changed = true;
}

static void publish(PassThrough* p, uint64_t n0, int64_t headroom) {
    const uint64_t s = p->st_seq.load(std::memory_order_relaxed);
    p->st_seq.store(s + 1, std::memory_order_relaxed);
    std::atomic_thread_fence(std::memory_order_release);
    p->st.state = p->state;
    p->st.L = p->L;
    p->st.least = p->least;
    p->st.missing = p->missing;
    p->st.headroom = headroom;
    p->st.headroom_min = p->headroom_min;
    p->st.drift = p->drift;
    p->st.index = n0;
    p->st_seq.store(s + 2, std::memory_order_release);
}

void pass_finish_block(PassThrough* p, Generator* g) {
    // Both generator rows and input modulators borrow these arrays. Release them before the main
    // thread can reclaim the old input. A request arriving mid-block belongs to a later block.
    g->pass = {};
    p->finished_generation.store(p->block_generation, std::memory_order_release);
}

// Read `want` frames of ring view v from index `from` (which may be negative) into in->data[r], and classify each.
static void read_ring(PassInput* in, int r, const StreamViews* v, int64_t from, uint64_t want, uint32_t frames) {
    const uint32_t C = in->channels;
    float* data = in->data[r];
    uint8_t* st = in->status[r];
    std::memset(st, 0, static_cast<size_t>(want));
    // input index x sits at buffer position x - from; indices below 0 do not exist (missing)
    const int64_t end = from + static_cast<int64_t>(want);
    if (end <= 0) return;
    const int64_t s = from < 0 ? 0 : from;
    const uint64_t off = static_cast<uint64_t>(s - from);
    LossyCopy c = ring_copy_lossy(&v->ring, static_cast<uint64_t>(s), static_cast<uint64_t>(end - s), in->largest_write,
                                  data + off * C);
    // ring_copy_lossy puts the first valid frame at its out[0]: move it to its own place (frames before it were
    // overwritten and stay missing)
    // When the ring no longer holds the start, ring_copy_lossy starts at its oldest intact frame and copies up to
    // `want - off` frames from there, which can lie beyond this window: only the part inside the window is ours, so
    // the move never writes past the buffer's `want` frames (framework_plan.md, Section 160.6).
    const uint64_t at = static_cast<uint64_t>(static_cast<int64_t>(c.first_index) - from);
    const uint64_t got = at >= want ? 0 : std::min<uint64_t>(c.frames, want - at);
    if (got > 0 && at != off) std::memmove(data + at * C, data + off * C, static_cast<size_t>(got) * C * sizeof(float));
    for (uint64_t k = at; k < at + got; ++k) st[k] = 1;
    // frames not written yet: missing within the block, not known yet within the lookahead
    for (uint64_t k = 0; k < want; ++k)
        if (from + static_cast<int64_t>(k) >= static_cast<int64_t>(c.write_count)) st[k] = k < frames ? 0 : 2;
    // gaps, silent records and breaks from the block records
    bool complete = false;
    const uint64_t n = blocks_copy_since(&v->blocks, s, in->recs, in->recs_cap, &complete);
    for (uint64_t j = 0; j < n; ++j) {
        const BlockRecord* b = &in->recs[j];
        if ((b->flags & kBreakFlags) == 0) continue;
        const int64_t a = static_cast<int64_t>(b->first_index) - from;
        if (b->flags & (BLK_GAP | BLK_SILENT)) {
            const int64_t e = a + static_cast<int64_t>(b->frames);
            for (int64_t k = a < 0 ? 0 : a; k < e && k < static_cast<int64_t>(want); ++k) st[k] = 0;
        } else if (a >= 0 && a < static_cast<int64_t>(want)) {
            st[a] = 0;  // a break: its first frame is cut, so that the data on either side ramp
        }
    }
}

// The gate of ring r from its status: 0 on missing frames, ramps of R frames before (as far as seen) and after them.
static void make_gate(PassThrough* p, PassInput* in, int r, uint64_t want, uint32_t frames, uint32_t R) {
    const uint8_t* st = in->status[r];
    float* gate = in->gate[r];
    // good frames after k before the next missing one within the window (kFar if none)
    uint64_t ahead = kFar;
    for (uint64_t k = want; k-- > 0;) {
        if (st[k] == 0) {
            ahead = 0;  // for k - 1: no good frame between it and this missing one
            continue;
        }
        if (k < frames) gate[k] = static_cast<float>(pass_ramp_weight(ahead, R));
        ahead = ahead >= kFar ? kFar : ahead + 1;
    }
    uint64_t b = p->since_bad[r];
    for (uint32_t k = 0; k < frames; ++k) {
        if (st[k] == 0) {
            gate[k] = 0.0f;
            b = 0;
            continue;
        }
        gate[k] = static_cast<float>(gate[k] * pass_ramp_weight(b, R));
        b = b >= kFar ? kFar : b + 1;
    }
    p->since_bad[r] = b;
}

void pass_block(PassThrough* p, Generator* g, uint64_t n0, uint32_t frames, EventRing* events, uint32_t stream_id,
                uint32_t session, uint64_t qpc_100ns) {
    g->pass = {};
    bool changed = false;
    take_config(p, &changed);
    bool uses[2] = {false, false};
    for (uint32_t i = 0; i < g->n_sources; ++i)
        if (g->src[i].kind == SRC_PASS && g->src[i].pass_ring <= PASS_RAW) uses[g->src[i].pass_ring] = true;
    const uint32_t mod_rings = gen_mod_input_rings(g);  // a row modulated by an input (gen_mod.h)
    for (int r = 0; r < 2; ++r)
        if ((mod_rings >> r) & 1u) uses[r] = true;

    // Seeing the new generation guarantees that the pointer exchange is visible. If a swap falls between
    // these loads we can borrow the new input but only acknowledge the older request, which is safe.
    p->block_generation = p->input_generation.load(std::memory_order_acquire);
    PassInput* in = p->input.load(std::memory_order_acquire);
    const bool active = uses[PASS_RAW] || uses[PASS_FILTERED];
    const StreamViews* views[2] = {};
    if (active && in != nullptr) {
        views[PASS_RAW] = in->rings[PASS_RAW];
        views[PASS_FILTERED] = in->rings[PASS_FILTERED] ? in->rings[PASS_FILTERED] : views[PASS_RAW];
    }
    // ingest_packet publishes raw first. Adding raw to a filtered route cannot delay it, but switching
    // between raw alone and a distinct filtered stream changes which publication can limit the offset.
    const bool needs_filtered = uses[PASS_FILTERED] && views[PASS_FILTERED] != views[PASS_RAW];
    if (changed || in != p->seen_input || (active && needs_filtered != p->timed_filtered)) {
        p->seen_input = in;
        p->timed_filtered = needs_filtered;
        reset_timing(p);
    }
    if (!active) {  // nothing to play: keep the offset for the next source
        p->resume_pending = p->state == PASS_PLAYING;
        if (!p->resume_pending) p->state = PASS_OFF;
        publish(p, n0, 0);
        return;
    }
    if (in == nullptr) {
        p->state = PASS_NO_INPUT;
        publish(p, n0, 0);
        return;
    }
    if (in->sample_rate != g->sample_rate) {
        p->state = PASS_RATE_DIFFERS;
        publish(p, n0, 0);
        return;
    }
    const double fs = g->sample_rate;
    // All routes share L. Only frames published by every ring being read are available to the block.
    uint64_t w = UINT64_MAX;
    for (int r = 0; r < 2; ++r)
        if (uses[r]) w = std::min(w, views[r]->ring.counts->write_count.load(std::memory_order_acquire));
    // The block plays input frames n0 - L .. n0 + frames - 1 - L; the last must have been written, n0 + frames - 1 - L
    // <= w - 1, which is L >= n0 + frames - w (interfaces.md, Section 23.4): `need` is the least offset at this block.
    // m is the margin T_m in frames, rounded to the nearest.
    const int64_t need = static_cast<int64_t>(n0 + frames) - static_cast<int64_t>(w);  // L must be at least this
    const int64_t m = static_cast<int64_t>(std::llround(p->cfg.margin_s * fs));
    // The margin in the offset, m_off, covers the jitter between the capture and the render thread. An input ingested
    // in the same driver callback, before this render (an ASIO stream), has none: the margin is left out of L, of the
    // check after idle and of the refusal below (framework plan, Section 160.3, case C). The ramps and the drift's
    // limit keep m.
    const int64_t m_off = in->same_callback ? 0 : m;
    // The largest offset whose frames every ring read still holds at this block: the frame n0 - L must not be older
    // than the oldest intact one, w + K - capacity (ring_oldest_intact, ring.h), K being the input's largest write. A
    // larger L reads only overwritten frames: a latency set against a Delta that went stale when the output was opened
    // again (its index starts at 0 while the input's runs on), or a long drift between two clocks. Such an L is
    // refused when chosen and measured again when reached (framework plan, Section 160.6).
    uint64_t capacity = UINT64_MAX;
    for (int r = 0; r < 2; ++r)
        if (uses[r]) capacity = std::min(capacity, views[r]->ring.capacity);
    // n0 - L >= w + K - capacity rearranged: L <= n0 - w - K + capacity.
    const int64_t most = static_cast<int64_t>(n0) - static_cast<int64_t>(w) - static_cast<int64_t>(in->largest_write) +
                         static_cast<int64_t>(capacity);
    // Capture and playback can advance by different amounts while no source reads the input. Check
    // the reserve before playing the first block back. Never move a running loop in response to jitter.
    if (p->resume_pending) {
        p->resume_pending = false;
        if (p->L < need + m_off || p->L > most) {
            reset_timing(p);
        } else {
            // The idle interval supplied no headroom samples. Start a full window for the drift check.
            p->win_min = INT64_MAX;
            p->win_end = n0 + static_cast<uint64_t>(std::llround(fs));
            p->in_missing_run = false;
        }
    }
    if (p->state == PASS_PLAYING && p->L > most) reset_timing(p);  // the input ran ahead by more than the rings hold
    if (p->state != PASS_MEASURING && p->state != PASS_PLAYING && p->state != PASS_REFUSED) {
        p->state = PASS_MEASURING;
        p->least = need;
        p->measure_end = n0 + static_cast<uint64_t>(std::llround(kPassMeasureSeconds * fs));
    }
    if (p->state == PASS_MEASURING) {
        if (need > p->least) p->least = need;
        if (n0 + frames >= p->measure_end) {
            if (p->cfg.latency_s > 0.0) {
                // A latency D / fs set by the user: D = L + Delta (plan Eq. 84), so L = round(latency fs - Delta).
                const int64_t Lf = static_cast<int64_t>(std::llround(p->cfg.latency_s * fs - p->cfg.delta));
                if (Lf < p->least + m_off || Lf > most) {
                    p->state = PASS_REFUSED;
                    p->L = Lf;
                } else {
                    p->state = PASS_PLAYING;
                    p->L = Lf;
                }
            } else {
                p->state = PASS_PLAYING;
                p->L = p->least + m_off;
            }
            event_write(events, stream_id, EV_PASS_OFFSET, n0, qpc_100ns, session, static_cast<uint64_t>(p->L),
                        static_cast<uint64_t>(p->least), p->state == PASS_REFUSED ? "refused" : "playing");
            p->since_bad[0] = p->since_bad[1] = 0;  // ramp in
            p->headroom_min = p->state == PASS_PLAYING ? INT64_MAX : 0;  // no playback samples when refused
            p->win_min = INT64_MAX;
            p->win_end = n0 + static_cast<uint64_t>(std::llround(fs));
        }
    }
    if (p->state != PASS_PLAYING) {
        publish(p, n0, 0);
        return;
    }
    const int64_t headroom = p->L - need;
    if (headroom < p->headroom_min) p->headroom_min = headroom;
    if (headroom < p->win_min) p->win_min = headroom;
    if (n0 + frames >= p->win_end) {  // a second of output has ended: its smallest headroom
        if (!p->have_headroom0) {
            p->have_headroom0 = true;
            p->headroom0 = p->win_min;
        } else {
            p->drift = p->win_min - p->headroom0;
            // The drift's limit is the margin (interfaces.md, Section 23.4: "A difference beyond the margin gives
            // EV_PASS_DRIFT"), at least one frame so that a margin that rounds to 0 frames does not report jitter.
            const int64_t lim = m > 0 ? m : 1;
            if (!p->drift_reported && (p->drift > lim || p->drift < -lim)) {
                p->drift_reported = true;
                event_write(events, stream_id, EV_PASS_DRIFT, n0, qpc_100ns, session,
                            static_cast<uint64_t>(p->drift), static_cast<uint64_t>(p->L), "drift");
            }
        }
        p->win_min = INT64_MAX;
        p->win_end = n0 + frames + static_cast<uint64_t>(std::llround(fs));
    }
    // the ramps at missing frames, and the lookahead that shows missing frames before they are played
    // R = min(T_m fs, the generator's ramp), at least 1 frame (passthrough.h); the lookahead reads R frames beyond
    // the block, as far as the buffer allows.
    uint32_t R = static_cast<uint32_t>(m > 0 ? m : 1);
    if (p->cfg.ramp_max > 0 && R > p->cfg.ramp_max) R = p->cfg.ramp_max;
    uint64_t want = static_cast<uint64_t>(frames) + R;
    if (want > in->cap) want = in->cap;
    const uint32_t f = frames < want ? frames : static_cast<uint32_t>(want);
    const int64_t from = static_cast<int64_t>(n0) - p->L;
    for (int r = 0; r < 2; ++r) {
        if (!uses[r]) continue;
        read_ring(in, r, views[r], from, want, f);
        for (uint64_t k = f; k < frames && k < want; ++k) in->status[r][k] = 0;
        make_gate(p, in, r, want, f, R);
        g->pass.data[r] = in->data[r];
        g->pass.gate[r] = in->gate[r];
    }
    g->pass.channels = in->channels;
    g->pass.frames = f;  // frames beyond the buffer (a block longer than it) play silence
    // missing frames: counted once per frame, an event at the start of each run
    uint64_t run_start = 0, run_len = 0;
    auto flush = [&]() {
        if (run_len == 0) return;
        if (!p->in_missing_run || run_start > 0)
            event_write(events, stream_id, EV_PASS_MISSING, n0 + run_start, qpc_100ns, session, run_len,
                        static_cast<uint64_t>(from) + run_start, nullptr);
        p->missing += run_len;
        run_len = 0;
    };
    bool last_bad = false;
    for (uint32_t k = 0; k < frames; ++k) {
        bool bad = k >= f;
        for (int r = 0; r < 2 && !bad; ++r) bad = uses[r] && in->status[r][k] == 0;
        if (bad) {
            if (run_len == 0) run_start = k;
            ++run_len;
        } else if (run_len > 0) {
            flush();
            p->in_missing_run = false;
        }
        last_bad = bad;
    }
    flush();
    p->in_missing_run = last_bad;
    publish(p, n0, headroom);
}
