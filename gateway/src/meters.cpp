// The meters (interfaces.md, Section 19) and their harmonic readings (Section 26.6): a port of
// frontend/scm_client/meters.py (decode) and of the meters' part of frontend/gateway.py (_send_meters,
// _meters_message, _meters_harm_want, _meters_harm_sync, the meters' part of _engine_setup and of shutdown, and the
// state fields meters_message, meters_interval, meters_harmonics). Beyond the port, the gateway switches the engine's
// meter bank off while no page shows the meters and on again at the page's interval when one does (Section 19.3).
//
// From results layout version 3 a row of the meters slot holds 48 columns, the harmonic readings of Section 26.6 in
// columns 26 to 35; a row of 32 columns has none.
#include "meters.h"

#include <chrono>
#include <cmath>
#include <cstring>

#include "defaults.h"
#include "gw.h"
#include "calibration.h"
#include "meters_log.h"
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
// The engine writes kMeterNoLevel = -999 dB (engine/src/meters.h, line 131) for a level of no signal; the test takes
// everything up to 1 dB above it as that marker (the 1 dB margin is a design choice).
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
    // THD in percent from THD in dB, an amplitude ratio: 100 10^(dB / 20)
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
        // the flag bits of the row's MC_FLAGS column as the engine sets them (engine/src/meters.h, lines 91-92):
        // 1 valid, 2 a break in the interval, 4 a sample reached full scale, 8 a true peak above full scale while no
        // sample was
        jset_bool(d, ch, "valid", (flags & 1) != 0);
        jset_bool(d, ch, "break", (flags & 2) != 0);
        jset_bool(d, ch, "clipped", (flags & 4) != 0);
        // a true peak above full scale while no sample reached it (layout version 15; plan Section 155.11)
        jset_bool(d, ch, "over", (flags & 8) != 0);
        jset_val(d, ch, "harmonics", harmonics_json(d, r, n));
        yyjson_mut_arr_append(rows, ch);
    }
    jset_val(d, m, "channels", rows);
    // how this interval's peaks were read (column 36, the same in every row): samples, parabola or oversample
    const int method = channels > 0 && n > MC_PEAK_METHOD ? static_cast<int>(res.f32()[MC_PEAK_METHOD]) : 0;
    jset_str(d, m, "peaks", method == MP_OVERSAMPLE ? "oversample" : method == MP_PARABOLA ? "parabola" : "samples");
    std::string text = json_text(d, m);
    yyjson_mut_doc_free(d);
    return text;
}

// ---- the gateway's meters -----------------------------------------------------------------------------------------------

static uint64_t g_seen = 0;           // result number of the meters last sent (Section 19)
// the meters' starting interval, 0.1 s (ten updates a second), a design choice; a page sets its own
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

// How the meters read their peaks (code 100; interfaces.md, Section 19.3; plan Section 155.11): the Meters page's
// setting, "samples", "parabola" or "oversample" (four points a frame and a parabola, the default), and the request last
// sent, for which results mapping, so that code 100 goes out when the setting changes and to every new engine or
// mapping, whose bank starts with the samples.
static std::string g_peaks = "oversample";
static GwReply g_peaks_message;  // the engine's refusal of code 100 (reply.h)
struct PeaksSent {
    std::string method, results_name;
};
static bool g_peaks_have_sent = false;
static PeaksSent g_peaks_sent;

// code 100's method numbers: 0 samples, 1 parabola, 2 oversample (the engine's MP_* values, engine/src/meters.h;
// interfaces.md, Section 19.3)
static int peaks_code(const std::string& m) { return m == "oversample" ? 2 : m == "parabola" ? 1 : 0; }
static bool g_busy = false;  // a code 80 or 82 of this part is under way
static bool (*g_wanted_hook)() = nullptr;
static void (*g_send_hook)(const std::string&) = nullptr;

void meters_set_wanted_hook(bool (*wanted)()) { g_wanted_hook = wanted; }
void meters_reset_sent() { g_have_sent = false; }

static bool log_keeps_meters();     // with the log, below
static bool log_keeps_harmonics();  // likewise: saving a trace that takes the harmonic fit's readings
// The meters are wanted while a page shows them, or while the trend's log is being saved with a trace they feed, with
// or without a page (framework_plan.md, Section 56.4).
static bool meters_wanted() {
    return (g_wanted_hook != nullptr ? g_wanted_hook() : view_wanted(V_METERS)) || log_keeps_meters();
}

static void follow_results() {
    // a new mapping counts its results from 0 (gateway.py, _check_stream)
    if (G->results != g_results || (G->results != nullptr && G->results_name != g_results_name)) {
        g_results = G->results;
        g_results_name = G->results != nullptr ? G->results_name : "";
        if (G->results != nullptr) g_seen = 0;
    }
}

// ---- the meter bank on only while a page shows the meters (Section 19.3) ------------------------------------------------
// The engine runs the weighting filters and time weightings of every sample of every channel while its bank is on,
// whether or not anyone reads them. The gateway switches it off (code 80 with 0) while no page shows the meters view
// and the trend's log is not being saved with a trace it feeds (Section 56.4),
// and on at the page's interval when one does; the page's interval and harmonic setting stay the gateway's meanwhile
// (meters_interval, meters_harmonics in the state). The engine starts a bank switched on from off afresh (Leq, holds
// and time weightings from nothing), and the gateway sends the pages no interval the slot held before that command, so
// that a page that opens gets fresh meters, the first after one interval. Code 80 goes out once for each results
// mapping (a new engine, or the input opened again, where the engine keeps the bank as it was), and is recorded as sent
// before it goes out, so that no other task sends it again meanwhile.

struct BankWant {
    double interval;           // code 80's argument: the page's interval while a page shows the meters, else 0
    std::string results_name;  // the results mapping it is for; empty without one, when there is nothing to switch
};
static bool g_bank_have_sent = false;
static BankWant g_bank_sent = {0.0, ""};
static uint64_t g_bank_sends = 0;  // code 80s sent: a reply counts only for the latest
static bool g_bank_on = false;     // the engine took the bank on for the present mapping: its intervals go to the pages
static bool g_bank_follow = true;  // false (checks of the Python port): the bank is left as a page's code 80 set it

void meters_set_bank_follow(bool follow) { g_bank_follow = follow; }
void meters_set_send_hook(void (*send)(const std::string&)) { g_send_hook = send; }

static bool bank_have() {
    return G->engine && G->results != nullptr && results_slot(G->results, "meters") != nullptr;
}

// Whether the pages get the meters slot's intervals: always as ported, and with the bank following the pages only once
// the engine has taken it on.
static bool bank_running() { return !g_bank_follow || g_bank_on; }
bool meters_bank_running() { return bank_running(); }

static BankWant bank_want() {
    const bool have = bank_have();
    BankWant w;
    w.interval = have && g_interval > 0 && meters_wanted() ? g_interval : 0.0;
    w.results_name = have ? G->results_name : "";
    return w;
}

// The part of the bank's sync that needs no command: true when nothing (more) is to be sent.
static bool bank_settled(const BankWant& want) {
    if (!g_bank_follow) return true;
    if (g_bank_have_sent && g_bank_sent.interval == want.interval && g_bank_sent.results_name == want.results_name)
        return true;
    if (want.results_name.empty()) {  // no meters to switch (no engine or results mapping yet): nothing to send
        g_bank_sent = want;
        g_bank_have_sent = true;
        g_bank_on = false;
        return true;
    }
    return false;
}

// Code 80 with `interval` for the present mapping. A bank that was not on for this mapping counts its results from what
// the slot holds now, so that an interval published before the bank's pause never reaches a page.
static CmdResult bank_send(double interval) {
    follow_results();  // g_seen counts in the present mapping
    const std::string name = bank_have() ? G->results_name : "";
    const bool starting = !(g_bank_on && g_bank_sent.results_name == name);
    g_bank_sent = {interval, name};
    g_bank_have_sent = true;
    const uint64_t mine = ++g_bank_sends;
    if (starting || interval <= 0) g_bank_on = false;
    if (starting && !name.empty()) g_seen = results_published(G->results, "meters");
    const CmdResult r = gw_cmd(CMD_METERS_SET, 0, {interval});
    if (mine == g_bank_sends)  // no later code 80 went out while this one waited for the engine
        g_bank_on = interval > 0 && cmd_ok(&r) && bank_have() && G->results_name == name;
    return r;
}

static void bank_sync() {
    const BankWant want = bank_want();
    if (bank_settled(want)) return;
    bank_send(want.interval);
}

// A page's interval waits for a code 80 or 82 of this part under way, so that the engine gets them in the order sent.
// It waits at most 400 times 5 ms, 2 s, and then goes on (both numbers are design choices).
static void wait_idle() {
    for (int k = 0; k < 400 && g_busy; ++k) gw_sleep(0.005);
}

// _meters_harm_want: the harmonic readings as they should be in the engine now. On while the setting is on (a page
// shows the table or a panel or trace takes the fit's readings, meters.js) or the trend's log is being saved with a
// trace that takes them, the meters run and at least one page shows the meters view or the log keeps them; with the
// bank following the pages, once the engine has taken the bank on, since it refuses code 82 while the bank is off.
static HarmWant harm_want() {
    HarmWant w;
    w.on = (g_harm.on || log_keeps_harmonics()) && G->engine && G->results != nullptr &&
           results_slot(G->results, "meters") != nullptr && g_interval > 0 && meters_wanted() && bank_running();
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

// Code 100 is due: an engine with meters, and the setting or the mapping changed since it last went out.
static bool peaks_due() {
    if (!G->engine || G->results == nullptr || results_slot(G->results, "meters") == nullptr) return false;
    return !g_peaks_have_sent || g_peaks_sent.method != g_peaks || g_peaks_sent.results_name != G->results_name;
}

static void peaks_send() {
    const PeaksSent want = {g_peaks, G->results_name};
    const CmdResult r = gw_cmd(CMD_METERS_PEAKS, 0, {}, {peaks_code(want.method)});
    g_peaks_sent = want;  // a refusal is not repeated until the setting or the mapping changes
    g_peaks_have_sent = true;
    g_peaks_message = cmd_ok(&r) ? "" : std::string("peaks refused: ") + r.reply;
    G->state_dirty = true;
}

// _meters_harm_sync: code 82 when the harmonic readings should change (interfaces.md, Section 26.6): on with the tone
// and the window while a page shows the meters and the setting is on, off as soon as no page shows them, and on again
// after a new engine or a new input stream. Off is sent only to the engine that had them on. The bank's code 80 goes
// first, in the same task, so that code 82 on finds the bank on.
static void harm_sync() {
    if (g_busy) return;
    g_busy = true;
    bank_sync();
    if (peaks_due()) peaks_send();  // the peak method, which the engine keeps across the bank's restarts
    const HarmWant want = harm_want();
    if (harm_settled(want)) {
        g_busy = false;
        return;
    }
    const bool on = want.on;
    const CmdResult r = gw_cmd(CMD_METERS_HARMONICS, 0, {}, {on ? 1 : 0, g_harm.tone, g_harm.window == "hann" ? 1 : 0});
    g_sent = want;  // a refusal is not repeated until the setting or the engine changes
    g_have_sent = true;
    g_harm.active = on && cmd_ok(&r) && r.results[0] >= 1;
    g_harm.message = cmd_ok(&r) ? "" : std::string("harmonics refused: ") + page_reply(r.reply);
    G->state_dirty = true;
    g_busy = false;
}

void meters_init() { store_default("meters_layout", "meters_layout"); }  // null until a page sends its layout

// The Meters page's layout, kept by the gateway so that every page and a preset find it (framework_plan.md, Section
// 86.14; interfaces.md, Section 19.4): the store's "meters_layout", null until the first page sends the one it keeps
// in its browser, then {panels, trend: {span, traces}, harmonics: {on, tone, window}}, the harmonic box as the user
// ticked it (the fit itself follows the message's own `harmonics`).
static const char* const kLayoutKeys[] = {"panels", "trend", "harmonics"};

// {type: "meters", layout: {...}}: the fields named above replace the kept ones whole; others are left out.
static bool layout_message(const Msg* m) {
    yyjson_val* lv = mget(m, "layout");
    if (lv == nullptr || !yyjson_is_obj(lv)) return false;
    yyjson_mut_val* c = jget(G->store.root, "meters_layout");
    if (c == nullptr || !yyjson_mut_is_obj(c)) {
        c = yyjson_mut_obj(G->store.doc);
        yyjson_mut_obj_put(G->store.root, yyjson_mut_str(G->store.doc, "meters_layout"), c);
    }
    std::vector<std::string> refused;
    jmerge_keys(G->store.doc, c, lv, kLayoutKeys, 3, &refused);
    G->state_dirty = true;
    return true;
}

// ---- the trend's log on disk (meters_log.h; plan Section 55) ---------------------------------------------------------

static MetersLog g_mlog;
// the log's length, 10 s to 3 600 000 s = 1000 h (interfaces.md, the `meters` row of Section 8, `log_s`, and Section
// 19.5; the same bounds as the lock-in history's); both ends are design choices
constexpr double kMlogMinSeconds = 10.0, kMlogMaxSeconds = 3600000.0;  // 10 s to 1000 h

static double unix_now() {
    return std::chrono::duration<double>(std::chrono::system_clock::now().time_since_epoch()).count();
}

void meters_log_enable(bool on) { g_mlog.enabled = on; }
static bool log_keeps_meters() { return mlog_wants(&g_mlog, "meters"); }
static bool log_keeps_harmonics() { return mlog_wants_harmonics(&g_mlog); }
bool meters_log_wants(const char* source) { return mlog_wants(&g_mlog, source); }
MetersLog* meters_log() { return &g_mlog; }
// The calibration in force, for the log's record of the calibration of its values (framework_plan.md, Section
// 138): the numbers the pages convert with (the calibration part's file entries) and the input volume's warning.
static void log_calibration_now() {
    if (!g_mlog.enabled || !g_mlog.recording) return;
    MlogCalibration c;
    c.name = cal_name();
    std::vector<int> chans;
    cal_channels("input", &chans);
    for (int ch : chans) {
        MlogCalInput e;
        e.ch = ch;
        e.k_v_per_fs = e.fs_spl_db = std::nan("");
        cal_k("input", ch, &e.k_v_per_fs);
        cal_fs_spl(ch, &e.fs_spl_db);
        c.inputs.push_back(e);
    }
    CalVolumeStatus vol;
    cal_volume_parts(&vol);
    if (!vol.input_ok) c.volume_warning = vol.input_message;
    mlog_set_calibration(&g_mlog, c);
}

// A write error stops the log (Section 55): the console says so once, with the folder and the reason, since the log
// goes on with no page open and the Meters page is the only one that shows it (framework_plan.md, Section 138).
static void log_error_say() {
    static std::string said;
    if (g_mlog.error == said) return;
    said = g_mlog.error;
    if (!said.empty())
        gw_log("meters log: %s; logging stopped until Clear or another data folder, and the Meters page's Save CSV "
               "writes its own last hour", said.c_str());
}

void meters_log_readout(const std::string& readout) {
    log_calibration_now();
    mlog_sample(&g_mlog, record_folder(), "readout", readout, unix_now());
    log_error_say();
}
void meters_log_page_closed(int page) {
    mlog_page_closed(&g_mlog, page);
    G->state_dirty = true;
}

// {type: "meters", log_traces: [...]}, log_s, log_clear (interfaces.md, Section 19.5): a page's trend traces, the
// length kept, and the page's Clear CSV after its question. False when the message has none of them.
static bool log_message(const Msg* m) {
    bool any = false;
    yyjson_val* list = mget(m, "log_traces");
    if (list != nullptr && yyjson_is_arr(list)) {
        std::vector<MlogTrace> traces;
        size_t i, n;
        yyjson_val* o;
        yyjson_arr_foreach(list, i, n, o) {
            if (!yyjson_is_obj(o)) continue;
            auto text = [o](const char* k, const char* def) {
                yyjson_val* v = yyjson_obj_get(o, k);
                return std::string(v != nullptr && yyjson_is_str(v) ? yyjson_get_str(v) : def);
            };
            MlogTrace tr;
            tr.key = text("key", "");
            tr.reading = text("reading", "");
            yyjson_val* ch = yyjson_obj_get(o, "ch");
            tr.ch = ch != nullptr && yyjson_is_num(ch) ? static_cast<int>(yyjson_get_num(ch)) : 0;
            tr.unit = text("unit", "");
            tr.weighting = text("weighting", "a");
            tr.time = text("time", "f");
            tr.title = text("title", "");
            // a Note's source, reference and gate, a frequency's machine for RPM, and the unit the page's CSV names
            // (framework_plan.md, Section 93.9)
            auto num = [o](const char* k, double def) {
                yyjson_val* v = yyjson_obj_get(o, k);
                return v != nullptr && yyjson_is_num(v) ? yyjson_get_num(v) : def;
            };
            // the defaults of a new panel: the reference pitch A4 = 440 Hz of the Note reading (framework_plan.md,
            // Section 93.3, Eqs. (346) and (347), scientific pitch notation) and a level gate of -60 dBFS ("-60 dBFS
            // for a new panel", Section 93.9); a count of 1 for the frequency's machine (Section 93.9); design
            // choices recorded there
            tr.source = text("source", "peak");
            tr.ref = num("ref", 440.0);
            tr.gate = num("gate", -60.0);
            tr.kind = text("kind", "events");
            tr.count = num("count", 1.0);
            tr.csv_unit = text("csv_unit", "");
            // a channel from 0 to 63 (a design choice)
            if (tr.ch >= 0 && tr.ch < 64) traces.push_back(tr);
        }
        mlog_set_page_traces(&g_mlog, m->page, traces);
        any = true;
    }
    if (mhas(m, "log_s")) {
        const double sec = mnum(m, "log_s", NAN);
        if (!std::isnan(sec)) mlog_set_seconds(&g_mlog, std::min(std::max(sec, kMlogMinSeconds), kMlogMaxSeconds));
        any = true;
    }
    if (mbool(m, "log_clear", false)) {
        mlog_clear(&g_mlog);
        any = true;
    }
    if (mhas(m, "log_record")) {  // the page's Start saving / Stop saving (plan Section 56)
        mlog_set_recording(&g_mlog, mbool(m, "log_record", false));
        any = true;
    }
    if (any) G->state_dirty = true;
    return any;
}

bool meters_handle(const char* kind, const Msg* m) {
    // Page message {type: "meters", interval_s} sets the update interval (0 switches the meters off), and
    // {type: "meters", action: "reset"} starts Leq, the largest levels and the holds again, and
    // {type: "meters", harmonics: {on, tone, window}} sets the harmonic readings (Section 26.6).
    if (std::strcmp(kind, "meters") != 0) return false;
    if (layout_message(m)) return true;
    if (log_message(m)) return true;
    yyjson_val* h = mget(m, "harmonics");
    if (h != nullptr && yyjson_is_obj(h)) {
        yyjson_val* on = yyjson_obj_get(h, "on");
        if (on != nullptr) g_harm.on = yyjson_is_true(on);
        yyjson_val* tone = yyjson_obj_get(h, "tone");
        if (tone != nullptr) {
            double t = vnum(tone, g_harm.tone);
            // one of the generator's four tones, 0 to 3 (the engine's tone numbers, interfaces.md, codes 20 and 21)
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
    if (mhas(m, "peaks")) {  // {type: "meters", peaks: "samples" | "parabola" | "oversample"} (Section 19.3)
        const std::string v = mstr(m, "peaks", g_peaks.c_str());
        if (v == "samples" || v == "parabola" || v == "oversample") {
            g_peaks = v;
            G->state_dirty = true;
            harm_sync();  // code 100 now, as the harmonics' code 82; if a code 80 or 82 is under way, at the next check
        }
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
        // The page's setting. With the bank following the pages it runs with it only while a page shows the meters,
        // and is switched off with this command otherwise; the engine's reply says whether it has meters at all.
        CmdResult r;
        if (g_bank_follow) {
            wait_idle();
            g_busy = true;
            r = bank_send(interval > 0 && meters_wanted() ? interval : 0.0);
            g_busy = false;
        } else {
            r = gw_cmd(CMD_METERS_SET, 0, {interval});
        }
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
    // every quarter second: the bank and the harmonic readings as the pages want them; a command goes out from a task
    // of its own, as the Python gateway spawns _meters_harm_sync, so that the main loop does not wait for the engine
    follow_results();
    if (g_busy) return;
    if (bank_settled(bank_want()) && harm_settled(harm_want()) && !peaks_due()) return;
    gw_spawn(harm_sync);
}

void meters_tick(double t) {
    // _send_meters: the engine's meters (Section 19), as the message {type: "meters"} to the pages that show them,
    // each new interval once.
    (void)t;
    follow_results();
    if (G->results == nullptr || results_slot(G->results, "meters") == nullptr || !meters_wanted() || !bank_running())
        return;
    Result r;
    if (!results_read_slot(G->results, "meters", g_seen, &r)) return;
    g_seen = results_published(G->results, "meters");
    std::string text = meters_decode(r);
    log_calibration_now();
    mlog_sample(&g_mlog, record_folder(), "meters", text, unix_now());  // the trend's traces (plan Section 55)
    log_error_say();
    if (g_send_hook != nullptr)
        g_send_hook(text);
    else
        send_view(V_METERS, text, false);
}

void meters_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    jset_reply(d, m, "meters_message", g_message, "meters_message");
    jset_num(d, m, "meters_interval", g_interval);
    jset_str(d, m, "meters_peaks", g_peaks);  // how the meters read their peaks (Section 19.3)
    jset_reply(d, m, "meters_peaks_message", g_peaks_message, "meters_peaks_message");
    yyjson_mut_val* h = yyjson_mut_obj(d);
    jset_bool(d, h, "on", g_harm.on);
    jset_int(d, h, "tone", g_harm.tone);
    jset_str(d, h, "window", g_harm.window);
    jset_bool(d, h, "active", g_harm.active);
    jset_reply(d, h, "message", g_harm.message, "meters_harmonics.message");
    jset_val(d, m, "meters_harmonics", h);
    jset_val(d, m, "meters_layout", jcopy(d, jget(G->store.root, "meters_layout")));
    // the trend's log (plan Section 55): only where the gateway keeps it on disk; a page without the record writes
    // its own CSV of the hour it holds
    if (g_mlog.enabled) {
        yyjson_mut_val* lg = yyjson_mut_obj(d);
        jset_num(d, lg, "seconds", g_mlog.seconds);
        jset_val(d, lg, "kept", yyjson_mut_uint(d, mlog_records(&g_mlog)));
        jset_val(d, lg, "bytes", yyjson_mut_uint(d, mlog_bytes(&g_mlog)));
        jset_int(d, lg, "traces", static_cast<int64_t>(mlog_traces_now(&g_mlog)));
        jset_str(d, lg, "error", g_mlog.error);
        // the first value not written, for the page's Save CSV notice (framework_plan.md, Section 138)
        if (!g_mlog.error.empty()) jset_num(d, lg, "error_time", g_mlog.error_t);
        jset_bool(d, lg, "recording", g_mlog.recording);
        jset_val(d, m, "meters_log", lg);
    }
}

void meters_engine_setup() {
    // the interval a page set (Section 19); with the bank following the pages, the bank as they want it for this
    // engine or results mapping, unless a code 80 or 82 is under way, after which the next check sends it
    if (!g_bank_follow) {
        if (G->results != nullptr && results_slot(G->results, "meters") != nullptr)
            gw_cmd(CMD_METERS_SET, 0, {g_interval});
        return;
    }
    if (g_busy) return;
    g_busy = true;
    bank_sync();
    g_busy = false;
}

void meters_shutdown() {
    // the meters spend nothing on harmonics once no page shows them
    if (g_harm.active) gw_cmd(CMD_METERS_HARMONICS, 0, {}, {0, 0, 0});
}
