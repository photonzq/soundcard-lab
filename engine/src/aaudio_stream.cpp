// The stand-in for the Android audio layer (aaudio_stream.h), step 1 of the port (framework_plan.md, Section 159.9):
// no endpoints and no streams, with a sentence that says why. The engine then starts without devices, as it may on
// every system (plan Section 62), and refuses an open with that sentence. The AAudio backend of step 2 replaces this
// file.
#include "aaudio_stream.h"

#include <cerrno>
#include <cstdio>
#include <cstring>

static const char kNoBackend[] =
    "this Android build has no audio backend yet: AAudio's streams come with the port's second step";

static void say(char* err, size_t errlen) {
    if (err != nullptr && errlen > 0) std::snprintf(err, errlen, "%s", kNoBackend);
}

int audio_list(bool, DeviceInfo*, int, char* err, size_t errlen) {
    if (err != nullptr && errlen > 0) err[0] = 0;
    return 0;
}

int audio_exclusive_formats(bool, const wchar_t*, uint32_t, FormatSupport*, int) { return -1; }

int audio_open(AndroidAudioStream* s, const StreamConfig*, char* err, size_t errlen) {
    std::memset(s, 0, sizeof(*s));
    say(err, errlen);
    return -1;
}

bool audio_volume_read(AndroidAudioStream*, VolumeReading* v) {
    std::memset(v, 0, sizeof(*v));
    return false;
}

bool audio_effects_refresh(AndroidAudioStream*) { return false; }

int audio_start(AndroidAudioStream*) { return -1; }

int audio_stop(AndroidAudioStream*) { return 0; }

void audio_close(AndroidAudioStream* s) { std::memset(s, 0, sizeof(*s)); }

int audio_capture_loop(AndroidAudioStream*, Ingest*, std::atomic<int>*, long* code_out) {
    *code_out = -ENOSYS;
    return LOOP_ERROR;
}

int audio_render_loop(AndroidAudioStream*, Output*, std::atomic<int>*, long* code_out, const RenderLoopConfig*) {
    *code_out = -ENOSYS;
    return LOOP_ERROR;
}

bool audio_same_device(const AndroidAudioStream*, const AndroidAudioStream*) { return false; }

int audio_duplex_loop(AndroidAudioStream*, Output*, std::atomic<int>*, long* code_out, const RenderLoopConfig*,
                      DuplexLink*) {
    *code_out = -ENOSYS;
    return LOOP_ERROR;
}
