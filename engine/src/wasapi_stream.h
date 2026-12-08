// WASAPI stream in exclusive or shared mode, event-driven or timer-driven (framework plan, Section 4, Table 3 and
// Section 18): a capture stream with the capture loop that hands every packet to ingest_packet, or a render stream
// with the render loop that fills the device's buffer from the output (output.h).
//
// Exclusive mode delivers the converter's codes unchanged, in a format the device accepts. Shared mode delivers the
// Windows mix format (normally 32-bit float at the mix rate); another rate or channel count is converted by Windows.
// Both report the device position and time of every packet, so the index arithmetic is the same.
//
// The caller initialises COM as multithreaded in each thread that calls these functions.
#pragma once

#include <atomic>
#include <cstddef>
#include <cstdint>

#include "ingest.h"
#include "output.h"
#include "sample.h"

enum ShareMode : uint32_t { SHARE_EXCLUSIVE = 0, SHARE_SHARED = 1 };
enum WaitMode : uint32_t { WAIT_EVENT = 0, WAIT_TIMER = 1 };

struct StreamConfig {
    const wchar_t* device_id;  // null: the default endpoint of the direction
    ShareMode share;
    WaitMode wait;
    uint32_t rate;           // 0: the mix rate
    uint32_t channels;       // 0: the mix channel count
    SampleFormat format;     // exclusive, FMT_UNKNOWN: the first of int24-in-32, int32, int24, int16, float32 accepted
                             // shared: ignored, the mix format is used
    uint64_t buffer_100ns;   // 0: event-driven exclusive uses the default device period, others 20 ms (event) or
                             // 200 ms (timer)
    uint32_t poll_ms;        // timer-driven: interval between polls
    bool render;             // false: capture stream, true: render stream
    uint64_t period_100ns;   // timer-driven exclusive: requested device period, clamped by Windows [W3]; 0: default
};

struct WasapiStream {
    void* device;   // IMMDevice*
    void* client;   // IAudioClient*
    void* capture;  // IAudioCaptureClient* (capture stream)
    void* render_client;  // IAudioRenderClient* (render stream)
    void* clock;    // IAudioClock*
    uint64_t clock_freq;  // IAudioClock::GetFrequency: units of the device position per second
    bool render;
    void* event;    // HANDLE, event-driven mode
    void* timer;    // HANDLE, timer-driven mode
    ShareMode share;
    WaitMode wait;
    SampleFormat format;
    uint32_t rate;
    uint32_t channels;
    uint32_t valid_bits;
    uint32_t buffer_frames;  // GetBufferSize: the largest packet, K of Eq. (7)
    uint32_t poll_ms;
    uint64_t period_100ns;   // device period actually used (default period in shared mode)
    uint64_t buffer_100ns;
    char name[128];
    wchar_t id[256];
};

int wasapi_open(WasapiStream* s, const StreamConfig* cfg, char* err, size_t errlen);
int wasapi_start(WasapiStream* s);
int wasapi_stop(WasapiStream* s);
void wasapi_close(WasapiStream* s);

enum LoopEnd { LOOP_STOPPED = 0, LOOP_DEVICE_LOST = 1, LOOP_ERROR = 2 };

// Capture until *stop becomes nonzero or the device fails. Raises the thread to the MMCSS task "Pro Audio" while it
// runs. *hr_out receives the failing HRESULT, if any. Call from the capture thread after wasapi_start.
int wasapi_capture_loop(WasapiStream* s, Ingest* in, std::atomic<int>* stop, long* hr_out);

struct RenderLoopConfig {
    uint64_t queue_frames;      // timer-driven and shared event-driven: frames kept queued ahead of the device
    uint64_t tolerance_frames;  // how far the play position may run ahead of the frames written before it counts
                                // as an underrun (allows for position jitter)
    uint32_t stall_after_ms;    // debug: hold the render thread once, this long after the start (0: never)
    uint32_t stall_ms;
};

// Render until *stop becomes nonzero or the device fails: fill the buffer before starting, keep the queue filled from
// output_render, and when the play position runs ahead of the frames written, record the frames played without new
// data with output_skip. Starts the stream itself (after the first fill); the caller stops it with wasapi_stop.
int wasapi_render_loop(WasapiStream* s, Output* out, std::atomic<int>* stop, long* hr_out, const RenderLoopConfig* cfg);
