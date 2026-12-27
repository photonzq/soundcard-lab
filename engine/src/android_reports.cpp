// The app's reports of what only Java can read on Android (android_reports.h).
#include "android_reports.h"

#include <cstdio>
#include <cstring>
#include <mutex>

namespace {

std::mutex g_mutex;
int32_t g_output_device = 0;
AndroidVolumeReport g_volume = {false, false, 0.0, 0.0};
AndroidEffectsReport g_effects = {false, 0u, false};

// The bits of the effect lists (wasapi_stream.h, EffectBit: bit k the k-th AUDIO_EFFECT_TYPE of ksmedia.h, bit 31 an
// effect of another type), which the gateway names (gw_core.cpp, kEffectNames). Android's capture effects, the echo
// canceller, the noise suppressor and the automatic gain control (AudioEffect.EFFECT_TYPE_AEC, EFFECT_TYPE_NS and
// EFFECT_TYPE_AGC, which the app names "aec", "ns" and "agc"), are the types of bits 0, 1 and 2.
constexpr uint32_t kEchoCancellation = 1u << 0;
constexpr uint32_t kNoiseSuppression = 1u << 1;
constexpr uint32_t kGainControl = 1u << 2;
constexpr uint32_t kOther = 1u << 31;

bool tag_is(const char* p, size_t n, const char* tag) { return n == std::strlen(tag) && std::strncmp(p, tag, n) == 0; }

uint32_t bits_of(const char* tags) {
    uint32_t bits = 0;
    if (tags == nullptr) return 0;
    for (const char* p = tags;;) {
        const char* end = std::strchr(p, ',');
        const size_t n = end != nullptr ? static_cast<size_t>(end - p) : std::strlen(p);
        if (tag_is(p, n, "aec")) bits |= kEchoCancellation;
        else if (tag_is(p, n, "ns")) bits |= kNoiseSuppression;
        else if (tag_is(p, n, "agc")) bits |= kGainControl;
        else if (n > 0) bits |= kOther;
        if (end == nullptr) break;
        p = end + 1;
    }
    return bits;
}

}  // namespace

void android_reports_set_output_device(int32_t device_id) {
    std::lock_guard<std::mutex> lock(g_mutex);
    g_output_device = device_id;
}

int32_t android_reports_output_device() {
    std::lock_guard<std::mutex> lock(g_mutex);
    return g_output_device;
}

void android_reports_set_volume(bool known, bool mute, double db, double scalar) {
    std::lock_guard<std::mutex> lock(g_mutex);
    g_volume = {known, known && mute, known ? db : 0.0, known ? scalar : 0.0};
}

AndroidVolumeReport android_reports_volume() {
    std::lock_guard<std::mutex> lock(g_mutex);
    return g_volume;
}

void android_reports_set_effects(bool known, const char* tags, bool silenced) {
    const uint32_t bits = known ? bits_of(tags) : 0u;
    bool was_silenced;
    {
        std::lock_guard<std::mutex> lock(g_mutex);
        was_silenced = g_effects.silenced;
        g_effects = {known, bits, known && silenced};
    }
    // A silenced input delivers zeros, which nothing in the samples tells apart from a quiet room: the console says so
    // where it begins and where it ends (the app shows the engine's console).
    if (known && silenced != was_silenced) {
        if (silenced)
            std::printf("input: Android silences the engine's input under its policy for concurrent capture, another "
                        "app capturing or this app no longer in the foreground; the input delivers zeros until it "
                        "ends\n");
        else
            std::printf("input: Android no longer silences the engine's input\n");
        std::fflush(stdout);
    }
}

AndroidEffectsReport android_reports_effects() {
    std::lock_guard<std::mutex> lock(g_mutex);
    return g_effects;
}
