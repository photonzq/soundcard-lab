// Checks of the gateway's zoom part (zoom.cpp; notes/framework/interfaces.md, Section 40):
//   - the default state's field "zoom";
//   - the page message "zoom" through gw_handle without an engine (the settings kept, nothing sent) and with a
//     stand-in for the engine's commands: code 85 with its target and arguments from the settings, again when a
//     results mapping is found, a refusal that keeps the settings in force and says why, codes 87 (Clear, Stop,
//     Continue) and 86 (off), and an action it does not know;
//   - the engine's results read from a zoom slot in shared memory and passed on to a page that shows the view "zoom"
//     (the remote page stands in for one): the kind 10 message field by field, the rows as kind 11 messages, each row
//     sent once, and the rows kept sent to a page that starts showing the view, marked as history;
//   - plan Section 99.15: clear_rows (no kept rows for a page that starts showing the view, no row sent twice) and a
//     single acquisition (Clear first while the zoom runs, then a setting with a new tag; ended by a result of that
//     tag with the records it waits for, the zoom then switched off; one record without a count; a setting cancels
//     it);
//   - plan Section 50.11: the single acquisition going for the page that asked, and for the REST front end's wait,
//     not for another page and no more once it ended; its end's reply tagged with the page that asked;
//   - plan Section 99.20 (case F1): a demodulator that a lock-in set marked by "zoom" switched on is switched off
//     (code 51, its settings kept) when the zoom moves to another demodulator and at Off; one that was on before, or
//     that a lock-in message from elsewhere set meanwhile, stays on.
// Each check prints ok or FAIL, its name, the value, the reference, the error and the tolerance; at the end the number
// that failed. Exit code 1 if any failed.
#include <cmath>
#include <cstdio>
#include <cstring>
#include <limits>
#include <mutex>
#include <string>
#include <vector>

#include "defaults.h"
#include "gw.h"
#include "modules.h"
#include "remote.h"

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
static void check_num_d(const std::string& name, double v, double ref, double tol) {
    double err = std::fabs(v - ref);
    if (std::isnan(err)) err = (std::isnan(v) && std::isnan(ref)) ? 0.0 : INFINITY;
    char a[64], b[64];
    std::snprintf(a, sizeof(a), "%.17g", v);
    std::snprintf(b, sizeof(b), "%.17g", ref);
    report(err <= tol, name, a, b, err, tol);
}
// any numbers, compared as doubles (the counts and codes here are small integers)
template <typename A, typename B>
static void check_num(const std::string& name, A v, B ref, double tol) {
    check_num_d(name, static_cast<double>(v), static_cast<double>(ref), tol);
}
static void check_str(const std::string& name, const std::string& v, const std::string& ref) {
    report(v == ref, name, "\"" + v + "\"", "\"" + ref + "\"", v == ref ? 0 : 1, 0);
}

// ---- a stand-in for the engine's commands -----------------------------------------------------------------------------

struct Sent {
    uint32_t code, target;
    std::vector<double> args;
    std::vector<int64_t> iargs;
};
static std::mutex g_mu;
static std::vector<Sent> g_sent;
static bool g_refuse = false;

static void stand_in(uint32_t code, uint32_t target, const std::vector<double>& args, const std::vector<int64_t>& iargs,
                     const char*, CmdResult* out) {
    {
        std::lock_guard<std::mutex> g(g_mu);
        g_sent.push_back(Sent{code, target, args, iargs});
    }
    std::memset(out, 0, sizeof(*out));
    out->status = CS_DONE;
    if (code == CMD_ZOOM_SET && g_refuse) {
        out->result_code = 3;
        std::snprintf(out->reply, sizeof(out->reply), "band outside input (Eq. 376)");
        return;
    }
    if (code == CMD_ZOOM_SET) {
        out->results[0] = 4;  // the setting's generation
        std::snprintf(out->reply, sizeof(out->reply), "zoom set");
    } else if (code == CMD_ZOOM_AVERAGE) {
        std::snprintf(out->reply, sizeof(out->reply), "average cleared");
    } else {
        std::snprintf(out->reply, sizeof(out->reply), "zoom off");
    }
}

static void handle(const std::string& json) {
    Msg m;
    if (!msg_parse(json.data(), json.size(), &m)) {
        report(false, "message parsed: " + json, "no", "yes", 1, 0);
        return;
    }
    m.page = 1;
    gw_lock();
    gw_handle("zoom", &m);
    gw_unlock();
    msg_free(&m);
}

// The state's field "zoom".
static yyjson_doc* g_state = nullptr;
static yyjson_val* zoom_state_now() {
    if (g_state) yyjson_doc_free(g_state);
    gw_lock();
    const std::string text = gw_state_message();
    gw_unlock();
    g_state = yyjson_read(text.data(), text.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
    return g_state ? yyjson_obj_get(yyjson_doc_get_root(g_state), "zoom") : nullptr;
}
static double znum(yyjson_val* z, const char* k) {
    yyjson_val* v = z ? yyjson_obj_get(z, k) : nullptr;
    return v && yyjson_is_num(v) ? yyjson_get_num(v) : (v && yyjson_is_bool(v) ? (yyjson_get_bool(v) ? 1.0 : 0.0) : NAN);
}
// The page a reply of the last state answers, by the reply's path in the state's "replies" (interfaces.md, Section 8.3);
// 0 when the state names none.
static double reply_tag(const char* path) {
    yyjson_val* r = g_state ? yyjson_obj_get(yyjson_doc_get_root(g_state), "replies") : nullptr;
    yyjson_val* v = r ? yyjson_obj_get(r, path) : nullptr;
    return v && yyjson_is_num(v) ? yyjson_get_num(v) : 0.0;
}
static std::string zstr(yyjson_val* z, const char* k) {
    yyjson_val* v = z ? yyjson_obj_get(z, k) : nullptr;
    return v && yyjson_is_str(v) ? yyjson_get_str(v) : "";
}

static Sent last_sent() {
    std::lock_guard<std::mutex> g(g_mu);
    return g_sent.empty() ? Sent{0, 0, {}, {}} : g_sent.back();
}
static size_t sent_count() {
    std::lock_guard<std::mutex> g(g_mu);
    return g_sent.size();
}

static void check_set(const std::string& what, const Sent& s, uint32_t demod, int64_t m, int64_t N, int64_t window,
                      int64_t count, double rate) {
    check_num(what + ": code 85", s.code, CMD_ZOOM_SET, 0);
    check_num(what + ": target, the demodulator", s.target, demod, 0);
    check_num(what + ": iargs[0], the stages m", s.iargs.size() > 0 ? s.iargs[0] : -1, m, 0);
    check_num(what + ": iargs[1], the points N", s.iargs.size() > 1 ? s.iargs[1] : -1, N, 0);
    check_num(what + ": iargs[2], the window's code", s.iargs.size() > 2 ? s.iargs[2] : -1, window, 0);
    check_num(what + ": iargs[3], the count", s.iargs.size() > 3 ? s.iargs[3] : -1, count, 0);
    check_num(what + ": args[0], the update rate", s.args.size() > 0 ? s.args[0] : -1, rate, 0);
}

// ---- the engine's results -----------------------------------------------------------------------------------------------

static uint32_t u32_at(const std::string& s, size_t off) {
    uint32_t v = 0;
    if (off + 4 <= s.size()) std::memcpy(&v, s.data() + off, 4);
    return v;
}
static double f64_at(const std::string& s, size_t off) {
    double v = 0;
    if (off + 8 <= s.size()) std::memcpy(&v, s.data() + off, 8);
    return v;
}
static float f32_at(const std::string& s, size_t off) {
    float v = 0;
    if (off + 4 <= s.size()) std::memcpy(&v, s.data() + off, 4);
    return v;
}

// Publish a zoom result as the engine's worker does (results_layout.h, RES_ZOOM): L lines, the average's line i at
// -100 + i / 10, the record in progress's at -120 + i / 10, rows r with their lines at -140 + r + i / 100, the rows'
// last records first_row .. first_row + rows - 1; tag and segments as the result's setting and records averaged.
static void publish_zoom(void* base, uint32_t L, uint32_t rows, uint64_t first_row, uint64_t epoch, double tag = 2.0,
                         uint64_t segments = 7) {
    ResultBuffer* b = results_begin(base, 0);
    float* v = results_values(b);
    for (uint32_t i = 0; i < L; ++i) {
        v[i] = -100.0f + i / 10.0f;
        v[L + i] = -120.0f + i / 10.0f;
    }
    for (uint32_t r = 0; r < rows; ++r)
        for (uint32_t i = 0; i < L; ++i) v[2 * L + r * L + i] = -140.0f + static_cast<float>(first_row + r) + i / 100.0f;
    uint32_t* q = reinterpret_cast<uint32_t*>(v + 2 * L + static_cast<size_t>(rows) * L);
    for (uint32_t r = 0; r < rows; ++r) {
        q[2 * r] = static_cast<uint32_t>(first_row + r);
        q[2 * r + 1] = 0;
    }
    b->kind = RES_ZOOM;
    b->channels = 1;
    b->points = 2 * L + rows * (L + 2);
    b->flags = RESF_COMPLETE;
    b->first_index = 1000;
    b->end_index = 9000;
    b->x0 = -50.0 * 5.859375;
    b->dx = 5.859375;
    b->sample_rate = 48000.0;
    b->segments = segments;
    b->window = 7;
    b->average_count = 7;
    b->enbw_bins = 4.5386048;
    b->nfft = 128;
    ZoomResultInfo info = {};
    info.generation = 4;
    info.epoch = epoch;
    info.first_out = 3718;
    info.lost = 3;
    info.centre_hz = 1000.0;
    info.tag = tag;
    info.progress_enbw_hz = 40.5;
    info.state = 2;
    info.demod = 2;
    info.stages = 6;
    info.lines = L;
    info.progress = 77;
    info.rows = rows;
    info.records_per_row = 1;
    info.flags = 4;
    info.tau = 1859;
    std::memcpy(reinterpret_cast<uint8_t*>(b) + 152, &info, sizeof(info));
    results_publish(base, 0, b);
}

static void check_results() {
    const std::string name = "scm-chk-zoom-results-" + std::to_string(getpid_());
    ResultSlotRequest req = {RES_ZOOM, 0, 1, kZoomValues, "zoom"};
    const uint64_t bytes = results_layout_bytes(&req, 1);
    SharedMapping rm;
    char err[160];
    if (!shm_create(&rm, name.c_str(), bytes, err, sizeof(err)) || !results_init(rm.base, bytes, &req, 1, 1)) {
        report(false, "results mapping with a zoom slot", err, "created", 1, 0);
        return;
    }
    G->results = results_open(name.c_str());
    report(G->results != nullptr, "results mapping opened", G->results ? "yes" : "no", "yes", G->results ? 0 : 1, 0);
    if (G->results == nullptr) return;
    // the remote page stands in for a page that shows the view "zoom"
    const int page = remote_page();
    set_page_views(page, 1u << V_ZOOM);
    // the zoom on, as the engine would have it
    g_refuse = false;
    gw_lock();
    zoom_engine_setup();
    gw_unlock();
    check_num("engine found: code 85 sent again for the zoom that is on", last_sent().code, CMD_ZOOM_SET, 0);
    const uint32_t L = 101;
    publish_zoom(rm.base, L, 3, 0, 1);
    gw_lock();
    zoom_tick();
    gw_unlock();
    RemoteMessage msg;
    const bool got = remote_latest("zoom", 0, 0.0, &msg);
    report(got, "kind 10 sent to a page that shows the view", got ? "yes" : "no", "yes", got ? 0 : 1, 0);
    if (got) {
        const std::string& s = *msg.data;
        check_num("kind 10: bytes, 136 + 8 L", s.size(), 136 + 8.0 * L, 0);
        check_num("kind 10: kind", u32_at(s, 0), 10, 0);
        check_num("kind 10: channels, the average and the record in progress", u32_at(s, 4), 2, 0);
        check_num("kind 10: points, the lines L", u32_at(s, 8), L, 0);
        check_num("kind 10: flags, the average complete (bit 3)", u32_at(s, 12), RESF_COMPLETE, 0);
        check_num("kind 10: x0, the first line's offset (Hz)", f64_at(s, 16), -50.0 * 5.859375, 0);
        check_num("kind 10: dx, the lines' spacing (Hz)", f64_at(s, 24), 5.859375, 0);
        check_num("kind 10: the centre (Hz)", f64_at(s, 32), 1000.0, 0);
        check_num("kind 10: the input's rate (Hz)", f64_at(s, 40), 48000.0, 0);
        check_num("kind 10: the window's noise bandwidth (lines)", f64_at(s, 48), 4.5386048, 0);
        check_num("kind 10: the record in progress's noise bandwidth (Hz)", f64_at(s, 56), 40.5, 0);
        check_num("kind 10: the tag", f64_at(s, 64), 2.0, 0);
        check_num("kind 10: the averaged records' first input index", f64_at(s, 72), 1000, 0);
        check_num("kind 10: their end index", f64_at(s, 80), 9000, 0);
        check_num("kind 10: records averaged", u32_at(s, 88), 7, 0);
        check_num("kind 10: the count", u32_at(s, 92), 7, 0);
        check_num("kind 10: the record in progress's outputs n", u32_at(s, 96), 77, 0);
        check_num("kind 10: N", u32_at(s, 100), 128, 0);
        check_num("kind 10: the state", u32_at(s, 104), 2, 0);
        check_num("kind 10: the demodulator", u32_at(s, 108), 2, 0);
        check_num("kind 10: the stages m", u32_at(s, 112), 6, 0);
        check_num("kind 10: the window", u32_at(s, 116), 7, 0);
        check_num("kind 10: the info's flags", u32_at(s, 120), 4, 0);
        check_num("kind 10: records lost", u32_at(s, 124), 3, 0);
        check_num("kind 10: the generation", u32_at(s, 128), 4, 0);
        check_num("kind 10: the epoch", u32_at(s, 132), 1, 0);
        check_num("kind 10: the average's line 0 (dBFS)", f32_at(s, 136), -100.0, 0);
        check_num("kind 10: the average's line 100", f32_at(s, 136 + 4 * 100), -100.0 + 10.0, 1e-5);
        check_num("kind 10: the record in progress's line 0", f32_at(s, 136 + 4 * L), -120.0, 0);
    }
    RemoteMessage rows;
    bool gr = remote_latest("zoom_rows", 0, 0.0, &rows);
    report(gr, "kind 11 sent with the result's rows", gr ? "yes" : "no", "yes", gr ? 0 : 1, 0);
    if (gr) {
        const std::string& s = *rows.data;
        check_num("kind 11: kind", u32_at(s, 0), 11, 0);
        check_num("kind 11: rows", u32_at(s, 4), 3, 0);
        check_num("kind 11: lines", u32_at(s, 8), L, 0);
        check_num("kind 11: flags (not history)", u32_at(s, 12), 0, 0);
        check_num("kind 11: the time a row spans (s), N 2^m / fs", f64_at(s, 48), 128.0 * 64.0 / 48000.0, 1e-15);
        check_num("kind 11: the first output's index", f64_at(s, 56), 3718, 0);
        check_num("kind 11: tau", f64_at(s, 64), 1859, 0);
        check_num("kind 11: records per row", u32_at(s, 72), 1, 0);
        check_num("kind 11: N", u32_at(s, 76), 128, 0);
        check_num("kind 11: m", u32_at(s, 80), 6, 0);
        check_num("kind 11: the rows' last records: first", f64_at(s, 96), 0, 0);
        check_num("kind 11: the rows' last records: last", f64_at(s, 96 + 16), 2, 0);
        check_num("kind 11: bytes, 96 + 8 rows + 4 rows L", s.size(), 96 + 24 + 12.0 * L, 0);
        check_num("kind 11: row 2's line 0 (dBFS)", f32_at(s, 96 + 24 + 4 * 2 * L), -138.0, 0);
    }
    // the next result holds rows 1 to 4: only 3 and 4 are new
    publish_zoom(rm.base, L, 4, 1, 1);
    gw_lock();
    zoom_tick();
    gw_unlock();
    gr = remote_latest("zoom_rows", rows.seq, 0.0, &rows);
    report(gr, "kind 11 for the next result", gr ? "yes" : "no", "yes", gr ? 0 : 1, 0);
    if (gr) {
        const std::string& s = *rows.data;
        check_num("kind 11: only the rows not sent before (3 and 4)", u32_at(s, 4), 2, 0);
        check_num("kind 11: its first row's last record", f64_at(s, 96), 3, 0);
    }
    // a page that starts showing the view: the kept rows, 0 to 4, as history
    gw_lock();
    zoom_views_added(page, 1u << V_ZOOM);
    gw_unlock();
    gr = remote_latest("zoom_rows", rows.seq, 0.0, &rows);
    report(gr, "kind 11 with the kept rows for a page that starts showing the view", gr ? "yes" : "no", "yes",
           gr ? 0 : 1, 0);
    if (gr) {
        const std::string& s = *rows.data;
        check_num("history: flags bit 16", u32_at(s, 12), 1u << 16, 0);
        check_num("history: every row kept (0 to 4)", u32_at(s, 4), 5, 0);
        check_num("history: the oldest row's last record", f64_at(s, 96), 0, 0);
    }
    // a reset (a new epoch): the rows start again, row 0 is new again
    publish_zoom(rm.base, L, 1, 0, 2);
    gw_lock();
    zoom_tick();
    gw_unlock();
    gr = remote_latest("zoom_rows", rows.seq, 0.0, &rows);
    report(gr, "kind 11 after a reset", gr ? "yes" : "no", "yes", gr ? 0 : 1, 0);
    if (gr) check_num("after a reset: row 0 sent again (its epoch 2)", u32_at(*rows.data, 88), 2, 0);

    // clear_rows (plan Section 99.15): the kept rows dropped, the newest row sent remembered
    handle(R"({"type":"zoom","action":"clear_rows"})");
    gw_lock();
    zoom_views_added(page, 1u << V_ZOOM);
    gw_unlock();
    gr = remote_latest("zoom_rows", rows.seq, 0.0, &rows);
    report(!gr, "clear_rows: no kept rows for a page that starts showing the view", gr ? "sent" : "none", "none",
           gr ? 1 : 0, 0);
    publish_zoom(rm.base, L, 1, 0, 2);  // row 0 of epoch 2 once more
    gw_lock();
    zoom_tick();
    gw_unlock();
    gr = remote_latest("zoom_rows", rows.seq, 0.0, &rows);
    report(!gr, "clear_rows: a row sent before is not sent again", gr ? "sent" : "none", "none", gr ? 1 : 0, 0);

    // Single (plan Section 99.15), the zoom on: Clear, then the setting with a new tag
    size_t n0 = sent_count();
    handle(R"({"type":"zoom","action":"single","count":3})");
    std::vector<Sent> since;
    {
        std::lock_guard<std::mutex> g(g_mu);
        since.assign(g_sent.begin() + static_cast<long>(n0), g_sent.end());
    }
    check_num("single while on: two commands", since.size(), 2, 0);
    if (since.size() == 2) {
        check_num("single while on: first Clear (code 87, 0)", since[0].code, CMD_ZOOM_AVERAGE, 0);
        check_num("single while on: Clear's action 0", since[0].iargs.empty() ? -1 : since[0].iargs[0], 0, 0);
        check_num("single while on: then the setting (code 85)", since[1].code, CMD_ZOOM_SET, 0);
        check_num("single: its count 3", since[1].iargs.size() > 3 ? since[1].iargs[3] : -1, 3, 0);
    }
    const double tag = last_sent().args.size() > 1 ? last_sent().args[1] : -1.0;
    yyjson_val* z = zoom_state_now();
    check_num("single: under way in the state", znum(z, "single"), 1, 0);
    check_str("single: the reply", zstr(z, "message"), "single acquisition: 3 records");
    // plan Section 50.11: a program's wait follows the single acquisition its request started
    gw_lock();
    check_num("single: going for the page that asked (zoom_run_going)", zoom_run_going(1) ? 1 : 0, 1, 0);
    check_num("single: not for another page", zoom_run_going(2) ? 1 : 0, 0, 0);
    check_num("single: the REST front end's wait holds (remote_runs_going)", remote_runs_going(1) ? 1 : 0, 1, 0);
    gw_unlock();
    publish_zoom(rm.base, L, 0, 0, 2, tag - 1.0, 5);  // a result of the setting before: does not count
    gw_lock();
    zoom_tick();
    gw_unlock();
    z = zoom_state_now();
    check_num("single: a result of another tag does not end it", znum(z, "single"), 1, 0);
    publish_zoom(rm.base, L, 0, 0, 2, tag, 2);
    gw_lock();
    zoom_tick();
    gw_unlock();
    z = zoom_state_now();
    check_num("single: 2 of 3 records does not end it", znum(z, "single"), 1, 0);
    check_num("single: the zoom still on", znum(z, "on"), 1, 0);
    publish_zoom(rm.base, L, 0, 0, 2, tag, 3);
    gw_lock();
    zoom_tick();
    gw_unlock();
    z = zoom_state_now();
    check_num("single: 3 of 3 ends it", znum(z, "single"), 0, 0);
    check_num("single ended: the zoom switched off (code 86)", last_sent().code, CMD_ZOOM_OFF, 0);
    check_num("single ended: off in the state", znum(z, "on"), 0, 0);
    check_str("single ended: the reply", zstr(z, "message"), "single acquisition done: 3 records");
    check_num("single ended: its reply answers the page that asked (replies[\"zoom.message\"])", reply_tag("zoom.message"),
              1, 0);
    gw_lock();
    check_num("single ended: going no more", zoom_run_going(1) ? 1 : 0, 0, 0);
    gw_unlock();
    // the zoom off: no Clear; without a count, one record
    n0 = sent_count();
    handle(R"({"type":"zoom","action":"single","count":0})");
    check_num("single while off: the setting alone", sent_count() - n0, 1, 0);
    check_num("single while off: code 85", last_sent().code, CMD_ZOOM_SET, 0);
    z = zoom_state_now();
    check_str("single without a count: one record", zstr(z, "message"), "single acquisition: 1 record");
    publish_zoom(rm.base, L, 0, 0, 2, last_sent().args.size() > 1 ? last_sent().args[1] : -1.0, 1);
    gw_lock();
    zoom_tick();
    gw_unlock();
    z = zoom_state_now();
    check_str("single without a count: ended after one record", zstr(z, "message"), "single acquisition done: 1 record");
    // a setting cancels a single under way
    handle(R"({"type":"zoom","action":"single","count":0})");
    handle(R"({"type":"zoom","action":"set"})");
    z = zoom_state_now();
    check_num("a setting during a single cancels it", znum(z, "single"), 0, 0);
    check_num("  the zoom stays on", znum(z, "on"), 1, 0);
    results_close(G->results);
    G->results = nullptr;
    shm_close(&rm);
}

// A lock-in message as a page sends it, and demodulator j's `on` and `freq_hz` in the state's "lockin".
static void handle_lockin(const std::string& json) {
    Msg m;
    if (!msg_parse(json.data(), json.size(), &m)) {
        report(false, "message parsed: " + json, "no", "yes", 1, 0);
        return;
    }
    m.page = 1;
    gw_lock();
    gw_handle("lockin", &m);
    gw_unlock();
    msg_free(&m);
}
static double demod_field(int j, const char* k) {
    zoom_state_now();  // the state read again
    yyjson_val* lk = g_state ? yyjson_obj_get(yyjson_doc_get_root(g_state), "lockin") : nullptr;
    yyjson_val* ds = lk ? yyjson_obj_get(lk, "demods") : nullptr;
    return znum(ds ? yyjson_arr_get(ds, static_cast<size_t>(j)) : nullptr, k);
}
static size_t offs_for(uint32_t j) {  // code 51 (a demodulator's Off) sent for demodulator j
    std::lock_guard<std::mutex> g(g_mu);
    size_t n = 0;
    for (const Sent& s : g_sent) n += s.code == CMD_LOCKIN_OFF && s.target == j;
    return n;
}

// Plan Section 99.20, case F1: the zoom gives back the demodulators it switched on.
static void check_release() {
    std::printf("the demodulators the zoom switched on (plan Section 99.20)\n");
    handle_lockin(R"({"type":"lockin","action":"set","index":1,"settings":{"ref":"oscillator","freq_hz":1500},)"
                  R"("by":"zoom"})");
    handle(R"({"type":"zoom","action":"set","demod":1})");
    check_num("the zoom's set switched demodulator 2 on", demod_field(1, "on"), 1, 0);
    handle_lockin(R"({"type":"lockin","action":"set","index":0,"settings":{"ref":"oscillator","freq_hz":1000}})");
    handle_lockin(R"({"type":"lockin","action":"retune","index":0,"freq_hz":1200,"by":"zoom"})");
    handle(R"({"type":"zoom","action":"set","demod":0})");
    check_num("the zoom moved to demodulator 1: demodulator 2, which it switched on, off again", demod_field(1, "on"),
              0, 0);
    check_num("  code 51 sent once for demodulator 2", offs_for(1), 1, 0);
    check_num("  its settings kept: 1500 Hz", demod_field(1, "freq_hz"), 1500, 0);
    check_num("  demodulator 1, on before, stays on", demod_field(0, "on"), 1, 0);
    handle(R"({"type":"zoom","action":"off"})");
    check_num("Off: demodulator 1, the user's, stays on", demod_field(0, "on"), 1, 0);
    check_num("  and no code 51 for it", offs_for(0), 0, 0);
    handle_lockin(R"({"type":"lockin","action":"set","index":2,"settings":{"ref":"oscillator","freq_hz":700},)"
                  R"("by":"zoom"})");
    handle(R"({"type":"zoom","action":"set","demod":2})");
    handle_lockin(R"({"type":"lockin","action":"set","index":2,"settings":{"tau":0.2}})");
    handle(R"({"type":"zoom","action":"off"})");
    check_num("demodulator 3 switched on by the zoom, then set from elsewhere: the user's, on after Off",
              demod_field(2, "on"), 1, 0);
    handle_lockin(R"({"type":"lockin","action":"set","index":3,"settings":{"ref":"oscillator","freq_hz":900},)"
                  R"("by":"zoom"})");
    handle(R"({"type":"zoom","action":"set","demod":3})");
    handle(R"({"type":"zoom","action":"off"})");
    check_num("Off: demodulator 4, which the zoom switched on, off again", demod_field(3, "on"), 0, 0);
    check_num("  code 51 sent once for it", offs_for(3), 1, 0);
}

int main() {
    json_store_init(&G->store);
    G->have_state = false;
    G->stream = nullptr;
    G->results = nullptr;
    G->devices = nullptr;
    G->running = true;
    lockin_init();  // the lock-in's settings, for the demodulators the zoom switches (Section 99.20)
    zoom_init();

    yyjson_val* z = zoom_state_now();
    check_num("default: off", znum(z, "on"), 0, 0);
    check_num("default: demodulator 1 (0)", znum(z, "demod"), 0, 0);
    check_num("default: m = 10", znum(z, "stages"), 10, 0);
    check_num("default: N = 2048 (1600 lines)", znum(z, "points"), 2048, 0);
    check_str("default: HFT144D", zstr(z, "window"), "hft144d");
    check_num("default: every record until Clear (count 0)", znum(z, "count"), 0, 0);
    check_num("default: 10 updates a second", znum(z, "rate"), 10, 0);

    gw_set_command_hook(stand_in);
    // no engine: the settings kept, nothing sent
    handle(R"({"type":"zoom","action":"set","demod":2,"stages":6,"points":128,"window":"hann","count":5,"rate":3})");
    z = zoom_state_now();
    check_num("no engine: nothing sent", sent_count(), 0, 0);
    check_num("no engine: on", znum(z, "on"), 1, 0);
    check_num("no engine: m kept", znum(z, "stages"), 6, 0);
    check_str("no engine: window kept", zstr(z, "window"), "hann");
    check_str("no engine: it says so", zstr(z, "message"), "the zoom needs the engine; it starts when the engine is found");

    G->engine = std::shared_ptr<EngineLink>(new EngineLink(), [](EngineLink*) {});
    // a results mapping is needed for code 85 (has_slot): the results part sets it; here the set waits for it
    handle(R"({"type":"zoom","action":"set","stages":7})");
    z = zoom_state_now();
    check_num("engine without a zoom slot: nothing sent", sent_count(), 0, 0);
    check_results();  // sends code 85 again at the engine's set-up, and reads the results

    // with the slot gone, the actions still need the engine: put a mapping with a zoom slot back for them
    const std::string name = "scm-chk-zoom-results2-" + std::to_string(getpid_());
    ResultSlotRequest req = {RES_ZOOM, 0, 1, kZoomValues, "zoom"};
    const uint64_t bytes = results_layout_bytes(&req, 1);
    SharedMapping rm;
    char err[160];
    if (shm_create(&rm, name.c_str(), bytes, err, sizeof(err)) && results_init(rm.base, bytes, &req, 1, 1))
        G->results = results_open(name.c_str());
    handle(R"({"type":"zoom","action":"set","demod":3,"stages":8,"points":4096,"window":"albrecht7","count":0,"rate":2.5})");
    check_set("set", last_sent(), 3, 8, 4096, 8, 0, 2.5);
    z = zoom_state_now();
    check_num("set: the engine's generation kept", znum(z, "generation"), 4, 0);
    check_str("set: the reply", zstr(z, "message"), "zoom set");
    check_str("set: level", zstr(z, "level"), "ok");
    g_refuse = true;
    handle(R"({"type":"zoom","action":"set","stages":20})");
    z = zoom_state_now();
    check_num("refused: the stages in force kept", znum(z, "stages"), 8, 0);
    check_str("refused: the reply", zstr(z, "message"), "refused: band outside input (Eq. 376)");
    check_str("refused: level", zstr(z, "level"), "error");
    g_refuse = false;
    handle(R"({"type":"zoom","action":"clear"})");
    check_num("clear: code 87", last_sent().code, CMD_ZOOM_AVERAGE, 0);
    check_num("clear: iargs[0] 0", last_sent().iargs.empty() ? -1 : last_sent().iargs[0], 0, 0);
    handle(R"({"type":"zoom","action":"stop"})");
    check_num("stop: iargs[0] 1", last_sent().iargs.empty() ? -1 : last_sent().iargs[0], 1, 0);
    handle(R"({"type":"zoom","action":"continue"})");
    check_num("continue: iargs[0] 2", last_sent().iargs.empty() ? -1 : last_sent().iargs[0], 2, 0);
    handle(R"({"type":"zoom","action":"off"})");
    z = zoom_state_now();
    check_num("off: code 86", last_sent().code, CMD_ZOOM_OFF, 0);
    check_num("off: on false", znum(z, "on"), 0, 0);
    const size_t before = sent_count();
    handle(R"({"type":"zoom","action":"clear"})");
    z = zoom_state_now();
    check_num("clear while off: nothing sent", sent_count(), before, 0);
    check_str("clear while off: it says so", zstr(z, "message"), "the zoom is off");
    handle(R"({"type":"zoom","action":"jump"})");
    z = zoom_state_now();
    check_str("an action it does not know", zstr(z, "message"),
              "zoom: action must be set, single, off, clear, stop, continue or clear_rows");
    check_release();
    if (G->results) results_close(G->results);
    G->results = nullptr;
    shm_close(&rm);
    gw_set_command_hook(nullptr);
    G->engine.reset();
    std::printf("%d of %d checks failed\n", g_failed, g_checks);
    return g_failed ? 1 : 0;
}
