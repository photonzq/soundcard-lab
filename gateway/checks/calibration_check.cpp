// Checks for the C++ calibration port (calibration_calc + calibration + wiring into input_filter, lockin, fra,
// sweeper) against Python reference data (gateway/checks/data/calibration_calc.json) and the invariants of
// frontend/checks/calibration_check.py and frontend/checks/calibration_gateway_check.py.
#include <algorithm>
#include <cmath>
#include <complex>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <limits>
#include <sstream>
#include <string>
#include <vector>

#include "calibration.h"
#include "calibration_calc.h"
#include "engine_link.h"
#include "fra.h"
#include "generator.h"
#include "gw.h"
#include "input_filter.h"
#include "json.h"
#include "lockin.h"
#include "modules.h"
#include "server.h"
#include "sweeper.h"

namespace fs = std::filesystem;

namespace {

constexpr double kPi = 3.1415926535897932384626433832795;
const double kNaN = std::numeric_limits<double>::quiet_NaN();

int g_count = 0;
int g_failed = 0;

void report(bool ok, const std::string& name, const std::string& val, const std::string& ref, double err, double tol) {
    ++g_count;
    if (!ok) ++g_failed;
    std::printf("%-4s %s: value %s, reference %s, error %.3g, tolerance %.3g\n", ok ? "ok" : "FAIL", name.c_str(),
                val.c_str(), ref.c_str(), err, tol);
}

void check_bool(const std::string& name, bool v, bool r) {
    report(v == r, name, v ? "true" : "false", r ? "true" : "false", v == r ? 0.0 : 1.0, 0.0);
}

void check_str(const std::string& name, const std::string& v, const std::string& r) {
    report(v == r, name, "\"" + v + "\"", "\"" + r + "\"", v == r ? 0.0 : 1.0, 0.0);
}

void check_num(const std::string& name, double v, double r, double tol) {
    const bool both_nan = std::isnan(v) && std::isnan(r);
    const double err = both_nan ? 0.0 : std::fabs(v - r);
    const bool ok = both_nan || (std::isfinite(err) && err <= tol);
    char vb[64], rb[64];
    std::snprintf(vb, sizeof(vb), "%.10g", v);
    std::snprintf(rb, sizeof(rb), "%.10g", r);
    report(ok, name, vb, rb, err, tol);
}

void check_vec(const std::string& name, const std::vector<double>& v, const std::vector<double>& r, double tol) {
    if (v.size() != r.size()) {
        report(false, name + " (length)", std::to_string(v.size()), std::to_string(r.size()),
               std::fabs(static_cast<double>(v.size()) - static_cast<double>(r.size())), 0.0);
        return;
    }
    double max_err = 0.0;
    bool ok = true;
    for (size_t i = 0; i < v.size(); ++i) {
        if (std::isnan(v[i]) && std::isnan(r[i])) continue;
        const double e = std::fabs(v[i] - r[i]);
        if (!std::isfinite(e) || e > tol) ok = false;
        if (std::isfinite(e) && e > max_err) max_err = e;
    }
    char eb[64];
    std::snprintf(eb, sizeof(eb), "%.3e", max_err);
    report(ok, name, eb, "0", max_err, tol);
}

std::vector<double> arr_num(yyjson_val* a) {
    std::vector<double> out;
    if (!a || !yyjson_is_arr(a)) return out;
    for (size_t i = 0; i < yyjson_arr_size(a); ++i) {
        yyjson_val* v = yyjson_arr_get(a, i);
        out.push_back(yyjson_is_num(v) ? yyjson_get_num(v) : kNaN);
    }
    return out;
}

double db_abs(std::complex<double> h) { return 20.0 * std::log10(std::max(std::abs(h), 1e-300)); }

// ---- Mock gateway environment for service checks --------------------------------------------------------------------

struct RecCmd {
    uint32_t code, target;
    std::vector<double> args;
    std::vector<int64_t> iargs;
    std::string text;
};

std::vector<RecCmd> g_cmds;
std::vector<std::string> g_sent;
double g_sine_amp = 0.25;
// From this frame on (0: never) the stand-in input's tone has the amplitude g_amp_after: a newest second that differs
// from the ones before it, for the averaged reading (plan Section 95).
uint64_t g_amp_step_at = 0;
double g_amp_after = 0.0;
double g_level_limit = 1.0;  // the stand-in engine's level limit for a tone (FS peak), as engine_main.cpp holds it
bool g_refuse_filter = false;  // the stand-in engine refuses to apply a filter ("not stable")

void cmd_hook(uint32_t code, uint32_t target, const std::vector<double>& args, const std::vector<int64_t>& iargs,
              const char* text, CmdResult* out) {
    g_cmds.push_back({code, target, args, iargs, text ? text : ""});
    *out = {};
    out->status = CS_DONE;
    out->result_code = 0;
    if (g_refuse_filter && code == CMD_FILTER_APPLY) {
        out->result_code = 1;
        std::snprintf(out->reply, sizeof(out->reply), "not stable");
        return;
    }
    if (args.size() > 1) out->results[1] = code == CMD_TONE_SET ? std::min(args[1], g_level_limit) : args[1];
}

bool sweep_plays_tone0() { return true; }

// The state message's `calibration` field, read back (null when it does not parse; the caller frees it).
yyjson_doc* cal_state_doc() {
    yyjson_mut_doc* sd = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* sm = yyjson_mut_obj(sd);
    calibration_state(sd, sm);
    const std::string txt = json_text(sd, sm);
    yyjson_mut_doc_free(sd);
    return yyjson_read(txt.data(), txt.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
}

// One string or boolean of the state's `calibration` as text: "(absent)" when the state has no such field.
std::string cal_state_text(const char* key) {
    yyjson_doc* d = cal_state_doc();
    yyjson_val* v = d ? yyjson_obj_get(yyjson_obj_get(yyjson_doc_get_root(d), "calibration"), key) : nullptr;
    std::string out = "(absent)";
    if (v && yyjson_is_str(v)) out = yyjson_get_str(v);
    else if (v && yyjson_is_bool(v)) out = yyjson_get_bool(v) ? "true" : "false";
    if (d) yyjson_doc_free(d);
    return out;
}

// A text field of an input's curve in the state (calibration.inputs[].curve.<key>): "(none)" without a curve.
std::string cal_curve_text(int channel, const char* key) {
    yyjson_doc* d = cal_state_doc();
    yyjson_val* ins = d ? yyjson_obj_get(yyjson_obj_get(yyjson_doc_get_root(d), "calibration"), "inputs") : nullptr;
    std::string out = "(none)";
    for (size_t i = 0; ins && i < yyjson_arr_size(ins); ++i) {
        yyjson_val* e = yyjson_arr_get(ins, i);
        yyjson_val* ch = yyjson_obj_get(e, "channel");
        if (!ch || !yyjson_is_num(ch) || yyjson_get_int(ch) != channel) continue;
        yyjson_val* v = yyjson_obj_get(yyjson_obj_get(e, "curve"), key);
        if (v && yyjson_is_str(v)) out = yyjson_get_str(v);
    }
    if (d) yyjson_doc_free(d);
    return out;
}

// A number of an input's curve in the state (calibration.inputs[].curve.<key>): NaN when it is null or absent.
double cal_curve_num(int channel, const char* key) {
    yyjson_doc* d = cal_state_doc();
    yyjson_val* ins = d ? yyjson_obj_get(yyjson_obj_get(yyjson_doc_get_root(d), "calibration"), "inputs") : nullptr;
    double out = std::numeric_limits<double>::quiet_NaN();
    for (size_t i = 0; ins && i < yyjson_arr_size(ins); ++i) {
        yyjson_val* e = yyjson_arr_get(ins, i);
        yyjson_val* ch = yyjson_obj_get(e, "channel");
        if (!ch || !yyjson_is_num(ch) || yyjson_get_int(ch) != channel) continue;
        yyjson_val* v = yyjson_obj_get(yyjson_obj_get(e, "curve"), key);
        if (v && yyjson_is_num(v)) out = yyjson_get_num(v);
    }
    if (d) yyjson_doc_free(d);
    return out;
}

// The reply to the last request (the state's calibration.message).
std::string cal_message() { return cal_state_text("message"); }

// A field of a panel's reply, calibration.messages.<panel>.<field>, as text: "null" for null, a whole number in
// digits, "(absent)" when the state has no such field.
std::string cal_panel(const char* panel, const char* field) {
    yyjson_doc* d = cal_state_doc();
    yyjson_val* msgs = d ? yyjson_obj_get(yyjson_obj_get(yyjson_doc_get_root(d), "calibration"), "messages") : nullptr;
    yyjson_val* v = msgs ? yyjson_obj_get(yyjson_obj_get(msgs, panel), field) : nullptr;
    std::string out = "(absent)";
    if (v && yyjson_is_str(v)) out = yyjson_get_str(v);
    else if (v && yyjson_is_null(v)) out = "null";
    else if (v && yyjson_is_int(v)) out = std::to_string(yyjson_get_sint(v));
    if (d) yyjson_doc_free(d);
    return out;
}

// One panel's reply (interfaces.md, Section 22.4; ui_audit CAL-7): its text (a text ending in "*" is a beginning),
// its level and the channel it concerns ("null": none).
void check_panel(const std::string& name, const char* panel, const std::string& text, const char* level,
                 const char* channel) {
    const std::string got = cal_panel(panel, "text");
    const std::string field = std::string(": messages.") + panel + ".";
    if (!text.empty() && text.back() == '*') {
        const std::string head = text.substr(0, text.size() - 1);
        const bool ok = got.compare(0, head.size(), head) == 0;
        report(ok, name + field + "text begins", "\"" + got + "\"", "\"" + text + "\"", ok ? 0.0 : 1.0, 0.0);
    } else {
        check_str(name + field + "text", got, text);
    }
    check_str(name + field + "level", cal_panel(panel, "level"), level);
    check_str(name + field + "channel", cal_panel(panel, "channel"), channel);
}

// The Filters page's reply, the state's filter.message (ui_audit CAL-15).
std::string filter_message() {
    yyjson_mut_doc* sd = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* sm = yyjson_mut_obj(sd);
    filter_state(sd, sm);
    const std::string txt = json_text(sd, sm);
    yyjson_mut_doc_free(sd);
    yyjson_doc* d = yyjson_read(txt.data(), txt.size(), 0);
    yyjson_val* v = d ? yyjson_obj_get(yyjson_obj_get(yyjson_doc_get_root(d), "filter"), "message") : nullptr;
    const std::string out = v && yyjson_is_str(v) ? yyjson_get_str(v) : "(absent)";
    if (d) yyjson_doc_free(d);
    return out;
}

// The volume warning's opening words, per system (ui_audit CAL-4).
#ifdef _WIN32
const std::string kVolumeLead = "Windows' volume differs from the calibration's: ";
#else
const std::string kVolumeLead = "The system volume differs from the calibration's: ";
#endif

std::vector<std::pair<int, int>> g_sent_where;  // per message sent: target (0 all, 1 the view, 2 a page) and page

void send_hook(int target, int page, const std::string& text) {
    g_sent.push_back(text);
    g_sent_where.push_back({target, page});
}

// A calibration request from page `page` (the preview answers only that page).
void handle_cal_from(const std::string& json, int page) {
    Msg m = {};
    if (!msg_parse(json.data(), json.size(), &m)) return;
    m.page = page;
    calibration_handle("calibration", &m);
    msg_free(&m);
}

// A number array of a message (null entries as NaN); empty when the key is not an array.
std::vector<double> num_array(yyjson_val* obj, const char* key) {
    std::vector<double> out;
    yyjson_val* a = obj ? yyjson_obj_get(obj, key) : nullptr;
    if (!a || !yyjson_is_arr(a)) return out;
    size_t i, n;
    yyjson_val* v;
    yyjson_arr_foreach(a, i, n, v) out.push_back(yyjson_is_num(v) ? yyjson_get_num(v)
                                                                   : std::numeric_limits<double>::quiet_NaN());
    return out;
}

uint64_t fake_wc() { return 1000000; }

bool fake_copy(uint64_t first, uint64_t end, std::vector<float>* out) {
    const uint64_t n = end - first;
    out->assign(static_cast<size_t>(n * 2), 0.0f);
    for (uint64_t i = 0; i < n; ++i) {
        const double t = static_cast<double>(first + i) / 48000.0;
        const double amp = g_amp_step_at != 0 && first + i >= g_amp_step_at ? g_amp_after : g_sine_amp;
        (*out)[static_cast<size_t>(2 * i + 1)] = static_cast<float>(amp * std::sin(2.0 * kPi * 1000.0 * t));
    }
    return true;
}

void handle_cal(const std::string& json) {
    Msg m = {};
    if (!msg_parse(json.data(), json.size(), &m)) return;
    calibration_handle("calibration", &m);
    msg_free(&m);
}

void handle_filter(const std::string& json) {
    Msg m = {};
    if (!msg_parse(json.data(), json.size(), &m)) return;
    filter_handle("filter", &m);
    msg_free(&m);
}

}  // namespace

int main() {
    const std::string path = std::string(GATEWAY_SOURCE_DIR) + "/checks/data/calibration_calc.json";
    std::ifstream ifs(path, std::ios::binary);
    if (!ifs) {
        std::fprintf(stderr, "Cannot open %s\n", path.c_str());
        return 1;
    }
    std::ostringstream ss;
    ss << ifs.rdbuf();
    const std::string text = ss.str();
    yyjson_doc* doc = yyjson_read(text.data(), text.size(), 0);
    if (!doc) {
        std::fprintf(stderr, "Invalid JSON in %s\n", path.c_str());
        return 1;
    }
    yyjson_val* root = yyjson_doc_get_root(doc);

    // ---- 1. Conversions ---------------------------------------------------------------------------------------------
    {
        yyjson_val* c = yyjson_obj_get(root, "conversions");
        check_num("dbv_offset(1.0)", cal_dbv_offset(1.0), yyjson_get_num(yyjson_obj_get(c, "dbv_1")), 1e-12);
        check_num("dbu_offset(1.0)", cal_dbu_offset(1.0), yyjson_get_num(yyjson_obj_get(c, "dbu_1")), 1e-12);
        check_num("dbv_offset(2.5)", cal_dbv_offset(2.5), yyjson_get_num(yyjson_obj_get(c, "dbv_2p5")), 1e-12);
        check_num("k_output(0.5, 0.5)", cal_k_output(0.5, 0.5), yyjson_get_num(yyjson_obj_get(c, "k_output")), 1e-12);
        check_num("k_input(0.5, 0.25)", cal_k_input(0.5, 0.25), yyjson_get_num(yyjson_obj_get(c, "k_input")), 1e-12);
        check_num("fs_spl_from_calibrator", cal_fs_spl_from_calibrator(94.0, -36.99),
                  yyjson_get_num(yyjson_obj_get(c, "fs_spl_cal")), 1e-12);
        check_num("fs_spl_from_sensitivity", cal_fs_spl_from_sensitivity(1.0, 0.01),
                  yyjson_get_num(yyjson_obj_get(c, "fs_spl_sens")), 1e-12);
    }

    // ---- 2. Audio EQ Cookbook biquads -------------------------------------------------------------------------------
    {
        yyjson_val* arr = yyjson_obj_get(root, "biquads");
        for (size_t i = 0; i < yyjson_arr_size(arr); ++i) {
            yyjson_val* b = yyjson_arr_get(arr, i);
            const std::string kind_s = yyjson_get_str(yyjson_obj_get(b, "kind"));
            const int kind = kind_s == "low_shelf" ? CAL_BQ_LOW_SHELF :
                             kind_s == "high_shelf" ? CAL_BQ_HIGH_SHELF : CAL_BQ_PEAK;
            const double f0 = yyjson_get_num(yyjson_obj_get(b, "f0"));
            const double g = yyjson_get_num(yyjson_obj_get(b, "gain_db"));
            const double q = yyjson_get_num(yyjson_obj_get(b, "q"));
            const double fs = yyjson_get_num(yyjson_obj_get(b, "fs"));
            const Biquad s = cal_biquad(kind, f0, g, q, fs);
            std::vector<double> sc(s.c, s.c + 6);
            check_vec("biquad " + kind_s + " coeffs", sc, arr_num(yyjson_obj_get(b, "sos")), 1e-14);
            auto fe = arr_num(yyjson_obj_get(b, "f_eval"));
            std::vector<std::complex<double>> h(fe.size());
            cal_response({s}, fe.data(), fe.size(), fs, h.data());
            std::vector<double> hre(fe.size()), him(fe.size());
            for (size_t j = 0; j < fe.size(); ++j) {
                hre[j] = h[j].real();
                him[j] = h[j].imag();
            }
            check_vec("biquad " + kind_s + " Re(H)", hre, arr_num(yyjson_obj_get(b, "h_re")), 1e-13);
            check_vec("biquad " + kind_s + " Im(H)", him, arr_num(yyjson_obj_get(b, "h_im")), 1e-13);
            check_num("biquad " + kind_s + " max_pole", cal_max_pole_radius({s}),
                      yyjson_get_num(yyjson_obj_get(b, "max_pole")), 1e-12);
        }
    }

    // ---- 3. Curves & CSV --------------------------------------------------------------------------------------------
    std::vector<CalCurvePoint> rew_pts;
    {
        yyjson_val* arr = yyjson_obj_get(root, "curves");
        for (size_t i = 0; i < yyjson_arr_size(arr); ++i) {
            yyjson_val* c = yyjson_arr_get(arr, i);
            const std::string nm = yyjson_get_str(yyjson_obj_get(c, "name"));
            CalCurveRead got;
            std::string err;
            const bool ok = cal_read_curve(yyjson_get_str(yyjson_obj_get(c, "text")), &got, &err);
            check_bool("read_curve " + nm + " ok", ok, true);
            yyjson_val* r = yyjson_obj_get(c, "result");
            yyjson_val* rpts = yyjson_obj_get(r, "points");
            check_num("read_curve " + nm + " count", static_cast<double>(got.points.size()),
                      static_cast<double>(yyjson_arr_size(rpts)), 0.0);
            if (!got.points.empty() && yyjson_arr_size(rpts) > 0) {
                check_num("read_curve " + nm + " pt0 gain", got.points[0].gain_db,
                          yyjson_get_num(yyjson_arr_get(yyjson_arr_get(rpts, 0), 1)), 1e-12);
            }
            yyjson_val* rs = yyjson_obj_get(r, "sensitivity_dbfs");
            check_bool("read_curve " + nm + " has_sens", got.has_sensitivity_dbfs, yyjson_is_num(rs));
            if (yyjson_is_num(rs)) check_num("read_curve " + nm + " sens", got.sensitivity_dbfs, yyjson_get_num(rs), 1e-12);
            yyjson_val* rf = yyjson_obj_get(r, "sens_factor_db");
            check_bool("read_curve " + nm + " has_factor", got.has_sens_factor_db, yyjson_is_num(rf));
            if (yyjson_is_num(rf)) check_num("read_curve " + nm + " factor", got.sens_factor_db, yyjson_get_num(rf), 1e-12);
            if (nm == "rew") rew_pts = got.points;
        }
        yyjson_val* bads = yyjson_obj_get(root, "bad_curves");
        for (size_t i = 0; i < yyjson_arr_size(bads); ++i) {
            yyjson_val* c = yyjson_arr_get(bads, i);
            CalCurveRead got;
            std::string err;
            const bool ok = cal_read_curve(yyjson_get_str(yyjson_obj_get(c, "text")), &got, &err);
            check_bool("bad_curve " + std::string(yyjson_get_str(yyjson_obj_get(c, "name"))), ok, false);
            check_str("bad_curve err", err, yyjson_get_str(yyjson_obj_get(c, "error")));
        }
        check_str("write_curve 2col", cal_write_curve({{20.0, -1.5, 0.0, false}, {1000.0, 0.0, 0.0, false}}, "input 1 curve, csv"),
                  yyjson_get_str(yyjson_obj_get(root, "write_curve_2col")));
        check_str("write_curve 3col", cal_write_curve({{20.0, -1.5, 3.0, true}, {1000.0, 0.0, 0.0, true}}, "input 1 curve, loopback"),
                  yyjson_get_str(yyjson_obj_get(root, "write_curve_3col")));
    }

    {
        yyjson_val* fc = yyjson_obj_get(root, "factors_csv");
        std::vector<CalFactorRow> rows;
        std::string err;
        check_bool("read_factors ok", cal_read_factors(yyjson_get_str(yyjson_obj_get(fc, "text")), &rows, &err), true);
        check_num("read_factors count", static_cast<double>(rows.size()), 2.0, 0.0);
        check_num("read_factors row0 K", rows[0].k_v_per_fs, std::sqrt(2.0) * 9.752, 1e-12);
        check_str("read_factors row1 note with comma", rows[1].note, "with, comma");
        const std::string w = cal_write_factors({{"output", 1, 2.5, 1000.0, "", "", ""}});
        std::vector<CalFactorRow> back;
        check_bool("factors round-trip", cal_read_factors(w, &back, &err) && back.size() == 1 && back[0].k_v_per_fs == 2.5, true);

        yyjson_val* sc = yyjson_obj_get(root, "spl_csv");
        std::vector<CalSplRow> srows;
        check_bool("read_spl ok", cal_read_spl(yyjson_get_str(yyjson_obj_get(sc, "text")), &srows, &err), true);
        check_num("read_spl fs_spl_db", srows[0].fs_spl_db, 130.99, 1e-12);
        std::vector<CalSplRow> sback;
        check_bool("spl round-trip", cal_read_spl(cal_write_spl(srows), &sback, &err) && sback.size() == 1 &&
                                     std::fabs(sback[0].fs_spl_db - 130.99) < 1e-12, true);
    }

    // ---- 4. Equaliser target & equaliser design (matching calibration_check.py) -------------------------------------
    std::vector<CalCurvePoint> smooth_pts;
    {
        yyjson_val* jt = yyjson_obj_get(root, "target");
        yyjson_val* jp = yyjson_obj_get(jt, "points");
        for (size_t i = 0; i < yyjson_arr_size(jp); ++i) {
            yyjson_val* p = yyjson_arr_get(jp, i);
            smooth_pts.push_back({yyjson_get_num(yyjson_arr_get(p, 0)), yyjson_get_num(yyjson_arr_get(p, 1)), 0.0, false});
        }
        auto fv = arr_num(yyjson_obj_get(jt, "f"));
        check_vec("target_db taper", cal_target_db(smooth_pts, fv, 1000.0, "taper", kNaN),
                  arr_num(yyjson_obj_get(jt, "taper")), 1e-12);
        check_vec("target_db hold", cal_target_db(smooth_pts, fv, 1000.0, "hold", kNaN),
                  arr_num(yyjson_obj_get(jt, "hold")), 1e-12);
        check_vec("target_db hold cap 1 dB", cal_target_db(smooth_pts, fv, 1000.0, "hold", 1.0),
                  arr_num(yyjson_obj_get(jt, "hold_cap1")), 1e-12);
    }

    {
        struct Case { double fs; const char* rule; double blim; };
        const Case cases[] = {
            {48000.0, "taper", kNaN},
            {192000.0, "taper", kNaN},
            {48000.0, "hold", kNaN},
            {48000.0, "hold", 1.0},
        };
        for (const auto& c : cases) {
            CalEqualiserDesign d;
            std::string err;
            const std::string tag = "eq smooth " + std::to_string(static_cast<int>(c.fs)) + " " + c.rule +
                                    (std::isfinite(c.blim) ? " cap1" : "");
            check_bool(tag + " ok",
                       cal_design_equaliser(smooth_pts, c.fs, 1000.0, c.rule, c.blim, 0.1, 16, 160, &d, &err), true);
            check_num(tag + " max_error_db", d.max_error_db, 0.0, 0.1);
            std::complex<double> h1k;
            double f1k = 1000.0;
            cal_response(d.sos, &f1k, 1, c.fs, &h1k);
            check_num(tag + " 0 dB at f_cal", db_abs(h1k), 0.0, 1e-9);
            const double r = cal_max_pole_radius(d.sos);
            check_bool(tag + " stable (r < 1)", r < 1.0, true);
            check_bool(tag + " <= 16 sections", d.sos.size() <= 16 && d.sos.size() >= 2, true);
            if (std::isfinite(c.blim)) {
                double over = 0.0;
                for (double v : d.realised_db) over = std::max(over, v - c.blim);
                check_num(tag + " boost cap overshoot", over, 0.0, 0.1);
            }
        }
        // Steep REW curve with and without 6 dB boost limit
        for (double blim : {kNaN, 6.0}) {
            CalEqualiserDesign d;
            std::string err;
            const std::string tag = std::string("eq REW ") + (std::isfinite(blim) ? "cap6" : "uncapped");
            check_bool(tag + " ok",
                       cal_design_equaliser(rew_pts, 48000.0, 1000.0, "taper", blim, 0.1, 16, 160, &d, &err), true);
            std::complex<double> h1k;
            double f1k = 1000.0;
            cal_response(d.sos, &f1k, 1, 48000.0, &h1k);
            check_num(tag + " 0 dB at f_cal", db_abs(h1k), 0.0, 1e-9);
            check_bool(tag + " stable", cal_max_pole_radius(d.sos) < 1.0, true);
            if (std::isfinite(blim)) {
                double over = 0.0;
                for (double v : d.realised_db) over = std::max(over, v - blim);
                check_num(tag + " boost cap overshoot", over, 0.0, 0.15);
            }
        }
    }

    // ---- 5. Service & cross-part checks (matching calibration_gateway_check.py) -------------------------------------
    const fs::path tmp_dir = fs::temp_directory_path() / "scm-cal-cpp-check";
    std::error_code ec;
    fs::remove_all(tmp_dir, ec);
    calibration_set_folder_for_check((tmp_dir / "calibration").string());

    gw_init(30.0);
    gw_lock();
    gw_set_command_hook(cmd_hook);
    calibration_set_send_hook(send_hook);

    auto fake_engine = std::make_shared<EngineLink>();
    StreamMap fake_stream = {};
    fake_stream.rate = 48000;
    fake_stream.channels = 2;
    fake_stream.name = "scm-flt-0";
    G->engine = fake_engine;
    G->stream = &fake_stream;

    CalTestEnv env = {};
    env.stream_present = true;
    env.stream_rate = 48000.0;
    env.stream_channels = 2;
    env.write_count = fake_wc;
    env.copy_range = fake_copy;
    env.use_slots = true;
    env.input_slot = {true, true, 0.0, false, "id", "card", 48000};
    env.output_slot = {true, true, -6.0, false, "id", "card", 48000};
    calibration_set_test_env(&env);

    // 5a. Tone, read, factors, SPL
    g_cmds.clear();
    handle_cal(R"({"type":"calibration","action":"tone","output":1,"dbfs":-12.0})");
    check_bool("tone command sent", !g_cmds.empty() && g_cmds.back().code == CMD_TONE_SET, true);
    if (!g_cmds.empty()) {
        check_num("tone mask == 2", static_cast<double>(g_cmds.back().iargs[0]), 2.0, 0.0);
        check_num("tone amp == 10^(-12/20)", g_cmds.back().args[1], std::pow(10.0, -12.0 / 20.0), 1e-12);
    }
    // Each panel's reply in calibration.messages, with its level and channel (ui_audit CAL-7): the tone is the
    // outputs panel's, a plain confirmation at the level ok
    check_panel("tone on output 2", "outputs", "tone on", "ok", "1");
    check_panel("at the start, nothing from the file panel", "file", "", "ok", "null");

    // A reading of a tone that reaches full scale: the input clipped, a warning (ui_audit CAL-8)
    g_sine_amp = 1.0;
    handle_cal(R"({"type":"calibration","action":"read","input":1,"freq_hz":1000.0,"seconds":1.0})");
    check_panel("a reading that clipped", "inputs", "input 2: *", "warning", "1");
    check_bool("a reading that clipped: its reply says so",
               cal_panel("inputs", "text").find("; the input clipped") != std::string::npos, true);
    g_sine_amp = 0.25;
    handle_cal(R"({"type":"calibration","action":"read","input":1,"freq_hz":1000.0,"seconds":1.0})");
    check_panel("read input 2", "inputs", "input 2: -12.04*", "ok", "1");
    check_panel("read input 2: the outputs panel keeps its own reply", "outputs", "tone on", "ok", "1");

    // The averaged reading (plan Section 95): the newest N seconds, each read as one reading, and the mean of their
    // rms values in FS (Eq. 356). The stand-in's newest second (frames 952 000 to 1 000 000) has the amplitude 0.125
    // and the seconds before it 0.25, so that the three means of Section 95.3 differ: the amplitude mean of two
    // seconds is (0.25 + 0.125)/2 = 0.1875 FS peak, -14.540 dBFS; the power mean would read -14.082 dBFS and the dB
    // mean -15.051.
    {
        auto reading_num = [](const char* key) {
            yyjson_doc* d = cal_state_doc();
            yyjson_val* c = d ? yyjson_obj_get(yyjson_doc_get_root(d), "calibration") : nullptr;
            yyjson_val* r = c ? yyjson_obj_get(c, "reading") : nullptr;
            yyjson_val* v = r ? yyjson_obj_get(r, key) : nullptr;
            const double x = v && yyjson_is_num(v) ? yyjson_get_num(v) : std::numeric_limits<double>::quiet_NaN();
            if (d) yyjson_doc_free(d);
            return x;
        };
        g_amp_step_at = 1000000 - 48000;
        g_amp_after = 0.125;
        handle_cal(R"({"type":"calibration","action":"read","input":1,"freq_hz":1000.0,"seconds":1.0,"averages":2})");
        check_num("averages 2: x_rms is the amplitude mean (0.25 + 0.125)/2/sqrt(2)", reading_num("x_rms_fs"),
                  0.1875 / std::sqrt(2.0), 1e-5);
        check_num("averages 2: the level 20 log10(0.1875) dBFS", reading_num("level_dbfs"), 20.0 * std::log10(0.1875),
                  1e-3);
        check_num("averages 2: the state's reading names 2 averages", reading_num("averages"), 2.0, 0.0);
        // The standard error of the mean (plan Section 95.10, Eq. 387, as decided in 95.11): the two values
        // 0.25/sqrt(2) and 0.125/sqrt(2) lie 0.0625/sqrt(2) either side of their mean 0.1875/sqrt(2), so
        // s = sqrt(2 (0.0625/sqrt(2))^2 / 1) = 0.0625 and s / (sqrt(2) x mean) = 0.0625 / 0.1875 = 1/3,
        // 333 333 ppm, which the reply gives in whole ppm.
        check_num("averages 2: the standard error of the mean, 1/3", reading_num("std_error"), 1.0 / 3.0, 1e-6);
        check_panel("averages 2: the reply gives the mean, its readings and its standard error", "inputs",
                    "input 2: -14.540 dBFS at 1000.00 Hz, rms 0.132583 FS, the mean of 2 readings of 1 s, "
                    "standard error 333333 ppm", "ok", "1");
        handle_cal(R"({"type":"calibration","action":"read","input":1,"freq_hz":1000.0,"seconds":1.0})");
        check_num("without averages: the newest second alone, 0.125/sqrt(2)", reading_num("x_rms_fs"),
                  0.125 / std::sqrt(2.0), 1e-5);
        check_num("without averages: the state's reading names 1 average", reading_num("averages"), 1.0, 0.0);
        check_bool("without averages: no standard error (null in the state)", std::isnan(reading_num("std_error")),
                   true);
        check_bool("without averages: the reply gives none",
                   cal_panel("inputs", "text").find("standard error") == std::string::npos, true);
        handle_cal(R"({"type":"calibration","action":"read","input":1,"freq_hz":1000.0,"seconds":1.0,"averages":10})");
        check_num("averages 10: nine seconds of 0.25 and one of 0.125, (9 x 0.25 + 0.125)/10/sqrt(2)",
                  reading_num("x_rms_fs"), (9 * 0.25 + 0.125) / 10.0 / std::sqrt(2.0), 1e-5);
        // nine values 0.0125 above the mean of 0.2375 (peak) and one 0.1125 below: s = sqrt(0.0140625 / 9) =
        // 0.0395285 and s / (sqrt(10) x 0.2375) = 1/19, 52 632 ppm
        check_num("averages 10: the standard error of the mean, 1/19", reading_num("std_error"), 1.0 / 19.0, 1e-6);
        check_bool("averages 10: the reply gives 52632 ppm",
                   cal_panel("inputs", "text").find(", the mean of 10 readings of 1 s, standard error 52632 ppm") !=
                       std::string::npos,
                   true);
        // A newest second 10 ppm stronger than the one before: the two values lie 5 ppm either side of their mean,
        // so the standard error is 1e-5 / 2 / (1 + 0.5e-5), which the reply gives as 5 ppm, two digits. The
        // stand-in's samples are float32: each block repeats the same 48 sample values 1000 times, so their
        // rounding does not average away and moves the two seconds' ratio by a few 1e-9 (3.2e-9 measured).
        g_amp_after = 0.25 * (1.0 + 1e-5);
        handle_cal(R"({"type":"calibration","action":"read","input":1,"freq_hz":1000.0,"seconds":1.0,"averages":2})");
        check_num("averages 2, 10 ppm apart: the standard error, 5 ppm", reading_num("std_error"),
                  1e-5 / 2.0 / (1.0 + 0.5e-5), 1e-8);
        check_bool("averages 2, 10 ppm apart: the reply gives 5 ppm",
                   cal_panel("inputs", "text").find(", the mean of 2 readings of 1 s, standard error 5 ppm") !=
                       std::string::npos,
                   true);
        // Three equal seconds: no spread beyond the arithmetic's rounding, given as less than 0.001 ppm
        g_amp_after = 0.25;
        handle_cal(R"({"type":"calibration","action":"read","input":1,"freq_hz":1000.0,"seconds":1.0,"averages":3})");
        check_num("averages 3 of equal seconds: the standard error below 1e-9", reading_num("std_error"), 0.0, 1e-9);
        check_bool("averages 3 of equal seconds: the reply gives less than 0.001 ppm",
                   cal_panel("inputs", "text").find("standard error less than 0.001 ppm") != std::string::npos,
                   true);
        // An earlier second that clipped makes the average a warning; the newest second alone did not clip.
        g_amp_after = 0.25;
        g_sine_amp = 1.0;
        handle_cal(R"({"type":"calibration","action":"read","input":1,"freq_hz":1000.0,"seconds":1.0,"averages":3})");
        check_panel("averages 3 over a second that clipped: a warning", "inputs", "input 2: *", "warning", "1");
        check_bool("averages 3 over a second that clipped: its reply says so",
                   cal_panel("inputs", "text").find("readings of 1 s, standard error 333333 ppm; the input clipped") !=
                       std::string::npos,
                   true);
        handle_cal(R"({"type":"calibration","action":"read","input":1,"freq_hz":1000.0,"seconds":1.0,"averages":1})");
        check_panel("averages 1 over the newest second, which did not clip: ok", "inputs", "input 2: -12.04*", "ok",
                    "1");
        g_sine_amp = 0.25;
        g_amp_step_at = 0;
        // Refused: a number of averages outside 1 to 10 or not whole; the reading in force stays
        for (const char* bad : {"11", "0", "2.5", "-1", "\"x\""}) {
            handle_cal(std::string(R"({"type":"calibration","action":"read","input":1,"freq_hz":1000.0,"averages":)") +
                       bad + "}");
            check_panel((std::string("averages ") + bad + " refused").c_str(), "inputs",
                        "refused: the averages must be a whole number from 1 to 10", "error", "1");
        }
        check_num("the refusals left the reading in force (1 average)", reading_num("averages"), 1.0, 0.0);
        handle_cal(R"({"type":"calibration","action":"read","input":1,"freq_hz":1000.0,"averages":null})");
        check_panel("averages null: one second, as without it", "inputs", "input 2: -12.04*", "ok", "1");
    }
    handle_cal(R"({"type":"calibration","action":"set_output","output":1,"v_dmm":0.5,"a_fs":0.251188643150958})");
    double kout = 0.0;
    check_bool("K_out stored", cal_k("output", 1, &kout), true);
    check_num("K_out value", kout, std::sqrt(2.0) * 0.5 / std::pow(10.0, -12.0 / 20.0), 1e-9);
    check_panel("set_output with a_fs", "outputs", "output 2: K = 2.81504 V/FS", "ok", "1");

    // Without a_fs, K_out comes from the peak the tone plays at, as the engine applied it (ui_audit CAL-16): a tone
    // asked at -3 dBFS and held at a level limit of 0.5 FS (-6.02 dBFS) gives K = sqrt(2) 0.5 V / 0.5 = sqrt(2) V/FS,
    // not sqrt(2) 0.5 V / 10^(-3/20).
    g_level_limit = 0.5;
    handle_cal(R"({"type":"calibration","action":"tone","output":1,"dbfs":-3.0})");
    g_level_limit = 1.0;
    // The tone held at the level limit: a warning that names the level it plays at, told from the level the engine
    // applied (ui_audit CAL-8)
    check_panel("a tone held at the level limit", "outputs", "output 2: held at the level limit, -6.02 dBFS peak",
                "warning", "1");
    handle_cal(R"({"type":"calibration","action":"set_output","output":1,"v_dmm":0.5})");
    check_bool("set_output without a_fs: K_out stored", cal_k("output", 1, &kout), true);
    check_num("set_output without a_fs: K_out from the held peak, sqrt(2) 0.5 / 0.5", kout, std::sqrt(2.0), 1e-9);
    check_str("set_output without a_fs: the reply names the peak used", cal_message(),
              "output 2: K = 1.41421 V/FS, from the tone's peak of -6.02 dBFS");
    check_panel("set_output without a_fs", "outputs", "output 2: K = 1.41421 V/FS, from the tone's peak of -6.02 dBFS",
                "ok", "1");
    double kout_other = 0.0;
    handle_cal(R"({"type":"calibration","action":"set_output","output":0,"v_dmm":0.5})");
    check_bool("set_output on an output the tone does not play on: no K_out", cal_k("output", 0, &kout_other), false);
    check_str("set_output on an output the tone does not play on: refused", cal_message(),
              "refused: the tone does not play on output 1; play it there and read the DMM first");
    check_panel("set_output on an output the tone does not play on", "outputs",
                "refused: the tone does not play on output 1; play it there and read the DMM first", "error", "0");
    // Stop sent from another output's row stops tone 1 without moving it there (ui_audit CAL-11): its outputs stay
    // as they were, output 2 (mask 2), so that it starts again where it played.
    handle_cal(R"({"type":"calibration","action":"tone","output":0,"on":false})");
    {
        const GenTone* t0 = gen_tone_data(0);
        check_bool("Stop from output 1's row: tone 1 off", t0 != nullptr && !t0->on, true);
        check_num("Stop from output 1's row: tone 1's outputs kept (mask 2)", t0 ? static_cast<double>(t0->channels) : -1.0,
                  2.0, 0.0);
    }
    check_panel("Stop from output 1's row", "outputs", "tone off", "ok", "0");
    handle_cal(R"({"type":"calibration","action":"tone","output":1,"on":false})");
    check_panel("the tone off", "outputs", "tone off", "ok", "1");
    handle_cal(R"({"type":"calibration","action":"set_output","output":1,"v_dmm":0.25})");
    check_bool("set_output with the tone off: K_out kept", cal_k("output", 1, &kout), true);
    check_num("set_output with the tone off: K_out unchanged", kout, std::sqrt(2.0), 1e-9);
    check_str("set_output with the tone off: refused", cal_message(),
              "refused: the tone does not play on output 2; play it there and read the DMM first");
    handle_cal(R"({"type":"calibration","action":"tone","output":1,"on":false})");
    check_panel("Off again, for a tone that does not play: no older reply repeated", "outputs", "tone off", "ok", "1");

    handle_cal(R"({"type":"calibration","action":"set_input","input":1,"v_dmm":1.0})");
    double kin = 0.0;
    check_bool("K_in stored", cal_k("input", 1, &kin), true);
    check_num("K_in value", kin, 1.0 / (0.25 / std::sqrt(2.0)), 1e-3);
    check_panel("set_input", "inputs", "input 2: K = *", "ok", "1");

    handle_cal(R"({"type":"calibration","action":"set_spl","input":1,"l_cal_db":94.0})");
    double lfs = 0.0;
    check_bool("L_FS from calibrator stored", cal_fs_spl(1, &lfs), true);
    check_num("L_FS from calibrator", lfs, 94.0 - 20.0 * std::log10(0.25), 0.01);
    check_panel("set_spl: the sound pressure's own panel", "spl", "input 2: a full-scale sine is 106.04 dB SPL", "ok",
                "1");
    check_panel("set_spl: the inputs panel keeps its reply", "inputs", "input 2: K = *", "ok", "1");

    // The last reading is of input 2: it sets neither input 1's K nor its L_FS (ui_audit CAL-17).
    {
        double other = 0.0;
        handle_cal(R"({"type":"calibration","action":"set_input","input":0,"v_dmm":1.0})");
        check_bool("set_input on input 1 after a reading of input 2: no K_in", cal_k("input", 0, &other), false);
        check_str("set_input on input 1 after a reading of input 2: refused", cal_message(),
                  "refused: read input 1 first; the last reading is of input 2");
        check_panel("set_input on input 1 after a reading of input 2", "inputs",
                    "refused: read input 1 first; the last reading is of input 2", "error", "0");
        handle_cal(R"({"type":"calibration","action":"set_spl","input":0,"l_cal_db":94.0})");
        check_bool("set_spl on input 1 after a reading of input 2: no L_FS", cal_fs_spl(0, &other), false);
        check_str("set_spl on input 1 after a reading of input 2: refused", cal_message(),
                  "refused: read input 1 first; the last reading is of input 2");
        check_panel("set_spl on input 1 after a reading of input 2", "spl",
                    "refused: read input 1 first; the last reading is of input 2", "error", "0");
    }

    // While the Sweeps page's sweep plays tone 0, the Calibration page's tone is refused (interfaces.md, Section 26.3;
    // ui_audit CAL-8): no command goes to the engine and the reply is a refusal.
    {
        calibration_set_sweep_hook_for_check(sweep_plays_tone0);
        g_cmds.clear();
        handle_cal(R"({"type":"calibration","action":"tone","output":0,"dbfs":-20.0})");
        check_num("tone during a sweep: commands sent", static_cast<double>(g_cmds.size()), 0.0, 0.0);
        check_str("tone during a sweep: refused", cal_message(),
                  "refused: the sweep on the Sweeps page is using the tone");
        check_panel("tone during a sweep", "outputs", "refused: the sweep on the Sweeps page is using the tone", "error",
                    "0");
        calibration_set_sweep_hook_for_check(nullptr);
    }

    handle_cal(R"({"type":"calibration","action":"set_sensitivity","input":1,"s_v_per_pa":0.02})");
    check_bool("L_FS from sensitivity stored", cal_fs_spl(1, &lfs), true);
    check_num("L_FS from sensitivity", lfs, cal_fs_spl_from_sensitivity(kin, 0.02), 1e-12);
    check_panel("set_sensitivity", "spl", "input 2: a full-scale sine is *", "ok", "1");

    // The refusals in the page's words, not the request's keys (ui_audit CAL-19), each in its panel with the channel
    // it concerns (null where the request named none)
    {
        struct Refusal {
            const char* request;
            const char* panel;
            const char* text;
            const char* channel;
        };
        const Refusal refusals[] = {
            {R"({"type":"calibration","action":"tone","on":true,"dbfs":-20.0})", "outputs",
             "refused: the output is missing or not a whole number", "null"},
            {R"({"type":"calibration","action":"tone","output":40,"on":true,"dbfs":-20.0})", "outputs",
             "refused: the output must be one of 1 to 32", "null"},
            {R"({"type":"calibration","action":"tone","output":0,"on":true})", "outputs",
             "refused: output 1: the tone's level is not a number", "0"},
            {R"({"type":"calibration","action":"set_output","output":0,"v_dmm":null})", "outputs",
             "refused: output 1: enter the DMM's reading in V rms", "0"},
            {R"({"type":"calibration","action":"read"})", "inputs",
             "refused: the input is missing or not a whole number", "null"},
            {R"({"type":"calibration","action":"read","input":5})", "inputs", "refused: there is no input 6", "5"},
            {R"({"type":"calibration","action":"set_input","input":1})", "inputs",
             "refused: input 2: enter the DMM's reading in V rms", "1"},
            {R"({"type":"calibration","action":"set_spl","input":1})", "spl",
             "refused: input 2: enter the calibrator's level in dB SPL", "1"},
            {R"({"type":"calibration","action":"set_sensitivity","input":1,"s_v_per_pa":null})", "spl",
             "refused: input 2: enter the microphone's sensitivity in mV/Pa", "1"},
            {R"({"type":"calibration","action":"set_sensitivity","input":1,"s_v_per_pa":0})", "spl",
             "refused: input 2: the sensitivity must be above 0", "1"},
            {R"({"type":"calibration","action":"set_sensitivity","input":0,"s_v_per_pa":0.01})", "spl",
             "refused: input 1: needs the input's factor K first", "0"},
            {R"({"type":"calibration","action":"curve_csv","input":0,"source":"csv"})", "curves",
             "refused: input 1: no curve file was sent", "0"},
            {R"({"type":"calibration","action":"curve_csv","input":0,"text":"20 0\n"})", "curves",
             "refused: input 1: a curve needs at least two lines of frequency and gain", "0"},
            {R"({"type":"calibration","action":"curve_settings","input":0,"range_rule":"hold"})", "curves",
             "refused: input 1 has no curve", "0"},
            {R"({"type":"calibration","action":"curve_from_fra"})", "curves",
             "refused: the input is missing or not a whole number", "null"},
            {R"({"type":"calibration","action":"compensation","tolerance_db":10})", "compensation",
             "refused: the tolerance must be 0.005 to 3 dB", "null"},
            {R"({"type":"calibration","action":"import_csv","part":"factors"})", "file", "refused: no CSV file was sent",
             "null"},
            {R"({"type":"calibration","action":"import_csv","part":"other","text":""})", "file",
             "refused: the import must be of factors or sound-pressure offsets", "null"},
            {R"({"type":"calibration","action":"file","op":"load"})", "file", "refused: choose a saved calibration",
             "null"},
            {R"({"type":"calibration","action":"file","op":"delete"})", "file", "refused: choose a saved calibration",
             "null"},
            {R"({"type":"calibration","action":"file","op":"rename"})", "file",
             "refused: the file operation must be new, save, load, delete, clear or settings", "null"},
        };
        for (const Refusal& r : refusals) {
            handle_cal(r.request);
            check_panel(std::string("CAL-19 ") + r.request, r.panel, r.text, "error", r.channel);
            check_str(std::string("CAL-19 ") + r.request + ": calibration.message, the last reply", cal_message(),
                      r.text);
        }
        // An action that no panel sends: calibration.message alone, every panel's reply left as it was
        handle_cal(R"({"type":"calibration","action":"nonsense"})");
        check_str("an action no panel sends: calibration.message", cal_message(), "refused: unknown action 'nonsense'");
        check_panel("an action no panel sends: the file panel's reply kept", "file",
                    "refused: the file operation must be new, save, load, delete, clear or settings", "error", "null");
        check_panel("an action no panel sends: the spl panel's reply kept", "spl",
                    "refused: input 1: needs the input's factor K first", "error", "0");
    }

    // 5b. Curve CSV & equaliser & corrections
    g_sent.clear();
    {
        yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
        yyjson_mut_val* o = yyjson_mut_obj(d);
        jset_str(d, o, "type", "calibration");
        jset_str(d, o, "action", "curve_csv");
        jset_int(d, o, "input", 1);
        jset_str(d, o, "source", "mic");
        jset_str(d, o, "file", "rew.cal");
        jset_str(d, o, "text", yyjson_get_str(yyjson_obj_get(yyjson_arr_get(yyjson_obj_get(root, "curves"), 0), "text")));
        const std::string msg = json_text(d, o);
        yyjson_mut_doc_free(d);
        handle_cal(msg);
    }
    check_bool("calibration_view sent after curve_csv",
               !g_sent.empty() && g_sent.back().find("\"type\":\"calibration_view\"") != std::string::npos, true);
    // REW's example file has no sensitivity line: a plain confirmation
    check_panel("curve_csv", "curves", "input 2: curve of 10 points read", "ok", "1");

    // CAL-15: the Filters page's reply before the compensation's reload, here a refusal that changed nothing
    handle_filter(R"({"type":"filter","action":"apply","channels":[1],"highpass":{"on":true,"order":12}})");
    const std::string filter_before = filter_message();
    check_str("CAL-15: the Filters page's reply before", filter_before, "the high-pass order must be 1 to 8");

    g_cmds.clear();
    handle_cal(R"({"type":"calibration","action":"compensation","on":true})");
    check_bool("compensation on", cal_compensation_on(), true);
    check_panel("compensation on", "compensation", "compensation on: input 2, *", "ok", "null");
    // the reload put input 2's equaliser in the engine without rewriting the Filters page's reply ("applied: ...")
    check_str("CAL-15: a compensation action leaves filter.message as it was", filter_message(), filter_before);
    check_panel("compensation on: the curves panel keeps its reply", "curves", "input 2: curve of 10 points read", "ok",
                "1");
    check_bool("channel 1 has eq", cal_has_eq(1), true);
    std::vector<FilterRow> eqr;
    cal_eq_rows(1, &eqr);
    check_bool("eq_rows count in [2, 16]", eqr.size() >= 2 && eqr.size() <= 16, true);
    {
        size_t n_loads = 0;
        int64_t apply_ch1_count = -1;
        for (const auto& c : g_cmds) {
            if (c.code == CMD_FILTER_LOAD) ++n_loads;
            if (c.code == CMD_FILTER_APPLY && c.iargs.size() >= 3 && c.iargs[2] == 2) apply_ch1_count = c.iargs[0];
        }
        check_num("compensation on: one CMD_FILTER_LOAD per biquad", static_cast<double>(n_loads),
                  static_cast<double>(eqr.size()), 0.0);
        check_num("compensation on: CMD_FILTER_APPLY under input 2 mask (2)", static_cast<double>(apply_ch1_count),
                  static_cast<double>(eqr.size()), 0.0);
    }

    // What went wrong in the reload is a warning in the panel that asked, after "; ": the compensation's (as before)
    // and now a curve's too, whose reload the Filters page's reply no longer carries (CAL-15). The settings sent are
    // those in force, so that the equaliser stays as designed above.
    g_refuse_filter = true;
    handle_cal(R"({"type":"calibration","action":"compensation","on":true})");
    check_panel("compensation on, the engine refusing the load", "compensation",
                "compensation on: input 2, " + std::to_string(eqr.size()) + " biquads, *", "warning", "null");
    check_bool("compensation on, the engine refusing the load: the reply ends with the engine's refusal",
               cal_panel("compensation", "text").size() >= 21 &&
                   cal_panel("compensation", "text").substr(cal_panel("compensation", "text").size() - 21) ==
                       "; refused: not stable",
               true);
    handle_cal(R"({"type":"calibration","action":"curve_settings","input":1,"range_rule":"taper"})");
    check_panel("curve settings, the engine refusing the load", "curves",
                "input 2: curve settings applied; refused: not stable", "warning", "1");
    check_str("the engine refusing the load: filter.message still as it was (CAL-15)", filter_message(), filter_before);
    g_refuse_filter = false;
    handle_cal(R"({"type":"calibration","action":"compensation","on":true})");
    check_panel("compensation on again, the load taken", "compensation", "compensation on: input 2, *", "ok", "null");

    // FRA correction
    {
        std::vector<std::vector<double>> rows(10, std::vector<double>(3, 0.0));
        rows[0] = {100.0, 1000.0, 5000.0};
        for (int r : {3, 4, 5}) rows[r] = {kNaN, kNaN, kNaN};
        rows[6] = {-60.0, -60.0, -60.0};
        rows[7] = {-70.0, -70.0, -70.0};
        rows[8] = {-80.0, -80.0, -80.0};
        rows[9] = {-90.0, -90.0, -90.0};
        auto rows_raw = rows;
        const bool chg = cal_fra_correct(&rows_raw, 1, -1, false);
        const std::complex<double> h5k = cal_eq_response_c(1, 5000.0);
        check_bool("fra_correct raw changed", chg, true);
        check_num("fra_correct 5 kHz gain", rows_raw[1][2], db_abs(h5k), 1e-9);
        auto rows_flt = rows;
        check_bool("fra_correct filtered untouched", cal_fra_correct(&rows_flt, 1, -1, true), false);
        check_num("fra_correct filtered gain", rows_flt[1][2], 0.0, 0.0);
    }

    // Lock-in factor
    {
        double lre = 0.0, lim = 0.0;
        check_bool("lockin_factor ch1 5kHz", cal_lockin_factor(1, 5000.0, &lre, &lim), true);
        const std::complex<double> h5k = cal_eq_response_c(1, 5000.0);
        check_num("lockin_factor |K H_eq|", std::abs(std::complex<double>(lre, lim)), kin * std::abs(h5k), 1e-9);
        check_bool("lockin_factor ch0 (no K) -> false", cal_lockin_factor(0, 5000.0, &lre, &lim), false);
    }

    // Gate correction
    {
        FraImpulse imp = {};
        imp.response = 1;
        imp.reference = -1;
        imp.filtered = false;
        FraGateResult gr = {};
        gr.ok = true;
        gr.freq_hz = {100.0, 1000.0, 5000.0};
        gr.mag_db = {0.0, 0.0, 0.0};
        gr.phase_deg = {0.0, 0.0, 0.0};
        gr.unwrapped_phase_deg = {0.0, 0.0, kNaN};
        cal_gate_correct(&gr, imp);
        const std::complex<double> h5k = cal_eq_response_c(1, 5000.0);
        check_bool("gate_correct sets equaliser_corrected", gr.equaliser_corrected, true);
        check_num("gate_correct 5 kHz mag", gr.mag_db[2], db_abs(h5k), 1e-9);
        check_num("gate_correct 5 kHz phase", gr.phase_deg[2], std::arg(h5k) * (180.0 / kPi), 1e-9);
        check_bool("gate_correct NaN unwrapped preserved", std::isnan(gr.unwrapped_phase_deg[2]), true);
    }

    // Sweep compensate
    {
        const size_t n = static_cast<size_t>(0.3 * 48000.0);
        const size_t pre = static_cast<size_t>(0.1 * 48000.0);
        std::vector<double> tone(n);
        for (size_t i = 0; i < n; ++i) tone[i] = 0.1 * std::sin(2.0 * kPi * 5000.0 * static_cast<double>(i) / 48000.0);
        std::vector<double> y;
        cal_compensate(1, tone, pre, &y);
        check_num("compensate length", static_cast<double>(y.size()), static_cast<double>(n - pre), 0.0);
        double s2 = 0.0;
        for (double v : y) s2 += v * v;
        const double rms = std::sqrt(s2 / static_cast<double>(y.size()));
        const double h5k_abs = std::abs(cal_eq_response_c(1, 5000.0));
        check_num("compensate 5 kHz rms", rms, h5k_abs * 0.1 / std::sqrt(2.0), 2e-4 * h5k_abs);

        std::vector<double> y0;
        cal_compensate(0, tone, pre, &y0);
        double max_d = 0.0;
        for (size_t i = 0; i < y0.size(); ++i) max_d = std::max(max_d, std::fabs(y0[i] - tone[pre + i]));
        check_num("compensate channel without eq unchanged", max_d, 0.0, 0.0);
    }

    // 5c. Volume status warning
    {
        std::string vmsg;
        check_bool("volume ok when unchanged", cal_volume_status(&vmsg), true);
        env.output_slot.volume_db = -10.0;
        check_bool("volume warning when output moved 4 dB", cal_volume_status(&vmsg), false);
        // The opening names the system's volume: Windows' on Windows, the system's elsewhere (ui_audit CAL-4)
        check_str("volume warning text", vmsg, kVolumeLead + "output -10.00 dB (calibrated at -6.00 dB)");
        // Each direction apart in the state, so that a page converting only inputs does not warn of the output's
        // volume (ui_audit MTR-6, MAIN-9); the combined fields stay
        const std::string out_part = "output -10.00 dB (calibrated at -6.00 dB)";
        check_str("state volume_input_ok, the output moved", cal_state_text("volume_input_ok"), "true");
        check_str("state volume_input_message, the output moved", cal_state_text("volume_input_message"), "");
        check_str("state volume_output_ok, the output moved", cal_state_text("volume_output_ok"), "false");
        check_str("state volume_output_message, the output moved", cal_state_text("volume_output_message"),
                  kVolumeLead + out_part);
        check_str("state volume_ok, the output moved", cal_state_text("volume_ok"), "false");
        check_str("state volume_message, the output moved", cal_state_text("volume_message"), kVolumeLead + out_part);
        env.input_slot.volume_db = 3.0;
        const std::string in_part = "input +3.00 dB (calibrated at +0.00 dB)";
        check_str("state volume_input_ok, both moved", cal_state_text("volume_input_ok"), "false");
        check_str("state volume_input_message, both moved", cal_state_text("volume_input_message"),
                  kVolumeLead + in_part);
        check_str("state volume_output_message, both moved", cal_state_text("volume_output_message"),
                  kVolumeLead + out_part);
        check_str("state volume_message, both moved", cal_state_text("volume_message"),
                  kVolumeLead + in_part + "; " + out_part);
        env.input_slot.volume_db = 0.0;
        env.output_slot.volume_db = -6.0;
        check_str("state volume_input_ok, neither moved", cal_state_text("volume_input_ok"), "true");
        check_str("state volume_output_ok, neither moved", cal_state_text("volume_output_ok"), "true");
        check_str("state volume_message, neither moved", cal_state_text("volume_message"), "");
    }

    // 5d. File save / new / load / CSV export & import, with the unsaved flag of each (ui_audit.md, CAL-24): the factors
    // and curves set above are changes no file holds; Save, New and Load leave none; a change, an import, a refused
    // request (none) and a deletion of the file in force
    {
        check_str("CAL-24: the factors and curves set above are unsaved", cal_state_text("unsaved"), "true");
        handle_cal(R"({"type":"calibration","action":"file","op":"save","name":"bench state 1","note":"check"})");
        check_panel("save", "file", "saved bench state 1", "ok", "null");
        check_str("CAL-24: after Save nothing is unsaved", cal_state_text("unsaved"), "false");
        handle_cal(R"({"type":"calibration","action":"read","input":1,"freq_hz":1000.0,"seconds":1.0})");
        handle_cal(R"({"type":"calibration","action":"tone","output":1,"on":false})");
        handle_cal(R"({"type":"calibration","action":"set_input","input":"x","v_dmm":1.0})");
        check_str("CAL-24: a reading, the tone and a refused request change nothing that is saved",
                  cal_state_text("unsaved"), "false");
        handle_cal(R"({"type":"calibration","action":"file","op":"settings","f_cal_hz":1000.0})");
        check_str("CAL-24: the calibration frequency kept is unsaved", cal_state_text("unsaved"), "true");
        handle_cal(R"({"type":"calibration","action":"file","op":"save","name":"bench state 1","note":"check"})");
        std::string csv_in;
        check_bool("csv_part inputs", cal_csv_part("inputs", &csv_in), true);
        std::string csv_c1;
        check_bool("csv_part curve-1", cal_csv_part("curve-1", &csv_c1), true);

        handle_cal(R"({"type":"calibration","action":"file","op":"new"})");
        check_str("CAL-24: a new calibration has nothing unsaved", cal_state_text("unsaved"), "false");
        double tmpk = 0.0;
        check_bool("after new: no K_in", cal_k("input", 1, &tmpk), false);
        check_bool("after new: csv_part curve-1 -> false", cal_csv_part("curve-1", &csv_c1), false);
        check_panel("new", "file", "a new calibration", "ok", "null");
        check_str("CAL-15: a new calibration leaves filter.message as it was", filter_message(), filter_before);

        handle_cal(R"({"type":"calibration","action":"file","op":"load","name":"bench state 1"})");
        check_bool("after load: K_in restored", cal_k("input", 1, &tmpk), true);
        check_num("after load: K_in matches", tmpk, kin, 1e-12);
        std::vector<FilterRow> eqr2;
        cal_eq_rows(1, &eqr2);
        check_num("after load: eq biquads count matches", static_cast<double>(eqr2.size()),
                  static_cast<double>(eqr.size()), 0.0);
        check_panel("load", "file", "loaded bench state 1", "ok", "null");
        check_str("CAL-24: a calibration loaded has nothing unsaved", cal_state_text("unsaved"), "false");
        check_str("CAL-15: a file loaded, its equaliser with it, leaves filter.message as it was", filter_message(),
                  filter_before);
        // No calibration (plan Section 29.10): New's empty calibration, current.txt removed so that the next start
        // loads none, the file kept; then the file loaded again for the checks that follow
        const fs::path cur_txt = tmp_dir / "calibration" / "current.txt";
        check_bool("before No calibration: current.txt is there", fs::exists(cur_txt), true);
        handle_cal(R"({"type":"calibration","action":"file","op":"clear"})");
        check_panel("No calibration", "file", "no calibration in force", "ok", "null");
        check_bool("No calibration: no K_in", cal_k("input", 1, &tmpk), false);
        check_bool("No calibration: no curve on input 2", cal_csv_part("curve-1", &csv_c1), false);
        std::vector<FilterRow> eqr3;
        cal_eq_rows(1, &eqr3);
        check_num("No calibration: input 2's equaliser biquads", static_cast<double>(eqr3.size()), 0.0, 0.0);
        check_bool("No calibration: current.txt removed", fs::exists(cur_txt), false);
        check_bool("No calibration: the file kept", fs::exists(tmp_dir / "calibration" / "bench state 1.json"), true);
        check_str("No calibration: nothing unsaved", cal_state_text("unsaved"), "false");
        check_str("No calibration: no name", cal_state_text("name"), "");
        {
            yyjson_mut_doc* ld = yyjson_mut_doc_new(nullptr);
            yyjson_mut_val* arr = yyjson_mut_arr(ld);
            cal_files_listing(ld, arr);
            const std::string listing = json_text(ld, arr);
            yyjson_mut_doc_free(ld);
            check_bool("No calibration: the listing marks no file in force",
                       listing.find("\"in_force\":true") == std::string::npos &&
                           listing.find("\"in_force\":false") != std::string::npos,
                       true);
        }
        handle_cal(R"({"type":"calibration","action":"file","op":"clear"})");
        check_panel("No calibration without current.txt", "file", "no calibration in force", "ok", "null");
        handle_cal(R"({"type":"calibration","action":"file","op":"load","name":"bench state 1"})");
        check_bool("loaded again after No calibration: K_in", cal_k("input", 1, &tmpk), true);
        check_bool("  current.txt written again", fs::exists(cur_txt), true);
        handle_cal(R"({"type":"calibration","action":"curve_settings","input":1,"clear":true})");
        check_panel("a curve removed", "curves", "input 2: curve removed", "ok", "1");
        check_str("CAL-24: a curve removed is unsaved", cal_state_text("unsaved"), "true");
        check_str("CAL-15: a curve removed leaves filter.message as it was", filter_message(), filter_before);

        handle_cal(R"({"type":"calibration","action":"file","op":"new"})");
        yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
        yyjson_mut_val* o = yyjson_mut_obj(d);
        jset_str(d, o, "type", "calibration");
        jset_str(d, o, "action", "import_csv");
        jset_str(d, o, "part", "factors");
        jset_str(d, o, "text", csv_in);
        const std::string imp_msg = json_text(d, o);
        yyjson_mut_doc_free(d);
        handle_cal(imp_msg);
        check_bool("import_csv inputs restored K_in", cal_k("input", 1, &tmpk), true);
        check_num("import_csv inputs K_in value", tmpk, kin, 1e-9);
        check_panel("import_csv", "file", "factors imported", "ok", "null");
        check_str("CAL-24: factors imported are unsaved", cal_state_text("unsaved"), "true");

        // State lists saved file
        yyjson_mut_doc* sd = yyjson_mut_doc_new(nullptr);
        yyjson_mut_val* sm = yyjson_mut_obj(sd);
        calibration_state(sd, sm);
        const std::string st_txt = json_text(sd, sm);
        yyjson_mut_doc_free(sd);
        check_bool("state lists bench state 1", st_txt.find("\"bench state 1\"") != std::string::npos, true);

        handle_cal(R"({"type":"calibration","action":"file","op":"delete","name":"bench state 1"})");
    }

    // 5e. A file's keys as Python keeps them: unknown keys survive a load and a save, a loopback curve has no
    // sensitivity keys, and an equaliser without a rate stays null (Python's None) in the state message
    {
        const std::string marker = "FORMAT-PLACEHOLDER";
        std::string file_text = std::string(R"({"format":"FORMAT-PLACEHOLDER","name":"keys check","note":"",)") +
                                R"("created":"2026-01-01 00:00:00","f_cal_hz":1000.0,"devices":{},"volume":{},)"
                                R"("instruments":"","x_top":1,"compensation":{"on":false,"tolerance_db":0.1,"x_comp":"c"},)"
                                R"("outputs":[{"channel":0,"k_v_per_fs":1.5,"v_dmm":null,"a_fs":null,"date":null,"x_out":[1,2]}],)"
                                R"("inputs":[{"channel":0,"k_v_per_fs":null,"v_dmm":null,"x_rms_fs":null,"fs_spl_db":null,)"
                                R"("l_cal_db":null,"s_v_per_pa":null,"date":null,"x_in":{"a":true},)"
                                R"("curve":{"source":"loopback","file":"FRA run 3","points":[[100.0,0.0],[1000.0,0.0],)"
                                R"([10000.0,1.0]],"range_rule":"taper","boost_limit_db":null,)"
                                R"("sos":[[1.0,0.0,0.0,1.0,0.0,0.0]],"max_error_db":0.01,"x_curve":"k"}}]})";
        auto read_text = [](const fs::path& p) {
            std::ifstream in(p, std::ios::binary);
            std::stringstream ss;
            ss << in.rdbuf();
            return ss.str();
        };
        // the format string the gateway expects, taken from a file it writes itself
        handle_cal(R"({"type":"calibration","action":"file","op":"new"})");
        handle_cal(R"({"type":"calibration","action":"file","op":"save","name":"format probe"})");
        const std::string probe = read_text(tmp_dir / "calibration" / "format probe.json");
        yyjson_doc* pd = yyjson_read(probe.data(), probe.size(), 0);
        const char* fmt = pd ? yyjson_get_str(yyjson_obj_get(yyjson_doc_get_root(pd), "format")) : nullptr;
        file_text.replace(file_text.find(marker), marker.size(), fmt ? fmt : "");
        if (pd) yyjson_doc_free(pd);
        {
            std::ofstream out(tmp_dir / "calibration" / "keys check.json", std::ios::binary);
            out << file_text;
        }
        env.stream_present = false;  // no input: the file's equaliser is not designed again on loading
        handle_cal(R"({"type":"calibration","action":"file","op":"load","name":"keys check"})");
        yyjson_mut_doc* sd = yyjson_mut_doc_new(nullptr);
        yyjson_mut_val* sm = yyjson_mut_obj(sd);
        calibration_state(sd, sm);
        const std::string st_txt = json_text(sd, sm);
        yyjson_mut_doc_free(sd);
        check_bool("keys: state's restored equaliser has fs null",
                   st_txt.find("\"biquads\":1,\"max_error_db\":0.01,\"fs\":null") != std::string::npos, true);
        handle_cal(R"({"type":"calibration","action":"file","op":"save","name":"keys check"})");
        env.stream_present = true;
        const std::string back = read_text(tmp_dir / "calibration" / "keys check.json");
        yyjson_doc* bd = yyjson_read(back.data(), back.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
        yyjson_val* br = bd ? yyjson_doc_get_root(bd) : nullptr;
        yyjson_val* bo = br ? yyjson_arr_get(yyjson_obj_get(br, "outputs"), 0) : nullptr;
        yyjson_val* bi = br ? yyjson_arr_get(yyjson_obj_get(br, "inputs"), 0) : nullptr;
        yyjson_val* bc = bi ? yyjson_obj_get(bi, "curve") : nullptr;
        check_bool("keys: file read back", br != nullptr && bo != nullptr && bc != nullptr, true);
        if (br && bo && bi && bc) {
            check_num("keys: top-level x_top kept", yyjson_get_num(yyjson_obj_get(br, "x_top")), 1.0, 0.0);
            const char* xc = yyjson_get_str(yyjson_obj_get(yyjson_obj_get(br, "compensation"), "x_comp"));
            check_str("keys: compensation x_comp kept", xc ? xc : "", "c");
            check_num("keys: output x_out kept", static_cast<double>(yyjson_arr_size(yyjson_obj_get(bo, "x_out"))),
                      2.0, 0.0);
            check_bool("keys: input x_in kept", yyjson_is_true(yyjson_obj_get(yyjson_obj_get(bi, "x_in"), "a")), true);
            const char* xk = yyjson_get_str(yyjson_obj_get(bc, "x_curve"));
            check_str("keys: curve x_curve kept", xk ? xk : "", "k");
            check_bool("keys: loopback curve has no sensitivity_dbfs", yyjson_obj_get(bc, "sensitivity_dbfs") == nullptr,
                       true);
            check_bool("keys: loopback curve has no sens_factor_db", yyjson_obj_get(bc, "sens_factor_db") == nullptr, true);
            check_bool("keys: curve fs stays null", yyjson_is_null(yyjson_obj_get(bc, "fs")), true);
        }
        if (bd) yyjson_doc_free(bd);
        handle_cal(R"({"type":"calibration","action":"file","op":"delete","name":"keys check"})");
        handle_cal(R"({"type":"calibration","action":"file","op":"delete","name":"format probe"})");
    }

    // 5f. An equaliser that cannot be designed again at the input's rate: the load that asks for it is refused (the
    // file panel's error), and the gateway's own attempt at a new rate is the compensation panel's warning, naming the
    // input (cal_refresh_for_rate; interfaces.md, Section 8.3: the gateway's own reply)
    {
        const std::string one_point =
            std::string(R"({"format":")") + kCalFormat + R"(","name":"one point","note":"",)"
            R"("created":"2026-01-01 00:00:00","f_cal_hz":1000.0,"devices":{},"volume":{},"instruments":"",)"
            R"("compensation":{"on":true,"tolerance_db":0.1},"outputs":[],)"
            R"("inputs":[{"channel":0,"k_v_per_fs":null,"v_dmm":null,"x_rms_fs":null,"fs_spl_db":null,)"
            R"("l_cal_db":null,"s_v_per_pa":null,"date":null,"curve":{"source":"csv","file":"one.csv",)"
            R"("points":[[1000.0,0.0]],"range_rule":"taper","boost_limit_db":null,)"
            R"("sos":[[1.0,0.0,0.0,1.0,0.0,0.0]],"max_error_db":0.01,"fs":44100.0}}]})";
        {
            std::ofstream out(tmp_dir / "calibration" / "one point.json", std::ios::binary);
            out << one_point;
        }
        const std::string previous_name = cal_state_text("name");
        handle_cal(R"({"type":"calibration","action":"file","op":"load","name":"one point"})");
        check_panel("a load whose equaliser cannot be designed at 48 kHz", "file",
                    "refused: input 1: invalid curve or sample rate", "error", "null");
        check_str("failed load keeps the previous file", cal_state_text("name"), previous_name);
        // Load at the saved rate so the filter is actually in use before the rate changes.
        env.stream_rate = 44100;
        handle_cal(R"({"type":"calibration","action":"file","op":"load","name":"one point"})");
        check_bool("stored filter loaded at 44.1 kHz", cal_has_eq(0), true);
        env.stream_rate = 48000;
        cal_refresh_for_rate();  // as the gateway does after a new rate, on its own
        check_panel("the gateway's own design again at the rate", "compensation",
                    "input 1: invalid curve or sample rate", "warning", "0");
        check_str("the gateway's own design again: calibration.message", cal_message(),
                  "input 1: invalid curve or sample rate");
        handle_cal(R"({"type":"calibration","action":"file","op":"new"})");
        handle_cal(R"({"type":"calibration","action":"file","op":"delete","name":"one point"})");
        check_panel("deleted", "file", "deleted one point", "ok", "null");
    }

    // 5g. A curve previewed before it applies (interfaces.md, Sections 22.4 and 22.5): the preview answers only the page
    // that asked, stores and reloads nothing, and shows the equaliser that applying the same curve loads; the view's
    // traces (the curve at 0 dB at f_cal within its range, the compensated result, the phase); the FRA run pinned
    // between a preview and its Apply.
    {
        const double nan = std::numeric_limits<double>::quiet_NaN();
        auto sget = [](yyjson_val* o, const char* k) {
            yyjson_val* v = o ? yyjson_obj_get(o, k) : nullptr;
            if (v && yyjson_is_str(v)) return std::string(yyjson_get_str(v));
            return std::string(v && yyjson_is_null(v) ? "null" : "(absent)");
        };
        auto nget = [nan](yyjson_val* o, const char* k) {
            yyjson_val* v = o ? yyjson_obj_get(o, k) : nullptr;
            return v && yyjson_is_num(v) ? yyjson_get_num(v) : nan;
        };
        // a request for one input with a file's text: curve_preview (from = file) or curve_csv
        auto file_msg = [](const char* action, int input, const std::string& name, const std::string& text,
                           const std::string& extra) {
            yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
            yyjson_mut_val* o = yyjson_mut_obj(d);
            jset_str(d, o, "type", "calibration");
            jset_str(d, o, "action", action);
            jset_int(d, o, "input", input);
            if (std::strcmp(action, "curve_preview") == 0) jset_str(d, o, "from", "file");
            jset_str(d, o, "source", "csv");
            jset_str(d, o, "file", name.c_str());
            jset_str(d, o, "text", text.c_str());
            std::string s = json_text(d, o);
            yyjson_mut_doc_free(d);
            if (!extra.empty()) s = s.substr(0, s.size() - 1) + "," + extra + "}";
            return s;
        };
        // the last message of a type among those sent, read back (null when there is none; the caller frees it)
        auto last_of = [](const char* type) -> yyjson_doc* {
            for (size_t i = g_sent.size(); i-- > 0;)
                if (g_sent[i].find(std::string("\"type\":\"") + type + "\"") != std::string::npos)
                    return yyjson_read(g_sent[i].data(), g_sent[i].size(), 0);
            return nullptr;
        };

        handle_cal(R"({"type":"calibration","action":"file","op":"new"})");
        const std::string rew =
            yyjson_get_str(yyjson_obj_get(yyjson_arr_get(yyjson_obj_get(root, "curves"), 0), "text"));
        const std::string unsaved_before = cal_state_text("unsaved");

        // a file previewed on input 1, from page 7
        g_sent.clear();
        g_sent_where.clear();
        g_cmds.clear();
        handle_cal_from(file_msg("curve_preview", 0, "rew.txt", rew, ""), 7);
        check_num("preview: one message sent", static_cast<double>(g_sent.size()), 1.0, 0.0);
        check_bool("preview: sent to the page that asked (target 2, page 7) only",
                   g_sent_where.size() == 1 && g_sent_where[0].first == 2 && g_sent_where[0].second == 7, true);
        check_num("preview: no engine command (nothing loaded)", static_cast<double>(g_cmds.size()), 0.0, 0.0);
        check_str("preview: the unsaved flag as it was", cal_state_text("unsaved"), unsaved_before);
        check_panel("preview of a file", "curves", "input 1: preview of rew.txt, 10 points", "ok", "0");
        {
            yyjson_doc* sd = cal_state_doc();
            yyjson_val* ins =
                sd ? yyjson_obj_get(yyjson_obj_get(yyjson_doc_get_root(sd), "calibration"), "inputs") : nullptr;
            bool has_curve = false;
            size_t i, n;
            yyjson_val* e;
            if (ins && yyjson_is_arr(ins)) {
                yyjson_arr_foreach(ins, i, n, e) {
                    yyjson_val* cv = yyjson_obj_get(e, "curve");
                    if (yyjson_get_int(yyjson_obj_get(e, "channel")) == 0 && cv && !yyjson_is_null(cv)) has_curve = true;
                }
            }
            check_bool("preview: input 1 still has no curve", has_curve, false);
            if (sd) yyjson_doc_free(sd);
        }
        yyjson_doc* pd = last_of("calibration_preview");
        yyjson_val* pr = pd ? yyjson_doc_get_root(pd) : nullptr;
        check_bool("preview: calibration_preview read back", pr != nullptr, true);
        check_num("preview: input", nget(pr, "input"), 0.0, 0.0);
        check_str("preview: source", sget(pr, "source"), "csv");
        check_str("preview: run (a file has none)", sget(pr, "run"), "null");
        check_num("preview: points", nget(pr, "points"), 10.0, 0.0);
        check_str("preview: design_error", sget(pr, "design_error"), "null");
        const double perr = nget(pr, "max_error_db");
        check_bool("preview: an equaliser of 1 to 16 biquads", nget(pr, "biquads") >= 1.0 && nget(pr, "biquads") <= 16.0,
                   true);
        check_bool("preview: its largest error within the tolerance (0.1 dB)", perr <= 0.1, true);
        const std::vector<double> f = num_array(pr, "f"), resp = num_array(pr, "response_db"),
                                  real = num_array(pr, "realised_db"), comp = num_array(pr, "compensated_db"),
                                  rdeg = num_array(pr, "response_deg"), qdeg = num_array(pr, "realised_deg");
        const double f_lo = nget(pr, "f_lo"), f_hi = nget(pr, "f_hi");
        check_num("preview: 200 frequencies", static_cast<double>(f.size()), 200.0, 0.0);
        size_t wrong_null = 0, finite_deg = 0, finite_qdeg = 0;
        double worst_sum = 0.0, worst_comp = 0.0, at_cal = nan;
        for (size_t i = 0; i < f.size() && i < resp.size() && i < real.size() && i < comp.size(); ++i) {
            const bool inside = f[i] >= f_lo * (1 - 1e-9) && f[i] <= f_hi * (1 + 1e-9);
            if (inside != std::isfinite(resp[i])) ++wrong_null;
            if (i < rdeg.size() && std::isfinite(rdeg[i])) ++finite_deg;
            if (i < qdeg.size() && std::isfinite(qdeg[i])) ++finite_qdeg;
            if (inside) {
                worst_sum = std::max(worst_sum, std::fabs(comp[i] - (resp[i] + real[i])));
                worst_comp = std::max(worst_comp, std::fabs(comp[i]));
            }
            if (i + 1 < f.size() && f[i] <= 1000.0 && f[i + 1] > 1000.0 && i + 1 < resp.size()) {
                const double u = (std::log10(1000.0) - std::log10(f[i])) / (std::log10(f[i + 1]) - std::log10(f[i]));
                at_cal = resp[i] + u * (resp[i + 1] - resp[i]);
            }
        }
        check_num("preview: response_db present exactly within the curve's range (misplaced values)",
                  static_cast<double>(wrong_null), 0.0, 0.0);
        check_num("preview: response_db at f_cal (1 kHz)", at_cal, 0.0, 0.05);
        check_num("preview: compensated_db = response_db + realised_db (largest difference)", worst_sum, 0.0, 2e-4);
        // The design counts its largest error at its own 160 frequencies; on the view's 200, near the corners of REW's
        // ten-point curve, the residual is larger (0.18 dB against 0.071 dB at 48 kHz; interfaces.md, Section 22.4).
        check_num("preview: compensated_db, the residual over the range (largest, dB; the design's own grid gives less)",
                  worst_comp, 0.0, 0.25);
        check_bool("preview: the residual over the range at least the design's largest error", worst_comp >= perr - 1e-3,
                   true);
        check_num("preview: response_deg all null (the file has no phase)", static_cast<double>(finite_deg), 0.0, 0.0);
        check_num("preview: realised_deg on every frequency", static_cast<double>(finite_qdeg), 200.0, 0.0);

        // Apply: curve_csv with the same text loads the equaliser the preview showed
        g_sent.clear();
        handle_cal_from(file_msg("curve_csv", 0, "rew.txt", rew, ""), 7);
        check_panel("Apply of the previewed file", "curves", "input 1: curve of 10 points read", "ok", "0");
        yyjson_doc* vd = last_of("calibration_view");
        yyjson_val* vin = vd ? yyjson_arr_get(yyjson_obj_get(yyjson_doc_get_root(vd), "inputs"), 0) : nullptr;
        const std::vector<double> vreal = num_array(vin, "realised_db");
        double worst_eq = vreal.size() == real.size() && !real.empty() ? 0.0 : nan;
        for (size_t i = 0; i < vreal.size() && i < real.size(); ++i)
            worst_eq = std::max(worst_eq, std::fabs(vreal[i] - real[i]));
        check_num("Apply: the view's equaliser equals the preview's (largest difference, dB)", worst_eq, 0.0, 1e-9);
        check_num("Apply: the view's compensated_db present", static_cast<double>(num_array(vin, "compensated_db").size()),
                  200.0, 0.0);
        if (vd) yyjson_doc_free(vd);
        if (pd) yyjson_doc_free(pd);

        // the rule and the limit sent are the preview's
        g_sent.clear();
        handle_cal_from(file_msg("curve_preview", 0, "rew.txt", rew, R"("range_rule":"hold","boost_limit_db":1.5)"), 7);
        pd = last_of("calibration_preview");
        pr = pd ? yyjson_doc_get_root(pd) : nullptr;
        check_str("preview with a rule: range_rule", sget(pr, "range_rule"), "hold");
        check_num("preview with a limit: boost_limit_db", nget(pr, "boost_limit_db"), 1.5, 0.0);
        double top = -1e9;
        for (double v : num_array(pr, "target_db")) top = std::max(top, v);
        check_num("preview with a limit: the target's largest value at most the limit", std::min(top, 1.5), top, 1e-9);
        const std::vector<double> held_real = num_array(pr, "realised_db");
        if (pd) yyjson_doc_free(pd);
        // Apply with the preview's rule and limit loads that preview's equaliser, and the curve keeps them
        g_sent.clear();
        handle_cal_from(file_msg("curve_csv", 0, "rew.txt", rew, R"("range_rule":"hold","boost_limit_db":1.5)"), 7);
        {
            yyjson_doc* hd = last_of("calibration_view");
            yyjson_val* hin = hd ? yyjson_arr_get(yyjson_obj_get(yyjson_doc_get_root(hd), "inputs"), 0) : nullptr;
            const std::vector<double> applied = num_array(hin, "realised_db");
            double worst = applied.size() == held_real.size() && !held_real.empty() ? 0.0 : nan;
            for (size_t i = 0; i < applied.size() && i < held_real.size(); ++i)
                worst = std::max(worst, std::fabs(applied[i] - held_real[i]));
            check_num("Apply with the preview's rule and limit: its equaliser equals the preview's (dB)", worst, 0.0,
                      1e-9);
            if (hd) yyjson_doc_free(hd);
            yyjson_doc* sd = cal_state_doc();
            yyjson_val* ins =
                sd ? yyjson_obj_get(yyjson_obj_get(yyjson_doc_get_root(sd), "calibration"), "inputs") : nullptr;
            std::string rule_kept = "(none)";
            double lim_kept = nan;
            size_t i, n;
            yyjson_val* e;
            if (ins && yyjson_is_arr(ins)) {
                yyjson_arr_foreach(ins, i, n, e) {
                    yyjson_val* cv = yyjson_obj_get(e, "curve");
                    if (yyjson_get_int(yyjson_obj_get(e, "channel")) == 0 && cv && yyjson_is_obj(cv)) {
                        rule_kept = sget(cv, "range_rule");
                        lim_kept = nget(cv, "boost_limit_db");
                    }
                }
            }
            check_str("Apply with the preview's rule: the curve's range_rule", rule_kept, "hold");
            check_num("Apply with the preview's limit: the curve's boost_limit_db", lim_kept, 1.5, 0.0);
            if (sd) yyjson_doc_free(sd);
        }

        // the phase of a pure delay (1 ms), wrapped in the file, unwrapped and wrapped back on the grid
        std::string delay;
        for (int k = 0; k < 200; ++k) {
            const double fk = 100.0 * std::pow(100.0, k / 199.0);
            char line[96];
            std::snprintf(line, sizeof(line), "%.6f 0 %.6f\n", fk, cal_wrap_deg(-360.0 * fk * 1e-3));
            delay += line;
        }
        g_sent.clear();
        handle_cal_from(file_msg("curve_preview", 1, "delay.csv", delay, ""), 7);
        pd = last_of("calibration_preview");
        pr = pd ? yyjson_doc_get_root(pd) : nullptr;
        const std::vector<double> df = num_array(pr, "f"), ddb = num_array(pr, "response_db"),
                                  ddeg = num_array(pr, "response_deg"), qd = num_array(pr, "realised_deg"),
                                  kd = num_array(pr, "compensated_deg");
        double worst_ph = nan, worst_flat = 0.0, worst_wrap = 0.0;
        size_t inside_n = 0;
        for (size_t i = 0; i < df.size() && i < ddeg.size() && i < ddb.size(); ++i) {
            if (!std::isfinite(ddeg[i])) continue;
            ++inside_n;
            const double want = cal_wrap_deg(-360.0 * df[i] * 1e-3);
            const double diff = std::fabs(cal_wrap_deg(ddeg[i] - want));
            worst_ph = std::isfinite(worst_ph) ? std::max(worst_ph, diff) : diff;
            worst_flat = std::max(worst_flat, std::fabs(ddb[i]));
            if (i < qd.size() && i < kd.size() && std::isfinite(qd[i]) && std::isfinite(kd[i]))
                worst_wrap = std::max(worst_wrap, std::fabs(cal_wrap_deg(kd[i] - (ddeg[i] + qd[i]))));
            if (ddeg[i] <= -180.0 || ddeg[i] > 180.0) worst_wrap = 999.0;
        }
        check_bool("delay: phase present within the range", inside_n > 100, true);
        check_num("delay: response_deg against -360 f t wrapped (largest difference, deg)", worst_ph, 0.0, 0.5);
        check_num("delay: response_db flat", worst_flat, 0.0, 1e-6);
        check_num("delay: compensated_deg = response_deg + realised_deg, wrapped to (-180, 180]", worst_wrap, 0.0, 0.02);
        if (pd) yyjson_doc_free(pd);

        // refusals: nothing is sent to the page
        g_sent.clear();
        handle_cal_from(R"({"type":"calibration","action":"curve_preview","input":0,"from":"nowhere"})", 7);
        check_panel("preview from nowhere", "curves",
                    "refused: input 1: a preview is of the latest FRA result or of a file", "error", "0");
        check_num("preview refused: nothing sent", static_cast<double>(g_sent.size()), 0.0, 0.0);
        handle_cal_from(R"({"type":"calibration","action":"curve_preview","input":0,"from":"fra"})", 7);
        check_panel("preview from FRA without a result", "curves", "refused: no FRA result yet", "error", "0");

        // an FRA result (run 9, measured on input 1): the preview names its run, and Apply takes that run only
        Result syn = {};
        syn.number = 1;
        syn.h.channels = kFraRows;
        syn.h.points = 3;
        syn.h.sample_rate = 48000.0;
        syn.h.flags = 0;
        const FraResultInfo info = {9, -20.0, 0.07, 0.24, 12.5, 0, 0, -1, 1};
        std::memcpy(syn.raw_header + 152, &info, sizeof(info));
        std::vector<float> fv(kFraRows * 3, std::numeric_limits<float>::quiet_NaN());
        fv[0] = 100.f; fv[1] = 1000.f; fv[2] = 10000.f;
        fv[3] = -1.f;  fv[4] = 0.f;    fv[5] = -3.f;
        fv[6] = 5.f;   fv[7] = 0.f;    fv[8] = -45.f;
        syn.values.resize(fv.size() * sizeof(float));
        std::memcpy(syn.values.data(), fv.data(), syn.values.size());
        fra_set_test_results(&syn, nullptr);
        fra_poll_once_for_check();
        check_bool("FRA: the stand-in result read", !fra_result_json().empty(), true);
        g_sent.clear();
        handle_cal_from(R"({"type":"calibration","action":"curve_preview","input":0,"from":"fra"})", 7);
        pd = last_of("calibration_preview");
        pr = pd ? yyjson_doc_get_root(pd) : nullptr;
        check_num("FRA preview: run", nget(pr, "run"), 9.0, 0.0);
        check_str("FRA preview: source", sget(pr, "source"), "loopback");
        check_str("FRA preview: file", sget(pr, "file"), "FRA run 9");
        size_t ph_n = 0;
        for (double v : num_array(pr, "response_deg")) ph_n += std::isfinite(v) ? 1 : 0;
        check_bool("FRA preview: the result's phase drawn", ph_n > 0, true);
        if (pd) yyjson_doc_free(pd);
        handle_cal_from(R"({"type":"calibration","action":"curve_from_fra","input":0,"run":8})", 7);
        check_panel("Apply of an older preview's run", "curves",
                    "refused: input 1: the FRA result changed since the preview (run 8, now 9); preview it again",
                    "error", "0");
        handle_cal_from(R"({"type":"calibration","action":"curve_from_fra","input":0,"run":9})", 7);
        check_panel("Apply of the previewed run", "curves", "input 1: loopback curve from FRA run 9, 3 points", "ok", "0");
        handle_cal(R"({"type":"calibration","action":"file","op":"new"})");
        // From FRA on the Calibration page sends a measurement of the browser's FRA history as a file's text with the
        // source loopback (interfaces.md, Section 22.5): the curve keeps that source and the page's name for it
        handle_cal_from(R"({"type":"calibration","action":"curve_csv","input":0,"source":"loopback",)"
                        R"("file":"FRA #1, run 12","text":"20 -1.5 10\n1000 0 0\n20000 -3 -20\n"})", 7);
        check_panel("curve_csv of an FRA measurement", "curves", "input 1: curve of 3 points read", "ok", "0");
        check_str("an FRA measurement's curve: its source", cal_curve_text(0, "source"), "loopback");
        check_str("an FRA measurement's curve: its name", cal_curve_text(0, "file"), "FRA #1, run 12");
        handle_cal_from(R"({"type":"calibration","action":"curve_csv","input":0,"source":"other","file":"x",)"
                        R"("text":"20 0\n1000 0\n"})", 7);
        check_str("a source curve_csv does not know is read as csv", cal_curve_text(0, "source"), "csv");
        handle_cal(R"({"type":"calibration","action":"file","op":"new"})");
    }

    // 6. All-pass phase compensation: biquad math, Phase only, Gain and phase, Match channels & round-trip
    std::printf("6. All-pass phase compensation\n");
    {
        // 6a. AP1 and AP2 unit magnitude and stability
        const double fs = 192000.0;
        const std::vector<double> fg = {20.0, 200.0, 2000.0, 20000.0, 80000.0};
        const Biquad ap1 = cal_biquad_allpass1(0.4);
        const Biquad ap2 = cal_biquad_allpass(4000.0, 1.2, fs);
        const Biquad app = cal_biquad_allpass_pole(10000.0, 0.8, fs);
        std::vector<std::complex<double>> hr(fg.size());
        cal_response({ap1, ap2, app}, fg.data(), fg.size(), fs, hr.data());
        double max_mag_err = 0.0;
        for (const auto& z : hr) max_mag_err = std::max(max_mag_err, std::fabs(std::abs(z) - 1.0));
        check_num("AP1+AP2 cascade has unit gain across band", max_mag_err, 0.0, 1e-11);
        check_bool("AP1+AP2 cascade is strictly stable (pole radius < 1)", cal_max_pole_radius({ap1, ap2, app}) < 1.0, true);

        // 6b. Phase-only compensation of pure bulk delay -> 0 AP sections, exact common delay
        const std::vector<CalCurvePoint> sparse = {{1000, 0, -90, true}, {2500, 0, 135, true}};
        check_num("wrapped delay interpolates linearly in Hz", cal_curve_deg_at(sparse, {1500})[0], -135, 1e-9);
        std::vector<CalCurvePoint> delay_pts;
        for (int i = 0; i < 240; ++i) {
            const double fr = 20.0 * std::pow(20000.0 / 20.0, static_cast<double>(i) / 239.0);
            const double ph = -360.0 * fr * (2.5 / 48000.0);
            delay_pts.push_back({fr, 0.0, cal_wrap_deg(ph), true});
        }
        CalPhaseDesignOptions opt_p;
        opt_p.mode = "phase";
        opt_p.phase_tol_deg = 1.0;
        CalEqualiserDesign des_delay;
        std::string derr;
        check_bool("phase-only fit of pure 2.5-sample delay succeeds",
                   cal_design_equaliser_ex(delay_pts, 48000.0, 1000.0, "taper", kNaN, 0.1, 16, 160, opt_p,
                                           &des_delay, &derr),
                   true);
        check_num("pure delay needs 0 AP sections", static_cast<double>(des_delay.ap_sections), 0.0, 0.0);
        check_num("pure delay residual max phase error < 0.05 deg", des_delay.max_phase_deg, 0.0, 0.05);
        check_num("pure delay estimates added_delay_samples ~ 2.5", des_delay.added_delay_samples, 2.5, 0.02);

        // 6c. Gain and phase two-stage fit (magnitude EQ + dispersive phase + fractional delay)
        std::vector<CalCurvePoint> mix_pts;
        const std::vector<Biquad> plant_sos = {
            cal_biquad(CAL_BQ_LOW_SHELF, 55.0, -2.5, 0.707, 48000.0),
            cal_biquad(CAL_BQ_PEAK, 1200.0, 3.0, 1.5, 48000.0),
            cal_biquad(CAL_BQ_HIGH_SHELF, 14000.0, -2.0, 0.707, 48000.0),
        };
        const Biquad disp_ap = cal_biquad_allpass1(0.25);
        for (int i = 0; i < 120; ++i) {
            const double fr = 20.0 * std::pow(20000.0 / 20.0, static_cast<double>(i) / 119.0);
            std::complex<double> h(1.0, 0.0), hap(1.0, 0.0);
            cal_response(plant_sos, &fr, 1, 48000.0, &h);
            cal_response({disp_ap}, &fr, 1, 48000.0, &hap);
            const double db = 20.0 * std::log10(std::max(std::abs(h), 1e-12));
            const double deg = std::arg(h * hap) * (180.0 / 3.14159265358979323846) - 360.0 * fr * (1.7 / 48000.0);
            mix_pts.push_back({fr, db, cal_wrap_deg(deg), true});
        }
        CalPhaseDesignOptions opt_gp;
        opt_gp.mode = "gain_phase";
        opt_gp.phase_tol_deg = 1.0;
        CalEqualiserDesign des_gp;
        check_bool("gain_phase fit succeeds",
                   cal_design_equaliser_ex(mix_pts, 48000.0, 1000.0, "hold", kNaN, 0.1, 16, 160, opt_gp, &des_gp,
                                           &derr),
                   true);
        check_bool("gain_phase fit achieves gain tolerance <= 0.15 dB", des_gp.max_error_db <= 0.15, true);
        check_bool("gain_phase fit achieves phase tolerance <= 1.2 deg", des_gp.max_phase_deg <= 1.2, true);
        check_bool("gain_phase has both mag and ap sections within 16",
                   des_gp.mag_sections >= 2 && des_gp.ap_sections >= 1 &&
                       static_cast<int>(des_gp.sos.size()) == des_gp.mag_sections + des_gp.ap_sections &&
                       des_gp.sos.size() <= 16,
                   true);
        check_bool("gain_phase all poles strictly inside unit circle", cal_max_pole_radius(des_gp.sos) < 1.0, true);

        // 6d. End-to-end Match channels + compensation validation + file save/load round-trip at 192 kHz
        env.stream_rate = 192000;
        env.input_slot.sample_rate = 192000;
        env.output_slot.sample_rate = 192000;
        handle_cal(R"({"type":"calibration","action":"file","op":"new"})");
        std::string csv0, csv1;
        for (int i = 0; i < 80; ++i) {
            const double fr = 20.0 * std::pow(80000.0 / 20.0, static_cast<double>(i) / 79.0);
            csv0 += std::to_string(fr) + " 0 " + std::to_string(cal_wrap_deg(-360.0 * fr * (3.0 / 192000.0))) + "\n";
            csv1 += std::to_string(fr) + " 0 " + std::to_string(cal_wrap_deg(-360.0 * fr * (3.2 / 192000.0))) + "\n";
        }
        auto json_escape_str = [](const std::string& s) {
            std::string out;
            for (char ch : s) {
                if (ch == '\n') out += "\\n";
                else out += ch;
            }
            return out;
        };
        handle_cal_from(R"({"type":"calibration","action":"curve_csv","input":0,"file":"ch1.csv","text":")" +
                        json_escape_str(csv0) + R"("})", 7);
        handle_cal_from(R"({"type":"calibration","action":"curve_csv","input":1,"file":"ch2.csv","text":")" +
                        json_escape_str(csv1) + R"("})", 7);
        // Test Match channels referencing input 0 (where input 1 is slower by 0.2 samples -> common delay added)
        handle_cal(R"({"type":"calibration","action":"compensation","on":true,"mode":"phase","phase_tolerance_deg":1.0,"phase_ref":"match","phase_ref_channel":0})");
        check_bool("match channels: both channels loaded in g_eq", cal_has_eq(0) && cal_has_eq(1), true);
        // Check FRA differential correction matches Ch 0 and Ch 1 phase to within 1 deg over 20 Hz .. 80 kHz!
        std::vector<std::vector<double>> fra_diff(5, std::vector<double>(40));
        double max_interch_deg = 0.0;
        for (int i = 0; i < 40; ++i) {
            const double fr = 20.0 * std::pow(80000.0 / 20.0, static_cast<double>(i) / 39.0);
            const double raw_diff_deg = cal_wrap_deg(-360.0 * fr * ((3.0 - 3.2) / 192000.0));
            fra_diff[0][i] = fr;
            fra_diff[1][i] = 0.0;
            fra_diff[2][i] = raw_diff_deg;
            fra_diff[3][i] = 0.0;
            fra_diff[4][i] = raw_diff_deg;
        }
        check_bool("cal_fra_correct runs on matched all-pass filters", cal_fra_correct(&fra_diff, 0, 1, false), true);
        for (int i = 0; i < 40; ++i) {
            check_num("matched gain stays 0 dB", fra_diff[1][i], 0.0, 1e-6);
            max_interch_deg = std::max(max_interch_deg, std::fabs(fra_diff[2][i]));
        }
        check_bool("matched channels residual phase diff < 1.0 deg up to 80 kHz (" + std::to_string(max_interch_deg) + ")",
                   max_interch_deg < 1.0, true);
        // H_r (rows 13 and 14 since results layout version 17; framework_plan.md, Section 175.7), a ratio of the response
        // to the reference as H1 is, takes H1's correction exactly: a table of kFraRows rows with the same raw values in
        // H1's rows and in H_r's
        std::vector<std::vector<double>> fra_hr(kFraRows, std::vector<double>(40, std::nan("")));
        for (int i = 0; i < 40; ++i) {
            const double fr = 20.0 * std::pow(80000.0 / 20.0, static_cast<double>(i) / 39.0);
            const double raw_diff_deg = cal_wrap_deg(-360.0 * fr * ((3.0 - 3.2) / 192000.0));
            fra_hr[0][i] = fr;
            fra_hr[1][i] = fra_hr[13][i] = -1.5;
            fra_hr[2][i] = fra_hr[14][i] = raw_diff_deg;
        }
        check_bool("cal_fra_correct runs on a table with H_r's rows", cal_fra_correct(&fra_hr, 0, 1, false), true);
        double hr_gain_diff = 0.0, hr_phase_diff = 0.0;
        for (int i = 0; i < 40; ++i) {
            hr_gain_diff = std::max(hr_gain_diff, std::fabs(fra_hr[13][i] - fra_hr[1][i]));
            hr_phase_diff = std::max(hr_phase_diff, std::fabs(fra_hr[14][i] - fra_hr[2][i]));
        }
        check_num("H_r's gain corrected as H1's (largest difference, dB)", hr_gain_diff, 0.0, 0.0);
        check_num("H_r's phase corrected as H1's (largest difference, deg)", hr_phase_diff, 0.0, 0.0);

        // Save, clear, reload and verify new compensation & curve fields survive in calibration_state
        handle_cal(R"({"type":"calibration","action":"file","op":"save","name":"phase match"})");
        handle_cal(R"({"type":"calibration","action":"file","op":"new"})");
        handle_cal(R"({"type":"calibration","action":"file","op":"load","name":"phase match"})");
        yyjson_mut_doc* sd = yyjson_mut_doc_new(nullptr);
        yyjson_mut_val* sm = yyjson_mut_obj(sd);
        calibration_state(sd, sm);
        const std::string st_txt = json_text(sd, sm);
        yyjson_mut_doc_free(sd);
        yyjson_doc* sdoc = yyjson_read(st_txt.data(), st_txt.size(), 0);
        yyjson_val* sroot = yyjson_doc_get_root(sdoc);
        yyjson_val* scal = yyjson_obj_get(sroot, "calibration");
        yyjson_val* scomp = scal ? yyjson_obj_get(scal, "compensation") : nullptr;
        const char* smode = scomp ? yyjson_get_str(yyjson_obj_get(scomp, "mode")) : nullptr;
        const char* spref = scomp ? yyjson_get_str(yyjson_obj_get(scomp, "phase_ref")) : nullptr;
        check_str("round-trip compensation mode", smode ? smode : "", "phase");
        check_str("round-trip phase_ref", spref ? spref : "", "match");
        check_num("round-trip phase_ref_channel", yyjson_get_num(yyjson_obj_get(scomp, "phase_ref_channel")), 0.0, 0.0);
        check_num("round-trip phase_tolerance_deg", yyjson_get_num(yyjson_obj_get(scomp, "phase_tolerance_deg")), 1.0,
                  1e-9);
        if (sdoc) yyjson_doc_free(sdoc);

        // Validation refusals for new fields
        handle_cal(R"({"type":"calibration","action":"compensation","mode":"invalid"})");
        check_panel("invalid mode refused", "compensation", "refused: the compensation mode must be gain, gain_phase or phase",
                    "error", "null");
        handle_cal(R"({"type":"calibration","action":"compensation","phase_tolerance_deg":90})");
        check_panel("invalid phase tolerance refused", "compensation",
                    "refused: the phase tolerance must be 0.05 to 45 deg", "error", "null");

        handle_cal(R"({"type":"calibration","action":"file","op":"delete","name":"phase match"})");
        handle_cal(R"({"type":"calibration","action":"file","op":"new"})");

        // 6e. Match + linear phase (linear_match): flattens two dispersive channels to ONE shared linear phase
        env.stream_rate = 48000;
        env.input_slot.sample_rate = 48000;
        env.output_slot.sample_rate = 48000;
        std::vector<Biquad> lpf4;
        butter_sos(4, 18000.0, 48000.0, BAND_LOWPASS, &lpf4);
        std::string lmc0, lmc1;
        for (int i = 0; i < 120; ++i) {
            const double fr = 20.0 * std::pow(20000.0 / 20.0, static_cast<double>(i) / 119.0);
            std::complex<double> h(1.0, 0.0);
            cal_response(lpf4, &fr, 1, 48000.0, &h);
            const double ph_lpf = std::arg(h) * (180.0 / 3.14159265358979323846);
            lmc0 += std::to_string(fr) + " 0 " + std::to_string(cal_wrap_deg(ph_lpf - 360.0 * fr * (1.0 / 48000.0))) + "\n";
            lmc1 += std::to_string(fr) + " 0 " + std::to_string(cal_wrap_deg(-360.0 * fr * (2.5 / 48000.0))) + "\n";
        }
        handle_cal_from(R"({"type":"calibration","action":"curve_csv","input":0,"file":"lm0.csv","text":")" +
                        json_escape_str(lmc0) + R"("})", 7);
        handle_cal_from(R"({"type":"calibration","action":"curve_csv","input":1,"file":"lm1.csv","text":")" +
                        json_escape_str(lmc1) + R"("})", 7);
        handle_cal(R"({"type":"calibration","action":"compensation","on":true,"mode":"phase","phase_tolerance_deg":1.0,"phase_ref":"linear_match"})");
        check_bool("linear_match: both channels loaded in g_eq", cal_has_eq(0) && cal_has_eq(1), true);
        {
            yyjson_mut_doc* lsd = yyjson_mut_doc_new(nullptr);
            yyjson_mut_val* lsm = yyjson_mut_obj(lsd);
            calibration_state(lsd, lsm);
            const std::string lst = json_text(lsd, lsm);
            yyjson_mut_doc_free(lsd);
            yyjson_doc* ldoc = yyjson_read(lst.data(), lst.size(), 0);
            yyjson_val* lins = yyjson_obj_get(yyjson_obj_get(yyjson_doc_get_root(ldoc), "calibration"), "inputs");
            yyjson_val* c0 = yyjson_arr_get(lins, 0);
            yyjson_val* c1 = yyjson_arr_get(lins, 1);
            yyjson_val* cv0 = yyjson_obj_get(c0, "curve");
            yyjson_val* cv1 = yyjson_obj_get(c1, "curve");
            const double d0 = yyjson_get_num(yyjson_obj_get(cv0, "added_delay_samples"));
            const double d1 = yyjson_get_num(yyjson_obj_get(cv1, "added_delay_samples"));
            const double mp0 = yyjson_get_num(yyjson_obj_get(cv0, "max_phase_deg"));
            const double mp1 = yyjson_get_num(yyjson_obj_get(cv1, "max_phase_deg"));
            check_num("linear_match: both channels share identical added_delay_samples", d0, d1, 1e-6);
            check_bool("linear_match: input 1 linearized <= 1.0 deg", mp0 <= 1.0, true);
            check_bool("linear_match: input 2 linearized <= 1.0 deg", mp1 <= 1.0, true);
            if (ldoc) yyjson_doc_free(ldoc);
        }

        // 6f. Two-channel FRA result accepted directly by curve_preview and curve_from_fra
        Result fra2 = {};
        fra2.number = 2;
        fra2.h.channels = kFraRows;
        fra2.h.points = 3;
        fra2.h.sample_rate = 48000.0;
        fra2.h.flags = 0;
        const FraResultInfo info2 = {10, -20.0, 0.07, 0.24, 12.5, 0, 0, 1, 0};  // reference=1, response=0
        std::memcpy(fra2.raw_header + 152, &info2, sizeof(info2));
        std::vector<float> fv2(kFraRows * 3, std::numeric_limits<float>::quiet_NaN());
        fv2[0] = 100.f; fv2[1] = 1000.f; fv2[2] = 10000.f;
        fv2[3] = -0.2f; fv2[4] = 0.f;   fv2[5] = -0.5f;
        fv2[6] = 2.f;   fv2[7] = 0.f;   fv2[8] = -15.f;
        fra2.values.resize(fv2.size() * sizeof(float));
        std::memcpy(fra2.values.data(), fv2.data(), fra2.values.size());
        fra_set_test_results(&fra2, nullptr);
        fra_poll_once_for_check();
        handle_cal(R"({"type":"calibration","action":"file","op":"new"})");
        g_sent.clear();
        handle_cal_from(R"({"type":"calibration","action":"curve_preview","input":0,"from":"fra"})", 7);
        {
            yyjson_doc* pd2 = nullptr;
            for (auto it = g_sent.rbegin(); it != g_sent.rend(); ++it) {
                yyjson_doc* d = yyjson_read(it->data(), it->size(), 0);
                yyjson_val* r = d ? yyjson_doc_get_root(d) : nullptr;
                yyjson_val* tp = r ? yyjson_obj_get(r, "type") : nullptr;
                if (tp && yyjson_is_str(tp) && std::strcmp(yyjson_get_str(tp), "calibration_preview") == 0) {
                    pd2 = d;
                    break;
                }
                if (d) yyjson_doc_free(d);
            }
            yyjson_val* pr2 = pd2 ? yyjson_doc_get_root(pd2) : nullptr;
            const double run2 = pr2 ? yyjson_get_num(yyjson_obj_get(pr2, "run")) : -1.0;
            const char* note2 = pr2 ? yyjson_get_str(yyjson_obj_get(pr2, "note")) : nullptr;
            check_num("two-channel FRA preview accepted (run 10)", run2, 10.0, 0.0);
            check_str("two-channel FRA preview note names input pair", note2 ? note2 : "",
                      "two-channel FRA (input 1 / input 2). Apply sets input 2 as the unity reference; input 2 gets 2 biquads");
            if (pd2) yyjson_doc_free(pd2);
        }
        handle_cal_from(R"({"type":"calibration","action":"curve_from_fra","input":0,"run":10})", 7);
        check_panel("two-channel FRA curve_from_fra accepted", "curves",
                    "input 1: loopback curve from FRA run 10 (input 1 / input 2), 3 points", "ok", "0");
        handle_cal(R"({"type":"calibration","action":"file","op":"new"})");

        // A single two-input measurement is sufficient. The second input has no separate calibration.
        // Check the actual complex correction (including its sign), not just the fitter's reported error.
        const int nf = 100;
        fra2.number++;
        fra2.h.points = nf;
        FraResultInfo info3 = {11, -20.0, 0.07, 0.24, 12.5, 0, 0, 1, 0};
        std::memcpy(fra2.raw_header + 152, &info3, sizeof(info3));
        fv2.assign(kFraRows * nf, std::numeric_limits<float>::quiet_NaN());
        std::string ratio;
        for (int i = 0; i < nf; ++i) {
            fv2[i] = static_cast<float>(20.0 * std::pow(1000.0, i / 99.0));
            fv2[nf + i] = 0.f;
            fv2[2 * nf + i] = -360.f * fv2[i] * 0.2f / 48000.f;
            ratio += std::to_string(fv2[i]) + " 0 " + std::to_string(fv2[2 * nf + i]) + "\n";
        }
        fra2.values.resize(fv2.size() * sizeof(float));
        std::memcpy(fra2.values.data(), fv2.data(), fra2.values.size());
        fra_set_test_results(&fra2, nullptr);
        fra_poll_once_for_check();
        auto mismatch = []() {
            double worst = 0.0;
            for (int i = 1; i <= 1000; ++i) {
                const double f = i * 20.0;
                const auto h = cal_eq_response_c(0, f) / cal_eq_response_c(1, f);
                worst = std::max(worst, std::fabs(cal_wrap_deg(std::arg(h) * 180.0 / 3.141592653589793 -
                                                              360.0 * f * 0.2 / 48000.0)));
            }
            return worst;
        };
        const char* match = R"({"type":"calibration","action":"compensation","on":true,"mode":"phase","phase_ref":"match","phase_ref_channel":1})";
        handle_cal_from(R"({"type":"calibration","action":"curve_from_fra","input":0,"run":11})", 7);
        handle_cal(match);
        check_num("two-channel FRA only: residual phase error (deg)", mismatch(), 0.0, 1.0);
        // Clearing the primary curve via curve_settings also removes the synthetic partner on input 2.
        handle_cal_from(R"({"type":"calibration","action":"curve_settings","input":0,"clear":true})", 7);
        check_bool("clear removes ratio partner input 2 curve", !cal_has_eq(0) && !cal_has_eq(1), true);
        handle_cal_from(R"({"type":"calibration","action":"curve_from_fra","input":0,"run":11})", 7);
        handle_cal(match);
        // Paired AP match reports non-zero added delay on 192 kHz differential skew test when AP sections are used.
        check_num("two-channel FRA re-apply still matches <= 1 deg", mismatch(), 0.0, 1.0);
        handle_cal(R"({"type":"calibration","action":"file","op":"save","name":"ratio test"})");
        handle_cal(R"({"type":"calibration","action":"file","op":"new"})");
        handle_cal(R"({"type":"calibration","action":"file","op":"load","name":"ratio test"})");
        check_num("two-channel FRA match after reload", mismatch(), 0.0, 1.0);
        handle_cal(R"({"type":"calibration","action":"file","op":"delete","name":"ratio test"})");
        handle_cal_from(R"({"type":"calibration","action":"curve_csv","input":0,"file":"no phase.csv","text":"20 0\n20000 0\n"})", 7);
        check_num("phase-only import failure keeps the previous equaliser", mismatch(), 0.0, 1.0);
        handle_cal(R"({"type":"calibration","action":"compensation","mode":"gain","phase_tolerance_deg":90})");
        handle_cal(R"({"type":"calibration","action":"compensation","on":true})");
        check_num("refused settings preserve the working match", mismatch(), 0.0, 1.0);
        handle_cal(R"({"type":"calibration","action":"file","op":"new"})");
        handle_cal_from(R"({"type":"calibration","action":"curve_csv","source":"loopback","input":1,"response":0,"reference":1,"text":")" +
                        json_escape_str(ratio) + R"("})", 7);
        handle_cal(match);
        check_num("browser FRA on denominator input: residual phase error (deg)", mismatch(), 0.0, 1.0);
        handle_cal_from(R"({"type":"calibration","action":"curve_from_fra","input":0,"run":11})", 7);
        // Input 1 is now the unity reference of input 2's ratio, so the refusal names that pair (plan Section 130.2).
        check_bool("ratio cannot overwrite the unity reference of the other input's ratio",
                   cal_message().find("input 1 holds the unity reference of input 2's FRA ratio") != std::string::npos,
                   true);
        check_num("refused ratio leaves both inputs alone", mismatch(), 0.0, 1.0);
        handle_cal(R"({"type":"calibration","action":"file","op":"new"})");
        handle_cal_from(R"({"type":"calibration","action":"curve_csv","input":0,"text":"1000 0 -15\n5000 0 -75\n"})", 7);
        handle_cal(R"({"type":"calibration","action":"compensation","on":true,"mode":"phase","phase_ref":"linear"})");
        check_bool("linear delay needs no biquads", cal_has_eq(0), false);
        check_bool("linear delay recognised as a fitted curve", cal_message().find("0 biquads") != std::string::npos, true);
        handle_cal(R"({"type":"calibration","action":"file","op":"save","name":"identity test"})");
        handle_cal(R"({"type":"calibration","action":"file","op":"new"})");
        handle_cal(R"({"type":"calibration","action":"file","op":"load","name":"identity test"})");
        check_bool("identity design stays current on reload", calibration_needs_reload(), false);
        handle_cal(R"({"type":"calibration","action":"file","op":"delete","name":"identity test"})");

        // 6g. Calibration defects found in a review (framework_plan.md, Section 130). A tilt of +2 dB at 1 kHz to
        // -2 dB at 5 kHz with a pure delay of 2 samples at 48 kHz (-15 deg at 1 kHz, -75 deg at 5 kHz): Gain only needs
        // gain sections for it, Phase only with a linear reference needs none.
        const char* tilt = R"({"type":"calibration","action":"curve_csv","input":0,"file":"tilt.csv","text":"1000 2 -15\n5000 -2 -75\n"})";

        // (a) A settings change made with no input stream drops the old design, and the stream's opening designs anew:
        // the Gain only sections must not come back under Phase only at the same rate.
        handle_cal(R"({"type":"calibration","action":"file","op":"new"})");
        handle_cal_from(tilt, 7);
        handle_cal(R"({"type":"calibration","action":"compensation","on":true,"mode":"gain"})");
        check_bool("no stream: Gain only gives the tilt gain sections", cal_curve_num(0, "mag_sections") >= 1.0, true);
        env.stream_present = false;
        handle_cal(R"({"type":"calibration","action":"compensation","on":true,"mode":"phase","phase_ref":"linear"})");
        check_bool("no stream: the Gain only design is dropped on the change to Phase only",
                   std::isnan(cal_curve_num(0, "mag_sections")), true);
        check_str("no stream: the reply says when the design follows", cal_message(),
                  "compensation on: the equalisers are designed when an input stream opens");
        env.stream_present = true;
        check_bool("no stream: the opening at the same rate asks for a design", calibration_needs_reload(), true);
        cal_refresh_for_rate();  // as the gateway does when the stream attaches (input_filter.cpp)
        check_num("no stream: Phase only designed at the opening has no gain sections",
                  cal_curve_num(0, "mag_sections"), 0.0, 0.0);
        check_num("no stream: Phase only designed at the opening, at 48 kHz", cal_curve_num(0, "fs"), 48000.0, 0.0);
        check_bool("no stream: nothing left to design", calibration_needs_reload(), false);

        // (b) The unity reference of a ratio cannot be replaced or cleared alone: it stands or falls with the ratio.
        const std::string unity_refused = "input 2 holds the unity reference of input 1's FRA ratio. Clear input 1's "
                                          "curve, which removes both, or use a new calibration, before changing "
                                          "input 2's curve";
        const char* mic2 = R"({"type":"calibration","action":"curve_csv","source":"mic","input":1,"file":"mic.csv","text":"20 0\n20000 0\n"})";
        handle_cal(R"({"type":"calibration","action":"file","op":"new"})");
        handle_cal_from(R"({"type":"calibration","action":"curve_from_fra","input":0,"run":11})", 7);
        check_str("unity: input 2 holds the unity reference", cal_curve_text(1, "file"),
                  "FRA unity reference for input 1");
        handle_cal_from(mic2, 7);
        check_bool("unity: a microphone curve on the unity input is refused",
                   cal_message().find(unity_refused) != std::string::npos, true);
        check_str("unity: the refused curve leaves the unity reference", cal_curve_text(1, "file"),
                  "FRA unity reference for input 1");
        handle_cal_from(R"({"type":"calibration","action":"curve_preview","input":1,"from":"file","text":"20 0\n20000 0\n"})", 7);
        check_bool("unity: the preview of a curve for the unity input is refused",
                   cal_message().find(unity_refused) != std::string::npos, true);
        handle_cal_from(R"({"type":"calibration","action":"curve_settings","input":1,"clear":true})", 7);
        check_bool("unity: clearing the unity reference alone is refused",
                   cal_message().find(unity_refused) != std::string::npos, true);
        check_str("unity: the refused clear leaves the unity reference", cal_curve_text(1, "file"),
                  "FRA unity reference for input 1");
        handle_cal_from(R"({"type":"calibration","action":"curve_from_fra","input":0,"run":11})", 7);
        check_str("unity: the ratio taken again onto input 1 is accepted", cal_curve_text(0, "file"), "FRA run 11");
        handle_cal_from(R"({"type":"calibration","action":"curve_settings","input":0,"clear":true})", 7);
        check_str("unity: clearing the ratio removes its unity reference", cal_curve_text(1, "file"), "(none)");
        handle_cal_from(mic2, 7);
        check_str("unity: input 2 then takes a curve of its own", cal_curve_text(1, "source"), "mic");
        handle_cal_from(R"({"type":"calibration","action":"curve_from_fra","input":0,"run":11})", 7);
        check_bool("unity: a ratio onto input 1 is refused while input 2 has its own curve",
                   cal_message().find("input 2 already has a curve") != std::string::npos, true);

        // (c) A lone Match reference in Gain and phase matches itself: its equaliser is Gain only's, with no
        // all-pass section and no added delay. The tilt above falls towards 5 kHz, so its gain sections boost there;
        // the opposite tilt's sections cut there, with a phase of the other sign. Both are checked.
        const char* tilt_up = R"({"type":"calibration","action":"curve_csv","input":0,"file":"tilt up.csv","text":"1000 -2 -15\n5000 2 -75\n"})";
        for (const char* curve : {tilt, tilt_up}) {
            const std::string which =
                curve == tilt ? "lone reference, falling tilt: " : "lone reference, rising tilt: ";
            handle_cal(R"({"type":"calibration","action":"file","op":"new"})");
            handle_cal_from(curve, 7);
            handle_cal(R"({"type":"calibration","action":"compensation","on":true,"mode":"gain"})");
            const double gain_only_mag = cal_curve_num(0, "mag_sections");
            std::vector<std::complex<double>> gain_only_h;
            for (int i = 0; i <= 40; ++i)
                gain_only_h.push_back(cal_eq_response_c(0, 20.0 * std::pow(1000.0, i / 40.0)));
            handle_cal(R"({"type":"calibration","action":"compensation","on":true,"mode":"gain_phase","phase_tolerance_deg":1.0,"phase_ref":"match","phase_ref_channel":0})");
            check_num(which + "no all-pass sections", cal_curve_num(0, "ap_sections"), 0.0, 0.0);
            check_num(which + "no added delay (samples)", cal_curve_num(0, "added_delay_samples"), 0.0, 0.0);
            check_num(which + "phase error against itself (deg)", cal_curve_num(0, "max_phase_deg"), 0.0, 0.0);
            check_num(which + "as many gain sections as Gain only", cal_curve_num(0, "mag_sections"), gain_only_mag,
                      0.0);
            double worst_h = 0.0;
            for (int i = 0; i <= 40; ++i) {
                const auto h = cal_eq_response_c(0, 20.0 * std::pow(1000.0, i / 40.0));
                worst_h = std::max(worst_h, std::abs(h - gain_only_h[static_cast<size_t>(i)]));
            }
            check_num(which + "the equaliser's response is Gain only's, |dH| on 41 points", worst_h, 0.0, 1e-12);
        }
        handle_cal(R"({"type":"calibration","action":"file","op":"new"})");
    }

    // ---- a calibration named outside the system's code page (framework_plan.md, Section 147.5, fix E) --------------
    // The listing converted names with path::string(), which on Windows threw for a character its code page lacks
    // (Omega in code page 1252), at every state message; it now takes names as UTF-8 and lists the file.
    {
        const fs::path dir = tmp_dir / "codepage" / "calibration";
        fs::create_directories(dir, ec);
        {
            std::ofstream os(dir / fs::path(u8"Mic \u03A9.json"), std::ios::binary);
            os << "{\"format\":\"scm-calibration-1\"}";
        }
        const std::u8string folder = dir.u8string();
        calibration_set_folder_for_check(std::string(folder.begin(), folder.end()));
        yyjson_doc* d = cal_state_doc();
        std::string names;
        yyjson_val* files = d ? yyjson_ptr_get(yyjson_doc_get_root(d), "/calibration/files") : nullptr;
        size_t i, n;
        yyjson_val* f;
        yyjson_arr_foreach(files, i, n, f) { names += (names.empty() ? "" : ", ") + std::string(yyjson_get_str(f)); }
        if (d) yyjson_doc_free(d);
        const std::u8string want = u8"Mic \u03A9";
        check_str("a calibration named with an Omega is listed, not the end of the gateway", names,
                  std::string(want.begin(), want.end()));
        calibration_set_folder_for_check((tmp_dir / "calibration").string());
    }

    calibration_set_test_env(nullptr);
    calibration_set_folder_for_check("");
    G->stream = nullptr;
    G->engine.reset();
    gw_unlock();
    fs::remove_all(tmp_dir, ec);
    yyjson_doc_free(doc);
    std::printf("%d checks, %d failed\n", g_count, g_failed);
    return g_failed ? 1 : 0;
}
