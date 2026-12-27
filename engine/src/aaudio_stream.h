// The Android audio layer behind audio.h (framework_plan.md, Sections 159.9, 159.10 and 159.13): AAudio streams, the
// phone's default input and output first. The counterpart of alsa_stream.h and wasapi_stream.h; the engine reaches it
// through audio.h.
//
// The layer keeps the engine's own capture and render loops, as the ALSA layer does: each loop reads or writes its
// AAudio stream itself, blocking for one burst at a time (event-driven) or without blocking every poll interval
// (timer-driven), and hands each packet to the ingest with its frame position and the time of AAudio's time stamp on
// CLOCK_MONOTONIC. The modes asked of AAudio, and what it granted, are printed when a stream opens.
//
// Positions and times. Capture: a packet's first frame is AAudio's read count after the read less the frames read,
// so that frames an overrun made AAudio skip count as missing; its time is that of AAudio's time stamp, the time at
// which the frame at the stamp's position entered the device, carried to the packet's position at the stream's rate.
// Render: the play position is the stamp's position, the frame that left the device at the stamp's time, plus the
// frames the device played without data, which the loop finds where the stamps' time runs ahead of their position.
//
// Latency (Section 159.16): AAudio has no call that gives it, so each loop prints its own estimate from the stamps once
// its stream's first second is over, and a summary when the loop ends: render from the engine's write to the device's
// output, capture from the device's input to the engine's read, each with the part outside AAudio's buffer.
#pragma once

#include <atomic>
#include <cstddef>
#include <cstdint>

#include "ingest.h"
#include "output.h"
#include "sample.h"
#include "stream_types.h"

// AAudio's own stream type is AAudioStream (aaudio/AAudio.h), hence this layer's longer name.
struct AndroidAudioStream {
    void* stream;  // AAudioStream*, null until audio_open
    bool render;
    ShareMode share;  // the mode AAudio granted: exclusive (its exclusive sharing mode) or shared
    WaitMode wait;
    SampleFormat format;
    uint32_t rate;
    uint32_t channels;
    uint32_t valid_bits;
    uint32_t buffer_frames;  // AAudio's buffer capacity: the largest packet, K of Eq. (7)
    uint64_t period_100ns;   // one burst
    uint64_t buffer_100ns;   // the capacity
    char name[128];
    wchar_t id[256];  // "default", or AAudio's device id as a decimal number
    // Windows' processing fields (wasapi_stream.h). raw_supported: an input preset without processing exists (API 28);
    // raw_active: it was asked for. The effects are those Android's recording configuration names, which the app
    // reports (android_reports.h, from API 29); without a report, effects_known stays false.
    bool raw_supported;
    bool raw_active;
    bool effects_known;
    uint32_t effects_on;
    uint32_t effects_fixed;
    uint32_t effects_switched_off;
    // The layer's own.
    int32_t device_id;       // AAudio's device id, 0 for the default device
    int32_t performance;     // the performance mode AAudio granted (aaudio_performance_mode_t)
    uint32_t burst_frames;   // AAudio's frames per burst
    uint32_t queue_frames;   // event-driven render: the frames kept queued, the period asked in whole bursts (two at least)
    uint32_t poll_ms;        // timer-driven: the interval between polls
    uint32_t rt_priority;    // the SCHED_FIFO priority asked for the loop's thread (--rt-priority)
    void* io;                // buffer_frames frames in the device format
    uint64_t frames;         // capture: the position after the last packet; render: frames written and skipped
    int32_t xruns;           // AAudio's xrun count when the loop last looked
    int64_t start_ns;        // CLOCK_MONOTONIC when the stream was started: a time stamp from before it is stale
};

using AudioStream = AndroidAudioStream;
constexpr const char* kAudioApi = "AAudio";

// The endpoints of one direction (capture = true for inputs): the default device, then the devices that the app lists
// through Android's AudioManager and reports (framework_plan.md, Section 159.34), by AAudio's id. Their formats are
// known only once a stream is open: opening an input here would also show the phone's microphone indicator.
int audio_list(bool capture, DeviceInfo* out, int max, char* err, size_t errlen);

// AAudio cannot be asked which formats a device takes without opening a stream: always -1.
int audio_exclusive_formats(bool capture, const wchar_t* id, uint32_t max_channels, FormatSupport* out, int max);

// Open the stream. Exclusive mode asks AAudio for an exclusive stream with the low-latency performance mode and the
// device's own format (or cfg->format), and reports in s->share what AAudio granted; shared mode asks for 32-bit float,
// with the low-latency mode when event-driven and the ordinary mode, with its larger buffers, when timer-driven. A rate
// or channel count of 0 leaves AAudio's choice (channels: 2). An input asks for the preset without processing
// (UNPROCESSED) unless cfg->processing is PROC_DEFAULT (VOICE_RECOGNITION, AAudio's default).
int audio_open(AndroidAudioStream* s, const StreamConfig* cfg, char* err, size_t errlen);

bool audio_volume_read(AndroidAudioStream* s, VolumeReading* v);  // AAudio has no volume: always false
bool audio_effects_refresh(AndroidAudioStream* s);                // always false
int audio_start(AndroidAudioStream* s);  // capture: start the stream (the render loop starts its own after the first fill)
int audio_stop(AndroidAudioStream* s);
void audio_close(AndroidAudioStream* s);

// Capture until *stop becomes nonzero or the device fails. *code_out receives AAudio's result on failure.
int audio_capture_loop(AndroidAudioStream* s, Ingest* in, std::atomic<int>* stop, long* code_out);
// Render until *stop becomes nonzero or the device fails: fill the queue before starting, keep it filled from
// output_render, and record the frames played without data with output_skip.
int audio_render_loop(AndroidAudioStream* s, Output* out, std::atomic<int>* stop, long* code_out,
                      const RenderLoopConfig* cfg);

// No duplex mode on Android yet: the engine says so when it is asked for (engine_main.cpp).
constexpr bool kAudioDuplex = false;
bool audio_same_device(const AndroidAudioStream* a, const AndroidAudioStream* b);
int audio_duplex_loop(AndroidAudioStream* s, Output* out, std::atomic<int>* stop, long* code_out,
                      const RenderLoopConfig* cfg, DuplexLink* link);
