// Zero-run coding (zero_runs.h; interfaces.md, Section 24.5).
#include "zero_runs.h"

#include <cstring>

namespace {

// Zero gaps of up to this many bytes stay in the literal: a token of its own would cost at least two bytes.
constexpr size_t kGapInLiteral = 2;

void put_varint(std::string* out, size_t v) {
    char b[10];
    int k = 0;
    while (v >= 0x80) {
        b[k++] = static_cast<char>((v & 0x7F) | 0x80);
        v >>= 7;
    }
    b[k++] = static_cast<char>(v);
    out->append(b, static_cast<size_t>(k));
}

bool get_varint(const uint8_t* src, size_t len, size_t* i, size_t* v) {
    size_t r = 0;
    for (int shift = 0; shift < 63; shift += 7) {
        if (*i >= len) return false;
        const uint8_t c = src[(*i)++];
        r |= static_cast<size_t>(c & 0x7F) << shift;
        if (!(c & 0x80)) {
            *v = r;
            return true;
        }
    }
    return false;
}

// The first non-zero byte at or after i, else n; eight bytes at a time through the zeros.
size_t skip_zeros(const uint8_t* b, size_t i, size_t n) {
    while (i + 8 <= n) {
        uint64_t w;
        std::memcpy(&w, b + i, 8);
        if (w != 0) break;
        i += 8;
    }
    while (i < n && b[i] == 0) ++i;
    return i;
}

}  // namespace

void zero_runs_append(std::string* out, const uint8_t* b, size_t n) {
    size_t i = 0;
    while (i < n) {
        const size_t lit = skip_zeros(b, i, n);
        // The literal runs to the next gap of zeros longer than kGapInLiteral, or to the end.
        size_t end = lit;
        while (end < n) {
            if (b[end] != 0) {
                ++end;
                continue;
            }
            const size_t next = skip_zeros(b, end, n);
            if (next == n || next - end > kGapInLiteral) break;
            end = next;
        }
        put_varint(out, lit - i);
        put_varint(out, end - lit);
        out->append(reinterpret_cast<const char*>(b + lit), end - lit);
        i = end;
    }
}

bool zero_runs_decode(const uint8_t* src, size_t len, uint8_t* out, size_t n) {
    size_t i = 0, o = 0;
    while (i < len) {
        size_t z, l;
        if (!get_varint(src, len, &i, &z) || !get_varint(src, len, &i, &l)) return false;
        if (z > n - o || l > n - o - z || l > len - i) return false;
        std::memset(out + o, 0, z);
        o += z;
        std::memcpy(out + o, src + i, l);
        o += l;
        i += l;
    }
    return o == n;
}
