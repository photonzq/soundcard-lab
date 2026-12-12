// Checks of the meters' port (meters.cpp) against the Python code, from the reference values
// notes/framework/scripts_archive/gateway_port/reference_tools/filter_reference.py wrote into gateway/checks/data/filter_meters.json:
//   1. meters.decode on synthetic results of the meters slot: 48 columns with a harmonic reading, 48 without one,
//      and 32 columns (results layout 2, no harmonics), with levels of no signal and flags;
//   2. the gateway's meters messages through a stand-in for the engine (gw_set_command_hook): the interval, the
//      reset, the harmonic readings (code 82) as pages show the meters or not, a new input stream, the engine setup and
//      the shutdown; the commands, and the state fields meters_message, meters_interval, meters_harmonics.
// Each line: ok or FAIL, the name, the value, the reference, the error and the tolerance; at the end the count failed.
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
#include "meters.h"
#include "modules.h"

#ifndef GATEWAY_SOURCE_DIR
#define GATEWAY_SOURCE_DIR "."
#endif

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
    std::printf("%d checks, %d failed\n", g_checks, g_failed);
    yyjson_doc_free(d);
    return g_failed ? 1 : 0;
}
