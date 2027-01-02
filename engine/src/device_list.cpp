// The engine's list of audio endpoints (device_list.h), filled from the platform's audio layer (audio.h): WASAPI on
// Windows, ALSA on Linux.
#include "device_list.h"

#include <cstdio>
#include <cstring>
#include <cwchar>
#include <string>
#include <vector>

#include "audio.h"
#include "platform.h"
#include "shm_layout.h"

static void utf8_of(const wchar_t* w, char* out, size_t n) {
    plat_wide_to_utf8(w, out, n);
}

// The answers a probe may give for one endpoint: every channel count tried times the eight rates times the formats
// tried, so that the largest channel count is among them (framework_plan.md, Section 185; Windows tries up to the mix
// format's channels and five formats, Linux four formats).
constexpr int kProbeAnswers = 2048;

// The interfaces' numbers (DeviceRecord::interface_id): the records whose keys are equal get one number, from 1, in
// the order of the list; an empty key makes a record an interface of its own.
static void number_interfaces(DeviceRecord* recs, const std::vector<std::string>& keys, uint32_t first_id) {
    std::vector<std::string> seen;
    for (size_t i = 0; i < keys.size(); ++i) {
        const std::string key = keys[i].empty() ? "record:" + std::to_string(i) : keys[i];
        size_t k = 0;
        while (k < seen.size() && seen[k] != key) ++k;
        if (k == seen.size()) seen.push_back(key);
        recs[i].interface_id = first_id + static_cast<uint32_t>(k);
    }
}

// An ASIO driver's records (the extra ones): the driver's name is its interface, its sample type its format and its
// inputs or outputs its channels (framework_plan.md, Section 185).
static void describe_extra(DeviceRecord* recs, uint32_t n, uint32_t first_id) {
    std::vector<std::string> keys;
    for (uint32_t i = 0; i < n; ++i) {
        keys.emplace_back(recs[i].id);
        if (recs[i].mix_format != FMT_UNKNOWN && recs[i].mix_format < 32)
            recs[i].format_bits = 1u << recs[i].mix_format;
        recs[i].max_channels = recs[i].mix_channels;
    }
    number_interfaces(recs, keys, first_id);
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
    std::vector<std::string> keys;  // each system record's interface key (DeviceInfo::group)
    std::vector<FormatSupport> fs(kProbeAnswers);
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
            const uint32_t max_ch = d.mix_channels > 2 ? d.mix_channels : 2;
            const int nf = audio_exclusive_formats(capture, d.id, max_ch, fs.data(), kProbeAnswers);
            r.exclusive_formats = nf > 0 ? static_cast<uint32_t>(nf) : 0u;
            for (int k = 0; k < nf && k < kProbeAnswers; ++k) {  // the rates among them, one bit each (kDeviceRates)
                for (uint32_t b = 0; b < 8; ++b)
                    if (fs[k].rate == kDeviceRates[b]) r.exclusive_rates |= 1u << b;
                // and the formats and the most channels (framework_plan.md, Section 185), kept rather than counted
                if (fs[k].format != FMT_UNKNOWN && fs[k].format < 32) r.format_bits |= 1u << fs[k].format;
                if (fs[k].channels > r.max_channels) r.max_channels = fs[k].channels;
            }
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
                    r.format_bits = old[j].format_bits;
                    r.max_channels = old[j].max_channels;
                    break;
                }
            }
            out.push_back(r);
            keys.emplace_back(d.group);
        }
    }
    if (!out.empty()) number_interfaces(out.data(), keys, 1);
    const uint32_t n_system = static_cast<uint32_t>(out.size());
    for (uint32_t i = 0; i < n_extra && out.size() < kMaxListedDevices; ++i) out.push_back(extra[i]);
    if (out.size() > n_system)
        describe_extra(out.data() + n_system, static_cast<uint32_t>(out.size()) - n_system,
                       static_cast<uint32_t>(keys.size()) + 1);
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
    uint32_t next_id = 1;  // the drivers' interfaces are numbered after the system's
    for (uint32_t i = 0; i < n; ++i)
        if (recs[i].interface_id >= next_id) next_id = recs[i].interface_id + 1;
    seq_write_begin(&h->seq);
    const uint32_t n_system = n;
    for (uint32_t i = 0; i < n_extra && n < kMaxListedDevices; ++i) recs[n++] = extra[i];
    if (n > n_system) describe_extra(recs + n_system, n - n_system, next_id);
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

void device_list_set_start(void* base, uint32_t choice, uint32_t interface_id, uint32_t rate) {
    DeviceListHeader* h = static_cast<DeviceListHeader*>(base);
    seq_write_begin(&h->seq);
    h->start_choice = choice;
    h->start_interface = interface_id;
    h->start_rate = rate;
    seq_write_end(&h->seq);
}
