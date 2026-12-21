// Checks of the REST front end and the remote page (notes/framework/framework_plan.md, Section 50.9; interfaces.md,
// Section 39), through the gateway's own server on a loopback port, with a stand-in for the engine's commands. One line
// per check: ok or FAIL, the name, the value, the reference, the error and the tolerance; at the end the number that
// failed, and exit code 1 if any failed.
//
//   1. The remote page: none before the first request to /api/v1/; one after it, which page_count leaves out and
//      page_ids names; no views at first.
//   2. GET /api/v1/state: the state message, one field of it with field=, a field it does not have; the state's remote
//      field null before any change.
//   3. CORS and no guard: a preflight answered with an ok status (CivetWeb's own answer) and the headers a page of
//      another site needs, an OPTIONS without a preflight's headers answered by the route; a POST that carries
//      another site's Origin taken; every answer, errors included, allows any origin and exposes the sequence headers.
//   4. POST /api/v1/message: a tone set, its reply tagged for the remote page in the answer, the state following it,
//      the program's last change in the state (a views message not counted); an engine's refusal in the replies;
//      wrong requests refused (not JSON, no type, a bad wait, a GET, a body over 1 MiB), a body over 64 KiB taken
//      (the limit until the curve fit's requests, interfaces.md, Section 13.8).
//   5. GET /api/v1/traces/{name}: a scope frame byte for byte with its sequence number and input span; after=N with a
//      wait that ends with no content, and one that ends when the next frame comes; a text message by its type; a name
//      under which nothing came, with the view to ask for.
//   6. Messages to the remote page alone, gathered in the answer: the FRA's reply to a start.
//   7. wait=S: an impedance sweep that the remote page started keeps the request waiting until S; a wait ends when the
//      sweep ends, well before S.
//   8. wait=S for the STI levels' measurement of a file (plan Section 50.11): not done while it runs; done when the
//      main loop's passes end it, its end among the replies of the remote page that started it.
#include <algorithm>
#include <cctype>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <map>
#include <memory>
#include <mutex>
#include <random>
#include <string>
#include <system_error>
#include <thread>
#include <vector>

#include "civetweb.h"
#include "gw.h"
#include "impedance.h"
#include "modules.h"
#include "remote.h"
#include "server.h"
#include "sti_levels.h"

static int g_checks = 0, g_failed = 0;

static void report(bool ok, const std::string& name, const std::string& value, const std::string& ref, double err,
                   double tol) {
    ++g_checks;
    if (!ok) ++g_failed;
    std::printf("%s  %s: value %s, reference %s, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL", name.c_str(),
                value.c_str(), ref.c_str(), err, tol);
}

static void check_text(const std::string& name, const std::string& v, const std::string& r) {
    report(v == r, name, "\"" + v + "\"", "\"" + r + "\"", v == r ? 0.0 : 1.0, 0.0);
}

static void check_int(const std::string& name, long long v, long long r) {
    report(v == r, name, std::to_string(v), std::to_string(r), static_cast<double>(v > r ? v - r : r - v), 0.0);
}

static void check_bool(const std::string& name, bool v, bool r) {
    report(v == r, name, v ? "true" : "false", r ? "true" : "false", v == r ? 0.0 : 1.0, 0.0);
}

// A value within [lo, hi]: the error is the distance outside, the tolerance the interval's half width.
static void check_range(const std::string& name, double v, double lo, double hi) {
    const double err = v < lo ? lo - v : v > hi ? v - hi : 0.0;
    char vb[48], rb[64];
    std::snprintf(vb, sizeof(vb), "%.3f", v);
    std::snprintf(rb, sizeof(rb), "%.3f to %.3f", lo, hi);
    report(err == 0.0, name, vb, rb, err, (hi - lo) / 2);
}

static void check_contains(const std::string& name, const std::string& v, const std::string& part) {
    const bool ok = v.find(part) != std::string::npos;
    report(ok, name, "\"" + v + "\"", "contains \"" + part + "\"", ok ? 0.0 : 1.0, 0.0);
}

// ---- JSON -----------------------------------------------------------------------------------------------------------

struct Json {
    yyjson_doc* doc = nullptr;
    yyjson_val* root = nullptr;
    explicit Json(const std::string& text) {
        doc = yyjson_read(text.data(), text.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
        root = doc ? yyjson_doc_get_root(doc) : nullptr;
    }
    ~Json() {
        if (doc) yyjson_doc_free(doc);
    }
    Json(const Json&) = delete;
    Json& operator=(const Json&) = delete;
};

static yyjson_val* at(yyjson_val* v, const std::string& path) {  // "a.b.0": members and list indices
    size_t start = 0;
    while (v != nullptr) {
        const size_t dot = path.find('.', start);
        const std::string key = path.substr(start, dot == std::string::npos ? std::string::npos : dot - start);
        if (yyjson_is_arr(v))
            v = yyjson_arr_get(v, static_cast<size_t>(std::atoi(key.c_str())));
        else
            v = yyjson_obj_get(v, key.c_str());
        if (dot == std::string::npos) break;
        start = dot + 1;
    }
    return v;
}

static std::string json_of(yyjson_val* v);

// A reply of a POST's answer by its path, which has dots of its own ("tone.message").
static yyjson_val* reply_at(yyjson_val* root, const char* path) {
    yyjson_val* r = root ? yyjson_obj_get(root, "replies") : nullptr;
    return yyjson_is_obj(r) ? yyjson_obj_get(r, path) : nullptr;
}

static std::string json_of(yyjson_val* v) {
    if (v == nullptr) return "(absent)";
    if (yyjson_is_str(v)) return std::string(yyjson_get_str(v), yyjson_get_len(v));
    size_t len = 0;
    char* t = yyjson_val_write(v, 0, &len);
    std::string s = t ? std::string(t, len) : "?";
    std::free(t);
    return s;
}

// ---- HTTP -----------------------------------------------------------------------------------------------------------

static int g_port = 0;

struct Reply {
    int status = 0;
    std::string body;
    std::map<std::string, std::string> headers;  // by lower-case name
    double seconds = 0.0;
    std::string header(const char* name) const {
        const auto it = headers.find(name);
        return it == headers.end() ? "(absent)" : it->second;
    }
};

static std::string lower(std::string s) {
    for (char& ch : s) ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
    return s;
}

// One request; the caller holds no lock (the routes take it).
static Reply http(const std::string& method, const std::string& path, const std::string& body = "",
                  const std::string& headers = "") {
    char err[160] = {};
    Reply out;
    const double t0 = mono_seconds();
    mg_connection* c = mg_download("127.0.0.1", g_port, 0, err, sizeof(err),
                                   "%s %s HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Length: %zu\r\nConnection: close\r\n"
                                   "%s\r\n%s",
                                   method.c_str(), path.c_str(), body.size(), headers.c_str(), body.c_str());
    if (!c) {
        std::printf("HTTP request failed: %s\n", err);
        return out;
    }
    const mg_response_info* info = mg_get_response_info(c);
    if (info) {
        out.status = info->status_code;
        for (int i = 0; i < info->num_headers; ++i)
            out.headers[lower(info->http_headers[i].name)] = info->http_headers[i].value;
    }
    char data[8192];
    int n;
    while ((n = mg_read(c, data, sizeof(data))) > 0) out.body.append(data, static_cast<size_t>(n));
    mg_close_connection(c);
    out.seconds = mono_seconds() - t0;
    return out;
}

static Reply post(const std::string& path, const std::string& body, const std::string& headers = "") {
    return http("POST", path, body, "Content-Type: application/json\r\n" + headers);
}

// ---- the stand-in for the engine -------------------------------------------------------------------------------------

static std::mutex g_hook_mu;
static std::map<uint32_t, std::string> g_refuse;  // code -> the engine's reply to a refusal

static void stand_in(uint32_t code, uint32_t, const std::vector<double>& args, const std::vector<int64_t>&,
                     const char*, CmdResult* out) {
    std::lock_guard<std::mutex> lk(g_hook_mu);
    out->status = CS_DONE;
    out->result_code = 0;
    for (double& r : out->results) r = 0.0;
    std::snprintf(out->reply, sizeof(out->reply), "ok");
    const auto it = g_refuse.find(code);
    if (it != g_refuse.end()) {
        out->result_code = 2;
        std::snprintf(out->reply, sizeof(out->reply), "%s", it->second.c_str());
        return;
    }
    if (code == CMD_FRA_START) {
        out->results[0] = 41.0;  // the run
        out->results[1] = 10.0;  // its steps
    } else {
        out->results[0] = 1.0;
        out->results[1] = args.size() > 1 ? args[1] : 0.1;
        out->results[2] = 100.0;
    }
}

static void refuse(uint32_t code, const char* reply) {
    std::lock_guard<std::mutex> lk(g_hook_mu);
    if (reply == nullptr)
        g_refuse.erase(code);
    else
        g_refuse[code] = reply;
}

// ---- the checks ------------------------------------------------------------------------------------------------------

static const char kAnotherSite[] = "Origin: http://plugin.example\r\n";

static void check_cors(const std::string& name, const Reply& r) {
    check_text(name + ": Access-Control-Allow-Origin", r.header("access-control-allow-origin"), "*");
}

static void check_page_and_state() {
    check_int("no remote page before the first request to /api/v1/", remote_page_id(), 0);
    Reply r = http("GET", "/api/v1/state");
    check_int("GET /api/v1/state: status", r.status, 200);
    check_cors("GET /api/v1/state", r);
    {
        Json j(r.body);
        check_text("GET /api/v1/state: the state message", json_of(at(j.root, "type")), "state");
        check_text("the state's remote before any change", json_of(at(j.root, "remote")), "null");
    }
    const int page = remote_page_id();
    check_bool("a remote page after the first request", page > 0, true);
    check_int("page_count leaves the remote page out", page_count(), 0);
    bool listed = false;
    for (int id : page_ids()) listed = listed || id == page;
    check_bool("page_ids names the remote page", listed, true);
    check_int("the remote page's views at first: none", static_cast<long long>(page_views(page)), 0);
    r = http("GET", "/api/v1/state?field=running");
    check_int("GET /api/v1/state?field=running: status", r.status, 200);
    check_text("GET /api/v1/state?field=running: the field", r.body, "true");
    r = http("GET", "/api/v1/state?field=no.such.field");
    check_int("a field the state does not have: status", r.status, 404);
    check_cors("a field the state does not have", r);
    r = http("POST", "/api/v1/state", "{}");
    check_int("POST /api/v1/state: status", r.status, 405);
}

static void check_preflight_and_origin() {
    Reply r = http("OPTIONS", "/api/v1/message", "",
                   std::string(kAnotherSite) + "Access-Control-Request-Method: POST\r\n"
                                               "Access-Control-Request-Headers: content-type\r\n");
    // CivetWeb answers a preflight itself, with its defaults (an ok status, 200; the method and headers asked for)
    report(r.status == 200 || r.status == 204, "the preflight of a page of another site: an ok status",
           std::to_string(r.status), "200 or 204", r.status == 200 || r.status == 204 ? 0.0 : 1.0, 0.0);
    check_cors("the preflight", r);
    check_contains("the preflight: Access-Control-Allow-Methods", r.header("access-control-allow-methods"), "POST");
    check_contains("the preflight: Access-Control-Allow-Headers (any case)",
                   lower(r.header("access-control-allow-headers")), "content-type");
    r = http("OPTIONS", "/api/v1/traces/scope", "", kAnotherSite);
    check_int("an OPTIONS without Access-Control-Request-Method, answered by the route: status", r.status, 204);
    check_contains("the route's answer: Access-Control-Allow-Headers", r.header("access-control-allow-headers"),
                   "Content-Type");
    r = post("/api/v1/message", R"({"type":"tone","freq_hz":1000,"dbfs":-20,"on":true})", kAnotherSite);
    check_int("a POST with another site's Origin is taken: status", r.status, 200);
    check_cors("the POST with another site's Origin", r);
    check_contains("the answer exposes the sequence headers", r.header("access-control-expose-headers"),
                   "Message-Sequence");
    Json j(r.body);
    check_text("the tone's reply, in the answer", json_of(reply_at(j.root, "tone.message")), "ok");
    check_text("the answer's type", json_of(at(j.root, "type")), "tone");
    check_text("the answer's done, with no run started", json_of(at(j.root, "done")), "true");
    check_int("the answer names the remote page", static_cast<long long>(yyjson_get_sint(at(j.root, "page"))),
              remote_page_id());
}

static void check_message() {
    Reply r = http("GET", "/api/v1/state?field=tone.freq_hz");
    const double f = std::atof(r.body.c_str());
    report(f == 1000.0, "the state follows the tone the program set, Hz", r.body, "1000", std::fabs(f - 1000.0), 0.0);
    r = http("GET", "/api/v1/state?field=remote");
    {
        Json j(r.body);
        check_text("the program's last change: its type", json_of(at(j.root, "type")), "tone");
        check_text("the program's last change: its address", json_of(at(j.root, "address")), "127.0.0.1");
        check_text("the program's last change: its count", json_of(at(j.root, "count")), "1");
        const double t = yyjson_get_num(at(j.root, "time"));
        const double now = std::chrono::duration<double>(std::chrono::system_clock::now().time_since_epoch()).count();
        check_range("the program's last change: its time, s before now", now - t, 0.0, 60.0);
    }
    r = post("/api/v1/message", R"({"type":"views","scope":true,"fra":true})");
    check_int("a views message: status", r.status, 200);
    check_bool("the remote page shows the scope and the FRA after its views message",
               (page_views(remote_page_id()) & ((1u << V_SCOPE) | (1u << V_FRA))) == ((1u << V_SCOPE) | (1u << V_FRA)),
               true);
    r = http("GET", "/api/v1/state?field=remote.count");
    check_text("a views message is no change the pages show", r.body, "1");

    refuse(CMD_TONE_SET, "the level is too high");
    r = post("/api/v1/message", R"({"type":"tone","freq_hz":2000,"dbfs":-20,"on":true})");
    {
        Json j(r.body);
        check_contains("an engine's refusal, in the answer's replies", json_of(reply_at(j.root, "tone.message")),
                       "the level is too high");
    }
    refuse(CMD_TONE_SET, nullptr);

    r = post("/api/v1/message", "not JSON");
    check_int("a body that is not JSON: status", r.status, 400);
    check_cors("a body that is not JSON", r);
    r = post("/api/v1/message", R"({"freq_hz":1})");
    check_int("a message without a type: status", r.status, 400);
    r = post("/api/v1/message?wait=soon", R"({"type":"run","running":true})");
    check_int("a wait that is not a number: status", r.status, 400);
    r = post("/api/v1/message?wait=-1", R"({"type":"run","running":true})");
    check_int("a negative wait: status", r.status, 400);
    r = http("GET", "/api/v1/message");
    check_int("GET /api/v1/message: status", r.status, 405);
    // a message that changes nothing (display without max_rate), long enough to need the larger limit
    r = post("/api/v1/message", "{\"type\":\"display\",\"pad\":\"" + std::string(70000, 'x') + "\"}");
    check_int("a body over 64 KiB, within 1 MiB: status", r.status, 200);
    r = post("/api/v1/message", "{\"type\":\"run\",\"pad\":\"" + std::string(1100000, 'x') + "\"}");
    check_int("a body over 1 MiB: status", r.status, 413);
    r = http("GET", "/api/v1/nothing");
    check_int("a path under /api/v1/ that is no route: status", r.status, 404);
    check_cors("a path that is no route", r);
}

static std::string scope_frame(float value) {
    std::string data = bin_header(1, 1, 4, 0, 0.0, 1.0 / 48000);
    const float v[4] = {value, -value, value / 2, 0.0f};
    bin_append_f32s(&data, v, 4);
    return data;
}

static void check_traces() {
    const std::string f1 = scope_frame(0.5f), f2 = scope_frame(0.25f);
    gw_lock();
    gw_send_frame(V_SCOPE, f1, 1000, 5800);
    gw_unlock();
    Reply r = http("GET", "/api/v1/traces/scope");
    check_int("GET /api/v1/traces/scope: status", r.status, 200);
    check_text("the scope frame's type", r.header("content-type"), "application/octet-stream");
    check_bool("the scope frame byte for byte as the pages get it", r.body == f1, true);
    const std::string seq_text = r.header("message-sequence");
    const long long seq = std::atoll(seq_text.c_str());
    check_bool("the frame's sequence number, 1 or more", seq >= 1, true);
    check_text("the frame's first index", r.header("message-first-index"), "1000");
    check_text("the frame's end index", r.header("message-end-index"), "5800");
    r = http("GET", "/api/v1/traces/scope?after=" + std::to_string(seq) + "&wait=0.3");
    check_int("after=N with nothing newer in 0.3 s: status", r.status, 204);
    check_range("after=N with nothing newer: the wait, s", r.seconds, 0.25, 2.0);
    std::thread later([&]() {
        std::this_thread::sleep_for(std::chrono::milliseconds(300));
        gw_lock();
        gw_send_frame(V_SCOPE, f2, 5800, 10600);
        gw_unlock();
    });
    r = http("GET", "/api/v1/traces/scope?after=" + std::to_string(seq) + "&wait=5");
    later.join();
    check_int("after=N with the next frame coming: status", r.status, 200);
    check_bool("after=N: the next frame", r.body == f2, true);
    check_text("after=N: its sequence number", r.header("message-sequence"), std::to_string(seq + 1));
    check_range("after=N: answered when the frame came, s", r.seconds, 0.25, 3.0);
    // a text message by its type
    const std::string status = R"({"type":"fra_status","run":5,"phase":"measuring","done":1,"total":10})";
    gw_lock();
    send_view(V_FRA, status, false);
    gw_unlock();
    r = http("GET", "/api/v1/traces/fra_status");
    check_int("GET /api/v1/traces/fra_status: status", r.status, 200);
    check_text("a text message's type", r.header("content-type"), "application/json");
    check_text("the text message as the pages get it", r.body, status);
    // nothing under a name
    r = http("GET", "/api/v1/traces/histogram");
    check_int("a name under which nothing came: status", r.status, 404);
    Json j(r.body);
    check_text("a name under which nothing came: the view to ask for", json_of(at(j.root, "view")), "histogram");
    check_contains("a name under which nothing came: the error", json_of(at(j.root, "error")), "ask for the view first");
    // the POST's answer lists the sequence numbers
    r = post("/api/v1/message", R"({"type":"run","running":true})");
    Json k(r.body);
    check_text("the POST's answer: the scope's sequence number", json_of(at(k.root, "sequences.scope")),
               std::to_string(seq + 1));
}

static void check_direct_messages() {
    const Reply r = post("/api/v1/message",
                         R"({"type":"fra","action":"start","method":"stepped","low_hz":20,"high_hz":20000,"dbfs":-20,)"
                         R"("points":10,"settle_ms":10,"dwell_ms":100,"output":0,"response":0,"reference":-1})");
    check_int("an FRA start: status", r.status, 200);
    Json j(r.body);
    yyjson_val* msgs = at(j.root, "messages");
    std::string type, run;
    if (yyjson_is_arr(msgs) && yyjson_arr_size(msgs) > 0) {
        type = json_of(at(yyjson_arr_get(msgs, 0), "type"));
        run = json_of(at(yyjson_arr_get(msgs, 0), "run"));
    }
    check_int("the messages to the remote page alone, in the answer",
              yyjson_is_arr(msgs) ? static_cast<long long>(yyjson_arr_size(msgs)) : -1, 1);
    check_text("the message: the FRA's reply", type, "fra_reply");
    check_text("the FRA's reply: the run the stand-in started", run, "41");
}

static void check_wait() {
    Reply r = post("/api/v1/message", R"({"type":"impedance","action":"settings","u1":0,"u2":1})");
    r = post("/api/v1/message?wait=0.4", R"({"type":"impedance","action":"measure","role":"device"})");
    {
        Json j(r.body);
        // the tone of the checks above still plays on output 1, which the reply goes on to say
        check_contains("an impedance sweep started: its reply", json_of(reply_at(j.root, "impedance.message")),
                       "Measuring the device: 10 steps.");
        check_text("the sweep still measures: done", json_of(at(j.root, "done")), "false");
        check_range("the sweep still measures: waited, s", yyjson_get_num(at(j.root, "waited_s")), 0.4, 2.0);
    }
    gw_lock();
    check_bool("impedance_run_going for the remote page", impedance_run_going(remote_page_id()), true);
    check_bool("impedance_run_going for another page", impedance_run_going(remote_page_id() + 100), false);
    gw_unlock();
    std::thread end([]() {
        std::this_thread::sleep_for(std::chrono::milliseconds(400));
        gw_lock();
        impedance_on_fra_status(
            R"({"type":"fra_status","run":41,"phase":"cancelled","done":2,"total":10,"message":"cancelled"})");
        gw_unlock();
    });
    r = post("/api/v1/message?wait=10", R"({"type":"run","running":true})");
    end.join();
    Json j(r.body);
    check_text("the wait ends with the sweep: done", json_of(at(j.root, "done")), "true");
    check_range("the wait ends with the sweep: waited, s", yyjson_get_num(at(j.root, "waited_s")), 0.35, 5.0);
    check_text("the sweep's end, among the replies of the page that started it",
               json_of(reply_at(j.root, "impedance.message")), "The device sweep cancelled: cancelled");
}

// A WAV file of 16-bit samples, one channel: deterministic noise of about -20 dBFS rms.
static bool write_noise_wav(const std::string& path, uint32_t rate, uint32_t frames) {
    FILE* f = std::fopen(path.c_str(), "wb");
    if (!f) return false;
    auto u32 = [f](uint32_t v) { std::fwrite(&v, 4, 1, f); };
    auto u16 = [f](uint16_t v) { std::fwrite(&v, 2, 1, f); };
    std::fwrite("RIFF", 1, 4, f);
    u32(36 + 2 * frames);
    std::fwrite("WAVEfmt ", 1, 8, f);
    u32(16);
    u16(1);  // PCM
    u16(1);
    u32(rate);
    u32(2 * rate);
    u16(2);
    u16(16);
    std::fwrite("data", 1, 4, f);
    u32(2 * frames);
    std::mt19937 gen(7);
    std::normal_distribution<double> nd(0.0, 0.1 * 32767.0);
    for (uint32_t i = 0; i < frames; ++i) {
        const double x = std::max(-32767.0, std::min(32767.0, nd(gen)));
        u16(static_cast<uint16_t>(static_cast<int16_t>(std::lround(x))));
    }
    return std::fclose(f) == 0;
}

// Plan Section 50.11: the STI levels' measurement (here of a file in a data folder of its own) holds the wait of the
// remote page that started it, and its end, which the main loop's pass reads, is among that page's replies.
static void check_sti_wait() {
    const std::filesystem::path dir = std::filesystem::temp_directory_path() /
                                      ("scm-remote-check-" + std::to_string(static_cast<long long>(mono_seconds() * 1e6)));
    std::error_code ec;
    std::filesystem::create_directories(dir, ec);
    const bool wav = write_noise_wav((dir / "noise.wav").string(), 48000, 2 * 48000);
    check_bool("STI: a 2 s WAV of noise in a data folder of its own", wav, true);
    post("/api/v1/message", R"({"type":"record","dir":")" + dir.generic_string() + R"("})");
    post("/api/v1/message",
         R"({"type":"sti","action":"settings","noise":{"source":"file","file":"noise.wav","file_channel":"1"}})");
    Reply r = post("/api/v1/message?wait=0.4", R"({"type":"sti","action":"measure","what":"file"})");
    {
        Json j(r.body);
        check_text("STI: the measurement under way: done", json_of(at(j.root, "done")), "false");
        check_range("STI: the measurement under way: waited, s", yyjson_get_num(at(j.root, "waited_s")), 0.4, 2.0);
    }
    std::thread ticks([]() {  // the main loop's passes, which this check does not run
        std::this_thread::sleep_for(std::chrono::milliseconds(400));
        gw_lock();
        for (int k = 0; k < 20 && sti_levels_run_going(remote_page_id()); ++k) sti_levels_tick(0.0);
        gw_unlock();
    });
    r = post("/api/v1/message?wait=10", R"({"type":"run","running":true})");
    ticks.join();
    Json j(r.body);
    check_text("STI: the wait ends with the measurement: done", json_of(at(j.root, "done")), "true");
    check_range("STI: the wait ends with the measurement: waited, s", yyjson_get_num(at(j.root, "waited_s")), 0.35, 5.0);
    check_text("STI: its end, among the replies of the page that started it",
               json_of(reply_at(j.root, "sti.status.message")), "File's noise measured.");
    std::filesystem::remove_all(dir, ec);
}

int main() {
    gw_init(30.0);
    const uint64_t nonce = static_cast<uint64_t>(mono_seconds() * 1e6);
    g_port = 31000 + static_cast<int>(nonce % 24000);
    char err[160] = {};
    if (!server_start("127.0.0.1", g_port, GATEWAY_DEFAULT_WEB, err, sizeof(err))) {
        std::printf("FAIL server: %s\n1 checks, 1 failed\n", err);
        return 1;
    }
    gw_lock();
    gw_set_command_hook(stand_in);
    G->engine = std::shared_ptr<EngineLink>(new EngineLink(), [](EngineLink*) {});  // asked only whether there is one
    gw_unlock();

    check_page_and_state();
    check_preflight_and_origin();
    check_message();
    check_traces();
    check_direct_messages();
    check_wait();
    check_sti_wait();

    server_stop();
    gw_lock();
    gw_set_command_hook(nullptr);
    G->engine.reset();
    gw_unlock();
    std::printf("%d checks, %d failed\n", g_checks, g_failed);
    return g_failed ? 1 : 0;
}
