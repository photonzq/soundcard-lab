// The input's controls (notes/framework/interfaces.md, Section 28): the gains that act on the engine's input, their
// kinds, the microphones and the input's channel mapping, which the engine lists into a mapping of its own
// (engine/src/input_controls.h) and names in the state record. This part follows that name as the core follows the
// device list (gw_core.cpp, read_devices), copies the mapping under its sequence count, puts it into the state as
// `input_controls` (Section 28.6) and turns the page's requests into codes 67, 68, 69 and 75.
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#include "gw.h"
#include "input_controls.h"  // the engine's layout (engine/src)
#include "modules.h"

static SharedMapping g_map;
static bool g_open = false;
static std::string g_name;                 // the mapping open, empty when none is
static std::vector<unsigned char> g_copy;  // the last complete copy, at the mapping's own offsets
static bool g_have_copy = false;
static uint64_t g_updates = 0;  // the list count of the last copy
static GwReply g_message;  // the reply to the page's last request (reply.h)

// ---- the mapping --------------------------------------------------------------------------------------------------------

static void close_mapping() {
    if (g_open) shm_close(&g_map);
    g_open = false;
    g_name.clear();
    g_have_copy = false;
    g_copy.clear();
    g_updates = 0;
    G->state_dirty = true;
}

// Open the named mapping and check that it is the engine's input controls of this layout; false when it is not there
// yet or is of another layout, and then it is tried again at the next check.
static bool open_mapping(const std::string& name) {
    char why[160];
    std::memset(&g_map, 0, sizeof(g_map));
    if (!shm_open_existing(&g_map, name.c_str(), why, sizeof(why))) return false;
    const InputControlsHeader* h = static_cast<const InputControlsHeader*>(g_map.base);
    if (g_map.bytes < input_controls_bytes() || std::memcmp(h->magic, kInputControlsMagic, 8) != 0 ||
        h->layout_version != kInputControlsVersion) {
        shm_close(&g_map);
        return false;
    }
    g_open = true;
    g_name = name;
    gw_log("input controls mapping attached: %s", name.c_str());
    return true;
}

// Copy everything after the sequence count (offset 24 to the end) while the count is even and unchanged, as the device
// list is read (engine_link.cpp, devices_read); false if the copy was overtaken too often, and the last copy stays.
static bool read_mapping() {
    const size_t bytes = static_cast<size_t>(input_controls_bytes());
    const unsigned char* base = static_cast<const unsigned char*>(g_map.base);
    const InputControlsHeader* h = static_cast<const InputControlsHeader*>(g_map.base);
    std::vector<unsigned char> buf(bytes, 0);
    for (int attempt = 0; attempt < 1000; ++attempt) {
        const uint64_t b = seq_read_begin(&h->seq);
        if (b & 1) continue;
        std::memcpy(buf.data() + 24, base + 24, bytes - 24);
        if (seq_read_valid(&h->seq, b)) {
            std::memcpy(buf.data(), base, 16);  // the magic, the layout version and the capacity, which never change
            g_copy.swap(buf);
            g_have_copy = true;
            return true;
        }
    }
    return false;
}

static const InputControlsHeader* copy_header() {
    return reinterpret_cast<const InputControlsHeader*>(g_copy.data());
}

void incontrols_init() {
    g_open = false;
    g_name.clear();
    g_have_copy = false;
    g_updates = 0;
    g_message.clear();
}

void incontrols_check() {
    // every quarter second, after the state record was read: the mapping it names, opened again when the name changes,
    // and a fresh copy; a new list (the header's updates) sends the state at once
    std::string name =
        G->have_state ? field_text(G->state.input_controls_mapping, sizeof(G->state.input_controls_mapping)) : "";
    if (name != g_name) {
        close_mapping();
        if (!name.empty() && !open_mapping(name)) return;
    }
    if (!g_open) return;
    const bool had = g_have_copy;
    if (!read_mapping()) return;
    const uint64_t updates = copy_header()->updates;
    if (!had || updates != g_updates) G->state_dirty = true;
    g_updates = updates;
}

void incontrols_engine_lost() {
    close_mapping();
    g_message.clear();
}

// ---- the state ------------------------------------------------------------------------------------------------------------

static const char* mode_text(uint32_t v) {
    switch (v) {
        case CTL_MODE_CARD: return "card";
        case CTL_MODE_PIPEWIRE: return "pipewire";
        case CTL_MODE_ENDPOINT: return "endpoint";
        default: return "none";
    }
}


static const char* kind_text(uint32_t v) {
    return v == KIND_ANALOG ? "analog" : v == KIND_DIGITAL ? "digital" : "unknown";
}

static const char* place_text(uint32_t v) {
    return v == PLACE_ENDPOINT ? "endpoint" : v == PLACE_PIPEWIRE ? "pipewire" : "card";
}

static const char* available_text(uint32_t v) { return v == 0 ? "no" : v == 1 ? "yes" : "unknown"; }

static const char* status_text(int32_t v) {
    switch (v) {
        case SRC_NOT_USED: return "not_used";
        case SRC_OK: return "ok";
        case SRC_MISSING: return "missing";
        case SRC_TIMEOUT: return "timeout";
        case SRC_BAD_OUTPUT: return "bad_output";
        case SRC_NOT_APPLIED: return "not_applied";
        case SRC_WRONG_SOURCE: return "wrong_source";
        default: return "failed";  // SRC_FAILED, and a code this gateway does not know, so that the page shows it
    }
}

static yyjson_mut_val* control_json(yyjson_mut_doc* d, uint32_t index, const InputControlRecord& c) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_int(d, o, "index", index);
    jset_str(d, o, "name", field_text(c.name, sizeof(c.name)));
    jset_str(d, o, "kind", kind_text(c.kind));
    jset_str(d, o, "place", place_text(c.place));
    jset_bool(d, o, "writable", c.writable != 0);
    jset_bool(d, o, "in_path", c.in_path != 0);
    jset_bool(d, o, "set_by_engine", c.set_by_engine != 0);
    // db_known covers the range and the value (input_controls.h): without it all three are null
    const bool known = c.db_known != 0;
    jset_num_or_null(d, o, "min_db", known ? c.min_db : NAN);
    jset_num_or_null(d, o, "max_db", known ? c.max_db : NAN);
    jset_num_or_null(d, o, "value_db", known ? c.value_db : NAN);
    int32_t n = c.step_count;
    if (n < 0) n = 0;
    if (n > static_cast<int32_t>(kMaxControlSteps)) n = static_cast<int32_t>(kMaxControlSteps);
    yyjson_mut_val* steps = yyjson_mut_arr(d);
    for (int32_t k = 0; k < n; ++k)
        yyjson_mut_arr_append(steps, std::isfinite(c.step_db[k]) ? yyjson_mut_real(d, c.step_db[k]) : yyjson_mut_null(d));
    jset_val(d, o, "steps", steps);
    if (n > 0 && c.value_step >= 0 && c.value_step < n)
        jset_int(d, o, "value_step", c.value_step);
    else
        jset_null(d, o, "value_step");
    jset_str(d, o, "where", field_text(c.where, sizeof(c.where)));
    return o;
}

void incontrols_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    if (!g_open || !g_have_copy) {
        jset_null(d, m, "input_controls");
        return;
    }
    void* base = g_copy.data();
    const InputControlsHeader* h = copy_header();
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_str(d, o, "mode", mode_text(h->mode));
    jset_str(d, o, "card", field_text(input_card_text(base), 64));
    jset_str(d, o, "microphone", field_text(input_microphone_text(base), 96));
    jset_str(d, o, "channel_map", h->channel_map < CHMAP_COUNT ? kChannelMapNames[h->channel_map] : "LR");
    jset_num_or_null(d, o, "base_volume", h->base_volume);
    jset_num_or_null(d, o, "route_volume", h->route_volume);
    jset_int(d, o, "updates", static_cast<int64_t>(h->updates));

    const uint32_t count = h->count < kMaxInputControls ? h->count : kMaxInputControls;
    const InputControlRecord* recs = input_control_records(base);
    double total = 0;
    bool any = false;
    yyjson_mut_val* controls = yyjson_mut_arr(d);
    for (uint32_t i = 0; i < count; ++i) {
        yyjson_mut_arr_append(controls, control_json(d, i, recs[i]));
        // PipeWire represents the same gain as the underlying mixer stages.
        if (recs[i].place != PLACE_PIPEWIRE && recs[i].in_path && recs[i].db_known && std::isfinite(recs[i].value_db)) {
            total += recs[i].value_db;
            any = true;
        }
    }
    jset_num_or_null(d, o, "total_db", any ? total : NAN);
    jset_val(d, o, "controls", controls);

    const uint32_t nr = h->route_count < kMaxInputRoutes ? h->route_count : kMaxInputRoutes;
    const InputRouteRecord* routes = input_route_records(base);
    yyjson_mut_val* ra = yyjson_mut_arr(d);
    for (uint32_t i = 0; i < nr; ++i) {
        yyjson_mut_val* r = yyjson_mut_obj(d);
        jset_str(d, r, "name", field_text(routes[i].name, sizeof(routes[i].name)));
        jset_str(d, r, "description", field_text(routes[i].description, sizeof(routes[i].description)));
        jset_str(d, r, "available", available_text(routes[i].available));
        jset_bool(d, r, "active", routes[i].active != 0);
        yyjson_mut_arr_append(ra, r);
    }
    jset_val(d, o, "routes", ra);

    static const char* const kParts[kInputControlSources] = {"pipewire", "codec", "mixer"};
    const InputSourceStatus* st = input_statuses(base);
    yyjson_mut_val* sa = yyjson_mut_arr(d);
    for (uint32_t i = 0; i < kInputControlSources; ++i) {
        yyjson_mut_val* s = yyjson_mut_obj(d);
        jset_str(d, s, "part", kParts[i]);
        jset_str(d, s, "status", status_text(st[i].code));
        jset_str(d, s, "tool", field_text(st[i].tool, sizeof(st[i].tool)));
        jset_str(d, s, "message", field_text(st[i].message, sizeof(st[i].message)));
        yyjson_mut_arr_append(sa, s);
    }
    jset_val(d, o, "sources", sa);
    jset_reply(d, o, "message", g_message, "input_controls.message");
    jset_val(d, m, "input_controls", o);
}

// ---- the page's requests --------------------------------------------------------------------------------------------------

// What a result code of codes 67, 68, 69 and 75 means (Section 28.4).
static std::string result_meaning(uint32_t code, int rc) {
    switch (rc) {
        case 1: return "the engine has no input";
        case 2:
            return code == CMD_INPUT_CONTROL_SET ? "the control index or gain is outside the available range"
                   : code == CMD_INPUT_ROUTE_SET ? "the microphone is unavailable or no longer listed"
                                                 : "there is no such control or microphone";
        case 3:
            return code == CMD_INPUT_CONTROL_SET ? "the control cannot be set in this mode"
                   : code == CMD_INPUT_ROUTE_SET ? "the input is not PipeWire's shared input"
                                                 : "this cannot be done in this mode";
        case 4: return "it did not take; the status of the outside sources says why";
        default: return "the engine gave result code " + std::to_string(rc);
    }
}

// The reply to a request as the page shows it: the engine's reply when it was done, else a sentence that says which
// request it was and why it was not done.
static std::string outcome(const std::string& what, uint32_t code, const CmdResult& r, const std::string& done) {
    const std::string reply = r.reply;
    if (cmd_ok(&r)) return reply.empty() ? done : reply;
    if (r.status == -1)
        return what + " was not done: " + (reply.empty() ? "the command could not be sent to the engine" : reply) + ".";
    if (r.status == CS_UNKNOWN)
        return what + " was not done: the engine does not know command code " + std::to_string(code) +
               "; it may be older than this gateway.";
    if (r.status == CS_ABANDONED) return what + " was not done: the engine abandoned the command.";
    std::string t = what + " was refused: " + result_meaning(code, r.result_code);
    if (!reply.empty()) t += " (the engine's reply: \"" + reply + "\")";
    return t + ".";
}

// A value of a page message as short JSON text, for a refusal that quotes it.
static std::string value_text(yyjson_val* v) {
    size_t len = 0;
    char* t = yyjson_val_write(v, YYJSON_WRITE_ALLOW_INF_AND_NAN, &len);
    std::string s = t ? std::string(t, len) : "?";
    std::free(t);
    if (s.size() > 40) s = utf8_valid(s.substr(0, 37)) + "...";
    return s;
}

static std::string format_db(double v) {
    char b[48];
    std::snprintf(b, sizeof(b), "%.4g dB", v);
    return b;
}

static void do_refresh() {
    const CmdResult r = gw_cmd(CMD_INPUT_CONTROLS_REFRESH);
    g_message = outcome("Listing the input's controls again", CMD_INPUT_CONTROLS_REFRESH, r,
                        "The input's controls were listed again.");
}

static void do_set(const Msg* m) {
    yyjson_val* iv = mget(m, "index");
    if (iv == nullptr) {
        g_message = "The gain was not set: the field index is missing; it must be a whole number from 0 to 15.";
        return;
    }
    const double x = yyjson_is_num(iv) ? yyjson_get_num(iv) : NAN;
    if (!(std::isfinite(x) && x == std::floor(x) && x >= 0 && x <= kMaxInputControls - 1)) {
        g_message = "The gain was not set: the field index must be a whole number from 0 to 15, not " + value_text(iv) +
                    ".";
        return;
    }
    yyjson_val* dv = mget(m, "db");
    if (dv == nullptr) {
        g_message = "The gain was not set: the field db is missing; it must be a finite number of decibels.";
        return;
    }
    const double db = yyjson_is_num(dv) ? yyjson_get_num(dv) : NAN;
    if (!std::isfinite(db)) {
        g_message = "The gain was not set: the field db must be a finite number of decibels, not " + value_text(dv) + ".";
        return;
    }
    const int64_t index = static_cast<int64_t>(x);
    std::string what = "Setting control " + std::to_string(index);
    if (g_have_copy && static_cast<uint32_t>(index) < copy_header()->count) {
        const InputControlRecord& c = input_control_records(g_copy.data())[index];
        what += " (" + field_text(c.name, sizeof(c.name)) + ")";
    }
    what += " to " + format_db(db);
    const CmdResult r = gw_cmd(CMD_INPUT_CONTROL_SET, 0, {db}, {index});
    std::string done = "Control " + std::to_string(index) + " was set";
    done += std::isfinite(r.results[0]) ? "; it reads " + format_db(r.results[0]) + "." : ".";
    g_message = outcome(what, CMD_INPUT_CONTROL_SET, r, done);
}

static void do_route(const Msg* m) {
    yyjson_val* nv = mget(m, "name");
    if (nv == nullptr) {
        g_message = "The microphone was not chosen: the field name is missing; it must be the name of one of "
                    "PipeWire's routes.";
        return;
    }
    if (!yyjson_is_str(nv)) {
        g_message = "The microphone was not chosen: the field name must be text, not " + value_text(nv) + ".";
        return;
    }
    const size_t len = yyjson_get_len(nv);
    const char* name = yyjson_get_str(nv);
    if (len == 0) {
        g_message = "The microphone was not chosen: the field name is empty.";
        return;
    }
    if (std::strlen(name) != len) {
        g_message = "The microphone was not chosen: the field name contains a zero character.";
        return;
    }
    if (len > 63) {
        g_message = "The microphone was not chosen: the field name is " + std::to_string(len) +
                    " bytes long in UTF-8, and the engine takes at most 63.";
        return;
    }
    const CmdResult r = gw_cmd(CMD_INPUT_ROUTE_SET, 0, {}, {}, name);
    g_message = outcome(std::string("Choosing the microphone \"") + name + "\"", CMD_INPUT_ROUTE_SET, r,
                        std::string("The microphone \"") + name + "\" was chosen.");
}

static void do_channels(const Msg* m) {
    yyjson_val* mv = mget(m, "map");
    if (mv == nullptr) {
        g_message = "The channels were not set: the field map is missing; it must be \"LR\", \"LL\", \"RR\" or \"RL\".";
        return;
    }
    int map = -1;
    if (yyjson_is_str(mv))
        for (int k = 0; k < static_cast<int>(CHMAP_COUNT); ++k)
            if (std::strcmp(yyjson_get_str(mv), kChannelMapNames[k]) == 0) map = k;
    if (map < 0) {
        g_message = "The channels were not set: the field map must be \"LR\", \"LL\", \"RR\" or \"RL\", not " +
                    value_text(mv) + ".";
        return;
    }
    const CmdResult r = gw_cmd(CMD_INPUT_CHANNELS_SET, 0, {}, {static_cast<int64_t>(map)});
    g_message = outcome(std::string("Setting the channels to ") + kChannelMapNames[map], CMD_INPUT_CHANNELS_SET, r,
                        std::string("The channels were set to ") + kChannelMapNames[map] + ".");
}

bool incontrols_handle(const char* kind, const Msg* m) {
    // Page message {type: "input_controls", action}: "refresh" (code 67), "set" with index and db (code 68), "route"
    // with name (code 69), "channels" with map (code 75). A request with a field missing or out of range is refused
    // with a message that names the field, and nothing is sent (Section 28.6).
    if (std::strcmp(kind, "input_controls") != 0) return false;
    G->state_dirty = true;
    yyjson_val* a = mget(m, "action");
    const char* action = a != nullptr && yyjson_is_str(a) ? yyjson_get_str(a) : nullptr;
    if (action != nullptr && std::strcmp(action, "refresh") == 0)
        do_refresh();
    else if (action != nullptr && std::strcmp(action, "set") == 0)
        do_set(m);
    else if (action != nullptr && std::strcmp(action, "route") == 0)
        do_route(m);
    else if (action != nullptr && std::strcmp(action, "channels") == 0)
        do_channels(m);
    else if (a == nullptr)
        g_message = "The request was not sent: the field action is missing; it must be \"refresh\", \"set\", \"route\" "
                    "or \"channels\".";
    else
        g_message = "The request was not sent: the field action must be \"refresh\", \"set\", \"route\" or "
                    "\"channels\", not " + value_text(a) + ".";
    // The engine publishes the readback before replying. Send that copy with the command result.
    incontrols_check();
    G->state_dirty = true;
    return true;
}
