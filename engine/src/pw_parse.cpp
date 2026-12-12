#include "pw_parse.h"

#include <cmath>
#include <climits>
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
        const int64_t x = yyjson_get_sint(v);
        if (x < 0 || x > INT_MAX) return false;
        *out = static_cast<int>(x);
        return true;
    }
    if (yyjson_is_str(v)) {
        const char* s = yyjson_get_str(v);
        char* e = nullptr;
        const long x = std::strtol(s, &e, 10);
        if (e != s && *e == 0 && x >= 0 && x <= INT_MAX) {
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

bool id_is(yyjson_val* obj, const char* key, int wanted) {
    int id;
    return int_of(yyjson_obj_get(obj, key), &id) && id == wanted;
}

bool text_is(yyjson_val* obj, const char* key, const char* expected) {
    const char* value = str_of(obj, key);
    return value != nullptr && std::strcmp(value, expected) == 0;
}

int capture_source_id(yyjson_val* root, int pid) {
    size_t i, n;
    yyjson_val* node;
    int source_id = -1;
    yyjson_arr_foreach(root, i, n, node) {
        if (!type_ends(node, "Node")) continue;
        yyjson_val* props = path(node, "info", "props");
        if (!text_is(props, "media.class", "Stream/Input/Audio")) continue;
        int stream_id, client_id;
        if (!int_of(yyjson_obj_get(node, "id"), &stream_id) ||
            !int_of(yyjson_obj_get(props, "client.id"), &client_id)) continue;
        size_t j, m;
        yyjson_val* obj;
        bool owns = false;
        yyjson_arr_foreach(root, j, m, obj) {
            if (type_ends(obj, "Client") && id_is(obj, "id", client_id)) {
                owns = id_is(path(obj, "info", "props"), "application.process.id", pid);
                break;
            }
        }
        if (!owns) continue;
        yyjson_arr_foreach(root, j, m, obj) {
            if (!type_ends(obj, "Link")) continue;
            yyjson_val* info = yyjson_obj_get(obj, "info");
            int from;
            if (!text_is(info, "state", "active") || !id_is(info, "input-node-id", stream_id) ||
                !int_of(yyjson_obj_get(info, "output-node-id"), &from)) continue;
            if (source_id >= 0 && source_id != from) return -1;  // a single card cannot describe this graph
            source_id = from;
        }
    }
    return source_id;
}

bool software_at_unity(yyjson_val* props) {
    size_t i, n;
    yyjson_val* volume;
    yyjson_arr_foreach(yyjson_obj_get(props, "softVolumes"), i, n, volume) {
        if (!yyjson_is_num(volume) || std::fabs(yyjson_get_num(volume) - 1.0) > 0.006) return false;
    }
    return true;
}

}  // namespace

bool pw_parse(const char* json, size_t len, PwInfo* out, char* problem, size_t pn, int capture_pid) {
    std::memset(out, 0, sizeof(*out));
    out->node_id = out->card = out->device_id = out->profile_device = out->active = -1;
    out->base_volume = out->route_volume = std::numeric_limits<double>::quiet_NaN();
    out->soft_unity = true;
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
    // Each capture link is per channel. Resolve the source of this engine's stream even if the desktop default moved.
    const int linked = capture_pid > 0 ? capture_source_id(root, capture_pid) : -1;
    if (capture_pid > 0 && linked < 0) {
        std::snprintf(problem, pn, "shows no single active source linked to the engine's capture stream");
        yyjson_doc_free(doc);
        return false;
    }
    char source[128] = "";
    yyjson_arr_foreach(root, i, n, o) {
        if (linked >= 0) break;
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
    if (linked < 0 && source[0] == 0) {
        std::snprintf(problem, pn, "names no default audio source (no default.audio.source in the default metadata)");
        yyjson_doc_free(doc);
        return false;
    }
    // 2. Its node.
    yyjson_val* node = nullptr;
    yyjson_arr_foreach(root, i, n, o) {
        if (!type_ends(o, "Node")) continue;
        const char* name = str_of(path(o, "info", "props"), "node.name");
        if (name != nullptr && (linked >= 0 ? id_is(o, "id", linked) : std::strcmp(name, source) == 0)) {
            put(source, sizeof(source), name);
            node = o;
            break;
        }
    }
    if (node == nullptr) {
        if (linked >= 0)
            std::snprintf(problem, pn, "does not list the node %d linked to the engine's capture stream", linked);
        else
            std::snprintf(problem, pn, "names the default source %s, which is not among its nodes", source);
        yyjson_doc_free(doc);
        return false;
    }
    // The node the engine's capture stream is linked to must be a source; PipeWire falls back to an output's monitor
    // when the microphone's source has no available route.
    if (linked >= 0) {
        yyjson_val* lp = path(node, "info", "props");
        const char* cls = str_of(lp, "media.class");
        if (cls == nullptr || std::strncmp(cls, "Audio/Source", 12) != 0) {
            out->wrong_source = true;
            put(out->linked_name, sizeof(out->linked_name), source);
            put(out->linked_class, sizeof(out->linked_class), cls != nullptr ? cls : "no class");
            const char* desc = str_of(lp, "node.description");
            put(out->linked_description, sizeof(out->linked_description), desc != nullptr ? desc : source);
            if (cls != nullptr && std::strcmp(cls, "Audio/Sink") == 0)
                std::snprintf(problem, pn, "links the engine's capture stream to the monitor of the output %s",
                              out->linked_description);
            else
                std::snprintf(problem, pn, "links the engine's capture stream to %s (%s), not to a source",
                              out->linked_description, out->linked_class);
            yyjson_doc_free(doc);
            return false;
        }
    }
    char words[200];
    if (linked >= 0)
        std::snprintf(words, sizeof(words), "the source %s linked to the engine's capture stream", source);
    else
        std::snprintf(words, sizeof(words), "the default source %s", source);
    put(out->node_name, sizeof(out->node_name), source);
    int_of(yyjson_obj_get(node, "id"), &out->node_id);
    yyjson_val* nprops = path(node, "info", "props");
    int_of(yyjson_obj_get(nprops, "api.alsa.pcm.card"), &out->card);
    int_of(yyjson_obj_get(nprops, "device.id"), &out->device_id);
    int_of(yyjson_obj_get(nprops, "card.profile.device"), &out->profile_device);
    yyjson_val* nparams = path(node, "info", "params", "Props");
    if (yyjson_is_arr(nparams)) {
        yyjson_val* props = yyjson_arr_get_first(nparams);
        yyjson_val* cv = yyjson_obj_get(props, "channelVolumes");
        if (yyjson_is_arr(cv) && yyjson_arr_size(cv) <= 64) out->channels = static_cast<int>(yyjson_arr_size(cv));
        out->soft_unity = software_at_unity(props);
    }
    if (out->device_id < 0) {
        std::snprintf(problem, pn, "gives %s no device (not a card's input)", words);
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
        std::snprintf(problem, pn, "does not list the device %d of %s", out->device_id, words);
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
        out->soft_unity = out->soft_unity && software_at_unity(props);
        yyjson_val* base = yyjson_obj_get(props, "volumeBase");
        if (yyjson_is_num(base)) out->base_volume = yyjson_get_num(base);
        yyjson_val* cv = yyjson_obj_get(props, "channelVolumes");
        if (yyjson_is_arr(cv) && yyjson_is_num(yyjson_arr_get_first(cv))) {
            out->route_volume = yyjson_get_num(yyjson_arr_get_first(cv));
            if (out->channels == 0 && yyjson_arr_size(cv) <= 64) out->channels = static_cast<int>(yyjson_arr_size(cv));
        }
        break;
    }
    yyjson_doc_free(doc);
    if (out->nroutes == 0) {
        std::snprintf(problem, pn, "lists no input route for %s", words);
        return false;
    }
    return true;
}
