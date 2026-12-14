// Deflate for the persistence pictures (picture_deflate.h).
#include "picture_deflate.h"

#ifdef SCM_ZLIBNG
#include <mutex>

#include <zlib-ng.h>

namespace {

// Level 1: zlib-ng's quickest, chosen in framework_plan.md, Section 73 (performance_review.md measured 1, 4, 6 and 9).
constexpr int32_t kLevel = 1;

struct Deflater {
    std::mutex mu;
    zng_stream s{};
    bool ready = false;
    Deflater() { ready = zng_deflateInit(&s, kLevel) == Z_OK; }
    ~Deflater() {
        if (ready) zng_deflateEnd(&s);
    }
};

Deflater& deflater() {
    static Deflater d;
    return d;
}

}  // namespace

bool picture_deflate_available() { return true; }

const char* picture_deflate_version() { return ZLIBNG_VERSION; }

bool picture_deflate(const uint8_t* b, size_t n, std::string* out) {
    out->clear();
    if (n == 0 || n > 0xFFFFFFFFu) return false;
    Deflater& d = deflater();
    std::lock_guard<std::mutex> lock(d.mu);
    if (!d.ready || zng_deflateReset(&d.s) != Z_OK) return false;
    // At most n - 1 bytes are of use: anything longer goes as it is.
    out->resize(n - 1);
    d.s.next_in = b;
    d.s.avail_in = static_cast<uint32_t>(n);
    d.s.next_out = reinterpret_cast<uint8_t*>(&(*out)[0]);
    d.s.avail_out = static_cast<uint32_t>(n - 1);
    const int32_t rc = zng_deflate(&d.s, Z_FINISH);
    if (rc != Z_STREAM_END) {  // Z_OK or Z_BUF_ERROR: it did not fit in n - 1 bytes
        out->clear();
        return false;
    }
    out->resize((n - 1) - d.s.avail_out);
    return true;
}

bool picture_inflate(const uint8_t* src, size_t len, uint8_t* out, size_t n) {
    if (len > 0xFFFFFFFFu || n > 0xFFFFFFFFu) return false;
    zng_stream s{};
    if (zng_inflateInit(&s) != Z_OK) return false;
    s.next_in = src;
    s.avail_in = static_cast<uint32_t>(len);
    s.next_out = out;
    s.avail_out = static_cast<uint32_t>(n);
    const int32_t rc = zng_inflate(&s, Z_FINISH);
    const bool ok = rc == Z_STREAM_END && s.avail_out == 0 && s.avail_in == 0;
    zng_inflateEnd(&s);
    return ok;
}

#else

bool picture_deflate_available() { return false; }
const char* picture_deflate_version() { return ""; }
bool picture_deflate(const uint8_t*, size_t, std::string* out) {
    out->clear();
    return false;
}
bool picture_inflate(const uint8_t*, size_t, uint8_t*, size_t) { return false; }

#endif
