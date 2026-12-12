#include "codec_parse.h"

#include <cstdio>
#include <cstdlib>
#include <cstring>

namespace {

// One line of the text: [p, end) without the line break.
struct Line {
    const char* p;
    const char* end;
};

bool next_line(const char** cur, const char* stop, Line* out) {
    if (*cur >= stop) return false;
    const char* e = static_cast<const char*>(std::memchr(*cur, '\n', static_cast<size_t>(stop - *cur)));
    if (e == nullptr) e = stop;
    out->p = *cur;
    out->end = (e > *cur && e[-1] == '\r') ? e - 1 : e;
    *cur = e < stop ? e + 1 : stop;
    return true;
}

// The line with its leading spaces skipped starts with `prefix`; returns what follows, or null.
const char* after(const Line& l, const char* prefix) {
    const char* q = l.p;
    while (q < l.end && (*q == ' ' || *q == '\t')) ++q;
    const size_t n = std::strlen(prefix);
    if (static_cast<size_t>(l.end - q) < n || std::memcmp(q, prefix, n) != 0) return nullptr;
    return q + n;
}

int type_of(const char* br, const char* end) {
    struct T {
        const char* text;
        int type;
    };
    static const T kTypes[] = {{"[Pin Complex]", CODEC_PIN},   {"[Audio Input]", CODEC_INPUT},
                               {"[Audio Mixer]", CODEC_MIXER}, {"[Audio Selector]", CODEC_SELECTOR},
                               {"[Audio Output]", CODEC_OUTPUT}};
    for (const T& t : kTypes) {
        const size_t n = std::strlen(t.text);
        if (static_cast<size_t>(end - br) >= n && std::memcmp(br, t.text, n) == 0) return t.type;
    }
    return CODEC_OTHER;
}

void put(char* dst, size_t n, const char* src, size_t len) {
    if (n == 0) return;
    if (len >= n) len = n - 1;
    std::memcpy(dst, src, len);
    dst[len] = 0;
}

const CodecControl* control_of(const CodecInfo* c, const char* element) {
    char want[sizeof(CodecControl::name) + 32];  // an element's name and " Volume"; a longer one matches no control
    if (std::snprintf(want, sizeof(want), "%s Volume", element) >= static_cast<int>(sizeof(want))) return nullptr;
    for (int i = 0; i < c->ncontrols; ++i)
        if (std::strcmp(c->controls[i].name, want) == 0) return &c->controls[i];
    return nullptr;
}

// The pins a node reaches through its connections (mixers and selectors followed), counted by kind.
void reach(const CodecInfo* c, int nid, int depth, bool* seen, int* analog, int* digital, int* first_analog) {
    if (depth > 8) return;
    const CodecNode* n = codec_node(c, nid);
    if (n == nullptr) return;
    const int idx = static_cast<int>(n - c->nodes);
    if (seen[idx]) return;
    seen[idx] = true;
    if (n->type == CODEC_PIN) {
        if (n->digital) {
            ++*digital;
        } else {
            if (*analog == 0) *first_analog = n->nid;
            ++*analog;
        }
        return;
    }
    for (int k = 0; k < n->nconn; ++k) reach(c, n->conn[k], depth + 1, seen, analog, digital, first_analog);
}

void reach_counts(const CodecInfo* c, int nid, int* analog, int* digital, int* first_analog) {
    bool seen[kCodecMaxNodes] = {};
    *analog = *digital = 0;
    *first_analog = -1;
    const CodecNode* n = codec_node(c, nid);
    if (n == nullptr) return;
    seen[n - c->nodes] = true;  // start below the node itself
    for (int k = 0; k < n->nconn; ++k) reach(c, n->conn[k], 1, seen, analog, digital, first_analog);
}

bool reaches(const CodecInfo* c, int from, int target, int depth, bool* seen) {
    if (from == target) return true;
    if (depth > 8) return false;
    const CodecNode* n = codec_node(c, from);
    if (n == nullptr) return false;
    const int idx = static_cast<int>(n - c->nodes);
    if (seen[idx]) return false;
    seen[idx] = true;
    if (n->type == CODEC_PIN) return false;
    for (int k = 0; k < n->nconn; ++k)
        if (reaches(c, n->conn[k], target, depth + 1, seen)) return true;
    return false;
}

// The one converter that records now, or null when none or several do.
const CodecNode* streaming_input(const CodecInfo* c) {
    const CodecNode* found = nullptr;
    for (int i = 0; i < c->nnodes; ++i) {
        const CodecNode* n = &c->nodes[i];
        if (n->type != CODEC_INPUT || !n->streaming) continue;
        if (found != nullptr) return nullptr;
        found = n;
    }
    return found;
}

}  // namespace

bool codec_parse(const char* text, size_t len, CodecInfo* out) {
    std::memset(out, 0, sizeof(*out));
    const char* cur = text;
    const char* stop = text + len;
    Line l;
    CodecNode* node = nullptr;
    bool want_conn_list = false;
    while (next_line(&cur, stop, &l)) {
        const char* v;
        if (want_conn_list) {
            want_conn_list = false;
            // "     0x0c* 0x0d": the connections, the one in use marked with '*'
            const char* q = l.p;
            while (q < l.end && node != nullptr) {
                while (q < l.end && (*q == ' ' || *q == '\t' || *q == '*')) ++q;
                if (q >= l.end) break;
                char* e = nullptr;
                const long nid = std::strtol(q, &e, 16);
                if (e == q) break;
                if (node->nconn < kCodecMaxConnections) node->conn[node->nconn++] = static_cast<int>(nid);
                q = e;
            }
            continue;
        }
        if ((v = after(l, "Codec: ")) != nullptr && out->codec[0] == 0) {
            put(out->codec, sizeof(out->codec), v, static_cast<size_t>(l.end - v));
        } else if (l.p < l.end && *l.p == 'N' && (v = after(l, "Node 0x")) != nullptr) {
            if (out->nnodes >= kCodecMaxNodes) {
                node = nullptr;
                continue;
            }
            node = &out->nodes[out->nnodes++];
            char* e = nullptr;
            node->nid = static_cast<int>(std::strtol(v, &e, 16));
            const char* br = static_cast<const char*>(std::memchr(v, '[', static_cast<size_t>(l.end - v)));
            node->type = br != nullptr ? type_of(br, l.end) : CODEC_OTHER;
        } else if (node != nullptr && (v = after(l, "Control: name=\"")) != nullptr) {
            const char* q = static_cast<const char*>(std::memchr(v, '"', static_cast<size_t>(l.end - v)));
            if (q != nullptr && out->ncontrols < kCodecMaxControls) {
                CodecControl* k = &out->controls[out->ncontrols++];
                put(k->name, sizeof(k->name), v, static_cast<size_t>(q - v));
                k->nid = node->nid;
            }
        } else if (node != nullptr && (v = after(l, "Conn = ")) != nullptr) {
            const char* q = v;
            while (q < l.end && *q != ',') ++q;
            put(node->conn_type, sizeof(node->conn_type), v, static_cast<size_t>(q - v));
            node->has_conn_type = true;
            node->digital = std::strcmp(node->conn_type, "Digital") == 0;
        } else if (node != nullptr && (v = after(l, "Converter: stream=")) != nullptr) {
            node->streaming = std::strtol(v, nullptr, 10) != 0;
        } else if (node != nullptr && after(l, "Connection: ") != nullptr) {
            want_conn_list = true;
        }
    }
    return out->nnodes > 0;
}

const CodecNode* codec_node(const CodecInfo* c, int nid) {
    for (int i = 0; i < c->nnodes; ++i)
        if (c->nodes[i].nid == nid) return &c->nodes[i];
    return nullptr;
}

ControlKind codec_kind(const CodecInfo* c, const char* element, int* node, char* where, size_t wn) {
    *node = -1;
    if (wn > 0) where[0] = 0;
    const CodecControl* k = control_of(c, element);
    if (k == nullptr) {
        std::snprintf(where, wn, "not in the codec's description");
        return KIND_UNKNOWN;
    }
    *node = k->nid;
    const CodecNode* n = codec_node(c, k->nid);
    if (n == nullptr) {
        std::snprintf(where, wn, "node 0x%02x not described", k->nid);
        return KIND_UNKNOWN;
    }
    int analog = 0, digital = 0, first_analog = -1;
    switch (n->type) {
    case CODEC_PIN:
        if (!n->has_conn_type) {
            std::snprintf(where, wn, "pin 0x%02x, connection not stated", n->nid);
            return KIND_UNKNOWN;
        }
        if (n->digital) {
            std::snprintf(where, wn, "pin 0x%02x, digital connection", n->nid);
            return KIND_DIGITAL;
        }
        std::snprintf(where, wn, "pin 0x%02x, analog connection (%s)", n->nid, n->conn_type);
        return KIND_ANALOG;
    case CODEC_MIXER:
    case CODEC_SELECTOR:
        reach_counts(c, n->nid, &analog, &digital, &first_analog);
        if (analog > 0 && digital == 0) {
            std::snprintf(where, wn, "%s 0x%02x, analog inputs", n->type == CODEC_MIXER ? "mixer" : "selector", n->nid);
            return KIND_ANALOG;
        }
        if (digital > 0 && analog == 0) {
            std::snprintf(where, wn, "%s 0x%02x, digital inputs", n->type == CODEC_MIXER ? "mixer" : "selector",
                          n->nid);
            return KIND_DIGITAL;
        }
        std::snprintf(where, wn, "%s 0x%02x, mixed inputs", n->type == CODEC_MIXER ? "mixer" : "selector", n->nid);
        return KIND_UNKNOWN;
    case CODEC_INPUT: {
        const CodecNode* rec = streaming_input(c);
        const CodecNode* conv = (rec != nullptr) ? rec : n;
        reach_counts(c, conv->nid, &analog, &digital, &first_analog);
        char on[24] = "";
        if (conv != n) std::snprintf(on, sizeof(on), " (records for 0x%02x)", n->nid);
        if (digital > 0 && analog == 0) {
            std::snprintf(where, wn, "converter 0x%02x%s, digital input", conv->nid, on);
            return KIND_DIGITAL;
        }
        if (analog > 0) {
            std::snprintf(where, wn, "converter 0x%02x%s, analog input", conv->nid, on);
            return KIND_UNKNOWN;
        }
        std::snprintf(where, wn, "converter 0x%02x%s, no input pin", conv->nid, on);
        return KIND_UNKNOWN;
    }
    default:
        std::snprintf(where, wn, "node 0x%02x", n->nid);
        return KIND_UNKNOWN;
    }
}

bool codec_in_path(const CodecInfo* c, const char* element, int pin_in_use) {
    const CodecControl* k = control_of(c, element);
    if (k == nullptr) return false;
    const CodecNode* n = codec_node(c, k->nid);
    if (n == nullptr) return false;
    if (n->type == CODEC_INPUT) return true;
    if (n->type == CODEC_PIN && pin_in_use >= 0) return n->nid == pin_in_use;
    const CodecNode* rec = streaming_input(c);
    if (rec == nullptr) return false;
    bool seen[kCodecMaxNodes] = {};
    return reaches(c, rec->nid, n->nid, 0, seen);
}

int codec_pin_of_label(const CodecInfo* c, const char* label) {
    char element[80];
    std::snprintf(element, sizeof(element), "%s Boost", label);
    const CodecControl* k = control_of(c, element);
    if (k == nullptr) return -1;
    const CodecNode* n = codec_node(c, k->nid);
    return (n != nullptr && n->type == CODEC_PIN) ? n->nid : -1;
}
