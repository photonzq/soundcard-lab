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
//  - A packet whose position advance since the previous packet disagrees with the elapsed time of the time stamps
//    by more than time_tolerance frames cannot hold the frames it claims. The built-in microphone of the test
//    computer, in timer-driven exclusive capture, now and then hands over a whole buffer of stale frames within
//    0.1-0.2 ms of the previous packet, and its device position counts them; at the same time it loses 1 or 2 ms of
//    real frames, which the position also counts. Such a packet is dropped and the session goes on: its frames are
//    taken out of the session offset, so the next packet's gap is the frames really lost, and that gap is filled
//    with zeros exactly, never re-based as jitter. The index then stays on the device clock. A packet whose time
//    stamp the driver marks as doubtful is not tested.
//  - Nothing here allocates, locks or waits. Counters are atomics that the main thread copies into the state record.
//
// The inputs as WASAPI defines them (the other loops supply the same quantities). The device position is "the number
// of audio frames from the start of the stream" of the packet's first frame, and the time stamp qpc_100ns is the
// performance counter at the time the device recorded that position, converted by the driver to 100-nanosecond units
// as 10,000,000 t / f from the raw count t and the counter's frequency f (Microsoft, IAudioCaptureClient::GetBuffer,
// parameters pu64DevicePosition and pu64QPCPosition and Remarks,
// https://learn.microsoft.com/en-us/windows/win32/api/audioclient/nf-audioclient-iaudiocaptureclient-getbuffer).
// So a difference of two stamps times 1e-7 is seconds, and times 1e-7 fs is frames, the conversion used by the repeat
// test and the time rule. The flags BLK_DISCONTINUITY, BLK_SILENT and BLK_TIMESTAMP_ERROR are mapped from
// AUDCLNT_BUFFERFLAGS_DATA_DISCONTINUITY ("not correlated with the previous packet's device position"),
// AUDCLNT_BUFFERFLAGS_SILENT ("treat all of the data in the packet as silence") and
// AUDCLNT_BUFFERFLAGS_TIMESTAMP_ERROR ("the time at which the device's stream position was recorded is uncertain")
// (Microsoft, _AUDCLNT_BUFFERFLAGS enumeration (audioclient.h),
// https://learn.microsoft.com/en-us/windows/win32/api/audioclient/ne-audioclient-_audclnt_bufferflags).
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
    std::atomic<uint64_t> clipped_samples;
    std::atomic<uint64_t> discontinuities;
    std::atomic<uint64_t> timestamp_errors;
    std::atomic<uint64_t> silent_packets;
    std::atomic<uint64_t> sessions;
    std::atomic<uint64_t> position_back;
    std::atomic<uint64_t> long_gaps;
    std::atomic<uint64_t> repeats_dropped;
    std::atomic<uint64_t> position_corrections;
    std::atomic<uint64_t> largest_correction;  // frames
    std::atomic<uint64_t> time_mismatches;     // packets dropped by the time rule
    // A reset of the counts above except frames and sessions (CMD_COUNTERS_RESET): another thread increments
    // reset_request; the capture thread, their one writer, zeroes them at its next packet and copies reset_request into
    // reset_done.
    std::atomic<uint32_t> reset_request;
    std::atomic<uint32_t> reset_done;
};

struct FastLockin;
struct InputFilter;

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
    bool prev_time_ok;  // the previous packet's time came from the device, not marked BLK_TIMESTAMP_ERROR
    uint64_t time_tolerance;  // frames; 0 switches the time rule off
    uint64_t last_position;   // device position and time stamp of the last packet written, for the time rule
    uint64_t last_qpc;
    bool has_last;
    bool exact_next;          // after a dropped stale packet: the next packet's gap is real, not jitter
    // The packet dropped last by the time rule, while no packet has been written since: if the next packet agrees
    // with it and not with the reference, the reference is off and the dropped packet takes its place.
    bool has_cand;
    uint64_t cand_position;
    uint64_t cand_qpc;
    uint64_t drop_shift;      // frames taken out of the session offset for stale packets since the last packet written
    IngestCounters counters;
    // The fast demodulators (feedback.h), fed in this thread after every packet written; null when not used.
    FastLockin* fast;
    // The input filter (input_filter.h): fed with every record and frame written, in this thread; null when not used.
    // A packet that does not fit its filtered ring (held by a lossless reader there) is refused like one that does
    // not fit the raw ring.
    InputFilter* filter;
    // The channel mapping (input_controls.h, ChannelMap; interfaces.md Section 28.5): which of a two-channel device's
    // channels become In 1 and In 2 in the ring. Set by the main thread, read once per piece by this thread; it acts
    // on two-channel streams only.
    std::atomic<uint32_t> channel_map;
    uint32_t applied_channel_map;  // writer's mapping for the last accepted packet
    // Runs of exact zeros on a channel that carried signal (framework_plan.md, Section 77): per channel the length of
    // the current run (0: none), its first frame, and whether a non-zero sample came before it. A live analog input never
    // gives exact zeros, so a run longer than kZeroRunFlag after a non-zero sample is reported (EV_ZERO_RUN) as a
    // suspicion: data replaced by silence on its way from the converter. Zeros the ingest writes itself (gaps, silent
    // packets) and a new session clear every channel's state, so that only the device's own zeros count.
    uint32_t* zr_len;
    uint64_t* zr_first;
    uint8_t* zr_armed;
};

// A run of exact zeros is reported once it is longer than this many frames: the user's choice (framework_plan.md,
// Section 77), which a one-packet insertion at 44.1 or 48 kHz (5 or 6 frames) stays below and two packets pass.
// Section 77.1 of the plan now points to notes/framework/e2x2_frame_drops.md, Section 9.1, whose Table 20 lists the
// cases (runs of 2, 4, 8 or more than 10 frames). A USB packet holds 5 or 6 frames at 44.1 kHz and 6 at 48 kHz (that
// note's Eq. 2), so two packets are 11 or 12 frames and pass the rule; one packet at 88.2 kHz and above (11 or more
// frames) passes too. The price is the chance runs of an idle input whose noise is small against the converter's
// step: by that note's Eq. 19, 0.77 a second for analog noise of one step on an idle 16-bit input at 48 kHz, and
// 2.5 an hour for noise of two steps.
constexpr uint32_t kZeroRunFlag = 10;

// Set up for a stream; allocates the copy of the previous packet and the zero-run state of each channel (the only
// allocations). gap_max is clamped to
// capacity - K. Positions must be exact and repeats are dropped until ingest_set_policy says otherwise.
bool ingest_init(Ingest* in, Ring* ring, BlockRing* blocks, EventRing* events, SampleFormat format, uint32_t channels,
                 uint32_t sample_rate, uint64_t largest_write, uint64_t gap_max);
void ingest_free(Ingest* in);

// Tolerance for jittering device positions (frames) and whether repeated packets are dropped.
void ingest_set_policy(Ingest* in, uint64_t position_tolerance, bool drop_repeats);

// Tolerance of the time rule, in frames (0: off). It must exceed the jitter of the time stamps: in timer-driven mode
// they carry the poll interval.
// (The rule compares the position's advance with the stamps' elapsed time, (qpc - qpc_last) 1e-7 fs frames, header
// above; a stamp jitter of j seconds moves that comparison by j fs frames.)
void ingest_set_time_tolerance(Ingest* in, uint64_t frames);

// The next packet starts a new session (after the stream was stopped and started again, or reopened).
void ingest_end_session(Ingest* in);

enum IngestResult { INGEST_WRITTEN = 0, INGEST_REFUSED = 1, INGEST_DROPPED_REPEAT = 2, INGEST_DROPPED_TIME = 3 };

// Handle one packet. flags are block flags already mapped from the driver's (BLK_DISCONTINUITY, BLK_SILENT,
// BLK_TIMESTAMP_ERROR). data holds frames * channels samples in the ingest's format; it is ignored for a silent packet.
int ingest_packet(Ingest* in, const void* data, uint32_t frames, uint64_t device_position, uint64_t qpc_100ns,
                  uint32_t flags);
