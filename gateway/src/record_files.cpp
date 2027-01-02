// What the recorder program and the gateway's side of it share (record_files.h).
#include "record_files.h"

#include "app_recorder.h"

#include <algorithm>
#include <atomic>

#include <cctype>
#include <cerrno>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <system_error>
#include <vector>

#include "impedance_calc.h"  // py_float_repr

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
static const char kSep = '\\';
#else
#include <signal.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>

#include <thread>
static const char kSep = '/';
#endif

// ---- Python's text of values ------------------------------------------------------------------------------------------

// The next code point of UTF-8 text at s[*i], advancing *i; an invalid or cut sequence gives U+FFFD for the bytes
// that cannot start or continue a character, as Python's errors="replace" does (one replacement per maximal part).
static uint32_t next_code_point(const unsigned char* s, size_t n, size_t* i) {
    unsigned char c = s[*i];
    if (c < 0x80) {
        ++*i;
        return c;
    }
    int len = 0;
    uint32_t cp = 0, lo = 0x80, hi = 0xBF;
    if (c >= 0xC2 && c <= 0xDF) {
        len = 2;
        cp = c & 0x1F;
    } else if (c >= 0xE0 && c <= 0xEF) {
        len = 3;
        cp = c & 0x0F;
        if (c == 0xE0) lo = 0xA0;
        if (c == 0xED) hi = 0x9F;
    } else if (c >= 0xF0 && c <= 0xF4) {
        len = 4;
        cp = c & 0x07;
        if (c == 0xF0) lo = 0x90;
        if (c == 0xF4) hi = 0x8F;
    } else {
        ++*i;
        return 0xFFFD;
    }
    size_t j = *i + 1;
    for (int k = 1; k < len; ++k, ++j) {
        unsigned char b = j < n ? s[j] : 0;
        uint32_t a = k == 1 ? lo : 0x80, z = k == 1 ? hi : 0xBF;
        if (j >= n || b < a || b > z) {
            *i = j;
            return 0xFFFD;
        }
        cp = (cp << 6) | (b & 0x3F);
    }
    *i = j;
    return cp;
}

static void put_utf8(uint32_t cp, std::string* out) {
    if (cp < 0x80) {
        *out += static_cast<char>(cp);
    } else if (cp < 0x800) {
        *out += static_cast<char>(0xC0 | (cp >> 6));
        *out += static_cast<char>(0x80 | (cp & 0x3F));
    } else if (cp < 0x10000) {
        *out += static_cast<char>(0xE0 | (cp >> 12));
        *out += static_cast<char>(0x80 | ((cp >> 6) & 0x3F));
        *out += static_cast<char>(0x80 | (cp & 0x3F));
    } else {
        *out += static_cast<char>(0xF0 | (cp >> 18));
        *out += static_cast<char>(0x80 | ((cp >> 12) & 0x3F));
        *out += static_cast<char>(0x80 | ((cp >> 6) & 0x3F));
        *out += static_cast<char>(0x80 | (cp & 0x3F));
    }
}

std::string utf8_replace(const char* p, size_t n) {
    size_t k = 0;
    while (k < n && p[k] != 0) ++k;
    std::string out;
    const unsigned char* s = reinterpret_cast<const unsigned char*>(p);
    for (size_t i = 0; i < k;) put_utf8(next_code_point(s, k, &i), &out);
    return out;
}

// A string as json.dumps writes it with ensure_ascii: everything outside space..tilde escaped.
static void json_str(const char* p, size_t n, std::string* out) {
    *out += '"';
    const unsigned char* s = reinterpret_cast<const unsigned char*>(p);
    char buf[16];
    for (size_t i = 0; i < n;) {
        uint32_t cp = next_code_point(s, n, &i);
        if (cp == '"') *out += "\\\"";
        else if (cp == '\\') *out += "\\\\";
        else if (cp == '\n') *out += "\\n";
        else if (cp == '\r') *out += "\\r";
        else if (cp == '\t') *out += "\\t";
        else if (cp == '\b') *out += "\\b";
        else if (cp == '\f') *out += "\\f";
        else if (cp >= 0x20 && cp <= 0x7E) *out += static_cast<char>(cp);
        else if (cp >= 0x10000) {
            uint32_t v = cp - 0x10000;
            std::snprintf(buf, sizeof(buf), "\\u%04x\\u%04x", 0xD800 + (v >> 10), 0xDC00 + (v & 0x3FF));
            *out += buf;
        } else {
            std::snprintf(buf, sizeof(buf), "\\u%04x", cp);
            *out += buf;
        }
    }
    *out += '"';
}

static void dump(yyjson_mut_val* v, int indent, int level, std::string* out) {
    if (v == nullptr || yyjson_mut_is_null(v)) {
        *out += "null";
    } else if (yyjson_mut_is_bool(v)) {
        *out += yyjson_mut_get_bool(v) ? "true" : "false";
    } else if (yyjson_mut_is_uint(v)) {
        *out += std::to_string(yyjson_mut_get_uint(v));
    } else if (yyjson_mut_is_sint(v)) {
        *out += std::to_string(yyjson_mut_get_sint(v));
    } else if (yyjson_mut_is_real(v)) {
        double x = yyjson_mut_get_real(v);
        if (std::isnan(x)) *out += "NaN";
        else if (std::isinf(x)) *out += x < 0 ? "-Infinity" : "Infinity";
        else *out += py_float_repr(x);
    } else if (yyjson_mut_is_str(v)) {
        json_str(yyjson_mut_get_str(v), yyjson_mut_get_len(v), out);
    } else if (yyjson_mut_is_arr(v) || yyjson_mut_is_obj(v)) {
        bool obj = yyjson_mut_is_obj(v);
        size_t n = obj ? yyjson_mut_obj_size(v) : yyjson_mut_arr_size(v);
        *out += obj ? '{' : '[';
        if (n == 0) {
            *out += obj ? '}' : ']';
            return;
        }
        std::string inner = indent >= 0 ? "\n" + std::string(static_cast<size_t>(indent * (level + 1)), ' ') : "";
        const char* sep = indent >= 0 ? "," : ", ";
        size_t i = 0;
        if (obj) {
            yyjson_mut_obj_iter it = yyjson_mut_obj_iter_with(v);
            yyjson_mut_val* k;
            while ((k = yyjson_mut_obj_iter_next(&it)) != nullptr) {
                if (i++) *out += sep;
                *out += inner;
                json_str(yyjson_mut_get_str(k), yyjson_mut_get_len(k), out);
                *out += ": ";
                dump(yyjson_mut_obj_iter_get_val(k), indent, level + 1, out);
            }
        } else {
            yyjson_mut_arr_iter it = yyjson_mut_arr_iter_with(v);
            yyjson_mut_val* e;
            while ((e = yyjson_mut_arr_iter_next(&it)) != nullptr) {
                if (i++) *out += sep;
                *out += inner;
                dump(e, indent, level + 1, out);
            }
        }
        if (indent >= 0) *out += "\n" + std::string(static_cast<size_t>(indent * level), ' ');
        *out += obj ? '}' : ']';
    } else {
        *out += "null";
    }
}

std::string py_json(yyjson_mut_val* v, int indent) {
    std::string out;
    dump(v, indent, 0, &out);
    return out;
}

std::string py_repr_str(const std::string& s) {
    bool sq = s.find('\'') != std::string::npos, dq = s.find('"') != std::string::npos;
    char q = sq && !dq ? '"' : '\'';
    std::string out(1, q);
    char buf[8];
    for (unsigned char c : s) {
        if (c == '\\') out += "\\\\";
        else if (c == static_cast<unsigned char>(q)) {
            out += '\\';
            out += static_cast<char>(c);
        } else if (c == '\n') out += "\\n";
        else if (c == '\r') out += "\\r";
        else if (c == '\t') out += "\\t";
        else if (c < 0x20 || c == 0x7F) {
            std::snprintf(buf, sizeof(buf), "\\x%02x", c);
            out += buf;
        } else {
            out += static_cast<char>(c);  // printable text, also beyond ASCII
        }
    }
    out += q;
    return out;
}

std::string py_repr(yyjson_mut_val* v) {
    if (v == nullptr || yyjson_mut_is_null(v)) return "None";
    if (yyjson_mut_is_bool(v)) return yyjson_mut_get_bool(v) ? "True" : "False";
    if (yyjson_mut_is_uint(v)) return std::to_string(yyjson_mut_get_uint(v));
    if (yyjson_mut_is_sint(v)) return std::to_string(yyjson_mut_get_sint(v));
    if (yyjson_mut_is_real(v)) return py_float_repr(yyjson_mut_get_real(v));
    if (yyjson_mut_is_str(v)) return py_repr_str(std::string(yyjson_mut_get_str(v), yyjson_mut_get_len(v)));
    std::string out;
    if (yyjson_mut_is_obj(v)) {
        out = "{";
        yyjson_mut_obj_iter it = yyjson_mut_obj_iter_with(v);
        yyjson_mut_val* k;
        size_t i = 0;
        while ((k = yyjson_mut_obj_iter_next(&it)) != nullptr) {
            if (i++) out += ", ";
            out += py_repr_str(std::string(yyjson_mut_get_str(k), yyjson_mut_get_len(k)));
            out += ": ";
            out += py_repr(yyjson_mut_obj_iter_get_val(k));
        }
        return out + "}";
    }
    out = "[";
    yyjson_mut_arr_iter it = yyjson_mut_arr_iter_with(v);
    yyjson_mut_val* e;
    size_t i = 0;
    while ((e = yyjson_mut_arr_iter_next(&it)) != nullptr) {
        if (i++) out += ", ";
        out += py_repr(e);
    }
    return out + "]";
}

std::string py_str(yyjson_val* v) {
    if (v == nullptr || yyjson_is_null(v)) return "None";
    if (yyjson_is_bool(v)) return yyjson_get_bool(v) ? "True" : "False";
    if (yyjson_is_uint(v)) return std::to_string(yyjson_get_uint(v));
    if (yyjson_is_sint(v)) return std::to_string(yyjson_get_sint(v));
    if (yyjson_is_real(v)) return py_float_repr(yyjson_get_real(v));
    if (yyjson_is_str(v)) return std::string(yyjson_get_str(v), yyjson_get_len(v));
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    std::string s = py_repr(yyjson_val_mut_copy(d, v));
    yyjson_mut_doc_free(d);
    return s;
}

std::string py_format_g(double v, int prec) {
    if (std::isnan(v)) return "nan";
    if (std::isinf(v)) return v < 0 ? "-inf" : "inf";
    char buf[64];
    std::snprintf(buf, sizeof(buf), "%.*g", prec, v);
    return buf;
}

static bool is_space(char c) { return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\v' || c == '\f'; }

static std::string strip(const std::string& s) {
    size_t a = 0, b = s.size();
    while (a < b && is_space(s[a])) ++a;
    while (b > a && is_space(s[b - 1])) --b;
    return s.substr(a, b - a);
}

static bool lower_is(const std::string& s, const char* w) {
    if (s.size() != std::strlen(w)) return false;
    for (size_t i = 0; i < s.size(); ++i)
        if (std::tolower(static_cast<unsigned char>(s[i])) != w[i]) return false;
    return true;
}

// Digits with single underscores between them (Python's numeric literals); appends the digits to *out.
static bool digit_run(const std::string& s, size_t* i, std::string* out) {
    size_t start = *i;
    while (*i < s.size()) {
        char c = s[*i];
        if (std::isdigit(static_cast<unsigned char>(c))) {
            *out += c;
            ++*i;
        } else if (c == '_' && *i > start && *i + 1 < s.size() &&
                   std::isdigit(static_cast<unsigned char>(s[*i - 1])) &&
                   std::isdigit(static_cast<unsigned char>(s[*i + 1]))) {
            ++*i;
        } else {
            break;
        }
    }
    return *i > start;
}

bool py_float_text(const std::string& s0, double* out) {
    std::string s = strip(s0);
    if (s.empty()) return false;
    size_t i = 0;
    std::string t;
    if (s[0] == '+' || s[0] == '-') t += s[i++];
    std::string rest = s.substr(i);
    if (lower_is(rest, "inf") || lower_is(rest, "infinity")) {
        *out = t == "-" ? -INFINITY : INFINITY;
        return true;
    }
    if (lower_is(rest, "nan")) {
        *out = NAN;
        return true;
    }
    bool ip = digit_run(s, &i, &t), fp = false;
    if (i < s.size() && s[i] == '.') {
        t += '.';
        ++i;
        fp = digit_run(s, &i, &t);
    }
    if (!ip && !fp) return false;
    if (i < s.size() && (s[i] == 'e' || s[i] == 'E')) {
        t += 'e';
        ++i;
        if (i < s.size() && (s[i] == '+' || s[i] == '-')) t += s[i++];
        if (!digit_run(s, &i, &t)) return false;
    }
    if (i != s.size()) return false;
    *out = std::strtod(t.c_str(), nullptr);
    return true;
}

bool py_float_of(yyjson_val* v, double* out) {
    if (v == nullptr) return false;
    if (yyjson_is_bool(v)) {
        *out = yyjson_get_bool(v) ? 1.0 : 0.0;
        return true;
    }
    if (yyjson_is_num(v)) {
        *out = yyjson_get_num(v);
        return true;
    }
    if (yyjson_is_str(v)) return py_float_text(std::string(yyjson_get_str(v), yyjson_get_len(v)), out);
    return false;
}

bool py_int_of(yyjson_val* v, int64_t* out) {
    if (v == nullptr) return false;
    if (yyjson_is_bool(v)) {
        *out = yyjson_get_bool(v) ? 1 : 0;
        return true;
    }
    if (yyjson_is_uint(v)) {
        *out = static_cast<int64_t>(yyjson_get_uint(v));
        return true;
    }
    if (yyjson_is_sint(v)) {
        *out = yyjson_get_sint(v);
        return true;
    }
    if (yyjson_is_real(v)) {
        double x = yyjson_get_real(v);
        if (!std::isfinite(x)) return false;
        *out = static_cast<int64_t>(std::trunc(x));
        return true;
    }
    if (yyjson_is_str(v)) {
        std::string s = strip(std::string(yyjson_get_str(v), yyjson_get_len(v)));
        size_t i = 0;
        std::string t;
        if (!s.empty() && (s[0] == '+' || s[0] == '-')) t += s[i++];
        if (!digit_run(s, &i, &t) || i != s.size()) return false;
        *out = std::strtoll(t.c_str(), nullptr, 10);
        return true;
    }
    return false;
}

// ---- paths as pathlib gives them ------------------------------------------------------------------------------------

static bool is_sep(char c) {
#ifdef _WIN32
    return c == '\\' || c == '/';
#else
    return c == '/';
#endif
}

std::string py_path(const std::string& p0) {
    if (p0.empty()) return ".";
    std::string p = p0, drive, root;
    size_t i = 0;
#ifdef _WIN32
    for (char& c : p)
        if (c == '/') c = '\\';
    if (p.size() >= 2 && p[1] == ':' && std::isalpha(static_cast<unsigned char>(p[0]))) {
        drive = p.substr(0, 2);
        i = 2;
    } else if (p.size() >= 2 && p[0] == '\\' && p[1] == '\\' && (p.size() == 2 || p[2] != '\\')) {
        // \\server\share: the drive of a UNC path
        size_t a = p.find('\\', 2);
        size_t b = a == std::string::npos ? std::string::npos : p.find('\\', a + 1);
        drive = p.substr(0, b);
        i = b == std::string::npos ? p.size() : b;
        if (a != std::string::npos) root = "\\";
    }
    if (i < p.size() && p[i] == '\\') root = "\\";
#else
    if (p[0] == '/') root = p.size() >= 2 && p[1] == '/' && (p.size() == 2 || p[2] != '/') ? "//" : "/";
#endif
    std::vector<std::string> parts;
    std::string cur;
    for (; i <= p.size(); ++i) {
        if (i == p.size() || p[i] == kSep) {
            if (!cur.empty() && cur != ".") parts.push_back(cur);
            cur.clear();
        } else {
            cur += p[i];
        }
    }
    std::string out = drive + root;
    for (size_t k = 0; k < parts.size(); ++k) {
        if (k) out += kSep;
        out += parts[k];
    }
    return out.empty() ? "." : out;
}

static bool is_absolute_like(const std::string& name) {
    if (name.empty()) return false;
#ifdef _WIN32
    if (name.size() >= 2 && name[1] == ':') return true;
#endif
    return is_sep(name[0]);
}

std::string path_join(const std::string& dir, const std::string& name) {
    if (is_absolute_like(name)) return py_path(name);
    std::string d = py_path(dir);
    if (d == ".") return py_path(name);
    return py_path(d + kSep + name);
}

// A normalised path as its prefix (drive and root) and its parts, as pathlib splits it.
static void split_path(const std::string& p, std::string* prefix, std::vector<std::string>* parts) {
    size_t i = 0;
#ifdef _WIN32
    if (p.size() >= 2 && p[1] == ':') {
        i = 2;
    } else if (p.size() >= 2 && p[0] == '\\' && p[1] == '\\') {
        size_t a = p.find('\\', 2);
        size_t b = a == std::string::npos ? std::string::npos : p.find('\\', a + 1);
        i = b == std::string::npos ? p.size() : b;
    }
#endif
    while (i < p.size() && p[i] == kSep) ++i;
    *prefix = p.substr(0, i);
    parts->clear();
    std::string cur;
    for (size_t k = i; k <= p.size(); ++k) {
        if (k == p.size() || p[k] == kSep) {
            if (!cur.empty()) parts->push_back(cur);
            cur.clear();
        } else {
            cur += p[k];
        }
    }
}

std::string path_name(const std::string& p0) {
    std::string prefix;
    std::vector<std::string> parts;
    split_path(py_path(p0), &prefix, &parts);
    if (parts.empty() || (parts.size() == 1 && parts[0] == ".")) return "";
    return parts.back();
}

std::string path_parent(const std::string& p0) {
    std::string p = py_path(p0), prefix;
    std::vector<std::string> parts;
    split_path(p, &prefix, &parts);
    if (parts.empty() || (parts.size() == 1 && parts[0] == ".")) return p;
    std::string out = prefix;
    for (size_t k = 0; k + 1 < parts.size(); ++k) {
        if (k) out += kSep;
        out += parts[k];
    }
    return out.empty() ? "." : out;
}

static size_t suffix_at(const std::string& name) {
    size_t i = name.rfind('.');
    if (i == std::string::npos || i == 0 || i + 1 >= name.size()) return std::string::npos;
    return i;
}

std::string path_stem(const std::string& p) {
    std::string n = path_name(p);
    size_t i = suffix_at(n);
    return i == std::string::npos ? n : n.substr(0, i);
}

std::string path_with_suffix(const std::string& p, const char* suffix) {
    return path_join(path_parent(p), path_stem(p) + suffix);
}

std::filesystem::path fs_path(const std::string& utf8) {
    return std::filesystem::path(std::u8string(reinterpret_cast<const char8_t*>(utf8.data()), utf8.size()));
}

std::string fs_text(const std::filesystem::path& p) {
    std::u8string s = p.u8string();
    return std::string(reinterpret_cast<const char*>(s.data()), s.size());
}

bool path_exists(const std::string& p) {
    std::error_code ec;
    return std::filesystem::exists(fs_path(p), ec);
}

bool path_is_dir(const std::string& p) {
    std::error_code ec;
    return std::filesystem::is_directory(fs_path(p), ec);
}

bool path_is_file(const std::string& p) {
    std::error_code ec;
    return std::filesystem::is_regular_file(fs_path(p), ec);
}

void path_unlink(const std::string& p) {
    std::error_code ec;
    std::filesystem::remove(fs_path(p), ec);
}

#ifdef _WIN32
static std::wstring wide(const std::string& s) {
    if (s.empty()) return std::wstring();
    int n = MultiByteToWideChar(CP_UTF8, 0, s.data(), static_cast<int>(s.size()), nullptr, 0);
    std::wstring w(static_cast<size_t>(n), L'\0');
    MultiByteToWideChar(CP_UTF8, 0, s.data(), static_cast<int>(s.size()), &w[0], n);
    return w;
}

static std::string narrow(const wchar_t* w, size_t len) {
    if (len == 0) return std::string();
    int n = WideCharToMultiByte(CP_UTF8, 0, w, static_cast<int>(len), nullptr, 0, nullptr, nullptr);
    std::string s(static_cast<size_t>(n), '\0');
    WideCharToMultiByte(CP_UTF8, 0, w, static_cast<int>(len), &s[0], n, nullptr, nullptr);
    return s;
}
#endif

std::string py_oserror(int code, const std::string& path) {
    char head[48];
#ifdef _WIN32
    // Python's text of a Windows error: FormatMessage's text without its trailing spaces, line ends and dots.
    wchar_t* msg = nullptr;
    DWORD n = FormatMessageW(FORMAT_MESSAGE_ALLOCATE_BUFFER | FORMAT_MESSAGE_FROM_SYSTEM | FORMAT_MESSAGE_IGNORE_INSERTS,
                             nullptr, static_cast<DWORD>(code), MAKELANGID(LANG_NEUTRAL, SUBLANG_DEFAULT),
                             reinterpret_cast<wchar_t*>(&msg), 0, nullptr);
    std::string text;
    if (n > 0 && msg != nullptr) {
        size_t len = n;
        while (len > 0 && (msg[len - 1] <= L' ' || msg[len - 1] == L'.')) --len;
        text = narrow(msg, len);
    }
    if (msg != nullptr) LocalFree(msg);
    std::snprintf(head, sizeof(head), "[WinError %d] ", code);
#else
    std::string text = std::strerror(code);
    std::snprintf(head, sizeof(head), "[Errno %d] ", code);
#endif
    std::string out = head + text;
    if (!path.empty()) out += ": " + py_repr_str(path);
    return out;
}

// os.mkdir: 0 or the system's error code.
static int mkdir_one(const std::string& p) {
#ifdef _WIN32
    if (CreateDirectoryW(wide(p).c_str(), nullptr)) return 0;
    return static_cast<int>(GetLastError());
#else
    if (::mkdir(p.c_str(), 0777) == 0) return 0;
    return errno;
#endif
}

static bool not_found(int code) {
#ifdef _WIN32
    return code == ERROR_FILE_NOT_FOUND || code == ERROR_PATH_NOT_FOUND;
#else
    return code == ENOENT;
#endif
}

// Path.mkdir as pathlib does it: try the folder, make its parents when they are missing, then try again.
static bool mkdir_parents(const std::string& p, bool exist_ok, std::string* err) {
    int code = mkdir_one(p);
    if (code == 0) return true;
    if (not_found(code)) {
        std::string parent = path_parent(p);
        if (parent == py_path(p)) {
            *err = py_oserror(code, py_path(p));
            return false;
        }
        if (!mkdir_parents(parent, true, err)) return false;
        return mkdir_parents(p, exist_ok, err);
    }
    if (exist_ok && path_is_dir(p)) return true;
    *err = py_oserror(code, py_path(p));
    return false;
}

bool make_dirs(const std::string& p, std::string* err) { return mkdir_parents(py_path(p), true, err); }

static std::FILE* open_file(const std::string& path, const char* mode) {
#ifdef _WIN32
    return _wfopen(wide(path).c_str(), wide(mode).c_str());
#else
    return std::fopen(path.c_str(), mode);
#endif
}

bool write_text(const std::string& path, const std::string& text, std::string* err) {
    std::string t;
#ifdef _WIN32
    t.reserve(text.size() + text.size() / 16);
    for (char c : text) {
        if (c == '\n') t += '\r';
        t += c;
    }
#else
    t = text;
#endif
    std::FILE* f = open_file(path, "wb");
    if (f == nullptr) {
        if (err) *err = py_oserror(errno, path);
        return false;
    }
    bool ok = std::fwrite(t.data(), 1, t.size(), f) == t.size();
    if (std::fclose(f) != 0) ok = false;
    if (!ok && err) *err = py_oserror(errno, path);
    return ok;
}

bool read_file(const std::string& path, std::string* out) {
#ifdef _WIN32
    // Readers can finish with the old file open while the recorder replaces a status or sidecar.
    const HANDLE f = CreateFileW(wide(path).c_str(), GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
                                 nullptr, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (f == INVALID_HANDLE_VALUE) return false;
    out->clear();
    char buf[65536];
    DWORD n = 0;
    BOOL ok;
    while ((ok = ReadFile(f, buf, sizeof(buf), &n, nullptr)) && n) out->append(buf, n);
    CloseHandle(f);
    return ok != FALSE;
#else
    std::FILE* f = open_file(path, "rb");
    if (f == nullptr) return false;
    out->clear();
    char buf[65536];
    size_t n;
    while ((n = std::fread(buf, 1, sizeof(buf), f)) > 0) out->append(buf, n);
    bool ok = std::ferror(f) == 0;
    std::fclose(f);
    return ok;
#endif
}

bool replace_file(const std::string& src, const std::string& dst, std::string* err) {
#ifdef _WIN32
    if (MoveFileExW(wide(src).c_str(), wide(dst).c_str(), MOVEFILE_REPLACE_EXISTING)) return true;
    if (err) *err = py_oserror(static_cast<int>(GetLastError()), src);
    return false;
#else
    if (std::rename(src.c_str(), dst.c_str()) == 0) return true;
    if (err) *err = py_oserror(errno, src);
    return false;
#endif
}

// ---- the recorder's folders, stop event and process -------------------------------------------------------------------

static bool env_text(const char* name, std::string* out) {
#ifdef _WIN32
    const wchar_t* v = _wgetenv(wide(name).c_str());
    if (v == nullptr) return false;
    *out = narrow(v, std::wcslen(v));
    return true;
#else
    const char* v = std::getenv(name);
    if (v == nullptr) return false;
    *out = v;
    return true;
#endif
}

std::string home_dir() {
    std::string h;
#ifdef _WIN32
    if (env_text("USERPROFILE", &h)) return h;
    std::string d, p;
    if (env_text("HOMEPATH", &p)) {
        env_text("HOMEDRIVE", &d);
        return d + p;
    }
    return ".";
#else
    if (env_text("HOME", &h)) return h;
    return ".";
#endif
}

std::string recorder_registry() {
    std::string base;
#ifdef _WIN32
    if (!env_text("LOCALAPPDATA", &base)) base = py_path(home_dir());
#else
    if (!env_text("XDG_RUNTIME_DIR", &base) || base.empty()) base = path_join(path_join(home_dir(), ".local"), "state");
#endif
    return path_join(base, "soundcard-recorder");
}

// The data folder that the gateway's --data-dir names (main.cpp), or the check programs' own (check_data_dir.cpp, set
// before main), set once at start before any thread reads it; empty while none is named. A function's static, so that
// a setter called from another file's static initialisation finds it made.
static std::string& data_dir_named() {
    static std::string dir;
    return dir;
}

void recorder_set_default_dir(const std::string& dir) { data_dir_named() = dir; }

std::string recorder_default_dir() {
    const std::string& named = data_dir_named();
    return named.empty() ? path_join(home_dir(), "soundcard-recordings") : named;
}

std::string rec_log_reason(const std::string& text) {
    std::string last;
    size_t at = 0;
    while (at < text.size()) {
        size_t nl = text.find('\n', at);
        if (nl == std::string::npos) nl = text.size();
        std::string ln = text.substr(at, nl - at);
        at = nl + 1;
        const size_t a = ln.find_first_not_of(" \t\r"), b = ln.find_last_not_of(" \t\r");
        if (a == std::string::npos) continue;
        ln = ln.substr(a, b - a + 1);
        if (ln.rfind("crash: ", 0) == 0) return ln;  // the report's first line names the crash
        last = ln;
    }
    return last;
}

bool rec_disarm(int64_t pid, std::string* err) {
    const auto doc = pid > 0 ? rec_read_json(path_join(recorder_registry(), std::to_string(pid) + ".json"))
                             : RecordJson(nullptr, yyjson_doc_free);
    yyjson_val* root = yyjson_doc_get_root(doc.get());
    const char* dir = yyjson_get_str(yyjson_obj_get(root, "dir"));
    const char* name = yyjson_get_str(yyjson_obj_get(root, "name"));
    if (dir == nullptr || name == nullptr || !rec_valid_name(name)) {
        *err = "no recorder with process " + std::to_string(pid);
        return false;
    }
    return write_text(path_join(dir, std::string(name) + ".disarm"), "disarm\n", err);
}

bool rec_valid_name(const std::string& name) {
    if (name.empty() || name.size() > 64 || name == "." || name == "..") return false;
    for (char c : name)
        if (!((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') ||
              c == '.' || c == '_' || c == '-')) return false;
    return true;
}

RecordJson rec_read_json(const std::string& path) {
    std::string text;
    if (!read_file(path, &text)) return RecordJson(nullptr, yyjson_doc_free);
    return RecordJson(yyjson_read(text.data(), text.size(), 0), yyjson_doc_free);
}

bool rec_file_parts(const std::string& file, std::string* name, std::string* stream, std::string* ext) {
    // a stream's normalized copy, NAME_STREAM.norm.wav (framework_plan.md, Section 164.4), before its plain WAV
    for (const char* suffix :
         {".status.json", ".log", ".stop", ".f32", ".blocks", ".json", ".norm.wav", ".wav", ".h5"}) {
        const size_t n = std::strlen(suffix);
        if (!file.ends_with(suffix)) continue;
        *ext = suffix;
        *name = file.substr(0, file.size() - n);
        stream->clear();
        if (*ext != ".status.json" && *ext != ".log" && *ext != ".stop") {
            for (const char* direction : {"input", "output", "filtered"}) {
                const std::string marker = "_" + std::string(direction);
                if (!name->ends_with(marker)) continue;
                name->resize(name->size() - marker.size());
                *stream = direction;
                break;
            }
            if (stream->empty()) return false;
        }
        return rec_valid_name(*name);
    }
    return false;
}

std::string rec_local_file(const std::string& folder, const std::string& file) {
    if (file.empty() || file == "." || file == ".." || file.find_first_of("/\\:") != file.npos) return "";
    const auto in = fs_path(path_join(folder, file));
    std::error_code ec;
    const auto base = std::filesystem::weakly_canonical(fs_path(folder), ec);
    if (ec) return "";
    const auto path = std::filesystem::weakly_canonical(in, ec);
    return !ec && path.parent_path() == base ? fs_text(path) : "";
}

bool rec_data_folder_part(const std::string& p) {
    if (p.empty() || p.size() > 120 || p == "." || p == "..") return false;
    if (p.front() == ' ' || p.back() == ' ' || p.back() == '.') return false;
    for (unsigned char c : p)
        if (!((c < 0x80 && std::isalnum(c)) || c == ' ' || c == '.' || c == '-' || c == '_')) return false;
    return true;
}

bool rec_data_reserved(const std::string& top) {
    std::string t;
    for (char c : top) t += static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    for (const char* r : {"snapshots", "presets", "calibration", "impedance_sets", "lockin_history", "meters_log"})
        if (t == r) return true;
    return false;
}

std::string rec_data_file(const std::string& folder, const std::string& rel) {
    std::vector<std::string> parts;
    size_t start = 0;
    for (size_t i = 0; i <= rel.size(); ++i)
        if (i == rel.size() || rel[i] == '/' || rel[i] == '\\') {
            parts.push_back(rel.substr(start, i - start));
            start = i + 1;
        }
    if (parts.size() == 1) return rec_local_file(folder, rel);  // a file of the data folder itself, as always
    if (parts.size() > 9) return "";
    for (size_t i = 0; i + 1 < parts.size(); ++i)
        if (!rec_data_folder_part(parts[i])) return "";
    // the folders, followed through any link, must stay inside the data folder (compared part by part, without regard
    // to case on Windows, as its file systems compare names)
    std::error_code ec;
    const auto base = std::filesystem::weakly_canonical(fs_path(folder), ec);
    if (ec) return "";
    auto dir = fs_path(folder);
    for (size_t i = 0; i + 1 < parts.size(); ++i) dir /= fs_path(parts[i]);
    dir = std::filesystem::weakly_canonical(dir, ec);
    if (ec) return "";
    auto key = [](const std::filesystem::path& p) {
        std::vector<std::string> out;
        for (const auto& part : p) {
            std::string s = fs_text(part);
#ifdef _WIN32
            for (char& c : s) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
            if (s == "/") s = "\\";
#endif
            out.push_back(s);
        }
        return out;
    };
    const auto b = key(base), q = key(dir);
    if (q.size() <= b.size() || !std::equal(b.begin(), b.end(), q.begin())) return "";
    return rec_local_file(fs_text(dir), parts.back());
}

uint32_t own_process_id() {
#ifdef _WIN32
    return static_cast<uint32_t>(GetCurrentProcessId());
#else
    return static_cast<uint32_t>(getpid());
#endif
}

bool process_alive(int64_t pid) {
#ifdef _WIN32
    HANDLE h = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, static_cast<DWORD>(pid));
    if (h == nullptr) return false;
    DWORD code = 0;
    BOOL ok = GetExitCodeProcess(h, &code);
    CloseHandle(h);
    return ok && code == STILL_ACTIVE;
#else
    return kill(static_cast<pid_t>(pid), 0) == 0;
#endif
}

#ifdef _WIN32
static std::wstring stop_event_name(int64_t pid) {
    char name[64];
    std::snprintf(name, sizeof(name), "Local\\scm-rec-stop-%lld", static_cast<long long>(pid));
    return wide(name);
}
#endif

#ifndef _WIN32
// Linux: the handles of the stop and of a child process, told apart by their kind.
namespace {
struct PosixHandle {
    int kind;  // 1: the recorder's stop, 2: a child process, 3: the app's recorder (Android)
    pid_t pid;
    bool ended;
    uint32_t code;
    int link;  // kind 3: the connection that says the recorder's end; -1 for the others
};
std::atomic<bool> g_term{false};
void on_term(int) { g_term.store(true); }  // a lock-free atomic store is safe in a signal handler
}  // namespace
#endif

void* rec_stop_event_create(uint32_t pid) {
#ifdef _WIN32
    return CreateEventW(nullptr, TRUE, FALSE, stop_event_name(pid).c_str());
#else
    (void)pid;
    struct sigaction sa = {};
    sa.sa_handler = on_term;
    sigemptyset(&sa.sa_mask);
    sa.sa_flags = SA_RESTART;
    if (sigaction(SIGTERM, &sa, nullptr) != 0) return nullptr;
    return new PosixHandle{1, 0, false, 0, -1};
#endif
}

bool rec_stop_event_signalled(void* h) {
#ifdef _WIN32
    return h != nullptr && WaitForSingleObject(static_cast<HANDLE>(h), 0) == WAIT_OBJECT_0;
#else
    return h != nullptr && g_term.load();
#endif
}

bool rec_stop_event_set(int64_t pid) {
#ifdef _WIN32
    HANDLE h = OpenEventW(EVENT_MODIFY_STATE, FALSE, stop_event_name(pid).c_str());
    if (h == nullptr) return false;
    SetEvent(h);
    CloseHandle(h);
    return true;
#else
    // Only a recorder takes the stop: its status file names it, and its program is the recorder. SIGTERM to any other
    // process of the user's would end it.
    if (pid <= 0 || pid > INT32_MAX || !path_is_file(path_join(recorder_registry(), std::to_string(pid) + ".json")))
        return false;
    char comm_path[48], comm[32] = "";
    std::snprintf(comm_path, sizeof(comm_path), "/proc/%lld/comm", static_cast<long long>(pid));
    if (FILE* f = std::fopen(comm_path, "r")) {
        if (std::fgets(comm, sizeof(comm), f) == nullptr) comm[0] = 0;
        std::fclose(f);
    }
#if defined(__ANDROID__)
    // Inside the app the recorder is a process of the app, named "<application id>:recorder" (app_recorder.h).
    if (std::strncmp(comm, "recorder", 8) != 0 && !app_recorder_process(pid)) return false;
#else
    if (std::strncmp(comm, "recorder", 8) != 0) return false;
#endif
    return kill(static_cast<pid_t>(pid), SIGTERM) == 0;
#endif
}

void* rec_child_handle(int64_t pid) {
#ifdef _WIN32
    (void)pid;
    return nullptr;
#else
    return new PosixHandle{2, static_cast<pid_t>(pid), false, 0, -1};
#endif
}

#if defined(__ANDROID__)
void* rec_app_handle(int64_t pid, int link) {
    return new PosixHandle{3, static_cast<pid_t>(pid), false, 0, link};
}
#endif

bool rec_child_running(void* h, uint32_t* code) {
#ifdef _WIN32
    (void)h;
    (void)code;
    return false;
#else
    PosixHandle* p = static_cast<PosixHandle*>(h);
#if defined(__ANDROID__)
    if (p != nullptr && p->kind == 3) {  // the app's recorder: its end comes on its connection, not from waitpid
        if (!p->ended && !app_recorder_running(p->link, &p->code)) p->ended = true;
        *code = p->code;
        return !p->ended;
    }
#endif
    if (p == nullptr || p->kind != 2) return false;
    if (!p->ended) {
        int status = 0;
        const pid_t r = waitpid(p->pid, &status, WNOHANG);
        if (r == 0) return true;
        p->ended = true;
        p->code = r == p->pid && WIFEXITED(status) ? static_cast<uint32_t>(WEXITSTATUS(status))
                  : r == p->pid && WIFSIGNALED(status) ? 128u + static_cast<uint32_t>(WTERMSIG(status))
                                                       : 1u;
    }
    *code = p->code;
    return false;
#endif
}

void rec_handle_close(void* h) {
#ifdef _WIN32
    if (h != nullptr) CloseHandle(static_cast<HANDLE>(h));
#else
    PosixHandle* p = static_cast<PosixHandle*>(h);
    if (p == nullptr) return;
#if defined(__ANDROID__)
    if (p->kind == 3) app_recorder_close(p->link);  // the recorder goes on; only the gateway stops listening
#endif
    if (p->kind == 2 && !p->ended) {
        const pid_t pid = p->pid;
        std::thread([pid] {
            int status = 0;
            while (waitpid(pid, &status, 0) < 0 && errno == EINTR) {
            }
        }).detach();
    }
    delete p;
#endif
}

std::string local_time_text(const char* fmt) {
    std::time_t t = std::time(nullptr);
    std::tm tm;
#ifdef _WIN32
    localtime_s(&tm, &t);
#else
    localtime_r(&t, &tm);
#endif
    char buf[96];
    std::strftime(buf, sizeof(buf), fmt, &tm);
    return buf;
}

std::string utc_time_text(const char* fmt) {
    std::time_t t = std::time(nullptr);
    std::tm tm;
#ifdef _WIN32
    gmtime_s(&tm, &t);
#else
    gmtime_r(&t, &tm);
#endif
    char buf[96];
    std::strftime(buf, sizeof(buf), fmt, &tm);
    return buf;
}

// ---- the export (frontend/recorder/export.py) -------------------------------------------------------------------------

static const uint16_t kWaveFormatIeeeFloat = 3;
static const size_t kChunk = 16u * 1024u * 1024u;

static void put_u16(std::string* s, uint16_t v) {
    for (int i = 0; i < 2; ++i) *s += static_cast<char>((v >> (8 * i)) & 0xFF);
}
static void put_u32(std::string* s, uint32_t v) {
    for (int i = 0; i < 4; ++i) *s += static_cast<char>((v >> (8 * i)) & 0xFF);
}
static void put_u64(std::string* s, uint64_t v) {
    for (int i = 0; i < 8; ++i) *s += static_cast<char>((v >> (8 * i)) & 0xFF);
}

// The fmt chunk of 32-bit float samples, with cbSize = 0 as for any format other than PCM.
static std::string fmt_chunk(uint32_t rate, uint16_t channels) {
    uint16_t block = static_cast<uint16_t>(channels * 4);
    std::string s = "fmt ";
    put_u32(&s, 18);
    put_u16(&s, kWaveFormatIeeeFloat);
    put_u16(&s, channels);
    put_u32(&s, rate);
    put_u32(&s, rate * block);
    put_u16(&s, block);
    put_u16(&s, 32);
    put_u16(&s, 0);
    return s;
}

uint64_t rec_wav_riff_bytes(uint64_t data_bytes) { return 4 + 26 + 12 + 8 + data_bytes; }

std::string rec_export_temp(const std::string& out) {
    static std::atomic<uint64_t> serial{0};
    return out + "." + std::to_string(own_process_id()) + "." +
           std::to_string(serial.fetch_add(1, std::memory_order_relaxed)) + ".tmp";
}

bool rec_export(const std::string& sidecar, const std::string& out_given, const std::string& fmt_given, RecExport* r) {
    r->out.clear();
    r->fmt.clear();
    r->frames = 0;
    r->error.clear();
    std::string text;
    if (!read_file(sidecar, &text)) {
        r->error = py_oserror(
#ifdef _WIN32
            ERROR_FILE_NOT_FOUND,
#else
            ENOENT,
#endif
            py_path(sidecar));
        return false;
    }
    yyjson_doc* doc = yyjson_read(text.data(), text.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
    yyjson_val* side = doc ? yyjson_doc_get_root(doc) : nullptr;
    if (side == nullptr || !yyjson_is_obj(side)) {
        if (doc) yyjson_doc_free(doc);
        r->error = "Expecting value: line 1 column 1 (char 0)";
        return false;
    }
    yyjson_val* files = yyjson_obj_get(side, "files");
    yyjson_val* samples = files && yyjson_is_obj(files) ? yyjson_obj_get(files, "samples") : nullptr;
    int64_t rate = 0, channels = 0;
    const char* missing = !files ? "'files'" : !samples ? "'samples'" : nullptr;
    if (!missing && !py_int_of(yyjson_obj_get(side, "sample_rate"), &rate)) missing = "'sample_rate'";
    if (!missing && !py_int_of(yyjson_obj_get(side, "channels"), &channels)) missing = "'channels'";
    if (missing || !yyjson_is_str(samples) || channels <= 0 || channels > UINT16_MAX / 4 ||
        rate <= 0 || static_cast<uint64_t>(rate) > UINT32_MAX / (static_cast<uint64_t>(channels) * 4)) {
        r->error = missing ? missing : "the sidecar names no samples file";
        yyjson_doc_free(doc);
        return false;
    }
    std::string raw = rec_local_file(path_parent(sidecar), yyjson_get_str(samples));
    yyjson_doc_free(doc);
    if (raw.empty()) {
        r->error = "the samples file is outside the recording folder";
        return false;
    }
    std::error_code ec;
    uint64_t data_bytes = std::filesystem::file_size(fs_path(raw), ec);
    if (ec) {
        r->error = py_oserror(ec.value(), raw);
        return false;
    }
    const uint64_t frames = data_bytes / static_cast<uint64_t>(channels * 4);
    const std::string fmtc = fmt_chunk(static_cast<uint32_t>(rate), static_cast<uint16_t>(channels));
    std::string fact = "fact";
    put_u32(&fact, 4);
    put_u32(&fact, static_cast<uint32_t>(frames & 0xFFFFFFFFu));
    const uint64_t wav_riff = 4 + fmtc.size() + fact.size() + 8 + data_bytes;
    std::string fmt = fmt_given;
    if (fmt == "auto") fmt = wav_riff < (1ull << 32) ? "wav" : "rf64";
    if (fmt == "wav" && wav_riff >= (1ull << 32)) {
        r->error = "too long for a WAV file: use rf64";
        return false;
    }
    std::string out = out_given.empty() ? path_with_suffix(raw, ".wav") : py_path(out_given);
    std::FILE* src = open_file(raw, "rb");
    if (src == nullptr) {
        r->error = py_oserror(errno, raw);
        return false;
    }
    const std::string temp = rec_export_temp(out);
    std::FILE* dst = open_file(temp, "wbx");
    if (dst == nullptr) {
        r->error = py_oserror(errno, out);
        std::fclose(src);
        return false;
    }
    bool ok = true;
    std::string head;
    if (fmt == "wav") {
        head = "RIFF";
        put_u32(&head, static_cast<uint32_t>(wav_riff));
        head += "WAVE" + fmtc + fact + "data";
        put_u32(&head, static_cast<uint32_t>(data_bytes));
    } else {
        fmt = "rf64";
        std::string ds64 = "ds64";
        put_u32(&ds64, 28);
        put_u64(&ds64, 0);  // riffSize, filled in below
        put_u64(&ds64, data_bytes);
        put_u64(&ds64, frames);
        put_u32(&ds64, 0);
        head = "RF64";
        put_u32(&head, 0xFFFFFFFFu);
        head += "WAVE" + ds64 + fmtc + fact + "data";
        put_u32(&head, 0xFFFFFFFFu);
    }
    ok = std::fwrite(head.data(), 1, head.size(), dst) == head.size();
    std::vector<char> buf(kChunk);
    uint64_t copied = 0;
    while (ok && copied < data_bytes) {
        const size_t n = static_cast<size_t>(std::min<uint64_t>(buf.size(), data_bytes - copied));
        ok = std::fread(buf.data(), 1, n, src) == n && std::fwrite(buf.data(), 1, n, dst) == n;
        if (ok) copied += n;
    }
    if (ok && (copied % 2) != 0) ok = std::fputc(0, dst) != EOF;  // chunks are padded to an even length
    if (ok && fmt == "rf64") {
        uint64_t total = head.size() + copied + (copied % 2);
        std::string riff;
        put_u64(&riff, total - 8);
        ok = std::fseek(dst, 20, SEEK_SET) == 0 && std::fwrite(riff.data(), 1, 8, dst) == 8;
    }
    int write_errno = errno;
    std::fclose(src);
    if (std::fclose(dst) != 0) ok = false;
    if (!ok) {
        path_unlink(temp);
        r->error = py_oserror(write_errno, out);
        return false;
    }
    if (!replace_file(temp, out, &r->error)) {
        path_unlink(temp);
        return false;
    }
    r->out = out;
    r->fmt = fmt;
    r->frames = frames;
    return true;
}

// ---- a normalized copy for listening (framework_plan.md, Sections 164.3 and 164.4) ---------------------------------

static const uint16_t kWaveFormatPcm = 1, kWaveFormatExtensible = 0xFFFE;

// The fmt chunk of 24-bit integer PCM: the tag WAVE_FORMAT_PCM for one or two channels; for more, which that tag does
// not describe unambiguously, WAVE_FORMAT_EXTENSIBLE with the PCM subtype KSDATAFORMAT_SUBTYPE_PCM and the channel mask
// 0, KSAUDIO_SPEAKER_DIRECTOUT, no speaker positions (Microsoft, "WAVEFORMATEXTENSIBLE structure (mmreg.h)", members
// and Remarks, https://learn.microsoft.com/en-us/windows/win32/api/mmreg/ns-mmreg-waveformatextensible).
static std::string pcm24_fmt_chunk(uint32_t rate, uint16_t channels) {
    const uint16_t block = static_cast<uint16_t>(channels * 3);
    const bool extensible = channels > 2;
    std::string s = "fmt ";
    put_u32(&s, extensible ? 40 : 16);
    put_u16(&s, extensible ? kWaveFormatExtensible : kWaveFormatPcm);
    put_u16(&s, channels);
    put_u32(&s, rate);
    put_u32(&s, rate * block);
    put_u16(&s, block);
    put_u16(&s, 24);
    if (extensible) {
        put_u16(&s, 22);  // cbSize: the extension's bytes
        put_u16(&s, 24);  // wValidBitsPerSample
        put_u32(&s, 0);   // dwChannelMask
        // SubFormat, the GUID 00000001-0000-0010-8000-00AA00389B71 as stored (its first three fields little-endian)
        static const unsigned char kPcm[16] = {0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x10, 0x00,
                                               0x80, 0x00, 0x00, 0xAA, 0x00, 0x38, 0x9B, 0x71};
        s.append(reinterpret_cast<const char*>(kPcm), sizeof kPcm);
    }
    return s;
}

// A LIST chunk of type INFO with the program's name (ISFT) and a comment (ICMT), each a text ending in a zero byte and
// padded to an even length (IBM and Microsoft, "Multimedia Programming Interface and Data Specifications 1.0", 1991,
// the INFO list chunk).
static std::string info_chunk(const std::string& comment) {
    std::string body = "INFO";
    for (const auto& [id, text] : {std::pair<std::string, std::string>{"ISFT", "soundcardlab"}, {"ICMT", comment}}) {
        const std::string z = text + '\0';
        body += id;
        put_u32(&body, static_cast<uint32_t>(z.size()));
        body += z;
        if (z.size() % 2) body += '\0';
    }
    std::string s = "LIST";
    put_u32(&s, static_cast<uint32_t>(body.size()));
    return s + body;
}

bool rec_normalize(const std::string& sidecar, const std::string& out_given, double target_db, RecNormalize* r,
                   const std::string& fmt_given, size_t block, const std::function<void(double)>& progress) {
    *r = RecNormalize{};
    std::string text;
    if (!read_file(sidecar, &text)) {
        r->error = "the sidecar " + path_name(sidecar) + " cannot be read";
        return false;
    }
    yyjson_doc* doc = yyjson_read(text.data(), text.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
    yyjson_val* side = doc ? yyjson_doc_get_root(doc) : nullptr;
    yyjson_val* files = side && yyjson_is_obj(side) ? yyjson_obj_get(side, "files") : nullptr;
    yyjson_val* samples = files && yyjson_is_obj(files) ? yyjson_obj_get(files, "samples") : nullptr;
    int64_t rate = 0, channels = 0;
    const bool known = yyjson_is_str(samples) && py_int_of(yyjson_obj_get(side, "sample_rate"), &rate) &&
                       py_int_of(yyjson_obj_get(side, "channels"), &channels);
    const std::string raw = known ? rec_local_file(path_parent(sidecar), yyjson_get_str(samples)) : "";
    if (doc) yyjson_doc_free(doc);
    if (!known || channels <= 0 || channels > UINT16_MAX / 3 || rate <= 0 ||
        static_cast<uint64_t>(rate) > UINT32_MAX / (static_cast<uint64_t>(channels) * 3)) {
        r->error = "the sidecar names no samples file, sample rate or channels";
        return false;
    }
    if (raw.empty()) {
        r->error = "the samples file is outside the recording folder";
        return false;
    }
    std::error_code ec;
    const uint64_t raw_bytes = std::filesystem::file_size(fs_path(raw), ec);
    if (ec) {
        r->error = py_oserror(ec.value(), raw);
        return false;
    }
    const uint64_t in_frame = 4 * static_cast<uint64_t>(channels), frames = raw_bytes / in_frame;
    const uint64_t in_bytes = frames * in_frame;  // whole frames: a part frame at the end is left out
    const uint64_t want = block ? block : kChunk;
    const size_t chunk = static_cast<size_t>(std::max<uint64_t>(in_frame, want - want % in_frame));
    std::FILE* src = open_file(raw, "rb");
    if (src == nullptr) {
        r->error = py_oserror(errno, raw);
        return false;
    }
    std::vector<float> in(chunk / 4);
    // Each pass reads in_bytes, so it accounts for half the progress even though the output uses three bytes
    // per sample. A share of 1 means the last block was written. The download still waits for close and rename.
    const auto report = [&](double share) {
        if (progress) progress(std::min(1.0, std::max(0.0, share)));
    };
    // The first read: p, the largest absolute sample, and no sample that is not finite.
    double p = 0.0;
    uint64_t done = 0;
    while (done < in_bytes) {
        const size_t n = static_cast<size_t>(std::min<uint64_t>(chunk, in_bytes - done));
        if (std::fread(in.data(), 1, n, src) != n) {
            r->error = py_oserror(errno ? errno : EIO, raw);
            std::fclose(src);
            return false;
        }
        for (size_t i = 0; i < n / 4; ++i) {
            const float v = in[i];
            if (!std::isfinite(v)) {
                r->error = "frame " + std::to_string((done / 4 + i) / static_cast<uint64_t>(channels)) +
                           " holds a sample that is not finite";
                std::fclose(src);
                return false;
            }
            p = std::max(p, static_cast<double>(std::fabs(v)));
        }
        done += n;
        report(0.5 * static_cast<double>(done) / static_cast<double>(in_bytes));
    }
    if (!(p > 0.0)) {
        r->error = frames ? "every sample is 0, silence: there is nothing to raise" : "the recording holds no frame";
        std::fclose(src);
        return false;
    }
    // framework_plan.md, Eq. 564: P = 20 log10 p, G = T - P, g = 10^(T/20) / p
    const double g = std::pow(10.0, target_db / 20.0) / p, level = 20.0 * std::log10(p);
    r->peak = p;
    r->gain_db = target_db - level;
    char note[256];
    std::snprintf(note, sizeof note, "Normalized copy of %s: gain %+.2f dB, sample peak %.2f dBFS to %.2f dBFS",
                  path_name(raw).c_str(), r->gain_db, level, target_db);
    r->note = note;
    // The second read: each sample times g, as 24-bit integer PCM.
    const uint64_t out_bytes = frames * 3 * static_cast<uint64_t>(channels), pad = out_bytes % 2;
    const std::string fmtc = pcm24_fmt_chunk(static_cast<uint32_t>(rate), static_cast<uint16_t>(channels));
    const std::string info = info_chunk(r->note);
    const uint64_t wav_riff = 4 + fmtc.size() + info.size() + 8 + out_bytes + pad;
    const std::string fmt = fmt_given == "auto" ? (wav_riff < (1ull << 32) ? "wav" : "rf64") : fmt_given;
    if ((fmt != "wav" && fmt != "rf64") || (fmt == "wav" && wav_riff >= (1ull << 32))) {
        r->error = fmt == "wav" ? "too long for a WAV file: use rf64" : "the format is wav, rf64 or auto";
        std::fclose(src);
        return false;
    }
    const std::string out = out_given.empty() ? path_with_suffix(raw, kRecNormSuffix) : py_path(out_given);
    std::string head;
    if (fmt == "wav") {
        head = "RIFF";
        put_u32(&head, static_cast<uint32_t>(wav_riff));
        head += "WAVE" + fmtc + info + "data";
        put_u32(&head, static_cast<uint32_t>(out_bytes));
    } else {  // RF64 (EBU Tech 3306), as rec_export writes it: the sizes in the ds64 chunk
        std::string ds64 = "ds64";
        put_u32(&ds64, 28);
        put_u64(&ds64, 4 + 36 + fmtc.size() + info.size() + 8 + out_bytes + pad);  // riffSize
        put_u64(&ds64, out_bytes);                                                 // dataSize
        put_u64(&ds64, frames);                                                    // sampleCount
        put_u32(&ds64, 0);                                                         // tableLength
        head = "RF64";
        put_u32(&head, 0xFFFFFFFFu);
        head += "WAVE" + ds64 + fmtc + info + "data";
        put_u32(&head, 0xFFFFFFFFu);
    }
    const std::string temp = rec_export_temp(out);
    std::FILE* dst = open_file(temp, "wbx");
    if (dst == nullptr) {
        r->error = py_oserror(errno, out);
        std::fclose(src);
        return false;
    }
    bool ok = std::fseek(src, 0, SEEK_SET) == 0 && std::fwrite(head.data(), 1, head.size(), dst) == head.size();
    std::vector<unsigned char> pcm(chunk / 4 * 3);
    done = 0;
    while (ok && done < in_bytes) {
        const size_t n = static_cast<size_t>(std::min<uint64_t>(chunk, in_bytes - done));
        ok = std::fread(in.data(), 1, n, src) == n;
        size_t k = 0;
        for (size_t i = 0; ok && i < n / 4; ++i) {
            // full scale 1 to 2^23, the 24-bit integers' own full scale, kept to their range (-2^23 to 2^23 - 1)
            const double y = std::nearbyint(static_cast<double>(in[i]) * g * 8388608.0);
            const int32_t q = static_cast<int32_t>(std::clamp(y, -8388608.0, 8388607.0));
            pcm[k++] = static_cast<unsigned char>(q & 0xFF);
            pcm[k++] = static_cast<unsigned char>((q >> 8) & 0xFF);
            pcm[k++] = static_cast<unsigned char>((q >> 16) & 0xFF);
        }
        ok = ok && std::fwrite(pcm.data(), 1, k, dst) == k;
        if (ok) done += n;
        report(0.5 + 0.5 * static_cast<double>(done) / static_cast<double>(in_bytes));
    }
    if (ok && pad) ok = std::fputc(0, dst) != EOF;  // chunks are padded to an even length
    const int write_errno = errno;
    std::fclose(src);
    if (std::fclose(dst) != 0) ok = false;
    if (!ok) {
        path_unlink(temp);
        r->error = py_oserror(write_errno ? write_errno : EIO, out);
        return false;
    }
    if (!replace_file(temp, out, &r->error)) {
        path_unlink(temp);
        return false;
    }
    r->out = out;
    r->fmt = fmt;
    r->frames = frames;
    return true;
}

std::string rec_norm_note(const std::string& path) {
    std::FILE* f = open_file(path, "rb");
    if (f == nullptr) return "";
    std::string head(4096, '\0');
    head.resize(std::fread(head.data(), 1, head.size(), f));
    std::fclose(f);
    const auto u32 = [&](size_t at) {
        uint32_t v = 0;
        for (int i = 3; i >= 0; --i) v = (v << 8) | static_cast<unsigned char>(head[at + static_cast<size_t>(i)]);
        return static_cast<uint64_t>(v);
    };
    if (head.size() < 12 || (head.compare(0, 4, "RIFF") != 0 && head.compare(0, 4, "RF64") != 0) ||
        head.compare(8, 4, "WAVE") != 0) return "";
    for (uint64_t at = 12; at + 8 <= head.size();) {
        const uint64_t size = u32(static_cast<size_t>(at) + 4);
        if (head.compare(static_cast<size_t>(at), 4, "data") == 0) break;  // the comment comes before the samples
        if (head.compare(static_cast<size_t>(at), 4, "LIST") == 0 && at + 12 <= head.size() &&
            head.compare(static_cast<size_t>(at) + 8, 4, "INFO") == 0) {
            const uint64_t end = std::min<uint64_t>(head.size(), at + 8 + size);
            for (uint64_t i = at + 12; i + 8 <= end;) {
                const uint64_t n = u32(static_cast<size_t>(i) + 4);
                if (head.compare(static_cast<size_t>(i), 4, "ICMT") == 0) {
                    std::string t = head.substr(static_cast<size_t>(i) + 8,
                                                static_cast<size_t>(std::min<uint64_t>(n, head.size() - i - 8)));
                    while (!t.empty() && t.back() == '\0') t.pop_back();
                    return t;
                }
                i += 8 + n + (n % 2);
            }
        }
        at += 8 + size + (size % 2);
    }
    return "";
}
