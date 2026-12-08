#include "sample.h"

#include <cmath>
#include <cstring>

uint32_t format_bytes(SampleFormat f) {
    switch (f) {
    case FMT_I16: return 2;
    case FMT_I24: return 3;
    case FMT_I24_IN_32:
    case FMT_I32:
    case FMT_F32: return 4;
    default: return 0;
    }
}

const char* format_name(SampleFormat f) {
    switch (f) {
    case FMT_I16: return "int16";
    case FMT_I24: return "int24";
    case FMT_I24_IN_32: return "int24-in-32";
    case FMT_I32: return "int32";
    case FMT_F32: return "float32";
    default: return "unknown";
    }
}

void convert_to_samples(SampleFormat f, const void* src, sample_t* dst, uint64_t n) {
    switch (f) {
    case FMT_I16: {
        const int16_t* s = static_cast<const int16_t*>(src);
        for (uint64_t i = 0; i < n; ++i) dst[i] = static_cast<float>(s[i]) * (1.0f / 32768.0f);
        break;
    }
    case FMT_I24: {
        // Little-endian 3-byte codes: place them in the top of a 32-bit word, then shift back with sign extension.
        const uint8_t* s = static_cast<const uint8_t*>(src);
        for (uint64_t i = 0; i < n; ++i) {
            uint32_t u = (uint32_t{s[3 * i]} << 8) | (uint32_t{s[3 * i + 1]} << 16) | (uint32_t{s[3 * i + 2]} << 24);
            int32_t v = static_cast<int32_t>(u) >> 8;
            dst[i] = static_cast<float>(v) * (1.0f / 8388608.0f);
        }
        break;
    }
    case FMT_I24_IN_32:
    case FMT_I32: {
        // A 24-bit code in the top of the word has zero low bits, so the conversion to float and the scaling by
        // 2^-31 are exact; a full 32-bit code is rounded to the 24-bit significand of a float.
        const int32_t* s = static_cast<const int32_t*>(src);
        for (uint64_t i = 0; i < n; ++i) dst[i] = static_cast<float>(s[i]) * (1.0f / 2147483648.0f);
        break;
    }
    case FMT_F32: std::memcpy(dst, src, static_cast<size_t>(n) * sizeof(float)); break;
    default: std::memset(dst, 0, static_cast<size_t>(n) * sizeof(sample_t)); break;
    }
}

static int32_t to_code(sample_t x, double scale, int32_t lo, int32_t hi) {
    double v = std::nearbyint(static_cast<double>(x) * scale);
    if (v < lo) return lo;
    if (v > hi) return hi;
    return static_cast<int32_t>(v);
}

void convert_from_samples(SampleFormat f, const sample_t* src, void* dst, uint64_t n) {
    switch (f) {
    case FMT_I16: {
        int16_t* d = static_cast<int16_t*>(dst);
        for (uint64_t i = 0; i < n; ++i) d[i] = static_cast<int16_t>(to_code(src[i], 32768.0, -32768, 32767));
        break;
    }
    case FMT_I24: {
        uint8_t* d = static_cast<uint8_t*>(dst);
        for (uint64_t i = 0; i < n; ++i) {
            uint32_t u = static_cast<uint32_t>(to_code(src[i], 8388608.0, -8388608, 8388607));
            d[3 * i] = static_cast<uint8_t>(u);
            d[3 * i + 1] = static_cast<uint8_t>(u >> 8);
            d[3 * i + 2] = static_cast<uint8_t>(u >> 16);
        }
        break;
    }
    case FMT_I24_IN_32: {
        int32_t* d = static_cast<int32_t*>(dst);
        for (uint64_t i = 0; i < n; ++i) {
            uint32_t u = static_cast<uint32_t>(to_code(src[i], 8388608.0, -8388608, 8388607));
            d[i] = static_cast<int32_t>(u << 8);  // the 24 valid bits in the top of the word
        }
        break;
    }
    case FMT_I32: {
        int32_t* d = static_cast<int32_t*>(dst);
        for (uint64_t i = 0; i < n; ++i) {
            double v = std::nearbyint(static_cast<double>(src[i]) * 2147483648.0);
            d[i] = v >= 2147483647.0 ? 2147483647 : (v <= -2147483648.0 ? INT32_MIN : static_cast<int32_t>(v));
        }
        break;
    }
    case FMT_F32: std::memcpy(dst, src, static_cast<size_t>(n) * sizeof(float)); break;
    default: break;
    }
}
