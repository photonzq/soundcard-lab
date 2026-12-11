// The meters (interfaces.md, Section 19) and their harmonic readings (Section 26.6): a port of
// frontend/scm_client/meters.py (decode) and of the meters' part of frontend/gateway.py (_send_meters,
// _meters_message, _meters_harm_want, _meters_harm_sync, the meters' part of _engine_setup and of shutdown, and the
// state fields meters_message, meters_interval, meters_harmonics).
//
// From results layout version 3 a row of the meters slot holds 48 columns, the harmonic readings of Section 26.6 in
// columns 26 to 35; a row of 32 columns has none.
#include "meters.h"

#include <cmath>
#include <cstring>

#include "gw.h"
#include "modules.h"
// The engine's header of the same name, for the columns of a meters row (this folder's meters.h is the gateway's).
#include "../../engine/src/meters.h"

// ---- decoding (meters.py) -----------------------------------------------------------------------------------------------

struct Column {
    const char* key;
    uint32_t col;
};

// The columns of a channel's row (engine/src/meters.h, MeterColumn), in the order of meters.py's dictionaries.
static const Column kScalars[] = {{"rms", MC_RMS},
                                  {"mean", MC_MEAN},
                                  {"ac_rms", MC_AC_RMS},
                                  {"peak", MC_PEAK},
                                  {"max", MC_MAX},
                                  {"min", MC_MIN},
                                  {"pkpk", MC_PKPK},
                                  {"crest", MC_CREST},
                                  {"peak_hold", MC_PEAK_HOLD},
                                  {"max_hold", MC_MAX_HOLD},
                                  {"min_hold", MC_MIN_HOLD},
                                  {"leq_seconds", MC_LEQ_SECONDS},
                                  {"interval_s", MC_INTERVAL_S}};
static const Column kLevels[] = {{"zf", MC_LZF},     {"zs", MC_LZS},     {"af", MC_LAF},       {"as", MC_LAS},
                                 {"cf", MC_LCF},     {"cs", MC_LCS},     {"zeq", MC_LZEQ},     {"aeq", MC_LAEQ},
                                 {"ceq", MC_LCEQ},   {"zfmax", MC_LZFMAX}, {"afmax", MC_LAFMAX}, {"cfmax", MC_LCFMAX}};

// A level, or None for no signal at all (kMeterNoLevel) or a value that is not finite.
static void set_level(yyjson_mut_doc* d, yyjson_mut_val* o, const char* key, float v) {
    const double x = static_cast<double>(v);
    if (x <= static_cast<double>(kMeterNoLevel) + 1 || !std::isfinite(x))
        jset_null(d, o, key);
    else
        jset_num(d, o, key, x);
}

static bool level_ok(float v) {
    const double x = static_cast<double>(v);
    return !(x <= static_cast<double>(kMeterNoLevel) + 1 || !std::isfinite(x));
}

// A row's harmonic readings, or None for a row without them (results layout version 2). Without a reading of this
// interval (the tone off or changing, or the readings off) every value is None.
static yyjson_mut_val* harmonics_json(yyjson_mut_doc* d, const float* r, size_t n) {
    if (n <= MC_H_PERIODS) return yyjson_mut_null(d);
    const int flags = static_cast<int>(r[MC_H_FLAGS]);
    const bool reading = (flags & 1) != 0;
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_bool(d, o, "reading", reading);
    jset_bool(d, o, "on", (flags & 2) != 0);
    if (!reading) {
        for (const char* k : {"freq_hz", "level_dbfs", "phase_deg", "thd_db", "thd_pct"}) jset_null(d, o, k);
        yyjson_mut_val* hd = yyjson_mut_arr(d);
        for (int k = 0; k < 4; ++k) yyjson_mut_arr_append(hd, yyjson_mut_null(d));
        jset_val(d, o, "hd_dbc", hd);
        jset_null(d, o, "periods");
        return o;
    }
    jset_num(d, o, "freq_hz", static_cast<double>(r[MC_H_FREQ]));
    set_level(d, o, "level_dbfs", r[MC_H_LEVEL]);
    jset_num(d, o, "phase_deg", static_cast<double>(r[MC_H_PHASE]));
    set_level(d, o, "thd_db", r[MC_H_THD]);
    if (level_ok(r[MC_H_THD]))
        jset_num(d, o, "thd_pct", 100.0 * std::pow(10.0, static_cast<double>(r[MC_H_THD]) / 20.0));
    else
        jset_null(d, o, "thd_pct");
    yyjson_mut_val* hd = yyjson_mut_arr(d);
    for (int k = 0; k < 4; ++k) {
        const float v = r[MC_H2 + k];
        yyjson_mut_arr_append(hd, level_ok(v) ? yyjson_mut_real(d, static_cast<double>(v)) : yyjson_mut_null(d));
    }
    jset_val(d, o, "hd_dbc", hd);
    jset_int(d, o, "periods", static_cast<int64_t>(r[MC_H_PERIODS]));
    return o;
}

std::string meters_decode(const Result& res) {
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* m = yyjson_mut_obj(d);
    jset_str(d, m, "type", "meters");
    jset_int(d, m, "first_index", static_cast<int64_t>(res.h.first_index));
    jset_int(d, m, "end_index", static_cast<int64_t>(res.h.end_index));
    jset_num(d, m, "sample_rate", res.h.sample_rate);
    jset_num(d, m, "interval_s", res.h.dx);
    yyjson_mut_val* rows = yyjson_mut_arr(d);
    const uint32_t channels = res.h.channels;
    const size_t total = res.values.size() / sizeof(float);
    const size_t n = channels > 0 ? total / channels : 0;
    for (uint32_t c = 0; c < channels && n > MC_INTERVAL_S; ++c) {
        const float* r = res.f32() + c * n;
        const int flags = static_cast<int>(r[MC_FLAGS]);
        yyjson_mut_val* ch = yyjson_mut_obj(d);
        for (const Column& s : kScalars) jset_num(d, ch, s.key, static_cast<double>(r[s.col]));
        yyjson_mut_val* lv = yyjson_mut_obj(d);
        for (const Column& s : kLevels) set_level(d, lv, s.key, r[s.col]);
        jset_val(d, ch, "levels", lv);
        jset_bool(d, ch, "valid", (flags & 1) != 0);
        jset_bool(d, ch, "break", (flags & 2) != 0);
        jset_bool(d, ch, "clipped", (flags & 4) != 0);
        jset_val(d, ch, "harmonics", harmonics_json(d, r, n));
        yyjson_mut_arr_append(rows, ch);
    }
    jset_val(d, m, "channels", rows);
    std::string text = json_text(d, m);
    yyjson_mut_doc_free(d);
    return text;
}

// ---- the gateway's meters -----------------------------------------------------------------------------------------------

static uint64_t g_seen = 0;           // result number of the meters last sent (Section 19)
static double g_interval = 0.1;
static GwReply g_message;  // the engine's reply to the last refused interval or to a reset (reply.h)
static const ResultsMap* g_results = nullptr;  // the results mapping g_seen counts in: a new one counts from 0
static std::string g_results_name;

// The harmonic readings (Section 26.6): the Meters page's setting, whether the engine has them on, and the request
// last applied (on or off, for which engine and input stream), so that code 82 goes out only when that changes.
struct HarmSetting {
    bool on;
    int tone;
    std::string window;
    bool active;
    GwReply message;  // a refusal of code 82 (reply.h): tagged when a page's request made it
};
static HarmSetting g_harm = {false, 0, "periods", false, {}};

struct HarmWant {
    bool on;
    int tone;
    std::string window;
    std::string results_name, stream_key;
    uint32_t stream_gen;
};

static bool operator==(const HarmWant& a, const HarmWant& b) {
    // ((on, tone, window) or (False,), (results name, input stream))
    if (a.on != b.on) return false;
    if (a.on && (a.tone != b.tone || a.window != b.window)) return false;
    return a.results_name == b.results_name && a.stream_key == b.stream_key && a.stream_gen == b.stream_gen;
}

static bool g_have_sent = false;  // meters_harm_sent is not None
static HarmWant g_sent;
static bool g_busy = false;
static bool (*g_wanted_hook)() = nullptr;

void meters_set_wanted_hook(bool (*wanted)()) { g_wanted_hook = wanted; }
void meters_reset_sent() { g_have_sent = false; }

static bool meters_wanted() { return g_wanted_hook != nullptr ? g_wanted_hook() : view_wanted(V_METERS); }

static void follow_results() {
    // a new mapping counts its results from 0 (gateway.py, _check_stream)
    if (G->results != g_results || (G->results != nullptr && G->results_name != g_results_name)) {
        g_results = G->results;
        g_results_name = G->results != nullptr ? G->results_name : "";
        if (G->results != nullptr) g_seen = 0;
    }
}

// _meters_harm_want: the harmonic readings as they should be in the engine now. On while the setting is on, the
// meters run and at least one page shows the meters view.
static HarmWant harm_want() {
    HarmWant w;
    w.on = g_harm.on && G->engine && G->results != nullptr && results_slot(G->results, "meters") != nullptr &&
           g_interval > 0 && meters_wanted();
    w.tone = g_harm.tone;
    w.window = g_harm.window;
    w.results_name = G->results_name;
    w.stream_key = G->stream_key;
    w.stream_gen = G->stream_key_gen;
    return w;
}

// The part of _meters_harm_sync that needs no command: true when nothing (more) is to be sent.
static bool harm_settled(const HarmWant& want) {
    if (g_have_sent && g_sent == want) return true;
    if (!want.on && (!g_have_sent || !g_sent.on || g_sent.results_name != want.results_name || !G->engine)) {
        // off, and the engine that had them on is gone (a new engine starts with them off): nothing to send
        g_sent = want;
        g_have_sent = true;
        if (g_harm.active) {
            g_harm.active = false;
            G->state_dirty = true;
        }
        return true;
    }
    return false;
}

// The engine's reply to code 82 as the Meters page shows it: without the command code the engine names at its end
// ("meters are off (code 80)", engine/src/meters.cpp, meters_harmonics_problem, where code 80 is the command that
// switches the meters off with an interval of 0), which says nothing to the page's user (ui_audit.md, MTR-4); the
// engine's console keeps it.
static std::string page_reply(const char* reply) {
    std::string t = reply;
    const size_t at = t.rfind(" (code ");
    if (at != std::string::npos && !t.empty() && t.back() == ')') t.erase(at);
    return t;
}

// _meters_harm_sync: code 82 when the harmonic readings should change (interfaces.md, Section 26.6): on with the tone
// and the window while a page shows the meters and the setting is on, off as soon as no page shows them, and on again
// after a new engine or a new input stream. Off is sent only to the engine that had them on.
static void harm_sync() {
    if (g_busy) return;
    const HarmWant want = harm_want();
    if (harm_settled(want)) return;
    g_busy = true;
    const bool on = want.on;
    const CmdResult r = gw_cmd(CMD_METERS_HARMONICS, 0, {}, {on ? 1 : 0, g_harm.tone, g_harm.window == "hann" ? 1 : 0});
    g_sent = want;  // a refusal is not repeated until the setting or the engine changes
    g_have_sent = true;
    g_harm.active = on && cmd_ok(&r) && r.results[0] >= 1;
    g_harm.message = cmd_ok(&r) ? "" : std::string("harmonics refused: ") + page_reply(r.reply);
    G->state_dirty = true;
    g_busy = false;
}

void meters_init() {}

bool meters_handle(const char* kind, const Msg* m) {
    // Page message {type: "meters", interval_s} sets the update interval (0 switches the meters off), and
    // {type: "meters", action: "reset"} starts Leq, the largest levels and the holds again, and
    // {type: "meters", harmonics: {on, tone, window}} sets the harmonic readings (Section 26.6).
    if (std::strcmp(kind, "meters") != 0) return false;
    yyjson_val* h = mget(m, "harmonics");
    if (h != nullptr && yyjson_is_obj(h)) {
        yyjson_val* on = yyjson_obj_get(h, "on");
        if (on != nullptr) g_harm.on = yyjson_is_true(on);
        yyjson_val* tone = yyjson_obj_get(h, "tone");
        if (tone != nullptr) {
            double t = vnum(tone, g_harm.tone);
            t = t < 0 ? 0 : t > 3 ? 3 : t;
            g_harm.tone = static_cast<int>(t);
        }
        yyjson_val* w = yyjson_obj_get(h, "window");
        if (w != nullptr && yyjson_is_str(w) &&
            (std::strcmp(yyjson_get_str(w), "periods") == 0 || std::strcmp(yyjson_get_str(w), "hann") == 0))
            g_harm.window = yyjson_get_str(w);
        G->state_dirty = true;
        harm_sync();
        return true;
    }
    if (mstr_is(m, "action", "reset")) {
        const CmdResult r = gw_cmd(CMD_METERS_RESET);
        g_message = cmd_ok(&r) ? "Leq and holds started again" : std::string("reset refused: ") + r.reply;
        G->state_dirty = true;
        return true;
    }
    if (mhas(m, "interval_s")) {
        const double interval = mnum(m, "interval_s", g_interval);
        const CmdResult r = gw_cmd(CMD_METERS_SET, 0, {interval});
        if (cmd_ok(&r)) {  // an interval the engine refuses is not kept, so the page's select returns to the one in force
            g_interval = interval;
            g_message = "";
        } else {
            g_message = std::string("interval refused: ") + r.reply;
        }
        G->state_dirty = true;
    }
    return true;
}

void meters_check() {
    // every quarter second: the harmonic readings as the pages want them; a command goes out from a task of its own,
    // as the Python gateway spawns _meters_harm_sync, so that the main loop does not wait for the engine
    follow_results();
    if (g_busy) return;
    if (harm_settled(harm_want())) return;
    gw_spawn(harm_sync);
}

void meters_tick(double t) {
    // _send_meters: the engine's meters (Section 19), as the message {type: "meters"} to the pages that show them,
    // each new interval once.
    (void)t;
    follow_results();
    if (G->results == nullptr || results_slot(G->results, "meters") == nullptr || !meters_wanted()) return;
    Result r;
    if (!results_read_slot(G->results, "meters", g_seen, &r)) return;
    g_seen = results_published(G->results, "meters");
    send_view(V_METERS, meters_decode(r), false);
}

void meters_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    jset_reply(d, m, "meters_message", g_message, "meters_message");
    jset_num(d, m, "meters_interval", g_interval);
    yyjson_mut_val* h = yyjson_mut_obj(d);
    jset_bool(d, h, "on", g_harm.on);
    jset_int(d, h, "tone", g_harm.tone);
    jset_str(d, h, "window", g_harm.window);
    jset_bool(d, h, "active", g_harm.active);
    jset_reply(d, h, "message", g_harm.message, "meters_harmonics.message");
    jset_val(d, m, "meters_harmonics", h);
}

void meters_engine_setup() {
    // the interval a page set (Section 19)
    if (G->results != nullptr && results_slot(G->results, "meters") != nullptr) gw_cmd(CMD_METERS_SET, 0, {g_interval});
}

void meters_shutdown() {
    // the meters spend nothing on harmonics once no page shows them
    if (g_harm.active) gw_cmd(CMD_METERS_HARMONICS, 0, {}, {0, 0, 0});
}
