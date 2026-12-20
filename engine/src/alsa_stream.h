// ALSA stream in exclusive or shared mode, waiting on the PCM or sleeping between reads (framework plan, Sections 37.1
// and 37.2): a capture stream with the capture loop that hands every packet to ingest_packet, or a render stream with
// the render loop that fills the device's buffer from the output (output.h). The counterpart of wasapi_stream.h; the
// engine reaches it through audio.h.
//
// Exclusive mode opens a card's own PCM (hw:CARD=<card>,DEV=<device>) and delivers the converter's codes unchanged,
// in a format the card accepts. Shared mode opens the PCM "default", PipeWire's ALSA plugin on a desktop, in 32-bit
// float; PipeWire converts the rate and channels to its own.
//
// Positions and times (Section 37.2): the position is the count of frames since the stream started, frames lost in an
// overrun included, so that the ingest fills them with zeros as it does after a WASAPI discontinuity. The streams run
// free (their stop threshold is ALSA's boundary): an input that is read late overwrites its oldest frames, which the
// loop skips and counts; an output that runs dry plays silence, which the loop records with output_skip. The time of a
// packet's first frame is Eq. (118), t0 = t - a / fs, from the PCM's status on CLOCK_MONOTONIC, and an output's play
// position Eq. (119), p = w - d.
#pragma once

#include <atomic>
#include <cstddef>
#include <cstdint>

#include "ingest.h"
#include "output.h"
#include "sample.h"
#include "stream_types.h"

struct AlsaStream {
    void* pcm;         // snd_pcm_t*
    void* mixer;       // snd_mixer_t*, opened by the first audio_volume_read
    void* mixer_elem;  // snd_mixer_elem_t*: the volume element read
    bool mixer_tried;
    bool render;
    ShareMode share;
    WaitMode wait;
    SampleFormat format;
    uint32_t rate;
    uint32_t channels;
    uint32_t valid_bits;
    uint32_t buffer_frames;  // the PCM's buffer: the largest packet, K of Eq. (7)
    uint32_t period_frames;
    uint32_t poll_ms;
    uint64_t period_100ns;
    uint64_t buffer_100ns;
    uint32_t rt_priority;    // the SCHED_FIFO priority the loop asks for (0: normal scheduling)
    bool rt_active;          // the loop's thread runs at that priority
    bool tstamp_monotonic;   // the PCM's time stamps are on CLOCK_MONOTONIC; otherwise the loop reads the clock itself
    char name[128];
    wchar_t id[256];         // the PCM's name, as the device list gives it
    char pcm_name[256];
    char mixer_name[64];     // hw:CARD=<card> for a card, "default" for the shared PCM
    // Windows' processing fields (wasapi_stream.h), always zero on Linux (interfaces.md, Section 27.4).
    bool raw_supported;
    bool raw_active;
    bool effects_known;
    uint32_t effects_on;
    uint32_t effects_fixed;
    uint32_t effects_switched_off;
    void* io;         // buffer_frames frames in the device format, for reading or writing
    uint64_t frames;  // capture: frames read and lost since the start; render: frames written and skipped
    // Capture: what a loop carries from one read to the next (alsa_stream.cpp, capture_step), kept with the stream so
    // that a loop that takes the stream over (the duplex mode's handover) goes on counting its frames.
    uint32_t cap_pending;   // flags for the next packet
    bool cap_have_next;     // cap_next_t is the expected capture time of the next frame
    double cap_next_t;
    bool cap_restarted;     // the PCM was prepared and started again: count the frames lost meanwhile by time
};

using AudioStream = AlsaStream;
constexpr const char* kAudioApi = "ALSA";

// The endpoints of one direction (capture = true for inputs): first the PCM "default" (shared mode), then each card's
// PCM devices of that direction (exclusive mode). Returns the number found (at most max), or -1.
int audio_list(bool capture, DeviceInfo* out, int max, char* err, size_t errlen);

// Formats a card's PCM accepts among the common rates (44.1 to 384 kHz), the formats of sample.h and channel counts
// from 1 to max_channels; 0 for "default"; -1 if the PCM cannot be opened (for example while PipeWire holds the card).
int audio_exclusive_formats(bool capture, const wchar_t* id, uint32_t max_channels, FormatSupport* out, int max);

// Open the stream. Exclusive mode: the card's PCM named by cfg->device_id, or the first card's of the direction if it
// is null; "default" is refused. Shared mode: "default" only; a card's PCM is refused. The thread that runs the loop
// later need not be the one that opened it.
int audio_open(AlsaStream* s, const StreamConfig* cfg, char* err, size_t errlen);

// The volume of the stream's mixer (interfaces.md, Section 27.4): a card's "Master" (or "PCM") playback element or its
// "Capture" element, in dB from the card; PipeWire's "Master" or "Capture" control for the shared PCM, whose value is
// the cube root of the linear gain (the plugin's default), so its level in dB is 60 log10 of the value. Returns v->known.
bool audio_volume_read(AlsaStream* s, VolumeReading* v);

// No system effects on Linux: always false.
bool audio_effects_refresh(AlsaStream* s);

int audio_start(AlsaStream* s);  // capture: start the PCM (the render loop starts its own after the first fill)
int audio_stop(AlsaStream* s);
void audio_close(AlsaStream* s);

// Capture until *stop becomes nonzero or the device fails. Raises the thread to SCHED_FIFO at s->rt_priority when the
// user's limit allows it, and prints which priority it runs at. *code_out receives a negative errno on failure.
int audio_capture_loop(AlsaStream* s, Ingest* in, std::atomic<int>* stop, long* code_out);

// Render until *stop becomes nonzero or the device fails: fill the queue before starting, keep it filled from
// output_render, and record the frames played as silence with output_skip. Event-driven, the buffer is kept full and
// the loop wakes each period; timer-driven, cfg->queue_frames are kept queued. The caller stops it with audio_stop.
int audio_render_loop(AlsaStream* s, Output* out, std::atomic<int>* stop, long* code_out, const RenderLoopConfig* cfg);

// The duplex mode (stream_types.h, DuplexLink; framework_plan.md, Section 110.12): exclusive, event-driven PCMs of one
// card.
constexpr bool kAudioDuplex = true;
// Whether two streams are PCMs of one card (hw:CARD=<card>,DEV=<n>): the duplex mode's condition, since a card's
// capture and playback run on its one clock.
bool audio_same_device(const AlsaStream* a, const AlsaStream* b);
// The duplex loop: render as audio_render_loop does in event-driven mode, and serve an input of the same card that the
// main thread attaches, as audio_capture_loop does. Polls both PCMs, the input's descriptors first, and serves the input
// before the output when both are ready; starts an attached input and stops it again when it is detached or the loop
// ends; publishes the time from each input event to the next output event (DuplexPhase). Returns the render stream's
// end; an attached input's end goes to link->end. The caller stops the render stream with audio_stop.
int audio_duplex_loop(AlsaStream* s, Output* out, std::atomic<int>* stop, long* code_out, const RenderLoopConfig* cfg,
                      DuplexLink* link);
