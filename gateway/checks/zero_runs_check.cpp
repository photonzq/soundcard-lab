// Checks of the zero-run coding of the persistence pictures (zero_runs.h; interfaces.md, Section 24.5): codings worked
// out by hand byte by byte, round trips of pictures of the plot's size (a sine's band, as the scope draws a tone, and
// noise lit everywhere), the decoder refusing damaged codings, and the time to code a picture; then the deflate after
// it (picture_deflate.h), in a gateway built with zlib-ng: the zlib format, the round trip, the size, a picture that
// does not shrink, damaged data and the time. Each check prints ok or FAIL, its name, value, reference, error and
// tolerance.
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <string>
#include <vector>

#include "picture_deflate.h"
#include "zero_runs.h"

static int g_failed = 0, g_count = 0;

static void check_text(const std::string& name, const std::string& value, const std::string& reference) {
    const bool ok = value == reference;
    ++g_count;
    if (!ok) ++g_failed;
    std::printf("  %s %s: value \"%s\", reference \"%s\", error %d, tolerance 0\n", ok ? "ok  " : "FAIL", name.c_str(),
                value.c_str(), reference.c_str(), ok ? 0 : 1);
}

static void check_num(const std::string& name, double value, double reference, double tol) {
    const double err = std::fabs(value - reference);
    const bool ok = err <= tol;
    ++g_count;
    if (!ok) ++g_failed;
    std::printf("  %s %s: value %.6g, reference %.6g, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL", name.c_str(),
                value, reference, err, tol);
}

static void check_at_most(const std::string& name, double value, double limit) {
    const bool ok = value <= limit;
    ++g_count;
    if (!ok) ++g_failed;
    std::printf("  %s %s: value %.6g, at most %.6g\n", ok ? "ok  " : "FAIL", name.c_str(), value, limit);
}

static std::string hex(const std::string& s) {
    std::string out;
    char b[4];
    for (unsigned char c : s) {
        std::snprintf(b, sizeof(b), "%02x", c);
        out += b;
    }
    return out;
}

static std::string code(const std::vector<uint8_t>& b) {
    std::string out;
    zero_runs_append(&out, b.data(), b.size());
    return out;
}

// Coded, decoded, and the number of bytes that differ from the original (0 when the round trip holds, -1 when the
// decoder refused the coding).
static long round_trip(const std::vector<uint8_t>& b, size_t* coded_size) {
    const std::string c = code(b);
    *coded_size = c.size();
    std::vector<uint8_t> d(b.size(), 0xAB);
    if (!zero_runs_decode(reinterpret_cast<const uint8_t*>(c.data()), c.size(), d.data(), d.size())) return -1;
    long diff = 0;
    for (size_t i = 0; i < b.size(); ++i) diff += d[i] != b[i];
    return diff;
}

static bool decodes(const std::string& c, size_t n) {
    std::vector<uint8_t> d(n);
    return zero_runs_decode(reinterpret_cast<const uint8_t*>(c.data()), c.size(), d.data(), n);
}

static const double kPi = 3.14159265358979323846;

int main() {
    std::printf("codings worked out by hand: (zero run, literal count) as LEB128, then the literal bytes\n");
    check_text("nothing codes to nothing", hex(code({})), "");
    check_text("1000 zeros: run 1000 = e8 07, no literal", hex(code(std::vector<uint8_t>(1000, 0))), "e80700");
    // 3 zeros, then 5 6 0 7 (a gap of one zero stays in the literal), then 3 zeros (a token of their own), then 9
    check_text("3 zeros, 5 6 0 7, 3 zeros, 9", hex(code({0, 0, 0, 5, 6, 0, 7, 0, 0, 0, 9})), "030405060007030109");
    check_text("a gap of two zeros stays in the literal: 1 0 0 2", hex(code({1, 0, 0, 2})), "000401000002");
    check_text("trailing zeros end with an empty literal: 1 2 0 0 0 0", hex(code({1, 2, 0, 0, 0, 0})), "000201020400");
    std::vector<uint8_t> long_run(20001, 0);
    long_run[20000] = 1;
    check_text("20000 zeros, then 1: run 20000 = a0 9c 01", hex(code(long_run)), "a09c010101");

    std::printf("round trips of pictures of the plot's size, 1168 x 219 pixels, 2 channels\n");
    const size_t W = 1168, H = 219, C = 2, N = W * H * C;
    // A tone's band: in each column the rows between the sine's level at the column's two edges, brighter towards
    // the middle of the band, with a faint haze of one in 40 columns two rows wider (jitter).
    std::vector<uint8_t> band(N, 0);
    for (size_t c = 0; c < C; ++c)
        for (size_t x = 0; x < W; ++x) {
            const double y0 = H / 2.0 + 0.4 * H * std::sin(2.0 * kPi * 2.0 * x / W + c);
            const double y1 = H / 2.0 + 0.4 * H * std::sin(2.0 * kPi * 2.0 * (x + 1) / W + c);
            const int lo = static_cast<int>(std::floor(std::fmin(y0, y1))) - (x % 40 == 0 ? 2 : 0);
            const int hi = static_cast<int>(std::ceil(std::fmax(y0, y1))) + (x % 40 == 0 ? 2 : 0);
            for (int y = lo; y <= hi; ++y)
                if (y >= 0 && y < static_cast<int>(H)) band[c * W * H + y * W + x] = static_cast<uint8_t>(255 - 3 * (y - lo));
        }
    size_t lit = 0;
    for (uint8_t v : band) lit += v != 0;
    size_t coded = 0;
    check_num("a tone's band: bytes differing after the round trip", static_cast<double>(round_trip(band, &coded)), 0, 0);
    std::printf("    (%zu of %zu bytes lit, %.1f %%; coded in %zu bytes, %.1f times smaller)\n", lit, N,
                100.0 * lit / N, coded, static_cast<double>(N) / coded);
    // A sine of two periods crosses each row at most 4 times per channel, so a row holds at most 4 stretches, each
    // costing a token of at most 2 + 3 bytes besides its literal bytes.
    check_at_most("a tone's band: coded size, at most the lit bytes plus 5 per stretch of a row (bytes)",
                  static_cast<double>(coded), static_cast<double>(lit + 5 * 4 * H * C + 4));
    std::vector<uint8_t> noise(N);
    uint32_t s = 12345;
    for (size_t i = 0; i < N; ++i) {
        s = s * 1664525u + 1013904223u;
        noise[i] = static_cast<uint8_t>(1 + (s >> 24) % 255);  // never zero
    }
    check_num("lit everywhere: bytes differing after the round trip", static_cast<double>(round_trip(noise, &coded)), 0,
              0);
    // one token: run 0 (1 byte), literal N = 511 584 (3 bytes), the bytes: N + 4, longer than the picture, so that the
    // gateway sends such a picture as it is
    check_num("lit everywhere: coded size N + 4 (bytes)", static_cast<double>(coded), static_cast<double>(N + 4), 0);
    std::vector<uint8_t> zeros(N, 0);
    check_num("all dark: bytes differing after the round trip", static_cast<double>(round_trip(zeros, &coded)), 0, 0);
    check_num("all dark: coded size, run 511 584 = 3 bytes and an empty literal (bytes)", static_cast<double>(coded), 4, 0);

    std::printf("the decoder refuses damaged codings\n");
    const std::string good = code({0, 0, 0, 5, 6, 0, 7, 0, 0, 0, 9});
    check_num("the intact coding decodes into 11 bytes", decodes(good, 11) ? 1 : 0, 1, 0);
    check_num("cut short by one byte", decodes(good.substr(0, good.size() - 1), 11) ? 1 : 0, 0, 0);
    check_num("into fewer bytes than it fills (10)", decodes(good, 10) ? 1 : 0, 0, 0);
    check_num("into more bytes than it fills (12)", decodes(good, 12) ? 1 : 0, 0, 0);
    check_num("a varint that never ends", decodes(std::string(12, '\x80'), 11) ? 1 : 0, 0, 0);

    std::printf("time to code a picture (a tone's band, %zu bytes)\n", N);
    std::string out;
    const int reps = 200;
    const auto t0 = std::chrono::steady_clock::now();
    for (int r = 0; r < reps; ++r) {
        out.clear();
        zero_runs_append(&out, band.data(), band.size());
    }
    const double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count() / reps;
    check_at_most("milliseconds per picture (under 1 ms keeps 10 pictures a second under 1 % of a core)", ms, 1.0);

    std::printf("deflate after the zero-run coding: %s\n",
                picture_deflate_available() ? (std::string("zlib-ng ") + picture_deflate_version() + ", level 1").c_str()
                                            : "not in this build (GATEWAY_ZLIBNG off)");
    const std::string zr = code(band);
    std::string d;
    const bool done = picture_deflate(reinterpret_cast<const uint8_t*>(zr.data()), zr.size(), &d);
    if (!picture_deflate_available()) {
        check_num("without zlib-ng the picture goes undeflated (1 = declined, nothing written)",
                  !done && d.empty() ? 1 : 0, 1, 0);
    } else {
        check_num("a tone's band, zero-run coded: deflated (1 = yes)", done ? 1 : 0, 1, 0);
        // RFC 1950: CMF 0x78 (deflate, a 32 KiB window); FLG 0x01 (fastest compression, check bits making CMF FLG a
        // multiple of 31: 0x7801 = 30721 = 31 x 991)
        check_text("the zlib format's header, as DecompressionStream(\"deflate\") reads it", hex(d.substr(0, 2)), "7801");
        std::vector<uint8_t> back(zr.size(), 0xAB);
        const bool inflated =
            picture_inflate(reinterpret_cast<const uint8_t*>(d.data()), d.size(), back.data(), back.size());
        long diff = inflated ? 0 : -1;
        for (size_t i = 0; inflated && i < zr.size(); ++i) diff += back[i] != static_cast<uint8_t>(zr[i]);
        check_num("inflated again: bytes differing from the zero-run coding", static_cast<double>(diff), 0, 0);
        std::printf("    (zero-run coding %zu bytes, deflated %zu bytes, %.2f times smaller)\n", zr.size(), d.size(),
                    static_cast<double>(zr.size()) / d.size());
        check_at_most("deflated size, at most the zero-run coding's less one byte (bytes)", static_cast<double>(d.size()),
                      static_cast<double>(zr.size()) - 1);
        // The picture lit everywhere goes as it is (its zero-run coding would be longer); random bytes do not shrink.
        std::string dn;
        check_num("noise lit everywhere: not deflated, as it does not shrink (1 = declined, nothing written)",
                  !picture_deflate(noise.data(), noise.size(), &dn) && dn.empty() ? 1 : 0, 1, 0);
        check_num("data cut short by one byte: refused (0 = refused)",
                  picture_inflate(reinterpret_cast<const uint8_t*>(d.data()), d.size() - 1, back.data(), back.size()) ?
                      1 : 0, 0, 0);
        check_num("inflated into one byte more than it holds: refused (0 = refused)",
                  picture_inflate(reinterpret_cast<const uint8_t*>(d.data()), d.size(), back.data(), back.size() - 1) ?
                      1 : 0, 0, 0);
        std::string z2, d2;
        const auto t1 = std::chrono::steady_clock::now();
        for (int r = 0; r < reps; ++r) {
            z2.clear();
            zero_runs_append(&z2, band.data(), band.size());
            picture_deflate(reinterpret_cast<const uint8_t*>(z2.data()), z2.size(), &d2);
        }
        const double ms2 = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t1).count() / reps;
        check_at_most("milliseconds per picture, zero-run coding and deflate (under 1 ms: under 1 % of a core at 10 a "
                      "second)", ms2, 1.0);
    }

    std::printf("%d of %d checks failed\n", g_failed, g_count);
    return g_failed ? 1 : 0;
}
