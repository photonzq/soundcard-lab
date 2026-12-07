// WASAPI endpoint enumeration: names, identifiers, the shared-mode mix format, device periods [W4], and the formats
// a device accepts in exclusive mode [W5] (framework plan, step 2). The caller initialises COM (multithreaded).
#pragma once

#include <cstddef>
#include <cstdint>

#include "sample.h"

struct DeviceInfo {
    wchar_t id[256];  // endpoint identifier, as IMMDevice::GetId returns it
    char name[128];   // friendly name, UTF-8
    bool is_default;  // default endpoint for the console role
    uint32_t mix_rate;
    uint32_t mix_channels;
    SampleFormat mix_format;
    uint32_t mix_valid_bits;
    uint64_t default_period_100ns;
    uint64_t min_period_100ns;
};

// Active endpoints of one direction (capture = true for inputs). Returns the number found (at most max), or -1.
int wasapi_list(bool capture, DeviceInfo* out, int max, char* err, size_t errlen);

struct FormatSupport {
    uint32_t rate;
    uint32_t channels;
    SampleFormat format;
};

// Exclusive-mode formats among the common rates (44.1 to 384 kHz), the formats of sample.h and channel counts from 1
// to max_channels that IsFormatSupported accepts. Returns the number found (at most max), or -1.
int wasapi_exclusive_formats(const wchar_t* id, uint32_t max_channels, FormatSupport* out, int max);

// Fill a WAVEFORMATEXTENSIBLE (passed as void*, at least 40 bytes) for the format; false for FMT_UNKNOWN.
bool wasapi_make_format(void* wfx, uint32_t rate, uint32_t channels, SampleFormat f);

// Read a WAVEFORMATEX or WAVEFORMATEXTENSIBLE (as void*) back into rate, channels, format and valid bits.
bool wasapi_parse_format(const void* wfx, uint32_t* rate, uint32_t* channels, SampleFormat* f, uint32_t* valid_bits);
