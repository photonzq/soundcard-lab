"""Command-line options: values that would crash a program, hit undefined behaviour or leave it stuck are refused with
a message naming the option; every other value is taken as before (the user's choice: "reject only the crash cases,
logical items are for the actual application layer to handle"). Text that is not a number still reads as 0, as
std::atof read it.

- engine/apps/engine_main.cpp: --buffer-ms and --queue-ms from 0 to 1e9 ms (their 100-ns and frame counts are cast to
  64-bit integers; a negative or non-finite value is undefined behaviour), --ring-seconds from 0 to 1e9 s (next_pow2
  loops forever past 2^63 frames; 0 or a ring shorter than a packet is already refused when the stream opens),
  --ramp-ms from 0 to 5e6 ms (the ramp's frame count is a 32-bit integer: 5e6 ms at 768 kHz is 3.84e9 frames),
  --poll-ms from 0 to 2^31 - 1 (the Windows timer's period is a 32-bit LONG; atoi of a negative wrapped to about 50
  days); --rt-priority read with strtod (atoi is undefined on overflow), its range unchanged.
- gateway/src/main.cpp: --port read with strtol (atoi is undefined on overflow), a value beyond int refused; --fps
  infinite refused (the pass period would be 0, a loop that spins).
- launcher/launcher.cpp: --port read with strtol, its range check unchanged.

Argument: the repository root.
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])


def patch(rel, pairs):
    p = ROOT / rel
    s = p.read_text(encoding="utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in pairs:
        old, new = old.replace("\n", nl), new.replace("\n", nl)
        if s.count(old) != 1:
            sys.exit(f"{rel}: not found once: {old[:90]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="")
    print("patched", rel)


patch("engine/apps/engine_main.cpp", [
    ("""static bool parse(int argc, char** argv, Options* o) {""",
     """// A number option's value as std::strtod reads it (text that is not a number reads 0, as std::atof read it); false,
// with a line naming the option, when the value would break the engine: not finite, or outside [lo, hi], beyond which
// its arithmetic overflows, casts a negative to an unsigned type, or loops (the user's rule: only the crash cases are
// refused here; every other value is the application's to judge).
static bool number_option(const char* option, const char* text, double lo, double hi, const char* why, double* v) {
    *v = std::strtod(text, nullptr);
    if (std::isfinite(*v) && *v >= lo && *v <= hi) return true;
    std::printf("%s %s: the value must be a finite number from %g to %g (%s)\\n", option, text, lo, hi, why);
    return false;
}

static bool parse(int argc, char** argv, Options* o) {"""),
    ("""        else if (!std::strcmp(a, "--buffer-ms")) o->buffer_ms = std::atof(argv[++i]);
        else if (!std::strcmp(a, "--poll-ms")) o->poll_ms = static_cast<uint32_t>(std::atoi(argv[++i]));
        else if (!std::strcmp(a, "--queue-ms")) o->queue_ms = std::atof(argv[++i]);
        else if (!std::strcmp(a, "--ring-seconds")) o->ring_seconds = std::atof(argv[++i]);
        else if (!std::strcmp(a, "--limit-dbfs")) o->limit_dbfs = std::atof(argv[++i]);
        else if (!std::strcmp(a, "--ramp-ms")) o->ramp_ms = std::atof(argv[++i]);
        else if (!std::strcmp(a, "--rt-priority")) {
            const int v = std::atoi(argv[++i]);
            if (v < 0 || v > 99) return false;
            o->rt_priority = static_cast<uint32_t>(v);
        }""",
     """        else if (!std::strcmp(a, "--buffer-ms")) {
            if (!number_option(a, argv[++i], 0.0, 1e9, "its count of 100 ns is a 64-bit integer", &o->buffer_ms))
                return false;
        }
        else if (!std::strcmp(a, "--poll-ms")) {
            double v = 0.0;
            if (!number_option(a, argv[++i], 0.0, 2147483647.0, "the timer's period is a 32-bit integer", &v))
                return false;
            o->poll_ms = static_cast<uint32_t>(v);  // whole milliseconds, as std::atoi read them
        }
        else if (!std::strcmp(a, "--queue-ms")) {
            if (!number_option(a, argv[++i], 0.0, 1e9, "its frame count is a 64-bit integer", &o->queue_ms))
                return false;
        }
        else if (!std::strcmp(a, "--ring-seconds")) {
            if (!number_option(a, argv[++i], 0.0, 1e9, "the ring's frames are rounded up to a power of two in 64 bits",
                               &o->ring_seconds))
                return false;
        }
        else if (!std::strcmp(a, "--limit-dbfs")) o->limit_dbfs = std::atof(argv[++i]);
        else if (!std::strcmp(a, "--ramp-ms")) {
            if (!number_option(a, argv[++i], 0.0, 5e6, "its frame count is a 32-bit integer at up to 768 kHz",
                               &o->ramp_ms))
                return false;
        }
        else if (!std::strcmp(a, "--rt-priority")) {
            const double v = std::strtod(argv[++i], nullptr);  // not std::atoi: undefined on overflow
            if (!(v >= 0 && v <= 99)) return false;
            o->rt_priority = static_cast<uint32_t>(v);
        }"""),
])

patch("gateway/src/main.cpp", [
    ("""#include <cstdlib>""", """#include <cmath>
#include <cstdlib>"""),
    ("""        else if (a == "--port" && i + 1 < argc) port = std::atoi(argv[++i]);
        else if (a == "--fps" && i + 1 < argc) fps = std::atof(argv[++i]);""",
     """        else if (a == "--port" && i + 1 < argc) {
            // std::strtol, not std::atoi, which is undefined on overflow; a port the server cannot take is refused by it
            const long v = std::strtol(argv[++i], nullptr, 10);
            if (v < INT_MIN || v > INT_MAX) {
                std::printf("--port %s: not a port\\n", argv[i]);
                return 2;
            }
            port = static_cast<int>(v);
        }
        else if (a == "--fps" && i + 1 < argc) {
            fps = std::atof(argv[++i]);
            if (std::isinf(fps)) {  // a pass period of 0: the loop would spin (NaN and fps <= 0 take 30, gw_init)
                std::printf("--fps %s: the passes per second must be finite\\n", argv[i]);
                return 2;
            }
        }"""),
])
# INT_MIN and INT_MAX
p = ROOT / "gateway/src/main.cpp"
s = p.read_text(encoding="utf-8")
if "#include <climits>" not in s:
    nl = "\r\n" if "\r\n" in s else "\n"
    s = s.replace("#include <cmath>" + nl, "#include <climits>" + nl + "#include <cmath>" + nl, 1)
    p.write_text(s, encoding="utf-8", newline="")
    print("patched gateway/src/main.cpp: <climits>")

patch("launcher/launcher.cpp", [
    ("""            o->port = std::atoi(argv[++i]);
            if (o->port <= 0 || o->port > 65535) {""",
     """            const long v = std::strtol(argv[++i], nullptr, 10);  // not std::atoi: undefined on overflow
            o->port = v >= 0 && v <= 65535 ? static_cast<int>(v) : 0;
            if (o->port <= 0 || o->port > 65535) {"""),
])
