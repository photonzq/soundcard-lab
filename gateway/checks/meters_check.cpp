// Checks of the meters' port (meters.cpp) against the Python code, from the reference values
// notes/framework/scripts_archive/gateway_port/reference_tools/filter_reference.py wrote into gateway/checks/data/filter_meters.json:
//   1. meters.decode on synthetic results of the meters slot: 48 columns with a harmonic reading, 48 without one,
//      and 32 columns (results layout 2, no harmonics), with levels of no signal and flags (the fields "over" and
//      "peaks" of results layout 15 added to the reference by
//      notes/framework/scripts_archive/scope_peaks_build/update_filter_meters_reference.py);
//   2. the gateway's meters messages through a stand-in for the engine (gw_set_command_hook): the interval, the
//      reset, the harmonic readings (code 82) as pages show the meters or not, a new input stream, the engine setup and
//      the shutdown; the commands, and the state fields meters_message, meters_interval, meters_harmonics. These are
//      the Python gateway's, which left the meter bank on, so the bank's following of the pages is held here;
//   3. the meter bank on only while a page shows the meters (interfaces.md, Section 19.3), through the same stand-in
//      and a meters slot of the check's own: code 80 with 0 while no page shows them, at the page's interval when one
//      does, before code 82; the interval and the harmonic setting kept across; no interval the slot held before the
//      bank came on sent to the pages; a refused code 80 not repeated and no code 82 after it;
//   4. how the meters read their peaks (code 100; framework_plan.md, Section 155.11): the setting sent once to every
//      engine or results mapping with meters, whatever the bank, at once when a page changes it, never for an unknown
//      method or an engine without meters, a refusal kept in meters_peaks_message and not repeated; and the decoded
//      message's "over" (flag 8) and "peaks" (column 36). Part 2 leaves code 100 out, the Python reference being older.
// Each line: ok or FAIL, the name, the value, the reference, the error and the tolerance; at the end the count failed.
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

#include "gw.h"
#include "files.h"
#include "files_data.h"
#include "meters.h"
#include "meters_log.h"
#include "modules.h"
#include "../../engine/src/meters.h"  // the result's columns (MC_FLAGS, MC_PEAK_METHOD)

#ifndef GATEWAY_SOURCE_DIR
#define GATEWAY_SOURCE_DIR "."
#endif

// meters.cpp's switches for checks: the bank following the pages (on unless held), and the meters messages to the
// pages handed to `send` instead of the server (null restores the server).

static int g_failed = 0, g_checks = 0;

static void check(const std::string& name, double value, double ref, double tol) {
    const double err = std::fabs(value - ref);
    const bool ok = err <= tol;
    ++g_checks;
    if (!ok) ++g_failed;
    std::printf("%s  %s: value %.10g, reference %.10g, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL",
                name.c_str(), value, ref, err, tol);
}

static void check_text(const std::string& name, const std::string& value, const std::string& ref) {
    const bool ok = value == ref;
    ++g_checks;
    if (!ok) ++g_failed;
    std::printf("%s  %s: value \"%s\", reference \"%s\", error %d, tolerance 0\n", ok ? "ok  " : "FAIL", name.c_str(),
                value.c_str(), ref.c_str(), ok ? 0 : 1);
}

static yyjson_val* get(yyjson_val* o, const char* k) { return yyjson_obj_get(o, k); }
static double num(yyjson_val* o, const char* k) { return yyjson_get_num(get(o, k)); }
static std::string str(yyjson_val* v) { return v && yyjson_is_str(v) ? std::string(yyjson_get_str(v)) : ""; }

// A comparison of two JSON values (the C++ one against the Python one): keys, types, lengths, texts, booleans and nulls
// must agree; numbers within rel * |ref| + 1e-12.
struct Cmp {
    double rel;
    int structural;
    std::string first;
    double worst;
    std::string worst_at;
};

static void mismatch(Cmp* c, const std::string& path) {
    if (c->structural++ == 0) c->first = path;
}

static void cmp_val(Cmp* c, yyjson_val* a, yyjson_val* b, const std::string& path) {
    if (a == nullptr || b == nullptr) {
        mismatch(c, path + " (missing)");
        return;
    }
    if (yyjson_is_num(a) || yyjson_is_num(b)) {
        if (!(yyjson_is_num(a) && yyjson_is_num(b))) {
            mismatch(c, path + " (number)");
            return;
        }
        const double x = yyjson_get_num(a), y = yyjson_get_num(b);
        const double r = std::fabs(x - y) / (c->rel * std::fabs(y) + 1e-12);
        if (!(r <= c->worst)) {
            c->worst = std::isnan(r) ? HUGE_VAL : r;
            c->worst_at = path;
        }
        return;
    }
    if (yyjson_get_type(a) != yyjson_get_type(b)) {
        mismatch(c, path + " (type)");
        return;
    }
    if (yyjson_is_str(b)) {
        if (std::strcmp(yyjson_get_str(a), yyjson_get_str(b)) != 0)
            mismatch(c, path + " (\"" + yyjson_get_str(a) + "\" vs \"" + yyjson_get_str(b) + "\")");
    } else if (yyjson_is_bool(b)) {
        if (yyjson_get_bool(a) != yyjson_get_bool(b)) mismatch(c, path + " (bool)");
    } else if (yyjson_is_arr(b)) {
        if (yyjson_arr_size(a) != yyjson_arr_size(b)) {
            mismatch(c, path + " (length)");
            return;
        }
        size_t i, mx;
        yyjson_val* v;
        yyjson_arr_foreach(b, i, mx, v) cmp_val(c, yyjson_arr_get(a, i), v, path + "[" + std::to_string(i) + "]");
    } else if (yyjson_is_obj(b)) {
        if (yyjson_obj_size(a) != yyjson_obj_size(b)) mismatch(c, path + " (keys)");
        size_t i, mx;
        yyjson_val *k, *v;
        yyjson_obj_foreach(b, i, mx, k, v) cmp_val(c, yyjson_obj_get(a, yyjson_get_str(k)), v,
                                                   path + "." + yyjson_get_str(k));
    }
}

static void check_json(const std::string& name, yyjson_val* mine, yyjson_val* ref, double rel) {
    Cmp c = {rel, 0, "", 0.0, ""};
    cmp_val(&c, mine, ref, "");
    ++g_checks;
    const bool ok = c.structural == 0 && c.worst <= 1.0;
    if (!ok) ++g_failed;
    std::printf("%s  %s: structural differences %d%s%s, largest numeric error / tolerance %.3g%s%s (tolerance 1)\n",
                ok ? "ok  " : "FAIL", name.c_str(), c.structural, c.structural ? ", first at " : "", c.first.c_str(),
                c.worst, c.worst_at.empty() ? "" : " at ", c.worst_at.c_str());
}

// ---- 1. decoding ------------------------------------------------------------------------------------------------------------

static void decode_checks(yyjson_val* cases) {
    std::printf("-- 1. meters.decode on synthetic results (tolerance: numbers 1e-12 relative, the rest exact)\n");
    size_t i, mx;
    yyjson_val* e;
    yyjson_arr_foreach(cases, i, mx, e) {
        yyjson_val* h = get(e, "header");
        Result r{};
        r.h.first_index = static_cast<uint64_t>(num(h, "first_index"));
        r.h.end_index = static_cast<uint64_t>(num(h, "end_index"));
        r.h.sample_rate = num(h, "sample_rate");
        r.h.dx = num(h, "dx");
        std::vector<float> vals;
        uint32_t rows = 0, cols = 0;
        size_t j, jm;
        yyjson_val* row;
        yyjson_arr_foreach(get(e, "values"), j, jm, row) {
            size_t q, qm;
            yyjson_val* v;
            cols = 0;
            yyjson_arr_foreach(row, q, qm, v) {
                vals.push_back(static_cast<float>(yyjson_get_num(v)));
                ++cols;
            }
            ++rows;
        }
        r.h.channels = rows;
        r.h.points = cols;
        r.values.resize(vals.size() * sizeof(float));
        std::memcpy(r.values.data(), vals.data(), r.values.size());
        const std::string text = meters_decode(r);
        yyjson_doc* d = yyjson_read(text.data(), text.size(), 0);
        check_json("decode of " + std::to_string(rows) + " channels x " + std::to_string(cols) + " columns",
                   d ? yyjson_doc_get_root(d) : nullptr, get(e, "decoded"), 1e-12);
        if (d) yyjson_doc_free(d);
    }
}

// ---- 2. the gateway's messages through a stand-in for the engine -----------------------------------------------------------

struct Sent {
    uint32_t code, target;
    std::vector<double> args;
    std::vector<int64_t> iargs;
};

static std::mutex g_sent_mu;
static std::vector<Sent> g_sent;
static std::map<uint32_t, std::pair<int, std::string>> g_refuse;
static bool g_wanted = false;

static bool wanted() { return g_wanted; }

static void stand_in(uint32_t code, uint32_t target, const std::vector<double>& args, const std::vector<int64_t>& iargs,
                     const char* text, CmdResult* out) {
    (void)text;
    std::lock_guard<std::mutex> lock(g_sent_mu);
    g_sent.push_back({code, target, args, iargs});
    std::memset(out, 0, sizeof(*out));
    out->status = CS_DONE;
    auto it = g_refuse.find(code);
    if (it != g_refuse.end()) {
        out->result_code = it->second.first;
        std::snprintf(out->reply, sizeof(out->reply), "%s", it->second.second.c_str());
        return;
    }
    out->results[0] = code == CMD_FILTER_APPLY ? 7.0 : 4096.0;
    std::snprintf(out->reply, sizeof(out->reply), "ok");
}

static size_t sent_count() {
    std::lock_guard<std::mutex> lock(g_sent_mu);
    return g_sent.size();
}

// Let the tasks a step spawned (gw_spawn) run to their end: the lock released until no command came for 0.3 s.
static void wait_tasks() {
    gw_unlock();
    size_t n = sent_count();
    for (int k = 0; k < 100; ++k) {
        std::this_thread::sleep_for(std::chrono::milliseconds(300));
        const size_t m = sent_count();
        if (m == n) break;
        n = m;
    }
    gw_lock();
}

static std::string message_text(yyjson_val* step) {
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    size_t i, mx;
    yyjson_val *k, *v;
    yyjson_obj_foreach(step, i, mx, k, v) if (yyjson_get_str(k)[0] != '_') jset_val(d, o, yyjson_get_str(k), jcopy_imm(d, v));
    std::string t = json_text(d, o);
    yyjson_mut_doc_free(d);
    return t;
}

static std::string codes_of(const std::vector<Sent>& s) {
    std::string t;
    for (const Sent& x : s) t += (t.empty() ? "" : " ") + std::to_string(x.code);
    return t;
}

static void message_checks(yyjson_val* ref) {
    std::printf("-- 2. The gateway's meters messages through a stand-in for the engine (tolerances: codes, targets, "
                "iargs and texts exact; args 1e-15 relative; state numbers 1e-15 relative)\n");
    gw_set_command_hook(stand_in);
    meters_set_wanted_hook(wanted);
    meters_set_bank_follow(false);
    G->engine = std::shared_ptr<EngineLink>(new EngineLink(), [](EngineLink*) {});  // asked only whether there is one
    StreamMap* sm = new StreamMap();
    sm->rate = 48000;
    sm->channels = 2;
    G->stream = sm;
    G->stream_key = "scm-str-1";
    G->stream_key_gen = 1;
    static ResultsMap rm;
    ResultsSlot s1 = {};
    s1.name = "meters";
    ResultsSlot s2 = {};
    s2.name = "filter";
    rm.slots.push_back(s1);
    rm.slots.push_back(s2);
    G->results = &rm;
    G->results_name = "scm-res-1";
    gw_lock();
    size_t i, mx;
    yyjson_val* e;
    yyjson_arr_foreach(get(ref, "steps"), i, mx, e) {
        yyjson_val* step = get(e, "step");
        g_refuse.clear();
        yyjson_val* rf = get(step, "_refuse");
        if (rf != nullptr) {
            size_t j, jm;
            yyjson_val *k, *v;
            yyjson_obj_foreach(rf, j, jm, k, v) g_refuse[static_cast<uint32_t>(std::atoi(yyjson_get_str(k)))] =
                {static_cast<int>(yyjson_get_num(yyjson_arr_get(v, 0))), str(yyjson_arr_get(v, 1))};
        }
        if (get(step, "_wanted") != nullptr) g_wanted = yyjson_get_bool(get(step, "_wanted"));
        const size_t n0 = sent_count();
        const std::string call = str(get(step, "call"));
        std::string name = "step " + std::to_string(i) + " ";
        if (!call.empty()) {
            name += "(" + call + (g_wanted ? ", a page shows the meters)" : ", no page shows the meters)");
            if (call == "check") {  // the main loop's quarter-second check
                meters_check();
                wait_tasks();
            } else if (call == "new_stream") {
                G->stream_key = "scm-str-2";
                meters_check();
                wait_tasks();
            } else if (call == "engine_setup") {
                meters_engine_setup();
                filter_engine_setup();
            } else if (call == "shutdown") {
                meters_shutdown();
            }
        } else {
            const std::string text = message_text(step);
            name += text;
            Msg m;
            msg_parse(text.data(), text.size(), &m);
            gw_handle(mstr(&m, "type", "").c_str(), &m);
            msg_free(&m);
        }
        std::vector<Sent> mine;
        {
            std::lock_guard<std::mutex> lock(g_sent_mu);
            mine.assign(g_sent.begin() + static_cast<std::ptrdiff_t>(n0), g_sent.end());
        }
        // code 100, how the peaks are read (plan Section 155.11), is newer than the Python reference: part 4 checks it
        mine.erase(std::remove_if(mine.begin(), mine.end(), [](const Sent& x) { return x.code == CMD_METERS_PEAKS; }),
                   mine.end());
        // the Python reference ran the whole of _engine_setup and shutdown: the meters' and filter's commands are ours
        std::vector<yyjson_val*> refc;
        size_t j, jm;
        yyjson_val* c;
        yyjson_arr_foreach(get(e, "commands"), j, jm, c) {
            const int code = static_cast<int>(yyjson_get_num(yyjson_arr_get(c, 0)));
            if (call.empty() || (code >= 80 && code <= 82) || (code >= 90 && code <= 92)) refc.push_back(c);
        }
        std::string rcodes;
        for (yyjson_val* x : refc) rcodes += (rcodes.empty() ? "" : " ") + std::to_string(static_cast<int>(yyjson_get_num(yyjson_arr_get(x, 0))));
        check_text(name + ": command codes in order", codes_of(mine), rcodes);
        if (mine.size() == refc.size()) {
            int bad = 0;
            for (size_t k = 0; k < refc.size(); ++k) {
                yyjson_val* ra = yyjson_arr_get(refc[k], 2);
                yyjson_val* ri = yyjson_arr_get(refc[k], 3);
                if (mine[k].target != static_cast<uint32_t>(yyjson_get_num(yyjson_arr_get(refc[k], 1)))) ++bad;
                if (mine[k].args.size() != yyjson_arr_size(ra) || mine[k].iargs.size() != yyjson_arr_size(ri)) {
                    ++bad;
                    continue;
                }
                for (size_t q = 0; q < mine[k].args.size(); ++q) {
                    const double y = yyjson_get_num(yyjson_arr_get(ra, q));
                    if (std::fabs(mine[k].args[q] - y) > 1e-15 * std::fabs(y)) ++bad;
                }
                for (size_t q = 0; q < mine[k].iargs.size(); ++q)
                    if (static_cast<double>(mine[k].iargs[q]) != yyjson_get_num(yyjson_arr_get(ri, q))) ++bad;
            }
            check(name + ": targets, args and iargs that differ", bad, 0, 0);
        }
        const std::string st = gw_state_message();
        yyjson_doc* d = yyjson_read(st.data(), st.size(), 0);
        yyjson_val* root = d ? yyjson_doc_get_root(d) : nullptr;
        yyjson_mut_doc* md = yyjson_mut_doc_new(nullptr);
        yyjson_mut_val* mo = yyjson_mut_obj(md);
        for (const char* k : {"meters_message", "meters_interval", "meters_harmonics"})
            jset_val(md, mo, k, jcopy_imm(md, yyjson_obj_get(root, k)));
        const std::string mt = json_text(md, mo);
        yyjson_mut_doc_free(md);
        yyjson_doc* md2 = yyjson_read(mt.data(), mt.size(), 0);
        check_json(name + ": state fields meters_message, meters_interval, meters_harmonics", yyjson_doc_get_root(md2),
                   get(e, "state"), 1e-15);
        yyjson_doc_free(md2);
        if (d) yyjson_doc_free(d);
        check_text(name + ": no request error", "", get(e, "request_error") && !yyjson_is_null(get(e, "request_error"))
                                                      ? str(get(e, "request_error")) : "");
    }
    gw_unlock();
    gw_set_command_hook(nullptr);
    meters_set_wanted_hook(nullptr);
    meters_set_bank_follow(true);
}

// ---- 3. the meter bank on only while a page shows the meters ----------------------------------------------------------------

// The meters slot of a results mapping as engine/src/results_layout.h lays it out: the slot's control (64 bytes), then
// two buffers of a 256-byte header and two channels of 48 float32 values each.
constexpr uint64_t kSlotBuffer = 640;  // 256 + 2 * 48 * 4, a multiple of 64
alignas(64) static unsigned char g_slot[64 + 2 * kSlotBuffer];

// One interval published into the slot as the engine's results_begin and results_publish do, ending at `end_index`;
// both channels with the flags, the peak and the peaks' method given (column 0, 4 and 36).
static void publish_interval(uint64_t end_index, float flags = 1.0f, float peak = 0.0f, float method = 0.0f) {
    ResultSlotControl* c = reinterpret_cast<ResultSlotControl*>(g_slot);
    const uint64_t m = c->published.load(std::memory_order_relaxed);
    ResultBuffer* b = reinterpret_cast<ResultBuffer*>(g_slot + 64 + (m % 2) * kSlotBuffer);
    b->seq.store(2 * m + 1, std::memory_order_relaxed);
    b->number = m + 1;
    b->kind = RES_METERS;
    b->channels = 2;
    b->points = 48;
    b->flags = 0;
    b->first_index = end_index - 4800;
    b->end_index = end_index;
    b->sample_rate = 48000.0;
    b->dx = 0.1;
    float* v = reinterpret_cast<float*>(reinterpret_cast<unsigned char*>(b) + kResultBufferHeaderBytes);
    for (int k = 0; k < 96; ++k) v[k] = 0.0f;
    v[MC_FLAGS] = v[48 + MC_FLAGS] = flags;  // 1: valid
    v[MC_PEAK] = v[48 + MC_PEAK] = peak;
    v[MC_PEAK_METHOD] = v[48 + MC_PEAK_METHOD] = method;
    b->seq.store(2 * m + 2, std::memory_order_release);
    c->published.store(m + 1, std::memory_order_release);
}

static std::vector<std::string> g_pages;  // the meters messages the gateway sent to the pages
static void to_pages(const std::string& text) { g_pages.push_back(text); }

// The commands since n0 as "code(args;iargs)" with the arguments as numbers, for a comparison as text.
static std::string commands_since(size_t n0) {
    std::lock_guard<std::mutex> lock(g_sent_mu);
    std::string t;
    for (size_t k = n0; k < g_sent.size(); ++k) {
        const Sent& s = g_sent[k];
        t += (t.empty() ? "" : " ") + std::to_string(s.code) + "(";
        for (size_t q = 0; q < s.args.size(); ++q) {
            char b[32];
            std::snprintf(b, sizeof(b), "%s%g", q ? "," : "", s.args[q]);
            t += b;
        }
        t += ";";
        for (size_t q = 0; q < s.iargs.size(); ++q) t += (q ? "," : "") + std::to_string(s.iargs[q]);
        t += ")";
    }
    return t;
}

// The state's meters fields as numbers: meters_interval, and meters_harmonics' on, tone and active.
struct MetersState {
    double interval;
    bool on, active;
    double tone;
    std::string window;
};

static MetersState state_now() {
    const std::string st = gw_state_message();
    yyjson_doc* d = yyjson_read(st.data(), st.size(), 0);
    yyjson_val* root = d ? yyjson_doc_get_root(d) : nullptr;
    yyjson_val* h = root ? get(root, "meters_harmonics") : nullptr;
    MetersState s = {root ? num(root, "meters_interval") : NAN, h && yyjson_get_bool(get(h, "on")),
                     h && yyjson_get_bool(get(h, "active")), h ? num(h, "tone") : NAN, h ? str(get(h, "window")) : ""};
    if (d) yyjson_doc_free(d);
    return s;
}

// The end_index of the newest meters message sent to the pages, -1 without one.
static double newest_end() {
    if (g_pages.empty()) return -1;
    yyjson_doc* d = yyjson_read(g_pages.back().data(), g_pages.back().size(), 0);
    const double e = d ? num(yyjson_doc_get_root(d), "end_index") : -2;
    if (d) yyjson_doc_free(d);
    return e;
}

// A page's message as the gateway's handler takes it.
static void page_says(const char* text) {
    Msg m;
    msg_parse(text, std::strlen(text), &m);
    gw_handle(mstr(&m, "type", "").c_str(), &m);
    msg_free(&m);
}

// The main loop's quarter-second check, its task run to its end.
static void quarter_check() {
    meters_check();
    wait_tasks();
}

static void bank_checks() {
    std::printf("-- 3. The meter bank on only while a page shows the meters (Section 19.3), through a stand-in for the "
                "engine and a meters slot of the check's own (tolerances: commands and texts exact, numbers 0)\n");
    gw_set_command_hook(stand_in);
    meters_set_wanted_hook(wanted);
    meters_set_send_hook(to_pages);
    meters_set_bank_follow(true);
    static ResultsMap rm;
    ResultsSlot s = {};
    s.name = "meters";
    s.index = 5;
    s.kind = RES_METERS;
    s.offset = 0;
    s.buffer_bytes = kSlotBuffer;
    s.max_channels = 2;
    s.max_points = 48;
    rm.slots.push_back(s);
    rm.m.base = g_slot;
    rm.m.bytes = sizeof(g_slot);
    G->results = &rm;
    G->results_name = "scm-res-3";
    gw_lock();
    g_refuse.clear();
    g_wanted = false;
    size_t n0 = sent_count();
    page_says("{\"type\": \"meters\", \"interval_s\": 0.25}");
    check_text("no page shows the meters, a page sets the interval 0.25 s: commands", commands_since(n0), "80(0;)");
    check("the same: state meters_interval, the page's (s)", state_now().interval, 0.25, 0);

    n0 = sent_count();
    G->results_name = "scm-res-4";  // the input opened again: a new results mapping
    meters_engine_setup();
    check_text("a new results mapping, no page shows the meters: commands", commands_since(n0), "80(0;)");
    n0 = sent_count();
    quarter_check();
    check_text("the next check: commands (the peaks' method for the new mapping, code 100; the bank stays off as asked)",
               commands_since(n0), "100(;2)");

    publish_interval(4800);  // an interval the slot held from before the bank went off
    page_says("{\"type\": \"meters\", \"harmonics\": {\"on\": true, \"tone\": 2, \"window\": \"hann\"}}");
    n0 = sent_count();
    g_wanted = true;
    quarter_check();
    check_text("a page shows the meters: commands (the bank at the page's interval, then the harmonics)",
               commands_since(n0), "80(0.25;) 82(;1,2,1)");
    MetersState st = state_now();
    check("the same: state meters_interval (s)", st.interval, 0.25, 0);
    check("the same: state meters_harmonics.active", st.active ? 1 : 0, 1, 0);
    g_pages.clear();
    meters_tick(0.0);
    check("the same: meters messages to the pages from the interval held before (count)",
          static_cast<double>(g_pages.size()), 0, 0);
    publish_interval(9600);
    meters_tick(0.0);
    meters_tick(0.0);
    check("an interval published after the bank came on: messages to the pages (count)",
          static_cast<double>(g_pages.size()), 1, 0);
    check("its end_index", newest_end(), 9600, 0);

    n0 = sent_count();
    g_wanted = false;
    quarter_check();
    check_text("no page shows the meters any more: commands (the bank off, then the harmonics off)",
               commands_since(n0), "80(0;) 82(;0,2,1)");
    st = state_now();
    check("the same: state meters_interval kept (s)", st.interval, 0.25, 0);
    check("the same: state meters_harmonics.on kept", st.on ? 1 : 0, 1, 0);
    check("the same: state meters_harmonics.tone kept", st.tone, 2, 0);
    check_text("the same: state meters_harmonics.window kept", st.window, "hann");
    check("the same: state meters_harmonics.active", st.active ? 1 : 0, 0, 0);
    publish_interval(14400);  // published by the engine just before it took the bank off
    g_pages.clear();
    meters_tick(0.0);
    n0 = sent_count();
    g_wanted = true;
    quarter_check();
    check_text("a page shows the meters again: commands", commands_since(n0), "80(0.25;) 82(;1,2,1)");
    meters_tick(0.0);
    check("the same: messages to the pages from the interval held before (count)", static_cast<double>(g_pages.size()),
          0, 0);
    publish_interval(19200);
    meters_tick(0.0);
    check("the first interval after the bank came on again: its end_index", newest_end(), 19200, 0);

    n0 = sent_count();
    page_says("{\"type\": \"meters\", \"interval_s\": 0.5}");
    quarter_check();
    check_text("a page sets the interval 0.5 s while one shows the meters: commands (once)", commands_since(n0),
               "80(0.5;)");
    check("the same: state meters_interval (s)", state_now().interval, 0.5, 0);

    g_wanted = false;
    quarter_check();
    n0 = sent_count();
    g_refuse[CMD_METERS_SET] = {1, "no meters"};
    g_wanted = true;
    quarter_check();
    check_text("the engine refuses the bank on: commands (no code 82 after it)", commands_since(n0), "80(0.5;)");
    n0 = sent_count();
    quarter_check();
    check_text("the next check: commands (a refusal not repeated)", commands_since(n0), "");
    check("the same: state meters_harmonics.active", state_now().active ? 1 : 0, 0, 0);
    g_refuse.clear();

    n0 = sent_count();
    G->results_name = "scm-res-5";  // a new engine or input, a page showing the meters
    meters_engine_setup();
    quarter_check();
    check_text("a new results mapping while a page shows the meters: commands (the bank, the peaks' method, the harmonics)",
               commands_since(n0), "80(0.5;) 100(;2) 82(;1,2,1)");

    // Saving the trend's log keeps the meters running without a page (framework_plan.md, Section 56.4).
    MetersLog* lg = meters_log();
    lg->enabled = true;
    mlog_set_recording(lg, true);
    MlogTrace tr;
    tr.key = "rms|0|dBFS";
    tr.reading = "rms";
    tr.ch = 0;
    tr.unit = "dBFS";
    tr.title = "Channel 1: rms";
    mlog_set_page_traces(lg, 7, {tr});
    mlog_page_closed(lg, 7);  // the last page with trend traces closes while saving
    n0 = sent_count();
    g_wanted = false;
    quarter_check();
    check_text("saving, the last Meters page closed: commands (none: the bank stays on)", commands_since(n0), "");
    check("the same: the bank running (1 = yes)", meters_bank_running() ? 1 : 0, 1, 0);
    g_pages.clear();
    publish_interval(24000);
    meters_tick(0.0);
    meters_tick(0.0);
    check("the same: its new interval read for the log (messages built, count)", static_cast<double>(g_pages.size()), 1,
          0);
    n0 = sent_count();
    mlog_set_recording(lg, false);
    quarter_check();
    check_text("saving stopped with no page: commands (the bank off, then the harmonics off)", commands_since(n0),
               "80(0;) 82(;0,2,1)");
    check("the same: the held traces dropped (traces logged now)", static_cast<double>(mlog_traces_now(lg)), 0, 0);
    lg->enabled = false;
    gw_unlock();
    G->results = nullptr;
    gw_set_command_hook(nullptr);
    meters_set_wanted_hook(nullptr);
    meters_set_send_hook(nullptr);
}

// ---- 4. how the meters read their peaks (code 100) ------------------------------------------------------------------------

// A text field of the state message, "" when absent.
static std::string state_text(const char* key) {
    const std::string st = gw_state_message();
    yyjson_doc* d = yyjson_read(st.data(), st.size(), 0);
    const std::string v = d ? str(get(yyjson_doc_get_root(d), key)) : "";
    if (d) yyjson_doc_free(d);
    return v;
}

// The decoded message of a two-channel result of 48 columns whose flags (column 0) and method (column 36) are given:
// its "peaks" and each channel's "over" as "peaks over1 over2".
static std::string decoded(float flags1, float flags2, float method) {
    Result r{};
    r.h.first_index = 0;
    r.h.end_index = 4800;
    r.h.sample_rate = 48000.0;
    r.h.dx = 0.1;
    r.h.channels = 2;
    r.h.points = 48;
    std::vector<float> v(96, 0.0f);
    v[MC_FLAGS] = flags1;
    v[48 + MC_FLAGS] = flags2;
    v[MC_PEAK_METHOD] = v[48 + MC_PEAK_METHOD] = method;
    r.values.resize(v.size() * sizeof(float));
    std::memcpy(r.values.data(), v.data(), r.values.size());
    const std::string text = meters_decode(r);
    yyjson_doc* d = yyjson_read(text.data(), text.size(), 0);
    yyjson_val* root = d ? yyjson_doc_get_root(d) : nullptr;
    yyjson_val* chs = root ? get(root, "channels") : nullptr;
    std::string out = root ? str(get(root, "peaks")) : "none";
    for (size_t k = 0; k < 2; ++k) {
        yyjson_val* o = chs ? get(yyjson_arr_get(chs, k), "over") : nullptr;
        out += o == nullptr ? " none" : yyjson_get_bool(o) ? " true" : " false";
    }
    if (d) yyjson_doc_free(d);
    return out;
}

static void peaks_checks() {
    std::printf("-- 4. How the meters read their peaks (code 100; interfaces.md, Section 19.3; plan Section 155.11), "
                "through the stand-in for the engine and a meters slot of the check's own (tolerances: commands and "
                "texts exact)\n");
    gw_set_command_hook(stand_in);
    meters_set_wanted_hook(wanted);
    meters_set_bank_follow(true);
    static ResultsMap rm, none;  // a mapping with the meters slot, and one without (an engine without meters)
    ResultsSlot s = {};
    s.name = "meters";
    s.index = 5;
    s.kind = RES_METERS;
    s.offset = 0;
    s.buffer_bytes = kSlotBuffer;
    s.max_channels = 2;
    s.max_points = 48;
    rm.slots.push_back(s);
    rm.m.base = g_slot;
    rm.m.bytes = sizeof(g_slot);
    G->results = &rm;
    G->results_name = "scm-res-6";
    gw_lock();
    g_refuse.clear();
    g_wanted = false;
    check_text("the setting at the start: four points a frame and a parabola (state meters_peaks)",
               state_text("meters_peaks"), "oversample");
    size_t n0 = sent_count();
    quarter_check();
    check_text("a new results mapping with meters, no page shows them: commands (the bank off, the method sent)",
               commands_since(n0), "80(0;) 100(;2)");
    n0 = sent_count();
    quarter_check();
    check_text("the next check: commands (none: once a mapping)", commands_since(n0), "");
    n0 = sent_count();
    page_says("{\"type\": \"meters\", \"peaks\": \"parabola\"}");
    check_text("a page chooses the parabola: commands (at once)", commands_since(n0), "100(;1)");
    check_text("the same: state meters_peaks", state_text("meters_peaks"), "parabola");
    n0 = sent_count();
    page_says("{\"type\": \"meters\", \"peaks\": \"fast\"}");
    quarter_check();
    check_text("a page sends an unknown method: commands (none)", commands_since(n0), "");
    check_text("the same: state meters_peaks as it was", state_text("meters_peaks"), "parabola");
    n0 = sent_count();
    page_says("{\"type\": \"meters\", \"peaks\": \"samples\"}");
    check_text("a page chooses the samples: commands", commands_since(n0), "100(;0)");
    n0 = sent_count();
    g_wanted = true;
    quarter_check();
    check_text("a page shows the meters: commands (the bank and the harmonics; the method kept by the engine)",
               commands_since(n0), "80(0.5;) 82(;1,2,1)");
    g_wanted = false;
    quarter_check();
    n0 = sent_count();
    g_refuse[CMD_METERS_PEAKS] = {3, "method: 0 samples, 1 parabola, 2 4x"};
    page_says("{\"type\": \"meters\", \"peaks\": \"oversample\"}");
    check_text("the engine refuses a method: commands", commands_since(n0), "100(;2)");
    check_text("the same: state meters_peaks_message", state_text("meters_peaks_message"),
               "peaks refused: method: 0 samples, 1 parabola, 2 4x");
    n0 = sent_count();
    quarter_check();
    check_text("the next check: commands (a refusal not repeated)", commands_since(n0), "");
    g_refuse.clear();
    n0 = sent_count();
    G->results_name = "scm-res-7";  // a new engine or input
    quarter_check();
    check_text("a new results mapping: commands (the bank off for it, the method sent again)", commands_since(n0),
               "80(0;) 100(;2)");
    check_text("the same: state meters_peaks_message cleared", state_text("meters_peaks_message"), "");
    n0 = sent_count();
    G->results = &none;
    G->results_name = "scm-res-8";
    quarter_check();
    page_says("{\"type\": \"meters\", \"peaks\": \"parabola\"}");
    check_text("an engine without meters, and a choice made meanwhile: commands (none)", commands_since(n0), "");
    n0 = sent_count();
    G->results = &rm;
    G->results_name = "scm-res-9";
    quarter_check();
    check_text("then an engine with meters: commands (the choice made meanwhile)", commands_since(n0),
               "80(0;) 100(;1)");
    page_says("{\"type\": \"meters\", \"peaks\": \"oversample\"}");

    // the meters' CSV and a snapshot's table (files.cpp, trace_meters): the newest interval, with the bank on so that it
    // counts as current, read by the method of its column 36
    g_wanted = true;
    quarter_check();
    const auto table = [](float flags, float method) {
        static uint64_t end = 100000;
        publish_interval(end += 4800, flags, 1.2f, method);
        const auto traces = files_traces({"meters"});
        if (traces.empty()) return std::string("no meters trace");
        const Trace& tr = traces[0].second;
        std::string out;
        for (const auto& row : tr.rows)
            if (!row.empty() && (row[0].text.find("peak") != std::string::npos || row[0].text == "over"))
                out += (out.empty() ? "" : "; ") + row[0].text + " " + (row.size() > 1 ? std::to_string(row[1].num) : "");
        yyjson_mut_val* pk = tr.info ? yyjson_mut_obj_get(tr.info, "peaks") : nullptr;
        return out + "; info peaks " + (pk && yyjson_mut_is_str(pk) ? yyjson_mut_get_str(pk) : "absent");
    };
    check_text("the meters' table, four points a frame with an over (flags 9): the peak rows named true, an over row, the "
               "method in the info", table(9.0f, 2.0f),
               "true peak (FS) 1.200000; true peak to peak (FS) 0.000000; true peak hold since the reset (FS) 0.000000; "
               "over 1.000000; info peaks oversample");
    check_text("the same with the samples (flags 1): as before, no over row, no method in the info", table(1.0f, 0.0f),
               "peak (FS) 1.200000; peak to peak (FS) 0.000000; peak hold since the reset (FS) 0.000000; "
               "info peaks absent");
    g_wanted = false;
    quarter_check();
    gw_unlock();
    G->results = nullptr;
    gw_set_command_hook(nullptr);
    meters_set_wanted_hook(nullptr);

    // the message to the pages: "over" from flag 8, "peaks" from column 36
    check_text("decode: column 36 = 2, channel 1 valid with a true peak over full scale (flags 9), channel 2 valid "
               "with a sample at full scale (flags 5)", decoded(9.0f, 5.0f, 2.0f), "oversample true false");
    check_text("decode: column 36 = 1, no flag 8", decoded(1.0f, 1.0f, 1.0f), "parabola false false");
    check_text("decode: column 36 = 0", decoded(1.0f, 3.0f, 0.0f), "samples false false");
}

int main() {
    const std::string path = std::string(GATEWAY_SOURCE_DIR) + "/checks/data/filter_meters.json";
    yyjson_read_err err;
    yyjson_doc* d = yyjson_read_file(path.c_str(), 0, nullptr, &err);
    if (d == nullptr) {
        std::printf("FAIL  cannot read %s: %s\n1 failed\n", path.c_str(), err.msg);
        return 1;
    }
    decode_checks(get(yyjson_doc_get_root(d), "decode"));
    message_checks(get(yyjson_doc_get_root(d), "messages"));
    bank_checks();
    peaks_checks();
    std::printf("%d checks, %d failed\n", g_checks, g_failed);
    yyjson_doc_free(d);
    return g_failed ? 1 : 0;
}
