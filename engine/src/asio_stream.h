// The ASIO stream (framework_plan.md, Section 110.3; Section 110.12, step 5): one driver for both directions (D4),
// buffers for every channel (D5), and the SDK's callbacks, which hand each buffer switch to the core (asio_core.h)
// with the sample position and the performance counter at the callback's entry. Windows, in builds with
// ENGINE_WITH_ASIO (SCM_ASIO) only. The SDK holds one driver per program, so the program has one stream at a time.
// The functions below run on the ASIO control thread (AsioControl::run); the callbacks run on the driver's threads.
#pragma once

#include <atomic>
#include <cstddef>
#include <cstdint>

#include "asio_core.h"
#include "asio_host.h"

// What the callbacks saw; written by them, read by any thread.
struct AsioStreamCounts {
    std::atomic<uint64_t> callbacks{0};
    std::atomic<uint64_t> without_time_info{0};  // bufferSwitch: the position asked for with ASIOGetSamplePosition
    std::atomic<uint64_t> without_position{0};   // no valid position at all: the one expected taken
    std::atomic<uint64_t> late{0};               // callbacks whose work took longer than one half (N / fs)
    std::atomic<uint64_t> work_max_100ns{0}, work_sum_100ns{0};
    std::atomic<uint64_t> resets{0}, resyncs{0}, overloads{0}, latency_changes{0}, rate_changes{0};
};

struct AsioStream {
    char driver[kAsioNameLength] = {};  // the name it was loaded by (the registry's description)
    AsioDesc desc;                      // the driver as opened, at the stream's rate
    int32_t size = 0;                   // N
    double rate = 0.0;
    int32_t in_latency = 0, out_latency = 0;  // frames, at the stream's size
    bool output_ready = false;                // ASIOOutputReady is supported: it is called after each switch
    bool loaded = false, prepared = false, running = false;
    AsioCore core;
    AsioStreamCounts counts;
    // The driver's requests, served on the control thread by whoever runs the stream: a reset (kAsioResetRequest, or
    // a rate changed from outside) reopens the driver (asio_stream_reopen), a change of the latencies reads them again
    // (asio_stream_update_latencies). They only count up; the server compares them with the ones it has served.
    std::atomic<uint32_t> reset_requests{0}, latency_requests{0};
};

// Load the driver, set the rate (0: keep the driver's), take its description, create buffers of `size` frames (0: the
// driver's preferred size) for every channel, read the latencies and set up the core, with no ingest and no output.
// False, with the reason and the driver unloaded, if any of it fails or a channel has a sample type the stream does
// not convert.
bool asio_stream_open(AsioStream* s, const char* driver, void* hwnd, double rate, int32_t size, char* err,
                      size_t errlen);

// Start the driver, feeding `in` and `out` (either may be null; asio_core.h says what then happens); both halves of
// every output are made silent first.
bool asio_stream_start(AsioStream* s, Ingest* in, Output* out, char* err, size_t errlen);

// Stop the driver: no switch is served after it returns.
void asio_stream_stop(AsioStream* s);

// Stop the driver if it runs, dispose of the buffers and unload it.
void asio_stream_close(AsioStream* s);

// A reset request served: stop, close, open the same driver at the same rate and size, and start it again with the
// same ingest and output, which begin new sessions (asio_core_restart). False, with the reason, if the driver cannot
// be opened again or its channels changed; the stream is then closed.
bool asio_stream_reopen(AsioStream* s, void* hwnd, char* err, size_t errlen);

// The latencies read again (kAsioLatenciesChanged); they apply from the next switch.
bool asio_stream_update_latencies(AsioStream* s, char* err, size_t errlen);
