// The platform's audio layer under one set of names (framework plan, Section 37.1): WASAPI on Windows
// (wasapi_stream.h, wasapi_devices.h), ALSA on Linux (alsa_stream.h) and AAudio on Android (aaudio_stream.h; Section
// 159.9). The engine (apps/engine_main.cpp) and the device list (device_list.cpp) use only these names and the types of
// stream_types.h.
//
// AudioStream has the same fields on both: name, id, share, wait, format, rate, channels, valid_bits,
// buffer_frames, period_100ns, buffer_100ns, and the processing fields raw_supported, raw_active, effects_known,
// effects_on, effects_fixed and effects_switched_off (always zero on Linux).
//
// The loops' error code (*code_out) is the failing HRESULT on Windows and a negative errno on Linux.
#pragma once

#include <atomic>
#include <cstddef>
#include <cstdint>

#include "ingest.h"
#include "output.h"
#include "stream_types.h"

#if defined(_WIN32)

#include "wasapi_devices.h"
#include "wasapi_stream.h"

using AudioStream = WasapiStream;
constexpr const char* kAudioApi = "WASAPI";

inline int audio_list(bool capture, DeviceInfo* out, int max, char* err, size_t errlen) {
    return wasapi_list(capture, out, max, err, errlen);
}
// An endpoint's identifier names its direction on Windows; ALSA's PCM names do not, so the direction is passed.
inline int audio_exclusive_formats(bool, const wchar_t* id, uint32_t max_channels, FormatSupport* out, int max) {
    return wasapi_exclusive_formats(id, max_channels, out, max);
}
inline int audio_open(AudioStream* s, const StreamConfig* cfg, char* err, size_t errlen) {
    return wasapi_open(s, cfg, err, errlen);
}
inline bool audio_volume_read(AudioStream* s, VolumeReading* v) { return wasapi_volume_read(s, v); }
inline bool audio_effects_refresh(AudioStream* s) { return wasapi_effects_refresh(s); }
inline int audio_start(AudioStream* s) { return wasapi_start(s); }
inline int audio_stop(AudioStream* s) { return wasapi_stop(s); }
inline void audio_close(AudioStream* s) { wasapi_close(s); }
inline int audio_capture_loop(AudioStream* s, Ingest* in, std::atomic<int>* stop, long* code_out) {
    return wasapi_capture_loop(s, in, stop, code_out);
}
inline int audio_render_loop(AudioStream* s, Output* out, std::atomic<int>* stop, long* code_out,
                             const RenderLoopConfig* cfg) {
    return wasapi_render_loop(s, out, stop, code_out, cfg);
}
// The duplex mode (stream_types.h, DuplexLink): exclusive, event-driven streams of one device.
constexpr bool kAudioDuplex = true;
inline bool audio_same_device(const AudioStream* a, const AudioStream* b) { return wasapi_same_device(a, b); }
inline int audio_duplex_loop(AudioStream* s, Output* out, std::atomic<int>* stop, long* code_out,
                             const RenderLoopConfig* cfg, DuplexLink* link) {
    return wasapi_duplex_loop(s, out, stop, code_out, cfg, link);
}

#elif defined(__ANDROID__)

#include "aaudio_stream.h"  // declares AudioStream (AndroidAudioStream), kAudioApi and the audio_* functions

#else

#include "alsa_stream.h"  // declares AudioStream (AlsaStream), kAudioApi and the audio_* functions

#endif
