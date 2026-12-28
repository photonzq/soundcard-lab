"""engine/src/sample.cpp: a NaN sample written to an integer device format reached the conversion to an integer (in
to_code and in the 32-bit branch of convert_from_samples), which is undefined; the comment pass described it. A NaN
now gives the code 0, silence. Keeps the file's line ends; refuses unless each passage occurs once. Run from the
repository root.
"""
import sys

PATH = "engine/src/sample.cpp"
EDITS = [
    ("""// draft N4861, https://timsong-cpp.github.io/cppwp/n4861/conv.fpint). A NaN fails both comparisons and would reach
// the cast; nothing in this file guards against one, so a NaN must not get this far.
static int32_t to_code(sample_t x, double scale, int32_t lo, int32_t hi) {
    double v = std::nearbyint(static_cast<double>(x) * scale);
    if (v < lo) return lo;""",
     """// draft N4861, https://timsong-cpp.github.io/cppwp/n4861/conv.fpint). A NaN fails both comparisons and would reach
// the cast, so it is taken first and gives the code 0, silence: a NaN can come from a computation upstream (a
// generator or filter fed a NaN), and the device must still get a defined code.
static int32_t to_code(sample_t x, double scale, int32_t lo, int32_t hi) {
    double v = std::nearbyint(static_cast<double>(x) * scale);
    if (v != v) return 0;  // NaN
    if (v < lo) return lo;"""),
    ("""        // -2^31: a double holds every int32 exactly (p = 53, sample.h), so the comparisons are exact, and the cast is
        // reached only inside the range (as in to_code, a NaN would fail both tests and reach the cast).
        int32_t* d = static_cast<int32_t*>(dst);
        for (uint64_t i = 0; i < n; ++i) {
            double v = std::nearbyint(static_cast<double>(src[i]) * 2147483648.0);
            d[i] = v >= 2147483647.0 ? 2147483647 : (v <= -2147483648.0 ? INT32_MIN : static_cast<int32_t>(v));""",
     """        // -2^31: a double holds every int32 exactly (p = 53, sample.h), so the comparisons are exact, and the cast is
        // reached only inside the range; a NaN, which fails both tests, gives the code 0, as in to_code.
        int32_t* d = static_cast<int32_t*>(dst);
        for (uint64_t i = 0; i < n; ++i) {
            double v = std::nearbyint(static_cast<double>(src[i]) * 2147483648.0);
            if (v != v) v = 0.0;  // NaN
            d[i] = v >= 2147483647.0 ? 2147483647 : (v <= -2147483648.0 ? INT32_MIN : static_cast<int32_t>(v));"""),
]

raw = open(PATH, "rb").read().decode("utf-8")
crlf = "\r\n" in raw
text = raw.replace("\r\n", "\n")
for old, new in EDITS:
    if text.count(old) != 1:
        sys.exit(f"refused: a passage found {text.count(old)} times: {old[:70]!r}")
    text = text.replace(old, new)
open(PATH, "wb").write((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
print("edited", PATH)
