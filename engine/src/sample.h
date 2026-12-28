// Sample type of the ring and the recording, and the device formats the capture converts from.
//
// The plan leaves the ring's sample format open between 32-bit float and 32-bit integer (framework plan, Table 7).
// The code uses the type sample_t everywhere, so the choice is this typedef and the conversion in sample.cpp. It is
// float for now: shared mode delivers 32-bit floats, and integer codes of up to 24 bits convert to float exactly.
//
// Why 24 bits convert exactly: an IEEE 754 single-precision float has a significand of p = 24 bits, the hidden bit
// included, and a double one of p = 53 (D. Goldberg, "What every computer scientist should know about floating-point
// arithmetic", ACM Computing Surveys 23(1), 5-48, 1991, https://doi.org/10.1145/103162.103163; Table D-1, "IEEE 754
// Format Parameters", in section "The IEEE Standard", subsection "Precision", of the edited reprint in Oracle's
// Numerical Computation Guide, https://docs.oracle.com/cd/E19957-01/806-3568/ncg_goldberg.html). Every integer of
// magnitude up to 2^24 therefore has an exact float, and so has such an integer times a power of two inside the
// exponent range, which is all that the scaling to +-1 does (a multiplication by 2^-15, 2^-23 or 2^-31). A full
// 32-bit code has up to 31 significant bits and is rounded to 24 of them, a relative error of at most half a unit in
// the last place, 2^-24 = 6.0e-8 of the value (-144 dB).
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
// That is the layout Windows prescribes whenever the valid bits are fewer than the container's: "the valid bits (the
// actual PCM data) are left-aligned within the container" and the unused least-significant bits are set to zero
// (Microsoft, WAVEFORMATEXTENSIBLE structure (ksmedia.h), Windows drivers documentation, Remarks, second paragraph,
// https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ksmedia/ns-ksmedia-waveformatextensible). Every
// integer format is two's complement and little-endian, the byte order of the x86-64 and arm64 processors the engine
// is built for. Full scale +-1 of sample_t corresponds to the code 2^(N-1) of an N-bit word, so the most negative
// code reads exactly -1 and the most positive one 1 - 2^-(N-1) (sample.cpp, convert_to_samples).
enum SampleFormat : uint32_t {
    FMT_UNKNOWN = 0,
    FMT_I16 = 1,
    FMT_I24 = 2,  // packed, 3 bytes per sample
    FMT_I24_IN_32 = 3,
    FMT_I32 = 4,
    FMT_F32 = 5,
};

// Whether a sample of a stream whose device delivers `format` stands at full scale, the test of a clipped sample in
// a measured window (the FRA's clip test and the automatic level's share of clipped samples, fra_run.cpp and
// auto_level.h, and the gateway's sweep through auto_level.h). For int16 the two rail codes themselves:
// +32767 / 32768 = 1 - 2^-15 = 0.99996948 and -32768 / 32768 = -1 exactly (convert_to_samples' scaling by 2^-15), so
// that a sample at the positive rail counts; a single threshold of 0.99999 lies above that rail and missed it, so that
// clipping on the positive rail of a 16-bit input went unseen and a symmetric clip was counted at half its share. For
// every other format |x| >= 0.99999, -8.7e-5 dBFS: it catches the 24-bit rails (1 - 2^-23 = 0.99999988 and -1), the
// 32-bit maximum, which reads exactly 1.0f after rounding (sample.cpp), and float samples at or beyond full scale; the
// value 0.99999 is a design choice (framework_plan.md, Section 37.9; interfaces.md, Sections 13.10 and 28.4). The
// test is written as "not strictly inside", so that a NaN counts as clipped. ingest.cpp's clip counter uses the same
// rails in its own loop, where a NaN is not counted.
inline bool sample_at_full_scale(float x, uint32_t format) {
    if (format == FMT_I16) return !(x < 32767.0f / 32768.0f && x > -1.0f);
    return !(x < 0.99999f && x > -0.99999f);
}

// Bytes per sample in the device format (0 for FMT_UNKNOWN).
uint32_t format_bytes(SampleFormat f);

// Short name for printing, for example "int24-in-32".
const char* format_name(SampleFormat f);

// Convert n samples (frames times channels) from the device format to sample_t, scaled so that full scale is +-1.
// The scale is 2^-(N-1) for an N-bit code (2^-15, 2^-23, 2^-31), the convention libsndfile uses when it normalises
// integer PCM to float on reading (libsndfile 1.2.2, src/pcm.c, pcm_read_les2f, line 1061, normfact = 1 / 0x8000 for
// 16-bit codes, and pcm_read_let2f, line 1113, 1 / 0x80000000 for 24-bit codes held in the top of an int; LGPL-2.1
// or later; https://github.com/libsndfile/libsndfile/blob/1.2.2/src/pcm.c).
void convert_to_samples(SampleFormat f, const void* src, sample_t* dst, uint64_t n);

// Convert n samples from sample_t to the device format, rounding to the nearest code and holding values beyond full
// scale at the largest code (the output's level limit keeps them within it before this).
// The scale is the inverse of convert_to_samples' (2^(N-1)), so a code of up to 24 significant bits read and written
// again comes back unchanged (a full 32-bit code was already rounded to 24 bits on reading), and +1.0, one step
// beyond the largest positive code 2^(N-1) - 1, is held at that code.
void convert_from_samples(SampleFormat f, const sample_t* src, void* dst, uint64_t n);
