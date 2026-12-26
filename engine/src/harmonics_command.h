// Command 97, HARMONICS_MEASURE (notes/framework/interfaces.md, Section 26.2): the harmonics of a range of input frames
// that is already in the capture ring (raw or filtered), read by the engine's harmonic demodulator (harmonics.h) on
// each channel of a mask, and published in the results mapping's harmonics slot (slot 8, kind 9) under the request's
// number. The engine executable's command thread calls it; it copies the range from the ring and never waits for
// frames that have not been written.
#pragma once

#include <cstdint>
#include <limits>

#include "command_ring.h"
#include "gen_commands.h"
#include "shm_layout.h"

// What the command needs from the engine besides the request.
struct HarmonicsSources {
    const StreamViews* raw;       // the capture stream; null without one
    const StreamViews* filtered;  // its filtered stream (input_filter.h); null when there is none
    bool filter_set;              // a filter is set on some channel: a result of the filtered input is marked so
    void* results;                // the results mapping (results_layout.h), with the harmonics slot
    GenCommandQueue* queue;       // the generator's queue, for a reference tone's phase; null without an output
    double fs_out;                // the output's sample rate, 0 without an output
    double delta;                 // the offset Delta of code 35 (frames): n_in = n_out + delta
    // The FRA's delay kept for the streams open now (code 79; framework_plan.md, Section 89.7), the same n_in - n_out;
    // NaN when none is kept. A request with bit 21 of iargs[2] takes it in place of delta.
    double kept_delta = std::numeric_limits<double>::quiet_NaN();
};

// Carry out request r (code 97): on success publish the result, fill r->results ([0] the request's number, [1] the
// frames used, [2] a_1 and [3] THD of the lowest channel in the mask), count *requests up (the request's number is the
// new count) and return 0. Otherwise return the result code (1 no stream or no harmonics slot, 3 refused) and set *why
// to the reason, at most 63 characters (the reply field). The packing of iargs[2]: the channel mask in bits 0 to 15,
// the window (0 whole periods, 1 Hann) times 65536, the input (0 raw, 1 filtered) times 1048576, and bit 21 (2097152)
// to place the reference tone by the FRA's delay kept rather than by Delta (refused when none is kept).
int32_t harmonics_command(const HarmonicsSources* s, CommandRecord* r, uint64_t* requests, const char** why);
