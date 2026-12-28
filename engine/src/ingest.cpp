#include "ingest.h"

#include "input_filter.h"

#include "feedback.h"

#include <cstdlib>
#include <cstring>

bool ingest_init(Ingest* in, Ring* ring, BlockRing* blocks, EventRing* events, SampleFormat format, uint32_t channels,
                 uint32_t sample_rate, uint64_t largest_write, uint64_t gap_max) {
    in->ring = ring;
    in->fast = nullptr;
    in->filter = nullptr;
    in->channel_map.store(0, std::memory_order_relaxed);
    in->applied_channel_map = 0;
    in->blocks = blocks;
    in->events = events;
    in->stream_id = 0;
    in->format = format;
    in->channels = channels;
    in->sample_rate = sample_rate;
    in->largest_write = largest_write;
    uint64_t limit = ring->capacity - largest_write;
    in->gap_max = gap_max < limit ? gap_max : limit;
    in->session_offset = 0;
    in->session = 0;
    in->session_open = false;
    in->refusal_pending = false;
    in->position_tolerance = 0;
    in->drop_repeats = true;
    in->repeat_reported = false;
    in->prev_raw =
        static_cast<uint8_t*>(std::malloc(static_cast<size_t>(largest_write) * format_bytes(format) * channels));
    in->zr_len = static_cast<uint32_t*>(std::calloc(channels, sizeof(uint32_t)));
    in->zr_first = static_cast<uint64_t*>(std::calloc(channels, sizeof(uint64_t)));
    in->zr_armed = static_cast<uint8_t*>(std::calloc(channels, sizeof(uint8_t)));
    in->prev_frames = 0;
    in->prev_qpc = 0;
    in->has_prev = false;
    in->time_tolerance = 0;
    in->last_position = 0;
    in->last_qpc = 0;
    in->has_last = false;
    in->exact_next = false;
    in->has_cand = false;
    in->cand_position = in->cand_qpc = in->drop_shift = 0;
    IngestCounters* c = &in->counters;
    std::atomic<uint64_t>* all[] = {&c->packets,         &c->frames,          &c->gap_events,
                                    &c->gap_frames,      &c->refused_packets, &c->discontinuities,
                                    &c->timestamp_errors, &c->silent_packets, &c->sessions,
                                    &c->position_back,   &c->long_gaps,       &c->repeats_dropped,
                                    &c->position_corrections, &c->largest_correction, &c->time_mismatches, &c->clipped_samples};
    for (std::atomic<uint64_t>* a : all) a->store(0, std::memory_order_relaxed);
    c->reset_request.store(0, std::memory_order_relaxed);
    c->reset_done.store(0, std::memory_order_relaxed);
    return in->prev_raw != nullptr && in->zr_len != nullptr && in->zr_first != nullptr && in->zr_armed != nullptr;
}

void ingest_free(Ingest* in) {
    std::free(in->prev_raw);
    in->prev_raw = nullptr;
    std::free(in->zr_len);
    std::free(in->zr_first);
    std::free(in->zr_armed);
    in->zr_len = nullptr;
    in->zr_first = nullptr;
    in->zr_armed = nullptr;
}

// Zeros the ingest writes itself (a gap, a silent packet) or a new session: no channel's run continues across them, and
// each channel waits for a non-zero sample again (framework_plan.md, Section 77).
static void zero_runs_clear(Ingest* in) {
    if (in->zr_len == nullptr) return;
    for (uint32_t c = 0; c < in->channels; ++c) {
        in->zr_len[c] = 0;
        in->zr_armed[c] = 0;
    }
}

// The runs of exact zeros in `frames` frames just written at ring index `first` (after the channel mapping): a run longer
// than kZeroRunFlag after a non-zero sample on its channel is reported when it passes that length (arg1 0) and again
// with its length when it ends (EV_ZERO_RUN).
static void zero_runs_scan(Ingest* in, const sample_t* f, uint64_t frames, uint64_t first) {
    if (in->zr_len == nullptr) return;
    const uint32_t ch = in->channels;
    for (uint64_t i = 0; i < frames; ++i) {
        const sample_t* x = f + i * ch;
        for (uint32_t c = 0; c < ch; ++c) {
            if (x[c] == 0.0f) {
                if (!in->zr_armed[c]) continue;
                if (in->zr_len[c] == 0) in->zr_first[c] = first + i;
                if (in->zr_len[c] < UINT32_MAX) ++in->zr_len[c];
                if (in->zr_len[c] == kZeroRunFlag + 1)
                    event_write(in->events, in->stream_id, EV_ZERO_RUN, in->zr_first[c], 0, in->session, c, 0, nullptr);
            } else {
                if (in->zr_len[c] > kZeroRunFlag)
                    event_write(in->events, in->stream_id, EV_ZERO_RUN, in->zr_first[c], 0, in->session, c,
                                in->zr_len[c], nullptr);
                in->zr_len[c] = 0;
                in->zr_armed[c] = 1;
            }
        }
    }
}

void ingest_set_time_tolerance(Ingest* in, uint64_t frames) { in->time_tolerance = frames; }

void ingest_set_policy(Ingest* in, uint64_t position_tolerance, bool drop_repeats) {
    in->position_tolerance = position_tolerance;
    in->drop_repeats = drop_repeats;
}

void ingest_end_session(Ingest* in) {
    in->session_open = false;
    in->has_prev = false;
    in->has_last = false;
    in->has_cand = false;
    in->drop_shift = 0;
}

// The capture thread is the counters' only writer, so a relaxed load and store cannot lose an increment, and they
// avoid the locked instruction a fetch_add costs; readers see each value whole, since the counter is atomic.
static void bump(std::atomic<uint64_t>* a, uint64_t n = 1) {
    a->store(a->load(std::memory_order_relaxed) + n, std::memory_order_relaxed);  // one writer: no read-modify-write
}

// Start a session whose first packet, at device position p, gets index w.
static void start_session(Ingest* in, uint64_t p, uint64_t w, uint64_t qpc) {
    // o_s = w - p, so that n = p + o_s = w for this packet (plan Section 4, Eq. 3). Unsigned arithmetic wraps modulo
    // 2^64, so the offset is right even when p > w, and n = p + o_s comes out right for every later p.
    in->session_offset = w - p;  // modulo 2^64, like all index arithmetic
    in->session_open = true;
    in->repeat_reported = false;
    in->exact_next = false;
    zero_runs_clear(in);
    ++in->session;
    bump(&in->counters.sessions);
    event_write(in->events, in->stream_id, EV_SESSION_START, w, qpc, in->session, p, 0, nullptr);
}

// The channel mapping of a two-channel piece, in place: 1 left on both, 2 right on both, 3 swapped.
static void map_channels(sample_t* f, uint64_t frames, uint32_t map) {
    for (uint64_t i = 0; i < frames; ++i, f += 2) {
        const sample_t l = f[0], r = f[1];
        if (map == CHMAP_LL) f[1] = l;
        else if (map == CHMAP_RR) f[0] = r;
        else if (map == CHMAP_RL) f[0] = r, f[1] = l;
    }
}

// Write n frames at the current index. src is in device format, or null for gap/silent zeros. Publish each piece of
// at most K frames before starting the next. A piece may cross the storage boundary and use two conversion spans.
static void write_frames(Ingest* in, const uint8_t* src, uint64_t n, uint32_t map) {
    Ring* r = in->ring;
    const uint64_t frame_bytes = uint64_t{format_bytes(in->format)} * in->channels;
    uint64_t w = ring_write_count(r);
    while (n > 0) {
        uint64_t piece = n < in->largest_write ? n : in->largest_write;
        uint64_t done = 0;
        while (done < piece) {
            uint64_t span = piece - done;
            uint64_t contiguous = ring_contiguous(r, w + done);
            if (span > contiguous) span = contiguous;
            sample_t* dst = ring_frame(r, w + done);
            if (src != nullptr) {
                convert_to_samples(in->format, src, dst, span * in->channels);
                if (map != 0) map_channels(dst, span, map);
                // Count the selected channels before filtering. The positive int16 rail is below 1 FS.
                // The thresholds: for int16 the two rail codes themselves, +32767 / 32768 = 1 - 2^-15 and
                // -32768 / 32768 = -1 exactly (sample.cpp's scaling); for the other formats |x| >= 0.99999, which
                // is -8.7e-5 dBFS (the float nearest 0.99999 is 0.99998999). That catches the 24-bit rails
                // (1 - 2^-23 = 0.99999988 and -1), the 32-bit maximum, which reads exactly 1.0f after rounding
                // (sample.cpp), and float samples at or beyond full scale; it also counts the 84 positive 24-bit codes
                // from 8388524 = 0.99998999 x 2^23 up, and as many negative ones, as at the rail. Plan Section 37.9
                // and interfaces.md Section 28.4 state this counter's rule, and the same |x| >= 0.99999 is the test of
                // a clipped window elsewhere in the engine (interfaces.md, Section 13.10); the exact value 0.99999 is
                // a design choice.
                const float rail = in->format == FMT_I16 ? 32767.0f / 32768.0f : 0.99999f;
                uint64_t clips = 0;
                for (uint64_t i = 0; i < span * in->channels; ++i)
                    clips += dst[i] >= rail || dst[i] <= (in->format == FMT_I16 ? -1.0f : -rail);
                if (clips) bump(&in->counters.clipped_samples, clips);
                zero_runs_scan(in, dst, span, w + done);
            } else {
                std::memset(dst, 0, static_cast<size_t>(span * in->channels) * sizeof(sample_t));
                zero_runs_clear(in);
            }
            if (src != nullptr) src += span * frame_bytes;
            done += span;
        }
        w += piece;
        ring_publish(r, w);
        n -= piece;
    }
}

// A repeat: the same frames as the previous packet, with a time stamp that advanced by less than half of that
// packet's duration, which no packet of new frames can have. Both times must be the device's: a time estimated from a
// read's return (BLK_TIMESTAMP_ERROR) says nothing of when the frames were captured, and two packets drained from a
// backlog can come a millisecond apart with the same samples, as silence and periodic signals give; across a
// discontinuity the previous packet is no reference either (android_aaudio_review.md, finding 8).
static bool is_repeat(const Ingest* in, const void* data, uint32_t frames, uint64_t qpc_100ns, uint32_t flags) {
    if (!in->drop_repeats || !in->has_prev || data == nullptr || (flags & BLK_SILENT) || frames != in->prev_frames)
        return false;
    if (!in->prev_time_ok || (flags & (BLK_TIMESTAMP_ERROR | BLK_DISCONTINUITY))) return false;
    if (qpc_100ns == 0 || in->prev_qpc == 0 || qpc_100ns < in->prev_qpc || in->sample_rate == 0) return false;
    // The stamps are in 100 ns units (ingest.h), so the elapsed time in frames is (qpc - prev_qpc) 1e-7 fs. A packet
    // of new frames was captured one packet's duration, frames / fs, after the previous one of the same size, so its
    // stamp has advanced by about that much; one that advanced by less than half of it cannot hold new frames. The
    // factor one half is a design choice that leaves room for the stamps' jitter on either side; the header (ingest.h)
    // gives the case that made the rule necessary.
    double elapsed_frames = static_cast<double>(qpc_100ns - in->prev_qpc) * 1e-7 * in->sample_rate;
    if (elapsed_frames >= 0.5 * frames) return false;
    size_t bytes = static_cast<size_t>(frames) * format_bytes(in->format) * in->channels;
    return std::memcmp(data, in->prev_raw, bytes) == 0;
}

// A reset of the counters asked for by another thread: zeroed here, by their one writer, so that no count is lost.
// The first repeat after it is reported again.
static void apply_counter_reset(Ingest* in) {
    IngestCounters* c = &in->counters;
    const uint32_t rq = c->reset_request.load(std::memory_order_acquire);
    if (rq == c->reset_done.load(std::memory_order_relaxed)) return;
    std::atomic<uint64_t>* reset[] = {&c->packets, &c->gap_events, &c->gap_frames, &c->refused_packets,
                                      &c->discontinuities, &c->timestamp_errors, &c->silent_packets, &c->position_back,
                                      &c->long_gaps, &c->repeats_dropped, &c->position_corrections,
                                      &c->largest_correction, &c->time_mismatches, &c->clipped_samples};
    for (std::atomic<uint64_t>* a : reset) a->store(0, std::memory_order_relaxed);
    in->repeat_reported = false;
    c->reset_done.store(rq, std::memory_order_release);
}

static int ingest_packet_core(Ingest* in, const void* data, uint32_t frames, uint64_t device_position,
                              uint64_t qpc_100ns, uint32_t flags) {
    apply_counter_reset(in);
    uint64_t w = ring_write_count(in->ring);
    if (is_repeat(in, data, frames, qpc_100ns, flags)) {
        bump(&in->counters.repeats_dropped);
        if (!in->repeat_reported)
            event_write(in->events, in->stream_id, EV_REPEAT_DROPPED, w, qpc_100ns, in->session, device_position, frames, nullptr);
        in->repeat_reported = true;
        BlockRecord rec = {w, device_position, qpc_100ns, 0, BLK_REPEAT_DROPPED};
        blocks_append(in->blocks, &rec);
        return INGEST_DROPPED_REPEAT;
    }
    // The time rule: the position advance since the last packet written against the elapsed time of the stamps.
    if (in->time_tolerance > 0 && in->session_open && in->has_last && qpc_100ns != 0 && in->last_qpc != 0 &&
        !(flags & BLK_TIMESTAMP_ERROR) && qpc_100ns >= in->last_qpc) {
        // elapsed: the stamps' difference in frames (100 ns units times 1e-7 fs, ingest.h); advance: the device
        // position's difference, taken through int64_t so that a position that went back gives a negative advance
        // (the conversion of uint64_t to int64_t is modulo 2^64, [conv.integral] paragraph 3 of the C++20 draft N4861).
        double elapsed = static_cast<double>(qpc_100ns - in->last_qpc) * 1e-7 * in->sample_rate;
        double advance = static_cast<double>(static_cast<int64_t>(device_position - in->last_position));
        double mismatch = advance - elapsed;
        const double tol = static_cast<double>(in->time_tolerance);
        if (mismatch > tol || -mismatch > tol) {
            // A packet that agrees with the packet dropped just before it, though not with the reference: the
            // reference is off (its time stamp or position), not the packets after it. The dropped packet becomes
            // the reference, the stale shifts of the dropped run are undone, and this packet is written below; the
            // dropped frames become a gap. Without this, one wrong reference would drop every later packet.
            bool rebase = false;
            if (in->has_cand && qpc_100ns >= in->cand_qpc) {
                const double e2 = static_cast<double>(qpc_100ns - in->cand_qpc) * 1e-7 * in->sample_rate;
                const double a2 = static_cast<double>(static_cast<int64_t>(device_position - in->cand_position));
                rebase = a2 - e2 <= tol && e2 - a2 <= tol;
            }
            if (rebase) {
                event_write(in->events, in->stream_id, EV_TIME_REBASE, w, qpc_100ns, in->session,
                            static_cast<uint64_t>(static_cast<int64_t>(mismatch)), in->drop_shift, nullptr);
                in->session_offset += in->drop_shift;
                in->last_position = in->cand_position;
                in->last_qpc = in->cand_qpc;
                in->drop_shift = 0;
                in->has_cand = false;
                in->exact_next = true;
            } else {
                bump(&in->counters.time_mismatches);
                event_write(in->events, in->stream_id, EV_TIME_MISMATCH, w, qpc_100ns, in->session,
                            static_cast<uint64_t>(static_cast<int64_t>(mismatch)), frames, nullptr);
                BlockRecord rec = {w, device_position, qpc_100ns, 0, BLK_TIME_MISMATCH};
                blocks_append(in->blocks, &rec);
                // A position ahead of the clock: the device position counted stale frames and the clock did not,
                // so take them out of the session offset and out of the reference of this rule; the next packet's
                // gap is then what the device lost. A clock ahead of the position (a late stamp) shifts nothing.
                const uint64_t shift = mismatch > 0.0 ? frames : 0;
                in->session_offset -= shift;
                in->last_position += shift;
                in->drop_shift += shift;
                in->has_cand = true;
                in->cand_position = device_position;
                in->cand_qpc = qpc_100ns;
                in->exact_next = true;
                in->has_prev = false;
                return INGEST_DROPPED_TIME;
            }
        }
    }
    uint32_t session_flag = 0;
    if (!in->session_open) {
        start_session(in, device_position, w, qpc_100ns);
        session_flag = BLK_SESSION_START;
    }
    // plan Section 4: n = p + o_s (Eq. 3) and the frames missing before the packet g = n - w (Eq. 4), the unsigned
    // difference read as signed so that a packet behind the write count gives g < 0
    uint64_t n = device_position + in->session_offset;  // Eq. (3)
    int64_t g = static_cast<int64_t>(n - w);              // Eq. (4)
    uint64_t mag = g < 0 ? static_cast<uint64_t>(-g) : static_cast<uint64_t>(g);
    if (g != 0 && mag <= in->position_tolerance && !in->exact_next) {  // jitter: follow on and re-base
        in->session_offset = w - device_position;
        bump(&in->counters.position_corrections);
        if (mag > in->counters.largest_correction.load(std::memory_order_relaxed))
            in->counters.largest_correction.store(mag, std::memory_order_relaxed);
        flags |= BLK_POSITION_CORRECTED;
        g = 0;
    }
    if (g < 0) {
        bump(&in->counters.position_back);
        event_write(in->events, in->stream_id, EV_POSITION_BACK, w, qpc_100ns, in->session, device_position,
                    static_cast<uint64_t>(-g), nullptr);
        start_session(in, device_position, w, qpc_100ns);
        session_flag = BLK_SESSION_START;
        g = 0;
    } else if (static_cast<uint64_t>(g) > in->gap_max) {
        bump(&in->counters.long_gaps);
        event_write(in->events, in->stream_id, EV_LONG_GAP, w, qpc_100ns, in->session, static_cast<uint64_t>(g), 0, nullptr);
        start_session(in, device_position, w, qpc_100ns);
        session_flag = BLK_SESSION_START;
        g = 0;
    }
    uint64_t gap = static_cast<uint64_t>(g);

    // With a lossless hold, the gap and packet must both fit before either is published. If refused, leave the
    // write index in place so the next accepted device position can account for the missing frames.
    if (gap + frames > ring_space(in->ring) ||
        (in->filter != nullptr && gap + frames > ring_space(&in->filter->out->ring))) {
        bump(&in->counters.refused_packets);
        if (!in->refusal_pending)
            event_write(in->events, in->stream_id, EV_REFUSED, w, qpc_100ns, in->session, device_position, frames, nullptr);
        in->refusal_pending = true;
        // A session that would have started with this packet starts with the next one instead, so that its first
        // record still carries BLK_SESSION_START.
        if (session_flag != 0) in->session_open = false;
        return INGEST_REFUSED;
    }

    if (gap > 0) {
        BlockRecord rec;
        rec.first_index = w;
        rec.device_position = device_position - gap;
        rec.qpc_100ns = 0;
        // a record's frame count is 32 bits: a longer gap (possible only with a gap_max above 2^32 - 1) is recorded
        // as 0xFFFFFFFF = 2^32 - 1, its largest value, while the zeros written are the whole gap
        rec.frames = static_cast<uint32_t>(gap < 0xFFFFFFFFu ? gap : 0xFFFFFFFFu);
        rec.flags = BLK_GAP | session_flag | (in->refusal_pending ? BLK_AFTER_REFUSAL : 0u);
        if (in->channels == 2) rec.flags |= block_channel_map_flags(in->applied_channel_map);
        session_flag = 0;
        blocks_append(in->blocks, &rec);  // published before the zeros, so readers find it with them
        write_frames(in, nullptr, gap, 0);
        bump(&in->counters.gap_events);
        bump(&in->counters.gap_frames, gap);
        event_write(in->events, in->stream_id, EV_GAP, w, qpc_100ns, in->session, gap, in->refusal_pending ? 1 : 0, nullptr);
        w += gap;
    }
    in->refusal_pending = false;

    BlockRecord rec;
    rec.first_index = w;
    rec.device_position = device_position;
    rec.qpc_100ns = qpc_100ns;
    rec.frames = frames;
    const uint32_t map = in->channels == 2 ? in->channel_map.load(std::memory_order_relaxed) : 0u;
    // Adjacent samples from different physical channels must start a new analysis piece.
    const uint32_t map_break = map != in->applied_channel_map ? BLK_DISCONTINUITY : 0u;
    in->applied_channel_map = map;
    rec.flags = flags | session_flag | map_break;
    if (in->channels == 2) rec.flags |= block_channel_map_flags(map);
    blocks_append(in->blocks, &rec);
    write_frames(in, (flags & BLK_SILENT) ? nullptr : static_cast<const uint8_t*>(data), frames, map);

    bump(&in->counters.packets);
    bump(&in->counters.frames, frames);
    if (flags & BLK_DISCONTINUITY) {
        bump(&in->counters.discontinuities);
        if (session_flag == 0) event_write(in->events, in->stream_id, EV_DISCONTINUITY, w, qpc_100ns, in->session, 0, 0, nullptr);
    }
    if (flags & BLK_TIMESTAMP_ERROR) bump(&in->counters.timestamp_errors);
    if (flags & BLK_SILENT) bump(&in->counters.silent_packets);
    in->last_position = device_position;
    in->last_qpc = qpc_100ns;
    in->has_last = true;
    in->exact_next = false;
    in->has_cand = false;
    in->drop_shift = 0;
    // Keep this packet for the repeat test of the next one.
    in->has_prev = data != nullptr && !(flags & BLK_SILENT) && frames <= in->largest_write && in->prev_raw;
    if (in->has_prev) {
        std::memcpy(in->prev_raw, data, static_cast<size_t>(frames) * format_bytes(in->format) * in->channels);
        in->prev_frames = frames;
        in->prev_qpc = qpc_100ns;
        in->prev_time_ok = !(flags & BLK_TIMESTAMP_ERROR);
    }
    if (in->fast != nullptr) fast_feed(in->fast, in->ring, ring_write_count(in->ring));  // feedback (feedback.h)
    return INGEST_WRITTEN;
}

int ingest_packet(Ingest* in, const void* data, uint32_t frames, uint64_t device_position, uint64_t qpc_100ns,
                  uint32_t flags) {
    const uint64_t rec_from = in->blocks->count->load(std::memory_order_relaxed);
    const int result = ingest_packet_core(in, data, frames, device_position, qpc_100ns, flags);
    if (in->filter != nullptr) {  // the input filter (input_filter.h): the records and frames just written
        const uint64_t rec_to = in->blocks->count->load(std::memory_order_relaxed);
        if (rec_to != rec_from) filter_feed(in->filter, in->ring, in->blocks, rec_from, rec_to);
    }
    return result;
}
