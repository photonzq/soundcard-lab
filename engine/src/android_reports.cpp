// The app's reports of what only Java can read on Android (android_reports.h).
#include "android_reports.h"

#include "device_list.h"  // kDeviceRates

#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <mutex>
#include <string>
#include <vector>

namespace {

std::mutex g_mutex;
int32_t g_output_device = 0;
AndroidVolumeReport g_volume = {false, false, 0.0, 0.0};
AndroidEffectsReport g_effects = {false, 0u, false};
std::vector<AndroidDevice> g_devices[2];  // [0] the outputs, [1] the inputs (framework_plan.md, Section 159.34)
uint64_t g_device_changes = 0;

// One line's device, n bytes at p: false for a line without a positive id before its tab.
bool parse_device(const char* p, size_t n, AndroidDevice* d) {
    const char* tab = static_cast<const char*>(std::memchr(p, '\t', n));
    if (tab == nullptr) return false;
    const size_t k = static_cast<size_t>(tab - p);
    char num[16];
    if (k == 0 || k >= sizeof(num)) return false;
    std::memcpy(num, p, k);
    num[k] = 0;
    char* end = nullptr;
    const long v = std::strtol(num, &end, 10);
    if (*end != 0 || v <= 0 || v > INT32_MAX) return false;
    d->id = static_cast<int32_t>(v);
    // The rates after a second tab, if any: the bits of kDeviceRates among them (Section 159.54).
    const char* name = tab + 1;
    size_t m = n - k - 1;
    d->rate_bits = 0;
    const char* tab2 = static_cast<const char*>(std::memchr(name, '\t', m));
    if (tab2 != nullptr) {
        const size_t name_len = static_cast<size_t>(tab2 - name);
        std::string rates(tab2 + 1, m - name_len - 1);
        for (size_t at = 0; at < rates.size();) {
            const size_t comma = rates.find(',', at);
            const std::string one = rates.substr(at, comma == std::string::npos ? std::string::npos : comma - at);
            char* stop = nullptr;
            const long rate = std::strtol(one.c_str(), &stop, 10);
            if (stop != one.c_str() && *stop == 0)
                for (uint32_t b = 0; b < 8; ++b)
                    if (rate == static_cast<long>(kDeviceRates[b])) d->rate_bits |= 1u << b;
            if (comma == std::string::npos) break;
            at = comma + 1;
        }
        m = name_len;
    }
    // The name, cut where it would not fit at a whole UTF-8 character: back from a continuation byte (10xxxxxx).
    if (m > sizeof(d->name) - 1) {
        m = sizeof(d->name) - 1;
        while (m > 0 && (static_cast<unsigned char>(name[m]) & 0xC0u) == 0x80u) --m;
    }
    std::memcpy(d->name, name, m);
    d->name[m] = 0;
    return true;
}

bool same_devices(const std::vector<AndroidDevice>& a, const std::vector<AndroidDevice>& b) {
    if (a.size() != b.size()) return false;
    for (size_t i = 0; i < a.size(); ++i)
        if (a[i].id != b[i].id || std::strcmp(a[i].name, b[i].name) != 0 || a[i].rate_bits != b[i].rate_bits)
            return false;
    return true;
}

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
    // Another output, or none: the volume reported for the one before is no longer this output's, so it is unknown
    // until the app reports again (android_aaudio_review.md, finding 7).
    if (device_id != g_output_device) g_volume = {false, false, 0.0, 0.0};
    g_output_device = device_id;
}

int32_t android_reports_output_device() {
    std::lock_guard<std::mutex> lock(g_mutex);
    return g_output_device;
}

void android_reports_set_volume(int32_t device_id, bool known, bool mute, double db, double scalar) {
    std::lock_guard<std::mutex> lock(g_mutex);
    if (device_id != g_output_device) return;  // a report for an output that is no longer open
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

void android_reports_set_devices(bool capture, const char* lines) {
    std::vector<AndroidDevice> list;
    for (const char* p = lines != nullptr ? lines : ""; *p != 0;) {
        const char* nl = std::strchr(p, '\n');
        const size_t n = nl != nullptr ? static_cast<size_t>(nl - p) : std::strlen(p);
        AndroidDevice d;
        if (n > 0 && parse_device(p, n, &d)) list.push_back(d);
        if (nl == nullptr) break;
        p = nl + 1;
    }
    std::lock_guard<std::mutex> lock(g_mutex);
    std::vector<AndroidDevice>& old = g_devices[capture ? 1 : 0];
    if (same_devices(old, list)) return;
    old.swap(list);
    ++g_device_changes;
}

int android_reports_devices(bool capture, AndroidDevice* out, int max) {
    std::lock_guard<std::mutex> lock(g_mutex);
    const std::vector<AndroidDevice>& list = g_devices[capture ? 1 : 0];
    int n = 0;
    for (; n < max && static_cast<size_t>(n) < list.size(); ++n) out[n] = list[static_cast<size_t>(n)];
    return n;
}

uint64_t android_reports_devices_changes() {
    std::lock_guard<std::mutex> lock(g_mutex);
    return g_device_changes;
}
