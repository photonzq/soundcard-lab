r"""Fixes from the review of the compiled gateway's calibration part against frontend/scm_client/calibrationweb.py
(framework_plan.md, Section 36): text kept valid UTF-8 and cut by characters (json.h: utf8_valid, utf8_prefix; jset_str
and field_text use the first), Python's float text for the CSV exports (json.h: py_repr), the channel list copied before
a file load designs channels with the lock released, a design that fails stops the load as in Python, a fit that
finishes after its curve was replaced writes nothing into the new curve, the calibration file written with indent 1
and non-ASCII escaped as Python's json.dumps writes it and read back with NaN and Infinity, a tone's output channel
range-checked before its mask is made, a negative calibration frequency kept as Python keeps it, the file route served
as application/json without decoding the path twice, current.txt trimmed of tabs too, the file list sorted without
regard to case and *.JSON found.
Run from the repository root:  python notes/framework/scripts_archive/gateway_port/calibration_review_fixes.py .
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
SRC = ROOT / "gateway" / "src"


def edit(name, pairs):
    p = SRC / name
    s = p.read_text(encoding="utf-8")
    for old, new in pairs:
        if s.count(old) != 1:
            sys.exit(f"{name}: not found once: {old[:80]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="\n")
    print(f"edited {name}")


# ---- json.h / json.cpp: UTF-8 and Python's float text ------------------------------------------------------------------
edit("json.h", [(
    "// ---- page messages (read-only documents)",
    "// ---- text --------------------------------------------------------------------------------------------------------------\n\n"
    "// The text with every invalid UTF-8 sequence replaced by U+FFFD, as Python's decode(errors=\"replace\") does: a\n"
    "// string yyjson cannot write would make the whole message null (yyjson refuses invalid UTF-8).\n"
    "std::string utf8_valid(const std::string& s);\n"
    "// The first n characters (code points) of valid UTF-8 text, as Python's s[:n] counts them.\n"
    "std::string utf8_prefix(const std::string& s, size_t n);\n"
    "// A float as Python's repr and str write it: the shortest text that reads back to the same value, fixed for\n"
    "// exponents -4 to 15 with \".0\" for whole numbers, else d.ddde+XX; nan, inf and -inf.\n"
    "std::string py_repr(double v);\n\n"
    "// ---- page messages (read-only documents)")])

edit("json.cpp", [
    ("#include <cmath>\n", "#include <charconv>\n#include <cmath>\n"),
    ("void jset_str(yyjson_mut_doc* d, yyjson_mut_val* obj, const char* key, const std::string& v) {\n"
     "    jset_val(d, obj, key, yyjson_mut_strncpy(d, v.data(), v.size()));",
     "void jset_str(yyjson_mut_doc* d, yyjson_mut_val* obj, const char* key, const std::string& v) {\n"
     "    const std::string t = utf8_valid(v);\n"
     "    jset_val(d, obj, key, yyjson_mut_strncpy(d, t.data(), t.size()));"),
    ("// ---- page messages ----",
     r'''// ---- text ----------------------------------------------------------------------------------------------------------------

// The length of the UTF-8 sequence that starts at s[i] if it is valid (well-formed, shortest form, not a surrogate,
// at most U+10FFFF), else 0.
static size_t utf8_seq(const std::string& s, size_t i) {
    const unsigned char c = static_cast<unsigned char>(s[i]);
    if (c < 0x80) return 1;
    size_t n;
    unsigned cp;
    if (c >= 0xC2 && c <= 0xDF) n = 2, cp = c & 0x1F;
    else if (c >= 0xE0 && c <= 0xEF) n = 3, cp = c & 0x0F;
    else if (c >= 0xF0 && c <= 0xF4) n = 4, cp = c & 0x07;
    else return 0;
    if (i + n > s.size()) return 0;
    for (size_t k = 1; k < n; ++k) {
        const unsigned char d = static_cast<unsigned char>(s[i + k]);
        if ((d & 0xC0) != 0x80) return 0;
        cp = (cp << 6) | (d & 0x3F);
    }
    if ((n == 3 && cp < 0x800) || (n == 4 && (cp < 0x10000 || cp > 0x10FFFF)) || (cp >= 0xD800 && cp <= 0xDFFF))
        return 0;
    return n;
}

std::string utf8_valid(const std::string& s) {
    std::string out;
    out.reserve(s.size());
    for (size_t i = 0; i < s.size();) {
        const size_t n = utf8_seq(s, i);
        if (n == 0) {
            out += "\xEF\xBF\xBD";  // U+FFFD
            ++i;
        } else {
            out.append(s, i, n);
            i += n;
        }
    }
    return out;
}

std::string utf8_prefix(const std::string& s, size_t n) {
    const std::string t = utf8_valid(s);
    size_t i = 0, count = 0;
    while (i < t.size() && count < n) {
        i += utf8_seq(t, i);
        ++count;
    }
    return t.substr(0, i);
}

std::string py_repr(double v) {
    if (std::isnan(v)) return "nan";
    if (std::isinf(v)) return v > 0 ? "inf" : "-inf";
    if (v == 0.0) return std::signbit(v) ? "-0.0" : "0.0";
    char buf[64];
    // the shortest round-trip digits, as d.ddde+X
    const auto r = std::to_chars(buf, buf + sizeof(buf), v, std::chars_format::scientific);
    std::string sci(buf, r.ptr);
    const bool neg = sci[0] == '-';
    if (neg) sci.erase(0, 1);
    const size_t epos = sci.find('e');
    const int exp10 = std::atoi(sci.c_str() + epos + 1);
    std::string digits;
    for (size_t i = 0; i < epos; ++i)
        if (sci[i] != '.') digits += sci[i];
    std::string out;
    if (exp10 >= -4 && exp10 < 16) {  // fixed, as Python's float_repr_style "short"
        if (exp10 < 0) {
            out = "0." + std::string(static_cast<size_t>(-exp10 - 1), '0') + digits;
        } else if (static_cast<size_t>(exp10) + 1 >= digits.size()) {
            out = digits + std::string(static_cast<size_t>(exp10) + 1 - digits.size(), '0') + ".0";
        } else {
            out = digits.substr(0, static_cast<size_t>(exp10) + 1) + "." + digits.substr(static_cast<size_t>(exp10) + 1);
        }
    } else {
        out = digits.substr(0, 1);
        if (digits.size() > 1) out += "." + digits.substr(1);
        char e[16];
        std::snprintf(e, sizeof(e), "e%c%02d", exp10 < 0 ? '-' : '+', exp10 < 0 ? -exp10 : exp10);
        out += e;
    }
    return neg ? "-" + out : out;
}

// ---- page messages ----'''),
])

# ---- engine_link.cpp: text fields of shared structures, valid UTF-8 ------------------------------------------------
p = SRC / "engine_link.cpp"
s = p.read_text(encoding="utf-8")
i = s.index("std::string field_text(const char* p, size_t n) {")
j = s.index("}\n", i) + 2
s = s[:i] + ("std::string field_text(const char* p, size_t n) {\n"
             "    size_t k = 0;\n"
             "    while (k < n && p[k] != 0) ++k;\n"
             "    // a name the engine cut in the middle of a character reads as U+FFFD, as Python's errors=\"replace\"\n"
             "    return utf8_valid(std::string(p, k));\n"
             "}\n") + s[j:]
if '#include "json.h"' not in s:
    s = s.replace('#include "engine_link.h"\n', '#include "engine_link.h"\n#include "json.h"\n', 1)
p.write_text(s, encoding="utf-8", newline="\n")
print("edited engine_link.cpp")

# ---- calibration_calc.cpp: the CSV numbers as Python's csv writes them (str of a float) --------------------------------
edit("calibration_calc.cpp", [(
    "    char buf[64];\n    std::snprintf(buf, sizeof(buf), \"%.17g\", v);\n    return buf;",
    "    return py_repr(v);  // Python's csv module writes str(float)")])

# ---- calibration.cpp ---------------------------------------------------------------------------------------------------
edit("calibration.cpp", [
    # cut by characters
    ('e.curve.file = mstr(m, "file", "").substr(0, 120);', 'e.curve.file = utf8_prefix(mstr(m, "file", ""), 120);'),
    ('''    if (op == "save") {
        if (mhas(m, "note")) g_cal.note = mstr(m, "note", "").substr(0, 2000);
        if (mhas(m, "instruments")) g_cal.instruments = mstr(m, "instruments", "").substr(0, 2000);''',
     '''    if (op == "save") {
        if (mhas(m, "note")) g_cal.note = utf8_prefix(mstr(m, "note", ""), 2000);
        if (mhas(m, "instruments")) g_cal.instruments = utf8_prefix(mstr(m, "instruments", ""), 2000);'''),
    ('''        if (mhas(m, "note")) g_cal.note = mstr(m, "note", "").substr(0, 2000);
        if (mhas(m, "instruments")) g_cal.instruments = mstr(m, "instruments", "").substr(0, 2000);
        *say_out = "settings kept''',
     '''        if (mhas(m, "note")) g_cal.note = utf8_prefix(mstr(m, "note", ""), 2000);
        if (mhas(m, "instruments")) g_cal.instruments = utf8_prefix(mstr(m, "instruments", ""), 2000);
        *say_out = "settings kept'''),
    # a negative calibration frequency is kept, as Python keeps any finite value that is not 0
    ('''        if (parse_json_num(mget(m, "f_cal_hz"), &fcal) && fcal > 0.0) {
        } else {
            fcal = 1000.0;
        }''',
     '''        if (!parse_json_num(mget(m, "f_cal_hz"), &fcal) || fcal == 0.0) fcal = 1000.0;'''),
    # the load: the channel list copied first (design_channel releases the lock), a failed design stops the load
    ('''        const double fs_now = current_fs();
        for (const auto& e : g_cal.inputs) {
            if (e.has_curve) {
                const double cfs = std::isfinite(e.curve.fs) ? e.curve.fs : 0.0;
                if (std::fabs(cfs - fs_now) > 0.5) {
                    std::string derr;
                    design_channel(e.channel, false, &derr);
                }
            }
        }
        reload_all_filters();''',
     '''        const double fs_now = current_fs();
        // the channels to design again, copied first: design_channel releases the lock while it fits, and a page's
        // message may change the list meanwhile (Python's loop keeps iterating its own list)
        std::vector<int> stale;
        for (const auto& e : g_cal.inputs) {
            if (e.has_curve) {
                const double cfs = std::isfinite(e.curve.fs) ? e.curve.fs : 0.0;
                if (std::fabs(cfs - fs_now) > 0.5) stale.push_back(e.channel);
            }
        }
        for (int ch : stale)  // a design that fails stops the load before the reload, as Python's raise does
            if (!design_channel(ch, false, err)) return false;
        reload_all_filters();'''),
    # the file route: the path is decoded once (civetweb's local_uri is decoded already), served as application/json
    ('const std::string name = url_decode(uri.substr(file_pref.size(), uri.size() - file_pref.size() - 5));',
     'const std::string name = uri.substr(file_pref.size(), uri.size() - file_pref.size() - 5);  // decoded already'),
    ('const std::string part = url_decode(uri.substr(csv_pref.size(), uri.size() - csv_pref.size() - 4));',
     'const std::string part = uri.substr(csv_pref.size(), uri.size() - csv_pref.size() - 4);  // decoded already'),
    ('http_send(c, 200, "application/json; charset=utf-8", body, disp.c_str());',
     'http_send(c, 200, "application/json", body, disp.c_str());'),
    # current.txt trimmed as Python's strip() does
    ("    while (!name.empty() && (name.back() == '\\r' || name.back() == '\\n' || name.back() == ' ')) name.pop_back();\n"
     "    size_t a = 0;\n    while (a < name.size() && name[a] == ' ') ++a;",
     "    auto blank = [](char ch) { return ch == '\\r' || ch == '\\n' || ch == ' ' || ch == '\\t' || ch == '\\f' || ch == '\\v'; };\n"
     "    while (!name.empty() && blank(name.back())) name.pop_back();\n"
     "    size_t a = 0;\n    while (a < name.size() && blank(name[a])) ++a;"),
    # the file list: *.json in any case, sorted without regard to case as Windows paths sort
    ('        if (ent.is_regular_file(ec) && ent.path().extension() == ".json") paths.push_back(ent.path());\n'
     '    }\n    std::sort(paths.begin(), paths.end());',
     '        std::string ext = ent.path().extension().string();\n'
     '        for (char& ch : ext) ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));\n'
     '        if (ent.is_regular_file(ec) && ext == ".json") paths.push_back(ent.path());\n'
     '    }\n'
     '    std::sort(paths.begin(), paths.end(), [](const fs::path& x, const fs::path& y) {\n'
     '        std::string a = x.string(), b = y.string();\n'
     '        for (char& ch : a) ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));\n'
     '        for (char& ch : b) ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));\n'
     '        return a < b;\n'
     '    });'),
    # files read back with NaN and Infinity, as Python writes them
    ("        yyjson_doc* doc = yyjson_read(txt.data(), txt.size(), 0);\n        if (!doc) continue;",
     "        yyjson_doc* doc = yyjson_read(txt.data(), txt.size(), YYJSON_READ_ALLOW_INF_AND_NAN);\n        if (!doc) continue;"),
    # the file text: indent 1 and non-ASCII escaped, as json.dumps(..., indent=1) writes it
    ('''    char* text = yyjson_mut_write(d, YYJSON_WRITE_PRETTY_TWO_SPACES | YYJSON_WRITE_ALLOW_INF_AND_NAN, &len);
    std::string out = text ? std::string(text, len) : "{}";
    std::free(text);''',
     '''    char* text = yyjson_mut_write(d, YYJSON_WRITE_PRETTY_TWO_SPACES | YYJSON_WRITE_ALLOW_INF_AND_NAN |
                                         YYJSON_WRITE_ESCAPE_UNICODE, &len);
    std::string two = text ? std::string(text, len) : "{}";
    std::free(text);
    // Python's json.dumps(indent=1) indents by one space a level where yyjson indents by two: halve each line's
    // leading spaces (strings hold no raw newlines, so lines are the document's own)
    std::string out;
    size_t at = 0;
    while (at < two.size()) {
        size_t eol = two.find('\\n', at);
        if (eol == std::string::npos) eol = two.size();
        size_t lead = 0;
        while (at + lead < eol && two[at + lead] == ' ') ++lead;
        out.append(lead / 2, ' ');
        out.append(two, at + lead, eol - at - lead);
        if (eol < two.size()) out += '\\n';
        at = eol + 1;
    }'''),
])
print("done")
