// Sample type of the ring and the recording, and the device formats the capture converts from.
//
// The plan leaves the ring's sample format open between 32-bit float and 32-bit integer (framework plan, Table 7).
// The code uses the type sample_t everywhere, so the choice is this typedef and the conversion in sample.cpp. It is
// float for now: shared mode delivers 32-bit floats, and integer codes of up to 24 bits convert to float exactly.
#pragma once

#include <cstdint>

typedef float sample_t;

// The input's channel mapping: In 1 and In 2 taken from the stream's channels (plan Section 37.9, decision 10).
enum ChannelMap : uint32_t {
    CHMAP_LR = 0,  // In 1 left, In 2 right, as the device gives them
    CHMAP_LL = 1,  // left on both
    CHMAP_RR = 2,  // right on both
    CHMAP_RL = 3,  // swapped
    CHMAP_COUNT = 4,
};

inline constexpr const char* kChannelMapNames[CHMAP_COUNT] = {"LR", "LL", "RR", "RL"};

// Formats a device can deliver. FMT_I24_IN_32 is 24 valid bits in a 32-bit word, in its most significant bits.
enum SampleFormat : uint32_t {
    FMT_UNKNOWN = 0,
    FMT_I16 = 1,
    FMT_I24 = 2,  // packed, 3 bytes per sample
    FMT_I24_IN_32 = 3,
    FMT_I32 = 4,
    FMT_F32 = 5,
};

// Bytes per sample in the device format (0 for FMT_UNKNOWN).
uint32_t format_bytes(SampleFormat f);

// Short name for printing, for example "int24-in-32".
const char* format_name(SampleFormat f);

// Convert n samples (frames times channels) from the device format to sample_t, scaled so that full scale is +-1.
void convert_to_samples(SampleFormat f, const void* src, sample_t* dst, uint64_t n);

// Convert n samples from sample_t to the device format, rounding to the nearest code and holding values beyond full
// scale at the largest code (the output's level limit keeps them within it before this).
void convert_from_samples(SampleFormat f, const sample_t* src, void* dst, uint64_t n);
