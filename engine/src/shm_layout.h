// Layout of the shared memory (framework plan, Section 5, Figure 3 and Table 4): a control mapping for the engine's
// lifetime and a stream mapping for each opened stream. The functions here only place and check the structures in a
// block of memory; shm.h creates the named mappings. Python mirrors these structures with NumPy types, and the
// layout check prints every size and offset so that both sides can be compared.
//
// All fields have fixed widths, all regions start on 64-byte boundaries, and every count is 64-bit. The magic values
// and the layout version are checked before anything else is read.
#pragma once

#include <atomic>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <new>

#include "block_log.h"
#include "events.h"
#include "ring.h"
#include "seqlock.h"

constexpr uint32_t kLayoutVersion = 7;
constexpr char kMagicControl[8] = {'S', 'C', 'M', 'C', 'T', 'L', '0', '1'};
constexpr char kMagicStream[8] = {'S', 'C', 'M', 'S', 'T', 'R', '0', '1'};
constexpr uint64_t kPage = 4096;

inline uint64_t align_up(uint64_t x, uint64_t a) { return (x + a - 1) / a * a; }

inline uint64_t next_pow2(uint64_t x) {
    uint64_t p = 1;
    while (p < x) p <<= 1;
    return p;
}

// ---- control mapping --------------------------------------------------------------------------------------------

struct ControlHeader {
    char magic[8];  // kMagicControl
    uint32_t layout_version;
    uint32_t engine_pid;
    uint64_t total_bytes;
    uint64_t state_offset;            // StateRecord
    uint64_t events_offset;           // EventRingHeader, then the records
    uint64_t engine_start_utc_100ns;  // UTC, 100-ns units since 1601 (Windows FILETIME)
    uint64_t heartbeat_interval_ms;
    uint64_t reserved;
    alignas(64) std::atomic<uint64_t> heartbeat;  // incremented by the main thread at heartbeat_interval_ms
};

enum StreamState : uint32_t { ST_CLOSED = 0, ST_OPEN = 1, ST_RUNNING = 2, ST_DEVICE_LOST = 3, ST_ERROR = 4 };
enum StreamDirection : uint32_t { DIR_CAPTURE = 0, DIR_RENDER = 1 };

// One stream slot of the engine: a capture or a render stream on one device, with its own stream mapping. Several
// slots may be open at once, on one interface or on several.
constexpr uint32_t kMaxStreams = 8;

struct StreamStatus {
    uint32_t in_use;        // 1 while the slot holds a stream
    uint32_t direction;     // StreamDirection
    uint32_t stream_state;  // StreamState
    uint32_t generation;    // of the slot's stream mapping
    uint32_t session;
    uint32_t share_mode;  // 0 exclusive, 1 shared
    uint32_t wait_mode;   // 0 event-driven, 1 timer-driven
    uint32_t sample_rate;
    uint32_t channels;
    uint32_t device_format;  // SampleFormat
    uint32_t buffer_frames;
    // The buffer the stream was opened with as asked (--buffer-ms, then codes 60 and 64; microseconds, 0: the mode's
    // default; framework_plan.md, Section 110.19). In the word that was reserved here: readers that do not know it
    // read no field there. 0 for a stream on an ASIO driver, whose buffer_frames is the size asked.
    uint32_t buffer_asked_us;
    uint64_t period_100ns;
    uint64_t packets;
    uint64_t gap_events;            // capture: gaps filled; render: underruns (late render thread)
    uint64_t gap_frames;            // capture: zeros written for missing frames; render: frames skipped
    uint64_t refused_packets;
    uint64_t discontinuities;
    uint64_t timestamp_errors;
    uint64_t silent_packets;
    uint64_t repeated_packets;      // dropped as repeats of the previous packet
    uint64_t position_corrections;  // positions off by no more than the tolerance, treated as jitter
    uint64_t largest_correction;    // frames
    uint64_t clipped_samples;       // capture: near full scale; render: samples held at the level limit
    uint64_t time_mismatches;       // capture: packets dropped by the time rule
    uint64_t write_count;           // frames in the stream mapping's ring so far
    double measured_rate_hz;        // frames per performance-counter second over the session
    char device_id[256];            // UTF-8
    char device_name[128];
    char stream_mapping[64];  // name of the slot's stream mapping
    // Windows' processing of a shared-mode input (wasapi_stream.h; interfaces.md Section 17). Added in version 5.
    uint32_t raw_supported;         // the endpoint states raw processing as supported
    uint32_t raw_active;            // the stream was opened in raw mode
    uint32_t effects_known;         // the stream's effects could be listed
    uint32_t effects_on;            // effect bits (EffectBit) still on
    uint32_t effects_fixed;         // of those, the bits the stream may not switch off
    uint32_t effects_switched_off;  // effect bits the stream switched off itself
    int32_t sysfx_value;            // the endpoint's enhancements setting: 0 on, 1 off, -1 not set
    uint32_t sysfx_changed;         // 1 while the engine holds the endpoint's enhancements off (to be restored)
    uint32_t processing_mode;       // what the engine asked for: 0 raw, 1 Windows' default
    // Android: 1 while shared streams are asked in AAudio's low-latency performance mode (code 101, the Settings
    // dialog's checkbox, on by default). In the word that was reserved here: readers that do not know it read no field
    // there; 0 on the other systems.
    uint32_t low_latency_asked;
    // Windows' volume settings of the endpoint, read once a second (interfaces.md Section 22.1). Added in version 6.
    uint32_t volume_known;     // 1 when the endpoint's volume could be read
    uint32_t volume_mute;      // 1 while the endpoint is muted
    uint32_t volume_hardware;  // 1 when the endpoint states a hardware volume control
    uint32_t volume_changes;   // changes seen since the stream opened
    double volume_db;          // master volume level, dB
    double volume_scalar;      // the same on Windows' 0 to 1 slider scale
};
static_assert(sizeof(StreamStatus) == 688, "the stream status of layout version 6 is 688 bytes");
static_assert(offsetof(StreamStatus, volume_known) == 656, "version 6 fields start after the reserved word");
static_assert(offsetof(StreamStatus, volume_db) == 672, "volume_db at 672");

// The fields of the state record. One writer (the main thread, at each heartbeat).
struct StateFields {
    uint32_t stream_count;  // slots in use
    int32_t last_error;
    char last_error_text[128];
    char results_mapping[64];  // name of the results mapping (results_layout.h), empty if there is none
    StreamStatus streams[kMaxStreams];
    char devices_mapping[64];  // name of the device list mapping (device_list.h), empty if there is none
    char input_controls_mapping[64];  // name of the input controls mapping (input_controls.h), version 7
};
static_assert(sizeof(StateFields) == 5832, "the state fields of layout version 7 are 5832 bytes");

// The state record: the fields behind a sequence count (seqlock.h).
struct StateRecord {
    std::atomic<uint64_t> seq;
    StateFields fields;
};

inline void state_write(StateRecord* s, const StateFields* f) {
    seq_write_begin(&s->seq);
    std::memcpy(&s->fields, f, sizeof(StateFields));
    seq_write_end(&s->seq);
}

inline bool state_read(const StateRecord* s, StateFields* f) {
    for (int attempt = 0; attempt < 1000; ++attempt) {
        uint64_t b = seq_read_begin(&s->seq);
        std::memcpy(f, &s->fields, sizeof(StateFields));
        if (seq_read_valid(&s->seq, b)) return true;
    }
    return false;
}

struct ControlLayout {
    uint64_t state_offset, events_offset, records_offset, total_bytes;
};

inline ControlLayout control_layout(uint64_t event_capacity) {
    ControlLayout L;
    L.state_offset = kPage;
    L.events_offset = L.state_offset + align_up(sizeof(StateRecord), kPage);
    L.records_offset = L.events_offset + align_up(sizeof(EventRingHeader), 64);
    L.total_bytes = align_up(L.records_offset + event_capacity * sizeof(EventRecord), kPage);
    return L;
}

struct ControlViews {
    ControlHeader* hdr;
    StateRecord* state;
    EventRing events;
};

// Engine: place the control structures in fresh, zeroed memory of at least control_layout(...).total_bytes.
inline bool control_init(void* base, uint64_t bytes, uint64_t event_capacity, uint32_t pid, uint64_t start_utc_100ns,
                         uint64_t heartbeat_interval_ms, ControlViews* v) {
    if (event_capacity == 0 || (event_capacity & (event_capacity - 1)) != 0) return false;
    ControlLayout L = control_layout(event_capacity);
    if (bytes < L.total_bytes) return false;
    char* b = static_cast<char*>(base);
    ControlHeader* h = new (b) ControlHeader();
    std::memcpy(h->magic, kMagicControl, 8);
    h->layout_version = kLayoutVersion;
    h->engine_pid = pid;
    h->total_bytes = L.total_bytes;
    h->state_offset = L.state_offset;
    h->events_offset = L.events_offset;
    h->engine_start_utc_100ns = start_utc_100ns;
    h->heartbeat_interval_ms = heartbeat_interval_ms;
    StateRecord* s = new (b + L.state_offset) StateRecord();
    EventRingHeader* eh = new (b + L.events_offset) EventRingHeader();
    eh->capacity = event_capacity;
    eh->mask = event_capacity - 1;
    EventRecord* recs = reinterpret_cast<EventRecord*>(b + L.records_offset);
    for (uint64_t i = 0; i < event_capacity; ++i) new (&recs[i]) EventRecord();
    v->hdr = h;
    v->state = s;
    v->events.hdr = eh;
    v->events.recs = recs;
    return true;
}

// Reader: check and view an existing control mapping.
inline bool control_attach(void* base, uint64_t bytes, ControlViews* v) {
    char* b = static_cast<char*>(base);
    ControlHeader* h = reinterpret_cast<ControlHeader*>(b);
    if (bytes < sizeof(ControlHeader) || std::memcmp(h->magic, kMagicControl, 8) != 0 ||
        h->layout_version != kLayoutVersion || h->total_bytes > bytes)
        return false;
    EventRingHeader* eh = reinterpret_cast<EventRingHeader*>(b + h->events_offset);
    v->hdr = h;
    v->state = reinterpret_cast<StateRecord*>(b + h->state_offset);
    v->events.hdr = eh;
    v->events.recs = reinterpret_cast<EventRecord*>(b + h->events_offset + align_up(sizeof(EventRingHeader), 64));
    return true;
}

// ---- stream mapping ---------------------------------------------------------------------------------------------

constexpr uint32_t kSampleTypeFloat32 = 1;

struct StreamHeader {
    char magic[8];  // kMagicStream
    uint32_t layout_version;
    uint32_t generation;
    uint64_t total_bytes;
    uint32_t sample_rate;
    uint32_t channels;
    uint32_t sample_type;  // kSampleTypeFloat32
    uint32_t bytes_per_sample;
    uint64_t capacity_frames;       // C, a power of two
    uint64_t largest_write_frames;  // K of Eq. (7)
    uint64_t block_capacity;        // N_b, a power of two
    uint64_t blocks_offset;
    uint64_t samples_offset;
    uint64_t reserved[3];
    RingCounts ring;                              // write count, recorder's count, hold
    alignas(64) std::atomic<uint64_t> block_count;  // block records written so far
};

struct StreamLayout {
    uint64_t blocks_offset, samples_offset, total_bytes;
};

inline StreamLayout stream_layout(uint64_t capacity_frames, uint32_t channels, uint64_t block_capacity) {
    StreamLayout L;
    L.blocks_offset = align_up(sizeof(StreamHeader), kPage);
    L.samples_offset = align_up(L.blocks_offset + block_capacity * sizeof(BlockRecord), kPage);
    L.total_bytes = align_up(L.samples_offset + capacity_frames * channels * sizeof(sample_t), kPage);
    return L;
}

struct StreamViews {
    StreamHeader* hdr;
    Ring ring;
    BlockRing blocks;
};

// Engine: place the stream structures in fresh, zeroed memory of at least stream_layout(...).total_bytes.
inline bool stream_init(void* base, uint64_t bytes, uint32_t generation, uint32_t sample_rate, uint32_t channels,
                        uint64_t capacity_frames, uint64_t largest_write_frames, uint64_t block_capacity,
                        StreamViews* v) {
    if (!is_pow2(capacity_frames) || !is_pow2(block_capacity) || channels == 0) return false;
    if (largest_write_frames == 0 || largest_write_frames >= capacity_frames) return false;
    StreamLayout L = stream_layout(capacity_frames, channels, block_capacity);
    if (bytes < L.total_bytes) return false;
    char* b = static_cast<char*>(base);
    StreamHeader* h = new (b) StreamHeader();
    std::memcpy(h->magic, kMagicStream, 8);
    h->layout_version = kLayoutVersion;
    h->generation = generation;
    h->total_bytes = L.total_bytes;
    h->sample_rate = sample_rate;
    h->channels = channels;
    h->sample_type = kSampleTypeFloat32;
    h->bytes_per_sample = sizeof(sample_t);
    h->capacity_frames = capacity_frames;
    h->largest_write_frames = largest_write_frames;
    h->block_capacity = block_capacity;
    h->blocks_offset = L.blocks_offset;
    h->samples_offset = L.samples_offset;
    BlockRecord* recs = reinterpret_cast<BlockRecord*>(b + L.blocks_offset);
    sample_t* data = reinterpret_cast<sample_t*>(b + L.samples_offset);
    if (!ring_view(&v->ring, &h->ring, data, capacity_frames, channels)) return false;
    if (!blocks_view(&v->blocks, recs, &h->block_count, block_capacity)) return false;
    ring_reset(&v->ring, 0);
    h->block_count.store(0, std::memory_order_release);
    v->hdr = h;
    return true;
}

// Reader: check and view an existing stream mapping.
inline bool stream_attach(void* base, uint64_t bytes, StreamViews* v) {
    char* b = static_cast<char*>(base);
    StreamHeader* h = reinterpret_cast<StreamHeader*>(b);
    if (bytes < sizeof(StreamHeader) || std::memcmp(h->magic, kMagicStream, 8) != 0 ||
        h->layout_version != kLayoutVersion || h->total_bytes > bytes || h->sample_type != kSampleTypeFloat32)
        return false;
    if (!ring_view(&v->ring, &h->ring, reinterpret_cast<sample_t*>(b + h->samples_offset), h->capacity_frames,
                   h->channels))
        return false;
    if (!blocks_view(&v->blocks, reinterpret_cast<BlockRecord*>(b + h->blocks_offset), &h->block_count,
                     h->block_capacity))
        return false;
    v->hdr = h;
    return true;
}
