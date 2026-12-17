#include "json.h"

#include <charconv>
#include <cmath>
#include <cstdlib>
#include <cstring>

void json_store_init(JsonStore* s) {
    s->doc = yyjson_mut_doc_new(nullptr);
    s->root = yyjson_mut_obj(s->doc);
    yyjson_mut_doc_set_root(s->doc, s->root);
}

void json_store_compact(JsonStore* s) {
    yyjson_mut_doc* fresh = yyjson_mut_doc_mut_copy(s->doc, nullptr);
    if (fresh == nullptr) return;
    yyjson_mut_doc_free(s->doc);
    s->doc = fresh;
    s->root = yyjson_mut_doc_get_root(fresh);
}

yyjson_mut_val* store_obj(JsonStore* s, const char* name) {
    yyjson_mut_val* v = yyjson_mut_obj_get(s->root, name);
    if (v != nullptr && yyjson_mut_is_obj(v)) return v;
    v = yyjson_mut_obj(s->doc);
    yyjson_mut_obj_put(s->root, yyjson_mut_strcpy(s->doc, name), v);
    return v;
}

yyjson_mut_val* jget(yyjson_mut_val* obj, const char* key) { return obj ? yyjson_mut_obj_get(obj, key) : nullptr; }

double jnum(yyjson_mut_val* obj, const char* key, double def) {
    yyjson_mut_val* v = jget(obj, key);
    if (v == nullptr || !yyjson_mut_is_num(v)) return def;
    return yyjson_mut_get_num(v);
}

int64_t jint(yyjson_mut_val* obj, const char* key, int64_t def) {
    yyjson_mut_val* v = jget(obj, key);
    if (v == nullptr || !yyjson_mut_is_num(v)) return def;
    if (yyjson_mut_is_int(v)) return yyjson_mut_get_sint(v);
    return static_cast<int64_t>(yyjson_mut_get_real(v));
}

bool jbool(yyjson_mut_val* obj, const char* key, bool def) {
    yyjson_mut_val* v = jget(obj, key);
    if (v == nullptr) return def;
    if (yyjson_mut_is_bool(v)) return yyjson_mut_get_bool(v);
    if (yyjson_mut_is_num(v)) return yyjson_mut_get_num(v) != 0.0;
    if (yyjson_mut_is_null(v)) return false;
    return def;
}

std::string jstr(yyjson_mut_val* obj, const char* key, const char* def) {
    yyjson_mut_val* v = jget(obj, key);
    if (v == nullptr || !yyjson_mut_is_str(v)) return def;
    return std::string(yyjson_mut_get_str(v), yyjson_mut_get_len(v));
}

bool jis_null(yyjson_mut_val* obj, const char* key) {
    yyjson_mut_val* v = jget(obj, key);
    return v == nullptr || yyjson_mut_is_null(v);
}

void jset_val(yyjson_mut_doc* d, yyjson_mut_val* obj, const char* key, yyjson_mut_val* v) {
    yyjson_mut_obj_put(obj, yyjson_mut_strcpy(d, key), v);
}

void jset_num(yyjson_mut_doc* d, yyjson_mut_val* obj, const char* key, double v) {
    jset_val(d, obj, key, yyjson_mut_real(d, v));
}

void jset_num_or_null(yyjson_mut_doc* d, yyjson_mut_val* obj, const char* key, double v) {
    jset_val(d, obj, key, std::isfinite(v) ? yyjson_mut_real(d, v) : yyjson_mut_null(d));
}

void jset_int(yyjson_mut_doc* d, yyjson_mut_val* obj, const char* key, int64_t v) {
    jset_val(d, obj, key, yyjson_mut_sint(d, v));
}

void jset_bool(yyjson_mut_doc* d, yyjson_mut_val* obj, const char* key, bool v) {
    jset_val(d, obj, key, yyjson_mut_bool(d, v));
}

void jset_str(yyjson_mut_doc* d, yyjson_mut_val* obj, const char* key, const std::string& v) {
    const std::string t = utf8_valid(v);
    jset_val(d, obj, key, yyjson_mut_strncpy(d, t.data(), t.size()));
}

void jset_null(yyjson_mut_doc* d, yyjson_mut_val* obj, const char* key) { jset_val(d, obj, key, yyjson_mut_null(d)); }

yyjson_mut_val* jcopy(yyjson_mut_doc* d, yyjson_mut_val* v) { return v ? yyjson_mut_val_mut_copy(d, v) : yyjson_mut_null(d); }

yyjson_mut_val* jcopy_imm(yyjson_mut_doc* d, yyjson_val* v) { return v ? yyjson_val_mut_copy(d, v) : yyjson_mut_null(d); }

int jmerge_typed(yyjson_mut_doc* d, yyjson_mut_val* rec, yyjson_val* src, std::vector<std::string>* refused,
                 const std::string& prefix) {
    if (rec == nullptr || !yyjson_mut_is_obj(rec) || src == nullptr || !yyjson_is_obj(src)) return 0;
    int set = 0;
    size_t idx, max;
    yyjson_val *key, *val;
    yyjson_obj_foreach(src, idx, max, key, val) {
        const std::string k(yyjson_get_str(key), yyjson_get_len(key));
        yyjson_mut_val* cur = yyjson_mut_obj_getn(rec, k.data(), k.size());
        yyjson_mut_val* nv = nullptr;
        if (cur == nullptr) {
            nv = nullptr;
        } else if (yyjson_mut_is_obj(cur)) {
            if (yyjson_is_obj(val)) {
                set += jmerge_typed(d, cur, val, refused, prefix + k + ".");
                continue;
            }
        } else if (yyjson_mut_is_str(cur)) {
            if (yyjson_is_str(val)) nv = yyjson_val_mut_copy(d, val);
        } else if (yyjson_mut_is_bool(cur)) {
            if (yyjson_is_bool(val)) nv = yyjson_mut_bool(d, yyjson_get_bool(val));
        } else if (yyjson_mut_is_int(cur)) {
            const double x = yyjson_is_num(val) ? yyjson_get_num(val) : NAN;
            if (std::isfinite(x) && x == std::floor(x) && std::fabs(x) < 9.0e15)
                nv = yyjson_mut_sint(d, static_cast<int64_t>(x));
        } else if (yyjson_mut_is_real(cur)) {
            const double x = yyjson_is_num(val) ? yyjson_get_num(val) : NAN;
            if (std::isfinite(x)) nv = yyjson_mut_real(d, x);
        } else if (yyjson_mut_is_null(cur)) {
            if (yyjson_is_null(val)) nv = yyjson_mut_null(d);
            else if (yyjson_is_num(val) && std::isfinite(yyjson_get_num(val))) nv = yyjson_mut_real(d, yyjson_get_num(val));
        } else if (yyjson_mut_is_arr(cur)) {
            if (yyjson_is_arr(val)) nv = yyjson_val_mut_copy(d, val);
        }
        if (nv == nullptr) {
            if (refused) refused->push_back(prefix + k);
            continue;
        }
        yyjson_mut_obj_put(rec, yyjson_mut_strncpy(d, k.data(), k.size()), nv);
        ++set;
    }
    return set;
}

int jmerge_keys(yyjson_mut_doc* d, yyjson_mut_val* rec, yyjson_val* src, const char* const* keys, int n,
                std::vector<std::string>* refused) {
    if (rec == nullptr || !yyjson_mut_is_obj(rec) || src == nullptr || !yyjson_is_obj(src)) return 0;
    int set = 0;
    size_t idx, max;
    yyjson_val *key, *val;
    yyjson_obj_foreach(src, idx, max, key, val) {
        const std::string k(yyjson_get_str(key), yyjson_get_len(key));
        bool known = false;
        for (int i = 0; i < n && !known; ++i) known = k == keys[i];
        if (!known) {
            if (refused) refused->push_back(k);
            continue;
        }
        yyjson_mut_obj_put(rec, yyjson_mut_strncpy(d, k.data(), k.size()), yyjson_val_mut_copy(d, val));
        ++set;
    }
    return set;
}

std::string json_text(yyjson_mut_doc* d, yyjson_mut_val* v) {
    size_t len = 0;
    yyjson_write_err err;
    char* s = yyjson_mut_val_write_opts(v, YYJSON_WRITE_INF_AND_NAN_AS_NULL, nullptr, &len, &err);
    (void)d;
    if (s == nullptr) return "null";
    std::string out(s, len);
    std::free(s);
    return out;
}

// ---- text ----------------------------------------------------------------------------------------------------------------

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

// ---- page messages ------------------------------------------------------------------------------------------------------

bool msg_parse(const char* text, size_t len, Msg* m) {
    m->doc = yyjson_read(text, len, YYJSON_READ_ALLOW_INF_AND_NAN);
    m->root = m->doc ? yyjson_doc_get_root(m->doc) : nullptr;
    m->page = 0;
    if (m->root == nullptr || !yyjson_is_obj(m->root)) {
        msg_free(m);
        return false;
    }
    return true;
}

void msg_free(Msg* m) {
    if (m->doc) yyjson_doc_free(m->doc);
    m->doc = nullptr;
    m->root = nullptr;
}

yyjson_val* mget(const Msg* m, const char* key) { return m->root ? yyjson_obj_get(m->root, key) : nullptr; }

bool mhas(const Msg* m, const char* key) { return mget(m, key) != nullptr; }

double vnum(yyjson_val* v, double def) {
    if (v == nullptr) return def;
    double x;
    if (yyjson_is_num(v)) {
        x = yyjson_get_num(v);
    } else if (yyjson_is_bool(v)) {
        x = yyjson_get_bool(v) ? 1.0 : 0.0;
    } else if (yyjson_is_str(v)) {
        const char* s = yyjson_get_str(v);
        char* end = nullptr;
        x = std::strtod(s, &end);
        if (end == s) return def;
        while (*end == ' ') ++end;
        if (*end != 0) return def;
    } else {
        return def;
    }
    return std::isfinite(x) ? x : def;
}

double mnum(const Msg* m, const char* key, double def) { return vnum(mget(m, key), def); }

bool mbool(const Msg* m, const char* key, bool def) {
    yyjson_val* v = mget(m, key);
    if (v == nullptr) return def;
    if (yyjson_is_bool(v)) return yyjson_get_bool(v);
    if (yyjson_is_null(v)) return false;
    if (yyjson_is_num(v)) return yyjson_get_num(v) != 0.0;
    if (yyjson_is_str(v)) return yyjson_get_len(v) > 0;
    if (yyjson_is_arr(v)) return yyjson_arr_size(v) > 0;
    if (yyjson_is_obj(v)) return yyjson_obj_size(v) > 0;
    return def;
}

std::string mstr(const Msg* m, const char* key, const char* def) {
    yyjson_val* v = mget(m, key);
    if (v == nullptr || !yyjson_is_str(v)) return def;
    return std::string(yyjson_get_str(v), yyjson_get_len(v));
}

bool mstr_is(const Msg* m, const char* key, const char* value) {
    yyjson_val* v = mget(m, key);
    return v != nullptr && yyjson_is_str(v) && std::strcmp(yyjson_get_str(v), value) == 0;
}

bool mstr_in(const Msg* m, const char* key, const char* const* values, int n) {
    yyjson_val* v = mget(m, key);
    if (v == nullptr || !yyjson_is_str(v)) return false;
    for (int i = 0; i < n; ++i)
        if (std::strcmp(yyjson_get_str(v), values[i]) == 0) return true;
    return false;
}
