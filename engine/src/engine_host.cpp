#include "engine_host.h"

#include <cstdio>
#include <cstdlib>
#include <cstring>

#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>

uint64_t host_utc_now_100ns() {
    FILETIME ft;
    GetSystemTimePreciseAsFileTime(&ft);
    return (uint64_t{ft.dwHighDateTime} << 32) | ft.dwLowDateTime;
}

bool host_create_control(EngineHost* h, uint64_t event_capacity, uint64_t heartbeat_ms, char* err, size_t errlen) {
    std::memset(h, 0, sizeof(*h));
    h->pid = GetCurrentProcessId();
    h->start_utc_100ns = host_utc_now_100ns();
    char name[96];
    std::snprintf(name, sizeof(name), "%s-ctl-%u-%llu", kNamePrefix, h->pid,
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
    h->state.stream_state = ST_CLOSED;
    host_publish_state(h);
    return h->scratch != nullptr;
}

bool host_create_stream(EngineHost* h, const StreamSizing* s, char* err, size_t errlen) {
    if (h->stream_open) host_close_stream(h);
    const uint64_t capacity = next_pow2(static_cast<uint64_t>(s->ring_seconds * s->sample_rate));
    uint64_t min_packet = s->min_packet_frames ? s->min_packet_frames : 1;
    const uint64_t blocks = next_pow2(2 * (capacity / min_packet) + 16);  // Eq. (6), with a factor 2 of margin
    if (s->largest_write_frames >= capacity) {
        std::snprintf(err, errlen, "ring of %llu frames is not longer than the largest packet",
                      static_cast<unsigned long long>(capacity));
        return false;
    }
    ++h->generation;
    char name[96];
    std::snprintf(name, sizeof(name), "%s-str-%u-%llu-%u", kNamePrefix, h->pid,
                  static_cast<unsigned long long>(h->start_utc_100ns), h->generation);
    StreamLayout L = stream_layout(capacity, s->channels, blocks);
    if (!shm_create(&h->stream_map, name, L.total_bytes, err, errlen)) return false;
    if (!stream_init(h->stream_map.base, h->stream_map.bytes, h->generation, s->sample_rate, s->channels, capacity,
                     s->largest_write_frames, blocks, &h->stream)) {
        std::snprintf(err, errlen, "stream layout does not fit");
        shm_close(&h->stream_map);
        return false;
    }
    uint64_t gap_max = static_cast<uint64_t>(s->gap_max_seconds * s->sample_rate);
    if (!ingest_init(&h->ingest, &h->stream.ring, &h->stream.blocks, &h->control.events, s->device_format,
                     s->channels, s->sample_rate, s->largest_write_frames, gap_max)) {
        std::snprintf(err, errlen, "out of memory for the ingest");
        shm_close(&h->stream_map);
        return false;
    }
    ingest_set_policy(&h->ingest, static_cast<uint64_t>(s->position_tolerance_seconds * s->sample_rate + 0.5),
                      s->drop_repeats);
    h->stream_open = true;
    h->rate_session = 0;
    h->rate_first_qpc = 0;
    h->state.generation = h->generation;
    h->state.sample_rate = s->sample_rate;
    h->state.channels = s->channels;
    h->state.device_format = s->device_format;
    std::snprintf(h->state.stream_mapping, sizeof(h->state.stream_mapping), "%s", name);
    h->state.stream_state = ST_OPEN;
    host_publish_state(h);
    return true;
}

void host_close_stream(EngineHost* h) {
    if (!h->stream_open) return;
    ingest_free(&h->ingest);
    shm_close(&h->stream_map);
    std::memset(&h->stream, 0, sizeof(h->stream));
    h->stream_open = false;
    h->state.stream_state = ST_CLOSED;
    h->state.stream_mapping[0] = 0;
    host_publish_state(h);
}

void host_close(EngineHost* h) {
    host_close_stream(h);
    shm_close(&h->control_map);
    std::free(h->scratch);
    h->scratch = nullptr;
}

// Frames per performance-counter second since the first timed record of the current session.
static void update_rate(EngineHost* h) {
    bool complete = false;
    uint64_t from = ring_write_count(&h->stream.ring);
    uint64_t n = blocks_copy_since(&h->stream.blocks, from, h->scratch, h->scratch_cap, &complete);
    for (uint64_t j = 0; j < n; ++j) {
        const BlockRecord* r = &h->scratch[j];
        if (r->qpc_100ns == 0 || r->frames == 0) continue;  // gap records and dropped repeats carry no new frames
        uint64_t session = h->ingest.counters.sessions.load(std::memory_order_relaxed);
        if (h->rate_session != session || h->rate_first_qpc == 0) {
            h->rate_session = session;
            h->rate_first_index = r->first_index;
            h->rate_first_qpc = r->qpc_100ns;
            continue;
        }
        if (r->flags & BLK_SESSION_START) {
            h->rate_first_index = r->first_index;
            h->rate_first_qpc = r->qpc_100ns;
            continue;
        }
        double dt = static_cast<double>(r->qpc_100ns - h->rate_first_qpc) * 1e-7;
        if (dt > 0.5) h->state.measured_rate_hz = static_cast<double>(r->first_index - h->rate_first_index) / dt;
    }
}

void host_publish_state(EngineHost* h) {
    h->control.hdr->heartbeat.fetch_add(1, std::memory_order_release);
    if (h->stream_open) {
        const IngestCounters* c = &h->ingest.counters;
        h->state.session = static_cast<uint32_t>(c->sessions.load(std::memory_order_relaxed));
        h->state.packets = c->packets.load(std::memory_order_relaxed);
        h->state.gap_events = c->gap_events.load(std::memory_order_relaxed);
        h->state.gap_frames = c->gap_frames.load(std::memory_order_relaxed);
        h->state.refused_packets = c->refused_packets.load(std::memory_order_relaxed);
        h->state.discontinuities = c->discontinuities.load(std::memory_order_relaxed);
        h->state.timestamp_errors = c->timestamp_errors.load(std::memory_order_relaxed);
        h->state.silent_packets = c->silent_packets.load(std::memory_order_relaxed);
        h->state.repeated_packets = c->repeats_dropped.load(std::memory_order_relaxed);
        h->state.position_corrections = c->position_corrections.load(std::memory_order_relaxed);
        h->state.largest_correction = c->largest_correction.load(std::memory_order_relaxed);
        h->state.write_count = h->stream.ring.counts->write_count.load(std::memory_order_acquire);
        update_rate(h);
    }
    state_write(h->control.state, &h->state);
}
