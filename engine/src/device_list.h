// The engine's list of audio endpoints, in a mapping of its own for clients (notes/framework/interfaces.md, Section
// 17.6): one record per active capture and render endpoint, behind a sequence count (seqlock.h), so that a page can
// offer the devices and ask the engine to reopen its input or output on another one. The mapping's name is in the
// state record (StateFields::devices_mapping).
#pragma once

#include <atomic>
#include <cstddef>
#include <cstdint>
#include <cstring>

#include "seqlock.h"

constexpr char kDeviceListMagic[8] = {'S', 'C', 'M', 'D', 'E', 'V', '0', '1'};
constexpr uint32_t kDeviceListVersion = 1;
constexpr uint32_t kMaxListedDevices = 32;
// The rates of DeviceRecord::exclusive_rates, bit k for kDeviceRates[k] (interfaces.md, Section 17.6).
constexpr uint32_t kDeviceRates[8] = {44100, 48000, 88200, 96000, 176400, 192000, 352800, 384000};

struct DeviceRecord {
    uint32_t direction;          // DIR_CAPTURE or DIR_RENDER (shm_layout.h)
    uint32_t is_default;         // the default endpoint of its direction for the console role
    uint32_t mix_rate;           // the shared-mode mix format
    uint32_t mix_channels;
    uint32_t mix_format;         // SampleFormat (sample.h)
    uint32_t exclusive_formats;  // formats the endpoint accepts in exclusive mode among those tried (0: none)
    uint32_t in_use;             // the engine's input or output uses this endpoint
    uint32_t exclusive_rates;    // bit k: kDeviceRates[k] accepted in exclusive mode with some format (0: none known)
    char id[256];                // the endpoint's identifier, UTF-8, zero-terminated
    char name[128];              // its friendly name, UTF-8, zero-terminated
};
static_assert(sizeof(DeviceRecord) == 416, "DeviceRecord layout");

struct DeviceListHeader {
    char magic[8];
    uint32_t layout_version;
    uint32_t capacity;          // records the mapping holds
    std::atomic<uint64_t> seq;  // sequence count over everything after it
    uint32_t count;             // records in use
    uint32_t reserved;
    uint64_t refreshes;         // lists written so far
    uint8_t pad[24];
};
static_assert(sizeof(DeviceListHeader) == 64, "DeviceListHeader layout");

inline uint64_t device_list_bytes() {
    return sizeof(DeviceListHeader) + static_cast<uint64_t>(kMaxListedDevices) * sizeof(DeviceRecord);
}

inline DeviceRecord* device_list_records(void* base) {
    return reinterpret_cast<DeviceRecord*>(static_cast<char*>(base) + sizeof(DeviceListHeader));
}

// Write the header of an empty list into a new, zero-filled mapping of device_list_bytes().
inline void device_list_init(void* base) {
    DeviceListHeader* h = static_cast<DeviceListHeader*>(base);
    h->layout_version = kDeviceListVersion;
    h->capacity = kMaxListedDevices;
    std::memcpy(h->magic, kDeviceListMagic, sizeof(h->magic));
}

// device_list.cpp, through the platform's audio layer (audio.h). List the active endpoints of both directions into the mapping, marking those whose
// identifiers are capture_in_use and render_in_use (null or empty: none). Returns the number listed, or -1 (the list is
// then unchanged). Lists every endpoint's exclusive-mode formats, so it takes a moment; call it at start-up and on
// request, and device_list_mark when only the endpoints in use change.
int device_list_refresh(void* base, const wchar_t* capture_in_use, const wchar_t* render_in_use, char* err,
                        size_t errlen);
void device_list_mark(void* base, const wchar_t* capture_in_use, const wchar_t* render_in_use);
