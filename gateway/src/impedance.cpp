// The gateway's side of the impedance page, /impedance (notes/framework/impedance_plan.md, Sections 8 and 8.1 to 8.2;
// interfaces.md, Section 13.1): a port of frontend/scm_client/impedanceweb.py. The fixture's settings, the calibration
// steps measured as stepped sines and stored with their settings, the device's sweep corrected with them
// (impedance_calc.h), the spot mode on two lock-in demodulators, the calibration sets in the data folder, and the
// result as CSV, ZMA and a Files-page trace.
//
// The core calls impedance_handle for each page message of type "impedance" and impedance_views_added when a page
// starts showing the impedance view; the FRA part calls impedance_on_fra_result and impedance_on_fra_status from its
// poll of the FRA slot, and the lock-in part impedance_on_lockin with each lock-in snapshot (impedance.h).
//
// Where the Python service changed the gateway's own settings, this file sends the same page message through the core
// (gw_handle): "tone" for gw._tone, "lockin" for gw._lockin_message, "fra_outputs" for gw.fra_outputs = mask, so that
// the part that keeps them does what the Python gateway did. It reads the tone's and the lock-in's settings from the
// store objects "tone" and "lockin" (gateway.py, self.tone and self.lockin_cfg) and whether the tone plays from
// gen_tone_on.
#include "generator.h"
#include "impedance.h"

#include "auto_level_msg.h"

#include <algorithm>
#include <cctype>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <ctime>
#include <filesystem>
#include <fstream>
#include <limits>
#include <sstream>

#include "civetweb.h"
#include "csv_time.h"
#include "file_time.h"
#include "files.h"
#include "gw.h"
#include "impedance_calc.h"
#include "lockin_disk.h"
#include "modules.h"
#include "ts_params.h"

static const double kNaN = std::numeric_limits<double>::quiet_NaN();

static const char* const kRoles[] = {"device", "thru", "open", "short", "load"};
static const int kSpotDemods[2] = {6, 7};  // demodulators 7 and 8 of the lock-in: U2 with its ratio to U1, and U1
static const char* const kSetFormat = "soundcard-impedance-calibration";
static const int kSetVersion = 1;
// what each step belongs to (Section 5.7): the thru to the interface, the standards also to the fixture
static const char* const kInterfaceKeys[] = {"sample_rate", "input_device", "u1", "u2", "input_type"};
static const char* const kFixtureKeys[] = {"sample_rate", "input_device", "u1", "u2", "input_type", "mode", "r"};

// A setting's name in the page's words (ui_audit.md, IMP-25): U1 and U2 name the roles, "input n" a channel.
static const char* key_name(const std::string& k) {
    if (k == "sample_rate") return "the sample rate";
    if (k == "input_device") return "the input device";
    if (k == "u1") return "U1";
    if (k == "u2") return "U2";
    if (k == "input_type") return "U2's type";
    if (k == "mode") return "the mode";
    return "R";
}

// ---- the service's state ---------------------------------------------------------------------------------------------

struct ImpCfg {
    std::string mode;
    int64_t u1, u2;
    std::string input_type;
    double input_ohm;  // U2's resistance entered for the type "custom", ohms; 0 until one is entered (Section 8.3)
    int64_t outputs;
    double dbfs, low_hz, high_hz;
    int64_t points;
    double settle_ms, dwell_ms;
    ImpElement r, std_;
    bool skip[IMP_STEPS];
    std::string interp;
    double spot_hz, spot_tau;
    std::string set_name, set_comment;
    // the automatic level of each sweep (framework_plan.md, Section 143.7), holding the current by default: the
    // reference input U1 less the response input U2, the voltage across R
    AutoLevelSettings al;
};

// A step's or the device's reading: f, h (complex), coherence, and as JSON text what came with it (a set loaded from
// a file may carry anything there): when it was measured, the settings it was measured with, its run.
struct Reading {
    RVec f;
    CVec h;
    RVec coh;
    std::string measured_at;  // JSON text
    std::string settings;     // JSON text of an object
    std::string run;          // JSON text
    std::string check, found;
    // the run's shortest and longest point's dwell (ms; framework_plan.md, Section 90), below 0 when not known
    double dwell_ms = -1.0, dwell_max_ms = -1.0;
    // the drive each point was measured at (dBFS), for a run made with the automatic level; empty otherwise
    // (framework_plan.md, Section 143.8; drive_of)
    RVec drive;
};

// The drive of each point of a run made with the automatic level: row 11 of the stepped table, when row 12, the
// automatic level's marks, has a value; empty for a run without it, whose row 11 is its one level (interfaces.md,
// Section 13.11).
static RVec drive_of(const std::vector<std::vector<double>>& rows) {
    if (rows.size() < 13 || rows[0].empty()) return {};
    if (std::none_of(rows[12].begin(), rows[12].end(), [](double v) { return std::isfinite(v); })) return {};
    RVec d = rows[11];
    d.resize(rows[0].size(), kNaN);
    return d;
}

struct ResultArrays {
    RVec f;
    CVec z, h;
    RVec coh;
    std::vector<int64_t> flags;
    std::vector<std::string> used, skipped;
};

static ImpCfg g_cfg;
static bool g_has[IMP_STEPS];
static Reading g_steps[IMP_STEPS];
static bool g_has_device;
static Reading g_device;  // the device's sweep
static double g_device_t;
static int64_t g_device_run;
// the stepped sine started from this page: its run, role and the settings it belongs to
static bool g_pending;
static int64_t g_pending_run;
static std::vector<int64_t> g_started_runs;  // the runs this service started, newest last (impedance_started_run)
static std::string g_pending_role, g_pending_settings;
static int64_t g_pending_u1, g_pending_u2;
static int g_pending_page;  // the page whose request started it: the replies at its end answer that page (reply.h)
static std::string g_result;  // the corrected sweep as sent to the page (JSON text), "" for none
static std::string g_partial_last;  // the last partial impedance_result sent (Section 9.6), "" for none
static bool g_has_arrays;
static ResultArrays g_arrays;  // its arrays, for the files
// A ZMA file imported as the device's result (framework_plan.md, Section 169, the user's choice): it stands until the
// device's next sweep or Clear, and recompute builds the result from it while it does, the calibration not applied,
// since a ZMA file holds an impedance already corrected.
static bool g_imported = false;
static RVec g_imp_f;
static CVec g_imp_z;
static std::string g_imp_name;
static double g_imp_t = 0.0;
static bool g_spot_on, g_spot_tone_was_on;
// The spot runs' readings before they settled, as capture indices [from, to) of the lock-in's outputs, which the spot
// CSV from the history leaves out (impedance_plan.md, Section 9.4): a run's span starts after the newest index of
// the run before it and ends at its first settled reading (or its last reading, when it stopped before settling).
static std::vector<std::pair<int64_t, int64_t>> g_spot_unsettled;
static int64_t g_spot_from = INT64_MIN, g_spot_newest = INT64_MIN;
static bool g_spot_settled_seen = true;
static std::string g_spot_last, g_last_status;  // "" for none
// The replies kept for the state message, one per panel of the page that sends requests (interfaces.md, Section 13.1;
// ui_audit.md, IMP-2), each with its level (ok, warning or error), so that the page shows each under the panel whose
// button or field caused it and need not tell a refusal or a warning from its words: the Sweep panel's (Measure device,
// Cancel), each calibration step's row (its Measure and its sweep's end), the Calibration panel's own line (the
// replies to settings), the calibration sets' panel, and the spot mode's, kept in spot.message. The last reply of any
// panel stays in message and level, as before. Each is a GwReply tagged with the page whose request it answers, the
// end of a sweep with the page that started it (reply.h).
enum ImpPanel { PN_DEVICE, PN_THRU, PN_OPEN, PN_SHORT, PN_LOAD, PN_CALIBRATION, PN_SETS, PN_SPOT, PN_COUNT };
static const char* const kPanelKeys[PN_COUNT] = {"device", "thru", "open", "short", "load", "calibration", "sets",
                                                 "spot"};
static GwReply g_replies[PN_COUNT];
static std::string g_levels[PN_COUNT];
static GwReply g_message;
static std::string g_level;
static std::string g_sets;  // the calibration sets as listed (JSON text of an array)
static bool g_sets_listed;
static std::string g_err;  // the text of the error that stopped a handler (the Python code's exception)

// Thiele-Small parameter extraction state (Section 49; interfaces.md, Section 13.2):
// kept separate from state.impedance and broadcast as its own view-scoped "impedance_ts" message.
static TsConfig g_ts_cfg;
static bool g_ts_has_free = false, g_ts_has_loaded = false;
static TsSweep g_ts_free, g_ts_loaded;
static TsResult g_ts_res;
static std::string g_ts_msg;     // latest serialized "impedance_ts" JSON message
static std::string g_ts_note;    // panel message text
static std::string g_ts_level = "ok";
static double g_ts_computed_at = 0.0;

static ImpedanceHooks g_hooks;
static double (*g_clock)() = nullptr;
static std::string g_folder_override;

// The device's result in force, a sweep or an imported file (Section 169), and its run (0 for a file) and time.
static bool has_device_result() { return g_has_device || g_imported; }
static int64_t result_run() { return g_imported ? 0 : g_device_run; }
static double result_time() { return g_imported ? g_imp_t : g_device_t; }

static double now_s() {
    if (g_clock != nullptr) return g_clock();
    using namespace std::chrono;
    return duration_cast<duration<double>>(system_clock::now().time_since_epoch()).count();
}

static bool fail(const std::string& text) {
    g_err = text;
    return false;
}

// A reply of a panel, with its level; it is also the last reply of any panel (message and level).
static void say(ImpPanel panel, const std::string& text, const char* level = "ok") {
    g_replies[panel] = text;
    g_levels[panel] = level;
    g_message = text;
    g_level = level;
    G->state_dirty = true;
}

static bool is_series() { return g_cfg.mode == "series"; }

static int step_index(const std::string& s) {
    for (int i = 0; i < IMP_STEPS; ++i)
        if (s == kImpSteps[i]) return i;
    return -1;
}

// The panel of a role: the device's (the Sweep panel) or a step's row; `other` for any other text.
static ImpPanel role_panel(const std::string& role, ImpPanel other) {
    if (role == "device") return PN_DEVICE;
    const int i = step_index(role);
    return i >= 0 ? static_cast<ImpPanel>(PN_THRU + i) : other;
}

static std::string join(const std::vector<std::string>& v, const char* sep) {
    std::string out;
    for (size_t i = 0; i < v.size(); ++i) out += (i ? sep : "") + v[i];
    return out;
}

// ---- JSON helpers that follow Python ---------------------------------------------------------------------------------

static yyjson_val* oget(yyjson_val* o, const char* k) {
    return o != nullptr && yyjson_is_obj(o) ? yyjson_obj_get(o, k) : nullptr;
}

static bool vtruth(yyjson_val* v) {  // Python's bool() of a JSON value
    if (v == nullptr || yyjson_is_null(v)) return false;
    if (yyjson_is_bool(v)) return yyjson_get_bool(v);
    if (yyjson_is_num(v)) return yyjson_get_num(v) != 0.0;
    if (yyjson_is_str(v)) return yyjson_get_len(v) > 0;
    if (yyjson_is_arr(v)) return yyjson_arr_size(v) > 0;
    if (yyjson_is_obj(v)) return yyjson_obj_size(v) > 0;
    return false;
}

static bool mtruth(yyjson_mut_val* v) {
    if (v == nullptr || yyjson_mut_is_null(v)) return false;
    if (yyjson_mut_is_bool(v)) return yyjson_mut_get_bool(v);
    if (yyjson_mut_is_num(v)) return yyjson_mut_get_num(v) != 0.0;
    if (yyjson_mut_is_str(v)) return yyjson_mut_get_len(v) > 0;
    if (yyjson_mut_is_arr(v)) return yyjson_mut_arr_size(v) > 0;
    if (yyjson_mut_is_obj(v)) return yyjson_mut_obj_size(v) > 0;
    return false;
}

static bool vstr_is(yyjson_val* v, const char* s) {
    return v != nullptr && yyjson_is_str(v) && std::strcmp(yyjson_get_str(v), s) == 0;
}

// Python's == of two JSON values (None for a missing one; True == 1; ints and floats by value).
static bool py_eq(yyjson_val* a, yyjson_val* b) {
    bool an = a == nullptr || yyjson_is_null(a), bn = b == nullptr || yyjson_is_null(b);
    if (an || bn) return an && bn;
    bool anum = yyjson_is_num(a) || yyjson_is_bool(a), bnum = yyjson_is_num(b) || yyjson_is_bool(b);
    if (anum || bnum) {
        if (!(anum && bnum)) return false;
        double x = yyjson_is_bool(a) ? (yyjson_get_bool(a) ? 1.0 : 0.0) : yyjson_get_num(a);
        double y = yyjson_is_bool(b) ? (yyjson_get_bool(b) ? 1.0 : 0.0) : yyjson_get_num(b);
        return x == y;
    }
    if (yyjson_is_str(a) || yyjson_is_str(b))
        return yyjson_is_str(a) && yyjson_is_str(b) && yyjson_get_len(a) == yyjson_get_len(b) &&
               std::memcmp(yyjson_get_str(a), yyjson_get_str(b), yyjson_get_len(a)) == 0;
    if (yyjson_is_arr(a) && yyjson_is_arr(b)) {
        if (yyjson_arr_size(a) != yyjson_arr_size(b)) return false;
        for (size_t i = 0; i < yyjson_arr_size(a); ++i)
            if (!py_eq(yyjson_arr_get(a, i), yyjson_arr_get(b, i))) return false;
        return true;
    }
    if (yyjson_is_obj(a) && yyjson_is_obj(b)) {
        if (yyjson_obj_size(a) != yyjson_obj_size(b)) return false;
        yyjson_obj_iter it = yyjson_obj_iter_with(a);
        yyjson_val* k;
        while ((k = yyjson_obj_iter_next(&it)) != nullptr) {
            yyjson_val* bv = yyjson_obj_getn(b, yyjson_get_str(k), yyjson_get_len(k));
            if (bv == nullptr || !py_eq(yyjson_obj_iter_get_val(k), bv)) return false;
        }
        return true;
    }
    return false;
}

// ---- Python's json.dumps ----------------------------------------------------------------------------------------------

static void dump_str(const char* s, size_t n, std::string* out) {  // ensure_ascii, as json.dumps writes strings
    *out += '"';
    for (size_t i = 0; i < n;) {
        unsigned char c = static_cast<unsigned char>(s[i]);
        uint32_t cp = c;
        size_t len = 1;
        if (c >= 0xF0 && i + 3 < n) {
            cp = ((c & 0x07u) << 18) | ((s[i + 1] & 0x3Fu) << 12) | ((s[i + 2] & 0x3Fu) << 6) | (s[i + 3] & 0x3Fu);
            len = 4;
        } else if (c >= 0xE0 && i + 2 < n) {
            cp = ((c & 0x0Fu) << 12) | ((s[i + 1] & 0x3Fu) << 6) | (s[i + 2] & 0x3Fu);
            len = 3;
        } else if (c >= 0xC0 && i + 1 < n) {
            cp = ((c & 0x1Fu) << 6) | (s[i + 1] & 0x3Fu);
            len = 2;
        }
        i += len;
        char buf[16];
        if (cp == '"') {
            *out += "\\\"";
        } else if (cp == '\\') {
            *out += "\\\\";
        } else if (cp == '\n') {
            *out += "\\n";
        } else if (cp == '\r') {
            *out += "\\r";
        } else if (cp == '\t') {
            *out += "\\t";
        } else if (cp == '\b') {
            *out += "\\b";
        } else if (cp == '\f') {
            *out += "\\f";
        } else if (cp < 0x20 || cp > 0x7F) {
            if (cp >= 0x10000) {
                uint32_t v = cp - 0x10000;
                std::snprintf(buf, sizeof(buf), "\\u%04x\\u%04x", 0xD800 + (v >> 10), 0xDC00 + (v & 0x3FF));
            } else {
                std::snprintf(buf, sizeof(buf), "\\u%04x", cp);
            }
            *out += buf;
        } else {
            *out += static_cast<char>(cp);
        }
    }
    *out += '"';
}

// json.dumps(v, indent=indent), or with indent < 0 json.dumps(v) (", " and ": "). On Windows Path.write_text turns
// each newline into CRLF; `newline` is what one newline becomes.
static void py_dump(yyjson_mut_val* v, int indent, int level, const char* newline, std::string* out) {
    if (v == nullptr || yyjson_mut_is_null(v)) {
        *out += "null";
    } else if (yyjson_mut_is_bool(v)) {
        *out += yyjson_mut_get_bool(v) ? "true" : "false";
    } else if (yyjson_mut_is_uint(v)) {
        *out += std::to_string(yyjson_mut_get_uint(v));
    } else if (yyjson_mut_is_sint(v)) {
        *out += std::to_string(yyjson_mut_get_sint(v));
    } else if (yyjson_mut_is_real(v)) {
        double x = yyjson_mut_get_real(v);
        if (std::isnan(x)) *out += "NaN";
        else if (std::isinf(x)) *out += x < 0 ? "-Infinity" : "Infinity";
        else *out += py_float_repr(x);
    } else if (yyjson_mut_is_str(v)) {
        dump_str(yyjson_mut_get_str(v), yyjson_mut_get_len(v), out);
    } else if (yyjson_mut_is_arr(v) || yyjson_mut_is_obj(v)) {
        bool obj = yyjson_mut_is_obj(v);
        size_t n = obj ? yyjson_mut_obj_size(v) : yyjson_mut_arr_size(v);
        *out += obj ? '{' : '[';
        if (n == 0) {
            *out += obj ? '}' : ']';
            return;
        }
        std::string inner =
            indent >= 0 ? std::string(newline) + std::string(static_cast<size_t>(indent * (level + 1)), ' ') : "";
        const char* sep = indent >= 0 ? "," : ", ";
        size_t i = 0;
        if (obj) {
            yyjson_mut_obj_iter it = yyjson_mut_obj_iter_with(v);
            yyjson_mut_val* k;
            while ((k = yyjson_mut_obj_iter_next(&it)) != nullptr) {
                if (i++) *out += sep;
                *out += inner;
                dump_str(yyjson_mut_get_str(k), yyjson_mut_get_len(k), out);
                *out += ": ";
                py_dump(yyjson_mut_obj_iter_get_val(k), indent, level + 1, newline, out);
            }
        } else {
            yyjson_mut_arr_iter it = yyjson_mut_arr_iter_with(v);
            yyjson_mut_val* e;
            while ((e = yyjson_mut_arr_iter_next(&it)) != nullptr) {
                if (i++) *out += sep;
                *out += inner;
                py_dump(e, indent, level + 1, newline, out);
            }
        }
        if (indent >= 0) *out += std::string(newline) + std::string(static_cast<size_t>(indent * level), ' ');
        *out += obj ? '}' : ']';
    } else {
        *out += "null";
    }
}

static std::string dumps(yyjson_mut_val* v, int indent = -1, const char* newline = "\n") {
    std::string out;
    py_dump(v, indent, 0, newline, &out);
    return out;
}

// Python's str() of a JSON value (None, True, 48000, 48000.0, text as it is).
static std::string py_str(yyjson_val* v) {
    if (v == nullptr || yyjson_is_null(v)) return "None";
    if (yyjson_is_bool(v)) return yyjson_get_bool(v) ? "True" : "False";
    if (yyjson_is_uint(v)) return std::to_string(yyjson_get_uint(v));
    if (yyjson_is_sint(v)) return std::to_string(yyjson_get_sint(v));
    if (yyjson_is_real(v)) return py_float_repr(yyjson_get_real(v));
    if (yyjson_is_str(v)) return std::string(yyjson_get_str(v), yyjson_get_len(v));
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    std::string s = dumps(yyjson_val_mut_copy(d, v));
    yyjson_mut_doc_free(d);
    return s;
}

static std::string py_strip(const std::string& s) {  // str.strip(): whitespace off both ends
    auto ws = [](char c) { return c == ' ' || (c >= '\t' && c <= '\r') || (c >= '\x1c' && c <= '\x1f'); };
    size_t a = 0, b = s.size();
    while (a < b && ws(s[a])) ++a;
    while (b > a && ws(s[b - 1])) --b;
    return s.substr(a, b - a);
}

// A JSON text parsed into d (null if it does not parse).
static yyjson_mut_val* jparse(yyjson_mut_doc* d, const std::string& text) {
    yyjson_doc* doc = yyjson_read(text.data(), text.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
    if (doc == nullptr) return yyjson_mut_null(d);
    yyjson_mut_val* v = yyjson_val_mut_copy(d, yyjson_doc_get_root(doc));
    yyjson_doc_free(doc);
    return v;
}

// A float array as a JSON list, NaN and infinity as null (the Python code's _list).
static yyjson_mut_val* jlist(yyjson_mut_doc* d, const RVec& a) {
    yyjson_mut_val* arr = yyjson_mut_arr(d);
    for (double v : a) {
        if (std::isfinite(v)) yyjson_mut_arr_add_real(d, arr, v);
        else yyjson_mut_arr_add_null(d, arr);
    }
    return arr;
}

static yyjson_mut_val* jstrs(yyjson_mut_doc* d, const std::vector<std::string>& v) {
    yyjson_mut_val* arr = yyjson_mut_arr(d);
    for (const std::string& s : v) yyjson_mut_arr_add_strncpy(d, arr, s.data(), s.size());
    return arr;
}

static RVec re_of(const CVec& z) {
    RVec out(z.size());
    for (size_t i = 0; i < z.size(); ++i) out[i] = z[i].re;
    return out;
}

static RVec im_of(const CVec& z) {
    RVec out(z.size());
    for (size_t i = 0; i < z.size(); ++i) out[i] = z[i].im;
    return out;
}

static std::string num_json(double v) { return std::isfinite(v) ? py_float_repr(v) : "null"; }

// ---- settings ---------------------------------------------------------------------------------------------------------

static int64_t py_int(double x) {  // int() of a finite float: toward zero
    if (x >= 9.2e18) return INT64_MAX;
    if (x <= -9.2e18) return INT64_MIN;
    return static_cast<int64_t>(x);
}

static yyjson_mut_val* spec_json(yyjson_mut_doc* d, const ImpElement& s) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_num(d, o, "ohm", s.ohm);
    jset_str(d, o, "extra", s.extra);
    jset_num(d, o, "c_pf", s.c_pf);
    jset_num(d, o, "l_nh", s.l_nh);
    return o;
}

static std::string spec_text(const ImpElement& s) {
    std::string t = imp_ohm_text(s.ohm);
    if (s.extra == "c") t += " || " + pyfmt("%g", s.c_pf) + " pF";
    else if (s.extra == "l") t += " + " + pyfmt("%g", s.l_nh) + " nH";
    return t;
}

static ImpElement spec_of(yyjson_val* v) {  // a stored R (a JSON object) as an element
    ImpElement s;
    s.ohm = vnum(oget(v, "ohm"), kNaN);
    yyjson_val* e = oget(v, "extra");
    s.extra = e != nullptr && yyjson_is_str(e) ? yyjson_get_str(e) : "";
    s.c_pf = vnum(oget(v, "c_pf"), 0.0);
    s.l_nh = vnum(oget(v, "l_nh"), 0.0);
    return s;
}

// An entered R or load standard (Eq. 30): {"ohm", "extra": none | c | l, "c_pf", "l_nh"}.
static ImpElement spec_update(yyjson_val* m, const ImpElement& old) {
    if (m == nullptr || !yyjson_is_obj(m)) return old;
    ImpElement out = old;
    out.ohm = std::max(1e-3, vnum(oget(m, "ohm"), old.ohm));
    yyjson_val* e = oget(m, "extra");
    if (vstr_is(e, "none") || vstr_is(e, "c") || vstr_is(e, "l")) out.extra = yyjson_get_str(e);
    out.c_pf = std::max(0.0, vnum(oget(m, "c_pf"), old.c_pf));
    out.l_nh = std::max(0.0, vnum(oget(m, "l_nh"), old.l_nh));
    return out;
}

static void cfg_reset() {
    ImpCfg& c = g_cfg;
    c.mode = "series";
    c.u1 = 0;
    c.u2 = 1;
    c.input_type = "line";
    c.input_ohm = 0.0;
    c.outputs = 1;
    c.dbfs = -20.0;
    c.low_hz = 20.0;
    c.high_hz = 20000.0;
    c.points = 31;
    c.settle_ms = 70.0;
    c.dwell_ms = 240.0;
    c.r = ImpElement{100.0, "none", 0.0, 0.0};
    c.std_ = ImpElement{100.0, "none", 0.0, 0.0};
    for (bool& s : c.skip) s = false;
    c.interp = "linear";
    c.spot_hz = 1000.0;
    c.spot_tau = 0.1;
    c.set_name = "";
    c.set_comment = "";
    c.al = AutoLevelSettings{};
    c.al.hold = AL_HOLD_DIFFERENCE;
}

// The settings from a page message, or from a set's cfg (the Python code's _settings).
static void settings_apply(yyjson_val* m) {
    ImpCfg& c = g_cfg;
    yyjson_val* v = oget(m, "mode");
    if (vstr_is(v, "series") || vstr_is(v, "shunt")) c.mode = yyjson_get_str(v);
    if ((v = oget(m, "u1")) != nullptr) c.u1 = py_int(vnum(v, static_cast<double>(c.u1)));
    if ((v = oget(m, "u2")) != nullptr) c.u2 = py_int(vnum(v, static_cast<double>(c.u2)));
    if ((v = oget(m, "points")) != nullptr) c.points = py_int(vnum(v, static_cast<double>(c.points)));
    c.points = std::max<int64_t>(c.points, 2);  // any number above (plan Section 57)
    const std::string type_before = c.input_type;
    v = oget(m, "input_type");
    if (v != nullptr && yyjson_is_str(v) && imp_is_input_type(yyjson_get_str(v))) c.input_type = yyjson_get_str(v);
    // U2's resistance for Custom: a real number above 0, in ohms (impedance_plan.md, Section 8.3)
    if ((v = oget(m, "input_ohm")) != nullptr && yyjson_is_num(v)) {
        const double ohm = yyjson_get_num(v);
        if (std::isfinite(ohm) && ohm > 0.0) c.input_ohm = ohm;
    }
    // Custom chosen before any resistance was entered starts at the resistance of the type chosen before it
    if (c.input_type == "custom" && type_before != "custom" && !(c.input_ohm > 0.0))
        c.input_ohm = imp_input_ohm(type_before);
    if ((v = oget(m, "outputs")) != nullptr) {
        int64_t mask = py_int(vnum(v, static_cast<double>(c.outputs))) & 0xFFFFFFFFll;
        if (mask) c.outputs = mask;
    }
    struct Clamp {
        const char* key;
        double* val;
        double lo, hi;
    };
    // only the genuine bounds (plan Section 57): full scale, the 5 ms ramp a step's settle holds; the engine refuses a
    // frequency at or below 0 Hz or at Nyquist, a dwell at 0 and one too long for the rings
    constexpr double kInf = std::numeric_limits<double>::infinity();
    Clamp clamps[] = {{"dbfs", &c.dbfs, -kInf, 0.0},        {"low_hz", &c.low_hz, 0.0, kInf},
                      {"high_hz", &c.high_hz, 0.0, kInf},   {"settle_ms", &c.settle_ms, 5.0, kInf},
                      {"dwell_ms", &c.dwell_ms, 0.0, kInf}, {"spot_hz", &c.spot_hz, 0.0, kInf},
                      {"spot_tau", &c.spot_tau, 1e-3, 100.0}};
    for (const Clamp& k : clamps)
        if ((v = oget(m, k.key)) != nullptr) *k.val = std::min(std::max(vnum(v, *k.val), k.lo), k.hi);
    if ((v = oget(m, "r")) != nullptr) c.r = spec_update(v, c.r);
    if ((v = oget(m, "std")) != nullptr) c.std_ = spec_update(v, c.std_);
    v = oget(m, "skip");
    if (v != nullptr && yyjson_is_obj(v))
        for (int s = 0; s < IMP_STEPS; ++s) {
            yyjson_val* b = yyjson_obj_get(v, kImpSteps[s]);
            if (b != nullptr) c.skip[s] = vtruth(b);
        }
    v = oget(m, "interp");
    if (vstr_is(v, "linear") || vstr_is(v, "pchip")) c.interp = yyjson_get_str(v);
    // the automatic level: the fields given over the kept ones, taken all together only when valid (auto_level_msg.h)
    if ((v = oget(m, "auto_level")) != nullptr && yyjson_is_obj(v)) {
        AutoLevelSettings al = c.al;
        std::string err;
        if (auto_level_from_json(v, &al, &err)) c.al = al;
    }
}

// The settings as the state message carries them (full), or the part a calibration set keeps.
static yyjson_mut_val* cfg_json(yyjson_mut_doc* d, bool full) {
    const ImpCfg& c = g_cfg;
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_str(d, o, "mode", c.mode);
    jset_int(d, o, "u1", c.u1);
    jset_int(d, o, "u2", c.u2);
    jset_str(d, o, "input_type", c.input_type);
    if (c.input_ohm > 0.0) jset_num(d, o, "input_ohm", c.input_ohm);  // once entered (Section 8.3)
    jset_int(d, o, "outputs", c.outputs);
    jset_num(d, o, "dbfs", c.dbfs);
    jset_num(d, o, "low_hz", c.low_hz);
    jset_num(d, o, "high_hz", c.high_hz);
    jset_int(d, o, "points", c.points);
    jset_num(d, o, "settle_ms", c.settle_ms);
    jset_num(d, o, "dwell_ms", c.dwell_ms);
    jset_val(d, o, "r", spec_json(d, c.r));
    jset_val(d, o, "std", spec_json(d, c.std_));
    yyjson_mut_val* skip = yyjson_mut_obj(d);
    for (int s = 0; s < IMP_STEPS; ++s) jset_bool(d, skip, kImpSteps[s], c.skip[s]);
    jset_val(d, o, "skip", skip);
    jset_str(d, o, "interp", c.interp);
    jset_val(d, o, "auto_level", auto_level_json(d, c.al));
    if (full) {
        jset_num(d, o, "spot_hz", c.spot_hz);
        jset_num(d, o, "spot_tau", c.spot_tau);
        jset_str(d, o, "set_name", c.set_name);
        jset_str(d, o, "set_comment", c.set_comment);
    }
    return o;
}

// The settings a measurement belongs to (Section 5.7).
static yyjson_mut_val* settings_now(yyjson_mut_doc* d) {
    yyjson_mut_val* info = yyjson_mut_obj(d);
    gw_input_info(d, info);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_str(d, o, "mode", g_cfg.mode);
    jset_int(d, o, "u1", g_cfg.u1);
    jset_int(d, o, "u2", g_cfg.u2);
    jset_str(d, o, "input_type", g_cfg.input_type);
    // recorded with the measurement while it applies; the comparisons of settings take the type alone (Section 8.3)
    if (g_cfg.input_type == "custom") jset_num(d, o, "input_ohm", imp_input_ohm("custom", g_cfg.input_ohm));
    jset_val(d, o, "r", spec_json(d, g_cfg.r));
    jset_int(d, o, "outputs", g_cfg.outputs);
    jset_num(d, o, "dbfs", g_cfg.dbfs);
    jset_val(d, o, "sample_rate", jcopy(d, jget(info, "rate")));
    jset_val(d, o, "input_device", jcopy(d, jget(info, "device")));
    jset_val(d, o, "output_device", jcopy(d, jget(info, "output_device")));
    return o;
}

static std::string settings_now_text() {
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    std::string s = json_text(d, settings_now(d));
    yyjson_mut_doc_free(d);
    return s;
}

// A setting's value as the page words it (ui_audit.md, IMP-25): the sample rate with its unit ("44100 Hz"), U1's and
// U2's channel numbered from 1 ("U1 was input 1"), the input type by its name in the page's list ("Mic"), a missing
// value as "unknown".
static std::string setting_text(const std::string& k, yyjson_val* v) {
    if (v == nullptr || yyjson_is_null(v)) return "unknown";
    if (k == "sample_rate" && yyjson_is_num(v)) return pyfmt("%g", yyjson_get_num(v)) + " Hz";
    if ((k == "u1" || k == "u2") && yyjson_is_num(v)) return "input " + std::to_string(py_int(yyjson_get_num(v)) + 1);
    if (k == "input_type" && yyjson_is_str(v)) {
        const std::string t = py_str(v);
        if (t == "mic") return "Mic";
        if (t == "line") return "Line";
        if (t == "instrument") return "Instrument";
        if (t == "custom") return "Custom";
        return t;
    }
    return py_str(v);
}

// The differences of a step's settings from the present ones, as the page lists them.
static void differs(int step, const std::string& settings, yyjson_mut_doc* d, yyjson_mut_val* out) {
    std::string now = settings_now_text();
    yyjson_doc* da = yyjson_read(settings.data(), settings.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
    yyjson_doc* db = yyjson_read(now.data(), now.size(), 0);
    yyjson_val* a = da ? yyjson_doc_get_root(da) : nullptr;
    yyjson_val* b = db ? yyjson_doc_get_root(db) : nullptr;
    const char* const* keys = step == IMP_THRU ? kInterfaceKeys : kFixtureKeys;
    int n = step == IMP_THRU ? 5 : 7;
    for (int i = 0; i < n; ++i) {
        std::string k = keys[i];
        yyjson_val* av = oget(a, keys[i]);
        yyjson_val* bv = oget(b, keys[i]);
        std::string line;
        if (k == "r") {
            bool a_none = av == nullptr || yyjson_is_null(av);
            bool b_none = bv == nullptr || yyjson_is_null(bv);
            if (a_none || b_none || spec_text(spec_of(av)) != spec_text(spec_of(bv)))
                line = "R was " + (vtruth(av) ? spec_text(spec_of(av)) : std::string("unknown"));
        } else if (!py_eq(av, bv)) {
            line = std::string(key_name(k)) + " was " + setting_text(k, av);
        }
        if (!line.empty()) yyjson_mut_arr_add_strncpy(d, out, line.data(), line.size());
    }
    if (da) yyjson_doc_free(da);
    if (db) yyjson_doc_free(db);
}

static void device_differs(yyjson_mut_doc* d, yyjson_mut_val* out) {
    if (!g_has_device) return;
    std::string now = settings_now_text();
    const std::string& s = g_device.settings;
    yyjson_doc* da = yyjson_read(s.data(), s.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
    yyjson_doc* db = yyjson_read(now.data(), now.size(), 0);
    yyjson_val* a = da ? yyjson_doc_get_root(da) : nullptr;
    yyjson_val* b = db ? yyjson_doc_get_root(db) : nullptr;
    static const char* const keys[] = {"sample_rate", "mode", "u1", "u2", "input_type"};
    for (const char* k : keys) {
        yyjson_val* av = oget(a, k);
        if (py_eq(av, oget(b, k))) continue;
        std::string line = std::string(key_name(k)) + " was " + setting_text(k, av);
        yyjson_mut_arr_add_strncpy(d, out, line.data(), line.size());
    }
    if (da) yyjson_doc_free(da);
    if (db) yyjson_doc_free(db);
}

// The steps that enter the correction: measured and not skipped.
static std::vector<std::string> used_steps() {
    std::vector<std::string> out;
    for (int s = 0; s < IMP_STEPS; ++s)
        if (!g_cfg.skip[s] && g_has[s]) out.push_back(kImpSteps[s]);
    return out;
}

// ---- the calibration sets' folder (Section 8.2) ----------------------------------------------------------------------

static std::filesystem::path fs_path(const std::string& utf8) {
    return std::filesystem::path(std::u8string(utf8.begin(), utf8.end()));
}

// A file's name without its folder, for the replies (UTF-8).
static std::string path_name(const std::string& path) {
    const std::u8string name = fs_path(path).filename().u8string();
    return std::string(name.begin(), name.end());
}

static std::string sets_folder() {
    return (g_folder_override.empty() ? record_folder() : g_folder_override) + "/impedance_sets";
}

// A set's file, or false for a name that is not allowed: letters, digits, spaces, dots, dashes and underscores, up to
// 60 characters, not starting or ending with a space or a dot (the Python code's NAME_RE, whose $ also lets one final
// newline through).
static bool set_path(const std::string& name, std::string* path) {
    std::string core = name;
    if (!core.empty() && core.back() == '\n') core.pop_back();
    bool ok = !core.empty() && core.size() <= 60;
    for (char ch : core)
        if (!(std::isalnum(static_cast<unsigned char>(ch)) || ch == '.' || ch == '_' || ch == ' ' || ch == '-'))
            ok = false;
    if (ok && (name.front() == ' ' || name.front() == '.' || name.back() == ' ' || name.back() == '.')) ok = false;
    if (!ok) return fail("a name of letters, digits, spaces, dots, dashes and underscores, up to 60 characters");
    *path = sets_folder() + "/" + name + ".json";
    return true;
}

// The file errors name the file, never its whole path, the system's error number or a library's text (ui_audit.md,
// IMP-28): the sets' folder is the data folder's impedance_sets.
static bool read_file(const std::string& path, std::string* out) {
    std::ifstream in(fs_path(path), std::ios::binary);
    if (!in) return fail("the file " + path_name(path) + " could not be read");
    std::ostringstream ss;
    ss << in.rdbuf();
    *out = ss.str();
    return true;
}

static bool write_text(const std::string& path, const std::string& text) {
    std::error_code ec;
    std::filesystem::create_directories(fs_path(path).parent_path(), ec);
    std::ofstream out(fs_path(path), std::ios::binary | std::ios::trunc);
    if (!out) return fail("the file " + path_name(path) + " could not be written in the data folder");
    out << text;
    out.close();
    if (!out) return fail("the file " + path_name(path) + " could not be written in full");
    return true;
}

#ifdef _WIN32
static const char* const kFileNewline = "\r\n";  // Path.write_text's newline on Windows
#else
static const char* const kFileNewline = "\n";
#endif

#ifdef _WIN32  // file names compared without case on Windows only
static std::string lower(std::string s) {
    for (char& ch : s) ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
    return s;
}
#endif

static std::string u8(const std::filesystem::path& p) {
    std::u8string u = p.u8string();
    return std::string(u.begin(), u.end());
}

static void list_sets() {
    std::vector<std::filesystem::path> files;
    std::error_code ec;
    std::filesystem::directory_iterator it(fs_path(sets_folder()), ec);
    if (!ec) {
        for (; it != std::filesystem::directory_iterator(); it.increment(ec)) {
            if (ec) break;
            std::string fname = u8(it->path().filename());
#ifdef _WIN32
            std::string ext = fname.size() >= 5 ? lower(fname.substr(fname.size() - 5)) : "";  // glob ignores case
#else
            std::string ext = fname.size() >= 5 ? fname.substr(fname.size() - 5) : "";
#endif
            if (ext == ".json") files.push_back(it->path());
        }
    }
    // sorted as pathlib sorts paths: without regard to case on Windows
    std::sort(files.begin(), files.end(), [](const std::filesystem::path& a, const std::filesystem::path& b) {
#ifdef _WIN32
        return lower(u8(a)) < lower(u8(b));
#else
        return u8(a) < u8(b);
#endif
    });
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* out = yyjson_mut_arr(d);
    for (const std::filesystem::path& p : files) {
        std::ifstream in(p, std::ios::binary);
        if (!in) continue;
        std::ostringstream ss;
        ss << in.rdbuf();
        std::string text = ss.str();
        yyjson_doc* doc = yyjson_read(text.data(), text.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
        if (doc == nullptr) continue;
        yyjson_val* r = yyjson_doc_get_root(doc);
        if (!yyjson_is_obj(r) || !vstr_is(oget(r, "format"), kSetFormat)) {
            yyjson_doc_free(doc);
            continue;
        }
        yyjson_mut_val* e = yyjson_mut_obj(d);
        jset_str(d, e, "name", u8(p.stem()));
        yyjson_val* comment = oget(r, "comment");
        jset_val(d, e, "comment", comment ? jcopy_imm(d, comment) : yyjson_mut_str(d, ""));
        jset_val(d, e, "saved_at", jcopy_imm(d, oget(r, "saved_at")));
        jset_val(d, e, "mode", jcopy_imm(d, oget(oget(r, "cfg"), "mode")));
        std::vector<std::string> steps;
        yyjson_val* st = oget(r, "steps");
        for (int s = 0; s < IMP_STEPS; ++s)
            if (vtruth(oget(st, kImpSteps[s]))) steps.push_back(kImpSteps[s]);
        jset_val(d, e, "steps", jstrs(d, steps));
        yyjson_mut_arr_append(out, e);
        yyjson_doc_free(doc);
    }
    g_sets = json_text(d, out);
    yyjson_mut_doc_free(d);
    g_sets_listed = true;
}

// ---- the correction ----------------------------------------------------------------------------------------------------

static ImpResult correct_with(const RVec& f, const CVec& h_m, std::vector<std::string>* used_out) {
    std::vector<std::string> used = used_steps();
    const ImpStep* steps[IMP_STEPS];
    ImpStep st[IMP_STEPS];
    for (int s = 0; s < IMP_STEPS; ++s) {
        steps[s] = nullptr;
        if (std::find(used.begin(), used.end(), kImpSteps[s]) != used.end()) {
            st[s].f = g_steps[s].f;
            st[s].h = g_steps[s].h;
            steps[s] = &st[s];
        }
    }
    if (used_out) *used_out = used;
    return imp_correct(is_series(), f, h_m, steps, g_cfg.r, g_cfg.std_, g_cfg.input_type, g_cfg.interp == "pchip",
                       g_cfg.input_ohm);
}

// Each measured step's parameter at 1 kHz (Table 2), and the checks of Section 5.7, with the steps in use.
static bool step_findings() {
    bool any = false;
    for (int s = 0; s < IMP_STEPS; ++s)
        if (g_has[s]) {
            g_steps[s].found.clear();
            g_steps[s].check.clear();
            any = true;
        }
    if (!any) return true;
    std::vector<std::string> used;
    ImpResult res = correct_with(RVec{1000.0}, CVec{cx(1.0)}, &used);
    const double pi = 3.141592653589793, w = 2 * pi * 1000.0;
    const char* deg = "\xC2\xB0";
    std::string found[IMP_STEPS];
    Cx h_thru = res.h_thru[0];
    if (cabs(h_thru) == 0.0) return fail("the thru's ratio is 0; measure the thru again");  // its gain in dB: log10(0)
    found[IMP_THRU] = "gain ratio " + pyfmt("%+.3f", 20 * std::log10(cabs(h_thru))) + " dB, phase " +
                      pyfmt("%+.3f", std::atan2(h_thru.im, h_thru.re) * (180.0 / pi)) + deg;
    Cx y = res.p.y[0];
    const char* name = is_series() ? "Y_sh" : "Y_p";
    found[IMP_OPEN] = std::string(name) + ": " + (y.re > 0 ? imp_ohm_text(1 / y.re) : std::string("no conductance")) +
                      " in parallel with " + pyfmt("%.4g", y.im / w * 1e12) + " pF";
    Cx zl = res.p.z_l[0];
    found[IMP_SHORT] = "Z_L: " + imp_ohm_text(zl.re) + " with " + pyfmt("%.4g", zl.im / w * 1e9) + " nH";
    Cx rp = res.p.r_eff[0];
    found[IMP_LOAD] =
        "R': " + imp_ohm_text(cabs(rp)) + " at " + pyfmt("%+.3f", std::atan2(rp.im, rp.re) * (180.0 / pi)) + deg;
    auto in_used = [&](const char* s) { return std::find(used.begin(), used.end(), s) != used.end(); };
    bool not_physical = !in_used("thru") && in_used("load");
    for (const std::string& s : used) {
        int i = step_index(s);
        g_steps[i].found = found[i] + (!not_physical || s == "thru" ? " at 1 kHz"
                                                                    : " at 1 kHz (not physical: the thru is skipped)");
    }
    // the checks over each step's own range
    RVec fg;
    for (int s = 0; s < IMP_STEPS; ++s)
        if (g_has[s])
            for (double v : g_steps[s].f)
                if (std::isfinite(v) && v > 0) fg.push_back(v);
    std::sort(fg.begin(), fg.end());
    fg.erase(std::unique(fg.begin(), fg.end()), fg.end());
    if (!fg.empty() && !not_physical) {
        std::vector<std::string> used_g;
        ImpResult res_g = correct_with(fg, CVec(fg.size(), cx(1.0)), &used_g);
        bool measured[IMP_STEPS];
        for (int s = 0; s < IMP_STEPS; ++s)
            measured[s] = std::find(used_g.begin(), used_g.end(), kImpSteps[s]) != used_g.end();
        std::string checks[IMP_STEPS];
        imp_step_checks(is_series(), res_g, g_cfg.r, g_cfg.input_type, measured, checks, g_cfg.input_ohm);
        for (int s = 0; s < IMP_STEPS; ++s)
            if (!checks[s].empty()) g_steps[s].check = checks[s];
    }
    return true;
}

static void send_result(int page) {  // page < 0: every page that shows the view; 0: none
    std::string msg = g_result.empty() ? std::string("{\"type\":\"impedance_result\",\"f\":[]}") : g_result;
    if (page < 0) send_view(V_IMPEDANCE, msg, false);
    else if (page > 0) send_page(page, msg, false);
}

static yyjson_mut_val* flag_names_json(yyjson_mut_doc* d) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    for (int b = 0; b < IMP_FLAG_COUNT; ++b) jset_str(d, o, std::to_string(1 << b).c_str(), kImpFlagNames[b]);
    return o;
}

static double settings_rate(const std::string& settings) {  // a measurement's settings' sample rate, 0 when none
    double rate = 0.0;
    yyjson_doc* sd = yyjson_read(settings.data(), settings.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
    if (sd) {
        yyjson_val* r = oget(yyjson_doc_get_root(sd), "sample_rate");
        if (r != nullptr && yyjson_is_num(r)) rate = yyjson_get_num(r);
        yyjson_doc_free(sd);
    }
    return rate;
}

static double device_rate() { return settings_rate(g_device.settings); }  // the device's sweep's, 0 when none

// The impedance_result message of a sweep f, h, coh of run `run`, measured at t (rate: its sample rate, for the band
// edge's flag): the impedance corrected with the calibration in force and everything the page draws. partial marks the
// points so far of a sweep that still measures (impedance_plan.md, Section 9.6); arrays, when given, takes what the CSV
// and the Files page's trace keep; drive, each point's stimulus level under the automatic level (empty without it),
// goes into the message as drive_dbfs for the page's readouts (framework_plan.md, Section 143.8).
static std::string result_message(int64_t run, double t, const RVec& f, const CVec& h, const RVec& coh, double rate,
                                  bool partial, double dwell_ms, double dwell_max_ms, ResultArrays* arrays,
                                  const RVec& drive) {
    std::vector<std::string> used;
    ImpResult res = correct_with(f, h, &used);
    std::vector<int64_t> bits = imp_flags(is_series(), f, res, g_cfg.r.ohm, &coh, rate, kImpLimits);
    ImpRep rep = imp_representations(f, res.z);
    std::vector<std::string> skipped;
    for (int s = 0; s < IMP_STEPS; ++s)
        if (std::find(used.begin(), used.end(), kImpSteps[s]) == used.end()) skipped.push_back(kImpSteps[s]);
    if (arrays != nullptr) {
        arrays->f = f;
        arrays->z = res.z;
        arrays->h = h;
        arrays->coh = coh;
        arrays->flags = bits;
        arrays->used = used;
        arrays->skipped = skipped;
    }
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* m = yyjson_mut_obj(d);
    jset_str(d, m, "type", "impedance_result");
    jset_int(d, m, "run", run);
    jset_num(d, m, "measured_at", t);
    // the run's shortest and longest point's dwell, for the result bar (impedance_plan.md, Section 9.8); left out when
    // not known
    if (dwell_ms >= 0.0) {
        jset_num(d, m, "dwell_ms", dwell_ms);
        jset_num(d, m, "dwell_max_ms", std::max(dwell_max_ms, dwell_ms));
    }
    jset_str(d, m, "mode", g_cfg.mode);
    jset_val(d, m, "r", spec_json(d, g_cfg.r));
    jset_val(d, m, "std", spec_json(d, g_cfg.std_));
    jset_val(d, m, "used", jstrs(d, used));
    jset_val(d, m, "skipped", jstrs(d, skipped));
    jset_str(d, m, "set_name", g_cfg.set_name);
    jset_val(d, m, "f", jlist(d, f));
    jset_val(d, m, "z_re", jlist(d, re_of(res.z)));
    jset_val(d, m, "z_im", jlist(d, im_of(res.z)));
    jset_val(d, m, "raw_re", jlist(d, re_of(res.z_raw)));
    jset_val(d, m, "raw_im", jlist(d, im_of(res.z_raw)));
    jset_val(d, m, "coherence", jlist(d, coh));
    if (!drive.empty() && drive.size() == f.size()) jset_val(d, m, "drive_dbfs", jlist(d, drive));
    yyjson_mut_val* fl = yyjson_mut_arr(d);
    for (int64_t b : bits) yyjson_mut_arr_add_sint(d, fl, b);
    jset_val(d, m, "flags", fl);
    jset_val(d, m, "h_re", jlist(d, re_of(h)));
    jset_val(d, m, "h_im", jlist(d, im_of(h)));
    yyjson_mut_val* ro = yyjson_mut_obj(d);
    for (int k = 0; k < IMP_REP_COUNT; ++k) jset_val(d, ro, kImpRepNames[k], jlist(d, rep.v[k]));
    jset_val(d, m, "rep", ro);
    yyjson_mut_val* po = yyjson_mut_obj(d);
    jset_val(d, po, "r_eff_re", jlist(d, re_of(res.p.r_eff)));
    jset_val(d, po, "r_eff_im", jlist(d, im_of(res.p.r_eff)));
    jset_val(d, po, "y_re", jlist(d, re_of(res.p.y)));
    jset_val(d, po, "y_im", jlist(d, im_of(res.p.y)));
    jset_val(d, po, "z_l_re", jlist(d, re_of(res.p.z_l)));
    jset_val(d, po, "z_l_im", jlist(d, im_of(res.p.z_l)));
    jset_val(d, po, "h_thru_re", jlist(d, re_of(res.h_thru)));
    jset_val(d, po, "h_thru_im", jlist(d, im_of(res.h_thru)));
    jset_val(d, m, "params", po);
    jset_val(d, m, "flag_names", flag_names_json(d));
    if (partial) jset_bool(d, m, "partial", true);  // left out of a complete sweep's message
    std::string text = json_text(d, m);
    yyjson_mut_doc_free(d);
    return text;
}

// The impedance_result message of the imported ZMA file (framework_plan.md, Section 169): the impedance as the file
// gives it, its representations and the flags its values show (imp_import_flags), with "imported" naming the file, run
// 0, the time it was imported, and no step used; what only a measurement has (the measured ratio, the coherence, the
// uncorrected impedance and the fixture's parameters) as lists of nulls of the same length, so that the page and the
// files find every row they expect.
static std::string imported_result_message(ResultArrays* arrays) {
    const RVec& f = g_imp_f;
    const CVec& z = g_imp_z;
    const size_t n = f.size();
    const CVec none(n, cx(kNaN, kNaN));
    const RVec none_r(n, kNaN);
    std::vector<int64_t> bits = imp_import_flags(z);
    ImpRep rep = imp_representations(f, z);
    if (arrays != nullptr) {
        arrays->f = f;
        arrays->z = z;
        arrays->h = none;
        arrays->coh = none_r;
        arrays->flags = bits;
        arrays->used.clear();
        arrays->skipped.clear();
    }
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* m = yyjson_mut_obj(d);
    jset_str(d, m, "type", "impedance_result");
    jset_int(d, m, "run", 0);
    jset_num(d, m, "measured_at", g_imp_t);
    yyjson_mut_val* imp = yyjson_mut_obj(d);
    jset_str(d, imp, "name", g_imp_name);
    jset_int(d, imp, "points", static_cast<int64_t>(n));
    jset_val(d, m, "imported", imp);
    jset_str(d, m, "mode", g_cfg.mode);
    jset_val(d, m, "r", spec_json(d, g_cfg.r));
    jset_val(d, m, "std", spec_json(d, g_cfg.std_));
    jset_val(d, m, "used", yyjson_mut_arr(d));
    jset_val(d, m, "skipped", yyjson_mut_arr(d));
    jset_str(d, m, "set_name", "");
    jset_val(d, m, "f", jlist(d, f));
    jset_val(d, m, "z_re", jlist(d, re_of(z)));
    jset_val(d, m, "z_im", jlist(d, im_of(z)));
    jset_val(d, m, "raw_re", jlist(d, none_r));
    jset_val(d, m, "raw_im", jlist(d, none_r));
    jset_val(d, m, "coherence", jlist(d, none_r));
    yyjson_mut_val* fl = yyjson_mut_arr(d);
    for (int64_t b : bits) yyjson_mut_arr_add_sint(d, fl, b);
    jset_val(d, m, "flags", fl);
    jset_val(d, m, "h_re", jlist(d, none_r));
    jset_val(d, m, "h_im", jlist(d, none_r));
    yyjson_mut_val* ro = yyjson_mut_obj(d);
    for (int k = 0; k < IMP_REP_COUNT; ++k) jset_val(d, ro, kImpRepNames[k], jlist(d, rep.v[k]));
    jset_val(d, m, "rep", ro);
    yyjson_mut_val* po = yyjson_mut_obj(d);
    for (const char* k : {"r_eff_re", "r_eff_im", "y_re", "y_im", "z_l_re", "z_l_im", "h_thru_re", "h_thru_im"})
        jset_val(d, po, k, jlist(d, none_r));
    jset_val(d, m, "params", po);
    jset_val(d, m, "flag_names", flag_names_json(d));
    std::string text = json_text(d, m);
    yyjson_mut_doc_free(d);
    return text;
}

static bool recompute() {
    if (!step_findings()) return false;
    if (g_imported) {
        g_result = imported_result_message(&g_arrays);
        g_has_arrays = true;
    } else if (!g_has_device) {
        g_result.clear();
        g_has_arrays = false;
    } else {
        g_result = result_message(g_device_run, g_device_t, g_device.f, g_device.h, g_device.coh, device_rate(), false,
                                  g_device.dwell_ms, g_device.dwell_max_ms, &g_arrays, g_device.drive);
        g_has_arrays = true;
    }
    send_result(-1);
    G->state_dirty = true;
    return true;
}

// ---- the stepped sine ------------------------------------------------------------------------------------------------

static void gw_message(const std::string& text) {  // a page message handled by the core, as from no page
    Msg m;
    if (!msg_parse(text.data(), text.size(), &m)) return;
    m.page = 0;
    std::string kind = mstr(&m, "type", "");
    gw_handle(kind.c_str(), &m);
    msg_free(&m);
}

static const char* fra_phase() { return g_hooks.fra_phase ? g_hooks.fra_phase() : "idle"; }

static bool fra_busy() {
    const std::string ph = fra_phase();
    return ph == "aligning" || ph == "measuring" || ph == "analyzing";
}

// The warning of other sources on the driven outputs in this page's words (ui_audit.md, IMP-3): the generator's
// warning for the FRA (gen_fra_warning: "Output 1 also plays Source 2: the response contains it.", worded as the FRA
// page's note, GEN-23 and SWP-21) keeps its outputs and signals and says what they mean for the impedance ("…: the
// impedance measured includes it."); a text without that ending is passed on as it is.
static std::string own_warning(const std::string& fra) {
    static const std::string kSays = ": the response contains ";
    const size_t a = fra.rfind(kSays);
    if (a == std::string::npos) return fra;
    return fra.substr(0, a) + ": the impedance measured includes " + fra.substr(a + kSays.size());
}

static bool measure(yyjson_val* role_v) {
    std::string role = role_v != nullptr && yyjson_is_str(role_v) ? yyjson_get_str(role_v) : "";
    bool known = false;
    for (const char* r : kRoles) known = known || role == r;
    if (!known) return fail("no such step");
    const ImpPanel panel = role_panel(role, PN_DEVICE);  // the reply goes to the row or panel of the step asked for
    if (g_spot_on) {
        say(panel, "Stop the spot measurement first: it plays the tone on the fixture.", "error");
        return true;
    }
    // One frequency-response run at a time: a run in progress by the FRA's phase as last polled (the impulse
    // response's analysis included) is not replaced, whether the FRA page started it or this page did.
    if (fra_busy()) {
        say(panel, g_pending ? "A sweep is running: wait for it or cancel it first." :
                               "The FRA page's measurement holds the engine.", "error");
        return true;
    }
    if (g_cfg.u1 == g_cfg.u2) {
        say(panel, "U1 and U2 must be different inputs.", "error");
        return true;
    }
    if (g_cfg.low_hz >= g_cfg.high_hz) {
        say(panel, "The stop frequency must be above the start frequency.", "error");
        return true;
    }
    uint32_t mask = static_cast<uint32_t>(g_cfg.outputs & 0xFFFFFFFFll);
    int64_t lowest = -1;
    for (int b = 0; b < 32; ++b)
        if (mask >> b & 1u) {
            lowest = b;
            break;
        }
    uint64_t packed_u = (static_cast<uint64_t>(mask) << 32) | static_cast<uint64_t>(lowest);
    int64_t packed = static_cast<int64_t>(packed_u);
    std::vector<double> args = {g_cfg.low_hz, g_cfg.high_hz, g_cfg.dbfs, g_cfg.settle_ms / 1000, g_cfg.dwell_ms / 1000,
                                0.0};
    // input 1 of the fixture (U1) is the stepped sine's reference, U2 its response: H1 = U2/U1 (Section 8)
    std::vector<int64_t> iargs = {g_cfg.points, packed, g_cfg.u2, g_cfg.u1};
    // the automatic level: code 22 right before the start, which takes it; the run's level is then the start's
    // (framework_plan.md, Section 143.7)
    if (g_cfg.al.on) {
        const AutoLevelSettings& al = g_cfg.al;
        args[2] = al.start_dbfs;
        CmdResult a = gw_cmd_v(CMD_FRA_AUTO_LEVEL, 0,
                               {al.target_dbfs, al.band_db, al.ceiling_dbfs, al.other_ceiling_dbfs, al.start_dbfs},
                               {1, static_cast<int64_t>(al.hold), static_cast<int64_t>(al.tries), 0}, "", 2.0);
        if (!cmd_ok(&a)) {
            say(panel, a.result_code == 5 ? std::string("This engine has no auto level.")
                                          : std::string("The auto level was refused: ") + a.reply,
                "error");
            return true;
        }
    }
    CmdResult r = gw_cmd_v(CMD_FRA_START, 0, args, iargs, "", 2.0);
    if (cmd_ok(&r)) {
        g_pending = true;
        g_pending_run = static_cast<int64_t>(r.results[0]);
        g_started_runs.push_back(g_pending_run);
        if (g_started_runs.size() > 32) g_started_runs.erase(g_started_runs.begin());
        g_pending_role = role;
        g_pending_settings = settings_now_text();
        g_pending_u1 = g_cfg.u1;
        g_pending_u2 = g_cfg.u2;
        g_pending_page = gw_origin();
        gw_message("{\"type\":\"fra_outputs\",\"mask\":" + std::to_string(mask) + "}");
        std::string warning = own_warning(g_hooks.fra_warning ? g_hooks.fra_warning(mask) : std::string());
        std::string what = role == "device" ? "the device" : "the " + role;
        const std::string started =
            "Measuring " + what + ": " + std::to_string(static_cast<int64_t>(r.results[1])) + " steps.";
        if (warning.empty()) {
            say(panel, started);
        } else {
            // Other signals on the driven outputs (ui_audit.md, IMP-3): the panel keeps the warning alone, at the level
            // warning, so that it is what the step's row or the Sweep panel shows for the whole run, apart from the
            // page's own progress text; the last reply keeps the whole text, as before.
            say(panel, warning, "warning");
            g_message = started + " " + warning;
        }
    } else {
        say(panel, std::string("The sweep was refused: ") + r.reply, "error");
    }
    return true;
}

void impedance_on_fra_status(const std::string& status_json) {
    yyjson_doc* doc = yyjson_read(status_json.data(), status_json.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
    if (doc == nullptr) return;
    yyjson_val* st = yyjson_doc_get_root(doc);
    if (!yyjson_is_obj(st)) {
        yyjson_doc_free(doc);
        return;
    }
    bool had = g_pending;
    std::string p_role = g_pending_role;
    yyjson_val* run = oget(st, "run");
    yyjson_val* phase = oget(st, "phase");
    std::string run_text = std::to_string(g_pending_run);
    yyjson_doc* rd = yyjson_read(run_text.data(), run_text.size(), 0);
    bool same_run = had && py_eq(run, yyjson_doc_get_root(rd));
    yyjson_doc_free(rd);
    if (same_run && (vstr_is(phase, "failed") || vstr_is(phase, "cancelled"))) {
        g_pending = false;
        const GwOrigin origin(g_pending_page);  // the run's end answers the page that started it
        yyjson_val* msg = oget(st, "message");
        std::string ph = yyjson_get_str(phase);
        say(role_panel(p_role, PN_DEVICE),  // the row or panel of the step it measured
            "The " + p_role + " sweep " + ph + ": " + (msg ? py_str(msg) : std::string()),
            ph == "failed" ? "error" : "ok");
    }
    // dict(status, type="impedance_status", role=...): the status's fields in their order, the type replaced
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* m = yyjson_mut_obj(d);
    bool type_set = false;
    yyjson_obj_iter it = yyjson_obj_iter_with(st);
    yyjson_val* k;
    while ((k = yyjson_obj_iter_next(&it)) != nullptr) {
        std::string key(yyjson_get_str(k), yyjson_get_len(k));
        if (key == "role") continue;
        if (key == "type") {
            jset_str(d, m, "type", "impedance_status");
            type_set = true;
        } else {
            jset_val(d, m, key.c_str(), jcopy_imm(d, yyjson_obj_iter_get_val(k)));
        }
    }
    if (!type_set) jset_str(d, m, "type", "impedance_status");
    if (same_run) jset_str(d, m, "role", p_role);
    else jset_null(d, m, "role");
    g_last_status = json_text(d, m);
    yyjson_mut_doc_free(d);
    yyjson_doc_free(doc);
    send_view(V_IMPEDANCE, g_last_status, false);
}

void impedance_on_fra_result(int64_t run, const std::vector<std::vector<double>>& rows, int64_t reference,
                             int64_t response, double dwell_ms, double dwell_max_ms) {
    if (!g_pending || run != g_pending_run) return;
    g_pending = false;
    const GwOrigin origin(g_pending_page);  // the run's result answers the page that started it
    const ImpPanel panel = role_panel(g_pending_role, PN_DEVICE);  // and goes to the row or panel of its step
    if (reference != g_pending_u1 || response != g_pending_u2) {
        say(panel, "The result's inputs are not the ones asked for; it was not used.", "error");
        return;
    }
    Reading reading;
    imp_from_fra_rows(rows, &reading.f, &reading.h, &reading.coh);
    double t = now_s();
    reading.measured_at = py_float_repr(t);
    reading.settings = g_pending_settings;
    reading.run = std::to_string(run);
    reading.dwell_ms = dwell_ms;
    reading.dwell_max_ms = dwell_max_ms;
    reading.drive = drive_of(rows);
    std::string role = g_pending_role;
    if (role == "device") {
        g_device = reading;
        g_device_t = t;
        g_device_run = run;
        g_has_device = true;
        g_imported = false;  // the device's sweep replaces an imported ZMA file (Section 169)
        int64_t missing = 0;
        for (const Cx& h : reading.h)
            if (!cfinite(h)) ++missing;
        // points without a value: a warning (the page shows it), not a plain confirmation
        say(panel,
            "The device's sweep is in (run " + std::to_string(run) + ")" +
                (missing ? "; " + std::to_string(missing) + " points had too little signal." : std::string(".")),
            missing ? "warning" : "ok");
    } else {
        int i = step_index(role);
        int other = role == "open" ? IMP_SHORT : role == "short" ? IMP_OPEN : -1;
        if (other >= 0 && g_has[other]) {
            yyjson_doc* od = yyjson_read(g_steps[other].settings.data(), g_steps[other].settings.size(),
                                         YYJSON_READ_ALLOW_INF_AND_NAN);
            bool same_mode = od != nullptr && vstr_is(oget(yyjson_doc_get_root(od), "mode"), g_cfg.mode.c_str());
            if (od) yyjson_doc_free(od);
            if (same_mode) {
                const CVec& ho = role == "open" ? reading.h : g_steps[IMP_OPEN].h;
                const CVec& hs = role == "open" ? g_steps[IMP_SHORT].h : reading.h;
                std::string reason = imp_swap_check(is_series(), ho, hs);
                if (!reason.empty()) {  // Section 5.6: refused, with the reason
                    say(panel, "The " + role + " was refused: " + reason, "error");
                    recompute();
                    return;
                }
            }
        }
        g_steps[i] = reading;
        g_has[i] = true;
        g_cfg.skip[i] = false;
        say(panel, "The " + role + " is in (run " + std::to_string(run) + ").");
    }
    recompute();
}

void impedance_on_fra_partial(int64_t run, const std::vector<std::vector<double>>& rows, int64_t reference,
                              int64_t response, double dwell_ms, double dwell_max_ms) {
    // the device's sweep only, and only the run this page started with the inputs it asked for (Section 9.6)
    if (!g_pending || run != g_pending_run || g_pending_role != "device") return;
    if (reference != g_pending_u1 || response != g_pending_u2) return;
    RVec f, coh;
    CVec h;
    imp_from_fra_rows(rows, &f, &h, &coh);
    if (f.empty()) return;
    g_partial_last = result_message(run, now_s(), f, h, coh, settings_rate(g_pending_settings), true, dwell_ms,
                                    dwell_max_ms, nullptr, drive_of(rows));
    send_view(V_IMPEDANCE, g_partial_last, false);
}

// ---- the spot mode: two lock-in demodulators and the tone (Section 8, item 2) ----------------------------------------

static yyjson_mut_val* lockin_demod(int j) {
    yyjson_mut_val* ds = jget(jget(G->store.root, "lockin"), "demods");
    return ds != nullptr && yyjson_mut_is_arr(ds) ? yyjson_mut_arr_get(ds, static_cast<size_t>(j)) : nullptr;
}

static bool demod_on(int j) { return mtruth(jget(lockin_demod(j), "on")); }

static std::string tone_text(const char* key) {  // a field of the tone's settings (gateway.py, self.tone) as text
    const GenTone* t = gen_tone_data(0);  // the generator part keeps the tone (generator.h)
    if (t == nullptr) return "";
    if (std::strcmp(key, "message") == 0) return t->message;
    return "";
}

static void spot_unsettled_add(int64_t from, int64_t to) {
    if (to <= from) return;
    g_spot_unsettled.emplace_back(from, to);
    if (g_spot_unsettled.size() > 4096) g_spot_unsettled.erase(g_spot_unsettled.begin());
}

// a spot run begins: its unsettled span starts after the newest index of the run before it
static void spot_run_begin() {
    g_spot_from = g_spot_newest == INT64_MIN ? INT64_MIN : g_spot_newest + 1;
    g_spot_settled_seen = false;
}

bool impedance_spot_frame_kept(int64_t index) {
    for (const auto& s : g_spot_unsettled)
        if (index >= s.first && index < s.second) return false;
    return true;
}

static void spot_stop(bool quiet) {
    // a run stopped before it settled: every reading it gave is left out
    if (g_spot_on && !g_spot_settled_seen && g_spot_newest != INT64_MIN) spot_unsettled_add(g_spot_from, g_spot_newest + 1);
    g_spot_settled_seen = true;
    for (int j : kSpotDemods)
        if (demod_on(j)) gw_message("{\"type\":\"lockin\",\"action\":\"off\",\"index\":" + std::to_string(j) + "}");
    if (gen_tone_on() && !g_spot_tone_was_on) gw_message("{\"type\":\"tone\",\"on\":false}");
    g_spot_on = false;
    if (!quiet) say(PN_SPOT, "Spot measurement stopped.");
}

static void spot_start() {
    if (g_pending || fra_busy()) {
        say(PN_SPOT, g_pending ? "A sweep is running: wait for it or cancel it first." :
                                 "The FRA page's measurement holds the engine.", "error");
        return;
    }
    if (g_cfg.u1 == g_cfg.u2) {
        say(PN_SPOT, "U1 and U2 must be different inputs.", "error");
        return;
    }
    g_spot_tone_was_on = gen_tone_on();
    gw_message("{\"type\":\"tone\",\"freq_hz\":" + num_json(g_cfg.spot_hz) + ",\"dbfs\":" + num_json(g_cfg.dbfs) +
               ",\"channels\":" + std::to_string(g_cfg.outputs) + ",\"lock_fft_bin\":false,\"on\":true}");
    if (!gen_tone_on()) {
        say(PN_SPOT, "The tone did not start: " + tone_text("message"), "error");
        return;
    }
    int j_h = kSpotDemods[0], j_u1 = kSpotDemods[1];
    auto base = [&]() {
        return std::string("\"input\":\"single\",\"ref\":\"generator\",\"ref_index\":0,\"harmonic\":1,"
                           "\"phase_deg\":0.0,\"poles\":4,\"tau\":") +
               num_json(g_cfg.spot_tau) + ",\"periods\":0";
    };
    gw_message("{\"type\":\"lockin\",\"action\":\"set\",\"index\":" + std::to_string(j_u1) + ",\"settings\":{" +
               base() + ",\"a\":" + std::to_string(g_cfg.u1) + ",\"ratio_to\":-1}}");
    if (demod_on(j_u1))
        gw_message("{\"type\":\"lockin\",\"action\":\"set\",\"index\":" + std::to_string(j_h) + ",\"settings\":{" +
                   base() + ",\"a\":" + std::to_string(g_cfg.u2) + ",\"ratio_to\":" + std::to_string(j_u1) + "}}");
    if (demod_on(j_h) && demod_on(j_u1)) {
        // Which demodulators measure, on which tone, is in the Spot panel's bubble; the spot's reply is the plain
        // confirmation (ui_audit.md, IMP-17).
        spot_run_begin();
        g_spot_on = true;
        g_spot_last.clear();
        say(PN_SPOT, "Spot measurement started.");
    } else {
        yyjson_mut_val* li = jget(G->store.root, "lockin");
        yyjson_mut_val* msg = jget(jget(li, "messages"), "demod");
        if (msg == nullptr) msg = jget(li, "message");
        const std::string refusal = msg != nullptr && yyjson_mut_is_str(msg) ? yyjson_mut_get_str(msg) : "";
        say(PN_SPOT, "The lock-in refused the spot measurement: " + refusal, "error");
        spot_stop(true);
    }
}

// A lock-in snapshot: with the spot mode on, the ratio U2/U1 of demodulator 7 corrected as a sweep point.
void impedance_on_lockin(yyjson_mut_val* snap) {
    if (!g_spot_on || snap == nullptr) return;
    yyjson_mut_val* ds = jget(snap, "demods");
    yyjson_mut_val* d = ds != nullptr && yyjson_mut_is_arr(ds) ? yyjson_mut_arr_get(ds, kSpotDemods[0]) : nullptr;
    if (d == nullptr || !mtruth(jget(d, "enabled"))) return;
    // the run's readings until its first settled one are marked for the history's spot CSV (Section 9.4)
    const int64_t index = jint(d, "index", -1);
    const bool settled = mtruth(jget(d, "settled"));
    if (index >= 0) {
        if (!g_spot_settled_seen && settled) {
            spot_unsettled_add(g_spot_from, index);
            g_spot_settled_seen = true;
        }
        g_spot_newest = index;
    }
    double f = jnum(d, "ref_hz", kNaN);
    Cx h_now = cx(jnum(d, "x", kNaN), jnum(d, "y", kNaN));
    Cx h_mean = cx(jnum(d, "mean_x", kNaN), jnum(d, "mean_y", kNaN));
    double sd = std::hypot(jnum(d, "std_x", kNaN), jnum(d, "std_y", kNaN));
    RVec fa = {f, f};
    std::vector<std::string> used;
    ImpResult res = correct_with(fa, CVec{h_now, h_mean}, &used);
    const CVec& z = res.z;
    // the spread of Z from the spread of the ratio, to first order: |dZ/dH_m| times the ratio's standard deviation
    double eps = std::max(cabs(h_mean), 1e-12) * 1e-6;
    Cx z_eps = correct_with(RVec{f}, CVec{h_mean + cx(eps)}, nullptr).z[0];
    double dzdh = cabs((z_eps - z[1]) / cx(eps));
    ImpRep rep = imp_representations(fa, z);
    yyjson_mut_doc* md = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* info = yyjson_mut_obj(md);
    gw_input_info(md, info);
    double rate = jnum(info, "rate", 0.0);
    std::vector<int64_t> bits = imp_flags(is_series(), fa, res, g_cfg.r.ohm, nullptr, rate, kImpLimits);
    yyjson_mut_val* m = yyjson_mut_obj(md);
    jset_str(md, m, "type", "impedance_spot");
    jset_val(md, m, "freq_hz", jcopy(md, jget(d, "ref_hz")));
    jset_val(md, m, "settled", jcopy(md, jget(d, "settled")));
    jset_val(md, m, "overload", jcopy(md, jget(d, "overload")));
    jset_val(md, m, "ref_missing", jcopy(md, jget(d, "ref_missing")));
    yyjson_mut_val* now = yyjson_mut_obj(md);
    yyjson_mut_val* mean = yyjson_mut_obj(md);
    for (int k = 0; k < IMP_REP_COUNT; ++k) {
        jset_num_or_null(md, now, kImpRepNames[k], rep.v[k][0]);
        jset_num_or_null(md, mean, kImpRepNames[k], rep.v[k][1]);
    }
    jset_val(md, m, "now", now);
    jset_val(md, m, "mean", mean);
    if (cfinite(z[0])) {
        jset_num(md, m, "z_re", z[0].re);
        jset_num(md, m, "z_im", z[0].im);
    } else {
        jset_null(md, m, "z_re");
        jset_null(md, m, "z_im");
    }
    jset_num_or_null(md, m, "spread_ohm", dzdh * sd);
    jset_val(md, m, "window_s", jcopy(md, jget(jget(G->store.root, "lockin"), "stats_window")));
    jset_int(md, m, "flags", bits[1]);
    jset_val(md, m, "used", jstrs(md, used));
    jset_num(md, m, "time", now_s());
    g_spot_last = json_text(md, m);
    yyjson_mut_doc_free(md);
    send_view(V_IMPEDANCE, g_spot_last, false);
}

// ---- calibration sets (Section 8.2) ----------------------------------------------------------------------------------

static yyjson_mut_val* set_record(yyjson_mut_doc* d, const std::string& name, const std::string& comment) {
    yyjson_mut_val* steps = yyjson_mut_obj(d);
    for (int s = 0; s < IMP_STEPS; ++s) {
        if (!g_has[s]) {
            jset_null(d, steps, kImpSteps[s]);
            continue;
        }
        const Reading& r = g_steps[s];
        yyjson_mut_val* o = yyjson_mut_obj(d);
        jset_val(d, o, "f", jlist(d, r.f));
        jset_val(d, o, "re", jlist(d, re_of(r.h)));
        jset_val(d, o, "im", jlist(d, im_of(r.h)));
        jset_val(d, o, "coherence", jlist(d, r.coh));
        jset_val(d, o, "measured_at", jparse(d, r.measured_at));
        jset_val(d, o, "settings", jparse(d, r.settings));
        jset_val(d, o, "run", jparse(d, r.run));
        jset_val(d, steps, kImpSteps[s], o);
    }
    yyjson_mut_val* rec = yyjson_mut_obj(d);
    jset_str(d, rec, "format", kSetFormat);
    jset_int(d, rec, "version", kSetVersion);
    jset_str(d, rec, "name", name);
    jset_str(d, rec, "comment", comment);
    jset_num(d, rec, "saved_at", now_s());
    jset_val(d, rec, "settings", settings_now(d));
    jset_val(d, rec, "cfg", cfg_json(d, false));
    jset_val(d, rec, "steps", steps);
    return rec;
}

static bool set_save(const std::string& name, const std::string& comment) {
    std::string path;
    if (!set_path(name, &path)) return false;
    bool any = false;
    for (bool h : g_has) any = any || h;
    if (!any) return fail("no step has been measured");
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    std::string text = dumps(set_record(d, name, comment), 1, kFileNewline);
    yyjson_mut_doc_free(d);
    if (!write_text(path, text)) return false;
    g_cfg.set_name = name;
    g_cfg.set_comment = comment;
    list_sets();
    say(PN_SETS, "Saved the fixture calibration set " + name + ".");
    return true;
}

// A JSON list of numbers as floats (None as NaN), as np.array([...], float) makes it.
static bool float_list(yyjson_val* v, const char* key, RVec* out) {
    if (v == nullptr) return fail(std::string("'") + key + "'");
    if (!yyjson_is_arr(v)) return fail("the " + std::string(key) + " values are not a list");
    out->clear();
    yyjson_arr_iter it = yyjson_arr_iter_with(v);
    yyjson_val* e;
    while ((e = yyjson_arr_iter_next(&it)) != nullptr) {
        if (yyjson_is_null(e)) {
            out->push_back(kNaN);
        } else if (yyjson_is_bool(e)) {
            out->push_back(yyjson_get_bool(e) ? 1.0 : 0.0);
        } else if (yyjson_is_num(e)) {
            out->push_back(yyjson_get_num(e));
        } else if (yyjson_is_str(e)) {
            const char* s = yyjson_get_str(e);
            char* end = nullptr;
            double x = std::strtod(s, &end);
            if (end == s || *end != 0) return fail("a value in the file is not a number: '" + std::string(s) + "'");
            out->push_back(x);
        } else {
            return fail("a value in the file is not a number");
        }
    }
    return true;
}

static std::string val_text(yyjson_val* v) {  // a value of a read document as JSON text ("null" when missing)
    if (v == nullptr) return "null";
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    std::string s = json_text(d, yyjson_val_mut_copy(d, v));
    yyjson_mut_doc_free(d);
    return s;
}

// A set's cfg and steps applied (the Python code's _apply): the steps up to an incomplete one are replaced, as in the
// Python code, where the exception stops the loop.
static bool apply_set(yyjson_val* d, bool keep_thru) {
    if (!yyjson_is_obj(d) || !vstr_is(oget(d, "format"), kSetFormat) ||
        py_int(vnum(oget(d, "version"), 0.0)) > kSetVersion)
        return fail("not a fixture calibration set of this program");
    settings_apply(oget(d, "cfg"));
    yyjson_val* steps = oget(d, "steps");
    for (int s = 0; s < IMP_STEPS; ++s) {
        if (s == IMP_THRU && keep_thru) continue;
        yyjson_val* r = oget(steps, kImpSteps[s]);
        if (!vtruth(r)) {
            g_has[s] = false;
            g_steps[s] = Reading();
            continue;
        }
        RVec f, re, im, coh;
        if (!float_list(oget(r, "f"), "f", &f)) return false;
        if (!float_list(oget(r, "re"), "re", &re)) return false;
        if (!float_list(oget(r, "im"), "im", &im)) return false;
        yyjson_val* c = oget(r, "coherence");
        if (vtruth(c)) {
            if (!float_list(c, "coherence", &coh)) return false;
        } else {
            coh.assign(f.size(), kNaN);
        }
        if (!(f.size() == re.size() && re.size() == im.size()))
            return fail("the " + std::string(kImpSteps[s]) + " reading is incomplete");
        Reading rd;
        rd.f = f;
        rd.h.resize(f.size());
        for (size_t i = 0; i < f.size(); ++i) rd.h[i] = cx(re[i]) + cx(0.0, 1.0) * cx(im[i]);  // re_ + 1j * im_
        rd.coh = coh;
        rd.measured_at = val_text(oget(r, "measured_at"));
        yyjson_val* st = oget(r, "settings");
        rd.settings = vtruth(st) && yyjson_is_obj(st) ? val_text(st) : "{}";
        rd.run = val_text(oget(r, "run"));
        g_steps[s] = rd;
        g_has[s] = true;
    }
    return true;
}

static bool set_load(const std::string& name, bool keep_thru) {
    std::string path, text;
    if (!set_path(name, &path)) return false;
    std::error_code missing;
    if (!std::filesystem::exists(fs_path(path), missing)) return fail("there is no saved set " + name);
    if (!read_file(path, &text)) return false;
    yyjson_doc* doc = yyjson_read(text.data(), text.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
    if (doc == nullptr) return fail("the file is not JSON");
    yyjson_val* d = yyjson_doc_get_root(doc);
    bool ok = apply_set(d, keep_thru);
    if (ok) {
        g_cfg.set_name = name;
        yyjson_val* c = oget(d, "comment");
        g_cfg.set_comment = c == nullptr ? "" : py_str(c);
        say(PN_SETS, "Loaded the fixture calibration set " + name + (keep_thru ? ", keeping the present thru." : ".") +
                         " Settings that differ from the present ones are marked at each step.");
    }
    yyjson_doc_free(doc);
    return ok;
}

static bool set_delete(const std::string& name) {
    std::string path;
    if (!set_path(name, &path)) return false;
    std::error_code ec;
    if (!std::filesystem::remove(fs_path(path), ec))
        return fail(ec ? "the file " + path_name(path) + " could not be removed" : "there is no saved set " + name);
    list_sets();
    say(PN_SETS, "Deleted the fixture calibration set " + name + ".");
    return true;
}

static bool set_import(yyjson_val* data, std::string name) {
    if (data == nullptr || !yyjson_is_obj(data) || !vstr_is(oget(data, "format"), kSetFormat))
        return fail("the file is not a fixture calibration set of this program");
    if (name.empty()) {
        yyjson_val* n = oget(data, "name");
        name = n == nullptr ? "" : py_str(n);
    }
    if (name.empty()) name = "imported";
    std::string base = name, path;
    int k = 2;
    for (;;) {
        if (!set_path(name, &path)) return false;
        std::error_code ec;
        if (!std::filesystem::exists(fs_path(path), ec)) break;
        name = base + "-" + std::to_string(k++);
    }
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* copy = yyjson_val_mut_copy(d, data);
    yyjson_mut_val* nv = yyjson_mut_strncpy(d, name.data(), name.size());
    if (yyjson_mut_obj_get(copy, "name") != nullptr) yyjson_mut_obj_replace(copy, yyjson_mut_str(d, "name"), nv);
    else yyjson_mut_obj_add_val(d, copy, "name", nv);
    std::string text = dumps(copy, 1, kFileNewline);
    yyjson_mut_doc_free(d);
    if (!write_text(path, text)) return false;
    list_sets();
    say(PN_SETS, "Imported the fixture calibration set as " + name + "; load it to use it.");
    return true;
}

// ---- a ZMA file imported as the device's result (framework_plan.md, Section 169; interfaces.md, Section 13.1) ---------

// The file's name as the page gave it, made fit for a CSV header line and a message: its last path component, control
// characters dropped, 200 bytes at most, "imported.zma" when nothing is left.
static std::string import_name(const std::string& given) {
    std::string name = given;
    const size_t slash = name.find_last_of("/\\");
    if (slash != std::string::npos) name = name.substr(slash + 1);
    std::string out;
    for (char c : name)
        if (static_cast<unsigned char>(c) >= 0x20 && c != 0x7f) out += c;
    out = py_strip(out);
    if (out.size() > 200) {
        size_t cut = 200;
        while (cut > 0 && (static_cast<unsigned char>(out[cut]) & 0xC0) == 0x80) --cut;  // not inside a UTF-8 character
        out.resize(cut);
    }
    return out.empty() ? std::string("imported.zma") : out;
}

// {action:"device_import", text, name}: the ZMA file's text read by imp_zma_parse becomes the device's result in place
// of its sweep, until the device's next sweep or Clear; refused while the device is being swept, so that the sweep's
// result does not replace the file the moment after it was imported.
static bool device_import(yyjson_val* textv, const std::string& given) {
    if (g_pending && g_pending_role == "device")
        return fail("the device is being swept; wait for its sweep or cancel it");
    if (textv == nullptr || !yyjson_is_str(textv)) return fail("the page sent no file text");
    RVec f;
    CVec z;
    std::string why;
    if (!imp_zma_parse(std::string(yyjson_get_str(textv), yyjson_get_len(textv)), &f, &z, &why)) return fail(why);
    g_imp_f = std::move(f);
    g_imp_z = std::move(z);
    g_imp_name = import_name(given);
    g_imp_t = now_s();
    g_imported = true;
    g_has_device = false;  // the file stands in place of the device's sweep
    g_device = Reading();
    if (!recompute()) return false;
    const size_t n = g_imp_f.size();
    say(PN_DEVICE, "Imported " + g_imp_name + ": " + std::to_string(n) + " points, " + pyfmt("%g", g_imp_f.front()) +
                       " to " + pyfmt("%g", g_imp_f.back()) + " Hz, shown as the device's result until its next sweep.");
    return true;
}

// ---- the Files page's table (framework_plan.md, Section 97) --------------------------------------------------------

void impedance_sets_listing(yyjson_mut_doc* d, yyjson_mut_val* arr) {
    struct Found {
        std::filesystem::path path;
        uint64_t bytes;
        double mtime;
    };
    std::vector<Found> files;
    std::error_code ec;
    for (std::filesystem::directory_iterator it(fs_path(sets_folder()), ec), end; !ec && it != end; it.increment(ec)) {
        std::error_code e2;
        const std::string fname = u8(it->path().filename());
#ifdef _WIN32
        const std::string ext = fname.size() >= 5 ? lower(fname.substr(fname.size() - 5)) : "";
#else
        const std::string ext = fname.size() >= 5 ? fname.substr(fname.size() - 5) : "";
#endif
        if (ext != ".json" || !it->is_regular_file(e2)) continue;
        const uint64_t bytes = it->file_size(e2);
        const auto modified = it->last_write_time(e2);
        if (e2) continue;
        files.push_back({it->path(), bytes, fs_time_seconds(modified)});
    }
    // sorted as list_sets sorts them: without regard to case on Windows
    std::sort(files.begin(), files.end(), [](const Found& a, const Found& b) {
#ifdef _WIN32
        return lower(u8(a.path)) < lower(u8(b.path));
#else
        return u8(a.path) < u8(b.path);
#endif
    });
    for (const Found& f : files) {
        std::ifstream in(f.path, std::ios::binary);
        if (!in) continue;
        std::ostringstream ss;
        ss << in.rdbuf();
        const std::string text = ss.str();
        yyjson_doc* doc = yyjson_read(text.data(), text.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
        if (doc == nullptr) continue;
        yyjson_val* r = yyjson_doc_get_root(doc);
        if (!yyjson_is_obj(r) || !vstr_is(oget(r, "format"), kSetFormat)) {
            yyjson_doc_free(doc);
            continue;
        }
        yyjson_mut_val* e = yyjson_mut_arr_add_obj(d, arr);
        jset_str(d, e, "file", u8(f.path.filename()));
        jset_str(d, e, "name", u8(f.path.stem()));
        yyjson_val* comment = oget(r, "comment");
        jset_val(d, e, "comment", comment ? jcopy_imm(d, comment) : yyjson_mut_str(d, ""));
        jset_val(d, e, "saved_at", jcopy_imm(d, oget(r, "saved_at")));
        std::vector<std::string> steps;
        yyjson_val* st = oget(r, "steps");
        for (int s = 0; s < IMP_STEPS; ++s)
            if (vtruth(oget(st, kImpSteps[s]))) steps.push_back(kImpSteps[s]);
        jset_val(d, e, "steps", jstrs(d, steps));
        yyjson_mut_obj_add_uint(d, e, "bytes", f.bytes);
        yyjson_mut_obj_add_real(d, e, "mtime", f.mtime);
        yyjson_doc_free(doc);
    }
}

bool impedance_upload_check(const std::string& stem, const std::string& text, std::string* why) {
    std::string path;
    if (stem.empty() || stem.back() == '\n' || !set_path(stem, &path)) {
        *why = "a set's name is letters, digits, spaces, dots, dashes and underscores, up to 60 characters, not "
               "beginning or ending with a space or a dot";
        return false;
    }
    yyjson_doc* doc = yyjson_read(text.data(), text.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
    yyjson_val* r = doc ? yyjson_doc_get_root(doc) : nullptr;
    const bool is_set = r && yyjson_is_obj(r) && vstr_is(oget(r, "format"), kSetFormat);
    const bool readable = is_set && py_int(vnum(oget(r, "version"), 0.0)) <= kSetVersion;
    if (doc) yyjson_doc_free(doc);
    if (!readable) {
        *why = is_set ? "it is a fixture calibration set of a later version of the program"
                      : "it is not a fixture calibration set of this program";
        return false;
    }
    return true;
}

void impedance_sets_changed() {
    g_sets_listed = false;  // the state lists the sets again (impedance_state)
    G->state_dirty = true;
}

// ---- the result as files ----------------------------------------------------------------------------------------------

// A measurement's time as two header lines, in the written time's form (interfaces.md, Section 37.1): "KEY: <ISO
// 8601 local time with its UTC offset>" and "KEY_unix: <Unix seconds>", so that a reader takes the Unix seconds
// without parsing the ISO text.
static std::vector<std::string> measured_lines(const std::string& key, double t) {
    return {key + ": " + csv_time_iso(t), key + "_unix: " + csv_time_unix(t)};
}

static std::string local_time(double t, const char* fmt) {
    std::time_t tt = static_cast<std::time_t>(std::floor(t));
    std::tm tmv;
#ifdef _WIN32
    localtime_s(&tmv, &tt);
#else
    localtime_r(&tt, &tmv);
#endif
    char buf[64];
    std::strftime(buf, sizeof(buf), fmt, &tmv);
    return buf;
}

static std::vector<std::string> header_lines() {
    const ResultArrays& a = g_arrays;
    const ImpCfg& c = g_cfg;
    std::string flags;
    for (int b = 0; b < IMP_FLAG_COUNT; ++b)
        flags += (b ? "; " : "") + std::to_string(1 << b) + "=" + kImpFlagNames[b];
    std::string used = join(a.used, ", "), skipped = join(a.skipped, ", ");
    if (g_imported) {  // a ZMA file (Section 169): its impedance as written, no correction applied, nothing measured
        std::vector<std::string> out = {
            "impedance imported from " + g_imp_name + " (a ZMA file: |Z| and phase; no calibration applied, no "
            "coherence or measured ratio)",
            "flags: " + flags};
        for (const std::string& line : measured_lines("imported", g_imp_t)) out.push_back(line);
        for (const std::string& line : csv_time_lines(csv_time_now(), std::nan(""))) out.push_back(line);
        return out;
    }
    std::vector<std::string> out = {
        "impedance sweep, run " + std::to_string(g_device_run),
        "mode: " + c.mode + "; R: " + spec_text(c.r) + "; load standard: " + spec_text(c.std_) + "; U2's type: " +
            c.input_type +
            (c.input_type == "custom" ? " " + imp_ohm_text(imp_input_ohm("custom", c.input_ohm)) : std::string()) +
            "; U1 input " + std::to_string(c.u1 + 1) + ", U2 input " + std::to_string(c.u2 + 1),
        "calibration set: " + (c.set_name.empty() ? std::string("(not saved)") : c.set_name) + "; steps used: " +
            (used.empty() ? std::string("none") : used) + "; skipped: " + (skipped.empty() ? std::string("none") : skipped),
        "interpolation: " + c.interp + "; flags: " + flags};
    // when it was measured and when the file is written, each as ISO 8601 and as Unix seconds (interfaces.md,
    // Section 37); a sweep over frequency has no time zero
    for (const std::string& line : measured_lines("measured", g_device_t)) out.push_back(line);
    for (const std::string& line : csv_time_lines(csv_time_now(), std::nan(""))) out.push_back(line);
    return out;
}

bool impedance_csv(std::string* text) {
    if (!g_has_arrays || !has_device_result()) return false;
    const ResultArrays& a = g_arrays;
    *text = imp_csv_text(a.f, a.z, a.h, &a.coh, a.flags, header_lines());
    return true;
}

bool impedance_zma(std::string* text) {
    if (!g_has_arrays) return false;
    *text = imp_zma_text(g_arrays.f, g_arrays.z);
    return true;
}

bool impedance_has_result() { return g_has_arrays; }

// ---- Thiele-Small parameter extraction (Section 49; interfaces.md, Section 13.2) -------------------------------------

static yyjson_mut_val* ts_sweep_summary(yyjson_mut_doc* d, bool have, const TsSweep& sw) {
    if (!have || sw.f.empty()) return yyjson_mut_null(d);
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_int(d, o, "run", sw.run);
    if (!sw.imported.empty()) jset_str(d, o, "imported", sw.imported);  // a ZMA file's name (Section 169)
    jset_num(d, o, "measured_at", sw.measured_at);
    jset_int(d, o, "points", static_cast<int64_t>(sw.f.size()));
    jset_num_or_null(d, o, "f_lo", imp_nanmin(sw.f));
    jset_num_or_null(d, o, "f_hi", imp_nanmax(sw.f));
    return o;
}

static yyjson_mut_val* ts_cfg_json(yyjson_mut_doc* d) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_str(d, o, "method", g_ts_cfg.method);
    jset_str(d, o, "fit_mode", g_ts_cfg.fit_mode);
    jset_num_or_null(d, o, "re_ohm", g_ts_cfg.re_ohm > 0.0 ? g_ts_cfg.re_ohm : kNaN);
    jset_num_or_null(d, o, "diameter_mm", g_ts_cfg.diameter_mm > 0.0 ? g_ts_cfg.diameter_mm : kNaN);
    jset_num_or_null(d, o, "sd_cm2", g_ts_cfg.sd_cm2 > 0.0 ? g_ts_cfg.sd_cm2 : kNaN);
    jset_num_or_null(d, o, "added_mass_g", g_ts_cfg.added_mass_g > 0.0 ? g_ts_cfg.added_mass_g : kNaN);
    jset_num_or_null(d, o, "box_volume_l", g_ts_cfg.box_volume_l > 0.0 ? g_ts_cfg.box_volume_l : kNaN);
    return o;
}

yyjson_mut_val* impedance_ts_settings(yyjson_mut_doc* d) { return ts_cfg_json(d); }

static RVec abs_of(const CVec& z) {
    RVec out(z.size());
    for (size_t i = 0; i < z.size(); ++i) out[i] = cfinite(z[i]) ? cabs(z[i]) : kNaN;
    return out;
}

static RVec phase_deg_of(const CVec& z) {
    static constexpr double kRadToDeg = 180.0 / 3.14159265358979323846;
    RVec out(z.size());
    for (size_t i = 0; i < z.size(); ++i)
        out[i] = cfinite(z[i]) ? std::atan2(z[i].im, z[i].re) * kRadToDeg : kNaN;
    return out;
}

static std::string ts_build_message() {
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* m = yyjson_mut_obj(d);
    jset_str(d, m, "type", "impedance_ts");
    jset_val(d, m, "cfg", ts_cfg_json(d));
    jset_val(d, m, "free", ts_sweep_summary(d, g_ts_has_free, g_ts_free));
    jset_val(d, m, "loaded", ts_sweep_summary(d, g_ts_has_loaded, g_ts_loaded));
    if (g_ts_res.ok) {
        const TsSweepFit& f = g_ts_res.free_fit;
        yyjson_mut_val* r = yyjson_mut_obj(d);
        jset_bool(d, r, "ok", true);
        jset_int(d, r, "tier", g_ts_res.tier);
        jset_str(d, r, "method_used", g_ts_res.method_used);
        jset_str(d, r, "fit_used", f.fit_used);
        jset_str(d, r, "re_source", f.re_source);
        jset_bool(d, r, "used_lr2", f.used_lr2);
        jset_num_or_null(d, r, "rms_error_pct", f.rms_error_pct);
        jset_num_or_null(d, r, "re_ohm", f.re_ohm);
        jset_num_or_null(d, r, "fs_hz", f.fs_hz);
        jset_num_or_null(d, r, "zmax_ohm", f.zmax_ohm);
        jset_num_or_null(d, r, "r0", f.r0);
        jset_num_or_null(d, r, "f1_hz", f.f1_hz);
        jset_num_or_null(d, r, "f2_hz", f.f2_hz);
        jset_num_or_null(d, r, "qms", f.qms);
        jset_num_or_null(d, r, "qes", f.qes);
        jset_num_or_null(d, r, "qts", f.qts);
        jset_num_or_null(d, r, "le_mh", f.le_mh);
        jset_num_or_null(d, r, "le_1k_mh", f.le_1k_mh);
        jset_num_or_null(d, r, "le_10k_mh", f.le_10k_mh);
        jset_num_or_null(d, r, "r2_ohm", f.r2_ohm);
        jset_num_or_null(d, r, "l2_mh", f.l2_mh);
        jset_num_or_null(d, r, "ebp_hz", g_ts_res.ebp_hz);
        if (g_ts_res.has_loaded && g_ts_res.loaded_fit.ok) {
            const TsSweepFit& l = g_ts_res.loaded_fit;
            jset_num_or_null(d, r, "fs_loaded_hz", l.fs_hz);
            jset_num_or_null(d, r, "zmax_loaded_ohm", l.zmax_ohm);
            jset_num_or_null(d, r, "qms_loaded", l.qms);
            jset_num_or_null(d, r, "qes_loaded", l.qes);
            jset_num_or_null(d, r, "qts_loaded", l.qts);
            jset_num_or_null(d, r, "compliance_shift_pct", g_ts_res.compliance_shift_pct);
            jset_val(d, r, "fit_loaded_f", jlist(d, l.fit_f));
            jset_val(d, r, "fit_loaded_abs", jlist(d, abs_of(l.fit_z)));
            jset_val(d, r, "fit_loaded_phase_deg", jlist(d, phase_deg_of(l.fit_z)));
        } else {
            jset_null(d, r, "fs_loaded_hz");
            jset_null(d, r, "zmax_loaded_ohm");
            jset_null(d, r, "qms_loaded");
            jset_null(d, r, "qes_loaded");
            jset_null(d, r, "qts_loaded");
            jset_null(d, r, "compliance_shift_pct");
        }
        jset_num_or_null(d, r, "sd_cm2", g_ts_res.sd_cm2);
        jset_num_or_null(d, r, "mms_g", g_ts_res.mms_g);
        jset_num_or_null(d, r, "cms_mm_per_n", g_ts_res.cms_mm_per_n);
        jset_num_or_null(d, r, "rms_kg_per_s", g_ts_res.rms_kg_per_s);
        jset_num_or_null(d, r, "vas_l", g_ts_res.vas_l);
        jset_num_or_null(d, r, "bl_tm", g_ts_res.bl_tm);
        jset_num_or_null(d, r, "eta0_pct", g_ts_res.eta0_pct);
        jset_num_or_null(d, r, "spl_1w_db", g_ts_res.spl_1w_db);
        jset_num_or_null(d, r, "spl_283v_db", g_ts_res.spl_283v_db);
        jset_val(d, r, "warnings", jstrs(d, g_ts_res.warnings));
        jset_val(d, r, "fit_f", jlist(d, f.fit_f));
        jset_val(d, r, "fit_abs", jlist(d, abs_of(f.fit_z)));
        jset_val(d, r, "fit_phase_deg", jlist(d, phase_deg_of(f.fit_z)));
        jset_val(d, m, "result", r);
    } else {
        jset_null(d, m, "result");
    }
    jset_str(d, m, "message", g_ts_note);
    jset_str(d, m, "level", g_ts_level);
    std::string text = json_text(d, m);
    yyjson_mut_doc_free(d);
    return text;
}

static void send_ts(int page) {
    if (g_ts_msg.empty()) g_ts_msg = ts_build_message();
    if (page < 0) send_view(V_IMPEDANCE, g_ts_msg, false);
    else if (page > 0) send_page(page, g_ts_msg, false);
}

static void ts_recompute(const std::string& override_note = "", const char* override_level = nullptr) {
    if (g_ts_has_free) {
        g_ts_res = ts_compute(g_ts_cfg, &g_ts_free, g_ts_has_loaded ? &g_ts_loaded : nullptr);
        g_ts_computed_at = now_s();
    } else {
        g_ts_res = TsResult();
    }
    if (override_level != nullptr) {
        g_ts_note = override_note;
        g_ts_level = override_level;
    } else if (!g_ts_has_free) {
        g_ts_note.clear();
        g_ts_level = "ok";
    } else if (!g_ts_res.ok) {
        g_ts_note = g_ts_res.error;
        g_ts_level = "error";
    } else if (!g_ts_res.warnings.empty()) {
        g_ts_note = g_ts_res.warnings.front();
        g_ts_level = "warning";
    } else {
        g_ts_note.clear();
        g_ts_level = "ok";
    }
    g_ts_msg = ts_build_message();
    send_ts(-1);
}

static double ts_opt_pos(yyjson_val* v, double lo, double hi) {
    if (v == nullptr || yyjson_is_null(v)) return 0.0;
    if (yyjson_is_str(v)) {
        const std::string s = py_strip(yyjson_get_str(v));
        if (s.empty()) return 0.0;
        char* end = nullptr;
        double x = std::strtod(s.c_str(), &end);
        if (end == s.c_str() || !std::isfinite(x) || x <= 0.0) return 0.0;
        return std::min(std::max(x, lo), hi);
    }
    if (yyjson_is_num(v)) {
        double x = yyjson_get_num(v);
        if (!std::isfinite(x) || x <= 0.0) return 0.0;
        return std::min(std::max(x, lo), hi);
    }
    return 0.0;
}

static bool ts_handle(const Msg* m) {
    yyjson_val* actv = mget(m, "action");
    std::string act = actv != nullptr && yyjson_is_str(actv) ? yyjson_get_str(actv) : "";
    if (act == "hello") {
        send_ts(m->page);
        return true;
    }
    if (act == "settings") {
        yyjson_val* v = mget(m, "method");
        if (vstr_is(v, "free") || vstr_is(v, "mass") || vstr_is(v, "box")) g_ts_cfg.method = yyjson_get_str(v);
        v = mget(m, "fit_mode");
        if (vstr_is(v, "model") || vstr_is(v, "three_point")) g_ts_cfg.fit_mode = yyjson_get_str(v);
        if ((v = mget(m, "re_ohm")) != nullptr) g_ts_cfg.re_ohm = ts_opt_pos(v, 0.01, 10000.0);
        if ((v = mget(m, "diameter_mm")) != nullptr) g_ts_cfg.diameter_mm = ts_opt_pos(v, 5.0, 2000.0);
        if ((v = mget(m, "sd_cm2")) != nullptr) g_ts_cfg.sd_cm2 = ts_opt_pos(v, 0.2, 30000.0);
        if ((v = mget(m, "added_mass_g")) != nullptr) g_ts_cfg.added_mass_g = ts_opt_pos(v, 0.05, 5000.0);
        if ((v = mget(m, "box_volume_l")) != nullptr) g_ts_cfg.box_volume_l = ts_opt_pos(v, 0.05, 5000.0);
        ts_recompute();
        return true;
    }
    if (act == "capture_free") {
        if (!g_has_arrays || !has_device_result() || g_arrays.f.empty()) {
            ts_recompute("Measure the device first before capturing the free-air sweep.", "error");
            return true;
        }
        g_ts_free = TsSweep{g_arrays.f, g_arrays.z, g_arrays.flags, result_run(), result_time(),
                             g_imported ? g_imp_name : std::string()};
        g_ts_has_free = true;
        ts_recompute();
        return true;
    }
    if (act == "capture_loaded") {
        if (!g_has_arrays || !has_device_result() || g_arrays.f.empty()) {
            ts_recompute("Measure the device first before capturing the loaded sweep.", "error");
            return true;
        }
        g_ts_loaded = TsSweep{g_arrays.f, g_arrays.z, g_arrays.flags, result_run(), result_time(),
                               g_imported ? g_imp_name : std::string()};
        g_ts_has_loaded = true;
        ts_recompute();
        return true;
    }
    if (act == "clear_free") {
        g_ts_has_free = false;
        g_ts_free = TsSweep();
        ts_recompute();
        return true;
    }
    if (act == "clear_loaded") {
        g_ts_has_loaded = false;
        g_ts_loaded = TsSweep();
        ts_recompute();
        return true;
    }
    if (act == "clear_all") {
        g_ts_has_free = false;
        g_ts_has_loaded = false;
        g_ts_free = TsSweep();
        g_ts_loaded = TsSweep();
        ts_recompute();
        return true;
    }
    return true;
}

bool impedance_ts_csv(std::string* text) {
    if (!g_ts_res.ok) return false;
    // a sweep by its run, an imported ZMA file by its name (Section 169)
    auto source = [](const TsSweep& sw) {
        return sw.imported.empty() ? "run " + std::to_string(sw.run) : "imported from " + sw.imported;
    };
    std::string note = "free-air " + source(g_ts_free);
    std::vector<std::string> times = measured_lines("free_air_measured", g_ts_free.measured_at);
    if (g_ts_has_loaded) {
        note += "; loaded " + source(g_ts_loaded);
        for (const std::string& line : measured_lines("loaded_measured", g_ts_loaded.measured_at))
            times.push_back(line);
    }
    *text = ts_csv_text(g_ts_cfg, g_ts_res, note);
    // when the runs were measured and when the file is written, each as ISO 8601 and as Unix seconds (interfaces.md,
    // Section 37), after the title line, in the file's own line ends
    const size_t eol = text->find('\n');
    if (eol != std::string::npos) {
        const char* nl = eol > 0 && (*text)[eol - 1] == '\r' ? "\r\n" : "\n";
        std::string head;
        for (const std::string& line : times) head += "# " + line + nl;
        text->insert(eol + 1, head + csv_time_header(csv_time_now(), std::nan(""), "# ", nl));
    }
    return true;
}

// The corrected sweep as a Files-page trace (a table), naming the set and the skipped steps.
yyjson_mut_val* impedance_trace(yyjson_mut_doc* d) {
    if (!g_has_arrays || !has_device_result()) return nullptr;
    const ResultArrays& a = g_arrays;
    const ImpCfg& c = g_cfg;
    ImpRep rep = imp_representations(a.f, a.z);
    static const char* const cols[] = {"frequency_hz", "re_ohm", "im_ohm", "abs_ohm", "phase_deg", "rs_ohm",
                                       "xs_ohm",       "cs_f",   "ls_h",   "gp_s",    "bp_s",      "cp_f",
                                       "lp_h",         "rp_ohm", "q",      "d",       "coherence", "flags"};
    static const int keys[] = {REP_RS, REP_XS, REP_CS, REP_LS, REP_GP, REP_BP, REP_CP, REP_LP, REP_RP, REP_Q, REP_D};
    yyjson_mut_val* rows = yyjson_mut_arr(d);
    for (size_t i = 0; i < a.f.size(); ++i) {
        yyjson_mut_val* row = yyjson_mut_arr(d);
        yyjson_mut_arr_add_real(d, row, a.f[i]);
        yyjson_mut_arr_add_real(d, row, a.z[i].re);
        yyjson_mut_arr_add_real(d, row, a.z[i].im);
        yyjson_mut_arr_add_real(d, row, rep.v[REP_ABS][i]);
        yyjson_mut_arr_add_real(d, row, rep.v[REP_PHASE][i]);
        for (int k : keys) yyjson_mut_arr_add_real(d, row, rep.v[k][i]);
        yyjson_mut_arr_add_real(d, row, a.coh[i]);
        yyjson_mut_arr_add_sint(d, row, a.flags[i]);
        yyjson_mut_arr_append(rows, row);
    }
    std::string used = join(a.used, ", ");
    std::string set_name = c.set_name.empty() ? std::string("(not saved)") : c.set_name;
    yyjson_mut_val* info = yyjson_mut_obj(d);
    jset_str(d, info, "mode", c.mode);
    jset_str(d, info, "r", spec_text(c.r));
    jset_str(d, info, "load_standard", spec_text(c.std_));
    jset_str(d, info, "input_type", c.input_type);
    if (c.input_type == "custom") jset_num(d, info, "input_ohm", imp_input_ohm("custom", c.input_ohm));
    jset_int(d, info, "u1", c.u1);
    jset_int(d, info, "u2", c.u2);
    jset_str(d, info, "calibration_set", c.set_name);
    jset_val(d, info, "steps_used", jstrs(d, a.used));
    jset_val(d, info, "steps_skipped", jstrs(d, a.skipped));
    jset_int(d, info, "run", result_run());
    if (g_imported) jset_str(d, info, "imported", g_imp_name);
    jset_val(d, info, "flags", flag_names_json(d));
    jset_str(d, info, "interpolation", c.interp);
    yyjson_mut_val* t = yyjson_mut_obj(d);
    jset_str(d, t, "kind", "table");
    if (g_imported)
        jset_str(d, t, "title", "Impedance imported from " + g_imp_name + " (a ZMA file, no calibration applied)");
    else
        jset_str(d, t, "title",
                 "Impedance, run " + std::to_string(g_device_run) + ", " + c.mode + " mode, corrected with " +
                     (used.empty() ? std::string("no step") : used) +
                     (a.skipped.empty() ? std::string() : " (skipped: " + join(a.skipped, ", ") + ")") +
                     ", fixture calibration set " + set_name);
    jset_str(d, t, "unit", "");
    yyjson_mut_val* cl = yyjson_mut_arr(d);
    for (const char* col : cols) yyjson_mut_arr_add_str(d, cl, col);
    jset_val(d, t, "columns", cl);
    jset_val(d, t, "rows", rows);
    jset_val(d, t, "info", info);
    return t;
}

std::string impedance_current_set_text() {
    std::string name = g_cfg.set_name.empty() ? "unsaved" : g_cfg.set_name;
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    std::string text = dumps(set_record(d, name, g_cfg.set_comment), 1);
    yyjson_mut_doc_free(d);
    return text;
}

// ---- the routes ----------------------------------------------------------------------------------------------------------

static int r_page(mg_connection* c, void*) {
    http_send_file(c, web_dir() + "/impedance.html", "Cache-Control: no-store\r\n");
    return 200;
}

static int r_result(mg_connection* c, bool csv) {
    std::string text, stamp;
    gw_lock();
    bool ok = csv ? impedance_csv(&text) : impedance_zma(&text);
    if (ok) stamp = local_time(result_time(), "%Y%m%d-%H%M%S");
    gw_unlock();
    if (!ok) {
        http_send(c, 404, "text/plain; charset=utf-8", "No impedance sweep yet.");
        return 404;
    }
    std::string disp =
        "Content-Disposition: attachment; filename=\"impedance-" + stamp + (csv ? ".csv" : ".zma") + "\"\r\n";
    http_send(c, 200, csv ? "text/csv; charset=utf-8" : "text/plain; charset=utf-8", text, disp.c_str());
    return 200;
}

// Save spot CSV from the lock-in history on disk (framework_plan.md, Section 57; the user's choices): demodulator 7's
// ratio U2/U1 frame by frame, corrected with the calibration in force and at the spot frequency now set, outside the
// gateway's lock, written as it is read. HEAD answers 200 or 404 only; 404 when the recording holds no frames of it,
// and the page then saves its own readings of the last hour.
static int r_spot_csv(mg_connection* c, void*) {
    const mg_request_info* ri = mg_get_request_info(c);
    const bool head_only = ri != nullptr && ri->request_method != nullptr && std::strcmp(ri->request_method, "HEAD") == 0;
    LockinDiskView view;
    double kept_s = 0.0;
    ImpStep st[IMP_STEPS];
    bool use[IMP_STEPS] = {};
    bool series = true, pchip = false;
    ImpElement r_spec, std_spec;
    std::string input_type, mode, set_name, used_text;
    double input_ohm = 0.0;
    double f = 0.0, t0 = std::nan("");
    std::vector<std::pair<int64_t, int64_t>> unsettled;  // the spot runs' readings before they settled (9.4)
    gw_lock();
    const bool have = files_lockin_disk_view(&view, &kept_s);
    if (have && !files_lockin_time_zero(&t0)) t0 = std::nan("");  // time_s = 0 of the history (interfaces.md, 37)
    if (have) {  // the correction's inputs, copied: the rows are computed without the lock
        const std::vector<std::string> used = used_steps();
        for (int s = 0; s < IMP_STEPS; ++s)
            if (std::find(used.begin(), used.end(), kImpSteps[s]) != used.end()) {
                st[s].f = g_steps[s].f;
                st[s].h = g_steps[s].h;
                use[s] = true;
            }
        for (const std::string& u : used) used_text += (used_text.empty() ? "" : " ") + u;
        series = is_series();
        pchip = g_cfg.interp == "pchip";
        r_spec = g_cfg.r;
        std_spec = g_cfg.std_;
        input_type = g_cfg.input_type;
        input_ohm = g_cfg.input_ohm;
        unsettled = g_spot_unsettled;
        mode = g_cfg.mode;
        set_name = g_cfg.set_name;
        f = g_cfg.spot_hz;
    }
    gw_unlock();
    const auto release = [] {
        gw_lock();
        files_lockin_disk_release();
        gw_unlock();
    };
    if (!have) {
        http_send(c, 404, "text/plain; charset=utf-8", "No lock-in history on disk.");
        return 404;
    }
    LockinDiskScan scan;
    if (!lkd_scan(view, &scan) || !scan.has[kSpotDemods[0]] || !(f > 0.0)) {
        release();
        http_send(c, 404, "text/plain; charset=utf-8", "No spot readings in the lock-in history.");
        return 404;
    }
    const std::string stamp = local_time(now_s(), "%Y%m%d-%H%M%S");
    mg_printf(c, "HTTP/1.1 200 OK\r\nContent-Type: text/csv; charset=utf-8\r\nContent-Disposition: attachment; "
                 "filename=\"impedance-spot-%s.csv\"\r\nConnection: close\r\n\r\n", stamp.c_str());
    if (head_only) {
        release();
        return 200;
    }
    const auto g = [](double x) {
        if (!std::isfinite(x)) return std::string();
        char b[32];
        std::snprintf(b, sizeof(b), "%.10g", x);
        return std::string(b);
    };
    std::string out = "# impedance spot readings from the lock-in history on disk (framework_plan.md, Section 57): "
                      "demodulator 7's ratio U2/U1, frame by frame, corrected with the calibration in force at the "
                      "download\r\n# mode " + mode + "; R " + g(r_spec.ohm) + " ohm; steps used: " +
                      (used_text.empty() ? "none" : used_text) + "; calibration set: " +
                      (set_name.empty() ? "(not saved)" : set_name) + "; frequency: the spot frequency set now, " +
                      g(f) + " Hz; the history keeps " + g(kept_s) + " s; the time is the history's (time_s)\r\n" +
                      "# no settled, overload, mean or flags columns: the recording holds the ratio only; the frames of "
                      "each spot measurement before the lock-in settled (99 % of a step, 10 time constants of its 4 "
                      "poles) are left out\r\n" +
                      csv_time_header(csv_time_now(), view.per_s > 0.0 && view.index_rate > 0.0 ? t0 : std::nan(""),
                                      "# ", "\r\n") +
                      "time_s,frequency_hz,z_re,z_im";
    for (int k = 0; k < IMP_REP_COUNT; ++k) out += std::string(",") + kImpRepNames[k];
    out += "\r\n";
    const ImpStep* steps[IMP_STEPS];
    for (int s = 0; s < IMP_STEPS; ++s) steps[s] = use[s] ? &st[s] : nullptr;
    std::vector<int64_t> idx;
    CVec h;
    bool sent = true;
    // corrected and written 8192 frames at a time
    const auto flush_rows = [&]() {
        if (idx.empty()) return sent;
        const RVec fv(idx.size(), f);
        const ImpResult res = imp_correct(series, fv, h, steps, r_spec, std_spec, input_type, pchip, input_ohm);
        const ImpRep rep = imp_representations(fv, res.z);
        for (size_t i = 0; i < idx.size(); ++i) {
            out += g(static_cast<double>(idx[i]) / view.per_s) + "," + g(f) + "," + g(res.z[i].re) + "," +
                   g(res.z[i].im);
            for (int k = 0; k < IMP_REP_COUNT; ++k) out += "," + g(rep.v[k][i]);
            out += "\r\n";
        }
        idx.clear();
        h.clear();
        sent = mg_write(c, out.data(), out.size()) == static_cast<int>(out.size());  // false: the client went away
        out.clear();
        return sent;
    };
    lkd_each_frame(view, kSpotDemods[0], [&](int64_t i, float x, float y) {
        for (const auto& s : unsettled)
            if (i >= s.first && i < s.second) return true;  // before that spot run settled (Section 9.4)
        idx.push_back(i);
        h.push_back(cx(static_cast<double>(x), static_cast<double>(y)));
        return idx.size() < 8192 || flush_rows();
    });
    flush_rows();
    release();
    return 200;
}

static int r_csv(mg_connection* c, void*) { return r_result(c, true); }
static int r_zma(mg_connection* c, void*) { return r_result(c, false); }

static int r_ts_csv(mg_connection* c, void*) {
    std::string text, stamp;
    gw_lock();
    bool ok = impedance_ts_csv(&text);
    if (ok) stamp = local_time(g_ts_computed_at > 0.0 ? g_ts_computed_at : now_s(), "%Y%m%d-%H%M%S");
    gw_unlock();
    if (!ok) {
        http_send(c, 404, "text/plain; charset=utf-8", "No Thiele-Small result yet.");
        return 404;
    }
    std::string disp = "Content-Disposition: attachment; filename=\"thiele-small-" + stamp + ".csv\"\r\n";
    http_send(c, 200, "text/csv; charset=utf-8", text, disp.c_str());
    return 200;
}

static int r_current_set(mg_connection* c, void*) {
    gw_lock();
    std::string name = g_cfg.set_name.empty() ? "unsaved" : g_cfg.set_name;
    std::string text = impedance_current_set_text();
    gw_unlock();
    std::string disp = "Content-Disposition: attachment; filename=\"impedance-set-" + name + ".json\"\r\n";
    http_send(c, 200, "application/json; charset=utf-8", text, disp.c_str());
    return 200;
}

static int r_set_file(mg_connection* c, void*) {
    const mg_request_info* ri = mg_get_request_info(c);
    std::string uri = ri && ri->local_uri ? ri->local_uri : "";
    const std::string prefix = "/impedance/sets/", suffix = ".json";
    if (uri.size() <= prefix.size() + suffix.size() || uri.compare(0, prefix.size(), prefix) != 0 ||
        uri.compare(uri.size() - suffix.size(), suffix.size(), suffix) != 0) {
        http_not_found(c);
        return 404;
    }
    std::string name = uri.substr(prefix.size(), uri.size() - prefix.size() - suffix.size());
    std::string path, body;
    gw_lock();
    bool ok = name.find('/') == std::string::npos && set_path(name, &path);
    gw_unlock();
    if (!ok || !read_file(path, &body)) {  // the file is read without the lock
        http_not_found(c);
        return 404;
    }
    std::string disp = "Content-Disposition: attachment; filename=\"impedance-set-" + name + ".json\"\r\n";
    http_send(c, 200, "application/json", body, disp.c_str());
    return 200;
}

// ---- the part's functions (modules.h) --------------------------------------------------------------------------------

void impedance_init() {
    cfg_reset();
    for (int s = 0; s < IMP_STEPS; ++s) {
        g_has[s] = false;
        g_steps[s] = Reading();
    }
    g_has_device = false;
    g_device = Reading();
    g_device_t = 0.0;
    g_device_run = 0;
    g_pending = false;
    g_pending_run = 0;
    g_pending_page = 0;
    g_result.clear();
    g_has_arrays = false;
    g_arrays = ResultArrays();
    g_imported = false;
    g_imp_f.clear();
    g_imp_z.clear();
    g_imp_name.clear();
    g_imp_t = 0.0;
    g_spot_on = g_spot_tone_was_on = false;
    g_spot_last.clear();
    g_last_status.clear();
    for (int p = 0; p < PN_COUNT; ++p) {
        g_replies[p].clear();
        g_levels[p] = "ok";
    }
    g_message = "";
    g_level = "ok";
    g_sets = "[]";
    g_sets_listed = false;
    g_ts_cfg = TsConfig();
    g_ts_has_free = g_ts_has_loaded = false;
    g_ts_free = TsSweep();
    g_ts_loaded = TsSweep();
    g_ts_res = TsResult();
    g_ts_msg.clear();
    g_ts_note.clear();
    g_ts_level = "ok";
    g_ts_computed_at = 0.0;
    server_route("/impedance$", r_page);
    server_route("/impedance/result.csv$", r_csv);
    server_route("/impedance/result.zma$", r_zma);
    server_route("/impedance/ts.csv$", r_ts_csv);
    server_route("/impedance/spot.csv$", r_spot_csv);  // Save spot CSV from the lock-in history (plan Section 57)
    server_route("/impedance/set/current.json$", r_current_set);
    server_route("/impedance/sets/", r_set_file);
}

// What a request that failed did not do, in the page's words (ui_audit.md, IMP-28): the reply begins with it, then the
// reason, never with the protocol's name of the action.
static std::string failed_what(const std::string& act) {
    if (act == "settings") return "The correction could not be computed: ";
    if (act == "measure") return "Not measured: ";
    if (act == "clear") return "Not cleared: ";
    if (act == "set_save") return "The set was not saved: ";
    if (act == "set_load") return "The set was not loaded: ";
    if (act == "set_delete") return "The set was not deleted: ";
    if (act == "set_import") return "The set was not imported: ";
    if (act == "device_import") return "The file was not imported: ";
    return "Not done: ";
}

bool impedance_handle(const char* kind, const Msg* m) {
    if (std::strcmp(kind, "impedance_ts") == 0) return ts_handle(m);
    if (std::strcmp(kind, "impedance") != 0) return false;
    yyjson_val* actv = mget(m, "action");
    std::string act = actv != nullptr && yyjson_is_str(actv) ? yyjson_get_str(actv) : "";
    auto text_of = [&](const char* key) {  // str(m.get(key, ""))
        yyjson_val* v = mget(m, key);
        return v == nullptr ? std::string() : py_str(v);
    };
    auto role_of = [&]() {  // the message's role, "" when it is not text
        yyjson_val* rv = mget(m, "role");
        return rv != nullptr && yyjson_is_str(rv) ? std::string(yyjson_get_str(rv)) : std::string();
    };
    // The panel a refusal of the handler goes to: the step's or the device's for measure and clear (the Sweep panel for
    // a role that is none of them), the sets' for the sets, the spot's for the spot, otherwise the Calibration panel's
    // line, whose correction a setting could not be applied to.
    ImpPanel fail_panel = PN_CALIBRATION;
    if (act == "measure") fail_panel = role_panel(role_of(), PN_DEVICE);
    else if (act == "clear") fail_panel = role_panel(role_of(), PN_CALIBRATION);
    else if (act.rfind("set_", 0) == 0) fail_panel = PN_SETS;
    else if (act.rfind("spot_", 0) == 0) fail_panel = PN_SPOT;
    else if (act == "cancel" || act == "device_import") fail_panel = PN_DEVICE;
    bool ok = true;
    g_err.clear();
    if (act == "settings") {
        settings_apply(m->root);
        ok = recompute();
    } else if (act == "measure") {
        ok = measure(mget(m, "role"));
    } else if (act == "cancel") {  // Cancel is in the Sweep panel, whichever sweep of this page it cancels
        if (!g_pending && fra_busy()) {
            say(PN_DEVICE, "The FRA page's measurement holds the engine.", "error");
        } else {
            CmdResult r = gw_cmd(CMD_FRA_CANCEL);
            say(PN_DEVICE, r.reply, cmd_ok(&r) ? "ok" : "error");
        }
    } else if (act == "clear") {
        std::string role = role_of();
        int i = step_index(role);
        if (i >= 0) {
            g_has[i] = false;
            g_steps[i] = Reading();
            say(role_panel(role, PN_CALIBRATION), "The " + role + " reading was cleared.");
        } else if (role == "device") {
            const bool was_imported = g_imported;
            g_has_device = false;
            g_device = Reading();
            g_imported = false;
            say(PN_DEVICE, was_imported ? "The imported file was cleared." : "The device's sweep was cleared.");
        }
        ok = recompute();
    } else if (act == "spot_start") {
        settings_apply(m->root);
        spot_start();
    } else if (act == "spot_clear") {
        // the page cleared the spot readings it shows: the lock-in's mean and spread of the spot's two demodulators
        // start again (code 65 with their mask; impedance_plan.md, Section 9.5); without the spot there is none
        if (g_spot_on) {
            CmdResult r = gw_cmd(CMD_LOCKIN_STATS, 0, {0.0}, {1, (1 << kSpotDemods[0]) | (1 << kSpotDemods[1])});
            if (!cmd_ok(&r)) say(PN_SPOT, "The lock-in's mean was not started again: " + std::string(r.reply), "error");
        }
    } else if (act == "spot_stop") {
        spot_stop(false);
    } else if (act == "set_save") {
        ok = set_save(py_strip(text_of("name")), text_of("comment"));
    } else if (act == "set_load") {
        ok = set_load(text_of("name"), mbool(m, "keep_thru", false));
        if (ok) ok = recompute();
    } else if (act == "set_delete") {
        ok = set_delete(text_of("name"));
    } else if (act == "set_import") {
        ok = set_import(mget(m, "data"), py_strip(text_of("name")));
    } else if (act == "device_import") {
        ok = device_import(mget(m, "text"), text_of("name"));
    } else if (act == "hello") {
        send_result(m->page);
    }
    if (!ok) say(fail_panel, failed_what(act) + g_err, "error");
    G->state_dirty = true;
    return true;
}

void impedance_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    if (!g_sets_listed) list_sets();
    yyjson_mut_val* o = yyjson_mut_obj(d);
    jset_val(d, o, "cfg", cfg_json(d, true));
    yyjson_mut_val* steps = yyjson_mut_obj(d);
    for (int s = 0; s < IMP_STEPS; ++s) {
        const Reading& r = g_steps[s];
        bool h = g_has[s];
        yyjson_mut_val* e = yyjson_mut_obj(d);
        jset_bool(d, e, "measured", h);
        jset_bool(d, e, "skipped", g_cfg.skip[s]);
        jset_val(d, e, "measured_at", h ? jparse(d, r.measured_at) : yyjson_mut_null(d));
        jset_int(d, e, "points", h ? static_cast<int64_t>(r.f.size()) : 0);
        if (h) {
            jset_num_or_null(d, e, "f_lo", imp_nanmin(r.f));
            jset_num_or_null(d, e, "f_hi", imp_nanmax(r.f));
        } else {
            jset_null(d, e, "f_lo");
            jset_null(d, e, "f_hi");
        }
        jset_str(d, e, "check", h ? r.check : "");
        yyjson_mut_val* diff = yyjson_mut_arr(d);
        if (h) differs(s, r.settings, d, diff);
        jset_val(d, e, "differs", diff);
        jset_str(d, e, "found", h ? r.found : "");
        jset_val(d, steps, kImpSteps[s], e);
    }
    jset_val(d, o, "steps", steps);
    jset_val(d, o, "used", jstrs(d, used_steps()));
    if (g_pending) jset_str(d, o, "pending", g_pending_role);
    else jset_null(d, o, "pending");
    if (has_device_result()) {
        yyjson_mut_val* dv = yyjson_mut_obj(d);
        jset_num(d, dv, "measured_at", result_time());
        jset_int(d, dv, "run", result_run());
        yyjson_mut_val* diff = yyjson_mut_arr(d);
        device_differs(d, diff);  // none for a file, which was not measured with this page's settings
        jset_val(d, dv, "differs", diff);
        if (g_imported) jset_str(d, dv, "imported", g_imp_name);
        jset_val(d, o, "device", dv);
    } else {
        jset_null(d, o, "device");
    }
    yyjson_mut_val* spot = yyjson_mut_obj(d);
    jset_bool(d, spot, "on", g_spot_on);
    jset_reply(d, spot, "message", g_replies[PN_SPOT], "impedance.spot.message");
    jset_str(d, spot, "level", g_levels[PN_SPOT]);
    yyjson_mut_val* dm = yyjson_mut_arr(d);
    for (int j : kSpotDemods) yyjson_mut_arr_add_int(d, dm, j + 1);
    jset_val(d, spot, "demods", dm);
    jset_val(d, o, "spot", spot);
    jset_val(d, o, "sets", jparse(d, g_sets));
    // each panel's reply under impedance.messages.<panel>, its level under impedance.levels.<panel>
    yyjson_mut_val* msgs = yyjson_mut_obj(d);
    yyjson_mut_val* levels = yyjson_mut_obj(d);
    for (int p = 0; p < PN_SPOT; ++p) {
        jset_reply(d, msgs, kPanelKeys[p], g_replies[p], std::string("impedance.messages.") + kPanelKeys[p]);
        jset_str(d, levels, kPanelKeys[p], g_levels[p]);
    }
    jset_val(d, o, "messages", msgs);
    jset_val(d, o, "levels", levels);
    jset_reply(d, o, "message", g_message, "impedance.message");
    jset_str(d, o, "level", g_level);
    yyjson_mut_val* types = yyjson_mut_obj(d);
    for (int i = 0; i < IMP_INPUT_TYPES; ++i) jset_num(d, types, kImpInputTypes[i], kImpInputOhm[i]);
    jset_val(d, o, "input_types", types);
    yyjson_mut_val* lim = yyjson_mut_obj(d);
    for (int i = 0; i < IMP_LIMIT_COUNT; ++i) jset_num(d, lim, kImpLimitNames[i], imp_limit_value(kImpLimits, i));
    jset_val(d, o, "limits", lim);
    jset_val(d, m, "impedance", o);
}

// A page asked for the impedance view: the latest result at once, then the latest status, spot and T/S state.
void impedance_views_added(int page, unsigned added) {
    if (!(added >> V_IMPEDANCE & 1u)) return;
    send_result(page);
    if (!g_last_status.empty()) send_page(page, g_last_status, false);
    if (!g_spot_last.empty()) send_page(page, g_spot_last, false);
    send_ts(page);
}

// A sweep (a step or the device) that the page started measures until its run's status ends it (impedance_on_fra_status)
// or the engine's results go (framework_plan.md, Section 50.9).
bool impedance_run_going(int page) { return g_pending && page > 0 && g_pending_page == page; }

// ---- hooks and the checks' access --------------------------------------------------------------------------------------

void impedance_set_hooks(const ImpedanceHooks& hooks) { g_hooks = hooks; }
void impedance_set_clock(double (*now)()) { g_clock = now; }
void impedance_set_folder(const std::string& dir) {
    g_folder_override = dir;
    g_sets_listed = false;
}
void impedance_set_spot_on(bool on) {
    if (on && !g_spot_on) spot_run_begin();  // a run begins for the stand-in too (Section 9.4)
    g_spot_on = on;
}
std::string impedance_result_text() { return g_result; }
std::string impedance_ts_text() { return g_ts_msg.empty() ? ts_build_message() : g_ts_msg; }
std::string impedance_spot_text() { return g_spot_last; }
std::string impedance_partial_text() { return g_partial_last; }
std::string impedance_status_text() { return g_last_status; }

bool impedance_started_run(int64_t run) {
    return run > 0 && std::find(g_started_runs.begin(), g_started_runs.end(), run) != g_started_runs.end();
}
