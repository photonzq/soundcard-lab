// The REST front end (remote.h; framework_plan.md, Sections 50.4 and 50.9; interfaces.md, Section 39).
#include "remote.h"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <string>
#include <thread>
#include <vector>

#include "civetweb.h"
#include "engine_link.h"
#include "fra_fit.h"
#include "gw.h"
#include "modules.h"
#include "preset.h"
#include "server.h"
#include "sti_levels.h"

namespace {

constexpr size_t kMaxBody = size_t{1} << 20;  // a page message's limit on the WebSocket (server.cpp, ws_data)
constexpr double kPollSeconds = 0.05;        // how often a waiting request asks whether its runs still go

// Every answer's headers: any page may read it (Fetch Standard, §3.3.3 and §3.3.5: "*" for requests without
// credentials), and the headers that are not safelisted are exposed to it, so that a plug-in reads the sequence
// numbers as a program does. Nothing of the routes is cached.
const char kAnswerHeaders[] =
    "Access-Control-Allow-Origin: *\r\n"
    "Access-Control-Expose-Headers: Message-Sequence, Message-First-Index, Message-End-Index\r\n"
    "Cache-Control: no-store\r\n";

// The program's last change (remote_state), guarded by the gateway's lock.
struct LastChange {
    std::string address, type;
    double time = 0.0;  // seconds since 1970
    uint64_t count = 0;
};
LastChange g_change;

double utc_seconds() {
    using namespace std::chrono;
    return duration<double>(system_clock::now().time_since_epoch()).count();
}

void answer(mg_connection* c, int status, const char* type, const std::string& body, const std::string& extra = "") {
    const std::string headers = kAnswerHeaders + extra;
    http_send(c, status, type, body, headers.c_str());
}

void answer_error(mg_connection* c, int status, const std::string& text, const std::string& extra = "",
                  const char* view = nullptr) {
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_str(d, o, "error", text);
    if (view != nullptr) jset_str(d, o, "view", view);
    answer(c, status, "application/json", json_text(d, o), extra);
    yyjson_mut_doc_free(d);
}

const char* method(mg_connection* c) {
    const mg_request_info* ri = mg_get_request_info(c);
    return ri != nullptr && ri->request_method != nullptr ? ri->request_method : "";
}

// A page of another site sends a preflight before a POST with Content-Type application/json (Fetch Standard, §4.8).
// CivetWeb answers a preflight, an OPTIONS request with Origin and Access-Control-Request-Method, before any route
// runs, with its defaults access_control_allow_origin, _methods and _headers "*": 200, any origin, the method and the
// headers asked for, kept 60 s (civetweb.c, "Check for CORS preflight requests"), which is what a page needs (§3.3.3).
// An OPTIONS request without those headers reaches the route, and is answered the same way here.
bool preflight(mg_connection* c) {
    if (std::strcmp(method(c), "OPTIONS") != 0) return false;
    http_send(c, 204, "text/plain", "",
              "Access-Control-Allow-Origin: *\r\n"
              "Access-Control-Allow-Methods: GET, POST, OPTIONS\r\n"
              "Access-Control-Allow-Headers: Content-Type\r\n"
              "Access-Control-Max-Age: 600\r\n");
    return true;
}

// A query's seconds: absent, 0; a finite number of 0 or more; false for anything else.
bool seconds_query(mg_connection* c, const char* name, double* out) {
    *out = 0.0;
    const std::string s = http_query(c, name);
    if (s.empty()) return true;
    char* end = nullptr;
    const double v = std::strtod(s.c_str(), &end);
    if (end == s.c_str() || *end != 0 || !std::isfinite(v) || v < 0.0) return false;
    *out = v;
    return true;
}

// A query's whole number of 0 or more: absent, 0; false for anything else.
bool count_query(mg_connection* c, const char* name, uint64_t* out) {
    *out = 0;
    const std::string s = http_query(c, name);
    if (s.empty()) return true;
    if (s.find_first_not_of("0123456789") != std::string::npos || s.size() > 19) return false;
    *out = std::strtoull(s.c_str(), nullptr, 10);
    return true;
}

// The value at a dotted path of the state: members by name, a list's elements by their index from 0 (as the state's
// replies name their paths, reply.h).
yyjson_val* at_path(yyjson_val* v, const std::string& path) {
    size_t start = 0;
    while (v != nullptr) {
        const size_t dot = path.find('.', start);
        const std::string key = path.substr(start, dot == std::string::npos ? std::string::npos : dot - start);
        if (yyjson_is_obj(v)) {
            v = yyjson_obj_getn(v, key.data(), key.size());
        } else if (yyjson_is_arr(v) && !key.empty() && key.size() < 10 &&
                   key.find_first_not_of("0123456789") == std::string::npos) {
            v = yyjson_arr_get(v, static_cast<size_t>(std::strtoull(key.c_str(), nullptr, 10)));
        } else {
            return nullptr;
        }
        if (dot == std::string::npos) return v;
        start = dot + 1;
    }
    return nullptr;
}

// The view that brings messages of a name, for the answer to a name under which nothing has come; null for none.
const char* view_of(const std::string& name) {
    for (int v = 0; v < V_COUNT; ++v)
        if (name == kViewNames[v]) return kViewNames[v];
    if (name == "lockin_stream") return "lockin";
    if (name == "out_readout") return "out_scope";
    static const char* const kPrefixes[][2] = {{"fra_", "fra"},           {"impedance", "impedance"},
                                               {"sweep", "sweep"},        {"calibration", "calibration"},
                                               {"filter", "filter"},      {"hist", "histogram"},
                                               {"zoom", "zoom"}};
    for (const auto& p : kPrefixes)
        if (name.compare(0, std::strlen(p[0]), p[0]) == 0) return p[1];
    return nullptr;
}

// A view's number by its name (a name view_of gave).
int view_number(const char* view) {
    for (int v = 0; v < V_COUNT; ++v)
        if (std::strcmp(kViewNames[v], view) == 0) return v;
    return 0;
}

// The remote page, made at the first request; the gateway's console says so once.
int the_remote_page() {
    const bool made = remote_page_id() == 0;
    const int page = remote_page();
    if (made) gw_log("a program reached /api/v1/: the remote page is %d (framework_plan.md, Section 50.9)", page);
    return page;
}

// ---- POST /api/v1/message --------------------------------------------------------------------------------------------

int r_message(mg_connection* c, void*) {
    if (preflight(c)) return 204;
    if (std::strcmp(method(c), "POST") != 0) {
        answer_error(c, 405, "POST a page message, a JSON object with its type", "Allow: POST, OPTIONS\r\n");
        return 405;
    }
    double wait_s = 0.0;
    if (!seconds_query(c, "wait", &wait_s)) {
        answer_error(c, 400, "wait: a number of seconds, 0 or more");
        return 400;
    }
    const mg_request_info* ri = mg_get_request_info(c);
    if (ri->content_length > static_cast<long long>(kMaxBody)) {
        answer_error(c, 413, "a page message is at most 1048576 bytes");
        return 413;
    }
    const std::string body = http_body(c);
    if (body.size() > kMaxBody) {
        answer_error(c, 413, "a page message is at most 1048576 bytes");
        return 413;
    }
    Msg m;
    if (!msg_parse(body.data(), body.size(), &m)) {
        answer_error(c, 400, "the body is not a JSON object");
        return 400;
    }
    const std::string kind = mstr(&m, "type", "");
    if (kind.empty()) {
        msg_free(&m);
        answer_error(c, 400, "the message has no type (interfaces.md, Section 8)");
        return 400;
    }
    const int page = the_remote_page();
    m.page = page;
    const uint64_t mark = remote_direct_mark();
    const std::string address = ri->remote_addr;
    gw_lock();
    gw_handle(kind.c_str(), &m);
    // what the pages show for 5 s: every message but those that only set what the remote page itself receives
    if (kind != "views" && kind != "display") {
        g_change.address = address;
        g_change.type = kind;
        g_change.time = utc_seconds();
        ++g_change.count;
        G->state_dirty = true;
    }
    gw_unlock();
    msg_free(&m);

    // the wait for the runs the remote page started, the lock released between the questions
    const double t0 = mono_seconds();
    bool going = false;
    for (;;) {
        gw_lock();
        const bool quit = G->quit;
        going = !quit && remote_runs_going(page);
        gw_unlock();
        const double waited = mono_seconds() - t0;
        if (!going || quit || waited >= wait_s) break;
        std::this_thread::sleep_for(std::chrono::duration<double>(std::min(kPollSeconds, wait_s - waited)));
    }
    const double waited = mono_seconds() - t0;
    gw_lock();
    const std::string state = gw_state_message();
    gw_unlock();

    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_str(d, o, "type", kind);
    jset_int(d, o, "page", page);
    jset_bool(d, o, "done", !going);
    jset_num(d, o, "waited_s", waited);
    // the replies the state tags with the remote page's number, by their paths (interfaces.md, Section 8.3)
    yyjson_mut_val* replies = yyjson_mut_obj(d);
    yyjson_doc* sd = yyjson_read(state.data(), state.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
    if (sd != nullptr) {
        yyjson_val* root = yyjson_doc_get_root(sd);
        yyjson_val* tags = yyjson_obj_get(root, "replies");
        if (yyjson_is_obj(tags)) {
            size_t i, n;
            yyjson_val *k, *v;
            yyjson_obj_foreach(tags, i, n, k, v) {
                if (!yyjson_is_int(v) || yyjson_get_sint(v) != page) continue;
                yyjson_val* text = at_path(root, yyjson_get_str(k));
                if (yyjson_is_str(text)) jset_str(d, replies, yyjson_get_str(k), yyjson_get_str(text));
            }
        }
        yyjson_doc_free(sd);
    }
    jset_val(d, o, "replies", replies);
    yyjson_mut_val* messages = yyjson_mut_arr(d);
    for (const auto& text : remote_direct_since(mark)) {
        yyjson_doc* md = yyjson_read(text->data(), text->size(), YYJSON_READ_ALLOW_INF_AND_NAN);
        if (md == nullptr) continue;
        yyjson_mut_arr_append(messages, yyjson_val_mut_copy(d, yyjson_doc_get_root(md)));
        yyjson_doc_free(md);
    }
    jset_val(d, o, "messages", messages);
    yyjson_mut_val* seqs = yyjson_mut_obj(d);
    for (const auto& s : remote_sequences()) jset_int(d, seqs, s.first.c_str(), static_cast<int64_t>(s.second));
    jset_val(d, o, "sequences", seqs);
    answer(c, 200, "application/json", json_text(d, o));
    yyjson_mut_doc_free(d);
    return 200;
}

// ---- GET /api/v1/state -----------------------------------------------------------------------------------------------

int r_state(mg_connection* c, void*) {
    if (preflight(c)) return 204;
    if (std::strcmp(method(c), "GET") != 0) {
        answer_error(c, 405, "GET the state; changes go through POST /api/v1/message", "Allow: GET, OPTIONS\r\n");
        return 405;
    }
    the_remote_page();
    gw_lock();
    const std::string state = gw_state_message();
    gw_unlock();
    const std::string field = http_query(c, "field");
    if (field.empty()) {
        answer(c, 200, "application/json", state);
        return 200;
    }
    yyjson_doc* sd = yyjson_read(state.data(), state.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
    yyjson_val* v = sd != nullptr ? at_path(yyjson_doc_get_root(sd), field) : nullptr;
    if (v == nullptr) {
        if (sd != nullptr) yyjson_doc_free(sd);
        answer_error(c, 404, "the state has no field " + field);
        return 404;
    }
    size_t len = 0;
    char* text = yyjson_val_write(v, YYJSON_WRITE_ALLOW_INF_AND_NAN, &len);
    const std::string body = text != nullptr ? std::string(text, len) : "null";
    std::free(text);
    yyjson_doc_free(sd);
    answer(c, 200, "application/json", body);
    return 200;
}

// ---- GET /api/v1/traces/{name} ---------------------------------------------------------------------------------------

int r_traces(mg_connection* c, void*) {
    if (preflight(c)) return 204;
    if (std::strcmp(method(c), "GET") != 0) {
        answer_error(c, 405, "GET a trace or a message by its name", "Allow: GET, OPTIONS\r\n");
        return 405;
    }
    const mg_request_info* ri = mg_get_request_info(c);
    static const char kPrefix[] = "/api/v1/traces/";
    const std::string uri = ri->local_uri != nullptr ? ri->local_uri : "";
    const std::string name = uri.size() > sizeof(kPrefix) - 1 ? uri.substr(sizeof(kPrefix) - 1) : "";
    if (name.empty() || name.find('/') != std::string::npos) {
        answer_error(c, 404, "name a trace or a message: /api/v1/traces/{name}");
        return 404;
    }
    uint64_t after = 0;
    double wait_s = 0.0;
    if (!count_query(c, "after", &after) || !seconds_query(c, "wait", &wait_s)) {
        answer_error(c, 400, "after: a sequence number, 0 or more; wait: a number of seconds, 0 or more");
        return 400;
    }
    const int page = the_remote_page();
    RemoteMessage msg;
    if (!remote_latest(name, after, wait_s, &msg)) {
        if (after > 0) {  // nothing newer came in the time given
            answer(c, 204, "text/plain", "", "Message-Sequence: " + std::to_string(after) + "\r\n");
            return 204;
        }
        const char* view = view_of(name);
        std::string text = "nothing has come under " + name;
        if (view != nullptr && !(page_views(page) >> view_number(view) & 1u))
            text += "; ask for the view first: {\"type\": \"views\", \"" + std::string(view) + "\": true}";
        answer_error(c, 404, text, "", view);
        return 404;
    }
    std::string extra = "Message-Sequence: " + std::to_string(msg.seq) + "\r\n";
    if (msg.first_index >= 0) extra += "Message-First-Index: " + std::to_string(msg.first_index) + "\r\n";
    if (msg.end_index >= 0) extra += "Message-End-Index: " + std::to_string(msg.end_index) + "\r\n";
    answer(c, 200, msg.binary ? "application/octet-stream" : "application/json", *msg.data, extra);
    return 200;
}

// ---- any other path under /api/v1/ -----------------------------------------------------------------------------------

int r_other(mg_connection* c, void*) {
    if (preflight(c)) return 204;
    answer_error(c, 404, "the routes are POST /api/v1/message, GET /api/v1/state and GET /api/v1/traces/{name}");
    return 404;
}

}  // namespace

void remote_init() {
    g_change = LastChange{};
    // in this order: CivetWeb tries the patterns in the order they were set, and /api/v1/ takes what the others leave
    server_route("/api/v1/message$", r_message);
    server_route("/api/v1/state$", r_state);
    server_route("/api/v1/traces/", r_traces);
    server_route("/api/v1/", r_other);
}

void remote_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    if (g_change.count == 0) {
        jset_null(d, m, "remote");
        return;
    }
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_str(d, o, "address", g_change.address);
    jset_str(d, o, "type", g_change.type);
    jset_num(d, o, "time", g_change.time);
    jset_int(d, o, "count", static_cast<int64_t>(g_change.count));
    jset_val(d, m, "remote", o);
}

bool remote_runs_going(int page) {
    return fra_run_going(page) || fra_fit_going(page) || sweep_run_going(page) || impedance_run_going(page) ||
           record_run_going(page) || preset_run_going(page) || sti_levels_run_going(page) || zoom_run_going(page);
}
