// The ASIO stream's work at each buffer switch (framework_plan.md, Section 110.3, items 3 to 5), apart from the SDK.
// At a switch the driver hands over one half of every channel's double buffer: the inputs' half it has just filled and
// the outputs' half it plays next. The core interleaves the input half into the ingest at the switch's sample
// position, with the time of Eq. (446) for its first frame, and fills the output half from the output's render, input
// first, so that the fast demodulators (ingest_packet) run before the controller (output_render), item 7. A sample
// position beyond the one expected is a drop-out: the ingest fills the input's gap with zeros, and output_skip moves
// the output's index on by the frames the device played meanwhile, so that each ring's index stays on the device's
// time line.
//
// The SDK's glue (asio_stream.h, Windows) calls it from the driver's callback; asio_core_checks drives it as a simulated
// driver. It includes no SDK header, so it builds and is checked everywhere; its sample types mirror asio.h's values,
// which asio_stream.cpp checks against the SDK. Nothing here allocates, locks or waits after asio_core_init.
//
// The ingest it feeds needs exact positions and no dropping of repeats (ingest_set_policy(in, 0, false)) and no time
// rule (ingest_set_time_tolerance(in, 0)): every half the driver hands over holds new frames at the position it names,
// whereas the callbacks of a USB driver can come in bursts microseconds apart (Section 110.16), in which identical
// halves, of a silent input for instance, would pass for repeats, and in which the time of the callback says little
// about the time of the half.
#pragma once

#include <atomic>
#include <cstdint>
#include <vector>

#include "ingest.h"
#include "output.h"
#include "sample.h"

// The ASIOSampleType values (asio.h) the stream converts: little-endian integers of 16, 24 (packed) and 32 bits,
// 32-bit words that hold 16, 18, 20 or 24 bits right-aligned, and floats of 32 and 64 bits. The big-endian types and
// DSD are refused.
enum AsioType : int32_t {
    ASIO_T_INT16LSB = 16,
    ASIO_T_INT24LSB = 17,
    ASIO_T_INT32LSB = 18,
    ASIO_T_FLOAT32LSB = 19,
    ASIO_T_FLOAT64LSB = 20,
    ASIO_T_INT32LSB16 = 24,
    ASIO_T_INT32LSB18 = 25,
    ASIO_T_INT32LSB20 = 26,
    ASIO_T_INT32LSB24 = 27,
};
bool asio_core_type_supported(int32_t type);
uint32_t asio_core_type_bytes(int32_t type);  // bytes per sample in a half; 0 for a type the stream does not convert

struct AsioCore {
    uint32_t inputs = 0, outputs = 0;
    std::vector<int32_t> in_types, out_types;
    std::vector<void*> in_halves, out_halves;  // [2 * k + h]: half h of channel k, as ASIOCreateBuffers returned it
    uint32_t size = 0;                         // N, frames per half
    double rate = 0.0;
    std::atomic<uint32_t> in_latency{0}, out_latency{0};  // frames (ASIOGetLatencies); read at every switch
    // What the ingest receives, interleaved: FMT_F32 if every input is a float type, otherwise FMT_I32, full-scale
    // words. The ingest must have been set up with this format and `inputs` channels.
    SampleFormat ingest_format = FMT_UNKNOWN;
    // Set while the driver is stopped and kept until it has stopped again. Null input: the input halves are not read.
    // Null output: the output halves are filled with silence.
    Ingest* ingest = nullptr;
    Output* output = nullptr;
    // scratch, sized by asio_core_init: N interleaved frames of the inputs in ingest_format, N samples of one output
    std::vector<int32_t> in_words;
    std::vector<float> in_floats;
    std::vector<float> column;
    // the sample positions
    bool have_pos = false;
    uint64_t next_pos = 0;  // the position expected at the next switch
    // The switches' times smoothed (framework_plan.md, Section 110.19, design C): a delay-locked loop of this bandwidth
    // through the callbacks' times, which scatter by the driver's USB service (Section 110.17), gives the time of each
    // switch on a line [F. Adriaensen, "Using a DLL to filter time", 2005, Sections 3 and 4; framework_plan.md, [L12]].
    // 0: the callbacks' own times. Set before the first switch; asio_core_init keeps it.
    double dll_bandwidth_hz = 0.5;
    bool dll_on = false;
    uint64_t dll_base = 0;              // 100 ns: the times below are counted from it, for the precision of double
    double dll_t0 = 0.0, dll_t1 = 0.0;  // this switch's smoothed time and the next one's predicted time
    double dll_e2 = 0.0;                // the period of a half, as the loop estimates it (100 ns)
    double dll_b = 0.0, dll_c = 0.0;    // the loop's gains, sqrt(2) w and w^2 with w = 2 pi B N / fs
    uint64_t dll_pos = 0;               // the position dll_t1 is for
    // The shift between the rings (Section 110.19): the ingest's index of a half's first frame less the output's index
    // of it, from the latest switch that fed both; the input frame taken while output frame n sounds has the index
    // n + ring_shift + L_in + L_out, with the driver's latencies taken for the true delays.
    std::atomic<int64_t> ring_shift{0};
    std::atomic<uint32_t> ring_shift_valid{0};
    // counts, written at the switches and read by any thread
    std::atomic<uint64_t> switches{0};
    std::atomic<uint64_t> jumps{0}, jumped_frames{0};  // positions beyond the one expected, and the frames skipped
    std::atomic<uint64_t> backs{0};                    // positions before the one expected
    std::atomic<uint64_t> restarts{0};
};

// Set the channels and their types, the half's size, the rate and the latencies, choose the ingest's format and size
// the scratch. False, with *why, if a channel's type is one the stream does not convert or the size or rate is zero.
// The counts are not reset: a core set up again, for a driver opened again, goes on counting.
bool asio_core_init(AsioCore* c, uint32_t inputs, const int32_t* in_types, uint32_t outputs, const int32_t* out_types,
                    uint32_t size, double rate, uint32_t in_latency, uint32_t out_latency, const char** why);

// The halves of input or output channel k.
void asio_core_set_halves(AsioCore* c, bool input, uint32_t k, void* half0, void* half1);

// The driver's latencies changed (kAsioLatenciesChanged): they apply from the next switch.
void asio_core_set_latencies(AsioCore* c, uint32_t in_latency, uint32_t out_latency);

// One buffer switch. index: the half to read and to fill (0 or 1); pos: the sample position of the half's first frame;
// qpc_100ns: the performance counter at the switch, in units of 100 ns (0: unknown). With dll_bandwidth_hz above 0
// the switch's time t is the loop's smoothed time for it (asio_core_smoothed_time), otherwise qpc_100ns itself.
//  - The input's packet carries the time t0 = t - L_in / fs of its first frame (Eq. 446).
//  - The output's block record carries the play position n0 - L_out with the time t, n0 being the output
//    index of the half's first frame: the frame that sounds at the switch, which the half's first frame follows
//    L_out frames later. While n0 < L_out no frame of the stream sounds yet, and the record carries no time (0 and 0),
//    as the first fill of the other backends does.
//  - A position beyond the one expected skips the frames between, in both directions, and marks the input's packet
//    BLK_DISCONTINUITY; a position before it marks the packet so too, and the ingest starts a new session while the
//    output goes on.
void asio_core_switch(AsioCore* c, int index, uint64_t pos, uint64_t qpc_100ns);

// The driver was started again (after a reset request): the next switch's position is taken as it comes, the ingest
// starts a new session with it and the output a new one, and the time loop starts again. Only while the driver is
// stopped.
void asio_core_restart(AsioCore* c);

// The smoothed time of the switch at position pos whose callback came at qpc_100ns, and the loop's update with it:
// the first switch, and the first after a position back, take the callback's own time and start the loop again; a
// position beyond the one expected moves the loop's prediction on by the frames skipped. Called by asio_core_switch.
uint64_t asio_core_smoothed_time(AsioCore* c, uint64_t pos, uint64_t qpc_100ns);
