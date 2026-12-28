// gzip for the pages' files (page_gzip.h).
#include "page_gzip.h"

#include <cstdint>
#include <cstring>
#include <map>
#include <mutex>

#ifdef SCM_ZLIBNG
#include <zlib-ng.h>
#endif

namespace {

struct Kept {
    std::string etag;  // the version it was made from
    std::string gz;    // the gzip form, when it is shorter
    bool use = false;
};

std::mutex g_mu;  // guards g_kept and g_made: CivetWeb's worker threads serve the files
std::map<std::string, Kept> g_kept;  // by path: the pages' files, a few dozen
unsigned long g_made = 0;

// A token compared without regard to case (RFC 9110, Section 8.4.1: content codings are case-insensitive).
bool token_is(const char* s, size_t n, const char* word) {
    if (std::strlen(word) != n) return false;
    for (size_t i = 0; i < n; ++i) {
        char c = s[i];
        if (c >= 'A' && c <= 'Z') c = static_cast<char>(c - 'A' + 'a');
        if (c != word[i]) return false;
    }
    return true;
}

// Whether a weight (RFC 9110, Section 12.4.2: "0" to "1" with at most three decimals) is above 0: any digit other
// than 0 in it. Read without strtod, whose decimal point follows the locale.
bool weight_above_zero(const char* s) {
    for (; (*s >= '0' && *s <= '9') || *s == '.'; ++s)
        if (*s >= '1' && *s <= '9') return true;
    return false;
}

#ifdef SCM_ZLIBNG
// Level 6, zlib's default and the level framework_plan.md, Section 43, measured (the main page 70 % smaller); a file
// is compressed once per version, so its time is spent once.
constexpr int32_t kLevel = 6;

bool gzip_of(const std::string& in, std::string* out) {
    out->clear();
    if (in.empty() || in.size() > 0xFFFFFFFFu) return false;
    zng_stream s{};
    // window bits 15 + 16: the gzip wrapper (RFC 1952) in place of zlib's
    if (zng_deflateInit2(&s, kLevel, Z_DEFLATED, 15 + 16, 8, Z_DEFAULT_STRATEGY) != Z_OK) return false;
    out->resize(zng_deflateBound(&s, static_cast<unsigned long>(in.size())));  // below 2^32, checked above
    s.next_in = reinterpret_cast<const uint8_t*>(in.data());
    s.avail_in = static_cast<uint32_t>(in.size());
    s.next_out = reinterpret_cast<uint8_t*>(&(*out)[0]);
    s.avail_out = static_cast<uint32_t>(out->size());
    const bool ok = zng_deflate(&s, Z_FINISH) == Z_STREAM_END;
    out->resize(ok ? out->size() - s.avail_out : 0);
    zng_deflateEnd(&s);
    return ok;
}
#endif

}  // namespace

bool page_gzip_available() {
#ifdef SCM_ZLIBNG
    return true;
#else
    return false;
#endif
}

bool page_gzip_accepted(const char* h) {
    if (h == nullptr) return false;
    int gzip = -1, star = -1;  // -1 not named, 0 refused (q=0), 1 taken
    const char* s = h;
    while (*s != 0) {
        while (*s == ' ' || *s == '\t' || *s == ',') ++s;
        if (*s == 0) break;
        const char* name = s;
        while (*s != 0 && *s != ',' && *s != ';' && *s != ' ' && *s != '\t') ++s;
        const size_t n = static_cast<size_t>(s - name);
        bool taken = true;
        while (*s != 0 && *s != ',') {  // the coding's parameters, of which only the weight counts
            if (*s == ';') {
                ++s;
                while (*s == ' ' || *s == '\t') ++s;
                if ((*s == 'q' || *s == 'Q') && s[1] == '=') {
                    taken = weight_above_zero(s + 2);
                    s += 2;
                }
                continue;
            }
            ++s;
        }
        const int v = taken ? 1 : 0;
        if (token_is(name, n, "gzip") || token_is(name, n, "x-gzip")) {
            if (v > gzip) gzip = v;
        } else if (n == 1 && name[0] == '*') {
            if (v > star) star = v;
        }
    }
    return gzip >= 0 ? gzip == 1 : star == 1;
}

bool page_gzip_type(const char* t) {
    if (t == nullptr) return false;
    return std::strncmp(t, "text/", 5) == 0 || std::strncmp(t, "application/javascript", 22) == 0 ||
           std::strncmp(t, "application/json", 16) == 0 || std::strncmp(t, "image/svg+xml", 13) == 0;
}

std::string page_gzip_tag(const std::string& etag) {
    if (!etag.empty() && etag.back() == '"') return etag.substr(0, etag.size() - 1) + "-gz\"";
    return etag + "-gz";
}

bool page_gzip_lookup(const std::string& path, const std::string& etag, std::string* gz, bool* use) {
    std::lock_guard<std::mutex> lock(g_mu);
    const auto it = g_kept.find(path);
    if (it == g_kept.end() || it->second.etag != etag) return false;
    *use = it->second.use;
    if (*use) *gz = it->second.gz;
    return true;
}

bool page_gzip_store(const std::string& path, const std::string& etag, const std::string& body, std::string* gz) {
    gz->clear();
#ifdef SCM_ZLIBNG
    std::string made;
    const bool use = gzip_of(body, &made) && made.size() < body.size();  // compressed outside the lock
    std::lock_guard<std::mutex> lock(g_mu);
    Kept& k = g_kept[path];
    k.etag = etag;
    k.use = use;
    k.gz = use ? made : std::string();
    ++g_made;
    if (use) *gz = std::move(made);
    return use;
#else
    (void)path;
    (void)etag;
    (void)body;
    return false;
#endif
}

unsigned long page_gzip_made() {
    std::lock_guard<std::mutex> lock(g_mu);
    return g_made;
}

bool page_gunzip(const std::string& gz, std::string* out) {
    out->clear();
#ifdef SCM_ZLIBNG
    if (gz.size() > 0xFFFFFFFFu) return false;
    zng_stream s{};
    if (zng_inflateInit2(&s, 15 + 16) != Z_OK) return false;
    s.next_in = reinterpret_cast<const uint8_t*>(gz.data());
    s.avail_in = static_cast<uint32_t>(gz.size());
    char buf[65536];
    int32_t rc = Z_OK;
    do {
        s.next_out = reinterpret_cast<uint8_t*>(buf);
        s.avail_out = sizeof(buf);
        rc = zng_inflate(&s, Z_NO_FLUSH);
        if (rc != Z_OK && rc != Z_STREAM_END) break;
        out->append(buf, sizeof(buf) - s.avail_out);
    } while (rc != Z_STREAM_END);
    const bool ok = rc == Z_STREAM_END && s.avail_in == 0;
    zng_inflateEnd(&s);
    return ok;
#else
    (void)gz;
    return false;
#endif
}
