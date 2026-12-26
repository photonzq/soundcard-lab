// The Android audio layer behind audio.h (framework_plan.md, Sections 159.9 and 159.10): AAudio streams, the phone's
// default input and output first. The counterpart of alsa_stream.h and wasapi_stream.h; the engine reaches it through
// audio.h.
//
// Step 1 of the port builds the programs before this layer exists: aaudio_stream.cpp is then a stand-in that lists no
// endpoints and opens no stream, saying why, so that the engine builds, links and starts without devices on a phone.
// The backend of step 2 keeps the engine's own capture and render loops, as the ALSA layer does: each loop reads or
// writes its stream blocking, with a timeout, and hands each packet to the ingest with the stream's frame position and
// the time of AAudio's time stamp on CLOCK_MONOTONIC.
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
    void* stream;  // AAudioStream*, null until the backend opens one
    bool render;
    ShareMode share;  // exclusive: AAudio's exclusive sharing mode, as granted; shared: AAudio's shared mode
    WaitMode wait;
    SampleFormat format;
    uint32_t rate;
    uint32_t channels;
    uint32_t valid_bits;
    uint32_t buffer_frames;  // the largest packet, K of Eq. (7)
    uint64_t period_100ns;
    uint64_t buffer_100ns;
    char name[128];
    wchar_t id[256];  // the endpoint's identifier, as the device list gives it
    // Windows' processing fields (wasapi_stream.h), zero on Android until the backend reports the input's effects.
    bool raw_supported;
    bool raw_active;
    bool effects_known;
    uint32_t effects_on;
    uint32_t effects_fixed;
    uint32_t effects_switched_off;
};

using AudioStream = AndroidAudioStream;
constexpr const char* kAudioApi = "AAudio";

// The endpoints of one direction (capture = true for inputs). Returns the number found (at most max), or -1.
int audio_list(bool capture, DeviceInfo* out, int max, char* err, size_t errlen);

// The formats an endpoint accepts in exclusive mode; -1 if it cannot be asked.
int audio_exclusive_formats(bool capture, const wchar_t* id, uint32_t max_channels, FormatSupport* out, int max);

int audio_open(AndroidAudioStream* s, const StreamConfig* cfg, char* err, size_t errlen);
bool audio_volume_read(AndroidAudioStream* s, VolumeReading* v);
bool audio_effects_refresh(AndroidAudioStream* s);
int audio_start(AndroidAudioStream* s);
int audio_stop(AndroidAudioStream* s);
void audio_close(AndroidAudioStream* s);

// The loops, as alsa_stream.h describes them; *code_out receives a negative errno or AAudio's result on failure.
int audio_capture_loop(AndroidAudioStream* s, Ingest* in, std::atomic<int>* stop, long* code_out);
int audio_render_loop(AndroidAudioStream* s, Output* out, std::atomic<int>* stop, long* code_out,
                      const RenderLoopConfig* cfg);

// No duplex mode on Android yet: the engine says so when it is asked for (engine_main.cpp).
constexpr bool kAudioDuplex = false;
bool audio_same_device(const AndroidAudioStream* a, const AndroidAudioStream* b);
int audio_duplex_loop(AndroidAudioStream* s, Output* out, std::atomic<int>* stop, long* code_out,
                      const RenderLoopConfig* cfg, DuplexLink* link);
