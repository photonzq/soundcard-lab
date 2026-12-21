// The engine's list of audio endpoints (device_list.h), filled from the platform's audio layer (audio.h): WASAPI on
// Windows, ALSA on Linux.
#include "device_list.h"

#include <cstdio>
#include <cwchar>
#include <vector>

#include "audio.h"
#include "platform.h"
#include "shm_layout.h"

static void utf8_of(const wchar_t* w, char* out, size_t n) {
    plat_wide_to_utf8(w, out, n);
}

static void mark(DeviceRecord* recs, uint32_t count, const char* cap, const char* ren) {
    for (uint32_t i = 0; i < count; ++i) {
        const char* use = recs[i].direction == DIR_CAPTURE ? cap : ren;
        recs[i].in_use = (use[0] != 0 && std::strcmp(recs[i].id, use) == 0) ? 1u : 0u;
    }
}

int device_list_refresh(void* base, const wchar_t* capture_in_use, const wchar_t* render_in_use, char* err,
                        size_t errlen, const DeviceRecord* extra, uint32_t n_extra) {
    std::vector<DeviceInfo> devs(kMaxListedDevices);
    std::vector<DeviceRecord> out;
    for (int pass = 0; pass < 2; ++pass) {
        const bool capture = pass == 0;
        const int room = static_cast<int>(kMaxListedDevices - out.size());
        const int n = audio_list(capture, devs.data(), room, err, errlen);
        if (n < 0) return -1;
        for (int i = 0; i < n; ++i) {
            const DeviceInfo& d = devs[i];
            DeviceRecord r;
            std::memset(&r, 0, sizeof(r));
            r.direction = capture ? DIR_CAPTURE : DIR_RENDER;
            r.is_default = d.is_default ? 1u : 0u;
            r.mix_rate = d.mix_rate;
            r.mix_channels = d.mix_channels;
            r.mix_format = static_cast<uint32_t>(d.mix_format);
            FormatSupport fs[64];
            const uint32_t max_ch = d.mix_channels > 2 ? d.mix_channels : 2;
            const int nf = audio_exclusive_formats(capture, d.id, max_ch, fs, 64);
            r.exclusive_formats = nf > 0 ? static_cast<uint32_t>(nf) : 0u;
            for (int k = 0; k < nf && k < 64; ++k)  // the rates among them, one bit each (kDeviceRates)
                for (uint32_t b = 0; b < 8; ++b)
                    if (fs[k].rate == kDeviceRates[b]) r.exclusive_rates |= 1u << b;
            utf8_of(d.id, r.id, sizeof(r.id));
            std::snprintf(r.name, sizeof(r.name), "%s", d.name);
            // Refresh cannot open a hardware PCM already in exclusive use. Keep its last
            // successful probe only for the same active endpoint and direction.
            if (nf < 0) {
                const auto* header = static_cast<DeviceListHeader*>(base);
                const auto* old = device_list_records(base);
                for (uint32_t j = 0; j < header->count; ++j) {
                    if (!old[j].in_use || old[j].direction != r.direction || std::strcmp(old[j].id, r.id)) continue;
                    r.exclusive_formats = old[j].exclusive_formats;
                    r.exclusive_rates = old[j].exclusive_rates;
                    break;
                }
            }
            out.push_back(r);
        }
    }
    for (uint32_t i = 0; i < n_extra && out.size() < kMaxListedDevices; ++i) out.push_back(extra[i]);
    char cap[256], ren[256];
    utf8_of(capture_in_use, cap, sizeof(cap));
    utf8_of(render_in_use, ren, sizeof(ren));
    mark(out.data(), static_cast<uint32_t>(out.size()), cap, ren);
    DeviceListHeader* h = static_cast<DeviceListHeader*>(base);
    seq_write_begin(&h->seq);
    if (!out.empty()) std::memcpy(device_list_records(base), out.data(), out.size() * sizeof(DeviceRecord));
    h->count = static_cast<uint32_t>(out.size());
    h->refreshes++;
    seq_write_end(&h->seq);
    return static_cast<int>(out.size());
}

void device_list_set_extra(void* base, const DeviceRecord* extra, uint32_t n_extra, const wchar_t* capture_in_use,
                           const wchar_t* render_in_use) {
    char cap[256], ren[256];
    utf8_of(capture_in_use, cap, sizeof(cap));
    utf8_of(render_in_use, ren, sizeof(ren));
    DeviceListHeader* h = static_cast<DeviceListHeader*>(base);
    DeviceRecord* recs = device_list_records(base);
    uint32_t n = 0;  // the system's endpoints come first (device_list_refresh) and stay
    while (n < h->count && recs[n].backend == DEVICE_BACKEND_SYSTEM) ++n;
    seq_write_begin(&h->seq);
    for (uint32_t i = 0; i < n_extra && n < kMaxListedDevices; ++i) recs[n++] = extra[i];
    h->count = n;
    mark(recs, n, cap, ren);
    seq_write_end(&h->seq);
}

void device_list_mark(void* base, const wchar_t* capture_in_use, const wchar_t* render_in_use) {
    char cap[256], ren[256];
    utf8_of(capture_in_use, cap, sizeof(cap));
    utf8_of(render_in_use, ren, sizeof(ren));
    DeviceListHeader* h = static_cast<DeviceListHeader*>(base);
    seq_write_begin(&h->seq);
    mark(device_list_records(base), h->count, cap, ren);
    seq_write_end(&h->seq);
}
