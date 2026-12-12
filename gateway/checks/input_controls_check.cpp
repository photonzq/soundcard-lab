// Checks of the input's controls part (input_controls.cpp) against the contract, notes/framework/interfaces.md,
// Section 28.6. One line per check: ok or FAIL, the name, the value, the reference, the error and the tolerance; at the
// end the number that failed, and exit code 1 if any failed.
//
//   1. The state's input_controls from a mapping this check writes in shared memory with the engine's layout
//      (engine/src/input_controls.h): null without a mapping; every field of the header, the controls, the routes and
//      the sources, a missing tool's message included; the total gain; a new list sending the state at once; null again
//      when the name goes away, for a mapping of another layout and when the engine is lost.
//   2. The page's messages through gw_handle, with a stand-in for the engine's commands (gw_set_command_hook): the
//      commands sent with their arguments, the replies shown for done, refused and unanswered commands, and the
//      refusals of missing or out-of-range fields, for which nothing is sent; the reply's tag in the state's replies
//      (Section 8.3): the page whose request it answers, also for the same text again, and none without a page.
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#include "gw.h"
#include "input_controls.h"
#include "modules.h"

#ifdef _WIN32
#include <process.h>
#define getpid_ _getpid
#else
#include <unistd.h>
#define getpid_ getpid
#endif

static int g_failed = 0, g_checks = 0;

static void report(bool ok, const std::string& name, const std::string& value, const std::string& ref, double err,
                   double tol) {
    ++g_checks;
    if (!ok) ++g_failed;
    std::printf("%s  %s: value %s, reference %s, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL", name.c_str(),
                value.c_str(), ref.c_str(), err, tol);
}

static std::string num(double v) {
    char b[64];
    std::snprintf(b, sizeof(b), "%.10g", v);
    return b;
}

static void check_num(const std::string& name, double v, double r, double tol) {
    const double err = std::fabs(v - r);
    report(err <= tol, name, num(v), num(r), err, tol);
}

static void check_text(const std::string& name, const std::string& v, const std::string& r) {
    report(v == r, name, "\"" + v + "\"", "\"" + r + "\"", v == r ? 0.0 : 1.0, 0.0);
}

static void check_bool(const std::string& name, bool v, bool r) {
    report(v == r, name, v ? "true" : "false", r ? "true" : "false", v == r ? 0.0 : 1.0, 0.0);
}

// ---- the state message ------------------------------------------------------------------------------------------------

struct State {
    yyjson_doc* doc;
    yyjson_val* ic;  // the state's input_controls, null when absent
};

static State read_state() {
    const std::string text = gw_state_message();
    State s;
    s.doc = yyjson_read(text.data(), text.size(), 0);
    s.ic = s.doc ? yyjson_obj_get(yyjson_doc_get_root(s.doc), "input_controls") : nullptr;
    return s;
}

static yyjson_val* at(yyjson_val* v, const char* path) {  // "controls.0.name": members and array indices
    std::string p = path;
    size_t start = 0;
    while (v != nullptr && start <= p.size()) {
        size_t dot = p.find('.', start);
        std::string key = p.substr(start, dot == std::string::npos ? std::string::npos : dot - start);
        if (yyjson_is_arr(v))
            v = yyjson_arr_get(v, static_cast<size_t>(std::atoi(key.c_str())));
        else
            v = yyjson_obj_get(v, key.c_str());
        if (dot == std::string::npos) break;
        start = dot + 1;
    }
    return v;
}

static std::string json_of(yyjson_val* v) {
    if (v == nullptr) return "(absent)";
    size_t len = 0;
    char* t = yyjson_val_write(v, 0, &len);
    std::string s = t ? std::string(t, len) : "?";
    std::free(t);
    return s;
}

// A field of input_controls written as JSON text, against the expected text.
static void check_field(const State& s, const char* path, const std::string& ref) {
    check_text(std::string("state: input_controls.") + path, json_of(at(s.ic, path)), ref);
}

static void check_field_num(const State& s, const char* path, double ref, double tol) {
    yyjson_val* v = at(s.ic, path);
    if (v == nullptr || !yyjson_is_num(v)) {
        report(false, std::string("state: input_controls.") + path, json_of(v), num(ref), 1, tol);
        return;
    }
    check_num(std::string("state: input_controls.") + path, yyjson_get_num(v), ref, tol);
}

// ---- the mapping --------------------------------------------------------------------------------------------------------

static const char* kMissingTool =
    "PipeWire's tool pw-dump was not found on this computer's PATH, so the program shows the card's gains but cannot "
    "set PipeWire's volume or choose the microphone. Install PipeWire's tools: the package pipewire-bin on Ubuntu and "
    "Debian, pipewire-utils on Fedora, pipewire on Arch, pipewire-tools on openSUSE.";
static const char* kNotApplied =
    "The digital control Capture was set to 0 dB but reads -1.5 dB, more than half a position away; the input's "
    "level is off by that much.";

static void set_text(char* dst, size_t n, const char* text) { std::snprintf(dst, n, "%s", text); }

static void fill_control(InputControlRecord* c, const char* name, uint32_t kind, uint32_t place, bool writable,
                         bool db_known, double min_db, double max_db, double value_db, const char* where, bool in_path) {
    std::memset(c, 0, sizeof(*c));
    set_text(c->name, sizeof(c->name), name);
    c->kind = kind;
    c->place = place;
    c->writable = writable ? 1 : 0;
    c->db_known = db_known ? 1 : 0;
    c->step_count = 0;
    c->value_step = -1;
    c->node = -1;
    c->min_db = min_db;
    c->max_db = max_db;
    c->value_db = value_db;
    set_text(c->where, sizeof(c->where), where);
    c->in_path = in_path ? 1 : 0;
}

// The list as the engine would write it in PipeWire's shared mode, under the sequence count.
static void fill_mapping(void* base) {
    InputControlsHeader* h = static_cast<InputControlsHeader*>(base);
    seq_write_begin(&h->seq);
    h->mode = CTL_MODE_PIPEWIRE;
    h->channel_map = CHMAP_RL;
    h->base_volume = 0.5;
    h->route_volume = NAN;
    h->updates = 7;
    InputSourceStatus* st = input_statuses(base);
    st[kSourcePipeWire].code = SRC_MISSING;
    set_text(st[kSourcePipeWire].tool, sizeof(st[0].tool), "pw-dump");
    set_text(st[kSourcePipeWire].message, sizeof(st[0].message), kMissingTool);
    st[kSourceCodec].code = SRC_OK;
    set_text(st[kSourceCodec].tool, sizeof(st[0].tool), "/proc/asound/card0/codec#0");
    st[kSourceCodec].message[0] = 0;
    st[kSourceMixer].code = SRC_NOT_APPLIED;
    set_text(st[kSourceMixer].tool, sizeof(st[0].tool), "hw:CARD=PCH");
    set_text(st[kSourceMixer].message, sizeof(st[0].message), kNotApplied);
    set_text(input_card_text(base), 64, "hw:CARD=PCH");
    set_text(input_microphone_text(base), 96, "the headset microphone (Mic Jack on)");

    InputControlRecord* c = input_control_records(base);
    fill_control(&c[0], "Mic Boost", KIND_ANALOG, PLACE_CARD, false, true, 0, 30, 20, "pin 0x19, analog connection", true);
    c[0].step_count = 4;
    c[0].value_step = 2;
    c[0].node = 0x19;
    for (int k = 0; k < 4; ++k) c[0].step_db[k] = 10.0 * k;
    c[0].step_db[4] = 99;  // beyond step_count: not listed
    fill_control(&c[1], "Capture", KIND_DIGITAL, PLACE_CARD, false, true, -17.25, 30, 0, "converter 0x08, digital pins",
                 true);
    c[1].set_by_engine = 1;
    fill_control(&c[2], "PipeWire volume", KIND_UNKNOWN, PLACE_PIPEWIRE, true, false, 5, 6, 5.5, "PipeWire's route",
                 true);
    c[2].step_count = 0;
    c[2].value_step = 3;  // no steps: value_step is null whatever it holds
    fill_control(&c[3], "Internal Mic Boost", KIND_ANALOG, PLACE_CARD, false, true, 0, 36, 12, "pin 0x12, analog connection",
                 false);
    h->count = 4;

    InputRouteRecord* r = input_route_records(base);
    std::memset(r, 0, 3 * sizeof(*r));
    set_text(r[0].name, sizeof(r[0].name), "analog-input-headset-mic");
    set_text(r[0].description, sizeof(r[0].description), "Headset Microphone");
    r[0].available = 1;
    r[0].active = 1;
    set_text(r[1].name, sizeof(r[1].name), "analog-input-internal-mic");
    set_text(r[1].description, sizeof(r[1].description), "Internal Microphone");
    r[1].available = 0;
    set_text(r[2].name, sizeof(r[2].name), "analog-input-mic");
    set_text(r[2].description, sizeof(r[2].description), "Microphone");
    r[2].available = 2;
    h->route_count = 3;
    seq_write_end(&h->seq);
}

static void name_mapping(const std::string& name) {
    std::memset(G->state.input_controls_mapping, 0, sizeof(G->state.input_controls_mapping));
    set_text(G->state.input_controls_mapping, sizeof(G->state.input_controls_mapping), name.c_str());
}

static void state_checks(SharedMapping* map, const std::string& name) {
    std::printf("-- 1. The state's input_controls from a mapping written by this check (texts exact, numbers 0)\n");
    std::memset(&G->state, 0, sizeof(G->state));
    G->have_state = true;
    incontrols_check();
    {
        State s = read_state();
        check_text("no mapping named: input_controls", json_of(s.ic), "null");
        yyjson_doc_free(s.doc);
    }
    fill_mapping(map->base);
    name_mapping(name);
    G->state_dirty = false;
    incontrols_check();
    check_bool("a mapping just opened sends the state", G->state_dirty, true);
    State s = read_state();
    check_bool("state: input_controls is an object", s.ic != nullptr && yyjson_is_obj(s.ic), true);
    check_field(s, "mode", "\"pipewire\"");
    check_field(s, "card", "\"hw:CARD=PCH\"");
    check_field(s, "microphone", "\"the headset microphone (Mic Jack on)\"");
    check_field(s, "channel_map", "\"RL\"");
    check_field_num(s, "base_volume", 0.5, 0);
    check_field(s, "route_volume", "null");
    check_field(s, "updates", "7");
    check_field_num(s, "total_db", 20.0, 0);  // Mic Boost 20 + Capture 0; PipeWire volume unknown, Internal not in path
    check_text("state: input_controls.controls has 4 entries", std::to_string(yyjson_arr_size(at(s.ic, "controls"))),
               "4");
    check_field(s, "controls.0.index", "0");
    check_field(s, "controls.0.name", "\"Mic Boost\"");
    check_field(s, "controls.0.kind", "\"analog\"");
    check_field(s, "controls.0.place", "\"card\"");
    check_field(s, "controls.0.writable", "false");
    check_field(s, "controls.0.in_path", "true");
    check_field(s, "controls.0.set_by_engine", "false");
    check_field_num(s, "controls.0.min_db", 0, 0);
    check_field_num(s, "controls.0.max_db", 30, 0);
    check_field_num(s, "controls.0.value_db", 20, 0);
    check_field(s, "controls.0.steps", "[0.0,10.0,20.0,30.0]");
    check_field(s, "controls.0.value_step", "2");
    check_field(s, "controls.0.where", "\"pin 0x19, analog connection\"");
    check_field(s, "controls.1.kind", "\"digital\"");
    check_field(s, "controls.1.set_by_engine", "true");
    check_field_num(s, "controls.1.min_db", -17.25, 0);
    check_field(s, "controls.1.steps", "[]");
    check_field(s, "controls.1.value_step", "null");
    check_field(s, "controls.2.index", "2");
    check_field(s, "controls.2.kind", "\"unknown\"");
    check_field(s, "controls.2.place", "\"pipewire\"");
    check_field(s, "controls.2.writable", "true");
    check_field(s, "controls.2.value_db", "null");
    check_field(s, "controls.2.min_db", "null");
    check_field(s, "controls.2.max_db", "null");
    check_field(s, "controls.2.value_step", "null");
    check_field(s, "controls.3.in_path", "false");
    check_field_num(s, "controls.3.value_db", 12, 0);
    check_text("state: input_controls.routes has 3 entries", std::to_string(yyjson_arr_size(at(s.ic, "routes"))), "3");
    check_field(s, "routes.0", "{\"name\":\"analog-input-headset-mic\",\"description\":\"Headset Microphone\","
                               "\"available\":\"yes\",\"active\":true}");
    check_field(s, "routes.1.available", "\"no\"");
    check_field(s, "routes.1.active", "false");
    check_field(s, "routes.2.available", "\"unknown\"");
    check_text("state: input_controls.sources has 3 entries", std::to_string(yyjson_arr_size(at(s.ic, "sources"))), "3");
    check_field(s, "sources.0.part", "\"pipewire\"");
    check_field(s, "sources.0.status", "\"missing\"");
    check_field(s, "sources.0.tool", "\"pw-dump\"");
    check_field(s, "sources.0.message", std::string("\"") + kMissingTool + "\"");
    check_field(s, "sources.1.part", "\"codec\"");
    check_field(s, "sources.1.status", "\"ok\"");
    check_field(s, "sources.1.tool", "\"/proc/asound/card0/codec#0\"");
    check_field(s, "sources.1.message", "\"\"");
    check_field(s, "sources.2.part", "\"mixer\"");
    check_field(s, "sources.2.status", "\"not_applied\"");
    check_field(s, "sources.2.message", std::string("\"") + kNotApplied + "\"");
    check_field(s, "message", "\"\"");
    yyjson_doc_free(s.doc);

    // the other codes of each field
    InputControlsHeader* h = static_cast<InputControlsHeader*>(map->base);
    InputSourceStatus* st = input_statuses(map->base);
    static const char* const kModes[] = {"\"none\"", "\"card\"", "\"pipewire\"", "\"endpoint\""};
    static const char* const kMaps[] = {"\"LR\"", "\"LL\"", "\"RR\"", "\"RL\""};
    static const char* const kStatus[] = {"\"not_used\"", "\"ok\"", "\"missing\"", "\"timeout\"",
                                          "\"failed\"", "\"bad_output\"", "\"not_applied\"",
                                          "\"wrong_source\""};
    for (uint32_t k = 0; k < 8; ++k) {
        seq_write_begin(&h->seq);
        h->mode = k % 4;
        h->channel_map = k % 4;
        st[kSourceCodec].code = static_cast<int32_t>(k);
        h->updates = 8 + k;
        seq_write_end(&h->seq);
        incontrols_check();
        State t = read_state();
        const std::string n = " (code " + std::to_string(k) + ")";
        if (k < 4) {
            check_text("state: input_controls.mode" + n, json_of(at(t.ic, "mode")), kModes[k]);
            check_text("state: input_controls.channel_map" + n, json_of(at(t.ic, "channel_map")), kMaps[k]);
        }
        check_text("state: input_controls.sources.1.status" + n, json_of(at(t.ic, "sources.1.status")), kStatus[k]);
        yyjson_doc_free(t.doc);
    }
    // The combined route is active, but represents the same mixer stages.
    seq_write_begin(&h->seq);
    input_control_records(map->base)[2].db_known = 1;
    seq_write_end(&h->seq);
    incontrols_check();
    {
        State t = read_state();
        check_field_num(t, "total_db", 20.0, 0);
        yyjson_doc_free(t.doc);
    }
    // no mixer control in the path with a known value: the total is null
    seq_write_begin(&h->seq);
    input_control_records(map->base)[0].in_path = 0;
    input_control_records(map->base)[1].db_known = 0;
    seq_write_end(&h->seq);
    incontrols_check();
    {
        State t = read_state();
        check_text("state: input_controls.total_db without a known gain in the path", json_of(at(t.ic, "total_db")),
                   "null");
        yyjson_doc_free(t.doc);
    }
    G->state_dirty = false;
    incontrols_check();
    check_bool("the same list again does not send the state", G->state_dirty, false);
    seq_write_begin(&h->seq);
    h->updates += 1;
    seq_write_end(&h->seq);
    incontrols_check();
    check_bool("a new list (updates) sends the state", G->state_dirty, true);
    fill_mapping(map->base);
    incontrols_check();
}

// ---- the page's messages ------------------------------------------------------------------------------------------------

struct Sent {
    uint32_t code;
    std::vector<double> args;
    std::vector<int64_t> iargs;
    std::string text;
};

static std::vector<Sent> g_sent;
static CmdResult g_answer;  // what the stand-in answers

static void stand_in(uint32_t code, uint32_t target, const std::vector<double>& args, const std::vector<int64_t>& iargs,
                     const char* text, CmdResult* out) {
    (void)target;
    g_sent.push_back({code, args, iargs, text});
    *out = g_answer;
}

static void answer(int status, int rc, const char* reply, double result0) {
    std::memset(&g_answer, 0, sizeof(g_answer));
    g_answer.status = status;
    g_answer.result_code = rc;
    g_answer.results[0] = result0;
    std::snprintf(g_answer.reply, sizeof(g_answer.reply), "%s", reply);
}

static std::string sent_text(const std::vector<Sent>& s) {
    std::string t;
    for (const Sent& x : s) {
        t += (t.empty() ? "" : "; ") + std::to_string(x.code) + " args [";
        for (size_t k = 0; k < x.args.size(); ++k) t += (k ? "," : "") + num(x.args[k]);
        t += "] iargs [";
        for (size_t k = 0; k < x.iargs.size(); ++k) t += (k ? "," : "") + std::to_string(x.iargs[k]);
        t += "] text \"" + x.text + "\"";
    }
    return t.empty() ? "nothing" : t;
}

static std::string state_reply() {
    State s = read_state();
    yyjson_val* v = at(s.ic, "message");
    std::string t = v && yyjson_is_str(v) ? yyjson_get_str(v) : "(no message: " + json_of(v) + ")";
    yyjson_doc_free(s.doc);
    return t;
}

// One page message: the commands it sent and the reply the state shows.
static void step(const std::string& text, const std::string& sent_ref, const std::string& reply_ref) {
    g_sent.clear();
    Msg m;
    if (!msg_parse(text.data(), text.size(), &m)) {
        report(false, "message " + text, "not JSON", "JSON", 1, 0);
        return;
    }
    gw_handle(mstr(&m, "type", "").c_str(), &m);
    msg_free(&m);
    check_text("message " + text + ": commands sent", sent_text(g_sent), sent_ref);
    check_text("message " + text + ": reply", state_reply(), reply_ref);
}

// The reply's tag in the state's replies (interfaces.md, Section 8.3): the page whose request it answers, -1 for none.
static void tag_step(int page, const std::string& text, double tag_ref) {
    Msg m;
    if (!msg_parse(text.data(), text.size(), &m)) {
        report(false, "message " + text, "not JSON", "JSON", 1, 0);
        return;
    }
    m.page = page;
    gw_handle(mstr(&m, "type", "").c_str(), &m);
    msg_free(&m);
    State s = read_state();
    yyjson_val* r = s.doc ? yyjson_obj_get(yyjson_doc_get_root(s.doc), "replies") : nullptr;
    yyjson_val* v = r ? yyjson_obj_get(r, "input_controls.message") : nullptr;
    const double tag = v && yyjson_is_int(v) ? static_cast<double>(yyjson_get_sint(v)) : -1.0;
    yyjson_doc_free(s.doc);
    check_num("message " + text + " from page " + std::to_string(page) + ": replies[\"input_controls.message\"]", tag,
              tag_ref, 0);
}

static void message_checks() {
    std::printf("-- 2. The page's messages through a stand-in for the engine (texts and arguments exact)\n");
    gw_set_command_hook(stand_in);
    answer(CS_DONE, 0, "listed 4 controls", 0);
    step("{\"type\":\"input_controls\",\"action\":\"refresh\"}", "67 args [] iargs [] text \"\"", "listed 4 controls");
    answer(CS_DONE, 0, "", 0);
    step("{\"type\":\"input_controls\",\"action\":\"refresh\"}", "67 args [] iargs [] text \"\"",
         "The input's controls were listed again.");
    answer(CS_DONE, 0, "", 10);
    step("{\"type\":\"input_controls\",\"action\":\"set\",\"index\":0,\"db\":12}", "68 args [12] iargs [0] text \"\"",
         "Control 0 was set; it reads 10 dB.");
    answer(CS_DONE, 0, "set to 30 dB", 30);
    step("{\"type\":\"input_controls\",\"action\":\"set\",\"index\":3.0,\"db\":-7.5}",
         "68 args [-7.5] iargs [3] text \"\"", "set to 30 dB");
    answer(CS_FAILED, 3, "not writable", NAN);
    step("{\"type\":\"input_controls\",\"action\":\"set\",\"index\":1,\"db\":6}", "68 args [6] iargs [1] text \"\"",
         "Setting control 1 (Capture) to 6 dB was refused: the control cannot be set in this mode (the engine's reply: "
         "\"not writable\").");
    answer(CS_FAILED, 2, "", NAN);
    step("{\"type\":\"input_controls\",\"action\":\"set\",\"index\":15,\"db\":0}", "68 args [0] iargs [15] text \"\"",
         "Setting control 15 to 0 dB was refused: the control index or gain is outside the available range.");
    answer(CS_FAILED, 4, "not set", NAN);
    step("{\"type\":\"input_controls\",\"action\":\"set\",\"index\":2,\"db\":3}", "68 args [3] iargs [2] text \"\"",
         "Setting control 2 (PipeWire volume) to 3 dB was refused: it did not take; the status of the outside sources "
         "says why (the engine's reply: \"not set\").");
    answer(CS_DONE, 0, "route set", 0);
    step("{\"type\":\"input_controls\",\"action\":\"route\",\"name\":\"analog-input-mic\"}",
         "69 args [] iargs [] text \"analog-input-mic\"", "route set");
    answer(CS_FAILED, 3, "not PipeWire", 0);
    step("{\"type\":\"input_controls\",\"action\":\"route\",\"name\":\"analog-input-mic\"}",
         "69 args [] iargs [] text \"analog-input-mic\"",
         "Choosing the microphone \"analog-input-mic\" was refused: the input is not PipeWire's shared input (the "
         "engine's reply: \"not PipeWire\").");
    answer(CS_FAILED, 2, "", 0);
    step("{\"type\":\"input_controls\",\"action\":\"route\",\"name\":\"analog-input-line\"}",
         "69 args [] iargs [] text \"analog-input-line\"",
         "Choosing the microphone \"analog-input-line\" was refused: the microphone is unavailable or no longer listed.");
    // a name of 63 bytes in UTF-8 is sent whole
    const std::string n63 = std::string(61, 'a') + "\xc3\xa9";
    answer(CS_DONE, 0, "route set", 0);
    step("{\"type\":\"input_controls\",\"action\":\"route\",\"name\":\"" + n63 + "\"}",
         "69 args [] iargs [] text \"" + n63 + "\"", "route set");
    answer(CS_DONE, 0, "", 0);
    step("{\"type\":\"input_controls\",\"action\":\"channels\",\"map\":\"LL\"}", "75 args [] iargs [1] text \"\"",
         "The channels were set to LL.");
    step("{\"type\":\"input_controls\",\"action\":\"channels\",\"map\":\"RR\"}", "75 args [] iargs [2] text \"\"",
         "The channels were set to RR.");
    step("{\"type\":\"input_controls\",\"action\":\"channels\",\"map\":\"RL\"}", "75 args [] iargs [3] text \"\"",
         "The channels were set to RL.");
    answer(CS_DONE, 0, "channels LR", 0);
    step("{\"type\":\"input_controls\",\"action\":\"channels\",\"map\":\"LR\"}", "75 args [] iargs [0] text \"\"",
         "channels LR");
    answer(CS_FAILED, 1, "no input", 0);
    step("{\"type\":\"input_controls\",\"action\":\"channels\",\"map\":\"LR\"}", "75 args [] iargs [0] text \"\"",
         "Setting the channels to LR was refused: the engine has no input (the engine's reply: \"no input\").");
    answer(-1, -1, "command failed: no answer from the engine", 0);
    step("{\"type\":\"input_controls\",\"action\":\"refresh\"}", "67 args [] iargs [] text \"\"",
         "Listing the input's controls again was not done: command failed: no answer from the engine.");
    answer(CS_UNKNOWN, 0, "", 0);
    step("{\"type\":\"input_controls\",\"action\":\"refresh\"}", "67 args [] iargs [] text \"\"",
         "Listing the input's controls again was not done: the engine does not know command code 67; it may be older "
         "than this gateway.");

    // refusals: nothing is sent, and the message names the field
    answer(CS_DONE, 0, "should not be sent", 0);
    step("{\"type\":\"input_controls\"}", "nothing",
         "The request was not sent: the field action is missing; it must be \"refresh\", \"set\", \"route\" or "
         "\"channels\".");
    step("{\"type\":\"input_controls\",\"action\":\"reset\"}", "nothing",
         "The request was not sent: the field action must be \"refresh\", \"set\", \"route\" or \"channels\", not "
         "\"reset\".");
    step("{\"type\":\"input_controls\",\"action\":\"set\",\"db\":3}", "nothing",
         "The gain was not set: the field index is missing; it must be a whole number from 0 to 15.");
    step("{\"type\":\"input_controls\",\"action\":\"set\",\"index\":16,\"db\":3}", "nothing",
         "The gain was not set: the field index must be a whole number from 0 to 15, not 16.");
    step("{\"type\":\"input_controls\",\"action\":\"set\",\"index\":-1,\"db\":3}", "nothing",
         "The gain was not set: the field index must be a whole number from 0 to 15, not -1.");
    step("{\"type\":\"input_controls\",\"action\":\"set\",\"index\":1.5,\"db\":3}", "nothing",
         "The gain was not set: the field index must be a whole number from 0 to 15, not 1.5.");
    step("{\"type\":\"input_controls\",\"action\":\"set\",\"index\":\"2\",\"db\":3}", "nothing",
         "The gain was not set: the field index must be a whole number from 0 to 15, not \"2\".");
    step("{\"type\":\"input_controls\",\"action\":\"set\",\"index\":2}", "nothing",
         "The gain was not set: the field db is missing; it must be a finite number of decibels.");
    step("{\"type\":\"input_controls\",\"action\":\"set\",\"index\":2,\"db\":NaN}", "nothing",
         "The gain was not set: the field db must be a finite number of decibels, not NaN.");
    step("{\"type\":\"input_controls\",\"action\":\"set\",\"index\":2,\"db\":-Infinity}", "nothing",
         "The gain was not set: the field db must be a finite number of decibels, not -Infinity.");
    step("{\"type\":\"input_controls\",\"action\":\"set\",\"index\":2,\"db\":null}", "nothing",
         "The gain was not set: the field db must be a finite number of decibels, not null.");
    step("{\"type\":\"input_controls\",\"action\":\"route\"}", "nothing",
         "The microphone was not chosen: the field name is missing; it must be the name of one of PipeWire's routes.");
    step("{\"type\":\"input_controls\",\"action\":\"route\",\"name\":\"\"}", "nothing",
         "The microphone was not chosen: the field name is empty.");
    step("{\"type\":\"input_controls\",\"action\":\"route\",\"name\":5}", "nothing",
         "The microphone was not chosen: the field name must be text, not 5.");
    // 32 characters, 64 bytes in UTF-8: one byte too many
    std::string n64;
    for (int k = 0; k < 32; ++k) n64 += "\xc3\xa9";
    step("{\"type\":\"input_controls\",\"action\":\"route\",\"name\":\"" + n64 + "\"}", "nothing",
         "The microphone was not chosen: the field name is 64 bytes long in UTF-8, and the engine takes at most 63.");
    step("{\"type\":\"input_controls\",\"action\":\"channels\"}", "nothing",
         "The channels were not set: the field map is missing; it must be \"LR\", \"LL\", \"RR\" or \"RL\".");
    step("{\"type\":\"input_controls\",\"action\":\"channels\",\"map\":\"LX\"}", "nothing",
         "The channels were not set: the field map must be \"LR\", \"LL\", \"RR\" or \"RL\", not \"LX\".");
    step("{\"type\":\"input_controls\",\"action\":\"channels\",\"map\":1}", "nothing",
         "The channels were not set: the field map must be \"LR\", \"LL\", \"RR\" or \"RL\", not 1.");
    // the reply's tag: page 3's request, the same reply to page 5's, and a request of no page
    answer(CS_DONE, 0, "", 0);
    tag_step(3, "{\"type\":\"input_controls\",\"action\":\"refresh\"}", 3);
    tag_step(5, "{\"type\":\"input_controls\",\"action\":\"refresh\"}", 5);
    tag_step(0, "{\"type\":\"input_controls\",\"action\":\"refresh\"}", -1);
    gw_set_command_hook(nullptr);
}

// ---- the mapping going away -----------------------------------------------------------------------------------------------

static void close_checks(SharedMapping* map, const std::string& name, const std::string& other) {
    std::printf("-- 3. The mapping going away (texts exact)\n");
    name_mapping("");
    incontrols_check();
    {
        State s = read_state();
        check_text("the state names no mapping any more: input_controls", json_of(s.ic), "null");
        yyjson_doc_free(s.doc);
    }
    name_mapping(name);
    incontrols_check();
    {
        State s = read_state();
        check_text("the mapping named again: input_controls.mode", json_of(at(s.ic, "mode")), "\"pipewire\"");
        yyjson_doc_free(s.doc);
    }
    // a mapping of another layout version is not opened
    SharedMapping m2;
    char err[160];
    if (shm_create(&m2, other.c_str(), input_controls_bytes(), err, sizeof(err))) {
        input_controls_init(m2.base);
        static_cast<InputControlsHeader*>(m2.base)->layout_version = 2;
        name_mapping(other);
        incontrols_check();
        State s = read_state();
        check_text("a mapping of layout version 2: input_controls", json_of(s.ic), "null");
        yyjson_doc_free(s.doc);
        shm_close(&m2);
    } else {
        report(false, "shared memory for " + other, err, "created", 1, 0);
    }
    name_mapping(name);
    incontrols_check();
    incontrols_engine_lost();
    G->have_state = false;
    incontrols_check();
    {
        State s = read_state();
        check_text("the engine lost: input_controls", json_of(s.ic), "null");
        yyjson_doc_free(s.doc);
    }
    (void)map;
}

int main() {
    gw_init(30.0);
    gw_lock();  // every part's function runs with the lock held
    const std::string pid = std::to_string(getpid_());
    const std::string name = "scm-chk-inc-" + pid, other = "scm-chk-inc-old-" + pid;
    SharedMapping map;
    char err[160];
    if (!shm_create(&map, name.c_str(), input_controls_bytes(), err, sizeof(err))) {
        report(false, "shared memory for " + name, err, "created", 1, 0);
    } else {
        input_controls_init(map.base);
        state_checks(&map, name);
        message_checks();
        close_checks(&map, name, other);
        shm_close(&map);
    }
    gw_unlock();
    std::printf("%d checks, %d failed\n", g_checks, g_failed);
    return g_failed ? 1 : 0;
}
