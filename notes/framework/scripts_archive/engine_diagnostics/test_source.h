// Synthetic source of packets, used in place of a device (framework plan, Sections 12 and 13): sine tones and white
// noise as 32-bit floats, packets of varying length, and faults injected at chosen device positions. It calls the
// same ingest_packet as the WASAPI capture loop, so every check of the index arithmetic runs without hardware.
#pragma once

#include <atomic>
#include <cstdint>

#include "ingest.h"

enum TestFaultKind : uint32_t {
    FAULT_GAP = 1,            // the device position jumps ahead by `frames` (frames lost in the "driver")
    FAULT_DISCONTINUITY = 2,  // the packet carries the discontinuity flag
    FAULT_POSITION_BACK = 3,  // the device position steps back by `frames`
    FAULT_SILENT = 4,         // the packet carries the silent flag
    FAULT_REPEAT = 5,         // after the packet, the same packet again with the next position and a time stamp
                              // only 0.2 ms later, as a faulty driver delivers it
    FAULT_STALE_BUFFER = 6,   // after the packet, `frames` stale frames with a time stamp only 0.12 ms later, and
                              // `lost` real frames never delivered; the device position counts both, the clock
                              // only the lost ones
    FAULT_STAMP_OFFSET = 7,   // the packet's time stamp is off by `frames` frames, late, or early if `lost` is 1; the
                              // position and the samples are right
};

struct TestFault {
    uint64_t at_position;  // applied to the first packet that starts at or after this device position
    TestFaultKind kind;
    uint32_t frames;
    uint32_t lost;         // FAULT_STALE_BUFFER only
};

struct TestTone {
    double freq_hz;
    double amplitude;  // full scale = 1
};

struct TestSourceConfig {
    uint32_t sample_rate;
    uint32_t channels;
    uint32_t packet_frames;   // mean packet length
    uint32_t packet_jitter;   // packet lengths vary uniformly by +- this, never above packet_frames + jitter
    TestTone tones[4];        // the same tones on every channel, channel c shifted in phase by c * pi / 4
    uint32_t n_tones;
    double noise_rms;         // white Gaussian noise, independent per channel
    uint32_t position_jitter; // reported positions are off by up to +- this many frames (the data stay continuous)
    uint64_t seed;
    bool real_time;           // pace packets at the sample rate; otherwise as fast as possible
    TestFault faults[16];
    uint32_t n_faults;
    uint64_t total_frames;    // stop after this many device frames; 0 runs until *stop is set
    uint64_t qpc_base_100ns = 0;  // the time stamp of device frame 0 (the performance counter does not start at 0)
};

// The largest packet the source produces, the K of the stream it feeds.
inline uint32_t test_source_largest_packet(const TestSourceConfig* c) { return c->packet_frames + c->packet_jitter; }

// Run until total_frames are produced or *stop becomes nonzero. The ingest must use FMT_F32 and the same channel
// count. Returns 0, or -1 if the configuration is invalid.
int test_source_run(const TestSourceConfig* cfg, Ingest* in, std::atomic<int>* stop);
