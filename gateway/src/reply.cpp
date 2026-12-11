// Replies by origin (reply.h; notes/framework/interfaces.md, Section 8.3): the origin of the running code, the tagged
// replies, and the state's field `replies`.
#include "reply.h"

#include <cstdlib>
#include <cstring>
#include <map>

static thread_local int t_origin = 0;

int gw_origin() { return t_origin; }

GwOrigin::GwOrigin(int page) : saved(t_origin) { t_origin = page > 0 || page == kGwRouteOrigin ? page : 0; }

// A tag that names a page, or the route's (reply.h); 0 and other values name none.
static bool tagged(int page) { return page > 0 || page == kGwRouteOrigin; }

GwOrigin::~GwOrigin() { t_origin = saved; }

GwReply& GwReply::operator=(const std::string& s) {
    text = s;
    page = text.empty() ? 0 : t_origin;
    return *this;
}

GwReply& GwReply::operator=(const char* s) { return *this = std::string(s != nullptr ? s : ""); }

GwReply& GwReply::operator+=(const std::string& s) { return *this = text + s; }

void GwReply::set(const std::string& s, int from_page) {
    text = s;
    page = text.empty() || !tagged(from_page) ? 0 : from_page;
}

// The tags by path, with the text each was given (as the state message writes it), so that a tag whose reply was
// replaced since by a reply stored without one is dropped rather than carried over to the new text. Every use holds the
// gateway lock (gw.h).
struct ReplyTag {
    int page;
    std::string text;
};
static std::map<std::string, ReplyTag> g_tags;

void gw_reply_tag(const std::string& path, const std::string& text, int page) {
    if (page == -1) page = t_origin;
    if (text.empty() || !tagged(page)) {
        g_tags.erase(path);
        return;
    }
    g_tags[path] = ReplyTag{page, utf8_valid(text)};
}

void jset_reply(yyjson_mut_doc* d, yyjson_mut_val* obj, const char* key, const GwReply& r, const std::string& path) {
    jset_str(d, obj, key, r.text);
    gw_reply_tag(path, r.text, r.page);
}

// The value at a path of the state message: members by name, a list's elements by their index from 0.
static yyjson_mut_val* at_path(yyjson_mut_val* v, const std::string& path) {
    size_t start = 0;
    while (v != nullptr) {
        const size_t dot = path.find('.', start);
        const std::string key = path.substr(start, dot == std::string::npos ? std::string::npos : dot - start);
        if (yyjson_mut_is_obj(v)) {
            v = yyjson_mut_obj_getn(v, key.data(), key.size());
        } else if (yyjson_mut_is_arr(v) && !key.empty() && key.find_first_not_of("0123456789") == std::string::npos) {
            v = yyjson_mut_arr_get(v, static_cast<size_t>(std::strtoull(key.c_str(), nullptr, 10)));
        } else {
            return nullptr;
        }
        if (dot == std::string::npos) return v;
        start = dot + 1;
    }
    return nullptr;
}

void gw_replies_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    yyjson_mut_val* out = yyjson_mut_obj(d);
    for (auto it = g_tags.begin(); it != g_tags.end();) {
        yyjson_mut_val* v = at_path(m, it->first);
        const bool same = v != nullptr && yyjson_mut_is_str(v) && yyjson_mut_get_len(v) == it->second.text.size() &&
                          std::memcmp(yyjson_mut_get_str(v), it->second.text.data(), it->second.text.size()) == 0;
        if (!same) {
            it = g_tags.erase(it);
            continue;
        }
        jset_int(d, out, it->first.c_str(), it->second.page);
        ++it;
    }
    jset_val(d, m, "replies", out);
}

void gw_replies_reset() { g_tags.clear(); }

std::string gw_page_id_message(int page) { return "{\"type\":\"page\",\"id\":" + std::to_string(page) + "}"; }
