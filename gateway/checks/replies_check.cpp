// Checks of replies by origin (notes/framework/interfaces.md, Section 8.3, and the message table of Section 8: the
// page message and the state's field replies). One line per check: ok or FAIL, the name, the value, the reference, the
// error and the tolerance; at the end the number that failed, and exit code 1 if any failed.
//
//   1. The page message, through the gateway's own server on a loopback port and WebSocket connections to it: each
//      connection's first message is {"type": "page", "id": N} with the number the server gave it, also while other
//      messages go to every page at the same time, and before the latest trace a new page gets; a page that connects
//      again gets a new number.
//   2. The tags, through gw_handle with a stand-in for the engine's commands: a reply stored while page 3's request is
//      handled is tagged 3; the same text from page 5 is tagged 5; a reply cleared to empty leaves replies; a reply the
//      gateway makes without a request has no tag, also when it repeats a tagged text. For the tone, a tone of the
//      rows, a source, the pass-through, the input and output requests, request_message, the lock-in, the input
//      filter, a generator filter, the calibration, the meters, the persistence and the scope, the Files page's two
//      lines (the Snapshots panel's, and the data folder's for the deletions of a recording or a snapshot), the
//      recorder, the offset and the STI levels. (The input's controls are in the state only with
//      the engine's mapping of them, which input_controls_check builds; their reply is a GwReply like the others.)
//   3. Runs and tasks: the replies at the end of an impedance sweep answer the page that started it, whatever thread
//      reads the end; the offset's measurement, a task the request spawned, answers the page that asked; the replies of
//      the messages the impedance's spot mode sends through the core answer the page whose request sent them; a task
//      spawned while a request is handled keeps its origin, one spawned by the main loop has none.
//   4. Direct replies, through the server: fra_reply, sweep_reply, generator_rows_reply, genfilter_view, filter_view
//      and the impedance service's impedance_result reach the connection that asked and no other; a request through the
//      server is tagged with the number its connection's page message gave.
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <memory>
#include <mutex>
#include <string>
#include <thread>
#include <utility>
#include <vector>

#include "civetweb.h"
#include "generator.h"
#include "gw.h"
#include "impedance.h"
#include "lockin.h"
#include "modules.h"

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

static std::string json_of(yyjson_val* v) {
    if (v == nullptr) return "(absent)";
    size_t len = 0;
    char* t = yyjson_val_write(v, 0, &len);
    std::string s = t ? std::string(t, len) : "?";
    std::free(t);
    return s;
}

// ---- the state message ----------------------------------------------------------------------------------------------

struct State {
    yyjson_doc* doc;
    yyjson_val* root;
};

static State state_now() {  // the caller holds the lock
    const std::string text = gw_state_message();
    State s;
    s.doc = yyjson_read(text.data(), text.size(), 0);
    s.root = s.doc ? yyjson_doc_get_root(s.doc) : nullptr;
    return s;
}

static void state_free(State* s) {
    if (s->doc) yyjson_doc_free(s->doc);
    s->doc = nullptr;
    s->root = nullptr;
}

static yyjson_val* at(yyjson_val* v, const std::string& path) {  // "sources.2.message": members and list indices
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

// The tag replies gives the path (a key of replies, the whole path), -1 when it names none, -2 without replies.
static long long tag_of(const State& s, const std::string& path) {
    yyjson_val* r = s.root ? yyjson_obj_get(s.root, "replies") : nullptr;
    if (r == nullptr || !yyjson_is_obj(r)) return -2;
    yyjson_val* v = yyjson_obj_get(r, path.c_str());
    if (v == nullptr) return -1;
    return yyjson_is_int(v) ? static_cast<long long>(yyjson_get_sint(v)) : -3;
}

static std::string text_of(const State& s, const std::string& path) {
    yyjson_val* v = at(s.root, path);
    if (v == nullptr) return "(absent)";
    return yyjson_is_str(v) ? std::string(yyjson_get_str(v), yyjson_get_len(v)) : json_of(v);
}

// The reply at path in the state message now: its text ("*": any text that is not empty) and its tag (-1: none).
static void expect(const std::string& name, const std::string& path, const std::string& text, long long tag) {
    State s = state_now();
    const std::string got = text_of(s, path);
    if (text == "*")
        report(!got.empty() && got != "(absent)", name + ": " + path, "\"" + got + "\"", "a reply", 0.0, 0.0);
    else
        check_text(name + ": " + path, got, text);
    check_int(name + ": replies[\"" + path + "\"]", tag_of(s, path), tag);
    state_free(&s);
}

// A field of the state message now that is not a reply (a reply's level): its text, with no tag of its own.
static void expect_field(const std::string& name, const std::string& path, const std::string& text) {
    State s = state_now();
    check_text(name + ": " + path, text_of(s, path), text);
    check_int(name + ": replies[\"" + path + "\"], none for a level", tag_of(s, path), -1);
    state_free(&s);
}

// ---- requests -------------------------------------------------------------------------------------------------------

// A page message handled as the core handles one from page `page` (the caller holds the lock).
static void request(int page, const std::string& json) {
    Msg m;
    if (!msg_parse(json.data(), json.size(), &m)) {
        report(false, "the check's request parses", json, "JSON", 1.0, 0.0);
        return;
    }
    m.page = page;
    const std::string kind = mstr(&m, "type", "");
    gw_handle(kind.c_str(), &m);
    msg_free(&m);
}

// A part's handler called directly, as the gateway calls it on its own (no page's request is being handled).
static void direct(void (*fn)(const Msg*), const std::string& json) {
    Msg m;
    if (!msg_parse(json.data(), json.size(), &m)) {
        report(false, "the check's message parses", json, "JSON", 1.0, 0.0);
        return;
    }
    m.page = 0;
    fn(&m);
    msg_free(&m);
}

// The calibration's handler, for direct: a request the gateway handles on its own.
static void calibration_message(const Msg* m) { calibration_handle("calibration", m); }

// A field of the state message now, as text (a number or null as JSON); the caller holds the lock.
static std::string text_of_now(const std::string& path) {
    State s = state_now();
    const std::string t = text_of(s, path);
    state_free(&s);
    return t;
}

static void unlocked_sleep_ms(int ms) {
    gw_unlock();
    std::this_thread::sleep_for(std::chrono::milliseconds(ms));
    gw_lock();
}

static void settle() {  // the generator's tasks done, the lock released meanwhile
    for (int k = 0; k < 5000 && (gen_tasks() > 0 || genfilter_tasks() > 0); ++k) unlocked_sleep_ms(1);
}

// ---- the stand-in for the engine ------------------------------------------------------------------------------------

static std::mutex g_hook_mu;
static std::map<uint32_t, std::string> g_refuse;  // code -> the engine's reply to a refusal
static double g_playing = 0.0;                     // code 43's bits of the sources that play

static void stand_in(uint32_t code, uint32_t target, const std::vector<double>& args, const std::vector<int64_t>& iargs,
                     const char* text, CmdResult* out) {
    (void)target;
    (void)iargs;
    (void)text;
    std::lock_guard<std::mutex> lk(g_hook_mu);
    out->status = CS_DONE;
    out->result_code = 0;
    for (double& r : out->results) r = 0.0;
    std::snprintf(out->reply, sizeof(out->reply), "ok");
    auto it = g_refuse.find(code);
    if (it != g_refuse.end()) {
        out->result_code = 2;
        std::snprintf(out->reply, sizeof(out->reply), "%s", it->second.c_str());
        return;
    }
    if (code == CMD_SOURCE_STATUS) {
        out->results[0] = g_playing;
    } else if (code == CMD_FRA_START) {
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

// ---- WebSocket connections to the gateway's server ------------------------------------------------------------------

struct Client {
    mg_connection* conn = nullptr;
    std::mutex mu;
    std::vector<std::pair<bool, std::string>> msgs;  // (binary, data) in the order they came
};

static int on_data(mg_connection*, int bits, char* data, size_t len, void* user) {
    Client* c = static_cast<Client*>(user);
    const int op = bits & 0x0F;
    if (op == MG_WEBSOCKET_OPCODE_TEXT || op == MG_WEBSOCKET_OPCODE_BINARY) {
        std::lock_guard<std::mutex> lk(c->mu);
        c->msgs.push_back({op == MG_WEBSOCKET_OPCODE_BINARY, std::string(data, len)});
    }
    return 1;
}

static void on_close(const mg_connection*, void*) {}

static int g_port = 0;

static bool open_client(Client* c) {
    char err[200] = {};
    c->conn =
        mg_connect_websocket_client("127.0.0.1", g_port, 0, err, sizeof(err), "/ws", nullptr, on_data, on_close, c);
    if (c->conn == nullptr) report(false, "WebSocket connection", err, "connected", 1.0, 0.0);
    return c->conn != nullptr;
}

static void send_text(Client* c, const std::string& text) {
    mg_websocket_client_write(c->conn, MG_WEBSOCKET_OPCODE_TEXT, text.data(), text.size());
}

static size_t count(Client* c) {
    std::lock_guard<std::mutex> lk(c->mu);
    return c->msgs.size();
}

static std::pair<bool, std::string> msg_at(Client* c, size_t i) {
    std::lock_guard<std::mutex> lk(c->mu);
    return i < c->msgs.size() ? c->msgs[i] : std::pair<bool, std::string>{false, ""};
}

static std::string type_of(const std::string& text) {
    yyjson_doc* d = yyjson_read(text.data(), text.size(), 0);
    yyjson_val* t = d ? yyjson_obj_get(yyjson_doc_get_root(d), "type") : nullptr;
    std::string out = t && yyjson_is_str(t) ? yyjson_get_str(t) : "";
    if (d) yyjson_doc_free(d);
    return out;
}

// The index of the first text message of the type at or after `from`, or -1; waits up to `ms` for it.
static long long find_type(Client* c, const std::string& type, size_t from, int ms) {
    const auto end = std::chrono::steady_clock::now() + std::chrono::milliseconds(ms);
    for (;;) {
        {
            std::lock_guard<std::mutex> lk(c->mu);
            for (size_t i = from; i < c->msgs.size(); ++i)
                if (!c->msgs[i].first && type_of(c->msgs[i].second) == type) return static_cast<long long>(i);
        }
        if (std::chrono::steady_clock::now() >= end) return -1;
        std::this_thread::sleep_for(std::chrono::milliseconds(2));
    }
}

static bool wait_count(Client* c, size_t n, int ms) {
    const auto end = std::chrono::steady_clock::now() + std::chrono::milliseconds(ms);
    while (count(c) < n) {
        if (std::chrono::steady_clock::now() >= end) return false;
        std::this_thread::sleep_for(std::chrono::milliseconds(2));
    }
    return true;
}

// The number a page message gives, -1 if the message is not one.
static long long page_id_of(const std::string& text) {
    yyjson_doc* d = yyjson_read(text.data(), text.size(), 0);
    yyjson_val* r = d ? yyjson_doc_get_root(d) : nullptr;
    long long id = -1;
    yyjson_val* t = r ? yyjson_obj_get(r, "type") : nullptr;
    yyjson_val* v = r ? yyjson_obj_get(r, "id") : nullptr;
    if (t && yyjson_is_str(t) && std::strcmp(yyjson_get_str(t), "page") == 0 && v && yyjson_is_int(v))
        id = static_cast<long long>(yyjson_get_sint(v));
    if (d) yyjson_doc_free(d);
    return id;
}

// The page the server opened since `before` (the numbers of page_ids() then), -1 if none or several; waits up to 2 s
// for it, since the server may finish opening it after the client has its handshake.
static long long new_page(const std::vector<int>& before) {
    const auto end = std::chrono::steady_clock::now() + std::chrono::milliseconds(2000);
    for (;;) {
        long long found = -1;
        int n = 0;
        for (int id : page_ids()) {
            bool old = false;
            for (int b : before) old = old || b == id;
            if (!old) {
                found = id;
                ++n;
            }
        }
        if (n == 1) return found;
        if (n > 1 || std::chrono::steady_clock::now() >= end) return -1;
        std::this_thread::sleep_for(std::chrono::milliseconds(2));
    }
}

// ---- 1. the page message --------------------------------------------------------------------------------------------

static Client g_a, g_b, g_c;
static long long g_id_b = -1, g_id_c = -1;

static void check_page_message() {
    std::printf("-- 1. The page message through the server (exact)\n");
    // A connection while the gateway sends to every page as fast as it can: nothing comes before the page message.
    std::atomic<bool> stop{false};
    std::thread noise([&stop]() {
        while (!stop.load()) {
            send_all("{\"type\":\"noise\"}", false);
            std::this_thread::sleep_for(std::chrono::microseconds(200));
        }
    });
    std::vector<int> before = page_ids();
    const bool ok_a = open_client(&g_a);
    const long long id_a = new_page(before);
    std::this_thread::sleep_for(std::chrono::milliseconds(50));
    stop = true;
    noise.join();
    if (ok_a) {
        wait_count(&g_a, 2, 2000);
        const auto first = msg_at(&g_a, 0);
        check_bool("connection A: its first message is text", !first.first, true);
        check_int("connection A: its first message is the page message with its number", page_id_of(first.second),
                  id_a);
        check_bool("connection A: the messages to every page came after it",
                   count(&g_a) >= 2 && type_of(msg_at(&g_a, 1).second) == "noise", true);
    }

    // A connection when there is a trace to send at once (the latest scope trace): the page message first, then it.
    gw_lock();
    gw_send_frame(V_SCOPE, bin_header(0, 1, 1, 0, 0.0, 1.0));
    gw_unlock();
    before = page_ids();
    const bool ok_b = open_client(&g_b);
    g_id_b = new_page(before);
    if (ok_b) {
        wait_count(&g_b, 2, 2000);
        check_int("connection B: its first message is the page message with its number",
                  page_id_of(msg_at(&g_b, 0).second), g_id_b);
        check_bool("connection B: the latest trace comes second", msg_at(&g_b, 1).first, true);
        check_int("connection B: its number follows A's", g_id_b, id_a + 1);
    }

    // A page that connects again (A closed, C opened) gets a new number.
    if (ok_a) mg_close_connection(g_a.conn);
    g_a.conn = nullptr;
    std::this_thread::sleep_for(std::chrono::milliseconds(100));
    before = page_ids();
    const bool ok_c = open_client(&g_c);
    g_id_c = new_page(before);
    if (ok_c) {
        wait_count(&g_c, 1, 2000);
        check_int("connection C (A again): its page message", page_id_of(msg_at(&g_c, 0).second), g_id_c);
        check_bool("connection C: a new number, not A's or B's", g_id_c != id_a && g_id_c != g_id_b && g_id_c > 0,
                   true);
    }
}

// ---- 2 and 3. the tags ----------------------------------------------------------------------------------------------

static void check_tags() {
    std::printf("-- 2. The tags of the replies kept for the state message (exact)\n");
    {
        State s = state_now();
        check_text("state at the start: replies", json_of(s.root ? yyjson_obj_get(s.root, "replies") : nullptr), "{}");
        state_free(&s);
    }

    // the tone generator
    const std::string tone_on = R"({"type":"tone","freq_hz":1000,"dbfs":-20,"on":true})";
    request(3, tone_on);
    expect("tone on from page 3", "tone.message", "ok", 3);
    request(5, tone_on);
    expect("the same request from page 5, the same text", "tone.message", "ok", 5);
    direct(gen_tone_message, R"({"on":true})");
    expect("the same reply made without a request", "tone.message", "ok", -1);
    {
        const GwOrigin route(kGwRouteOrigin);  // as the server runs an HTTP route (server.cpp, route_dispatch)
        direct(gen_tone_message, R"({"on":true})");
    }
    expect("the same reply stored while an HTTP route runs: the route's tag, which names no page", "tone.message", "ok",
           kGwRouteOrigin);
    direct(gen_tone_message, R"({"on":true})");
    expect("and made without a request again: no tag", "tone.message", "ok", -1);
    refuse(CMD_TONE_SET, "level above the limit");
    request(3, tone_on);
    expect("a refusal from page 3", "tone.message", "refused: level above the limit", 3);
    refuse(CMD_TONE_SET, nullptr);

    // a tone of the rows (the engine's tone 2)
    request(3, R"({"type":"tone","index":2,"freq_hz":3000,"dbfs":-20,"on":true})");
    expect("tone 3 on from page 3", "tones.1.message", "ok", 3);
    gen_extra_tone_set(2, true, false);  // as the rows switch it off
    expect("tone 3 off without a request", "tones.1.message", "ok", -1);

    // a source; its end read by the main loop's poll
    const std::string source_on = R"({"type":"source","slot":2,"kind":"wave","freq":1000,"level_db":-20,"on":true})";
    request(3, source_on);
    expect("source 3 on from page 3", "sources.2.message", "ok", 3);
    request(5, source_on);
    expect("the same request from page 5", "sources.2.message", "ok", 5);
    g_playing = 0.0;
    gen_poll();  // the main loop's poll: source 3 no longer plays
    settle();
    expect("its end, read by the poll", "sources.2.message", "ended", -1);

    // the output request clears the tone's and the sources' replies
    request(3, R"({"type":"output","mode":"shared"})");
    expect("the output reopened from page 3", "output_message", "ok", 3);
    expect("the output reopened: the tone's reply cleared", "tone.message", "", -1);
    expect("the output reopened: the source's reply cleared", "sources.2.message", "", -1);

    // the pass-through and the input
    request(3, R"({"type":"passthrough","margin_ms":3})");
    expect("pass-through from page 3", "passthrough.message", "ok", 3);
    request(3, R"({"type":"input","action":"sysfx_off"})");
    expect("input request from page 3", "input_message", "switching the enhancements off needs your consent", 3);
    request(5, R"({"type":"input","action":"sysfx_off"})");
    expect("the same request from page 5", "input_message", "switching the enhancements off needs your consent", 5);

    // a request that is not understood
    request(3, R"({"type":"source","slot":[1]})");
    expect("a request page 3 sent that is not understood", "request_message", "*", 3);
    request(5, R"({"type":"source","slot":[1]})");
    expect("the same from page 5", "request_message", "*", 5);
    gen_not_understood("source", "TypeError", "made by the check");
    expect("one the gateway reports on its own", "request_message", "*", -1);
    G->request_message.clear();
    expect("cleared", "request_message", "", -1);

    // the lock-in: the panel's reply and the last reply
    const std::string demod_off = R"({"type":"lockin","action":"off","index":0})";
    request(3, demod_off);
    expect("demodulator 1 off from page 3", "lockin.messages.demod", "demodulator 1: ok", 3);
    expect("demodulator 1 off from page 3", "lockin.message", "demodulator 1: ok", 3);
    request(5, demod_off);
    expect("the same from page 5", "lockin.messages.demod", "demodulator 1: ok", 5);
    expect("the same from page 5", "lockin.message", "demodulator 1: ok", 5);
    direct(lockin_message, R"({"action":"off","index":0})");
    expect("the same without a request", "lockin.messages.demod", "demodulator 1: ok", -1);
    expect("the same without a request", "lockin.message", "demodulator 1: ok", -1);

    // the input filter
    request(3, R"({"type":"filter","action":"off"})");
    expect("filter off from page 3", "filter.message", "no engine or no input", 3);
    request(5, R"({"type":"filter","action":"off"})");
    expect("the same from page 5", "filter.message", "no engine or no input", 5);

    // a generator filter: its slot's reply and the filter's
    request(3, R"({"type":"genfilter","slot":"source3","action":"apply","blocks":[{"kind":"peaking","freq_hz":1000.0,)"
               R"("q":2.0,"gain_db":6.0,"bypass":false}]})");
    settle();
    expect("generator filter kept, from page 3", "generator.filter_messages.source3",
           "kept; loaded when the engine has an output stream", 3);
    expect("generator filter kept, from page 3", "generator.filters.source3.message",
           "kept; loaded when the engine has an output stream", 3);
    request(5, R"({"type":"genfilter","slot":"source3","action":"off"})");
    settle();
    expect("generator filter off from page 5", "generator.filter_messages.source3", "off", 5);
    expect("generator filter off: the filter is gone", "generator.filters.source3.message", "(absent)", -1);

    // the calibration: the last reply (calibration.message) and each panel's (calibration.messages.<panel>.text, with
    // its level and channel), tagged with the page whose request it answers; a request of one panel leaves the other
    // panels' replies and tags; the gateway's own reply has no tag (interfaces.md, Section 22.4; ui_audit CAL-7)
    request(3, R"({"type":"calibration","action":"read","input":0})");
    expect("calibration reading from page 3", "calibration.message", "refused: no input stream", 3);
    expect("calibration reading from page 3", "calibration.messages.inputs.text", "refused: no input stream", 3);
    check_text("calibration reading from page 3: its level", text_of_now("calibration.messages.inputs.level"), "error");
    check_text("calibration reading from page 3: its channel", text_of_now("calibration.messages.inputs.channel"), "0");
    request(5, R"({"type":"calibration","action":"read","input":0})");
    expect("the same from page 5", "calibration.message", "refused: no input stream", 5);
    expect("the same from page 5", "calibration.messages.inputs.text", "refused: no input stream", 5);
    struct CalPanelCase {
        int page;
        const char* request;
        const char* panel;
        const char* text;
    };
    const CalPanelCase cal_panels[] = {
        {3, R"({"type":"calibration","action":"set_output","output":0})", "outputs",
         "refused: output 1: enter the DMM's reading in V rms"},
        {5, R"({"type":"calibration","action":"set_spl","input":0,"l_cal_db":94})", "spl",
         "refused: read input 1 first"},
        {3, R"({"type":"calibration","action":"curve_csv","input":1})", "curves",
         "refused: input 2: no curve file was sent"},
        {5, R"({"type":"calibration","action":"compensation","tolerance_db":10})", "compensation",
         "refused: the tolerance must be 0.005 to 3 dB"},
        {3, R"({"type":"calibration","action":"file","op":"load"})", "file", "refused: choose a saved calibration"},
    };
    for (const CalPanelCase& c : cal_panels) {
        request(c.page, c.request);
        const std::string path = std::string("calibration.messages.") + c.panel;
        expect(std::string("the calibration's ") + c.panel + " panel from page " + std::to_string(c.page),
               path + ".text", c.text, c.page);
        check_text(path + ": its level", text_of_now(path + ".level"), "error");
        expect("and the last reply", "calibration.message", c.text, c.page);
    }
    expect("the inputs panel keeps page 5's reply and tag", "calibration.messages.inputs.text",
           "refused: no input stream", 5);
    expect("the outputs panel keeps page 3's reply and tag", "calibration.messages.outputs.text",
           "refused: output 1: enter the DMM's reading in V rms", 3);
    direct(calibration_message, R"({"type":"calibration","action":"file","op":"load"})");
    expect("the file panel's reply made without a request: no tag", "calibration.messages.file.text",
           "refused: choose a saved calibration", -1);
    request(5, R"({"type":"calibration","action":"file","op":"load"})");
    expect("the same from page 5", "calibration.messages.file.text", "refused: choose a saved calibration", 5);

    // CAL-15: the calibration's reload of the input filters leaves the Filters page's reply and its tag as they were
    {
        static StreamMap cal_stream;  // an input stream for the reload (its rate and channels only)
        cal_stream.rate = 48000;
        cal_stream.channels = 2;
        cal_stream.name = "scm-str-cal-check";
        G->stream = &cal_stream;
        request(3, R"({"type":"filter","action":"apply","channels":[0],"lowpass":{"on":true,"type":"butterworth",)"
                   R"("order":2,"corner_hz":1000}})");
        expect("a filter applied from page 3", "filter.message", "*", 3);
        request(3, R"({"type":"filter","action":"apply","channels":[0],"highpass":{"on":true,"order":12}})");
        expect("a filter refused from page 3", "filter.message", "the high-pass order must be 1 to 8", 3);
        request(5, R"({"type":"calibration","action":"compensation","on":false})");
        expect("the compensation off from page 5", "calibration.messages.compensation.text", "compensation off", 5);
        check_text("the compensation off from page 5: its level",
                   text_of_now("calibration.messages.compensation.level"), "ok");
        expect("CAL-15: page 5's compensation, which loaded input 1's filter again, leaves the Filters page's reply",
               "filter.message", "the high-pass order must be 1 to 8", 3);
        request(3, R"({"type":"filter","action":"off"})");
        G->stream = nullptr;
    }

    // the meters: a refused interval, then one taken (the reply cleared)
    refuse(CMD_METERS_SET, "too short");
    request(3, R"({"type":"meters","interval_s":0.0001})");
    expect("meters interval refused, from page 3", "meters_message", "interval refused: too short", 3);
    refuse(CMD_METERS_SET, nullptr);
    request(5, R"({"type":"meters","interval_s":0.5})");
    expect("an interval taken from page 5: no reply", "meters_message", "", -1);

    // the STI levels (plan Section 50.11): a refusal answers the page that asked; an accepted settings message clears it
    request(3, R"({"type":"sti","action":"measure","what":"loudness"})");
    expect("STI levels' measurement refused, from page 3", "sti.status.message", "measure refused: noise, speech or file",
           3);
    request(5, R"({"type":"sti","action":"clear","what":"both"})");
    expect("STI levels' clear refused, from page 5", "sti.status.message", "clear refused: speech or noise", 5);
    request(3, R"({"type":"sti","action":"clear","what":"speech"})");
    expect("STI levels' clear taken from page 3: no reply", "sti.status.message", "", -1);

    // the persistence (a reply kept in the store) and the scope, then the engine setup made without a request
    request(3, R"({"type":"persist","on":true})");
    expect("persistence on from page 3", "persist.message", "persistence needs the engine", 3);
    request(5, R"({"type":"persist","on":true})");
    expect("the same from page 5", "persist.message", "persistence needs the engine", 5);
    main_engine_setup();  // a new engine's settings, the gateway's own
    expect("the engine setup repeats it without a request", "persist.message", "persistence needs the engine", -1);
    expect("the engine setup's scope reply", "scope.message", "ok", -1);
    request(3, R"({"type":"persist","on":false})");
    expect("persistence off from page 3: no reply", "persist.message", "", -1);

    // the Files page: the Snapshots panel's line and the data folder's (the deletions, ui_audit.md FIL-10), each
    // tagged on its own; then the recorder
    request(3, R"({"type":"files","action":"save","id":987654})");
    expect("Files page request from page 3", "files.message", "That snapshot is no longer in the history.", 3);
    request(5, R"({"type":"files","action":"delete_recording","name":"../no"})");
    expect("a recording's deletion from page 5", "files.folder_message",
           "Choose a finished recording that is available to delete.", 5);
    expect("a recording's deletion from page 5: its level", "files.folder_level", "error", -1);
    expect("  the Snapshots panel's line untouched", "files.message", "That snapshot is no longer in the history.", 3);
    request(3, R"({"type":"files","action":"save","id":987654})");
    expect("the Files page's reply again from page 3", "files.message", "That snapshot is no longer in the history.",
           3);
    expect("  the folder's line untouched", "files.folder_message",
           "Choose a finished recording that is available to delete.", 5);
    request(7, R"({"type":"files","action":"delete_snapshot","name":"../no"})");
    expect("a snapshot's deletion from page 7", "files.folder_message", "No snapshot ../no in the data folder.", 7);
    expect("  the Snapshots panel's line untouched", "files.message", "That snapshot is no longer in the history.", 3);
    request(3, R"({"type":"record","action":"stop","pid":0})");
    expect("recorder request from page 3", "record.message", "The recorder process ID is invalid.", 3);

    std::printf("-- 3. Runs and tasks (exact)\n");
    // the offset's measurement: a task the request spawned answers the page that asked
    request(3, R"({"type":"delta","action":"measure"})");
    expect("offset measurement started from page 3", "delta.message", "measuring: a noise burst plays", 3);
    for (int k = 0; k < 2000 && jbool(store_obj(&G->store, "delta"), "measuring", false); ++k) unlocked_sleep_ms(1);
    expect("the measurement's end, from its task", "delta.message", "no engine", 3);

    // the impedance service: each panel's reply with its level (impedance.messages.<panel> and
    // impedance.levels.<panel>, the spot's impedance.spot.message and impedance.spot.level; interfaces.md, Section
    // 13.1), the last reply of any panel (impedance.message), refusals, a sweep and its end, a step's result, the spot
    // mode
    const std::string uu = "U1 and U2 must be different inputs.";
    request(3, R"({"type":"impedance","action":"settings","u1":0,"u2":0})");
    request(3, R"({"type":"impedance","action":"measure","role":"device"})");
    expect("impedance sweep refused, from page 3", "impedance.message", uu, 3);
    expect("impedance sweep refused, from page 3: the Sweep panel's reply", "impedance.messages.device", uu, 3);
    expect_field("impedance sweep refused, from page 3", "impedance.levels.device", "error");
    request(5, R"({"type":"impedance","action":"measure","role":"device"})");
    expect("the same from page 5", "impedance.message", uu, 5);
    expect("the same from page 5", "impedance.messages.device", uu, 5);
    const char* const steps[] = {"thru", "open", "short", "load"};
    for (int k = 0; k < 4; ++k) {
        const int page = k % 2 ? 3 : 5;
        const std::string s = steps[k];
        request(page, R"({"type":"impedance","action":"measure","role":")" + s + "\"}");
        const std::string nm = "the " + s + "'s Measure refused, from page " + std::to_string(page) + ": its row";
        expect(nm, "impedance.messages." + s, uu, page);
        expect_field(nm, "impedance.levels." + s, "error");
    }
    expect("the steps' refusals leave the Sweep panel's reply", "impedance.messages.device", uu, 5);
    request(3, R"({"type":"impedance","action":"settings","u1":0,"u2":1})");
    request(3, R"({"type":"impedance","action":"measure","role":"device"})");
    expect("impedance sweep started from page 3", "impedance.message", "Measuring the device: 10 steps.", 3);
    expect("impedance sweep started from page 3", "impedance.messages.device", "Measuring the device: 10 steps.", 3);
    expect_field("impedance sweep started from page 3", "impedance.levels.device", "ok");
    {
        const GwOrigin other(7);  // the poll that reads the end runs for another page's request, or for none
        impedance_on_fra_status(
            R"({"type":"fra_status","run":41,"phase":"cancelled","done":2,"total":10,"message":"cancelled"})");
    }
    expect("the sweep's end answers the page that started it", "impedance.message",
           "The device sweep cancelled: cancelled", 3);
    expect("the sweep's end answers the page that started it", "impedance.messages.device",
           "The device sweep cancelled: cancelled", 3);
    // a step's sweep from page 5, its result read while page 7's request is handled: a thru that reads 0 at every
    // frequency, so that a setting's correction then fails (the Calibration panel's reply)
    request(5, R"({"type":"impedance","action":"measure","role":"thru"})");
    expect("the thru's sweep started from page 5", "impedance.messages.thru", "Measuring the thru: 10 steps.", 5);
    {
        const GwOrigin other(7);
        std::vector<std::vector<double>> rows(10, std::vector<double>{NAN, NAN});
        rows[0] = {100.0, 10000.0};
        rows[1] = {-INFINITY, -INFINITY};
        rows[2] = {0.0, 0.0};
        impedance_on_fra_result(41, rows, 0, 1);
    }
    expect("the thru's result answers the page that started it", "impedance.messages.thru", "The thru is in (run 41).",
           5);
    expect_field("the thru's result", "impedance.levels.thru", "ok");
    expect("the thru's result leaves the open's row", "impedance.messages.open", uu, 3);
    request(3, R"({"type":"impedance","action":"settings","interp":"linear"})");
    expect("a setting from page 3 whose correction fails: the Calibration panel's reply",
           "impedance.messages.calibration",
           "The correction could not be computed: the thru's ratio is 0; measure the thru again", 3);
    expect_field("a setting from page 3 whose correction fails", "impedance.levels.calibration", "error");
    request(5, R"({"type":"impedance","action":"clear","role":"thru"})");
    expect("the thru cleared from page 5", "impedance.messages.thru", "The thru reading was cleared.", 5);
    expect("the thru cleared from page 5: the Calibration panel's reply kept", "impedance.messages.calibration",
           "The correction could not be computed: the thru's ratio is 0; measure the thru again", 3);
    request(5, R"({"type":"impedance","action":"set_save","name":"../no","comment":""})");
    expect("a set's name refused, from page 5: the sets' reply", "impedance.messages.sets",
           "The set was not saved: a name of letters, digits, spaces, dots, dashes and underscores, up to 60 "
           "characters", 5);
    expect_field("a set's name refused, from page 5", "impedance.levels.sets", "error");
    request(3, R"({"type":"impedance","action":"spot_start"})");
    expect("spot mode started from page 3", "impedance.message", "Spot measurement started.", 3);
    expect("spot mode started from page 3: the spot's reply", "impedance.spot.message", "Spot measurement started.", 3);
    expect_field("spot mode started from page 3", "impedance.spot.level", "ok");
    expect("the tone the spot mode started for page 3", "tone.message", "ok", 3);
    expect("the demodulator the spot mode set for page 3", "lockin.messages.demod", "*", 3);
    request(5, R"({"type":"impedance","action":"spot_stop"})");
    expect("spot mode stopped from page 5", "impedance.message", "Spot measurement stopped.", 5);
    expect("spot mode stopped from page 5: the spot's reply", "impedance.spot.message", "Spot measurement stopped.", 5);
    expect("the tone the spot mode stopped for page 5", "tone.message", "ok", 5);
    expect("the spot's replies leave the sets' reply", "impedance.messages.sets",
           "The set was not saved: a name of letters, digits, spaces, dots, dashes and underscores, up to 60 "
           "characters", 5);

    // the origin a task keeps
    std::atomic<int> seen{-1};
    {
        const GwOrigin o(4);
        gw_spawn([&seen]() { seen = gw_origin(); });
    }
    for (int k = 0; k < 2000 && seen.load() == -1; ++k) unlocked_sleep_ms(1);
    check_int("a task spawned while page 4's request is handled: its origin", seen.load(), 4);
    seen = -1;
    gw_spawn([&seen]() { seen = gw_origin(); });
    for (int k = 0; k < 2000 && seen.load() == -1; ++k) unlocked_sleep_ms(1);
    check_int("a task the main loop spawns: its origin", seen.load(), 0);
    check_int("the origin outside a request", gw_origin(), 0);
}

// ---- 4. direct replies ----------------------------------------------------------------------------------------------

// The request from connection p is answered with a message of the type to p, and connection q gets none.
static void check_direct(Client* p, Client* q, const std::string& name, const std::string& req,
                         const std::string& type) {
    const size_t mp = count(p), mq = count(q);
    send_text(p, req);
    const long long at_p = find_type(p, type, mp, 3000);
    std::this_thread::sleep_for(std::chrono::milliseconds(150));
    const long long at_q = find_type(q, type, mq, 0);
    check_bool(name + ": " + type + " to the connection that asked", at_p >= 0, true);
    check_bool(name + ": no " + type + " to the other connection", at_q < 0, true);
}

static void check_direct_replies() {
    std::printf("-- 4. Direct replies and tags through the server (exact)\n");
    if (g_b.conn == nullptr || g_c.conn == nullptr) {
        report(false, "two connections for the direct replies", "missing", "B and C", 1.0, 0.0);
        return;
    }
    // Both show the FRA view, so that a message for every page that shows it would reach both.
    const std::string views = R"({"type":"views","fra":true})";
    send_text(&g_b, views);
    send_text(&g_c, views);
    std::this_thread::sleep_for(std::chrono::milliseconds(200));
    gw_lock();  // an input stream for the input filter's preview (its rate and channels only)
    StreamMap* sm = new StreamMap();
    sm->rate = 48000;
    sm->channels = 2;
    sm->name = "scm-str-check";
    G->stream = sm;
    gw_unlock();

    check_direct(&g_b, &g_c, "FRA start with invalid settings",
                 R"({"type":"fra","action":"start","method":"stepped","points":"x","output":0,"response":0,)"
                 R"("reference":-1})",
                 "fra_reply");
    check_direct(&g_b, &g_c, "sweep cancel", R"({"type":"sweep","action":"cancel"})", "sweep_reply");
    check_direct(&g_b, &g_c, "a row added", R"({"type":"generator_rows","action":"add"})", "generator_rows_reply");
    check_direct(&g_b, &g_c, "a generator filter's preview",
                 R"({"type":"genfilter","slot":"source4","action":"preview","blocks":[]})", "genfilter_view");
    check_direct(&g_b, &g_c, "the input filter's preview", R"({"type":"filter","action":"preview"})", "filter_view");
    check_direct(&g_b, &g_c, "the impedance service's result", R"({"type":"impedance","action":"hello"})",
                 "impedance_result");
    check_direct(&g_c, &g_b, "a row added from the other connection", R"({"type":"generator_rows","action":"add"})",
                 "generator_rows_reply");

    // A request through the server is tagged with its connection's number.
    send_text(&g_b, R"({"type":"counters","action":"reset","streams":"input"})");
    std::this_thread::sleep_for(std::chrono::milliseconds(200));
    gw_lock();
    expect("counters reset from connection B", "counters_message", "*", g_id_b);
    gw_unlock();
    send_text(&g_c, R"({"type":"counters","action":"reset","streams":"input"})");
    std::this_thread::sleep_for(std::chrono::milliseconds(200));
    gw_lock();
    expect("counters reset from connection C", "counters_message", "*", g_id_c);
    gw_unlock();

    for (int k = 0; k < 2000; ++k) {  // the previews' tasks done before the stream goes
        gw_lock();
        const bool busy = genfilter_tasks() > 0;
        gw_unlock();
        if (!busy) break;
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
    }
    std::this_thread::sleep_for(std::chrono::milliseconds(200));
    gw_lock();
    G->stream = nullptr;  // kept allocated: a task that still reads it finds it
    gw_unlock();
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
    check_page_message();

    gw_lock();
    gw_set_command_hook(stand_in);
    G->engine = std::shared_ptr<EngineLink>(new EngineLink(), [](EngineLink*) {});  // asked only whether there is one
    check_tags();
    gw_unlock();

    check_direct_replies();

    if (g_b.conn) mg_close_connection(g_b.conn);
    if (g_c.conn) mg_close_connection(g_c.conn);
    std::this_thread::sleep_for(std::chrono::milliseconds(200));
    server_stop();
    gw_lock();
    gw_set_command_hook(nullptr);
    G->engine.reset();
    gw_unlock();
    std::printf("%d checks, %d failed\n", g_checks, g_failed);
    return g_failed ? 1 : 0;
}
