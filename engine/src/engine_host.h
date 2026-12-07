// The engine's own start-up and bookkeeping, shared by the FFT demo and the later engine executable (framework plan,
// Sections 3 and 5): it creates the control mapping and a stream mapping per opened stream, sets up the packet
// ingest on them, increments the heartbeat and refreshes the state record from the capture counters.
//
// Mapping names are fresh for each run and each stream: <prefix>-ctl-<pid>-<start> and <prefix>-str-<pid>-<start>-<g>,
// in the session-local namespace. The prefix is a placeholder until the program has a name.
#pragma once

#include <cstddef>
#include <cstdint>

#include "ingest.h"
#include "shm_layout.h"
#include "shm_win.h"

constexpr const char* kNamePrefix = "Local\\scm";

struct EngineHost {
    SharedMapping control_map;
    ControlViews control;
    SharedMapping stream_map;
    StreamViews stream;
    bool stream_open;
    Ingest ingest;
    uint32_t generation;
    uint32_t pid;
    uint64_t start_utc_100ns;
    StateFields state;  // the main thread's copy, written to the state record by host_publish_state
    // Measured sample rate: the first timed record of the current session, and a scratch copy of recent records.
    uint64_t rate_session;
    uint64_t rate_first_index;
    uint64_t rate_first_qpc;
    BlockRecord* scratch;
    uint64_t scratch_cap;
};

struct StreamSizing {
    uint32_t sample_rate;
    uint32_t channels;
    SampleFormat device_format;
    uint64_t largest_write_frames;  // K: the largest packet (the stream's buffer size in frames)
    uint64_t min_packet_frames;     // the shortest packet expected, for the block ring (Eq. 6)
    double ring_seconds;            // T_ring
    double gap_max_seconds;         // g_max as a duration; clamped to the ring minus K
    double position_tolerance_seconds;  // device positions off by no more than this are treated as jitter
    bool drop_repeats;              // drop packets that repeat the previous one (see ingest.h)
};

bool host_create_control(EngineHost* h, uint64_t event_capacity, uint64_t heartbeat_ms, char* err, size_t errlen);

// Create the stream mapping for a new generation and set up the ingest on it.
bool host_create_stream(EngineHost* h, const StreamSizing* s, char* err, size_t errlen);

void host_close_stream(EngineHost* h);
void host_close(EngineHost* h);

// Main thread, at each heartbeat: increment the heartbeat, copy the capture counters and the measured sample rate
// into h->state and write it to the state record.
void host_publish_state(EngineHost* h);

// UTC now, 100-ns units since 1601.
uint64_t host_utc_now_100ns();
