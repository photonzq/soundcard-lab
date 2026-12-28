// The sweeper service (sweeper.h, modules.h): a port of SweepService in frontend/scm_client/sweeper.py
// (notes/framework/interfaces.md, Section 26.3).
#include "sweeper.h"

#include <algorithm>
#include <cctype>
#include <chrono>
#include <cmath>
#include <complex>
#include <condition_variable>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <limits>
#include <map>
#include <set>
#include <string>
#include <vector>

#include "auto_level_msg.h"
#include "defaults.h"
#include "gw.h"
#include "modules.h"
#include "processing.h"
#include "refine_msg.h"
#include "server.h"

namespace {

constexpr double kPi = 3.1415926535897932384626433832795;
constexpr int64_t kSourceKindMultitone = 9;  // layout.py, SOURCE_KINDS["multitone"]
const double kNaN = std::numeric_limits<double>::quiet_NaN();

struct SweepPlan {
    int64_t run = 0;
    std::vector<double> levels;
    std::vector<double> freqs;
    std::string order;
    int stimulus = STIM_TONE;
    std::string stimulus_name;
    uint32_t outputs = 0;
    int response = 0;
    int reference = -1;  // -1 for None
    std::string input;   // "raw" or "filtered"
    double settle_s = 0.3;
    double dwell_s = 0.5;
    std::string window;  // "periods" or "hann"
    int window_code = 0;
    int harmonics = kSweepMaxHarmonics;
    SweepStops stops = {kNaN, kNaN, kNaN, kNaN, kNaN};
    std::string stops_json = "{}";
    double thdn_target_pct = 1.0;
    double f_lo = 20.0;
    double f_hi = 20000.0;
    std::vector<SweepStep> steps;
    double sample_rate = 48000.0;
    int spectrum_harmonics = 9;
    std::string requested_json = "{}";
    // The delay shared with the FRA (framework_plan.md, Section 89.7): the engine's delay kept for the streams open
    // now, n_in - n_out in frames, which places each step's window and the tone's phase; NaN when the sweep runs
    // without one, as before.
    bool use_kept = false;
    double kept_offset = std::numeric_limits<double>::quiet_NaN();
    // The automatic refinement (framework_plan.md, Sections 108.9 and 108.10): off unless the start message's "refine"
    // turns it on; the quantity compared, "auto", "gain", "phase" or "thdn" (refine_msg.h).
    bool has_refine = false;  // the start message carried "refine", which the result's settings then repeat
    RefineSettings refine;
    std::string refine_quantity = "auto";
    // The automatic level (framework_plan.md, Section 143.7): off unless the start message's "auto_level" turns it on;
    // then a sweep of frequency at one level, each point measured until the rule of auto_level.h ends it.
    bool has_auto = false;  // the start message carried "auto_level", which the result's settings then repeat
    AutoLevelSettings auto_level;
};

struct SweepLive {
    SweepPlan plan;
    std::vector<SweepPoint> points;
    std::string phase;
    std::string message;
};

struct SavedStimulus {
    bool is_tone0 = true;
    SweepSavedTone tone = {};
    SweepSavedSource source = {};
};

// Service state (all protected by G->mu).
bool g_running = false;
std::string g_cancel_reason;
int64_t g_run = 0;
int g_run_page = 0;  // the page whose request started the running sweep (framework_plan.md, Section 50.9)
std::string g_slot;  // "" (null), "tone0", or "source0" .. "source5" (two tones)
std::string g_phase = "idle";
int64_t g_done = 0;
int64_t g_total = 0;
bool g_refining = false;  // the running sweep refines: its statuses count the points added (Section 108.10)
int64_t g_added = 0;      // the points the refinement added so far, beside the list's g_done of g_total
int g_twin_source = 0;    // the engine source of a sweep of two tones: the first free of 0 to 5, chosen at its start
std::string g_stimulus;   // the running sweep's stimulus ("tone", "ccif", ...); empty while none runs
int64_t g_outputs = 0;    // its output mask
bool g_has_step = false;  // a step is being measured, at the level and frequency below
double g_step_level = 0.0, g_step_freq = 0.0;
std::string g_status_json;
std::string g_result_json;
bool g_has_live = false;
SweepLive g_live;

std::mutex g_idle_mu;
std::condition_variable g_idle_cv;

// Hooks.
const char* (*g_fra_phase)() = nullptr;
void (*g_source_stopped)(int k) = nullptr;
SweepFilterResponse g_filter_resp = nullptr;
SweepCalibrationHooks g_cal = {};
SweepGeneratorHooks g_gen = {};
double (*g_clock_now)() = nullptr;
void (*g_clock_sleep)(double seconds) = nullptr;
void (*g_send_hook)(int target, int page, const std::string& text) = nullptr;
const SweepTestEnv* g_test_env = nullptr;

// ---- helpers -------------------------------------------------------------------------------------------------------

double db20(double x) { return std::isfinite(x) && x > 0.0 ? 20.0 * std::log10(x) : kNaN; }

double now_seconds() { return g_clock_now ? g_clock_now() : mono_seconds(); }

void sleep_seconds(double s) {
    if (g_clock_sleep) {
        gw_unlock();
        g_clock_sleep(s);
        gw_lock();
    } else {
        gw_sleep(s);
    }
}

void emit_view(const std::string& text) {
    if (g_send_hook) g_send_hook(1, 0, text);
    if (view_wanted(V_SWEEP)) send_view(V_SWEEP, text, false);
}

void emit_page(int page, const std::string& text) {
    if (g_send_hook) g_send_hook(2, page, text);
    if (page > 0) send_page(page, text, false);
}

std::string upper_ascii(const std::string& s) {
    std::string out = s;
    for (char& c : out) c = static_cast<char>(std::toupper(static_cast<unsigned char>(c)));
    return out;
}

std::string quote_repr(const std::string& s) { return "'" + s + "'"; }

bool engine_present() { return g_test_env ? g_test_env->engine_present : (G->engine != nullptr); }

bool stream_present() { return g_test_env ? g_test_env->stream_present : (G->stream != nullptr); }

double stream_rate() {
    if (g_test_env) return g_test_env->stream_rate;
    return G->stream ? static_cast<double>(G->stream->rate) : 0.0;
}

uint32_t stream_channels() {
    if (g_test_env) return g_test_env->stream_channels;
    return G->stream ? G->stream->channels : 0u;
}

std::string stream_name() {
    if (g_test_env) return g_test_env->stream_name;
    return G->stream ? G->stream->name : std::string();
}

bool harmonics_slot_available() {
    if (g_test_env) return g_test_env->has_harmonics_slot;
    return G->results != nullptr && results_slot(G->results, "harmonics") != nullptr;
}

bool output_slot_rate(double* out_rate) {
    if (g_test_env) {
        if (!g_test_env->has_output_rate) return false;
        *out_rate = g_test_env->output_rate;
        return true;
    }
    if (!G->have_state) return false;
    const int idx = gw_output_slot();
    if (idx < 0) return false;
    const StreamStatus* ss = gw_slot(idx);
    if (ss == nullptr) return false;
    *out_rate = static_cast<double>(ss->sample_rate);
    return true;
}

// Parse a JSON value as Python's float(v): accepts number, bool, or numeric string.
bool py_float(yyjson_val* v, double* out) {
    if (v == nullptr || yyjson_is_null(v)) return false;
    if (yyjson_is_num(v)) {
        *out = yyjson_get_num(v);
        return true;
    }
    if (yyjson_is_bool(v)) {
        *out = yyjson_get_bool(v) ? 1.0 : 0.0;
        return true;
    }
    if (yyjson_is_str(v)) {
        const char* s = yyjson_get_str(v);
        char* end = nullptr;
        const double x = std::strtod(s, &end);
        if (end == s) return false;
        while (*end == ' ' || *end == '\t' || *end == '\r' || *end == '\n') ++end;
        if (*end != '\0') return false;
        *out = x;
        return true;
    }
    return false;
}

// Parse a JSON value as Python's int(v): accepts integer, finite float (truncated toward 0), bool, or integer string.
bool py_int(yyjson_val* v, int64_t* out) {
    if (v == nullptr || yyjson_is_null(v)) return false;
    if (yyjson_is_sint(v)) {
        *out = yyjson_get_sint(v);
        return true;
    }
    if (yyjson_is_uint(v)) {
        *out = static_cast<int64_t>(yyjson_get_uint(v));
        return true;
    }
    if (yyjson_is_real(v)) {
        const double x = yyjson_get_real(v);
        if (!std::isfinite(x)) return false;
        *out = static_cast<int64_t>(x);
        return true;
    }
    if (yyjson_is_bool(v)) {
        *out = yyjson_get_bool(v) ? 1 : 0;
        return true;
    }
    if (yyjson_is_str(v)) {
        const char* s = yyjson_get_str(v);
        char* end = nullptr;
        const long long x = std::strtoll(s, &end, 10);
        if (end == s) return false;
        while (*end == ' ' || *end == '\t' || *end == '\r' || *end == '\n') ++end;
        if (*end != '\0') return false;
        *out = static_cast<int64_t>(x);
        return true;
    }
    return false;
}

bool parse_opt_num(yyjson_val* obj, const char* key, bool* has_val, double* out, std::string* err) {
    *has_val = false;
    *out = kNaN;
    if (obj == nullptr || !yyjson_is_obj(obj)) return true;
    yyjson_val* v = yyjson_obj_get(obj, key);
    if (v == nullptr || yyjson_is_null(v)) return true;
    *has_val = true;
    if (!py_float(v, out)) {
        *err = std::string("could not convert ") + key + " to float";
        return false;
    }
    return true;
}

bool parse_limit(yyjson_val* stops, const char* key, double* out, std::string* err) {
    *out = kNaN;
    if (stops == nullptr || !yyjson_is_obj(stops)) return true;
    yyjson_val* v = yyjson_obj_get(stops, key);
    if (v == nullptr || yyjson_is_null(v)) return true;
    double x = kNaN;
    if (!py_float(v, &x) || !std::isfinite(x)) {
        *err = std::string("stop rule ") + key + " is not a number";
        return false;
    }
    *out = x;
    return true;
}

bool parse_plan(const Msg* m, SweepPlan* plan, std::string* err) {
    const double fs = stream_rate();
    const uint32_t nch = stream_channels();

    yyjson_val* lv = mget(m, "levels");
    yyjson_val* fq = mget(m, "freqs");
    if (lv != nullptr && !yyjson_is_null(lv) && !yyjson_is_obj(lv)) {
        *err = "levels must be an object";
        return false;
    }
    if (fq != nullptr && !yyjson_is_null(fq) && !yyjson_is_obj(fq)) {
        *err = "freqs must be an object";
        return false;
    }

    bool h0 = false, h1 = false, h2 = false;
    double l_start = kNaN, l_stop = kNaN, l_step = kNaN;
    if (!parse_opt_num(lv, "start_dbfs", &h0, &l_start, err) ||
        !parse_opt_num(lv, "stop_dbfs", &h1, &l_stop, err) ||
        !parse_opt_num(lv, "step_db", &h2, &l_step, err)) {
        return false;
    }
    if (!sweep_level_list(l_start, l_stop, l_step, &plan->levels, err)) return false;

    bool fh0 = false, fh1 = false, fh2 = false;
    double f_start = kNaN, f_stop = kNaN, f_ppd = kNaN;
    if (!parse_opt_num(fq, "start_hz", &fh0, &f_start, err) ||
        !parse_opt_num(fq, "stop_hz", &fh1, &f_stop, err) ||
        !parse_opt_num(fq, "per_decade", &fh2, &f_ppd, err)) {
        return false;
    }
    if (!sweep_freq_list(f_start, fh1, f_stop, f_ppd, &plan->freqs, err)) return false;

    std::string stim_s = "tone";
    if (yyjson_val* sv = mget(m, "stimulus")) {
        if (!yyjson_is_str(sv)) {
            *err = "unknown stimulus";
            return false;
        }
        stim_s = yyjson_get_str(sv);
    }
    const int stim_code = sweep_stimulus_code(stim_s);
    if (stim_code < 0) {
        *err = "unknown stimulus " + quote_repr(stim_s);
        return false;
    }
    plan->stimulus = stim_code;
    plan->stimulus_name = stim_s;

    std::string order_s = "levels_inner";
    if (yyjson_val* ov = mget(m, "order")) {
        if (!yyjson_is_str(ov)) {
            *err = "unknown order";
            return false;
        }
        order_s = yyjson_get_str(ov);
    }
    if (order_s != "levels_inner" && order_s != "freqs_inner") {
        *err = "unknown order " + quote_repr(order_s);
        return false;
    }
    plan->order = sweep_effective_order(plan->levels.size(), plan->freqs.size(), order_s);
    if (!sweep_step_list(plan->levels, plan->freqs, plan->order, &plan->steps, err)) return false;

    int64_t out_i = 0;
    if (yyjson_val* ov = mget(m, "outputs")) {
        if (!yyjson_is_null(ov) && !py_int(ov, &out_i)) {
            *err = "invalid outputs";
            return false;
        }
    }
    plan->outputs = static_cast<uint32_t>(static_cast<uint64_t>(out_i) & 0xFFFFFFFFull);
    if (plan->outputs == 0) {
        *err = "no output chosen";
        return false;
    }

    int64_t resp_i = 0;
    if (yyjson_val* rv = mget(m, "response")) {
        if (!py_int(rv, &resp_i)) {
            *err = "invalid response input";
            return false;
        }
    }
    int64_t ref_i = -1;
    if (yyjson_val* rfv = mget(m, "reference")) {
        if (!yyjson_is_null(rfv)) {
            if (!py_int(rfv, &ref_i)) {
                *err = "invalid reference input";
                return false;
            }
            if (ref_i < 0) ref_i = -1;
        }
    }
    if (resp_i < 0 || static_cast<uint64_t>(resp_i) >= nch) {
        *err = "the response input " + std::to_string(resp_i + 1) + " does not exist";
        return false;
    }
    if (ref_i >= 0 && static_cast<uint64_t>(ref_i) >= nch) {
        *err = "the reference input " + std::to_string(ref_i + 1) + " does not exist";
        return false;
    }
    if (ref_i >= 0 && ref_i == resp_i) {
        *err = "the reference input must differ from the response input";
        return false;
    }
    plan->response = static_cast<int>(resp_i);
    plan->reference = static_cast<int>(ref_i);

    std::string inp_s = "raw";
    if (yyjson_val* iv = mget(m, "input")) {
        if (!yyjson_is_str(iv)) {
            *err = "unknown input";
            return false;
        }
        inp_s = yyjson_get_str(iv);
    }
    if (inp_s != "raw" && inp_s != "filtered") {
        *err = "unknown input " + quote_repr(inp_s);
        return false;
    }
    plan->input = inp_s;

    double settle_ms = 300.0;
    if (yyjson_val* sv = mget(m, "settle_ms")) {
        if (!py_float(sv, &settle_ms)) {
            *err = "invalid settling time";
            return false;
        }
    }
    double dwell_ms = 500.0;
    if (yyjson_val* dv = mget(m, "dwell_ms")) {
        if (!py_float(dv, &dwell_ms)) {
            *err = "invalid dwell time";
            return false;
        }
    }
    plan->settle_s = settle_ms / 1000.0;
    plan->dwell_s = dwell_ms / 1000.0;
    if (!(0.0 <= plan->settle_s && plan->settle_s <= kSweepTimeMax)) {
        *err = "the settling time must be 0 ms or more";
        return false;
    }
    if (!(0.0 < plan->dwell_s && plan->dwell_s <= kSweepTimeMax)) {  // the input ring bounds it (run_sweep)
        *err = "the dwell must be above 0 ms";
        return false;
    }

    std::string win_s = "periods";
    if (yyjson_val* wv = mget(m, "window")) {
        if (!yyjson_is_str(wv)) {
            *err = "unknown window";
            return false;
        }
        win_s = yyjson_get_str(wv);
    }
    if (win_s == "periods") plan->window_code = 0;
    else if (win_s == "hann") plan->window_code = 1;
    else {
        *err = "unknown window " + quote_repr(win_s);
        return false;
    }
    plan->window = win_s;

    int64_t k_i = kSweepMaxHarmonics;
    if (yyjson_val* hv = mget(m, "harmonics")) {
        if (!yyjson_is_null(hv)) {
            if (!py_int(hv, &k_i)) {
                *err = "invalid harmonics";
                return false;
            }
            if (k_i == 0) k_i = kSweepMaxHarmonics;  // Python: int(m.get("harmonics") or MAX_HARMONICS)
        }
    }
    if (!(2 <= k_i && k_i <= kSweepMaxHarmonics)) {
        *err = "the harmonics counted must be 2 to 10";
        return false;
    }
    plan->harmonics = static_cast<int>(k_i);

    yyjson_val* stops_v = mget(m, "stops");
    if (stops_v != nullptr && !yyjson_is_null(stops_v) && !yyjson_is_obj(stops_v)) {
        *err = "stops must be an object";
        return false;
    }
    if (!parse_limit(stops_v, "thdn_db", &plan->stops.thdn_db, err) ||
        !parse_limit(stops_v, "compression_db", &plan->stops.compression_db, err) ||
        !parse_limit(stops_v, "max_vrms", &plan->stops.max_vrms, err) ||
        !parse_limit(stops_v, "max_w", &plan->stops.max_w, err) ||
        !parse_limit(stops_v, "load_ohm", &plan->stops.load_ohm, err)) {
        return false;
    }
    if (!std::isnan(plan->stops.compression_db) && !(plan->stops.compression_db > 0.0)) {
        *err = "the compression limit must be above 0 dB";
        return false;
    }
    {
        yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
        yyjson_mut_val* o = (stops_v && yyjson_is_obj(stops_v)) ? jcopy_imm(d, stops_v) : yyjson_mut_obj(d);
        plan->stops_json = json_text(d, o);
        yyjson_mut_doc_free(d);
    }

    plan->thdn_target_pct = 1.0;
    if (mhas(m, "thdn_target_pct")) {
        yyjson_val* tv = mget(m, "thdn_target_pct");
        if (tv == nullptr || yyjson_is_null(tv)) {
            plan->thdn_target_pct = kNaN;
        } else {
            double t = kNaN;
            if (!py_float(tv, &t) || !(std::isfinite(t) && t > 0.0)) {
                *err = "the THD+N target must be above 0 %";
                return false;
            }
            plan->thdn_target_pct = t;
        }
    }

    if (yyjson_val* rv = mget(m, "refine"); rv != nullptr && !yyjson_is_null(rv)) {
        if (!refine_settings_from_json(rv, &plan->refine, &plan->refine_quantity, err)) return false;
        plan->has_refine = true;
    }

    // The automatic level (Section 143.7): a sweep of frequency at one level, the level its start, whatever the levels
    // asked (the page shows Auto in both level fields); the response input or the reference input held.
    if (yyjson_val* av = mget(m, "auto_level"); av != nullptr && !yyjson_is_null(av)) {
        if (!auto_level_from_json(av, &plan->auto_level, err)) return false;
        plan->has_auto = true;
        if (plan->auto_level.on) {
            if (plan->auto_level.hold == AL_HOLD_DIFFERENCE) {
                *err = "the automatic level holds the response or the reference input here";
                return false;
            }
            if (plan->auto_level.hold == AL_HOLD_REFERENCE && plan->reference < 0) {
                *err = "the automatic level holds the reference input, and none is chosen";
                return false;
            }
            plan->levels.assign(1, plan->auto_level.start_dbfs);
            plan->order = sweep_effective_order(1, plan->freqs.size(), order_s);
            if (!sweep_step_list(plan->levels, plan->freqs, plan->order, &plan->steps, err)) return false;
        }
    }

    yyjson_mut_val* mc = store_obj(&G->store, "measure");
    plan->f_lo = jnum(mc, "f_lo", 20.0);
    plan->f_hi = std::min(jnum(mc, "f_hi", 20000.0), fs / 2.0);
    plan->spectrum_harmonics = static_cast<int>(jint(mc, "harmonics", 9));
    plan->sample_rate = fs;

    const double top = plan->stimulus == STIM_TONE ? plan->f_hi : 0.49 * fs;
    for (double f : plan->freqs) {
        double tones[2] = {f, f};
        int nt = 1;
        if (plan->stimulus != STIM_TONE) {
            double amp[2];
            sweep_twin_tones(plan->stimulus, f, 0.0, fs, tones, amp);
            nt = 2;
        }
        bool ok_band = true;
        for (int ti = 0; ti < nt; ++ti)
            if (!(plan->f_lo < tones[ti] && tones[ti] < top)) ok_band = false;
        if (!ok_band) {
            const std::string what =
                plan->stimulus == STIM_TONE
                    ? "The frequency"
                    : ("The " + upper_ascii(plan->stimulus_name) + " pair at " + sweep_fmt_g(f) + " Hz");
            *err = what + " must lie from " + sweep_fmt_g(plan->f_lo) + " to " + sweep_fmt_g(top) + " Hz";
            return false;
        }
        // no floor on the dwell's periods: each step dwells at least 16 periods of its lowest tone (step_dwell_frames)
    }

    // Snapshot the 14 requested fields so sweep_result.settings matches Python's dict(plan["requested"]), and the
    // refinement's settings when the message carried them (Section 108.10).
    {
        static const char* const kReqKeys[] = {
            "levels", "freqs", "order", "stimulus", "outputs", "response", "reference",
            "input", "settle_ms", "dwell_ms", "window", "harmonics", "stops", "thdn_target_pct",
        };
        yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
        yyjson_mut_val* o = yyjson_mut_obj(d);
        for (const char* k : kReqKeys) {
            yyjson_val* v = mget(m, k);
            if (v != nullptr) jset_val(d, o, k, jcopy_imm(d, v));
            else jset_null(d, o, k);
        }
        if (plan->has_refine) jset_val(d, o, "refine", jcopy_imm(d, mget(m, "refine")));
        if (plan->has_auto) jset_val(d, o, "auto_level", auto_level_json(d, plan->auto_level));
        plan->requested_json = json_text(d, o);
        yyjson_mut_doc_free(d);
    }
    return true;
}

std::string build_reply_json(const std::string& action, bool ok, const std::string& message, bool has_run,
                             int64_t run, int64_t total, const std::string& warning) {
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_str(d, o, "type", "sweep_reply");
    jset_str(d, o, "action", action);
    jset_bool(d, o, "ok", ok);
    jset_str(d, o, "message", message);
    if (has_run) {
        jset_int(d, o, "run", run);
        jset_int(d, o, "total", total);
    } else {
        jset_null(d, o, "run");
        jset_null(d, o, "total");
    }
    jset_str(d, o, "warning", warning);
    std::string out = json_text(d, o);
    yyjson_mut_doc_free(d);
    return out;
}

std::string build_result_json(const SweepLive& live) {
    const SweepPlan& plan = live.plan;
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);

    yyjson_mut_val* settings = yyjson_mut_obj(d);
    yyjson_doc* rdoc = yyjson_read(plan.requested_json.data(), plan.requested_json.size(), 0);
    if (rdoc != nullptr && yyjson_is_obj(yyjson_doc_get_root(rdoc))) {
        settings = jcopy_imm(d, yyjson_doc_get_root(rdoc));
    }
    if (rdoc != nullptr) yyjson_doc_free(rdoc);

    jset_str(d, settings, "order", plan.order);
    yyjson_mut_val* jlvs = yyjson_mut_arr(d);
    for (double v : plan.levels) yyjson_mut_arr_append(jlvs, yyjson_mut_real(d, v));
    jset_val(d, settings, "levels_dbfs", jlvs);
    yyjson_mut_val* jfqs = yyjson_mut_arr(d);
    for (double v : plan.freqs) yyjson_mut_arr_append(jfqs, yyjson_mut_real(d, v));
    jset_val(d, settings, "freqs_hz", jfqs);
    yyjson_mut_val* jband = yyjson_mut_arr(d);
    yyjson_mut_arr_append(jband, yyjson_mut_real(d, plan.f_lo));
    yyjson_mut_arr_append(jband, yyjson_mut_real(d, plan.f_hi));
    jset_val(d, settings, "band_hz", jband);
    jset_num(d, settings, "settle_ms", 1000.0 * plan.settle_s);
    jset_num(d, settings, "dwell_ms", 1000.0 * plan.dwell_s);
    jset_str(d, settings, "window", plan.window);
    jset_int(d, settings, "harmonics", plan.harmonics);
    jset_str(d, settings, "input", plan.input);
    jset_str(d, settings, "stimulus", plan.stimulus_name);
    jset_int(d, settings, "outputs", static_cast<int64_t>(plan.outputs));
    jset_int(d, settings, "response", plan.response);
    if (plan.reference >= 0) jset_int(d, settings, "reference", plan.reference);
    else jset_null(d, settings, "reference");

    yyjson_doc* sdoc = yyjson_read(plan.stops_json.data(), plan.stops_json.size(), 0);
    if (sdoc != nullptr && yyjson_is_obj(yyjson_doc_get_root(sdoc))) {
        jset_val(d, settings, "stops", jcopy_imm(d, yyjson_doc_get_root(sdoc)));
    } else {
        jset_val(d, settings, "stops", yyjson_mut_obj(d));
    }
    if (sdoc != nullptr) yyjson_doc_free(sdoc);
    jset_num_or_null(d, settings, "thdn_target_pct", plan.thdn_target_pct);

    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_str(d, o, "type", "sweep_result");
    jset_int(d, o, "run", plan.run);
    jset_val(d, o, "settings", settings);
    jset_num(d, o, "sample_rate", plan.sample_rate);
    jset_str(d, o, "phase", live.phase);
    jset_str(d, o, "message", live.message);
    jset_int(d, o, "total", static_cast<int64_t>(plan.steps.size()));
    if (plan.refine.on) {  // the points the refinement added, beside the list's total (Section 108.10)
        int64_t added = 0;
        for (const SweepPoint& p : live.points)
            if (p.index >= static_cast<int64_t>(plan.steps.size())) ++added;
        jset_int(d, o, "added", added);
    }

    yyjson_mut_val* jpts = yyjson_mut_arr(d);
    for (const SweepPoint& p : live.points) yyjson_mut_arr_append(jpts, sweep_point_json(d, p));
    jset_val(d, o, "points", jpts);

    // under the automatic level each point has its own drive (its level_dbfs): the readings name no level for the sweep
    const std::vector<double> outer_levels =
        plan.auto_level.on ? std::vector<double>(plan.levels.size(), kNaN) : plan.levels;
    const std::vector<SweepReadings> rds =
        sweep_all_readings(live.points, plan.order, outer_levels, plan.freqs, plan.thdn_target_pct);
    yyjson_mut_val* jrds = yyjson_mut_arr(d);
    for (const SweepReadings& r : rds) yyjson_mut_arr_append(jrds, sweep_readings_json(d, r));
    jset_val(d, o, "readings", jrds);

    std::string out = json_text(d, o);
    yyjson_mut_doc_free(d);
    return out;
}

void say(const std::string& phase, const std::string& message, const SweepPoint* point) {
    g_phase = phase;
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_str(d, o, "type", "sweep_status");
    jset_int(d, o, "run", g_run);
    jset_str(d, o, "phase", phase);
    jset_int(d, o, "done", g_done);
    jset_int(d, o, "total", g_total);
    if (g_refining) jset_int(d, o, "added", g_added);
    jset_str(d, o, "message", message);
    g_status_json = json_text(d, o);
    if (point != nullptr) {
        jset_val(d, o, "point", sweep_point_json(d, *point));
        std::string full = json_text(d, o);
        yyjson_mut_doc_free(d);
        emit_view(full);
    } else {
        yyjson_mut_doc_free(d);
        emit_view(g_status_json);
    }
}

// ---- stimulus save / set / restore ---------------------------------------------------------------------------------

SavedStimulus save_stimulus(bool is_tone0) {
    SavedStimulus s;
    s.is_tone0 = is_tone0;
    if (is_tone0) {
        if (g_gen.save_tone0) {
            g_gen.save_tone0(&s.tone);
        } else {
            yyjson_mut_val* t = jget(G->store.root, "tone");
            s.tone.on = t ? jbool(t, "on", false) : false;
            s.tone.freq_hz = t ? jnum(t, "freq_hz", 1000.0) : 1000.0;
            s.tone.dbfs = t ? jnum(t, "dbfs", -20.0) : -20.0;
            s.tone.channels = t ? jint(t, "channels", 3) : 3;  // outputs 1 and 2 where the record names none
            s.tone.phase_deg = t ? jnum(t, "phase_deg", 0.0) : 0.0;
        }
    } else {
        if (g_gen.save_source) {
            g_gen.save_source(g_twin_source, &s.source);
        } else {
            s.source.on = false;
            s.source.burst_period = 0.0;
            s.source.burst_on = 0.0;
        }
    }
    return s;
}

void set_slot_message(bool is_tone0, const char* msg) {
    if (is_tone0) {
        if (g_gen.set_tone0_message) {
            g_gen.set_tone0_message(msg);
        } else if (yyjson_mut_val* t = jget(G->store.root, "tone")) {
            jset_str(G->store.doc, t, "message", msg);
        }
    } else {
        if (g_gen.set_source_message) g_gen.set_source_message(g_twin_source, msg);
    }
}

CmdResult set_stimulus(const SweepPlan& plan, double level_dbfs, double f_hz) {
    if (plan.stimulus == STIM_TONE) {
        return gw_cmd(CMD_TONE_SET, 0, {f_hz, std::pow(10.0, level_dbfs / 20.0), 0.0},
                      {static_cast<int64_t>(plan.outputs)});
    }
    double tf[2], ta[2];
    sweep_twin_tones(plan.stimulus, f_hz, level_dbfs, plan.sample_rate, tf, ta);
    char text[128];
    std::snprintf(text, sizeof(text), "%.10g %.8g %.10g %.8g", tf[0], ta[0], tf[1], ta[1]);
    const int64_t code = kSourceKindMultitone + 256 * kSweepTwinPhases;
    return gw_cmd(CMD_SOURCE_SET, static_cast<uint32_t>(g_twin_source),
                  {0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0},
                  {code, static_cast<int64_t>(plan.outputs), sweep_twin_period(plan.sample_rate), 2}, text);
}

CmdResult restore_stimulus(const SavedStimulus& saved) {
    if (saved.is_tone0) {
        if (saved.tone.on) {
            const double ph_rad = (std::isfinite(saved.tone.phase_deg) ? saved.tone.phase_deg : 0.0) * (kPi / 180.0);
            return gw_cmd(CMD_TONE_SET, 0,
                          {saved.tone.freq_hz, std::pow(10.0, saved.tone.dbfs / 20.0), ph_rad},
                          {saved.tone.channels});
        }
        return gw_cmd(CMD_TONE_OFF, 0);
    }
    if (g_gen.restore_source) g_gen.restore_source(g_twin_source, true);
    if (saved.source.on) {
        CmdResult r = gw_cmd_v(CMD_SOURCE_SET, static_cast<uint32_t>(g_twin_source), saved.source.cmd_args,
                               saved.source.cmd_iargs, saved.source.cmd_text.c_str(), 2.0);
        if (cmd_ok(&r) && saved.source.burst_period > 0.0) {
            gw_cmd(CMD_SOURCE_BURST, static_cast<uint32_t>(g_twin_source),
                   {saved.source.burst_period, saved.source.burst_on});
        }
        return r;
    }
    CmdResult r = gw_cmd(CMD_SOURCE_OFF, static_cast<uint32_t>(g_twin_source));
    if (cmd_ok(&r) && g_source_stopped) g_source_stopped(g_twin_source);
    return r;
}

// ---- measurement of one step ---------------------------------------------------------------------------------------

std::complex<double> correction_at(const SweepPlan& plan, int ch, double f_hz) {
    if (plan.input == "filtered") {
        double re = 1.0, im = 0.0;
        if (g_filter_resp && g_filter_resp(ch, f_hz, &re, &im)) {
            const std::complex<double> h(re, im);
            return std::abs(h) > 1e-12 ? (1.0 / h) : std::complex<double>(1.0, 0.0);
        }
        return {1.0, 0.0};
    }
    double re = 1.0, im = 0.0;
    if (g_cal.eq_response && g_cal.eq_response(ch, f_hz, &re, &im)) return {re, im};
    return {1.0, 0.0};
}

void corrected_harmonics(const SweepPlan& plan, int ch, const SweepHarmRow& row, double f_hz, double amps[10],
                         double* phase_rad) {
    std::complex<double> h0(1.0, 0.0);
    for (int k = 1; k <= kSweepMaxHarmonics; ++k) {
        const double fk = std::min(static_cast<double>(k) * f_hz, 0.4999 * plan.sample_rate);
        const std::complex<double> hk = correction_at(plan, ch, fk);
        if (k == 1) h0 = hk;
        amps[k - 1] = row.amps[k - 1] * std::abs(hk);
    }
    *phase_rad = row.phases[0] + std::arg(h0);
}

bool demodulate(const SweepPlan& plan, double f_hz, uint64_t first, uint64_t n, int k, int ref_tone, int window_code,
                std::vector<SweepHarmRow>* rows, std::string* why) {
    rows->clear();
    uint32_t mask = 1u << plan.response;
    if (plan.reference >= 0) mask |= 1u << plan.reference;
    // with the delay kept, the reference tone's phase is read by it rather than by Delta (code 97, bit 21)
    const int64_t i2 = sweep_harmonics_iarg(mask, window_code, plan.input == "filtered") |
                       (plan.use_kept && ref_tone >= 0 ? int64_t{1} << 21 : int64_t{0});

    for (int attempt = 0; attempt < 3; ++attempt) {
        CmdResult r = gw_cmd(CMD_HARMONICS_MEASURE, 0, {f_hz, static_cast<double>(k)},
                             {static_cast<int64_t>(first), static_cast<int64_t>(n), i2, static_cast<int64_t>(ref_tone)});
        if (!cmd_ok(&r)) {
            *why = gw_said(r);
            return false;
        }
        Result res = {};
        bool have = false;
        if (g_test_env) {
            have = g_test_env->read_harmonics && g_test_env->read_harmonics(0, &res);
        } else if (G->results != nullptr && results_slot(G->results, "harmonics") != nullptr) {
            have = results_read_slot(G->results, "harmonics", 0, &res);
        }
        const uint64_t req = static_cast<uint64_t>(r.results[0]);
        if (have && sweep_harmonics_rows(&res, req, rows)) {
            const bool brk = (res.h.flags & RESF_BREAK) != 0;
            for (SweepHarmRow& row : *rows) row.brk = brk;
            return true;
        }
    }
    *why = "the harmonics slot held another request's result";
    return false;
}

bool read_ring_range(StreamMap* raw, StreamMap* flt, bool want_filtered, uint64_t first, uint64_t end,
                     std::vector<float>* out) {
    if (g_test_env) {
        return g_test_env->copy_range && g_test_env->copy_range(want_filtered, first, end, out);
    }
    StreamMap* s = want_filtered ? flt : raw;
    return s != nullptr && stream_copy_range(s, first, end, out);
}

uint64_t ring_write_count(StreamMap* raw, StreamMap* flt, bool want_filtered) {
    if (g_test_env) return g_test_env->write_count ? g_test_env->write_count(want_filtered) : 0;
    StreamMap* s = want_filtered ? flt : raw;
    return s != nullptr ? s->v.ring.counts->write_count.load(std::memory_order_acquire) : 0;
}

// One step's window measured into *rec. shares (when not null): the share of the window's samples at full scale on the
// response input and on the reference input (0 without one), the automatic level's test of an overflow (auto_level.h,
// framework_plan.md, Section 143.7), by the capture device's sample format `in_format` (a SampleFormat): for a 16-bit
// input its two rail codes, +32767 / 32768 and -1, and |x| >= 0.99999 for the other formats (sample_at_full_scale,
// engine/src/sample.h). FMT_UNKNOWN takes the other formats' threshold.
bool measure_step(const SweepPlan& plan, SweepPoint* rec, StreamMap* raw, StreamMap* flt, uint64_t first, uint64_t end,
                  std::string* why, double* shares = nullptr, uint32_t in_format = FMT_UNKNOWN) {
    const double fs = plan.sample_rate;
    const int ch = plan.response;
    const int ref = plan.reference;
    const bool filtered = plan.input == "filtered";
    const uint64_t n = end - first;
    const double f = rec->freq_hz;
    const int k = plan.harmonics;

    if (plan.stimulus == STIM_TONE) {
        std::vector<SweepHarmRow> rows;
        std::string dwhy;
        if (!demodulate(plan, f, first, n, k, 0, plan.window_code, &rows, &dwhy) ||
            static_cast<size_t>(ch) >= rows.size() || (ref >= 0 && static_cast<size_t>(ref) >= rows.size())) {
            if (dwhy.empty()) dwhy = "missing channel in harmonics result";
            *why = "the harmonics at " + sweep_fmt_g(rec->level_dbfs) + " dBFS, " + sweep_fmt_g(f) + " Hz: " + dwhy;
            return false;
        }
        double amps[10], phase = kNaN;
        corrected_harmonics(plan, ch, rows[ch], f, amps, &phase);
        sweep_fill_harmonics(rec, amps, phase, k, fs, f);
        rec->frames = rows[ch].frames;
        rec->brk = rows[ch].brk;
        if (ref >= 0) {
            double ramps[10], rphase = kNaN;
            corrected_harmonics(plan, ref, rows[ref], f, ramps, &rphase);
            rec->ref_dbfs = db20(ramps[0]);
        }
    } else {
        double tf[2], ta[2];
        sweep_twin_tones(plan.stimulus, f, rec->level_dbfs, fs, tf, ta);
        rec->has_tones = true;
        rec->tones_hz[0] = tf[0];
        rec->tones_hz[1] = tf[1];
        double got_sum = 0.0, got_ref_sum = 0.0;
        for (int ti = 0; ti < 2; ++ti) {
            std::vector<SweepHarmRow> rows;
            std::string dwhy;
            if (!demodulate(plan, tf[ti], first, n, 1, -1, 1 /* hann */, &rows, &dwhy) ||
                static_cast<size_t>(ch) >= rows.size() || (ref >= 0 && static_cast<size_t>(ref) >= rows.size())) {
                if (dwhy.empty()) dwhy = "missing channel in harmonics result";
                *why = "the tone at " + sweep_fmt_g(tf[ti]) + " Hz at " + sweep_fmt_g(rec->level_dbfs) + " dBFS: " +
                       dwhy;
                return false;
            }
            double amps[10], phase = kNaN;
            corrected_harmonics(plan, ch, rows[ch], tf[ti], amps, &phase);
            got_sum += amps[0];
            if (ref >= 0) {
                double ramps[10], rphase = kNaN;
                corrected_harmonics(plan, ref, rows[ref], tf[ti], ramps, &rphase);
                got_ref_sum += ramps[0];
            }
            rec->frames = rows[ch].frames;
            rec->brk = rec->brk || rows[ch].brk;
        }
        rec->input_dbfs = db20(got_sum);
        if (!std::isnan(rec->input_dbfs)) rec->gain_db = rec->input_dbfs - rec->level_dbfs;
        if (ref >= 0) rec->ref_dbfs = db20(got_ref_sum);
    }

    const int64_t settle_n = static_cast<int64_t>(round_half_even(plan.settle_s * fs));
    const int64_t pre =
        (!filtered && g_cal.has_eq && g_cal.has_eq(ch)) ? std::min<int64_t>(settle_n, static_cast<int64_t>(0.2 * fs)) : 0;
    if (first < static_cast<uint64_t>(pre)) {
        *why = "the input frames at " + sweep_fmt_g(rec->level_dbfs) + " dBFS, " + sweep_fmt_g(f) +
               " Hz were not available (late or overwritten)";
        return false;
    }

    std::vector<float> x, xr;
    const bool ok_x = read_ring_range(raw, flt, filtered, first - static_cast<uint64_t>(pre), end, &x);
    const bool ok_xr = !filtered ? ok_x : read_ring_range(raw, flt, false, first, end, &xr);
    if (!ok_x || !ok_xr) {
        *why = "the input frames at " + sweep_fmt_g(rec->level_dbfs) + " dBFS, " + sweep_fmt_g(f) +
               " Hz were not available (late or overwritten)";
        return false;
    }

    // the channel count of the ring the samples were read from, not of whatever stream the core holds now
    const StreamMap* read_ring = filtered ? flt : raw;
    const uint32_t nch = g_test_env ? stream_channels() : (read_ring ? read_ring->channels : 0);
    const std::vector<float>& clip_src = filtered ? xr : x;
    const size_t clip_frames = nch ? clip_src.size() / nch : 0;
    const size_t clip_start = filtered ? 0 : static_cast<size_t>(pre);
    bool clipped = false;
    for (size_t fi = clip_start; fi < clip_frames; ++fi) {
        if (std::fabs(clip_src[fi * nch + static_cast<size_t>(ch)]) >= 0.999f) {
            clipped = true;
            break;
        }
    }
    rec->clipped = clipped;
    if (shares != nullptr) {
        shares[0] = shares[1] = 0.0;
        if (clip_frames > clip_start) {
            const uint64_t nf = clip_frames - clip_start;
            shares[0] = auto_level_share(&clip_src[clip_start * nch + static_cast<size_t>(ch)], nch, nf, in_format);
            if (ref >= 0 && static_cast<uint32_t>(ref) < nch)
                shares[1] =
                    auto_level_share(&clip_src[clip_start * nch + static_cast<size_t>(ref)], nch, nf, in_format);
        }
    }

    const size_t x_frames = nch ? x.size() / nch : 0;
    std::vector<double> xc(x_frames);
    for (size_t fi = 0; fi < x_frames; ++fi) xc[fi] = static_cast<double>(x[fi * nch + static_cast<size_t>(ch)]);

    std::vector<double> y;
    if (!filtered && g_cal.compensate) {
        g_cal.compensate(ch, xc, static_cast<size_t>(pre), &y);
    } else {
        const size_t start_off = static_cast<size_t>(pre);
        if (start_off <= xc.size()) y.assign(xc.begin() + static_cast<std::ptrdiff_t>(start_off), xc.end());
    }

    // Heavy FFT off-lock, matching Python's asyncio.to_thread.
    if (plan.stimulus == STIM_TONE) {
        MeasSpectrum ms = {};
        gw_unlock();
        const bool ok_m = sweep_measure_point(y.data(), y.size(), fs, f, plan.f_lo, plan.f_hi,
                                              plan.spectrum_harmonics, &ms);
        gw_lock();
        if (ok_m) sweep_fill_spectrum(rec, &ms);
    } else {
        std::vector<double> p;
        double enbw = 0.0;
        MeasIntermod im = {};
        gw_unlock();
        sweep_power_spectrum(y.data(), y.size(), &p, &enbw);
        im = meas_intermod(p.data(), static_cast<uint32_t>(p.size()), fs, static_cast<double>(y.size()), enbw,
                           kSweepLobe, plan.f_lo, 0.49 * fs);
        gw_lock();
        sweep_fill_intermod(rec, &im);
    }
    return true;
}

// ---- the delay shared with the FRA (framework_plan.md, Section 89.7; interfaces.md, Section 26.3) ---------------

// The engine's delay kept for the streams open now (code 79, read): true with *frames (NaN when none is kept), false
// when the engine does not answer code 79 (an engine before it), which leaves the sweep as before.
bool read_kept_delay(double* frames) {
    CmdResult r = gw_cmd(CMD_FRA_ALIGN, 0, {}, {0});
    if (!cmd_ok(&r)) return false;
    *frames = r.results[0];
    return true;
}

// The delay for this sweep, into plan->use_kept and plan->kept_offset: the one kept, or, without one and without a
// reference input, one measured now as a stepped FRA run measures it (the user's choice: a pilot of the FRA's Align
// time at the sweep's highest level, on the sweep's outputs, found on its response input, on the input it reads).
// With a reference input none is measured. False when the alignment failed (*why says so) or was cancelled (*why
// empty).
bool sweep_delay(SweepPlan* plan, std::string* why) {
    double kept = kNaN;
    if (!read_kept_delay(&kept)) return true;
    if (std::isfinite(kept)) {
        plan->use_kept = true;
        plan->kept_offset = kept;
        return true;
    }
    if (plan->reference >= 0 || plan->levels.empty()) return true;
    const double level = *std::max_element(plan->levels.begin(), plan->levels.end());
    yyjson_mut_val* fs = jget(G->store.root, "fra_settings");
    const double seconds = fs != nullptr ? jnum(fs, "align_s", 1.0) : 1.0;
    uint32_t lowest = 0;
    while (lowest < 31 && !(plan->outputs >> lowest & 1u)) ++lowest;
    uint64_t packed = (static_cast<uint64_t>(plan->outputs) << 32) | lowest;
    if (plan->input == "filtered") packed |= uint64_t{1} << 16;
    say("measuring", "Aligning output and input.", nullptr);
    CmdResult r = gw_cmd_v(CMD_FRA_ALIGN, 0, {level, seconds}, {1, static_cast<int64_t>(packed), plan->response, 0}, "",
                           2.0);
    if (!cmd_ok(&r)) {
        *why = "The sweep failed: the alignment was " + gw_said(r) + ".";
        return false;
    }
    const int64_t run = static_cast<int64_t>(r.results[0]);
    const double deadline = now_seconds() + seconds + 10.0;
    for (;;) {
        if (!g_cancel_reason.empty()) {
            gw_cmd(CMD_FRA_CANCEL);
            return false;
        }
        CmdResult st = gw_cmd(CMD_FRA_STATUS, 0, {}, {0});
        // the FRA's states (fra_run.h): 3 complete, 4 cancelled, 5 failed
        if (cmd_ok(&st) && static_cast<int64_t>(st.results[0]) == run) {
            const int phase = static_cast<int>(st.results[1]);
            if (phase == 3) break;
            if (phase == 4 || phase == 5) {
                *why = std::string("The sweep failed: the alignment: ") + st.reply;
                return false;
            }
        }
        if (now_seconds() > deadline) {
            gw_cmd(CMD_FRA_CANCEL);
            *why = "The sweep failed: the alignment did not end.";
            return false;
        }
        sleep_seconds(0.05);
    }
    if (!read_kept_delay(&kept) || !std::isfinite(kept)) {
        *why = "The sweep failed: the alignment kept no delay.";
        return false;
    }
    plan->use_kept = true;
    plan->kept_offset = kept;
    return true;
}

// The output index of the stimulus's latest change: tone 0's phase reference, which moves at each of its changes
// (code 77, a tone), or for the two tones, which keep no phase, the generator's last applied change (code 77, 2).
bool stimulus_change(const SweepPlan& plan, uint64_t* index) {
    CmdResult r = plan.stimulus == STIM_TONE ? gw_cmd(CMD_GEN_REFERENCE, 0, {}, {0, 0})
                                             : gw_cmd(CMD_GEN_REFERENCE, 0, {}, {2, 0});
    if (!cmd_ok(&r)) return false;
    *index = static_cast<uint64_t>(r.results[0]);
    return true;
}

// The output index at which the stimulus just set took effect: the first change read that differs from the one read
// before it was set (`had` false: none was read). False on cancellation, or when none comes within 2 s.
bool await_change(const SweepPlan& plan, bool had, uint64_t before, uint64_t* change) {
    const double deadline = now_seconds() + 2.0;
    for (;;) {
        uint64_t index = 0;
        if (stimulus_change(plan, &index) && (!had || index != before)) {
            *change = index;
            return true;
        }
        if (!g_cancel_reason.empty() || now_seconds() > deadline) return false;
        sleep_seconds(0.005);
    }
}

// ---- runner task ---------------------------------------------------------------------------------------------------

// A step's dwell in frames (framework_plan.md, Section 90, Eq. 338): the longer of the Dwell and 16 periods of the
// step's lowest tone (sweep_step_dwell_s).
static int64_t step_dwell_frames(const SweepPlan& plan, double f) {
    const double seconds = sweep_step_dwell_s(plan.stimulus, plan.dwell_s, f, plan.sample_rate);
    return static_cast<int64_t>(round_half_even(seconds * plan.sample_rate));
}

// ---- the automatic refinement (framework_plan.md, Sections 108.6, 108.9 and 108.10) ------------------------------

// Whether the inner sweeps run on frequency (u = ln f) rather than on level (u = the level in dB).
static bool inner_is_frequency(const SweepPlan& plan) { return plan.order == "freqs_inner"; }

// The list's own spacing on u: the step between its first two levels, or ln of the ratio of its first two frequencies
// (evenly spaced on a logarithmic axis, sweep_freq_list); 0 for an inner sweep of one point, which nothing refines.
static double inner_grid_step(const SweepPlan& plan) {
    if (inner_is_frequency(plan))
        return plan.freqs.size() >= 2 ? std::log(plan.freqs[1] / plan.freqs[0]) : 0.0;
    return plan.levels.size() >= 2 ? plan.levels[1] - plan.levels[0] : 0.0;
}

// The steps the rule inserts in the inner sweep `outer` among its points measured so far (refine.h): the quantity
// compared, the gain on a sweep of frequency and the THD+N on a sweep of level unless the settings choose the gain,
// the phase or the THD+N, each point's scatter from its own SNR (Eq. 444), at most the cap less the points this inner
// sweep has added, and none once the sweep's steps reach the memory guard. In the order of the inner sweep, which
// rises.
static std::vector<SweepStep> refine_steps(const SweepPlan& plan, const std::vector<SweepPoint>& points, int64_t outer,
                                           int64_t added_here, int64_t added_all) {
    std::vector<SweepStep> out;
    const double grid_step = inner_grid_step(plan);
    if (!plan.refine.on || !(grid_step > 0.0)) return out;
    if (static_cast<int64_t>(plan.steps.size()) + added_all >= kSweepMaxSteps) return out;
    int64_t room = -1;
    if (plan.refine.cap > 0) {
        room = plan.refine.cap - added_here;
        if (room <= 0) return out;
    }
    const bool by_freq = inner_is_frequency(plan);
    std::string quantity = plan.refine_quantity;
    if (quantity == "auto") quantity = by_freq ? "gain" : "thdn";
    RefineSettings s = plan.refine;
    if (quantity == "phase") s.phase = true;  // the phase compared: the phase test alone
    std::vector<RefinePoint> pts;
    const SweepPoint* any = nullptr;
    for (const SweepPoint& p : points) {
        if (p.outer != outer) continue;
        any = &p;
        const double u = by_freq ? std::log(p.freq_hz) : p.level_dbfs;
        const double level = quantity == "gain" ? p.gain_db : quantity == "thdn" ? p.thdn_db : kNaN;
        pts.push_back({u, level, p.phase_deg, refine_sigma_db(p.snr_db)});
    }
    if (any == nullptr) return out;
    std::stable_sort(pts.begin(), pts.end(), [](const RefinePoint& a, const RefinePoint& b) { return a.u < b.u; });
    for (double u : refine_positions(pts, grid_step, s, room))
        out.push_back(by_freq ? SweepStep{outer, any->level_dbfs, std::exp(u)} : SweepStep{outer, u, any->freq_hz});
    return out;
}

void run_sweep(SweepPlan plan) {
    const double fs = plan.sample_rate;
    const int64_t settle_n = static_cast<int64_t>(round_half_even(plan.settle_s * fs));
    int64_t longest_n = 0;  // the longest step's dwell, which the input ring must hold
    for (const SweepStep& s : plan.steps) longest_n = std::max(longest_n, step_dwell_frames(plan, s.freq_hz));
    const bool level_kind = plan.order == "levels_inner" && plan.levels.size() > 1;
    const bool is_tone0 = g_slot == "tone0";
    const SavedStimulus saved = save_stimulus(is_tone0);

    g_live = SweepLive{};
    g_live.plan = plan;
    g_live.phase = "measuring";
    g_live.message.clear();
    g_has_live = true;

    // The sweep opens its own handles on the rings it reads, so that they stay valid while the lock is released
    // (gw_cmd, gw_sleep) even if the core closes its input stream meanwhile; whether the input stream changed is told
    // by its mapping name and generation, never by a pointer the core may have freed.
    StreamMap* raw = nullptr;
    StreamMap* flt = nullptr;
    StreamMap* own = nullptr;
    StreamMap* own_flt = nullptr;
    const std::string key0 = G->stream_key;
    const uint32_t gen0 = G->stream_key_gen;
    std::string phase = "failed";
    std::string message;
    std::map<int64_t, std::string> stopped;

    set_slot_message(is_tone0, "in use by the sweep on the Sweeps page");
    G->state_dirty = true;

    bool rings_ok = true;
    // the capture device's sample format, for the automatic level's share of clipped samples (measure_step): read
    // here, under the lock, from the engine's directory; a check's test environment has none (FMT_UNKNOWN)
    uint32_t in_format = FMT_UNKNOWN;
    if (g_test_env == nullptr) {
        const int in_slot = gw_input_slot();
        const StreamStatus* in_status = in_slot >= 0 ? gw_slot(in_slot) : nullptr;
        if (in_status != nullptr) in_format = in_status->device_format;
    }
    if (g_test_env == nullptr) {
        StreamMap* s = G->stream;
        const std::string sname = s ? s->name : std::string();
        const size_t pos = sname.find("-flt-");
        if (pos != std::string::npos) {
            std::string raw_name = sname;
            raw_name.replace(pos, 5, "-str-");
            raw = stream_open(raw_name.c_str());
            flt = stream_open(sname.c_str());
            own = raw;
            own_flt = flt;
            if (raw == nullptr || flt == nullptr) {
                rings_ok = false;
                message = "The sweep failed: could not open the raw input stream.";
            }
        } else if (s != nullptr) {
            raw = stream_open(sname.c_str());
            own = raw;
            if (raw == nullptr) {
                rings_ok = false;
                message = "The sweep failed: could not open the raw input stream.";
            }
        }
    }

    // the dwell's one bound: the longest step's must fit in the input ring the sweep reads (plan Sections 57 and 90)
    if (rings_ok && raw != nullptr &&
        static_cast<uint64_t>(longest_n) + raw->v.hdr->largest_write_frames > raw->v.ring.capacity) {
        rings_ok = false;
        message = "The sweep failed: the dwell is longer than the input ring (" +
                  sweep_fmt_g(static_cast<double>(raw->v.ring.capacity) / fs) + " s).";
    }
    const bool want_filtered = plan.input == "filtered";

    if (rings_ok) {
        bool broke = false;
        // the delay shared with the FRA, measured first when the sweep needs one and none is kept (Section 89.7)
        if (!sweep_delay(&plan, &message)) broke = true;
        if (!broke) say("measuring", "Sweep started.", nullptr);
        // The list's steps in order; with the refinement on, the steps its rule inserts in an inner sweep go first in
        // the queue, measured before the list's next step, and the rule looks again once they are all measured
        // (Section 108.10). A step added takes the index after the list's and the points added before it.
        std::deque<SweepStep> inserted;
        std::map<int64_t, int64_t> added_in;  // the points added in each inner sweep
        int64_t added = 0;
        size_t i = 0;

        // One measurement of step `st` at the drive `level` (dBFS) into *rec, with, when `shares` is not null, the
        // shares of its window's samples at full scale on the response and the reference input; false when the sweep
        // breaks here, with `message` set (left as it is on cancellation).
        const auto measure_at = [&](const SweepStep& st, int64_t index, double level, SweepPoint* rec,
                                    double* shares) -> bool {
            g_step_level = level;  // the Generator page names the step its sweep's row plays (Section 26.3)
            g_step_freq = st.freq_hz;
            g_has_step = true;
            G->state_dirty = true;

            // with the delay kept: the stimulus's latest change before it is set, to tell the new one apart
            uint64_t before = 0;
            const bool had = plan.use_kept && stimulus_change(plan, &before);
            CmdResult r = set_stimulus(plan, level, st.freq_hz);
            if (!cmd_ok(&r)) {
                message = "The stimulus was refused at " + sweep_fmt_g(level) + " dBFS, " + sweep_fmt_g(st.freq_hz) +
                          " Hz: " + gw_said(r) + ".";
                return false;
            }
            if (g_test_env == nullptr) {
                if (G->stream == nullptr || G->stream_key != key0 || G->stream_key_gen != gen0) {
                    message = "The input stream changed during the sweep.";
                    return false;
                }
            } else if (!g_test_env->stream_present) {
                message = "The input stream changed during the sweep.";
                return false;
            }

            uint64_t first = ring_write_count(raw, flt, want_filtered) + static_cast<uint64_t>(settle_n);
            if (plan.use_kept) {
                // the window starts Settle after the change reaches the input: its output index plus the delay kept
                uint64_t change = 0;
                if (!await_change(plan, had, before, &change)) {
                    if (g_cancel_reason.empty())
                        message = "The sweep failed: the generator did not say when the stimulus changed at " +
                                  sweep_fmt_g(level) + " dBFS, " + sweep_fmt_g(st.freq_hz) + " Hz.";
                    return false;
                }
                const int64_t at = static_cast<int64_t>(change) + std::llround(plan.kept_offset);
                const int64_t now_in = static_cast<int64_t>(ring_write_count(raw, flt, want_filtered));
                const int64_t ten_s = static_cast<int64_t>(10.0 * fs);
                if (at < now_in - ten_s || at > now_in + ten_s) {
                    message = "The sweep failed: the delay kept does not fit the streams; align again.";
                    return false;
                }
                first = static_cast<uint64_t>(std::max<int64_t>(at, 0)) + static_cast<uint64_t>(settle_n);
            }
            const int64_t dwell_n = step_dwell_frames(plan, st.freq_hz);  // this step's own (Eq. 338)
            const uint64_t end = first + static_cast<uint64_t>(dwell_n);
            const double deadline = now_seconds() + 3.0 * static_cast<double>(settle_n + dwell_n) / fs + 2.0;
            while (g_cancel_reason.empty() && ring_write_count(raw, flt, want_filtered) < end &&
                   now_seconds() < deadline) {
                sleep_seconds(0.02);
            }
            if (!g_cancel_reason.empty()) return false;

            *rec = sweep_blank_point(index, st.outer, level, st.freq_hz, plan.harmonics);
            std::string why;
            if (!measure_step(plan, rec, raw, flt, first, end, &why, shares, in_format)) {
                message = "The sweep failed: " + why + ".";
                return false;
            }
            return true;
        };

        // The automatic level (auto_level.h; Section 143.7). What its rule reads of a try: the level held and the other
        // input's (dBFS peak of the fundamental, or of the two tones' sum), from the share at full scale for an input
        // that overflowed (Eq. 525); a level not measured counts as none (-400 dBFS).
        const AutoLevelSettings& al = plan.auto_level;
        double carried = al.start_dbfs;  // the next list point's first drive, carried from the point before (HP's)
        int64_t left_out = 0;            // the points left out, still overflowing at their last try
        const auto reading_of = [&](const SweepPoint& p, const double* shares) {
            const auto level_of = [](double db) { return std::isfinite(db) ? db : -400.0; };
            const double resp = shares[0] > 0.0 ? auto_level_from_share(shares[0]) : level_of(p.input_dbfs);
            const double ref = plan.reference < 0  ? kNaN
                               : shares[1] > 0.0 ? auto_level_from_share(shares[1])
                                                 : level_of(p.ref_dbfs);
            AutoLevelReading r;
            r.held_dbfs = al.hold == AL_HOLD_REFERENCE ? ref : resp;
            r.other_dbfs = al.hold == AL_HOLD_REFERENCE ? resp : ref;
            r.overflow = shares[0] > 0.0 || shares[1] > 0.0;
            return r;
        };
        // a point the refinement added starts from the drive of its nearest measured neighbour on ln f
        const auto nearest_drive = [&](const SweepStep& st) {
            double best = carried, dist = std::numeric_limits<double>::infinity();
            for (const SweepPoint& p : g_live.points) {
                if (p.outer != st.outer || !(p.freq_hz > 0.0) || !std::isfinite(p.level_dbfs)) continue;
                const double d = std::fabs(std::log(p.freq_hz / st.freq_hz));
                if (d < dist) {
                    dist = d;
                    best = p.level_dbfs;
                }
            }
            return best;
        };

        while (!broke) {
            if (!g_cancel_reason.empty()) {
                broke = true;
                break;
            }
            SweepStep st;
            bool is_added = false;
            if (!inserted.empty()) {
                st = inserted.front();
                inserted.pop_front();
                is_added = true;
            } else if (i < plan.steps.size()) {
                g_done = static_cast<int64_t>(i);
                st = plan.steps[i++];
                if (stopped.count(st.outer)) continue;
            } else {
                break;
            }
            const int64_t index = is_added ? static_cast<int64_t>(plan.steps.size()) + added : static_cast<int64_t>(i - 1);

            SweepPoint rec;
            if (!al.on) {
                if (!measure_at(st, index, st.level_dbfs, &rec, nullptr)) {
                    broke = true;
                    break;
                }
            } else {
                // the automatic level (Section 143.7): the point measured until the rule ends it, from the drive carried
                // from the list's point before, or, for a point the refinement added, from its nearest neighbour's
                AutoLevelPoint pt;
                pt.drive_dbfs = std::min(is_added ? nearest_drive(st) : carried, al.ceiling_dbfs);
                bool failed = false;
                for (;;) {
                    double shares[2] = {0.0, 0.0};
                    const double at = pt.drive_dbfs;
                    if (!measure_at(st, index, at, &rec, shares)) {
                        failed = true;
                        break;
                    }
                    const AutoLevelDecision d = auto_level_rule(al, pt, reading_of(rec, shares));
                    if (!d.done) continue;
                    if (d.mark == AL_CLIPPED) {  // still overflowing at its last try: left out, noted as clipped
                        rec = sweep_blank_point(index, st.outer, at, st.freq_hz, plan.harmonics);
                        rec.clipped = true;
                        ++left_out;
                    }
                    rec.auto_mark = static_cast<int>(d.mark);
                    if (!is_added) carried = d.next_dbfs;
                    break;
                }
                if (failed) {
                    broke = true;
                    break;
                }
            }

            // the stop rules judge the list's steps only: a step added lies between two measured ones (Section 108.9);
            // under the automatic level its rule of no overflow stands for the stop at clipping (Section 143.7)
            if (!is_added) {
                std::vector<SweepPoint> earlier;
                for (const SweepPoint& p : g_live.points)
                    if (p.outer == st.outer) earlier.push_back(p);
                SweepPoint judged = rec;
                if (al.on) judged.clipped = false;
                const std::string rule = sweep_stop_rule(plan.stops, judged, earlier, level_kind);
                if (!rule.empty()) {
                    rec.stopped_by = rule;
                    stopped[st.outer] = rule;
                }
            }
            g_live.points.push_back(rec);
            if (is_added) {
                ++added;
                ++added_in[st.outer];
                g_added = added;
            } else {
                g_done = static_cast<int64_t>(i);
            }
            say("measuring", "Measured " + std::to_string(g_live.points.size()) + " steps.", &rec);
            // the rule on this inner sweep once the steps it inserted are measured; an inner sweep a stop rule ended
            // is not refined further
            if (plan.refine.on && inserted.empty() && !stopped.count(st.outer)) {
                for (const SweepStep& s : refine_steps(plan, g_live.points, st.outer, added_in[st.outer], added))
                    inserted.push_back(s);
            }
        }

        if (!broke) {
            g_done = static_cast<int64_t>(plan.steps.size());
            phase = "complete";
            std::vector<const SweepPoint*> ended;
            std::set<int64_t> outers;
            for (const SweepPoint& p : g_live.points) {
                outers.insert(p.outer);
                if (!p.stopped_by.empty()) ended.push_back(&p);
            }
            if (ended.empty()) {
                message = "Sweep complete.";
            } else if (outers.size() == 1) {
                const SweepPoint* p = ended[0];
                message = "Sweep complete: stopped by " + std::string(sweep_rule_words(p->stopped_by)) + " at " +
                          sweep_fmt_g(p->level_dbfs) + " dBFS, " + sweep_fmt_g(p->freq_hz) + " Hz.";
            } else {
                message = "Sweep complete: " + std::to_string(ended.size()) +
                          " of the inner sweeps ended by a stop rule.";
            }
            if (left_out > 0)  // the automatic level's points still overflowing at their last try (Section 143.7)
                message += " " + std::to_string(left_out) + (left_out == 1 ? " point" : " points") +
                           " left out: the input still overflowed at the last try.";
        }

        if (g_cancel_reason == "cancel") {
            phase = "cancelled";
            message = "Sweep cancelled.";
        } else if (g_cancel_reason == "stop") {
            phase = "cancelled";
            message = "Stopped by Stop output.";
        } else if (g_cancel_reason == "engine") {
            phase = "failed";
            message = "The engine went away.";
        }
    }

    // Restore stimulus (except after Stop output or engine loss).
    if (g_cancel_reason != "stop" && g_cancel_reason != "engine" && engine_present()) {
        CmdResult r = restore_stimulus(saved);
        if (!cmd_ok(&r)) {
            message += " The stimulus's settings could not be put back: " + gw_said(r) + ".";
        }
    } else if (!is_tone0 && g_gen.restore_source) {
        g_gen.restore_source(g_twin_source, false);
    }

    if (own != nullptr) stream_close(own);
    if (own_flt != nullptr) stream_close(own_flt);
    set_slot_message(is_tone0, "");

    g_live.phase = phase;
    g_live.message = message;
    g_result_json = build_result_json(g_live);
    g_running = false;
    g_slot.clear();
    g_stimulus.clear();
    g_outputs = 0;
    g_has_step = false;
    g_has_live = false;
    G->state_dirty = true;
    emit_view(g_result_json);
    say(phase, message, nullptr);

    {
        std::lock_guard<std::mutex> lk(g_idle_mu);
    }
    g_idle_cv.notify_all();
}

void do_start(const Msg* m, bool* ok, std::string* message, bool* has_run, int64_t* run_out, int64_t* total_out,
              std::string* warning) {
    *ok = false;
    *has_run = false;
    *run_out = 0;
    *total_out = 0;
    warning->clear();

    if (!engine_present() || !stream_present()) {
        *message = "No engine or no input stream.";
        return;
    }
    if (g_running) {
        *message = "A sweep is already running.";
        return;
    }
    if (g_fra_phase) {
        const char* ph = g_fra_phase();
        if (ph && (std::strcmp(ph, "aligning") == 0 || std::strcmp(ph, "measuring") == 0 ||
                   std::strcmp(ph, "analyzing") == 0)) {
            *message = "An FRA measurement is running.";
            return;
        }
    }
    if (!harmonics_slot_available()) {
        *message = "This engine has no harmonic demodulator (code 97): update the engine.";
        return;
    }

    SweepPlan plan;
    std::string err;
    if (!parse_plan(m, &plan, &err)) {
        *message = "Invalid sweep settings: " + err + ".";
        return;
    }

    const double fs = plan.sample_rate;
    double out_rate = 0.0;
    if (output_slot_rate(&out_rate) && static_cast<int64_t>(out_rate) != static_cast<int64_t>(fs)) {
        *message = "The output runs at " + std::to_string(static_cast<int64_t>(out_rate)) +
                   " Hz and the input at " + std::to_string(static_cast<int64_t>(fs)) +
                   " Hz: the sweep needs one rate.";
        return;
    }
    if (plan.input == "filtered" && stream_name().find("-flt-") == std::string::npos) {
        *message = "This engine has no filtered input stream.";
        return;
    }

    double k_out[32];
    for (int c = 0; c < 32; ++c) {
        k_out[c] = kNaN;
        if ((plan.outputs >> c) & 1u) {
            double k = 0.0;
            if (g_cal.k_output && g_cal.k_output(c, &k) && k != 0.0 && std::isfinite(k)) k_out[c] = k;
        }
    }
    // under the automatic level each step may reach the drive's ceiling, which the output limits then judge
    std::vector<SweepStep> judged = plan.steps;
    if (plan.auto_level.on)
        for (SweepStep& s : judged) s.level_dbfs = plan.auto_level.ceiling_dbfs;
    const std::string refusal = sweep_output_limit_refusal(plan.stops, plan.outputs, plan.stimulus, judged, k_out, fs);
    if (!refusal.empty()) {
        *message = refusal;
        return;
    }
    // two tones play on the first of engine sources 0 to 5 (Source 1 to 6) that is neither switched on nor playing
    int twin_source = -1;
    if (plan.stimulus != STIM_TONE) {
        for (int k = 0; k < kSweepTwinSlots && twin_source < 0; ++k)
            if (!(g_gen.source_busy && g_gen.source_busy(k))) twin_source = k;
        if (twin_source < 0) {
            *message = "Sources 1 to 6 all play: a sweep of two tones needs one of them free (Generator page).";
            return;
        }
    }

    ++g_run;
    g_cancel_reason.clear();
    plan.run = g_run;
    if (twin_source >= 0) g_twin_source = twin_source;
    g_slot = plan.stimulus == STIM_TONE ? "tone0" : ("source" + std::to_string(g_twin_source));
    g_stimulus = plan.stimulus_name;
    g_outputs = static_cast<int64_t>(plan.outputs);
    g_has_step = false;

    if (g_gen.shared_warning) {
        const std::string own =
            g_slot == "tone0" ? "tone 1" : ("source " + std::to_string(g_twin_source + 1));
        *warning = g_gen.shared_warning(plan.outputs, own.c_str());
    }

    g_phase = "measuring";
    g_done = 0;
    g_total = static_cast<int64_t>(plan.steps.size());
    g_refining = plan.refine.on;
    g_added = 0;
    g_running = true;
    g_run_page = m->page;
    G->state_dirty = true;

    gw_spawn([plan]() { run_sweep(plan); });

    const size_t n = plan.steps.size();
    *ok = true;
    *message = "Sweep of " + std::to_string(n) + " step" + (n != 1 ? "s" : "") + " started.";
    *has_run = true;
    *run_out = g_run;
    *total_out = static_cast<int64_t>(n);
}

}  // namespace

// ---- public API (sweeper.h) ----------------------------------------------------------------------------------------

bool sweep_running() { return g_running; }
bool sweep_run_going(int page) { return g_running && page > 0 && g_run_page == page; }
bool sweep_uses_tone0() { return g_running && g_slot == "tone0"; }
bool sweep_uses_source(int k) { return g_running && g_slot == ("source" + std::to_string(k)); }

void sweep_set_fra_phase_hook(const char* (*fra_phase)()) { g_fra_phase = fra_phase; }
void sweep_set_source_stopped_hook(void (*stopped)(int k)) { g_source_stopped = stopped; }
void sweep_set_filter_hook(SweepFilterResponse response) { g_filter_resp = response; }
void sweep_set_calibration_hooks(const SweepCalibrationHooks& hooks) { g_cal = hooks; }
void sweep_set_generator_hooks(const SweepGeneratorHooks& hooks) { g_gen = hooks; }
void sweep_set_clock(double (*now)(), void (*sleep)(double seconds)) {
    g_clock_now = now;
    g_clock_sleep = sleep;
}
void sweep_set_send_hook(void (*hook)(int target, int page, const std::string& text)) { g_send_hook = hook; }
void sweep_set_test_env(const SweepTestEnv* env) { g_test_env = env; }

void sweep_wait_idle_for_check() {
    while (g_running) {
        gw_unlock();
        {
            std::unique_lock<std::mutex> lk(g_idle_mu);
            g_idle_cv.wait_for(lk, std::chrono::milliseconds(5));
        }
        gw_lock();
    }
}

// ---- modules.h -----------------------------------------------------------------------------------------------------

void sweep_init() {
    g_running = false;
    g_cancel_reason.clear();
    g_run = 0;
    g_slot.clear();
    g_stimulus.clear();
    g_outputs = 0;
    g_has_step = false;
    g_phase = "idle";
    g_done = 0;
    g_total = 0;
    g_refining = false;
    g_added = 0;
    g_status_json.clear();
    g_result_json.clear();
    g_has_live = false;
    g_live = SweepLive{};
    store_default("sweep_settings", "sweep_settings");  // null until a page sends its form
}

// The Sweeps page's form, kept by the gateway so that every page and a preset find it (framework_plan.md, Section
// 86.14; interfaces.md, Section 26.3): the store's "sweep_settings", null until the first page sends the form it
// keeps in its browser, then an object of the start message's fields, Response and Reference included, and the stop
// rules each as {on, value} so that a value set while its rule is off is kept.
static const char* const kSweepSettingKeys[] = {"stimulus", "outputs", "response", "reference", "input", "levels",
                                                "freqs", "order", "settle_ms", "dwell_ms", "window", "harmonics",
                                                "thdn_target_pct", "stops", "refine", "auto_level"};

// {type: "sweep", action: "settings", settings: {...}}: the fields named above replace the kept ones whole; others
// are left out. From any page; nothing starts and nothing is answered.
static void sweep_settings_message(const Msg* m) {
    yyjson_val* st = mget(m, "settings");
    if (st == nullptr || !yyjson_is_obj(st)) return;
    yyjson_mut_val* c = jget(G->store.root, "sweep_settings");
    if (c == nullptr || !yyjson_mut_is_obj(c)) {
        c = yyjson_mut_obj(G->store.doc);
        yyjson_mut_obj_put(G->store.root, yyjson_mut_str(G->store.doc, "sweep_settings"), c);
    }
    std::vector<std::string> refused;
    jmerge_keys(G->store.doc, c, st, kSweepSettingKeys,
                static_cast<int>(sizeof(kSweepSettingKeys) / sizeof(kSweepSettingKeys[0])), &refused);
    G->state_dirty = true;
}

void sweep_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_bool(d, o, "running", g_running);
    jset_int(d, o, "run", g_run);
    jset_str(d, o, "phase", g_phase);
    jset_int(d, o, "done", g_done);
    jset_int(d, o, "total", g_total);
    if (g_slot.empty()) jset_null(d, o, "slot");
    else jset_str(d, o, "slot", g_slot);
    // while a sweep runs, its stimulus and outputs and the step being measured, for the Generator page's sweep row
    if (g_stimulus.empty()) {
        jset_null(d, o, "stimulus");
        jset_null(d, o, "outputs");
    } else {
        jset_str(d, o, "stimulus", g_stimulus);
        jset_int(d, o, "outputs", g_outputs);
    }
    if (g_has_step) {
        jset_num(d, o, "level_dbfs", g_step_level);
        jset_num(d, o, "freq_hz", g_step_freq);
    } else {
        jset_null(d, o, "level_dbfs");
        jset_null(d, o, "freq_hz");
    }
    jset_val(d, m, "sweep", o);
    jset_val(d, m, "sweep_settings", jcopy(d, jget(G->store.root, "sweep_settings")));
}

void sweep_stop(const char* why) {
    if (g_running && g_cancel_reason.empty()) {
        g_cancel_reason = why ? why : "";
    }
}

void sweep_views_added(int page, unsigned added) {
    if (!(added & (1u << V_SWEEP))) return;
    if (g_running && g_has_live) {
        emit_page(page, build_result_json(g_live));
    } else if (!g_result_json.empty()) {
        emit_page(page, g_result_json);
    }
    if (!g_status_json.empty()) emit_page(page, g_status_json);
}

bool sweep_handle(const char* kind, const Msg* m) {
    if (std::strcmp(kind, "sweep") != 0) return false;
    const std::string action = mstr(m, "action", "");
    bool ok = false;
    std::string message;
    bool has_run = false;
    int64_t run = 0, total = 0;
    std::string warning;

    if (action == "cancel") {
        if (g_running && g_cancel_reason.empty()) {
            g_cancel_reason = "cancel";
            ok = true;
            message = "Cancelling the sweep.";
        } else {
            ok = false;
            message = "No sweep is running.";
        }
    } else if (action == "start") {
        do_start(m, &ok, &message, &has_run, &run, &total, &warning);
    } else if (action == "settings") {
        sweep_settings_message(m);
        return true;
    } else {
        return true;
    }

    emit_page(m->page, build_reply_json(action, ok, message, has_run, run, total, warning));
    return true;
}
