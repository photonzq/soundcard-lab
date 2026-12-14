// The persistence pictures' coding (performance_review.md, "The FFT engines and zlib on the Linux computer"): the
// gateway's zero-run coder (gateway/src/zero_runs.cpp) against deflate in the zlib format from zlib, zlib-ng and
// libdeflate, each on the raw picture and after the zero-run coding, with zstd and LZ4 for reference. The pictures are
// those of the review's earlier measurement (persist_measure.py --save-pictures, written as raw bytes by
// pictures_to_raw.py): twelve of each case, 511 584 bytes each.
//
// One library per build, chosen by a macro, so that two zlibs never share a binary:
//   USE_NONE        the zero-run coder alone
//   USE_ZLIB        zlib's API (zlib 1.3 of the system, zlib 1.3.2 of Anaconda)
//   USE_ZNG         zlib-ng's own API, zng_ (2.0.7 of Anaconda, 2.2.4 built here)
//   USE_LIBDEFLATE  libdeflate, zlib format
//   USE_BROTLI      brotli's one-shot functions (1.2.0 of Anaconda, which has the libraries but not the headers, so
//                   the four functions used are declared here as brotli's encode.h and decode.h give them); each call
//                   sets up its own state, which a gateway keeping a stream would not
//   USE_ZSTD, USE_LZ4
// The deflate and inflate streams are made once per level and reset for each picture, as a gateway would keep them.
// Every coding is decoded and compared with the picture before it is timed. A time is the median of five runs over
// all twelve pictures of a case, each run repeated until it lasts at least 0.1 s, divided by the number of pictures.
//
//     compbench <folder with index.txt and <case>.raw>
// prints: case  library  level  input  mean coded bytes  ms to code  ms to decode
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <functional>
#include <sstream>
#include <string>
#include <vector>

#include "zero_runs.h"

#if defined(USE_ZLIB)
#include <zlib.h>
#define Z(x) x
typedef z_stream zs_t;
#elif defined(USE_ZNG)
#include <zlib-ng.h>
#define Z(x) zng_##x
typedef zng_stream zs_t;
#elif defined(USE_LIBDEFLATE)
#include <libdeflate.h>
#elif defined(USE_BROTLI)
extern "C" {
int BrotliEncoderCompress(int quality, int lgwin, int mode, size_t input_size, const uint8_t* input_buffer,
                          size_t* encoded_size, uint8_t* encoded_buffer);  // mode 0: BROTLI_MODE_GENERIC
int BrotliDecoderDecompress(size_t encoded_size, const uint8_t* encoded_buffer, size_t* decoded_size,
                            uint8_t* decoded_buffer);  // 1: BROTLI_DECODER_RESULT_SUCCESS
uint32_t BrotliEncoderVersion(void);                     // major << 24 | minor << 12 | patch
}
#elif defined(USE_ZSTD)
#include <zstd.h>
#elif defined(USE_LZ4)
#include <lz4.h>
#endif

typedef std::vector<uint8_t> Bytes;

template <class F>
static double ms_per_pass(F fn) {
    size_t reps = 1;
    for (;;) {
        const auto t0 = std::chrono::steady_clock::now();
        for (size_t i = 0; i < reps; ++i) fn();
        const double s = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        if (s > 0.1 || reps > (1u << 20)) break;
        reps *= 2;
    }
    double t[5];
    for (double& v : t) {
        const auto t0 = std::chrono::steady_clock::now();
        for (size_t i = 0; i < reps; ++i) fn();
        v = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count() / reps;
    }
    std::sort(t, t + 5);
    return t[2];
}

// One coder at one level: code src[0 .. n) into dst (capacity cap), returning the coded length (0: failed); decode
// src[0 .. len) into exactly n bytes.
struct Coder {
    std::string library, level;
    std::function<size_t(const uint8_t*, size_t, uint8_t*, size_t)> code;
    std::function<bool(const uint8_t*, size_t, uint8_t*, size_t)> decode;
    std::function<void()> free;
};

static std::vector<Coder> make_coders() {
    std::vector<Coder> v;
#if defined(USE_ZLIB) || defined(USE_ZNG)
#if defined(USE_ZLIB)
    const std::string lib = std::string("zlib ") + zlibVersion();
#else
    const std::string lib = std::string("zlib-ng ") + zlibng_version();
#endif
    for (int level : {1, 4, 6, 9}) {
        zs_t* d = new zs_t();
        zs_t* in = new zs_t();
        if (Z(deflateInit)(d, level) != Z_OK || Z(inflateInit)(in) != Z_OK) {
            std::fprintf(stderr, "%s: no stream at level %d\n", lib.c_str(), level);
            std::exit(1);
        }
        v.push_back({lib, std::to_string(level),
                     [d](const uint8_t* s, size_t n, uint8_t* o, size_t cap) -> size_t {
                         Z(deflateReset)(d);
                         d->next_in = (decltype(d->next_in))s;
                         d->avail_in = static_cast<uint32_t>(n);
                         d->next_out = o;
                         d->avail_out = static_cast<uint32_t>(cap);
                         if (Z(deflate)(d, Z_FINISH) != Z_STREAM_END) return 0;
                         return cap - d->avail_out;
                     },
                     [in](const uint8_t* s, size_t len, uint8_t* o, size_t n) -> bool {
                         Z(inflateReset)(in);
                         in->next_in = (decltype(in->next_in))s;
                         in->avail_in = static_cast<uint32_t>(len);
                         in->next_out = o;
                         in->avail_out = static_cast<uint32_t>(n);
                         return Z(inflate)(in, Z_FINISH) == Z_STREAM_END && in->avail_out == 0;
                     },
                     [d, in] {
                         Z(deflateEnd)(d);
                         Z(inflateEnd)(in);
                         delete d;
                         delete in;
                     }});
    }
#elif defined(USE_LIBDEFLATE)
    const std::string lib = std::string("libdeflate ") + LIBDEFLATE_VERSION_STRING;
    for (int level : {1, 4, 6, 9, 12}) {
        libdeflate_compressor* c = libdeflate_alloc_compressor(level);
        libdeflate_decompressor* dd = libdeflate_alloc_decompressor();
        v.push_back({lib, std::to_string(level),
                     [c](const uint8_t* s, size_t n, uint8_t* o, size_t cap) -> size_t {
                         return libdeflate_zlib_compress(c, s, n, o, cap);
                     },
                     [dd](const uint8_t* s, size_t len, uint8_t* o, size_t n) -> bool {
                         size_t got = 0;
                         return libdeflate_zlib_decompress(dd, s, len, o, n, &got) == LIBDEFLATE_SUCCESS && got == n;
                     },
                     [c, dd] {
                         libdeflate_free_compressor(c);
                         libdeflate_free_decompressor(dd);
                     }});
    }
#elif defined(USE_BROTLI)
    const uint32_t bv = BrotliEncoderVersion();
    const std::string lib = "brotli " + std::to_string(bv >> 24) + "." + std::to_string((bv >> 12) & 0xFFF) + "." +
                            std::to_string(bv & 0xFFF);
    for (int quality : {1, 4, 6}) {
        v.push_back({lib, std::to_string(quality),
                     [quality](const uint8_t* s, size_t n, uint8_t* o, size_t cap) -> size_t {
                         size_t got = cap;
                         return BrotliEncoderCompress(quality, 22, 0, n, s, &got, o) ? got : 0;  // 22: default window
                     },
                     [](const uint8_t* s, size_t len, uint8_t* o, size_t n) -> bool {
                         size_t got = n;
                         return BrotliDecoderDecompress(len, s, &got, o) == 1 && got == n;
                     },
                     [] {}});
    }
#elif defined(USE_ZSTD)
    const std::string lib = std::string("zstd ") + ZSTD_versionString();
    for (int level : {1, 3}) {
        ZSTD_CCtx* c = ZSTD_createCCtx();
        ZSTD_DCtx* dd = ZSTD_createDCtx();
        v.push_back({lib, std::to_string(level),
                     [c, level](const uint8_t* s, size_t n, uint8_t* o, size_t cap) -> size_t {
                         const size_t r = ZSTD_compressCCtx(c, o, cap, s, n, level);
                         return ZSTD_isError(r) ? 0 : r;
                     },
                     [dd](const uint8_t* s, size_t len, uint8_t* o, size_t n) -> bool {
                         const size_t r = ZSTD_decompressDCtx(dd, o, n, s, len);
                         return !ZSTD_isError(r) && r == n;
                     },
                     [c, dd] {
                         ZSTD_freeCCtx(c);
                         ZSTD_freeDCtx(dd);
                     }});
    }
#elif defined(USE_LZ4)
    const std::string lib = std::string("LZ4 ") + LZ4_versionString();
    v.push_back({lib, "default",
                 [](const uint8_t* s, size_t n, uint8_t* o, size_t cap) -> size_t {
                     const int r = LZ4_compress_default(reinterpret_cast<const char*>(s), reinterpret_cast<char*>(o),
                                                        static_cast<int>(n), static_cast<int>(cap));
                     return r > 0 ? static_cast<size_t>(r) : 0;
                 },
                 [](const uint8_t* s, size_t len, uint8_t* o, size_t n) -> bool {
                     return LZ4_decompress_safe(reinterpret_cast<const char*>(s), reinterpret_cast<char*>(o),
                                                static_cast<int>(len), static_cast<int>(n)) == static_cast<int>(n);
                 },
                 [] {}});
#endif
    return v;
}

int main(int argc, char** argv) {
    if (argc != 2) {
        std::fprintf(stderr, "usage: compbench <folder with index.txt>\n");
        return 2;
    }
    const std::string dir = argv[1];
    std::ifstream idx(dir + "/index.txt");
    std::string name;
    size_t n = 0, count = 0;
    std::vector<Coder> coders = make_coders();
    std::printf("case  library  level  input  mean_bytes  code_ms  decode_ms\n");
    while (idx >> name >> n >> count) {
        std::ifstream f(dir + "/" + name + ".raw", std::ios::binary);
        std::vector<Bytes> pics(count, Bytes(n));
        for (Bytes& p : pics) f.read(reinterpret_cast<char*>(p.data()), static_cast<std::streamsize>(n));
        if (!f) {
            std::fprintf(stderr, "%s: short file\n", name.c_str());
            return 1;
        }
        // the zero-run coding of each picture, as the gateway sends it
        std::vector<std::string> zr(count);
        for (size_t i = 0; i < count; ++i) zero_runs_append(&zr[i], pics[i].data(), n);
        Bytes back(n);
        for (size_t i = 0; i < count; ++i) {
            if (!zero_runs_decode(reinterpret_cast<const uint8_t*>(zr[i].data()), zr[i].size(), back.data(), n) ||
                back != pics[i]) {
                std::fprintf(stderr, "%s: zero-run coding does not decode to the picture\n", name.c_str());
                return 1;
            }
        }
#if defined(USE_NONE)
        {
            double mean = 0.0;
            for (const std::string& z : zr) mean += static_cast<double>(z.size()) / count;
            std::string out;
            const double tc = ms_per_pass([&] {
                for (size_t i = 0; i < count; ++i) {
                    out.clear();
                    zero_runs_append(&out, pics[i].data(), n);
                }
            }) / count;
            const double td = ms_per_pass([&] {
                for (size_t i = 0; i < count; ++i)
                    zero_runs_decode(reinterpret_cast<const uint8_t*>(zr[i].data()), zr[i].size(), back.data(), n);
            }) / count;
            std::printf("%s  zero-run  -  raw  %.0f  %.4f  %.4f\n", name.c_str(), mean, tc, td);
            std::fflush(stdout);
        }
#endif
        for (Coder& c : coders) {
            for (int zin = 0; zin < 2; ++zin) {  // 0: the raw picture; 1: its zero-run coding
                const size_t cap = 2 * n + 1024;
                std::vector<Bytes> coded(count);
                Bytes buf(cap), mid(n);
                double mean = 0.0;
                for (size_t i = 0; i < count; ++i) {
                    const uint8_t* s = zin ? reinterpret_cast<const uint8_t*>(zr[i].data()) : pics[i].data();
                    const size_t len = zin ? zr[i].size() : n;
                    const size_t got = c.code(s, len, buf.data(), cap);
                    bool ok = got > 0;
                    if (ok) {
                        coded[i].assign(buf.begin(), buf.begin() + static_cast<std::ptrdiff_t>(got));
                        if (zin) {
                            ok = c.decode(coded[i].data(), got, mid.data(), len) && std::memcmp(mid.data(), s, len) == 0 &&
                                 zero_runs_decode(mid.data(), len, back.data(), n) && back == pics[i];
                        } else {
                            ok = c.decode(coded[i].data(), got, back.data(), n) && back == pics[i];
                        }
                    }
                    if (!ok) {
                        std::fprintf(stderr, "%s %s %s: picture %zu does not decode to itself\n", name.c_str(),
                                     c.library.c_str(), c.level.c_str(), i);
                        return 1;
                    }
                    mean += static_cast<double>(got) / count;
                }
                const double tc = ms_per_pass([&] {
                    for (size_t i = 0; i < count; ++i) {
                        if (zin) {
                            c.code(reinterpret_cast<const uint8_t*>(zr[i].data()), zr[i].size(), buf.data(), cap);
                        } else {
                            c.code(pics[i].data(), n, buf.data(), cap);
                        }
                    }
                }) / count;
                const double td = ms_per_pass([&] {
                    for (size_t i = 0; i < count; ++i) {
                        if (zin) {
                            c.decode(coded[i].data(), coded[i].size(), mid.data(), zr[i].size());
                            zero_runs_decode(mid.data(), zr[i].size(), back.data(), n);
                        } else {
                            c.decode(coded[i].data(), coded[i].size(), back.data(), n);
                        }
                    }
                }) / count;
                std::printf("%s  %s  %s  %s  %.0f  %.4f  %.4f\n", name.c_str(), c.library.c_str(), c.level.c_str(),
                            zin ? "zero-run" : "raw", mean, tc, td);
                std::fflush(stdout);
            }
        }
    }
    for (Coder& c : coders) c.free();
    return 0;
}
