// The input's controls on Windows (interfaces.md, Section 28.2): one control, the capture endpoint's level
// (IAudioEndpointVolume). Windows identifies its software fallback. A hardware-backed level remains of unknown
// kind because being implemented by the device does not locate the control relative to the ADC.
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>

#include <endpointvolume.h>
#include <mmdeviceapi.h>

#include <cmath>
#include <cstdio>
#include <cstring>
#include <limits>

#include "input_controls_platform.h"
#include "seqlock.h"

namespace {

InputControlRecord g_rec;
InputSourceStatus g_status[kInputControlSources];
int g_n = 0;
uint32_t g_mode = CTL_MODE_NONE;

IAudioEndpointVolume* volume_of(WasapiStream* s) {
    VolumeReading v;
    wasapi_volume_read(s, &v);  // activates the interface the first time
    return static_cast<IAudioEndpointVolume*>(s->endpoint_volume);
}

void set_status(int which, int code, const char* tool, const char* message) {
    InputSourceStatus* st = &g_status[which];
    st->code = code;
    std::snprintf(st->tool, sizeof(st->tool), "%s", tool);
    std::snprintf(st->message, sizeof(st->message), "%s", message);
}

void read_level(WasapiStream* s) {
    g_n = 0;
    for (uint32_t k = 0; k < kInputControlSources; ++k) set_status(static_cast<int>(k), SRC_NOT_USED, "", "");
    IAudioEndpointVolume* vol = volume_of(s);
    if (vol == nullptr) {
        set_status(kSourceMixer, SRC_FAILED, "IAudioEndpointVolume",
                   "Windows gave no volume interface for this input's endpoint, so its level is neither shown nor set.");
        return;
    }
    InputControlRecord& r = g_rec;
    std::memset(&r, 0, sizeof(r));
    std::snprintf(r.name, sizeof(r.name), "Endpoint level");
    r.kind = KIND_UNKNOWN;
    r.place = PLACE_ENDPOINT;
    r.node = -1;
    r.in_path = 1;
    r.value_step = -1;
    std::snprintf(r.where, sizeof(r.where), "Windows' endpoint volume");
    float lo = 0.0f, hi = 0.0f, inc = 0.0f, db = 0.0f;
    HRESULT hr = vol->GetVolumeRange(&lo, &hi, &inc);
    if (SUCCEEDED(hr)) hr = vol->GetMasterVolumeLevel(&db);
    if (FAILED(hr)) {
        char msg[448];
        std::snprintf(msg, sizeof(msg),
                      "Windows did not give this input's level (error 0x%08lx), so it is neither shown nor set.",
                      static_cast<unsigned long>(hr));
        set_status(kSourceMixer, SRC_FAILED, "IAudioEndpointVolume", msg);
        return;
    }
    DWORD support = 0;
    if (SUCCEEDED(vol->QueryHardwareSupport(&support)) && !(support & ENDPOINT_HARDWARE_SUPPORT_VOLUME)) {
        r.kind = KIND_DIGITAL;
        r.in_path = s->share == SHARE_SHARED;  // WASAPI exclusive bypasses the system software volume.
        std::snprintf(r.where, sizeof(r.where), "Windows software endpoint volume");
    }
    r.db_known = 1;
    r.writable = r.kind != KIND_DIGITAL;
    r.min_db = lo;
    r.max_db = hi;
    r.value_db = db;
    if (inc > 0.0f) {
        const double positions = std::floor((hi - lo) / inc + 0.5) + 1.0;
        if (positions >= 2.0 && positions <= kMaxControlSteps) {
            r.step_count = static_cast<int32_t>(positions);
            int best = 0;
            for (int i = 0; i < r.step_count; ++i) {
                r.step_db[i] = lo + i * static_cast<double>(inc);
                if (std::fabs(r.step_db[i] - db) < std::fabs(r.step_db[best] - db)) best = i;
            }
            r.value_step = best;
        }
    }
    set_status(kSourceMixer, SRC_OK, "IAudioEndpointVolume", "");
    g_n = 1;
}

double nearest_level(double target) {
    target = std::fmax(g_rec.min_db, std::fmin(g_rec.max_db, target));
    if (g_rec.step_count == 0) return target;
    int best = 0;
    for (int i = 1; i < g_rec.step_count; ++i)
        if (std::fabs(g_rec.step_db[i] - target) < std::fabs(g_rec.step_db[best] - target)) best = i;
    return g_rec.step_db[best];
}

void publish(void* base, uint32_t channel_map, const char* microphone) {
    InputControlsHeader* h = static_cast<InputControlsHeader*>(base);
    seq_write_begin(&h->seq);
    h->count = static_cast<uint32_t>(g_n);
    h->route_count = 0;
    h->mode = g_mode;
    h->channel_map = channel_map;
    h->base_volume = std::numeric_limits<double>::quiet_NaN();
    h->route_volume = std::numeric_limits<double>::quiet_NaN();
    std::memcpy(input_statuses(base), g_status, sizeof(g_status));
    std::snprintf(input_card_text(base), 64, "%s", "");
    std::snprintf(input_microphone_text(base), 96, "%s", microphone);
    if (g_n > 0) std::memcpy(input_control_records(base), &g_rec, sizeof(g_rec));
    h->updates += 1;
    seq_write_end(&h->seq);
}

}  // namespace

void input_controls_update(void* base, AudioStream* in, uint32_t channel_map, bool, bool zero_digital) {
    if (base == nullptr) return;
    if (in == nullptr || in->device == nullptr) {
        g_mode = CTL_MODE_NONE;
        g_n = 0;
        for (uint32_t k = 0; k < kInputControlSources; ++k) set_status(static_cast<int>(k), SRC_NOT_USED, "", "");
    } else {
        g_mode = CTL_MODE_ENDPOINT;
        read_level(in);
        if (g_n > 0 && g_rec.kind == KIND_DIGITAL && g_rec.in_path) {
            const double target = nearest_level(0.0);
            if (zero_digital && std::fabs(g_rec.value_db - target) > 0.025) {
                IAudioEndpointVolume* vol = volume_of(in);
                if (vol != nullptr && SUCCEEDED(vol->SetMasterVolumeLevel(static_cast<float>(target), nullptr)))
                    read_level(in);
            }
            g_rec.set_by_engine = g_n > 0 && std::fabs(g_rec.value_db - target) <= 0.025;
            if (!g_rec.set_by_engine || std::fabs(target) > 0.025)
                set_status(kSourceMixer, SRC_NOT_APPLIED, "IAudioEndpointVolume",
                           "Windows' software input gain could not be confirmed at 0 dB. "
                           "Refresh the controls to retry, or use exclusive mode to bypass this gain.");
        }
    }
    publish(base, channel_map, g_mode == CTL_MODE_ENDPOINT ? in->name : "");
}

int input_control_set(void* base, AudioStream* in, uint32_t channel_map, int index, double db, double* readback,
                      char* reply, size_t n) {
    *readback = std::numeric_limits<double>::quiet_NaN();
    if (in == nullptr || in->device == nullptr) {
        std::snprintf(reply, n, "no input");
        return 1;
    }
    if (index != 0 || g_n == 0) {
        std::snprintf(reply, n, "no such control");
        return 2;
    }
    if (!g_rec.writable) {
        std::snprintf(reply, n, "not writable in this mode");
        return 3;
    }
    IAudioEndpointVolume* vol = volume_of(in);
    const double target = nearest_level(db);
    const HRESULT hr = vol != nullptr ? vol->SetMasterVolumeLevel(static_cast<float>(target), nullptr) : E_POINTER;
    if (FAILED(hr)) {
        char msg[448];
        std::snprintf(msg, sizeof(msg), "Windows refused to set this input's level to %+.1f dB (error 0x%08lx).",
                      target, static_cast<unsigned long>(hr));
        set_status(kSourceMixer, SRC_NOT_APPLIED, "IAudioEndpointVolume", msg);
        publish(base, channel_map, in->name);
        std::snprintf(reply, n, "not set; see the status");
        return 4;
    }
    input_controls_update(base, in, channel_map, false, false);
    if (g_n > 0) *readback = g_rec.value_db;
    if (!std::isfinite(*readback) || std::fabs(*readback - target) > 0.1) {
        set_status(kSourceMixer, SRC_NOT_APPLIED, "IAudioEndpointVolume",
                   "Windows did not read back the requested endpoint level. Refresh to check the value.");
        publish(base, channel_map, in->name);
        std::snprintf(reply, n, "not set; see the status");
        return 4;
    }
    std::snprintf(reply, n, "control set");
    return 0;
}

int input_route_set(void*, AudioStream* in, uint32_t, const char*, char* reply, size_t n) {
    std::snprintf(reply, n, in == nullptr ? "no input" : "not PipeWire's input");
    return in == nullptr ? 1 : 3;
}

void input_controls_close() {}
