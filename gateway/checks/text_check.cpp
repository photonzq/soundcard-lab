// Checks of the gateway's text helpers (json.h) against Python's own results: py_repr against repr(float) (the
// references are Python 3's repr of each value), utf8_valid against bytes.decode("utf-8", "replace") and utf8_prefix
// against str[:n] of the decoded text. Each check prints ok or FAIL, its name, value, reference, error and tolerance.
#include <cstdio>
#include <string>

#include "json.h"

static int g_failed = 0, g_count = 0;

static void check_text(const std::string& name, const std::string& value, const std::string& reference) {
    const bool ok = value == reference;
    ++g_count;
    if (!ok) ++g_failed;
    std::printf("  %s %s: value \"%s\", reference \"%s\", error %d, tolerance 0\n", ok ? "ok  " : "FAIL", name.c_str(),
                value.c_str(), reference.c_str(), ok ? 0 : 1);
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

int main() {
    std::printf("py_repr against Python's repr(float)\n");
    struct Case {
        double v;
        const char* repr;
    };
    const Case cases[] = {{0.0, "0.0"}, {-0.0, "-0.0"}, {1.0, "1.0"}, {1000.0, "1000.0"}, {0.1, "0.1"},
                          {1000000000000000.0, "1000000000000000.0"}, {1e+16, "1e+16"}, {1.5e+16, "1.5e+16"},
                          {123456.789, "123456.789"}, {0.0001, "0.0001"}, {1e-05, "1e-05"}, {-2.5e-07, "-2.5e-07"},
                          {0.30000000000000004, "0.30000000000000004"}, {3.14159, "3.14159"}, {1e+22, "1e+22"},
                          {1.7976931348623157e+308, "1.7976931348623157e+308"}, {5e-324, "5e-324"},
                          {123456789012345.6, "123456789012345.6"}, {9999999999999998.0, "9999999999999998.0"},
                          {-1000.0, "-1000.0"}, {0.5, "0.5"}, {1.152921504606847e+18, "1.152921504606847e+18"}};
    for (const Case& c : cases) check_text(std::string("repr ") + c.repr, py_repr(c.v), c.repr);

    std::printf("utf8_valid and utf8_prefix against Python's decode(errors=\"replace\") and str[:n]\n");
    // b"ab\xff\xc3\xa9\xe2\x82\xac\xf0\x9f\x8e\xb5\xc3": a stray byte, a 2-, 3- and 4-byte character, a cut one
    const std::string raw = "ab\xff\xc3\xa9\xe2\x82\xac\xf0\x9f\x8e\xb5\xc3";
    check_text("decode, invalid bytes replaced (hex)", hex(utf8_valid(raw)), "6162efbfbdc3a9e282acf09f8eb5efbfbd");
    check_text("first 4 characters (hex)", hex(utf8_prefix(raw, 4)), "6162efbfbdc3a9");
    check_text("first 120 characters of a shorter text", utf8_prefix("plain", 120), "plain");
    check_text("an overlong encoding is invalid (hex)", hex(utf8_valid("\xc0\xaf")), "efbfbdefbfbd");
    check_text("a surrogate is invalid (hex)", hex(utf8_valid("\xed\xa0\x80")), "efbfbdefbfbdefbfbd");

    std::printf("%d of %d checks failed\n", g_failed, g_count);
    return g_failed ? 1 : 0;
}
