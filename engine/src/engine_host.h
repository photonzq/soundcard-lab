// The engine's own start-up and bookkeeping, shared by the programs and the later engine executable (framework plan,
// Sections 3, 5 and 18): it creates the control mapping, and for every stream it opens, capture or render, on one
// interface or on several, a stream slot with its own stream mapping; it sets up the packet ingest of a capture slot
// and the output of a render slot, increments the heartbeat and refreshes the state record from their counters.
//
// Mapping names are fresh for each run and each stream: <prefix>-ctl-<pid>-<start> and
// <prefix>-str-<pid>-<start>-<generation>, in the session-local namespace. The prefix is a placeholder until the program
// has a name.
#pragma once

#include <cstddef>
#include <cstdint>

#include "generator.h"
#include "ingest.h"
#include "input_filter.h"
#include "output.h"
#include "shm_layout.h"
#include "shm_win.h"

constexpr const char* kNamePrefix = "Local\\scm";

struct StreamSlot {
    bool open;
    uint32_t direction;  // StreamDirection
    SharedMapping map;
    StreamViews views;
    Ingest ingest;  // capture slot
    Output output;  // render slot
    // Capture slot: the filtered stream (input_filter.h), a mapping of the same size beside the raw one, named
    // <prefix>-flt-<pid>-<start>-<generation> with the raw stream's generation; written by the capture thread.
    bool has_filter;
    SharedMapping fmap;
    StreamViews fviews;
    InputFilter filter;
    // Measured sample rate: the first timed record of the current session.
    uint64_t rate_session;
    uint64_t rate_first_position;
    uint64_t rate_first_qpc;
};

struct EngineHost {
    SharedMapping control_map;
    ControlViews control;
    uint32_t pid;
    uint64_t start_utc_100ns;
    uint32_t generation;  // of the last stream mapping created
    StateFields state;    // the main thread's copy, written to the state record by host_publish_state
    StreamSlot slots[kMaxStreams];
    BlockRecord* scratch;
    uint64_t scratch_cap;
    SharedMapping results_map;  // the results mapping (live.h), if created
    void* results;
    uint32_t results_generation;  // results mappings created so far (each after the first has a new name)
    SharedMapping lockin_map;   // the lock-in stream (live.h), if created
    StreamViews lockin_views;
    uint32_t lockin_generation;
};

struct StreamSizing {
    uint32_t sample_rate;
    uint32_t channels;
    SampleFormat device_format;
    uint64_t largest_write_frames;  // K: the largest packet (the stream's buffer size in frames)
    uint64_t min_packet_frames;     // the shortest packet expected, for the block ring (Eq. 6)
    double ring_seconds;            // T_ring
    double gap_max_seconds;         // capture: g_max as a duration; clamped to the ring minus K
    double position_tolerance_seconds;  // capture: device positions off by no more than this are jitter
    bool drop_repeats;              // capture: drop packets that repeat the previous one (see ingest.h)
    double time_tolerance_seconds;  // capture: the time rule's tolerance (ingest.h); 0 switches it off
    double level_limit_dbfs;        // render: the output's level limit
};

bool host_create_control(EngineHost* h, uint64_t event_capacity, uint64_t heartbeat_ms, char* err, size_t errlen);

// Open a capture slot (a stream mapping and its ingest). Returns the slot's number, or -1.
int host_open_capture(EngineHost* h, const StreamSizing* s, char* err, size_t errlen);

// Open a render slot (a stream mapping for the output ring and its output, rendering from gen). Returns the slot's
// number, or -1. The generator must outlive the slot.
int host_open_render(EngineHost* h, const StreamSizing* s, Generator* gen, char* err, size_t errlen);

// The status of a slot in the main thread's copy of the state record, for the device's name and modes.
inline StreamStatus* host_status(EngineHost* h, int slot) { return &h->state.streams[slot]; }

void host_close_stream(EngineHost* h, int slot);
void host_close(EngineHost* h);

// Create the results mapping for live processing of a capture slot (live.h): a scope slot of max_scope_points values
// per channel and a spectrum slot for segments of up to max_nfft frames. Its name goes into the state record at the
// next host_publish_state. Returns the mapping's base, or null.
void* host_create_results(EngineHost* h, int capture_slot, uint32_t max_scope_points, uint32_t max_nfft, char* err,
                          size_t errlen);

// Close the results mapping (before the capture slot it serves is closed) and clear its name in the state record. A
// client that still holds it keeps it until it lets go; the next host_create_results uses a new name.
void host_close_results(EngineHost* h);

// Close the lock-in stream, if there is one (with the live processing it serves, before a reopen of the input). A
// client that still holds it keeps it until it lets go; the next host_create_lockin_stream uses a new generation
// and so a new name.
void host_close_lockin_stream(EngineHost* h);

// Create a lock-in stream mapping (2 * kMaxDemods channels at `rate` frames per second, ring_seconds long) under a fresh
// name, closing the previous one (a client that still holds it keeps it until it lets go). Returns its views, or null;
// its name is h->lockin_map.name and its generation h->lockin_generation. Call it again when the bank's rate changes,
// and hand the result to live_lockin_stream.
StreamViews* host_create_lockin_stream(EngineHost* h, uint32_t rate, double ring_seconds, char* err, size_t errlen);

// Main thread, at each heartbeat: increment the heartbeat, copy every open slot's counters and measured sample rate
// into h->state and write it to the state record.
void host_publish_state(EngineHost* h);

// UTC now, 100-ns units since 1601.
uint64_t host_utc_now_100ns();
