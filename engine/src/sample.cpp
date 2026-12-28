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

// Device codes to sample_t, full scale +-1 (sample.h). An N-bit two's-complement code c lies in
// [-2^(N-1), 2^(N-1) - 1], and c / 2^(N-1) lies in [-1, 1 - 2^-(N-1)]: the most negative code is exactly -1 and
// full scale +1 itself is never reached by a code. Dividing by 2^(N-1) rather than by 2^(N-1) - 1 keeps the scale a
// power of two, so that the multiplication is exact and zero stays zero.
void convert_to_samples(SampleFormat f, const void* src, sample_t* dst, uint64_t n) {
    switch (f) {
    case FMT_I16: {
        // 1 / 32768 = 2^-15. The same factor as libsndfile's les2f_array with normfact = 1 / 0x8000 (libsndfile 1.2.2,
        // src/pcm.c, lines 396-404 and 1061). A 16-bit code fits a float's 24-bit significand, so this is exact.
        const int16_t* s = static_cast<const int16_t*>(src);
        for (uint64_t i = 0; i < n; ++i) dst[i] = static_cast<float>(s[i]) * (1.0f / 32768.0f);
        break;
    }
    case FMT_I24: {
        // Little-endian 3-byte codes: place them in the top of a 32-bit word, then shift back with sign extension.
        // Byte 0 is the least significant, so the three bytes go to bits 8-15, 16-23 and 24-31, and the code's sign
        // bit (bit 7 of byte 2) lands in bit 31. Two rules of C++20, which the engine is built with
        // (engine/CMakeLists.txt, CMAKE_CXX_STANDARD 20), make the next line well defined and portable:
        //  - static_cast<int32_t>(u) of a u >= 2^31 gives "the unique value of the destination type that is congruent
        //    to the source integer modulo 2^N", that is the two's-complement reading of the bits ([conv.integral]
        //    paragraph 3, Section 7.3.8 of the C++20 working draft N4861,
        //    https://timsong-cpp.github.io/cppwp/n4861/conv.integral); before C++20 this was implementation-defined;
        //  - "The value of E1 >> E2 is E1/2^E2, rounded down" ([expr.shift] paragraph 3, Section 7.6.7 of N4861,
        //    https://timsong-cpp.github.io/cppwp/n4861/expr.shift), so a negative word shifted right by 8 is the
        //    24-bit code sign-extended, for example 0xFFFFFF00 (-256) >> 8 = -1.
        // libsndfile does the same placement in psf_get_le24 (libsndfile 1.2.2, src/sfendian.h, lines 266-271) but
        // keeps the code in the top of the int and scales it by 2^-31 instead (src/pcm.c, pcm_read_let2f, line 1113);
        // the two give the same float. 1 / 8388608 = 2^-23, and a 24-bit code times 2^-23 is exact in a float.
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
        // The rounding of an int32 that a float cannot hold is "an implementation-defined choice of either the next
        // lower or higher representable value" ([conv.fpint] paragraph 2, Section 7.3.10 of N4861,
        // https://timsong-cpp.github.io/cppwp/n4861/conv.fpint); with the IEEE arithmetic of x86-64 and arm64 it
        // rounds in the current rounding direction, which is to nearest unless a program changes it (ISO C11 draft
        // N1570, Annex F.8.3, "At program startup ... The rounding direction mode is rounding to nearest";
        // http://port70.net/~nsz/c/c11/n1570.html). One consequence: the largest code 2^31 - 1 rounds up to the float
        // 2^31, so a positive full-scale 32-bit sample reads exactly 1.0f, while the 24-bit-in-32 maximum reads
        // 1 - 2^-23. 1 / 2147483648 = 2^-31, the factor of libsndfile's pcm_read_lei2f (libsndfile 1.2.2,
        // src/pcm.c, lines 1157 and 1163, normfact = 1 / 0x80000000).
        const int32_t* s = static_cast<const int32_t*>(src);
        for (uint64_t i = 0; i < n; ++i) dst[i] = static_cast<float>(s[i]) * (1.0f / 2147483648.0f);
        break;
    }
    // 32-bit float samples already have full scale at +-1.0 and are copied bit for bit: no scaling, and values
    // beyond +-1 that a float stream can carry are kept, for the clip counters of ingest.cpp to see.
    case FMT_F32: std::memcpy(dst, src, static_cast<size_t>(n) * sizeof(float)); break;
    default: std::memset(dst, 0, static_cast<size_t>(n) * sizeof(sample_t)); break;
    }
}

// One sample to an integer code: x times 2^(N-1), rounded to the nearest integer and held within [lo, hi].
// std::nearbyint rounds "using the current rounding direction" (ISO C11 draft N1570, Section 7.12.9.3, which the C++
// <cmath> function follows), and the rounding direction is to nearest at program startup (N1570, Annex F.8.3), so
// the code is the nearest one; the float is widened to double first, exactly, and the product with a power of two
// is exact in double too. The comparisons are done in double before the cast, because casting a double that the
// integer type cannot hold is undefined behaviour ([conv.fpint] paragraph 1, Section 7.3.10 of the C++20 working
// draft N4861, https://timsong-cpp.github.io/cppwp/n4861/conv.fpint). A NaN fails both comparisons and would reach
// the cast, so it is taken first and gives the code 0, silence: a NaN can come from a computation upstream (a
// generator or filter fed a NaN), and the device must still get a defined code.
static int32_t to_code(sample_t x, double scale, int32_t lo, int32_t hi) {
    double v = std::nearbyint(static_cast<double>(x) * scale);
    if (v != v) return 0;  // NaN
    if (v < lo) return lo;
    if (v > hi) return hi;
    return static_cast<int32_t>(v);
}

// sample_t to device codes, the inverse scaling of convert_to_samples. The asymmetric range of two's complement makes
// +1.0 map to 2^(N-1), one above the largest code, so it is held at 2^(N-1) - 1, while -1.0 maps exactly to the
// most negative code. libsndfile's clipping writer scales the same way (libsndfile 1.2.2, src/pcm.c,
// f2les_clip_array, lines 1976-2001: the float times 2^31, held at 0x7FFF and 0x8000 for 16-bit words), but it
// rounds at 32 bits and then drops the low 16 bits, whereas to_code rounds to the nearest 16-bit code.
void convert_from_samples(SampleFormat f, const sample_t* src, void* dst, uint64_t n) {
    switch (f) {
    case FMT_I16: {
        int16_t* d = static_cast<int16_t*>(dst);
        for (uint64_t i = 0; i < n; ++i) d[i] = static_cast<int16_t>(to_code(src[i], 32768.0, -32768, 32767));
        break;
    }
    case FMT_I24: {
        // 8388608 = 2^23 and [-2^23, 2^23 - 1] the 24-bit range. The cast to uint32_t keeps the two's-complement bits
        // (modulo 2^32, [conv.integral] paragraph 3 of N4861), and the low three bytes are written least significant
        // first, the packed little-endian layout convert_to_samples reads.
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
            // the 24 valid bits in the top of the word, the low 8 bits zero, as the left-aligned container of
            // WAVEFORMATEXTENSIBLE asks (sample.h); the cast back to int32_t is modulo 2^32 ([conv.integral],
            // paragraph 3, of N4861)
            d[i] = static_cast<int32_t>(u << 8);  // the 24 valid bits in the top of the word
        }
        break;
    }
    case FMT_I32: {
        // 2147483648 = 2^31. The same rounding and holding as to_code, written out with the bounds 2^31 - 1 and
        // -2^31: a double holds every int32 exactly (p = 53, sample.h), so the comparisons are exact, and the cast is
        // reached only inside the range; a NaN, which fails both tests, gives the code 0, as in to_code.
        int32_t* d = static_cast<int32_t*>(dst);
        for (uint64_t i = 0; i < n; ++i) {
            double v = std::nearbyint(static_cast<double>(src[i]) * 2147483648.0);
            if (v != v) v = 0.0;  // NaN
            d[i] = v >= 2147483647.0 ? 2147483647 : (v <= -2147483648.0 ? INT32_MIN : static_cast<int32_t>(v));
        }
        break;
    }
    case FMT_F32: std::memcpy(dst, src, static_cast<size_t>(n) * sizeof(float)); break;
    default: break;
    }
}
