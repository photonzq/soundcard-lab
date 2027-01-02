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
// Version 2 (framework_plan.md, Section 110.19): each record also gives its backend and, for an ASIO driver, its
// buffer sizes; version 1's fields keep their places.
constexpr uint32_t kDeviceListVersion = 2;
constexpr uint32_t kMaxListedDevices = 32;
// The rates of DeviceRecord::exclusive_rates, bit k for kDeviceRates[k] (interfaces.md, Section 17.6).
constexpr uint32_t kDeviceRates[8] = {44100, 48000, 88200, 96000, 176400, 192000, 352800, 384000};

// DeviceRecord::backend: the system's audio interface (WASAPI on Windows, ALSA on Linux), or an ASIO driver, whose
// record serves both directions' lists under one identifier, "asio:" followed by the driver's name in the registry.
enum DeviceBackend : uint32_t { DEVICE_BACKEND_SYSTEM = 0, DEVICE_BACKEND_ASIO = 1 };

struct DeviceRecord {
    uint32_t direction;          // DIR_CAPTURE or DIR_RENDER (shm_layout.h)
    uint32_t is_default;         // the default endpoint of its direction for the console role
    uint32_t mix_rate;           // the shared-mode mix format; an ASIO driver's rate when it was described
    uint32_t mix_channels;       // an ASIO driver's inputs (capture record) or outputs (render record)
    uint32_t mix_format;         // SampleFormat (sample.h)
    uint32_t exclusive_formats;  // formats the endpoint accepts in exclusive mode among those tried (0: none)
    uint32_t in_use;             // the engine's input or output uses this endpoint
    uint32_t exclusive_rates;    // bit k: kDeviceRates[k] accepted in exclusive mode with some format (0: none known);
                                 // an ASIO driver's: the rates it accepts (ASIOCanSampleRate)
    char id[256];                // the endpoint's identifier, UTF-8, zero-terminated
    char name[128];              // its friendly name, UTF-8, zero-terminated; an ASIO driver's name in the registry
    // version 2
    uint32_t backend;             // DeviceBackend
    int32_t asio_min_size;        // an ASIO driver's buffer sizes in frames, as ASIOGetBufferSize gives them; 0: not
    int32_t asio_max_size;        // known (a driver not described, or not ASIO)
    int32_t asio_preferred_size;
    int32_t asio_granularity;     // -1: every power of two from the smallest to the largest; 0: one size; above 0: steps
    // What the rating of interfaces reads (framework_plan.md, Section 185), in the three words that were reserved here:
    // readers that do not know them read no field there, and the layout's version stays 2.
    uint32_t format_bits;   // bit f: SampleFormat f (sample.h) accepted in exclusive mode among those tried (0: none
                            // known); an ASIO driver's int32 or float32, from its channels' sample types
    uint32_t max_channels;  // the most channels accepted in exclusive mode among those tried (0: none known); an ASIO
                            // driver's inputs or outputs
    uint32_t interface_id;  // the records with one number (from 1) are one interface, served by one clock: a Windows
                            // container, a Linux card, an ASIO driver (0: none known)
};
static_assert(sizeof(DeviceRecord) == 448, "DeviceRecord layout");

struct DeviceListHeader {
    char magic[8];
    uint32_t layout_version;
    uint32_t capacity;          // records the mapping holds
    std::atomic<uint64_t> seq;  // sequence count over everything after it
    uint32_t count;             // records in use
    // How the engine chose its devices at start (framework_plan.md, Section 185), in the words that were reserved and
    // padding here: 1 when the rating of interfaces chose them (nothing named a device, an ASIO driver or a shared
    // mode), 0 otherwise; the interface_id it opened and the rate it asked (0: none).
    uint32_t start_choice;
    uint64_t refreshes;         // lists written so far
    uint32_t start_interface;
    uint32_t start_rate;
    uint8_t pad[16];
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
// The records in `extra` (n_extra of them; the ASIO drivers, which the engine lists through its ASIO control thread)
// follow the system's endpoints, as far as the list has room.
int device_list_refresh(void* base, const wchar_t* capture_in_use, const wchar_t* render_in_use, char* err,
                        size_t errlen, const DeviceRecord* extra = nullptr, uint32_t n_extra = 0);
void device_list_mark(void* base, const wchar_t* capture_in_use, const wchar_t* render_in_use);
// Replace the records after the system's endpoints (the ASIO drivers) with `extra`, under the sequence count, and mark
// the endpoints in use. The system's endpoints are not listed again, so it takes no time: the engine calls it after
// moving onto a driver or off it, since a driver's description (its rate, its preferred size) can change while it is
// used (framework_plan.md, Section 110.20).
void device_list_set_extra(void* base, const DeviceRecord* extra, uint32_t n_extra, const wchar_t* capture_in_use,
                           const wchar_t* render_in_use);
// The header's start_choice, start_interface and start_rate, under the sequence count (framework_plan.md, Section 185).
void device_list_set_start(void* base, uint32_t choice, uint32_t interface_id, uint32_t rate);
