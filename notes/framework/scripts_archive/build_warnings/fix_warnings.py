"""Removes the build warnings of MSVC (C4723, C4456) and GCC (-Wformat-truncation, -Wclass-memaccess,
-Wmaybe-uninitialized, -Wunused-function, -Wextra's enum conditional, -Wmissing-field-initializers in the check programs)
without changing what the programs compute. Run from the repository's root."""
import re
from pathlib import Path


def load(path):
    raw = Path(path).read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), ("\r\n" if "\r\n" in raw else "\n")


def save(path, s, nl):
    Path(path).write_bytes(s.replace("\n", nl).encode("utf-8"))
    print("patched", path)


def patch(path, pairs):
    s, nl = load(path)
    for o, n in pairs:
        assert s.count(o) == 1, (path, s.count(o), o[:90])
        s = s.replace(o, n)
    save(path, s, nl)


# ---- gateway/src/filter_design.cpp: C4723 and c[17] ----
patch("gateway/src/filter_design.cpp", [
("""#include <algorithm>
#include <cmath>
#include <cstdint>
""", """#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
"""),
("""cplx cdiv(cplx a, cplx b) {""",
 """// x / +0.0 as IEEE 754 defines it, without a division the compiler can see is one by zero (MSVC's C4723): an infinity
// of x's sign, and NaN for a zero or NaN x.
static double over_zero(double x) {
    if (x == 0.0 || std::isnan(x)) return std::numeric_limits<double>::quiet_NaN();
    return std::copysign(std::numeric_limits<double>::infinity(), x);
}

cplx cdiv(cplx a, cplx b) {"""),
("""        if (abr == 0.0 && abi == 0.0) return cplx(ar / abr, ai / abi);""",
 """        if (abr == 0.0 && abi == 0.0) return cplx(over_zero(ar), over_zero(ai));  // ar / abr, ai / abi with both +0"""),
])
s, nl = load("gateway/src/filter_design.cpp")
assert s.count("    double c[17];\n    bessel_coeffs(n, c);") == 2  # both Bessel helpers
s = s.replace("    double c[17];\n    bessel_coeffs(n, c);", "    double c[17] = {};\n    bessel_coeffs(n, c);")
save("gateway/src/filter_design.cpp", s, nl)

# ---- gateway/src/main_page.cpp: enum and int in one conditional ----
patch("gateway/src/main_page.cpp", [
("""== "sample" ? PERSIST_PER_SAMPLE : 0)""", """== "sample" ? static_cast<int64_t>(PERSIST_PER_SAMPLE) : 0)"""),
("""== "seconds" ? PERSIST_SECONDS : 0)""", """== "seconds" ? static_cast<int64_t>(PERSIST_SECONDS) : 0)"""),
])

# ---- gateway/src/impedance.cpp: lower() is used on Windows only ----
patch("gateway/src/impedance.cpp", [(
"""static std::string lower(std::string s) {
    for (char& ch : s) ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
    return s;
}
""", """#ifdef _WIN32  // file names compared without case on Windows only
static std::string lower(std::string s) {
    for (char& ch : s) ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
    return s;
}
#endif
""")])

# ---- gateway/src/calibration.cpp and fra_calc.cpp: helpers nothing calls ----
patch("gateway/src/calibration.cpp", [(
"""std::string url_decode(const std::string& s) {
    std::string out;
    out.reserve(s.size());
    for (size_t i = 0; i < s.size(); ++i) {
        if (s[i] == '%' && i + 2 < s.size()) {
            char hex[3] = {s[i + 1], s[i + 2], 0};
            char* end = nullptr;
            const long v = std::strtol(hex, &end, 16);
            if (end == hex + 2) {
                out.push_back(static_cast<char>(v));
                i += 2;
                continue;
            }
        }
        out.push_back(s[i]);
    }
    return out;
}

""", "")])
patch("gateway/src/fra_calc.cpp", [(
"""void append_i32_le(std::string* s, int32_t v) { append_u32_le(s, static_cast<uint32_t>(v)); }
""", "")])

# ---- gateway/src/gw_core.cpp: "command failed: " before a reply, cut to the reply's room ----
patch("gateway/src/gw_core.cpp", [(
"""        char buf[64];
        std::snprintf(buf, sizeof(buf), "command failed: %s", r.reply);
        std::snprintf(r.reply, sizeof(r.reply), "%s", buf);""",
"""        // cut to the reply's room, as before; a copy, since the text is put in front of the reply itself
        const std::string text = std::string("command failed: ") + r.reply;
        const size_t n = text.size() < sizeof(r.reply) ? text.size() : sizeof(r.reply) - 1;
        std::memcpy(r.reply, text.data(), n);
        r.reply[n] = 0;""")])
s, _ = load("gateway/src/gw_core.cpp")
if "#include <cstring>" not in s:
    patch("gateway/src/gw_core.cpp", [("#include <cstdio>\n", "#include <cstdio>\n#include <cstring>\n")])
if "#include <string>" not in s:
    patch("gateway/src/gw_core.cpp", [("#include <cstdio>\n", "#include <cstdio>\n#include <string>\n")])

# ---- engine/src/engine_host.cpp: memset of structs with atomics; the stream mapping's name checked for its room ----
patch("engine/src/engine_host.cpp", [
("""    std::memset(h, 0, sizeof(*h));""",
 """    std::memset(static_cast<void*>(h), 0, sizeof(*h));  // all zero, atomics included, before any thread runs"""),
("""    std::memset(sl, 0, sizeof(*sl));""",
 """    std::memset(static_cast<void*>(sl), 0, sizeof(*sl));  // a free slot, used by no thread"""),
("""    char name[96];
    std::snprintf(name, sizeof(name), "%s-str-%u-%llu-%u", plat_name_prefix(), h->pid,
                  static_cast<unsigned long long>(h->start_utc_100ns), generation);""",
 """    char name[sizeof(StreamStatus::stream_mapping)];  // the name as the state record publishes it, whole
    if (std::snprintf(name, sizeof(name), "%s-str-%u-%llu-%u", plat_name_prefix(), h->pid,
                      static_cast<unsigned long long>(h->start_utc_100ns), generation) >= static_cast<int>(sizeof(name))) {
        std::snprintf(err, errlen, "the stream mapping's name is longer than %d characters",
                      static_cast<int>(sizeof(name)) - 1);
        return -1;
    }"""),
])

# ---- engine/apps/engine_main.cpp: the device list's name checked for its room ----
patch("engine/apps/engine_main.cpp", [(
"""        char dev_name[96];
        std::snprintf(dev_name, sizeof(dev_name), "%s-dev-%u-%llu", plat_name_prefix(), host.pid,
                      static_cast<unsigned long long>(host.start_utc_100ns));
        if (shm_create(&dev_map, dev_name, device_list_bytes(), err, sizeof(err))) {""",
"""        char dev_name[sizeof(host.state.devices_mapping)];  // the name as the state record publishes it, whole
        const bool fits = std::snprintf(dev_name, sizeof(dev_name), "%s-dev-%u-%llu", plat_name_prefix(), host.pid,
                                        static_cast<unsigned long long>(host.start_utc_100ns)) <
                          static_cast<int>(sizeof(dev_name));
        if (!fits) {
            std::printf("device list mapping: its name is longer than %d characters\\n",
                        static_cast<int>(sizeof(dev_name)) - 1);
        } else if (shm_create(&dev_map, dev_name, device_list_bytes(), err, sizeof(err))) {""")])

# ---- engine/src/codec_parse.cpp: room for any element name and " Volume" ----
patch("engine/src/codec_parse.cpp", [(
"""    char want[80];
    std::snprintf(want, sizeof(want), "%s Volume", element);""",
"""    char want[sizeof(CodecControl::name) + 32];  // an element's name and " Volume"; a longer one matches no control
    if (std::snprintf(want, sizeof(want), "%s Volume", element) >= static_cast<int>(sizeof(want))) return nullptr;""")])

# ---- engine/src/gen_filter.cpp: the period's buffer zeroed (GCC cannot see the loop fill it) ----
patch("engine/src/gen_filter.cpp", [(
"""    double* in = static_cast<double*>(std::malloc(static_cast<size_t>(L) * sizeof(double)));
    double* out = static_cast<double*>(std::malloc(static_cast<size_t>(L) * sizeof(double)));
    bool ok = in != nullptr && out != nullptr;""",
"""    double* in = static_cast<double*>(std::calloc(L, sizeof(double)));
    double* out = static_cast<double*>(std::malloc(static_cast<size_t>(L) * sizeof(double)));
    bool ok = in != nullptr && out != nullptr;""")])

# ---- engine/src/alsa_input_controls.cpp: a PipeWire description cut, whole characters, to leave the sentence room ----
SINK = ("PipeWire has connected the engine's input to the monitor of the output %s, so the program "
        "records that output's playback, not a microphone, and shows no input gains. This happens when "
        "the microphone's source has no available route, or when the monitor is chosen as the input. "
        "Choose an available microphone or plug one in; the program follows when one is connected.")
OTHER = ("PipeWire has connected the engine's input to %s (%s), which is not a microphone's source, so "
         "the program records that and shows no input gains. Connect the input to a microphone in the "
         "desktop's sound settings, or reopen the input.")
MESSAGE = 448  # InputSourceStatus::message
room_sink = MESSAGE - 1 - (len(SINK) - 2)
room_other = MESSAGE - 1 - (len(OTHER) - 4) - 47  # linked_class holds up to 47 characters
DESC = min(room_sink, room_other) + 1
MIC = 96 - 1 - len("the monitor of ") - len(", not a microphone") + 1
print("description room in the messages", DESC - 1, "and in the microphone's text", MIC - 1)
patch("engine/src/alsa_input_controls.cpp", [
("""bool read_file(const char* path, std::string* out, int* err) {""",
 """// src cut to at most cap - 1 bytes at a character's start, with "..." when it is cut, so that a long PipeWire description
// leaves the rest of a sentence its room.
void cut_text(char* dst, size_t cap, const char* src) {
    const size_t len = std::strlen(src);
    if (len < cap) {
        std::memcpy(dst, src, len + 1);
        return;
    }
    size_t keep = cap - 4;
    while (keep > 0 && (static_cast<unsigned char>(src[keep]) & 0xC0) == 0x80) --keep;  // not inside a character
    std::memcpy(dst, src, keep);
    std::memcpy(dst + keep, "...", 4);
}

bool read_file(const char* path, std::string* out, int* err) {"""),
("""        char msg[448];
        if (std::strcmp(g.pw.linked_class, "Audio/Sink") == 0)""",
 f"""        char msg[448];
        char desc[{DESC}];  // the description in the room the sentence leaves in the status's 448 bytes
        cut_text(desc, sizeof(desc), g.pw.linked_description);
        if (std::strcmp(g.pw.linked_class, "Audio/Sink") == 0)"""),
("""                          "Choose an available microphone or plug one in; the program follows when one is connected.",
                          g.pw.linked_description);""",
 """                          "Choose an available microphone or plug one in; the program follows when one is connected.",
                          desc);"""),
("""                          "desktop's sound settings, or reopen the input.",
                          g.pw.linked_description, g.pw.linked_class);""",
 """                          "desktop's sound settings, or reopen the input.",
                          desc, g.pw.linked_class);"""),
("""        else if (!g.pw_ok && g.pw.wrong_source)
            std::snprintf(g.mic_text, sizeof(g.mic_text), "%s%s, not a microphone",
                          std::strcmp(g.pw.linked_class, "Audio/Sink") == 0 ? "the monitor of " : "",
                          g.pw.linked_description);""",
 f"""        else if (!g.pw_ok && g.pw.wrong_source) {{
            char desc[{MIC}];  // the description in the room the text leaves in its 96 bytes
            cut_text(desc, sizeof(desc), g.pw.linked_description);
            std::snprintf(g.mic_text, sizeof(g.mic_text), "%s%s, not a microphone",
                          std::strcmp(g.pw.linked_class, "Audio/Sink") == 0 ? "the monitor of " : "", desc);
        }}"""),
])

# ---- the check programs ----
patch("gateway/checks/lockin_check.cpp", [])
s, nl = load("gateway/checks/lockin_check.cpp")
assert s.count("std::memset(&r.h, 0, sizeof(r.h));") == 2
s = s.replace("std::memset(&r.h, 0, sizeof(r.h));", "std::memset(static_cast<void*>(&r.h), 0, sizeof(r.h));")
save("gateway/checks/lockin_check.cpp", s, nl)

patch("gateway/checks/preview_check.cpp", [(
"""record(r, m, w == 0 ? BLK_SESSION_START : 0);""",
"""record(r, m, w == 0 ? static_cast<uint32_t>(BLK_SESSION_START) : 0u);""")])

patch("gateway/checks/recorder_check.cpp", [(
"""            std::snprintf(s.stream_mapping, sizeof(s.stream_mapping), "%s", i ? output.map.shm.name : input.map.shm.name);""",
"""            const char* nm = i ? output.map.shm.name : input.map.shm.name;  // short: "<prefix>-rchk-..."
            const size_t len = std::min(std::strlen(nm), sizeof(s.stream_mapping) - 1);
            std::memcpy(s.stream_mapping, nm, len);
            s.stream_mapping[len] = 0;""")])
s, _ = load("gateway/checks/recorder_check.cpp")
if "#include <algorithm>" not in s:
    patch("gateway/checks/recorder_check.cpp", [("#include <cstdio>\n", "#include <algorithm>\n#include <cstdio>\n")])

D = "notes/framework/scripts_archive/engine_diagnostics/"
s, nl = load(D + "core_checks.cpp")
assert s.count("std::memset(&cfg, 0, sizeof(cfg));") == 6
s = s.replace("std::memset(&cfg, 0, sizeof(cfg));", "std::memset(static_cast<void*>(&cfg), 0, sizeof(cfg));")
save(D + "core_checks.cpp", s, nl)

s, nl = load(D + "command_checks.cpp")
lines = s.split("\n")
for ln in (522, 548):  # the two loops whose b hid the function's own b (C4456)
    assert lines[ln - 1].strip() == "for (int b = 0; b < 10; ++b) {", (ln, lines[ln - 1])
    lines[ln - 1] = lines[ln - 1].replace("for (int b = 0; b < 10; ++b) {", "for (int blk = 0; blk < 10; ++blk) {")
save(D + "command_checks.cpp", "\n".join(lines), nl)

patch(D + "CMakeLists.txt", [(
"""function(add_engine_diagnostic name)""",
"""# The checks fill commands and settings as aggregates that name their first fields only, the rest zero by design.
if(NOT MSVC)
    add_compile_options(-Wno-missing-field-initializers)
endif()

function(add_engine_diagnostic name)""")])
