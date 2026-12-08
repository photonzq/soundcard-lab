// Packet ingest: everything the capture thread does with a packet once the driver has handed it over (framework plan,
// Section 4). The WASAPI capture loop, a later ASIO or ALSA loop and the synthetic test source all call
// ingest_packet, so the index arithmetic, gap filling, refusal and block records exist only here.
//
//  - Eq. (3): the index of the packet's first frame is n = p + o_s, with p the device position and o_s the session's
//    offset, set at the session's first packet so that n equals the write count w.
//  - Eq. (4): g = n - w frames are missing. 0 < g <= gap_max: zeros and a gap record. g > gap_max or g < 0: an event
//    and a new session, so the index never goes back and the ring is never filled with zeros only.
//  - While the lossless reader holds the writer back, a packet that does not fit is refused; the next packet's
//    position then shows the missing range, which is filled once there is room.
//  - Some drivers report device positions that jitter by a few frames, and some hand over a bit-identical copy of
//    the previous packet with an invented position (seen on a built-in microphone in exclusive event-driven mode).
//    A mismatch of at most position_tolerance frames is treated as jitter: the packet follows on, and the session
//    offset is re-based so that jitter does not accumulate. A packet identical to the previous one whose time stamp
//    advanced by less than half that packet's duration is dropped as a repeat. With position_tolerance = 0 and
//    exact positions, nothing changes.
//  - Nothing here allocates, locks or waits. Counters are atomics that the main thread copies into the state record.
#pragma once

#include <atomic>
#include <cstdint>

#include "block_log.h"
#include "events.h"
#include "ring.h"
#include "sample.h"

struct IngestCounters {
    std::atomic<uint64_t> packets;
    std::atomic<uint64_t> frames;  // device frames written (zeros for gaps not included)
    std::atomic<uint64_t> gap_events;
    std::atomic<uint64_t> gap_frames;
    std::atomic<uint64_t> refused_packets;
    std::atomic<uint64_t> discontinuities;
    std::atomic<uint64_t> timestamp_errors;
    std::atomic<uint64_t> silent_packets;
    std::atomic<uint64_t> sessions;
    std::atomic<uint64_t> position_back;
    std::atomic<uint64_t> long_gaps;
    std::atomic<uint64_t> repeats_dropped;
    std::atomic<uint64_t> position_corrections;
    std::atomic<uint64_t> largest_correction;  // frames
};

struct Ingest {
    Ring* ring;
    BlockRing* blocks;
    EventRing* events;  // may be null
    uint32_t stream_id; // the engine's stream slot, written into events
    SampleFormat format;
    uint32_t channels;
    uint32_t sample_rate;
    uint64_t largest_write;  // K: no single publication exceeds it
    uint64_t gap_max;        // longest gap filled with zeros, at most capacity - K
    uint64_t session_offset;
    uint32_t session;
    bool session_open;
    bool refusal_pending;  // a packet was refused; the next gap is marked BLK_AFTER_REFUSAL
    uint64_t position_tolerance;  // frames; 0 = positions must be exact
    bool drop_repeats;
    bool repeat_reported;  // an event was written for the first repeat of this session
    uint8_t* prev_raw;     // the previous packet in device format, largest_write frames, allocated by ingest_init
    uint32_t prev_frames;
    uint64_t prev_qpc;
    bool has_prev;
    IngestCounters counters;
};

// Set up for a stream; allocates the copy of the previous packet (the only allocation). gap_max is clamped to
// capacity - K. Positions must be exact and repeats are dropped until ingest_set_policy says otherwise.
bool ingest_init(Ingest* in, Ring* ring, BlockRing* blocks, EventRing* events, SampleFormat format, uint32_t channels,
                 uint32_t sample_rate, uint64_t largest_write, uint64_t gap_max);
void ingest_free(Ingest* in);

// Tolerance for jittering device positions (frames) and whether repeated packets are dropped.
void ingest_set_policy(Ingest* in, uint64_t position_tolerance, bool drop_repeats);

// The next packet starts a new session (after the stream was stopped and started again, or reopened).
void ingest_end_session(Ingest* in);

enum IngestResult { INGEST_WRITTEN = 0, INGEST_REFUSED = 1, INGEST_DROPPED_REPEAT = 2 };

// Handle one packet. flags are block flags already mapped from the driver's (BLK_DISCONTINUITY, BLK_SILENT,
// BLK_TIMESTAMP_ERROR). data holds frames * channels samples in the ingest's format; it is ignored for a silent packet.
int ingest_packet(Ingest* in, const void* data, uint32_t frames, uint64_t device_position, uint64_t qpc_100ns,
                  uint32_t flags);
