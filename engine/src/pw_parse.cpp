#include "pw_parse.h"

#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>

#include "yyjson.h"

namespace {

void put(char* dst, size_t n, const char* src) {
    if (n == 0) return;
    std::snprintf(dst, n, "%s", src != nullptr ? src : "");
}

// A field that PipeWire writes as a number in one place and as a string in another ("0" or 0).
bool int_of(yyjson_val* v, int* out) {
    if (v == nullptr) return false;
    if (yyjson_is_int(v)) {
        *out = static_cast<int>(yyjson_get_int(v));
        return true;
    }
    if (yyjson_is_str(v)) {
        const char* s = yyjson_get_str(v);
        char* e = nullptr;
        const long x = std::strtol(s, &e, 10);
        if (e != s && *e == 0) {
            *out = static_cast<int>(x);
            return true;
        }
    }
    return false;
}

const char* str_of(yyjson_val* obj, const char* key) {
    yyjson_val* v = yyjson_obj_get(obj, key);
    return yyjson_is_str(v) ? yyjson_get_str(v) : nullptr;
}

yyjson_val* path(yyjson_val* v, const char* a, const char* b = nullptr, const char* c = nullptr) {
    v = yyjson_obj_get(v, a);
    if (b != nullptr) v = yyjson_obj_get(v, b);
    if (c != nullptr) v = yyjson_obj_get(v, c);
    return v;
}

bool type_ends(yyjson_val* obj, const char* suffix) {
    const char* t = str_of(obj, "type");
    if (t == nullptr) return false;
    const size_t n = std::strlen(t), m = std::strlen(suffix);
    return n >= m && std::strcmp(t + n - m, suffix) == 0;
}

int available_of(const char* s) {
    if (s == nullptr) return 2;
    if (std::strcmp(s, "yes") == 0) return 1;
    if (std::strcmp(s, "no") == 0) return 0;
    return 2;
}

bool lists(yyjson_val* arr, int x) {
    if (!yyjson_is_arr(arr)) return true;  // no list: the route is for every device
    size_t i, n;
    yyjson_val* v;
    yyjson_arr_foreach(arr, i, n, v) {
        int k;
        if (int_of(v, &k) && k == x) return true;
    }
    return false;
}

}  // namespace

bool pw_parse(const char* json, size_t len, PwInfo* out, char* problem, size_t pn) {
    std::memset(out, 0, sizeof(*out));
    out->node_id = out->card = out->device_id = out->profile_device = out->active = -1;
    out->base_volume = out->route_volume = std::numeric_limits<double>::quiet_NaN();
    if (pn > 0) problem[0] = 0;
    yyjson_read_err rerr;
    yyjson_doc* doc = yyjson_read_opts(const_cast<char*>(json), len, 0, nullptr, &rerr);
    if (doc == nullptr) {
        std::snprintf(problem, pn, "is not JSON (%s at byte %zu)", rerr.msg, rerr.pos);
        return false;
    }
    yyjson_val* root = yyjson_doc_get_root(doc);
    if (!yyjson_is_arr(root)) {
        std::snprintf(problem, pn, "is not a list of PipeWire's objects");
        yyjson_doc_free(doc);
        return false;
    }
    size_t i, n;
    yyjson_val* o;
    // 1. The default audio source, from the "default" metadata.
    char source[128] = "";
    yyjson_arr_foreach(root, i, n, o) {
        if (!type_ends(o, "Metadata")) continue;
        const char* mname = str_of(yyjson_obj_get(o, "props"), "metadata.name");
        if (mname == nullptr || std::strcmp(mname, "default") != 0) continue;
        size_t j, m;
        yyjson_val* e;
        yyjson_arr_foreach(yyjson_obj_get(o, "metadata"), j, m, e) {
            const char* key = str_of(e, "key");
            if (key == nullptr || std::strcmp(key, "default.audio.source") != 0) continue;
            yyjson_val* value = yyjson_obj_get(e, "value");
            const char* name = yyjson_is_obj(value) ? str_of(value, "name") : nullptr;
            if (name == nullptr && yyjson_is_str(value)) name = yyjson_get_str(value);
            if (name != nullptr) put(source, sizeof(source), name);
        }
    }
    if (source[0] == 0) {
        std::snprintf(problem, pn, "names no default audio source (no default.audio.source in the default metadata)");
        yyjson_doc_free(doc);
        return false;
    }
    // 2. Its node.
    yyjson_val* node = nullptr;
    yyjson_arr_foreach(root, i, n, o) {
        if (!type_ends(o, "Node")) continue;
        const char* name = str_of(path(o, "info", "props"), "node.name");
        if (name != nullptr && std::strcmp(name, source) == 0) {
            node = o;
            break;
        }
    }
    if (node == nullptr) {
        std::snprintf(problem, pn, "names the default source %s, which is not among its nodes", source);
        yyjson_doc_free(doc);
        return false;
    }
    put(out->node_name, sizeof(out->node_name), source);
    int_of(yyjson_obj_get(node, "id"), &out->node_id);
    yyjson_val* nprops = path(node, "info", "props");
    int_of(yyjson_obj_get(nprops, "api.alsa.pcm.card"), &out->card);
    int_of(yyjson_obj_get(nprops, "device.id"), &out->device_id);
    int_of(yyjson_obj_get(nprops, "card.profile.device"), &out->profile_device);
    yyjson_val* nparams = path(node, "info", "params", "Props");
    if (yyjson_is_arr(nparams)) {
        yyjson_val* cv = yyjson_obj_get(yyjson_arr_get_first(nparams), "channelVolumes");
        if (yyjson_is_arr(cv)) out->channels = static_cast<int>(yyjson_arr_size(cv));
    }
    if (out->channels <= 0) out->channels = 2;
    if (out->device_id < 0) {
        std::snprintf(problem, pn, "gives the default source %s no device (not a card's input)", source);
        yyjson_doc_free(doc);
        return false;
    }
    // 3. Its device: the input routes and the one in use.
    yyjson_val* dev = nullptr;
    yyjson_arr_foreach(root, i, n, o) {
        int id;
        if (type_ends(o, "Device") && int_of(yyjson_obj_get(o, "id"), &id) && id == out->device_id) {
            dev = o;
            break;
        }
    }
    if (dev == nullptr) {
        std::snprintf(problem, pn, "does not list the device %d of the default source %s", out->device_id, source);
        yyjson_doc_free(doc);
        return false;
    }
    if (out->card < 0) int_of(yyjson_obj_get(path(dev, "info", "props"), "api.alsa.card"), &out->card);
    yyjson_val* r;
    yyjson_arr_foreach(path(dev, "info", "params", "EnumRoute"), i, n, r) {
        const char* dir = str_of(r, "direction");
        if (dir == nullptr || std::strcmp(dir, "Input") != 0) continue;
        if (out->profile_device >= 0 && !lists(yyjson_obj_get(r, "devices"), out->profile_device)) continue;
        if (out->nroutes >= static_cast<int>(kMaxInputRoutes)) break;
        PwRoute* pr = &out->routes[out->nroutes++];
        put(pr->name, sizeof(pr->name), str_of(r, "name"));
        put(pr->description, sizeof(pr->description), str_of(r, "description"));
        pr->available = available_of(str_of(r, "available"));
        pr->index = -1;
        int_of(yyjson_obj_get(r, "index"), &pr->index);
        pr->device = out->profile_device;
    }
    yyjson_arr_foreach(path(dev, "info", "params", "Route"), i, n, r) {
        const char* dir = str_of(r, "direction");
        if (dir == nullptr || std::strcmp(dir, "Input") != 0) continue;
        int d = -1;
        int_of(yyjson_obj_get(r, "device"), &d);
        if (out->profile_device >= 0 && d >= 0 && d != out->profile_device) continue;
        const char* name = str_of(r, "name");
        for (int k = 0; k < out->nroutes; ++k)
            if (name != nullptr && std::strcmp(out->routes[k].name, name) == 0) {
                out->routes[k].active = true;
                out->active = k;
            }
        yyjson_val* props = yyjson_obj_get(r, "props");
        yyjson_val* base = yyjson_obj_get(props, "volumeBase");
        if (yyjson_is_num(base)) out->base_volume = yyjson_get_num(base);
        yyjson_val* cv = yyjson_obj_get(props, "channelVolumes");
        if (yyjson_is_arr(cv) && yyjson_is_num(yyjson_arr_get_first(cv)))
            out->route_volume = yyjson_get_num(yyjson_arr_get_first(cv));
        break;
    }
    yyjson_doc_free(doc);
    if (out->nroutes == 0) {
        std::snprintf(problem, pn, "lists no input route for the default source %s", source);
        return false;
    }
    return true;
}
