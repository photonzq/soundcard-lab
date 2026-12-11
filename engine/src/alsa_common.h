// Helpers shared by the ALSA stream (alsa_stream.cpp) and the ALSA device list (alsa_devices.cpp).
#pragma once

#include <alsa/asoundlib.h>

#include <mutex>

#include "sample.h"

// ALSA prints its own errors on stderr (for example "ALSA lib pcm.c: Unknown PCM"); the layer returns them instead.
inline void alsa_no_message(const char*, int, const char*, int, const char*, ...) {}
inline void alsa_quiet_errors() {
    static std::once_flag once;
    std::call_once(once, [] { snd_lib_error_set_handler(alsa_no_message); });
}

// The ALSA format of a sample.h format on a little-endian machine. FMT_I24_IN_32 is S32_LE with 24 significant bits
// (MSB-aligned); ALSA's own S24_LE holds the 24 bits in the low bytes and is not one of the engine's formats.
inline snd_pcm_format_t alsa_format_of(SampleFormat f) {
    switch (f) {
    case FMT_I16: return SND_PCM_FORMAT_S16_LE;
    case FMT_I24: return SND_PCM_FORMAT_S24_3LE;
    case FMT_I24_IN_32: return SND_PCM_FORMAT_S32_LE;
    case FMT_I32: return SND_PCM_FORMAT_S32_LE;
    case FMT_F32: return SND_PCM_FORMAT_FLOAT_LE;
    default: return SND_PCM_FORMAT_UNKNOWN;
    }
}

// S32_LE is FMT_I24_IN_32 when the hardware fills only its 24 most significant bits.
inline SampleFormat alsa_sample_format(snd_pcm_format_t f, int significant_bits) {
    switch (f) {
    case SND_PCM_FORMAT_S16_LE: return FMT_I16;
    case SND_PCM_FORMAT_S24_3LE: return FMT_I24;
    case SND_PCM_FORMAT_S32_LE: return significant_bits == 24 ? FMT_I24_IN_32 : FMT_I32;
    case SND_PCM_FORMAT_FLOAT_LE: return FMT_F32;
    default: return FMT_UNKNOWN;
    }
}

// The shared PCM's rate and channels when the stream asks for none: 48 kHz, PipeWire's default clock rate, and two.
constexpr unsigned kAlsaSharedRate = 48000;
constexpr unsigned kAlsaSharedChannels = 2;
