#include "json.h"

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
    jset_val(d, obj, key, yyjson_mut_strncpy(d, v.data(), v.size()));
}

void jset_null(yyjson_mut_doc* d, yyjson_mut_val* obj, const char* key) { jset_val(d, obj, key, yyjson_mut_null(d)); }

yyjson_mut_val* jcopy(yyjson_mut_doc* d, yyjson_mut_val* v) { return v ? yyjson_mut_val_mut_copy(d, v) : yyjson_mut_null(d); }

yyjson_mut_val* jcopy_imm(yyjson_mut_doc* d, yyjson_val* v) { return v ? yyjson_val_mut_copy(d, v) : yyjson_mut_null(d); }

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
