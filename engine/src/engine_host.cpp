#include "engine_host.h"

#include "live.h"
#include "results_layout.h"

#include <cstdio>
#include <cstdlib>
#include <cstring>


uint64_t host_utc_now_100ns() { return plat_utc_100ns(); }

bool host_create_control(EngineHost* h, uint64_t event_capacity, uint64_t heartbeat_ms, char* err, size_t errlen) {
    std::memset(static_cast<void*>(h), 0, sizeof(*h));  // all zero, atomics included, before any thread runs
    h->pid = plat_pid();
    h->start_utc_100ns = host_utc_now_100ns();
    char name[96];
    std::snprintf(name, sizeof(name), "%s-ctl-%u-%llu", plat_name_prefix(), h->pid,
                  static_cast<unsigned long long>(h->start_utc_100ns));
    ControlLayout L = control_layout(event_capacity);
    if (!shm_create(&h->control_map, name, L.total_bytes, err, errlen)) return false;
    if (!control_init(h->control_map.base, h->control_map.bytes, event_capacity, h->pid, h->start_utc_100ns,
                      heartbeat_ms, &h->control)) {
        std::snprintf(err, errlen, "control layout does not fit");
        shm_close(&h->control_map);
        return false;
    }
    h->scratch_cap = 256;
    h->scratch = static_cast<BlockRecord*>(std::malloc(h->scratch_cap * sizeof(BlockRecord)));
    host_publish_state(h);
    return h->scratch != nullptr;
}

// Find a free slot and create its stream mapping. Returns the slot, or -1.
static int open_slot(EngineHost* h, const StreamSizing* s, uint32_t direction, char* err, size_t errlen) {
    int slot = -1;
    for (uint32_t i = 0; i < kMaxStreams; ++i)
        if (!h->slots[i].open) {
            slot = static_cast<int>(i);
            break;
        }
    if (slot < 0) {
        std::snprintf(err, errlen, "all %u stream slots are in use", kMaxStreams);
        return -1;
    }
    StreamSlot* sl = &h->slots[slot];
    std::memset(static_cast<void*>(sl), 0, sizeof(*sl));  // a free slot, used by no thread
    const uint64_t capacity = next_pow2(static_cast<uint64_t>(s->ring_seconds * s->sample_rate));
    uint64_t min_packet = s->min_packet_frames ? s->min_packet_frames : 1;
    const uint64_t blocks = next_pow2(2 * (capacity / min_packet) + 16);  // Eq. (6), with a factor 2 of margin
    if (s->largest_write_frames == 0 || s->largest_write_frames >= capacity) {
        std::snprintf(err, errlen, "ring of %llu frames is not longer than the largest packet",
                      static_cast<unsigned long long>(capacity));
        return -1;
    }
    uint32_t generation = ++h->generation;
    char name[sizeof(StreamStatus::stream_mapping)];  // the name as the state record publishes it, whole
    if (std::snprintf(name, sizeof(name), "%s-str-%u-%llu-%u", plat_name_prefix(), h->pid,
                      static_cast<unsigned long long>(h->start_utc_100ns), generation) >= static_cast<int>(sizeof(name))) {
        std::snprintf(err, errlen, "the stream mapping's name is longer than %d characters",
                      static_cast<int>(sizeof(name)) - 1);
        return -1;
    }
    StreamLayout L = stream_layout(capacity, s->channels, blocks);
    if (!shm_create(&sl->map, name, L.total_bytes, err, errlen)) return -1;
    if (!stream_init(sl->map.base, sl->map.bytes, generation, s->sample_rate, s->channels, capacity,
                     s->largest_write_frames, blocks, &sl->views)) {
        std::snprintf(err, errlen, "stream layout does not fit");
        shm_close(&sl->map);
        return -1;
    }
    sl->direction = direction;
    StreamStatus* st = &h->state.streams[slot];
    std::memset(st, 0, sizeof(*st));
    st->in_use = 1;
    st->direction = direction;
    st->generation = generation;
    st->sample_rate = s->sample_rate;
    st->channels = s->channels;
    st->device_format = s->device_format;
    st->stream_state = ST_OPEN;
    std::snprintf(st->stream_mapping, sizeof(st->stream_mapping), "%s", name);
    return slot;
}

int host_open_capture(EngineHost* h, const StreamSizing* s, char* err, size_t errlen) {
    int slot = open_slot(h, s, DIR_CAPTURE, err, errlen);
    if (slot < 0) return -1;
    StreamSlot* sl = &h->slots[slot];
    uint64_t gap_max = static_cast<uint64_t>(s->gap_max_seconds * s->sample_rate);
    if (!ingest_init(&sl->ingest, &sl->views.ring, &sl->views.blocks, &h->control.events, s->device_format,
                     s->channels, s->sample_rate, s->largest_write_frames, gap_max)) {
        std::snprintf(err, errlen, "out of memory for the ingest");
        shm_close(&sl->map);
        return -1;
    }
    sl->ingest.stream_id = static_cast<uint32_t>(slot);
    // The filtered stream (input_filter.h): the raw stream's size, generation and rate, under the name with -flt-.
    sl->has_filter = false;
    {
        const uint32_t generation = h->state.streams[slot].generation;
        char fname[96];
        std::snprintf(fname, sizeof(fname), "%s-flt-%u-%llu-%u", plat_name_prefix(), h->pid,
                      static_cast<unsigned long long>(h->start_utc_100ns), generation);
        const uint64_t cap = sl->views.ring.capacity, blocks = sl->views.blocks.capacity;
        const uint64_t K = sl->views.hdr->largest_write_frames;
        StreamLayout FL = stream_layout(cap, s->channels, blocks);
        char ferr[128];
        std::memset(&sl->fmap, 0, sizeof(sl->fmap));
        if (shm_create(&sl->fmap, fname, FL.total_bytes, ferr, sizeof(ferr))) {
            if (stream_init(sl->fmap.base, sl->fmap.bytes, generation, s->sample_rate, s->channels, cap, K, blocks,
                            &sl->fviews) &&
                filter_init(&sl->filter, &sl->fviews, s->channels, static_cast<double>(s->sample_rate), K,
                            &h->control.events, static_cast<uint32_t>(slot))) {
                sl->has_filter = true;
                sl->ingest.filter = &sl->filter;
            } else {
                shm_close(&sl->fmap);
            }
        }
        if (!sl->has_filter) std::printf("the filtered stream could not be set up; the input is not filtered\n");
    }
    ingest_set_policy(&sl->ingest, static_cast<uint64_t>(s->position_tolerance_seconds * s->sample_rate + 0.5),
                      s->drop_repeats);
    ingest_set_time_tolerance(&sl->ingest, static_cast<uint64_t>(s->time_tolerance_seconds * s->sample_rate + 0.5));
    sl->open = true;
    host_publish_state(h);
    return slot;
}

int host_open_render(EngineHost* h, const StreamSizing* s, Generator* gen, char* err, size_t errlen) {
    int slot = open_slot(h, s, DIR_RENDER, err, errlen);
    if (slot < 0) return -1;
    StreamSlot* sl = &h->slots[slot];
    if (!output_init(&sl->output, &sl->views.ring, &sl->views.blocks, &h->control.events, static_cast<uint32_t>(slot),
                     s->channels, s->sample_rate, s->largest_write_frames, gen, s->level_limit_dbfs)) {
        std::snprintf(err, errlen, "out of memory for the output");
        shm_close(&sl->map);
        return -1;
    }
    sl->open = true;
    host_publish_state(h);
    return slot;
}

void host_close_stream(EngineHost* h, int slot) {
    if (slot < 0 || static_cast<uint32_t>(slot) >= kMaxStreams || !h->slots[slot].open) return;
    StreamSlot* sl = &h->slots[slot];
    if (sl->direction == DIR_CAPTURE) {
        ingest_free(&sl->ingest);
        if (sl->has_filter) {
            filter_free(&sl->filter);
            shm_close(&sl->fmap);
            sl->has_filter = false;
        }
    } else {
        output_free(&sl->output);
    }
    shm_close(&sl->map);
    sl->open = false;
    std::memset(&h->state.streams[slot], 0, sizeof(StreamStatus));
    host_publish_state(h);
}

void* host_create_results(EngineHost* h, int capture_slot, uint32_t max_scope_points, uint32_t max_nfft, char* err,
                          size_t errlen) {
    if (capture_slot < 0 || static_cast<uint32_t>(capture_slot) >= kMaxStreams || !h->slots[capture_slot].open ||
        h->slots[capture_slot].direction != DIR_CAPTURE || h->results != nullptr) {
        std::snprintf(err, errlen, "no open capture slot %d, or results exist already", capture_slot);
        return nullptr;
    }
    ResultSlotRequest req[kLiveSlots];
    // the scope's average at full rate (slot 9): the longest trace (live_max_trace_frames, 10 s)
    const StreamViews& cv = h->slots[capture_slot].views;
    live_slot_requests(static_cast<uint32_t>(capture_slot), cv.ring.channels, max_scope_points, max_nfft, req,
                       cv.ring.capacity > 0 ? live_max_trace_frames(cv.hdr->sample_rate, cv.ring.capacity) : 0);
    const uint64_t bytes = results_layout_bytes(req, kLiveSlots);
    char name[96];
    std::snprintf(name, sizeof(name), "%s-res-%u-%llu", plat_name_prefix(), h->pid,
                  static_cast<unsigned long long>(h->start_utc_100ns));
    if (h->results_generation > 0) {  // a client may still hold the previous mapping: a new name, not the old one
        const size_t n = std::strlen(name);
        std::snprintf(name + n, sizeof(name) - n, "-%u", h->results_generation);
    }
    if (!shm_create(&h->results_map, name, bytes, err, errlen)) return nullptr;
    if (!results_init(h->results_map.base, bytes, req, kLiveSlots, h->pid)) {
        std::snprintf(err, errlen, "results layout does not fit");
        shm_close(&h->results_map);
        return nullptr;
    }
    h->results = h->results_map.base;
    h->results_generation++;
    std::snprintf(h->state.results_mapping, sizeof(h->state.results_mapping), "%s", name);
    host_publish_state(h);
    return h->results;
}

void host_close_results(EngineHost* h) {
    if (h->results != nullptr) {
        shm_close(&h->results_map);
        h->results = nullptr;
    }
    h->state.results_mapping[0] = 0;
}

void host_close_lockin_stream(EngineHost* h) {
    if (h->lockin_map.base) shm_close(&h->lockin_map);
    std::memset(&h->lockin_map, 0, sizeof(h->lockin_map));
    std::memset(&h->lockin_views, 0, sizeof(h->lockin_views));  // lockin_generation stays: the next name is new
}

StreamViews* host_create_lockin_stream(EngineHost* h, uint32_t rate, double ring_seconds, char* err, size_t errlen) {
    const uint32_t ch = kLockinChannels;  // lockin.h: X, Y of each demodulator, four columns of each PLL
    uint64_t cap = 1024;
    while (cap < static_cast<uint64_t>(ring_seconds * rate)) cap <<= 1;
    const uint64_t blocks = cap < 4096 ? cap : 4096;
    StreamLayout L = stream_layout(cap, ch, blocks);
    char name[96];
    std::snprintf(name, sizeof(name), "%s-lck-%u-%llu-%u", plat_name_prefix(), h->pid,
                  static_cast<unsigned long long>(h->start_utc_100ns), h->lockin_generation + 1);
    SharedMapping m;
    std::memset(&m, 0, sizeof(m));
    if (!shm_create(&m, name, L.total_bytes, err, errlen)) return nullptr;
    StreamViews v;
    if (!stream_init(m.base, m.bytes, h->lockin_generation + 1, rate, ch, cap, cap / 2, blocks, &v)) {
        std::snprintf(err, errlen, "lock-in stream layout does not fit");
        shm_close(&m);
        return nullptr;
    }
    if (h->lockin_map.base) shm_close(&h->lockin_map);
    h->lockin_map = m;
    h->lockin_views = v;
    ++h->lockin_generation;
    return &h->lockin_views;
}

void host_close(EngineHost* h) {
    if (h->lockin_map.base) shm_close(&h->lockin_map);
    for (uint32_t i = 0; i < kMaxStreams; ++i) host_close_stream(h, static_cast<int>(i));
    if (h->results) {
        shm_close(&h->results_map);
        h->results = nullptr;
    }
    shm_close(&h->control_map);
    std::free(h->scratch);
    h->scratch = nullptr;
}

// Frames per performance-counter second since the first timed record of the current session. A capture record's
// position is its index (the frames recorded); a render record's position is the device's play position.
static void update_rate(EngineHost* h, int slot, uint64_t session) {
    StreamSlot* sl = &h->slots[slot];
    bool complete = false;
    uint64_t n = blocks_copy_since(&sl->views.blocks, ring_write_count(&sl->views.ring), h->scratch, h->scratch_cap,
                                   &complete);
    for (uint64_t j = 0; j < n; ++j) {
        const BlockRecord* r = &h->scratch[j];
        if (r->qpc_100ns == 0 || r->frames == 0 || (r->flags & BLK_GAP)) continue;
        uint64_t pos = sl->direction == DIR_CAPTURE ? r->first_index : r->device_position;
        if (sl->rate_session != session || sl->rate_first_qpc == 0 || (r->flags & BLK_SESSION_START)) {
            sl->rate_session = session;
            sl->rate_first_position = pos;
            sl->rate_first_qpc = r->qpc_100ns;
            continue;
        }
        double dt = static_cast<double>(r->qpc_100ns - sl->rate_first_qpc) * 1e-7;
        if (dt > 0.5)
            h->state.streams[slot].measured_rate_hz = static_cast<double>(pos - sl->rate_first_position) / dt;
    }
}

void host_publish_state(EngineHost* h) {
    h->control.hdr->heartbeat.fetch_add(1, std::memory_order_release);
    uint32_t count = 0;
    for (uint32_t i = 0; i < kMaxStreams; ++i) {
        StreamSlot* sl = &h->slots[i];
        if (!sl->open) continue;
        ++count;
        StreamStatus* st = &h->state.streams[i];
        uint64_t session = 0;
        if (sl->direction == DIR_CAPTURE) {
            const IngestCounters* c = &sl->ingest.counters;
            session = c->sessions.load(std::memory_order_relaxed);
            st->packets = c->packets.load(std::memory_order_relaxed);
            st->gap_events = c->gap_events.load(std::memory_order_relaxed);
            st->gap_frames = c->gap_frames.load(std::memory_order_relaxed);
            st->clipped_samples = c->clipped_samples.load(std::memory_order_relaxed);
            st->refused_packets = c->refused_packets.load(std::memory_order_relaxed);
            st->discontinuities = c->discontinuities.load(std::memory_order_relaxed);
            st->timestamp_errors = c->timestamp_errors.load(std::memory_order_relaxed);
            st->silent_packets = c->silent_packets.load(std::memory_order_relaxed);
            st->repeated_packets = c->repeats_dropped.load(std::memory_order_relaxed);
            st->position_corrections = c->position_corrections.load(std::memory_order_relaxed);
            st->largest_correction = c->largest_correction.load(std::memory_order_relaxed);
            st->time_mismatches = c->time_mismatches.load(std::memory_order_relaxed);
        } else {
            const OutputCounters* c = &sl->output.counters;
            session = 1;
            st->packets = c->packets.load(std::memory_order_relaxed);
            st->gap_events = c->underruns.load(std::memory_order_relaxed);
            st->gap_frames = c->skipped_frames.load(std::memory_order_relaxed);
            st->clipped_samples = c->clipped_samples.load(std::memory_order_relaxed);
        }
        st->session = static_cast<uint32_t>(session);
        st->write_count = sl->views.ring.counts->write_count.load(std::memory_order_acquire);
        update_rate(h, static_cast<int>(i), session);
    }
    h->state.stream_count = count;
    state_write(h->control.state, &h->state);
}
