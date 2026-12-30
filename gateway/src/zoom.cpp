// The zoom spectrum part (modules.h): the engine's zoom (framework_plan.md, Section 99; notes/framework/interfaces.md,
// Section 40). The page message "zoom" sets it with code 85, switches it off with code 86 and acts on its average with
// code 87; the settings live in the store's object "zoom" (state_defaults.inc), which the state message carries, and
// are stored only when the engine takes them (or while there is no engine, for when one comes). The zoom runs on in
// the engine until a page switches it off (plan Section 99.11), so that the gateway sends its setting again to an engine
// it finds later. Each pass, the engine's newest result in the slot "zoom" goes to the pages that show the view "zoom"
// as a binary message of kind 10 (the average and the record in progress, newest only), and its rows not sent yet as
// one of kind 11 (a time series); the gateway keeps the newest rows of the zoom running (at most 4 MiB, 256 rows) and
// sends them to a page that starts showing the view, so that a window opened again shows them. A single acquisition
// (plan Section 99.15) sets the zoom, waits for the average as set, one record without a count, and switches the zoom
// off; the page's clear_rows drops the kept rows, so that a window opened later starts from new ones.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <deque>
#include <string>
#include <vector>

#include "command_ring.h"
#include "defaults.h"
#include "gw.h"
#include "lockin.h"  // lockin_zoom_release
#include "modules.h"
#include "processing.h"  // kWindowNames, window_code
#include "results_layout.h"

namespace {

constexpr uint32_t KIND_ZOOM = 10, KIND_ZOOM_ROWS = 11;
constexpr uint32_t ZOOM_ROWS_HISTORY = 1u << 16;  // kind 11: the rows kept, to a page that starts showing the view
constexpr size_t kKeptBytes = size_t{4} << 20;
constexpr size_t kKeptRows = 256;

GwReply g_message;          // the engine's reply to the last setting or action (reply.h)
std::string g_level = "ok";  // "ok" or "error"
uint64_t g_n = 0;            // the number of the result read last
Result g_res;
double g_tag = 0.0;          // the number of the setting sent last
// A single acquisition under way (plan Section 99.15): the tag of its setting, whose results alone count, the records
// it waits for, and the page whose request started it, whose reply its end is and whose REST wait it holds (plan
// Section 50.11). Not stored with the settings: a gateway started again runs the zoom as set, not a single.
struct Single {
    bool on = false;
    double tag = 0.0;
    uint64_t target = 1;
    int page = 0;
};
Single g_single;

// The rows sent so far: of which setting and reset, and the newest row's last record.
uint64_t g_rows_gen = 0, g_rows_epoch = UINT64_MAX;
int64_t g_rows_last = -1;
struct KeptRow {
    uint64_t q;               // its last record since the reset
    std::vector<float> v;     // its lines (dBFS)
};
std::deque<KeptRow> g_kept;  // the newest rows of the zoom running, for a page that starts showing the view
size_t g_kept_bytes = 0;
// The rows' context: the newest result's fields that a rows message carries (ResultBuffer itself is not copied: its
// sequence count is atomic).
struct RowsContext {
    double x0, dx, sample_rate;
    uint32_t nfft;
};
RowsContext g_kept_h = {};
ZoomResultInfo g_kept_info = {};

RowsContext context_of(const ResultBuffer& h) { return {h.x0, h.dx, h.sample_rate, h.nfft}; }

yyjson_mut_val* cfg() { return store_obj(&G->store, "zoom"); }

bool has_slot() { return G->results != nullptr && results_slot(G->results, "zoom") != nullptr; }

void say(const std::string& text, const char* level) {
    g_message = text;
    g_level = level;
}

void put_u32(std::string* s, uint32_t v) { bin_append_u32(s, v); }
void put_f64(std::string* s, double v) { bin_append_f64(s, v); }

ZoomResultInfo info_of(const Result& r) {
    ZoomResultInfo info;
    std::memcpy(&info, reinterpret_cast<const unsigned char*>(&r.h) + 152, sizeof(info));
    return info;
}

// Kind 10: the average and the record in progress (interfaces.md, Section 40.4).
std::string traces_frame(const Result& r, const ZoomResultInfo& info) {
    const uint32_t L = info.lines;
    std::string s;
    s.reserve(136 + 8 * static_cast<size_t>(L));
    put_u32(&s, KIND_ZOOM);
    put_u32(&s, 2);
    put_u32(&s, L);
    put_u32(&s, r.h.flags & (RESF_COMPLETE | RESF_HELD));
    put_f64(&s, r.h.x0);
    put_f64(&s, r.h.dx);
    put_f64(&s, info.centre_hz);
    put_f64(&s, r.h.sample_rate);
    put_f64(&s, r.h.enbw_bins);
    put_f64(&s, info.progress_enbw_hz);
    put_f64(&s, info.tag);
    put_f64(&s, static_cast<double>(r.h.first_index));
    put_f64(&s, static_cast<double>(r.h.end_index));
    put_u32(&s, static_cast<uint32_t>(std::min<uint64_t>(r.h.segments, UINT32_MAX)));
    put_u32(&s, r.h.average_count);
    put_u32(&s, info.progress);
    put_u32(&s, r.h.nfft);
    put_u32(&s, info.state);
    put_u32(&s, info.demod);
    put_u32(&s, info.stages);
    put_u32(&s, r.h.window);
    put_u32(&s, info.flags);
    put_u32(&s, static_cast<uint32_t>(std::min<uint64_t>(info.lost, UINT32_MAX)));
    put_u32(&s, static_cast<uint32_t>(info.generation));
    put_u32(&s, static_cast<uint32_t>(info.epoch));
    const size_t need = 2 * static_cast<size_t>(L) * 4;
    if (r.values.size() >= need) s.append(reinterpret_cast<const char*>(r.values.data()), need);
    return s;
}

// Kind 11: rows, each with its last record (interfaces.md, Section 40.4).
std::string rows_frame(const RowsContext& h, const ZoomResultInfo& info, const std::vector<const KeptRow*>& rows,
                       uint32_t flags) {
    const uint32_t L = info.lines;
    std::string s;
    put_u32(&s, KIND_ZOOM_ROWS);
    put_u32(&s, static_cast<uint32_t>(rows.size()));
    put_u32(&s, L);
    put_u32(&s, flags);
    put_f64(&s, h.x0);
    put_f64(&s, h.dx);
    put_f64(&s, info.centre_hz);
    put_f64(&s, h.sample_rate);
    const double row_s = h.sample_rate > 0.0 ? static_cast<double>(info.records_per_row) * h.nfft *
                                                   std::ldexp(1.0, static_cast<int>(info.stages)) / h.sample_rate
                                             : 0.0;
    put_f64(&s, row_s);
    put_f64(&s, static_cast<double>(info.first_out));
    put_f64(&s, static_cast<double>(info.tau));
    put_u32(&s, info.records_per_row);
    put_u32(&s, h.nfft);
    put_u32(&s, info.stages);
    put_u32(&s, static_cast<uint32_t>(info.generation));
    put_u32(&s, static_cast<uint32_t>(info.epoch));
    put_u32(&s, 0);
    for (const KeptRow* k : rows) put_f64(&s, static_cast<double>(k->q));
    for (const KeptRow* k : rows) s.append(reinterpret_cast<const char*>(k->v.data()), k->v.size() * 4);
    return s;
}

void forget_rows() {
    g_kept.clear();
    g_kept_bytes = 0;
    g_rows_last = -1;
}

// The kept rows dropped (the page's clear_rows), the newest one sent remembered, so that no row is sent twice.
void drop_kept_rows() {
    g_kept.clear();
    g_kept_bytes = 0;
}

// The result's rows not sent yet: kept, and sent to the pages that show the view.
void take_rows(const Result& r, const ZoomResultInfo& info) {
    if (info.generation != g_rows_gen || info.epoch != g_rows_epoch) {  // another setting or a reset: rows anew
        forget_rows();
        g_rows_gen = info.generation;
        g_rows_epoch = info.epoch;
    }
    const uint32_t L = info.lines, rows = info.rows;
    if (rows == 0 || L == 0) return;
    const size_t base = 2 * static_cast<size_t>(L);
    if (r.values.size() < 4 * (base + static_cast<size_t>(rows) * L + 2 * static_cast<size_t>(rows))) return;
    const float* v = r.f32();
    const uint32_t* q = reinterpret_cast<const uint32_t*>(v + base + static_cast<size_t>(rows) * L);
    // the rows after the newest one sent (a result holds the rows of the last 2 s, so most are sent already)
    std::vector<KeptRow> fresh;
    for (uint32_t i = 0; i < rows; ++i) {
        const int64_t rec = static_cast<int64_t>(q[2 * i]) | (static_cast<int64_t>(q[2 * i + 1]) << 32);
        if (rec <= g_rows_last) continue;
        KeptRow k;
        k.q = static_cast<uint64_t>(rec);
        k.v.assign(v + base + static_cast<size_t>(i) * L, v + base + static_cast<size_t>(i + 1) * L);
        fresh.push_back(std::move(k));
        g_rows_last = rec;
    }
    g_kept_h = context_of(r.h);
    g_kept_info = info;
    if (fresh.empty()) return;
    if (view_wanted(V_ZOOM)) {
        std::vector<const KeptRow*> p;
        for (const KeptRow& k : fresh) p.push_back(&k);
        send_view_series(V_ZOOM, SERIES_ZOOM, rows_frame(g_kept_h, info, p, 0), true);
    }
    for (KeptRow& k : fresh) {
        g_kept_bytes += k.v.size() * 4;
        g_kept.push_back(std::move(k));
    }
    while (g_kept.size() > 1 && (g_kept.size() > kKeptRows || g_kept_bytes > kKeptBytes)) {
        g_kept_bytes -= g_kept.front().v.size() * 4;
        g_kept.pop_front();
    }
}

// Code 85 for the settings in c: target the demodulator, iargs m, N, the window's code and the count; args the update
// rate and a new tag.
CmdResult send_set(yyjson_mut_val* c) {
    g_tag += 1.0;
    const int64_t win = window_code(jstr(c, "window", "hft144d").c_str());
    return gw_cmd(CMD_ZOOM_SET, static_cast<uint32_t>(jint(c, "demod", 0)), {jnum(c, "rate", 10.0), g_tag},
                  {jint(c, "stages", 10), jint(c, "points", 2048), win < 0 ? 7 : win, jint(c, "count", 0)});
}

}  // namespace

// The window's page at a route of its own (plan Section 99.17; interfaces.md, Section 40.5): zoomspectrum.html at
// /zoom, with a validator as the other pages (http_send_file); /static/zoomspectrum.html stays served as every file of
// the pages' folder is.
static int r_zoom_page(mg_connection* c, void*) {
    http_send_file(c, web_dir() + "/zoomspectrum.html", "Cache-Control: no-cache\r\n");
    return 200;
}

void zoom_init() {
    store_default("zoom", "zoom");
    server_route("/zoom$", r_zoom_page);
}

// The page message {"type": "zoom", "action": "set" | "single" | "off" | "clear" | "stop" | "continue" |
// "clear_rows", ...} (interfaces.md, Section 40.3).
bool zoom_handle(const char* kind, const Msg* m) {
    if (std::strcmp(kind, "zoom") != 0) return false;
    yyjson_mut_doc* d = G->store.doc;
    yyjson_mut_val* c = cfg();
    const std::string action = mstr(m, "action", "");
    if (action == "set" || action == "single") {
        const bool single = action == "single";
        g_single.on = false;  // a setting, or another single, ends one under way
        // the candidate: the stored settings with the fields given, kept only when the engine takes them
        yyjson_mut_val* next = jcopy(d, c);
        static const char* const kInts[] = {"demod", "stages", "points", "count"};
        for (const char* k : kInts) {
            yyjson_val* v = mget(m, k);
            if (v && yyjson_is_num(v) && std::isfinite(yyjson_get_num(v)))
                jset_int(d, next, k, static_cast<int64_t>(std::llround(yyjson_get_num(v))));
        }
        yyjson_val* rate = mget(m, "rate");
        if (rate && yyjson_is_num(rate) && std::isfinite(yyjson_get_num(rate))) jset_num(d, next, "rate", yyjson_get_num(rate));
        if (mstr_in(m, "window", kWindowNames, kProcWindows)) jset_str(d, next, "window", mstr(m, "window", "hft144d"));
        jset_bool(d, next, "on", true);
        if (G->engine == nullptr || !has_slot()) {
            if (single) {  // a single acquisition needs the engine now; the setting is left as it was
                say("a single acquisition needs the engine", "error");
                return true;
            }
            yyjson_mut_obj_put(G->store.root, yyjson_mut_strcpy(d, "zoom"), next);
            say("the zoom needs the engine; it starts when the engine is found", "ok");
            return true;
        }
        // A single on a zoom that runs starts its average again first: the setting sent after it carries a new tag,
        // and only results with that tag count, so a result from before the Clear cannot end the acquisition.
        if (single && jbool(c, "on", false)) {
            CmdResult cl = gw_cmd(CMD_ZOOM_AVERAGE, 0, {}, {0});
            if (!cmd_ok(&cl)) {
                say(gw_said(cl), "error");
                return true;
            }
        }
        CmdResult r = send_set(next);
        if (!cmd_ok(&r)) {
            say(gw_said(r), "error");
            return true;
        }
        jset_int(d, next, "generation", static_cast<int64_t>(r.results[0]));
        yyjson_mut_obj_put(G->store.root, yyjson_mut_strcpy(d, "zoom"), next);
        // a demodulator the zoom switched on and has moved away from goes off again (Section 99.20, case F1)
        lockin_zoom_release(static_cast<int>(jint(next, "demod", 0)));
        if (single) {
            const int64_t count = jint(next, "count", 0);
            g_single = {true, g_tag, count > 0 ? static_cast<uint64_t>(count) : 1u, gw_origin()};
            say("single acquisition: " + std::to_string(g_single.target) + (g_single.target == 1 ? " record" : " records"),
                "ok");
        } else {
            say(r.reply, "ok");
        }
        return true;
    }
    if (action == "off") {
        g_single.on = false;
        jset_bool(d, c, "on", false);
        if (G->engine != nullptr) {
            CmdResult r = gw_cmd(CMD_ZOOM_OFF, 0);
            say(cmd_ok(&r) ? std::string("zoom off") : gw_said(r), cmd_ok(&r) ? "ok" : "error");
        } else {
            say("zoom off", "ok");
        }
        lockin_zoom_release(-1);  // the demodulators it switched on, off again (Section 99.20, case F1)
        forget_rows();
        return true;
    }
    if (action == "clear" || action == "stop" || action == "continue") {
        if (!jbool(c, "on", false) || G->engine == nullptr) {
            say("the zoom is off", "error");
            return true;
        }
        const int64_t a = action == "clear" ? 0 : action == "stop" ? 1 : 2;
        CmdResult r = gw_cmd(CMD_ZOOM_AVERAGE, 0, {}, {a});
        say(cmd_ok(&r) ? std::string(r.reply) : gw_said(r), cmd_ok(&r) ? "ok" : "error");
        return true;
    }
    if (action == "clear_rows") {  // the rows kept for a window opened later; the windows open keep theirs
        drop_kept_rows();
        return true;
    }
    say("zoom: action must be set, single, off, clear, stop, continue or clear_rows", "error");
    return true;
}

// A results mapping just found (an engine found, or the input reopened): the zoom as set, again.
void zoom_engine_setup() {
    g_n = 0;
    yyjson_mut_val* c = cfg();
    if (!jbool(c, "on", false) || !has_slot()) return;
    CmdResult r = send_set(c);
    if (cmd_ok(&r)) jset_int(G->store.doc, c, "generation", static_cast<int64_t>(r.results[0]));
    else say(gw_said(r), "error");
}

void zoom_results_closed() { g_n = 0; }

// Each pass: the engine's newest result, while a page shows the view (or the zoom's rows are to be kept).
void zoom_tick() {
    if (!has_slot() || !jbool(cfg(), "on", false)) return;
    if (!results_read_slot(G->results, "zoom", g_n, &g_res)) return;
    g_n = g_res.number;
    if (g_res.h.kind != RES_ZOOM) return;
    const ZoomResultInfo info = info_of(g_res);
    take_rows(g_res, info);
    if (info.lines == 0) return;
    gw_send_frame(V_ZOOM, traces_frame(g_res, info));
    // A single acquisition ends once a result of its setting holds the records it waits for: the zoom is switched off
    // after that result's traces and rows went out, and its rows and frame stay for the windows.
    if (g_single.on && info.tag == g_single.tag && g_res.h.segments >= g_single.target) {
        const GwOrigin origin(g_single.page);  // its end answers the page that started it (reply.h)
        g_single.on = false;
        jset_bool(G->store.doc, cfg(), "on", false);
        CmdResult r = gw_cmd(CMD_ZOOM_OFF, 0);
        const uint64_t n = g_res.h.segments;
        say(cmd_ok(&r) ? "single acquisition done: " + std::to_string(n) + (n == 1 ? " record" : " records")
                       : gw_said(r), cmd_ok(&r) ? "ok" : "error");
        lockin_zoom_release(-1);  // the demodulators it switched on, off again (Section 99.20, case F1)
        G->state_dirty = true;
    }
}

// A page that starts showing the view gets the kept rows (the newest trace comes from the frames' cache).
void zoom_views_added(int page, unsigned added) {
    if (!(added >> V_ZOOM & 1u) || g_kept.empty()) return;
    std::vector<const KeptRow*> all;
    for (const KeptRow& k : g_kept) all.push_back(&k);
    send_page(page, rows_frame(g_kept_h, g_kept_info, all, ZOOM_ROWS_HISTORY), true);
}

void zoom_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    yyjson_mut_val* z = jcopy(d, cfg());
    jset_reply(d, z, "message", g_message, "zoom.message");
    jset_str(d, z, "level", g_level);
    jset_bool(d, z, "single", g_single.on);  // a single acquisition under way
    jset_val(d, m, "zoom", z);
}

// A single acquisition the page started is under way, while the engine that runs it is there to end it.
bool zoom_run_going(int page) { return g_single.on && page > 0 && g_single.page == page && has_slot(); }
