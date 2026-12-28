// Checks of the impedance page (src/impedance_calc.cpp, src/impedance.cpp) against the Python code it ports
// (frontend/scm_client/impedance.py and impedanceweb.py), with the reference values that
// notes/framework/scripts_archive/gateway_port/reference_tools/impedance_reference.py wrote into checks/data:
//
//   1. Every formula of impedance.py on the same inputs: element impedances, raw impedance, coordinate, the parameters
//      of both modes in every branch, the corrected impedance, Eq. (5), the interpolation, the whole correction for
//      every combination of skipped steps with its flags and step checks, the representations, the swap check, the
//      texts, the ZMA and CSV writers and the stepped sine's rows.
//   2. The service: the same page messages, FRA results and statuses and lock-in snapshots given to impedance_handle
//      and the functions of impedance.h, with a stand-in for the engine's commands (gw_set_command_hook); after each,
//      the impedance field of the state message, the latest impedance_result, impedance_status and impedance_spot
//      messages and the commands sent, and at some points the CSV, the ZMA, the Files-page trace and the current set.
//      The Python service kept one reply (message and level), which the reference holds and the gateway keeps as the
//      last reply of any panel; the replies of the page's panels (impedance.messages and impedance.levels, the spot's
//      spot.message and spot.level; interfaces.md, Section 13.1) are left out of that comparison and checked after each
//      event against the panel the event's request belongs to (panel_of_event below).
//   3. A run in progress is not replaced: with the FRA's phase stood in for, a Measure while a run aligns, measures or
//      is analyzed sends no command and names whose run holds the engine, in the row or panel of the step asked for;
//      once the run is over it starts the sweep.
//   4. Each panel's reply, with its level, is tagged with the page whose request it answers, a sweep's end with the
//      page that started it, and leaves the other panels' replies alone; a warning of other signals on the driven
//      outputs stays in its panel while the last reply keeps the whole text.
//   5. U2's type Custom (impedance_plan.md, Section 8.3): the resistance it stands in with, the correction with it
//      against the fixed type of the same resistance, and the settings: Custom first chosen starts at the type before
//      it, a resistance entered is kept across a change of type, a value that is not above 0 is refused.
//   9. A ZMA file imported as the device's result (framework_plan.md, Section 169): the reader on comments, separators,
//      order, repeated frequencies, this program's own export and the files it refuses; then the action device_import
//      through impedance_handle, the result, the state, the CSV, the ZMA, the trace and the T/S capture that follow it,
//      a refusal, Clear, the refusal while the device is swept and the sweep's result that replaces the file.
//
// Each check prints ok or FAIL, its name, the value, the reference, the error and the tolerance; at the end the number
// that failed. The program exits 1 if any failed. It does not start the engine.
#include <cctype>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <limits>
#include <sstream>
#include <string>
#include <vector>

#include "csv_time.h"
#include "defaults.h"
#include "fra.h"
#include "generator.h"
#include "gw.h"
#include "impedance.h"
#include "impedance_calc.h"
#include "modules.h"

#ifndef GATEWAY_SOURCE_DIR
#define GATEWAY_SOURCE_DIR "."
#endif

static const double kNaN = std::numeric_limits<double>::quiet_NaN();
static int g_failed = 0, g_count = 0;

static void report(bool ok, const std::string& name, const std::string& value, const std::string& reference,
                   double err, double tol) {
    ++g_count;
    if (!ok) ++g_failed;
    std::printf("%s %s: value %s, reference %s, error %.2e, tolerance %.0e\n", ok ? "ok  " : "FAIL", name.c_str(),
                value.c_str(), reference.c_str(), err, tol);
}

static std::string num(double v) {
    char b[48];
    std::snprintf(b, sizeof(b), "%.9g", v);
    return b;
}

static std::string clip(const std::string& s, size_t n = 70) {
    std::string t;
    for (char ch : s) t += ch == '\r' ? ' ' : ch == '\n' ? '|' : ch;
    return t.size() > n ? t.substr(0, n) + "..." : t;
}

// ---- reading the reference ----------------------------------------------------------------------------------------------

static yyjson_val* get(yyjson_val* o, const char* k) { return o && yyjson_is_obj(o) ? yyjson_obj_get(o, k) : nullptr; }

static double vnumber(yyjson_val* v) { return v && yyjson_is_num(v) ? yyjson_get_num(v) : kNaN; }

static RVec rvec(yyjson_val* a) {
    RVec out;
    if (!a || !yyjson_is_arr(a)) return out;
    yyjson_arr_iter it = yyjson_arr_iter_with(a);
    yyjson_val* e;
    while ((e = yyjson_arr_iter_next(&it)) != nullptr) out.push_back(vnumber(e));
    return out;
}

static CVec cvec(yyjson_val* o) {
    RVec re = rvec(get(o, "re")), im = rvec(get(o, "im"));
    CVec out(re.size());
    for (size_t i = 0; i < re.size(); ++i) out[i] = Cx{re[i], i < im.size() ? im[i] : kNaN};
    return out;
}

static std::string vstring(yyjson_val* v) { return v && yyjson_is_str(v) ? std::string(yyjson_get_str(v)) : ""; }

static ImpElement element(yyjson_val* o) {
    ImpElement e;
    e.ohm = vnumber(get(o, "ohm"));
    e.extra = vstring(get(o, "extra"));
    yyjson_val* c = get(o, "c_pf");
    yyjson_val* l = get(o, "l_nh");
    e.c_pf = c ? vnumber(c) : 0.0;
    e.l_nh = l ? vnumber(l) : 0.0;
    return e;
}

// ---- comparisons --------------------------------------------------------------------------------------------------------

static int nonfinite_class(double v) { return std::isnan(v) ? 1 : v > 0 && std::isinf(v) ? 2 : std::isinf(v) ? 3 : 0; }

// The worst error of one part against its reference, relative to the reference with a floor of atol; a part that is
// not finite must be the same kind of not finite (NaN, +inf, -inf).
static double part_error(double v, double r, double atol) {
    int cv = nonfinite_class(v), cr = nonfinite_class(r);
    if (cv || cr) return cv == cr ? 0.0 : INFINITY;
    return std::fabs(v - r) / (std::fabs(r) + atol);
}

static void check_rvec(const std::string& name, const RVec& v, const RVec& r, double tol) {
    if (v.size() != r.size()) {
        report(false, name, "length " + std::to_string(v.size()), "length " + std::to_string(r.size()), INFINITY, tol);
        return;
    }
    double scale = 0.0;
    for (double x : r)
        if (std::isfinite(x)) scale = std::max(scale, std::fabs(x));
    double atol = scale > 0 ? 1e-12 * scale : 1e-300;
    double worst = 0.0;
    size_t wi = 0;
    for (size_t i = 0; i < r.size(); ++i) {
        double e = part_error(v[i], r[i], atol);
        if (!(e <= worst)) {
            worst = e;
            wi = i;
        }
    }
    bool ok = worst <= tol;
    report(ok, name, r.empty() ? "[]" : num(v[wi]), r.empty() ? "[]" : num(r[wi]), worst, tol);
}

static void check_cvec(const std::string& name, const CVec& v, const CVec& r, double tol) {
    if (v.size() != r.size()) {
        report(false, name, "length " + std::to_string(v.size()), "length " + std::to_string(r.size()), INFINITY, tol);
        return;
    }
    double scale = 0.0;
    for (const Cx& x : r)
        if (cfinite(x)) scale = std::max(scale, cabs(x));
    double atol = scale > 0 ? 1e-12 * scale : 1e-300;
    double worst = 0.0;
    size_t wi = 0;
    for (size_t i = 0; i < r.size(); ++i) {
        double e;
        if (cfinite(v[i]) && cfinite(r[i])) e = cabs(v[i] - r[i]) / (cabs(r[i]) + atol);
        else e = std::max(part_error(v[i].re, r[i].re, atol), part_error(v[i].im, r[i].im, atol));
        if (!(e <= worst)) {
            worst = e;
            wi = i;
        }
    }
    bool ok = worst <= tol;
    std::string vs = r.empty() ? "[]" : num(v[wi].re) + (v[wi].im < 0 ? "" : "+") + num(v[wi].im) + "j";
    std::string rs = r.empty() ? "[]" : num(r[wi].re) + (r[wi].im < 0 ? "" : "+") + num(r[wi].im) + "j";
    report(ok, name, vs, rs, worst, tol);
}

static void check_text(const std::string& name, const std::string& v, const std::string& r) {
    bool ok = v == r;
    size_t at = 0;
    while (at < v.size() && at < r.size() && v[at] == r[at]) ++at;
    std::string vs = ok ? clip(v) : "..." + clip(v.substr(at > 20 ? at - 20 : 0));
    std::string rs = ok ? clip(r) : "..." + clip(r.substr(at > 20 ? at - 20 : 0));
    report(ok, name, "\"" + vs + "\"", "\"" + rs + "\"", ok ? 0.0 : 1.0, 0);
}

static void check_int(const std::string& name, int64_t v, int64_t r) {
    report(v == r, name, std::to_string(v), std::to_string(r), v == r ? 0.0 : 1.0, 0);
}

// A deep comparison of JSON values (the expected from Python, the value from the gateway): numbers with a relative
// tolerance (in arrays of numbers relative to the array's largest), null equal to null, strings exactly, except that
// the text of a missing file is compared up to its path (the two programs use different folders).
struct JsonDiff {
    double worst;
    std::string where, value, reference;
    bool structural;
};

static bool is_number_array(yyjson_val* a) {
    if (!yyjson_is_arr(a)) return false;
    yyjson_arr_iter it = yyjson_arr_iter_with(a);
    yyjson_val* e;
    while ((e = yyjson_arr_iter_next(&it)) != nullptr)
        if (!yyjson_is_num(e) && !yyjson_is_null(e)) return false;
    return true;
}

static std::string vtext(yyjson_val* v) {
    if (!v) return "(missing)";
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    std::string s = json_text(d, yyjson_val_mut_copy(d, v));
    yyjson_mut_doc_free(d);
    return clip(s, 60);
}

static std::string path_free(const std::string& s) {
    if (s.find("No such file") == std::string::npos && s.find("cannot find the file") == std::string::npos) return s;
    size_t q = s.find('\'');
    return q == std::string::npos ? s : s.substr(0, q);
}

static void json_diff(yyjson_val* v, yyjson_val* r, const std::string& where, double atol, JsonDiff* out) {
    if (out->structural) return;
    auto mismatch = [&]() {
        out->structural = true;
        out->where = where;
        out->value = vtext(v);
        out->reference = vtext(r);
    };
    if (!v || !r) {
        if (v || r) mismatch();
        return;
    }
    // Python writes NaN where the gateway writes null (json.dumps against yyjson's writer)
    bool vnull = yyjson_is_null(v) || (yyjson_is_num(v) && !std::isfinite(yyjson_get_num(v)));
    bool rnull = yyjson_is_null(r) || (yyjson_is_num(r) && !std::isfinite(yyjson_get_num(r)));
    if (vnull || rnull) {
        if (!(vnull && rnull)) mismatch();
        return;
    }
    if (yyjson_is_num(r) && yyjson_is_num(v)) {
        double a = yyjson_get_num(v), b = yyjson_get_num(r);
        double e = std::fabs(a - b) / (std::fabs(b) + atol);
        if (e > out->worst) {
            out->worst = e;
            out->where = where;
            out->value = num(a);
            out->reference = num(b);
        }
        return;
    }
    if (yyjson_get_type(v) != yyjson_get_type(r)) return mismatch();
    if (yyjson_is_str(r)) {
        if (path_free(yyjson_get_str(v)) != path_free(yyjson_get_str(r))) mismatch();
        return;
    }
    if (yyjson_is_bool(r)) {
        if (yyjson_get_bool(v) != yyjson_get_bool(r)) mismatch();
        return;
    }
    if (yyjson_is_arr(r)) {
        if (yyjson_arr_size(v) != yyjson_arr_size(r)) return mismatch();
        double a2 = atol;
        if (is_number_array(r)) {
            double scale = 0.0;
            for (size_t i = 0; i < yyjson_arr_size(r); ++i) scale = std::max(scale, std::fabs(vnumber(yyjson_arr_get(r, i))));
            a2 = scale > 0 ? 1e-12 * scale : 1e-300;
        }
        for (size_t i = 0; i < yyjson_arr_size(r); ++i)
            json_diff(yyjson_arr_get(v, i), yyjson_arr_get(r, i), where + "[" + std::to_string(i) + "]", a2, out);
        return;
    }
    if (yyjson_is_obj(r)) {
        if (yyjson_obj_size(v) != yyjson_obj_size(r)) return mismatch();
        yyjson_obj_iter it = yyjson_obj_iter_with(r);
        yyjson_val* k;
        while ((k = yyjson_obj_iter_next(&it)) != nullptr) {
            const char* key = yyjson_get_str(k);
            json_diff(yyjson_obj_get(v, key), yyjson_obj_iter_get_val(k), where + "." + key, 1e-300, out);
        }
    }
}

static void check_json(const std::string& name, yyjson_val* v, yyjson_val* r, double tol) {
    JsonDiff d{0.0, "", "", "", false};
    json_diff(v, r, "", 1e-300, &d);
    bool ok = !d.structural && d.worst <= tol;
    std::string where = d.where.empty() ? "" : " at " + d.where;
    report(ok, name + where, d.value.empty() ? "equal" : d.value, d.reference.empty() ? "equal" : d.reference,
           d.structural ? INFINITY : d.worst, tol);
}

// A JSON text from the gateway against a reference value.
static void check_json_text(const std::string& name, const std::string& text, yyjson_val* r, double tol) {
    yyjson_doc* doc = yyjson_read(text.data(), text.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
    if (!doc) {
        report(false, name, "not JSON: " + clip(text), vtext(r), INFINITY, tol);
        return;
    }
    check_json(name, yyjson_doc_get_root(doc), r, tol);
    yyjson_doc_free(doc);
}

// Texts of numbers (CSV): equal, or every cell that differs a number within the tolerance.
static void check_csv(const std::string& name, const std::string& v, const std::string& r, double tol) {
    if (v == r) {
        report(true, name, "equal text (" + std::to_string(v.size()) + " bytes)", "", 0.0, tol);
        return;
    }
    auto split = [](const std::string& s, char sep) {
        std::vector<std::string> out;
        size_t a = 0;
        for (;;) {
            size_t b = s.find(sep, a);
            out.push_back(s.substr(a, b == std::string::npos ? std::string::npos : b - a));
            if (b == std::string::npos) break;
            a = b + 1;
        }
        return out;
    };
    std::vector<std::string> lv = split(v, '\n'), lr = split(r, '\n');
    double worst = 0.0;
    std::string wv, wr;
    bool same_shape = lv.size() == lr.size();
    for (size_t i = 0; same_shape && i < lv.size(); ++i) {
        if (lv[i] == lr[i]) continue;
        std::vector<std::string> cv = split(lv[i], ','), cr = split(lr[i], ',');
        if (cv.size() != cr.size()) {
            same_shape = false;
            wv = lv[i];
            wr = lr[i];
            break;
        }
        for (size_t k = 0; k < cv.size(); ++k) {
            if (cv[k] == cr[k]) continue;
            char *ea = nullptr, *eb = nullptr;
            double a = std::strtod(cv[k].c_str(), &ea), b = std::strtod(cr[k].c_str(), &eb);
            if (cv[k].empty() || cr[k].empty() || (*ea != 0 && *ea != '\r') || (*eb != 0 && *eb != '\r')) {
                same_shape = false;
                wv = cv[k];
                wr = cr[k];
                break;
            }
            double e = std::fabs(a - b) / (std::fabs(b) + 1e-300);
            if (e > worst) {
                worst = e;
                wv = cv[k];
                wr = cr[k];
            }
        }
    }
    bool ok = same_shape && worst <= tol;
    report(ok, name + " (numbers in the last digits)", clip(wv), clip(wr), same_shape ? worst : INFINITY, tol);
}

// A JSON text as Python wrote it (indentation, separators, key order, line ends): equal outside the numbers, and each
// number within the tolerance (a last digit may differ where a value differs in its last bit).
static void check_layout(const std::string& name, const std::string& v, const std::string& r, double tol) {
    size_t i = 0, j = 0;
    double worst = 0.0;
    std::string wv, wr;
    bool same = true;
    auto starts_number = [](const std::string& s, size_t k) {
        return k < s.size() && (std::isdigit(static_cast<unsigned char>(s[k])) ||
                                (s[k] == '-' && k + 1 < s.size() && std::isdigit(static_cast<unsigned char>(s[k + 1]))));
    };
    while (same && i < v.size() && j < r.size()) {
        if (starts_number(v, i) && starts_number(r, j)) {
            char *ev = nullptr, *er = nullptr;
            double a = std::strtod(v.c_str() + i, &ev), b = std::strtod(r.c_str() + j, &er);
            size_t ni = static_cast<size_t>(ev - v.c_str()), nj = static_cast<size_t>(er - r.c_str());
            bool int_a = v.substr(i, ni - i).find_first_of(".eE") == std::string::npos;
            bool int_b = r.substr(j, nj - j).find_first_of(".eE") == std::string::npos;
            double e = int_a != int_b ? INFINITY : std::fabs(a - b) / (std::fabs(b) + 1e-300);
            if (!(e <= worst)) {
                worst = e;
                wv = v.substr(i, ni - i);
                wr = r.substr(j, nj - j);
            }
            i = ni;
            j = nj;
        } else if (v[i] == r[j]) {
            ++i;
            ++j;
        } else {
            same = false;
            wv = clip(v.substr(i > 10 ? i - 10 : 0, 40));
            wr = clip(r.substr(j > 10 ? j - 10 : 0, 40));
        }
    }
    same = same && i == v.size() && j == r.size();
    bool ok = same && worst <= tol;
    report(ok, name + " (text outside the numbers equal)", wv.empty() ? "equal" : wv, wr.empty() ? "equal" : wr,
           same ? worst : INFINITY, tol);
}

// ---- 1. the formulas ----------------------------------------------------------------------------------------------------

static void formulas(yyjson_val* root) {
    const double tol = 1e-9;
    yyjson_val* e;
    size_t i, n;
    std::printf("--- 1. The formulas of impedance.py\n");
    yyjson_arr_foreach(get(root, "element_z"), i, n, e) {
        ImpElement s = element(get(e, "spec"));
        check_cvec("element_z " + s.extra + " " + num(s.ohm), imp_element_z(s, rvec(get(e, "f"))), cvec(get(e, "z")), tol);
    }
    yyjson_arr_foreach(get(root, "raw_z"), i, n, e) {
        std::string mode = vstring(get(e, "mode"));
        check_cvec("raw_z " + mode, imp_raw_z(cvec(get(e, "h")), cvec(get(e, "r")), mode == "series"), cvec(get(e, "z")),
                   tol);
    }
    yyjson_arr_foreach(get(root, "coordinate"), i, n, e)
        check_cvec("coordinate", imp_coordinate(cvec(get(e, "h_m")), cvec(get(e, "h_thru"))), cvec(get(e, "out")), tol);
    yyjson_arr_foreach(get(root, "parallel"), i, n, e)
        check_cvec("parallel", imp_parallel(cvec(get(e, "a")), cvec(get(e, "b"))), cvec(get(e, "out")), tol);
    for (int series = 1; series >= 0; --series) {
        const char* key = series ? "series_parameters" : "shunt_parameters";
        yyjson_arr_foreach(get(root, key), i, n, e) {
            yyjson_val* w = get(e, "w");
            CVec co, cs, cl;
            bool ho = !yyjson_is_null(get(w, "open")), hs = !yyjson_is_null(get(w, "short")),
                 hl = !yyjson_is_null(get(w, "load"));
            if (ho) co = cvec(get(w, "open"));
            if (hs) cs = cvec(get(w, "short"));
            if (hl) cl = cvec(get(w, "load"));
            double y_in2 = vnumber(get(e, "y_in2"));
            ImpParams p = series ? imp_series_parameters(ho ? &co : nullptr, hs ? &cs : nullptr, hl ? &cl : nullptr,
                                                         cvec(get(e, "z_std")), cvec(get(e, "z_r")), cx(y_in2))
                                 : imp_shunt_parameters(ho ? &co : nullptr, hs ? &cs : nullptr, hl ? &cl : nullptr,
                                                        cvec(get(e, "z_std")), cvec(get(e, "z_r")), cx(y_in2));
            std::string nm = std::string(key) + " (open " + (ho ? "measured" : "skipped") + ", short " +
                             (hs ? "measured" : "skipped") + ", load " + (hl ? "measured" : "skipped") +
                             ", R_in2 " + num(1 / y_in2) + ")";
            yyjson_val* o = get(e, "out");
            check_cvec(nm + " R'", p.r_eff, cvec(get(o, "r_eff")), tol);
            check_cvec(nm + " Y", p.y, cvec(get(o, "y")), tol);
            check_cvec(nm + " Z_L", p.z_l, cvec(get(o, "z_l")), tol);
        }
    }
    yyjson_arr_foreach(get(root, "corrected"), i, n, e) {
        std::string mode = vstring(get(e, "mode"));
        yyjson_val* pj = get(e, "p");
        ImpParams p{cvec(get(pj, "r_eff")), cvec(get(pj, "y")), cvec(get(pj, "z_l"))};
        check_cvec("corrected " + mode + " #" + std::to_string(i),
                   imp_corrected(mode == "series", cvec(get(e, "h_m")), cvec(get(e, "h_thru")), p), cvec(get(e, "z")),
                   tol);
    }
    yyjson_arr_foreach(get(root, "osl"), i, n, e)
        check_cvec("osl (Eq. 5) #" + std::to_string(i),
                   imp_osl(cvec(get(e, "m_o")), cvec(get(e, "m_s")), cvec(get(e, "m_l")), cvec(get(e, "m_x")),
                           cvec(get(e, "z_std"))),
                   cvec(get(e, "z")), tol);
    yyjson_arr_foreach(get(root, "interpolate"), i, n, e) {
        std::string nm = "interpolate " + vstring(get(e, "method")) + ", " + vstring(get(e, "name"));
        CVec out;
        std::vector<char> outside;
        imp_interpolate(rvec(get(e, "f_cal")), cvec(get(e, "values")), rvec(get(e, "f")),
                        vstring(get(e, "method")) == "pchip", &out, &outside);
        check_cvec(nm, out, cvec(get(e, "out")), tol);
        yyjson_val* ro = get(e, "outside");
        int64_t bad = 0;
        for (size_t k = 0; k < yyjson_arr_size(ro); ++k)
            if (k >= outside.size() || (outside[k] != 0) != yyjson_get_bool(yyjson_arr_get(ro, k))) ++bad;
        check_int(nm + ", outside: points that differ", bad, 0);
    }
    yyjson_arr_foreach(get(root, "correct"), i, n, e) {
        std::string mode = vstring(get(e, "mode"));
        bool series = mode == "series";
        yyjson_val* sj = get(e, "steps");
        ImpStep st[IMP_STEPS];
        const ImpStep* steps[IMP_STEPS];
        std::string skipped;
        for (int s = 0; s < IMP_STEPS; ++s) {
            yyjson_val* v = get(sj, kImpSteps[s]);
            steps[s] = nullptr;
            if (v && !yyjson_is_null(v)) {
                st[s].f = rvec(get(v, "f"));
                st[s].h = cvec(get(v, "h"));
                steps[s] = &st[s];
            } else {
                skipped += std::string(skipped.empty() ? "" : "+") + kImpSteps[s];
            }
        }
        std::string nm = "correct #" + std::to_string(i) + " " + mode + ", " + vstring(get(e, "method")) + ", " +
                         vstring(get(e, "load")) + ", skipped " + (skipped.empty() ? "none" : skipped);
        RVec f = rvec(get(e, "f"));
        ImpElement r_spec = element(get(e, "r_spec"));
        std::string input_type = vstring(get(e, "input_type"));
        ImpResult res = imp_correct(series, f, cvec(get(e, "h_m")), steps, r_spec, element(get(e, "std_spec")),
                                    input_type, vstring(get(e, "method")) == "pchip");
        yyjson_val* o = get(e, "out");
        check_cvec(nm + ": Z", res.z, cvec(get(o, "z")), tol);
        check_cvec(nm + ": Z_raw", res.z_raw, cvec(get(o, "z_raw")), tol);
        check_cvec(nm + ": H_thru", res.h_thru, cvec(get(o, "h_thru")), tol);
        check_cvec(nm + ": x", res.x, cvec(get(o, "x")), tol);
        check_cvec(nm + ": R'", res.p.r_eff, cvec(get(o, "r_eff")), tol);
        check_cvec(nm + ": Y", res.p.y, cvec(get(o, "y")), tol);
        check_cvec(nm + ": Z_L", res.p.z_l, cvec(get(o, "z_l")), tol);
        yyjson_val* co = get(o, "coords");
        for (int s = IMP_OPEN; s < IMP_STEPS; ++s) {
            yyjson_val* cj = get(co, kImpSteps[s]);
            bool have = cj && !yyjson_is_null(cj);
            if (have != res.have_coord[s]) check_int(nm + ": coordinate of the " + kImpSteps[s] + " present", res.have_coord[s], have);
            else if (have) check_cvec(nm + ": coordinate of the " + kImpSteps[s], res.coord[s], cvec(cj), tol);
        }
        yyjson_val* ro = get(o, "outside");
        int64_t bad = 0;
        for (size_t k = 0; k < yyjson_arr_size(ro); ++k)
            if (k >= res.outside.size() || (res.outside[k] != 0) != yyjson_get_bool(yyjson_arr_get(ro, k))) ++bad;
        check_int(nm + ": outside, points that differ", bad, 0);
        // the flags with the coherence, the sample rate and the limits of the case
        ImpLimits lim = kImpLimits;
        yyjson_val* lj = get(e, "limits");
        if (lj && yyjson_is_obj(lj) && get(lj, "compensation")) lim.compensation = vnumber(get(lj, "compensation"));
        yyjson_val* cohj = get(e, "coherence");
        RVec coh = rvec(cohj);
        double rate = vnumber(get(e, "sample_rate"));
        std::vector<int64_t> bits = imp_flags(series, f, res, r_spec.ohm, cohj && !yyjson_is_null(cohj) ? &coh : nullptr,
                                              std::isfinite(rate) ? rate : 0.0, lim);
        yyjson_val* fj = get(e, "flags");
        int64_t badf = 0, first_v = 0, first_r = 0;
        for (size_t k = 0; k < yyjson_arr_size(fj); ++k) {
            int64_t rb = yyjson_get_sint(yyjson_arr_get(fj, k));
            if (k >= bits.size() || bits[k] != rb) {
                if (!badf) {
                    first_v = k < bits.size() ? bits[k] : -1;
                    first_r = rb;
                }
                ++badf;
            }
        }
        report(badf == 0, nm + ": flags (points that differ " + std::to_string(badf) + ")", std::to_string(first_v),
               std::to_string(first_r), static_cast<double>(badf), 0);
        // the checks of Section 5.7
        bool measured[IMP_STEPS] = {false, false, false, false};
        yyjson_val* mj = get(e, "measured");
        for (size_t k = 0; k < yyjson_arr_size(mj); ++k) {
            int s = -1;
            for (int q = 0; q < IMP_STEPS; ++q)
                if (vstring(yyjson_arr_get(mj, k)) == kImpSteps[q]) s = q;
            if (s >= 0) measured[s] = true;
        }
        std::string checks[IMP_STEPS];
        imp_step_checks(series, res, r_spec, input_type, measured, checks);
        yyjson_val* cj = get(e, "step_checks");
        for (int s = 0; s < IMP_STEPS; ++s) {
            std::string ref = vstring(get(cj, kImpSteps[s]));
            if (!ref.empty() || !checks[s].empty()) check_text(nm + ": step check of the " + kImpSteps[s], checks[s], ref);
        }
    }
    yyjson_arr_foreach(get(root, "representations"), i, n, e) {
        ImpRep rep = imp_representations(rvec(get(e, "f")), cvec(get(e, "z")));
        yyjson_val* o = get(e, "out");
        for (int k = 0; k < IMP_REP_COUNT; ++k)
            check_rvec("representations " + vstring(get(e, "load")) + ": " + kImpRepNames[k], rep.v[k],
                       rvec(get(o, kImpRepNames[k])), tol);
    }
    yyjson_arr_foreach(get(root, "swap_check"), i, n, e) {
        std::string mode = vstring(get(e, "mode"));
        check_text("swap_check " + mode + " #" + std::to_string(i),
                   imp_swap_check(mode == "series", cvec(get(e, "h_open")), cvec(get(e, "h_short"))),
                   vstring(get(e, "out")));
    }
    yyjson_arr_foreach(get(root, "ohm"), i, n, e) {
        double v = vnumber(get(e, "v"));
        check_text("resistance text of " + num(v), imp_ohm_text(v), vstring(get(e, "out")));
    }
    yyjson_arr_foreach(get(root, "flag_text"), i, n, e) {
        int64_t b = yyjson_get_sint(get(e, "bits"));
        check_text("flag names of " + std::to_string(b), imp_flag_text(b), vstring(get(e, "out")));
    }
    yyjson_arr_foreach(get(root, "zma"), i, n, e)
        check_text("ZMA text #" + std::to_string(i), imp_zma_text(rvec(get(e, "f")), cvec(get(e, "z"))),
                   vstring(get(e, "out")));
    yyjson_arr_foreach(get(root, "csv"), i, n, e) {
        yyjson_val* cohj = get(e, "coherence");
        RVec coh = rvec(cohj);
        std::vector<int64_t> bits;
        yyjson_val* fj = get(e, "flags");
        for (size_t k = 0; k < yyjson_arr_size(fj); ++k) bits.push_back(yyjson_get_sint(yyjson_arr_get(fj, k)));
        std::vector<std::string> header;
        yyjson_val* hj = get(e, "header");
        for (size_t k = 0; k < yyjson_arr_size(hj); ++k) header.push_back(vstring(yyjson_arr_get(hj, k)));
        check_csv("CSV text #" + std::to_string(i),
                  imp_csv_text(rvec(get(e, "f")), cvec(get(e, "z")), cvec(get(e, "h_m")),
                               cohj && !yyjson_is_null(cohj) ? &coh : nullptr, bits, header),
                  vstring(get(e, "out")), 1e-8);
    }
    yyjson_arr_foreach(get(root, "from_fra_rows"), i, n, e) {
        std::vector<RVec> rows;
        yyjson_val* rj = get(e, "rows");
        for (size_t k = 0; k < yyjson_arr_size(rj); ++k) rows.push_back(rvec(yyjson_arr_get(rj, k)));
        RVec f, coh;
        CVec h;
        imp_from_fra_rows(rows, &f, &h, &coh);
        std::string nm = "from_fra_rows (" + std::to_string(rows.size()) + " rows)";
        check_rvec(nm + ": f", f, rvec(get(e, "f")), tol);
        check_cvec(nm + ": H", h, cvec(get(e, "h")), tol);
        check_rvec(nm + ": coherence", coh, rvec(get(e, "coherence")), tol);
    }
}

// ---- 2. the service ----------------------------------------------------------------------------------------------------

struct SentCommand {
    uint32_t code, target;
    std::vector<double> args;
    std::vector<int64_t> iargs;
};
static std::vector<SentCommand> g_sent;
static int g_run_no = 0;
static double g_t0 = 0.0;

// The stand-in for the engine: records each command and answers it as done, with the next run number and 21 steps,
// as the Python check's stand-in does.
static void command_hook(uint32_t code, uint32_t target, const std::vector<double>& args,
                         const std::vector<int64_t>& iargs, const char* text, CmdResult* out) {
    (void)text;
    g_sent.push_back(SentCommand{code, target, args, iargs});
    ++g_run_no;
    out->status = CS_DONE;
    out->result_code = 0;
    out->results[0] = g_run_no;
    out->results[1] = 21.0;
    out->results[2] = out->results[3] = 0.0;
    std::snprintf(out->reply, sizeof(out->reply), "ok");
}

static double fixed_clock() { return g_t0; }

// ---- the panels' replies ----------------------------------------------------------------------------------------------
// The page's panels, by the keys of impedance.messages and impedance.levels, and the spot's, kept in spot.message and
// spot.level.
static const char* const kPanels[] = {"device", "thru", "open", "short", "load", "calibration", "sets", "spot"};
constexpr int kPanelCount = 8;
constexpr int kSpotPanel = 7;

static int panel_index(const std::string& key) {
    for (int p = 0; p < kPanelCount; ++p)
        if (key == kPanels[p]) return p;
    return -1;
}

// A panel's reply in the state's impedance field: its text and its level ("(absent)" when the field is missing).
static void panel_reply(yyjson_val* imp, int p, std::string* text, std::string* level) {
    yyjson_val* t = p == kSpotPanel ? get(get(imp, "spot"), "message") : get(get(imp, "messages"), kPanels[p]);
    yyjson_val* l = p == kSpotPanel ? get(get(imp, "spot"), "level") : get(get(imp, "levels"), kPanels[p]);
    *text = t && yyjson_is_str(t) ? yyjson_get_str(t) : "(absent)";
    *level = l && yyjson_is_str(l) ? yyjson_get_str(l) : "(absent)";
}

// The impedance field without the panels' replies, which the Python service did not have (messages, levels,
// spot.message and spot.level), as JSON text.
static std::string without_panels(yyjson_val* imp) {
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* v = yyjson_val_mut_copy(d, imp);
    if (yyjson_mut_is_obj(v)) {
        yyjson_mut_obj_remove_key(v, "messages");
        yyjson_mut_obj_remove_key(v, "levels");
        yyjson_mut_val* spot = yyjson_mut_obj_get(v, "spot");
        if (yyjson_mut_is_obj(spot)) {
            yyjson_mut_obj_remove_key(spot, "message");
            yyjson_mut_obj_remove_key(spot, "level");
        }
    }
    std::string s = json_text(d, v);
    yyjson_mut_doc_free(d);
    return s;
}

// The panel whose reply an event of the reference makes, or -1 when it makes none (interfaces.md, Section 13.1):
//   measure: the step's row or the device's (the Sweep panel), the Sweep panel also for a role that is neither;
//   cancel: the Sweep panel; clear: the step's or the device's; settings: the Calibration panel's line, when it failed
//   (the reference's reply starts "The correction could not be computed: ", ui_audit.md, IMP-28); set_save, set_load, set_delete, set_import: the sets; spot_start and
//   spot_stop: the spot; a stepped sine's result, or its failed or cancelled end, that ends the sweep pending before it
//   (pending before, none after): the step's or the device's; hello, the lock-in's snapshots and the spot mode the
//   check switches: none.
static int panel_of_event(yyjson_val* e, const std::string& pending_before) {
    const std::string kind = vstring(get(e, "kind"));
    yyjson_val* state = get(e, "state");
    if (kind == "fra_result" || kind == "fra_status") {
        yyjson_val* after = get(state, "pending");
        const bool ended = !pending_before.empty() && (after == nullptr || yyjson_is_null(after));
        return ended ? panel_index(pending_before) : -1;
    }
    if (kind != "msg") return -1;
    yyjson_val* m = get(e, "msg");
    const std::string act = vstring(get(m, "action")), role = vstring(get(m, "role"));
    const int role_p = role == "device" || role == "thru" || role == "open" || role == "short" || role == "load"
                           ? panel_index(role) : -1;
    if (act == "measure") return role_p >= 0 ? role_p : panel_index("device");
    if (act == "cancel") return panel_index("device");
    if (act == "clear") return role_p;
    if (act == "settings")
        return vstring(get(state, "message")).rfind("The correction could not be computed: ", 0) == 0
                   ? panel_index("calibration") : -1;
    if (act == "set_save" || act == "set_load" || act == "set_delete" || act == "set_import")
        return panel_index("sets");
    if (act == "spot_start" || act == "spot_stop") return kSpotPanel;
    return -1;
}

static void service(yyjson_val* root) {
    const double tol = 1e-9;
    std::printf("--- 2. The service (impedanceweb.py) on the same messages\n");
    g_t0 = vnumber(get(root, "t0"));
    std::filesystem::path tmp = std::filesystem::temp_directory_path() / "impedance-check-gateway";
    std::error_code ec;
    std::filesystem::remove_all(tmp, ec);
    std::filesystem::create_directories(tmp, ec);
    std::u8string tu = tmp.u8string();
    impedance_set_folder(std::string(tu.begin(), tu.end()));
    impedance_set_clock(fixed_clock);
    // the CSVs written at t0, their local times at -05:00 on any computer (interfaces.md, Section 37; the reference's
    // texts carry these times: notes/framework/scripts_archive/csv_time/update_reference_data.py)
    csv_time_set_for_check(fixed_clock, -300);
    gw_set_command_hook(command_hook);
    // the lock-in's settings as the lock-in part keeps them (gateway.py, self.lockin_cfg: the statistics window of
    // 30 s, every demodulator off), as the Python check's stand-in has them
    store_default("lockin", "lockin");
    std::string last_result;
    yyjson_val* last_result_ref = nullptr;
    // each panel's reply as the events so far have made it: the reference's message and level of the event that made it
    std::string want_text[kPanelCount], want_level[kPanelCount];
    for (int p = 0; p < kPanelCount; ++p) want_level[p] = "ok";
    std::string pending_before;  // the step or the device pending before the event, "" for none (the reference's)
    yyjson_val* e;
    size_t i, n;
    yyjson_arr_foreach(get(root, "events"), i, n, e) {
        std::string kind = vstring(get(e, "kind"));
        std::string nm = "event " + std::to_string(i) + " (" + kind;
        size_t first_cmd = g_sent.size();
        if (kind == "msg") {
            yyjson_val* mj = get(e, "msg");
            nm += " " + vstring(get(mj, "action"));
            yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
            std::string text = json_text(d, yyjson_val_mut_copy(d, mj));
            yyjson_mut_doc_free(d);
            Msg m;
            if (msg_parse(text.data(), text.size(), &m)) {
                m.page = static_cast<int>(vnumber(get(e, "page")));
                gw_handle("impedance", &m);
                msg_free(&m);
            }
        } else if (kind == "fra_result") {
            std::vector<RVec> rows;
            yyjson_val* rj = get(e, "rows");
            for (size_t k = 0; k < yyjson_arr_size(rj); ++k) rows.push_back(rvec(yyjson_arr_get(rj, k)));
            impedance_on_fra_result(static_cast<int64_t>(vnumber(get(e, "run"))), rows,
                                    static_cast<int64_t>(vnumber(get(e, "reference"))),
                                    static_cast<int64_t>(vnumber(get(e, "response"))));
        } else if (kind == "fra_status") {
            impedance_on_fra_status(vstring(get(e, "status_in")));
        } else if (kind == "lockin") {
            yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
            impedance_on_lockin(yyjson_val_mut_copy(d, get(e, "snap")));
            yyjson_mut_doc_free(d);
        } else if (kind == "spot_on") {
            impedance_set_spot_on(yyjson_get_bool(get(e, "on")));
        }
        nm += ")";
        // the state message's impedance field
        std::string state = gw_state_message();
        // The reason a tone did not start is the generator part's message (its check covers it): with the generator
        // merged and no engine it reads "no engine", as the Python gateway's own _tone writes, where the Python
        // check's stand-in gateway left it empty. Only the impedance part's own wording is compared here, in every
        // field that carries it (the spot's reply and the last reply).
        {
            const std::string lead = "The tone did not start: ";
            yyjson_val* ref_msg = get(get(e, "state"), "message");
            if (yyjson_is_str(ref_msg) && std::string(yyjson_get_str(ref_msg)).rfind(lead, 0) == 0) {
                const std::string ref_reason = std::string(yyjson_get_str(ref_msg)).substr(lead.size());
                for (size_t at = state.find("\"message\":\"" + lead); at != std::string::npos;
                     at = state.find("\"message\":\"" + lead, at + 1)) {
                    size_t from = at + 11 + lead.size(), to = state.find('"', from);
                    state.replace(from, to - from, ref_reason);
                }
            }
        }
        yyjson_doc* sd = yyjson_read(state.data(), state.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
        yyjson_val* imp = sd ? get(yyjson_doc_get_root(sd), "impedance") : nullptr;
        {
            // the fields the Python service had: everything but the panels' replies, on both sides
            const std::string ref_text = without_panels(get(e, "state"));
            yyjson_doc* rd = yyjson_read(ref_text.data(), ref_text.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
            check_json_text(nm + ": state.impedance", imp ? without_panels(imp) : "null",
                            rd ? yyjson_doc_get_root(rd) : nullptr, tol);
            if (rd) yyjson_doc_free(rd);
        }
        {
            // the panels' replies: the reference's reply in the panel of the event's request, the others kept
            const int said = panel_of_event(e, pending_before);
            yyjson_val* ref_state = get(e, "state");
            if (said >= 0) {
                want_text[said] = vstring(get(ref_state, "message"));
                want_level[said] = vstring(get(ref_state, "level"));
            }
            yyjson_val* pend = get(ref_state, "pending");
            pending_before = pend && yyjson_is_str(pend) ? yyjson_get_str(pend) : "";
            // compared up to a missing file's path, and a tone's refusal up to its reason (the generator part's, as
            // above), which the spot's reply keeps after the last reply has moved on
            auto comparable = [](const std::string& t) {
                const std::string lead = "The tone did not start: ";
                return t.rfind(lead, 0) == 0 ? lead : path_free(t);
            };
            std::string value, reference;
            bool same = true;
            for (int p = 0; p < kPanelCount && same; ++p) {
                std::string text, level;
                panel_reply(imp, p, &text, &level);
                same = comparable(text) == comparable(want_text[p]) && level == want_level[p];
                if (!same) {
                    value = std::string(kPanels[p]) + " \"" + clip(text, 60) + "\" (" + level + ")";
                    reference = std::string(kPanels[p]) + " \"" + clip(want_text[p], 60) + "\" (" + want_level[p] + ")";
                }
            }
            if (same) {
                value = reference = said < 0 ? std::string("no panel's reply made; every panel kept")
                                             : std::string(kPanels[said]) + " \"" + clip(want_text[said], 60) + "\" (" +
                                                   want_level[said] + "), the others kept";
            }
            report(same, nm + ": each panel's reply and level", value, reference, same ? 0.0 : 1.0, 0);
        }
        if (sd) yyjson_doc_free(sd);
        // the latest impedance_result ("same": unchanged since the event before)
        std::string result = impedance_result_text();
        if (result.empty()) result = "{\"type\":\"impedance_result\",\"f\":[]}";
        yyjson_val* rr = get(e, "result");
        if (yyjson_is_str(rr)) rr = last_result_ref;
        else last_result_ref = rr;
        check_json_text(nm + ": impedance_result", result, rr, tol);
        last_result = result;
        // the latest status and spot messages
        std::string spot = impedance_spot_text(), status = impedance_status_text();
        yyjson_val* sp = get(e, "spot");
        if (spot.empty() || yyjson_is_null(sp)) check_int(nm + ": impedance_spot present", !spot.empty(), !yyjson_is_null(sp));
        else check_json_text(nm + ": impedance_spot", spot, sp, tol);
        yyjson_val* stj = get(e, "status");
        if (status.empty() || yyjson_is_null(stj))
            check_int(nm + ": impedance_status present", !status.empty(), !yyjson_is_null(stj));
        else check_json_text(nm + ": impedance_status", status, stj, tol);
        // the commands sent
        yyjson_val* cj = get(e, "commands");
        bool same = yyjson_arr_size(cj) == g_sent.size() - first_cmd;
        std::string vtxt, rtxt;
        for (size_t k = 0; k < yyjson_arr_size(cj); ++k) {
            yyjson_val* c = yyjson_arr_get(cj, k);
            rtxt += vtext(c) + " ";
            if (!same) continue;
            const SentCommand& s = g_sent[first_cmd + k];
            RVec ra = rvec(get(c, "args"));
            yyjson_val* ri = get(c, "iargs");
            same = s.code == vnumber(get(c, "code")) && s.target == vnumber(get(c, "target")) &&
                   s.args.size() == ra.size() && s.iargs.size() == yyjson_arr_size(ri);
            for (size_t q = 0; same && q < ra.size(); ++q) same = s.args[q] == ra[q];
            for (size_t q = 0; same && q < s.iargs.size(); ++q) same = s.iargs[q] == yyjson_get_sint(yyjson_arr_get(ri, q));
        }
        for (size_t k = first_cmd; k < g_sent.size(); ++k) {
            vtxt += "{code " + std::to_string(g_sent[k].code) + ", iargs";
            for (int64_t q : g_sent[k].iargs) vtxt += " " + std::to_string(q);
            vtxt += "} ";
        }
        if (!yyjson_arr_size(cj) && first_cmd == g_sent.size()) {
            vtxt = rtxt = "none";
        }
        report(same, nm + ": engine commands", clip(vtxt, 120), clip(rtxt, 120), same ? 0.0 : 1.0, 0);
        // the files, at some events
        yyjson_val* csv = get(e, "csv");
        if (csv) {
            std::string text;
            bool have = impedance_csv(&text);
            if (yyjson_is_null(csv)) check_int(nm + ": CSV present", have, 0);
            else check_csv(nm + ": /impedance/result.csv", text, vstring(csv), 1e-8);
            have = impedance_zma(&text);
            yyjson_val* zma = get(e, "zma");
            if (yyjson_is_null(zma)) check_int(nm + ": ZMA present", have, 0);
            else check_csv(nm + ": /impedance/result.zma", text, vstring(zma), 1e-8);
            yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
            yyjson_mut_val* tr = impedance_trace(d);
            std::string trace = tr ? json_text(d, tr) : "null";
            yyjson_mut_doc_free(d);
            check_json_text(nm + ": Files-page trace", trace, get(e, "trace"), tol);
            std::string current = impedance_current_set_text();
            check_json_text(nm + ": /impedance/set/current.json", current, get(e, "current_set"), tol);
            check_layout(nm + ": /impedance/set/current.json as text", current, vstring(get(e, "current_set_text")), tol);
            yyjson_val* sf = get(e, "set_file");
            if (sf && !yyjson_is_null(get(sf, "text"))) {
                std::string fname = vstring(get(sf, "name")) + ".json";
                std::ifstream in(tmp / "impedance_sets" / std::filesystem::path(std::u8string(fname.begin(), fname.end())),
                                 std::ios::binary);
                std::ostringstream ss;
                ss << in.rdbuf();
                // the gateway writes the file with the platform's line ends; the reference was written on Windows
                std::string ref_text = vstring(get(sf, "text"));
#ifndef _WIN32
                for (size_t p = ref_text.find("\r\n"); p != std::string::npos; p = ref_text.find("\r\n", p))
                    ref_text.erase(p, 1);
#endif
                check_layout(nm + ": the saved set's file " + fname, ss.str(), ref_text, tol);
            }
        }
    }
    gw_set_command_hook(nullptr);
    std::filesystem::remove_all(tmp, ec);
}

// ---- 3. A run in progress is never replaced ---------------------------------------------------------------------------
// The engine runs one frequency-response run at a time. While the FRA's phase as last polled (the hook impedance.h
// names) says a run is aligning, measuring or analyzing, a step's or the device's Measure sends no command and says
// why: the FRA page's measurement, or this page's own sweep. The phase is stood in for here.
static const char* g_phase_now = "idle";
static const char* phase_stand_in() { return g_phase_now; }

// A field of the state message by its path from the root, its keys joined by dots ("impedance.messages.thru"), as
// text: "null" for null, "(none)" when it is missing, a number as its digits.
static std::string state_path(const std::string& path) {
    std::string state = gw_state_message();
    yyjson_doc* sd = yyjson_read(state.data(), state.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
    yyjson_val* v = sd ? yyjson_doc_get_root(sd) : nullptr;
    for (size_t start = 0; v != nullptr;) {
        const size_t dot = path.find('.', start);
        const std::string key = path.substr(start, dot == std::string::npos ? std::string::npos : dot - start);
        v = yyjson_is_obj(v) ? yyjson_obj_getn(v, key.data(), key.size()) : nullptr;
        if (dot == std::string::npos) break;
        start = dot + 1;
    }
    std::string out = v == nullptr        ? "(none)"
                      : yyjson_is_null(v) ? "null"
                      : yyjson_is_str(v)  ? yyjson_get_str(v)
                      : yyjson_is_int(v)  ? std::to_string(yyjson_get_sint(v))
                                          : "?";
    if (sd) yyjson_doc_free(sd);
    return out;
}

static std::string state_field(const char* key) { return state_path(std::string("impedance.") + key); }

static void run_in_progress() {
    std::printf("--- 3. A run in progress is not replaced\n");
    impedance_set_hooks(ImpedanceHooks{phase_stand_in, nullptr});
    gw_set_command_hook(command_hook);
    struct Case {
        const char* phase;    // the FRA's phase as last polled
        const char* role;     // the step measured
        size_t commands;      // the engine commands it sends
        const char* message;  // the page's message after it
        const char* pending;  // the step pending after it
    };
    const Case cases[] = {
        {"measuring", "thru", 0, "The FRA page's measurement holds the engine.", "null"},
        {"aligning", "device", 0, "The FRA page's measurement holds the engine.", "null"},
        {"analyzing", "open", 0, "The FRA page's measurement holds the engine.", "null"},
        {"complete", "thru", 1, "Measuring the thru: 21 steps.", "thru"},
        {"measuring", "open", 0, "A sweep is running: wait for it or cancel it first.", "thru"},
    };
    auto send_imp = [](const std::string& body) {
        Msg m;
        if (msg_parse(body.data(), body.size(), &m)) {
            m.page = 1;
            gw_handle("impedance", &m);
            msg_free(&m);
        }
    };
    int thru_run = 0;
    for (const Case& c : cases) {
        g_phase_now = c.phase;
        const size_t first = g_sent.size();
        send_imp(std::string("{\"type\":\"impedance\",\"action\":\"measure\",\"role\":\"") + c.role + "\"}");
        if (c.commands > 0) thru_run = g_run_no;
        const std::string nm = std::string("FRA phase ") + c.phase + ", Measure " + c.role;
        check_int(nm + ": engine commands sent", static_cast<int64_t>(g_sent.size() - first),
                  static_cast<int64_t>(c.commands));
        check_text(nm + ": the page's message", state_field("message"), c.message);
        check_text(nm + ": the step pending", state_field("pending"), c.pending);
        // the reply in the row or panel of the step asked for, at its level
        const std::string key = std::string("messages.") + c.role, level = std::string("levels.") + c.role;
        check_text(nm + ": impedance." + key, state_field(key.c_str()), c.message);
        check_text(nm + ": impedance." + level, state_field(level.c_str()), c.commands > 0 ? "ok" : "error");
    }
    // Cancel and spot_start while the FRA page's run holds the engine (g_pending is cleared first by cancelling thru):
    g_phase_now = "measuring";
    {
        const size_t first = g_sent.size();
        send_imp("{\"type\":\"impedance\",\"action\":\"cancel\"}");
        check_int("this page's thru measuring, Cancel: engine commands sent",
                  static_cast<int64_t>(g_sent.size() - first), 1);
    }
    impedance_on_fra_status("{\"run\":" + std::to_string(thru_run) +
                            ",\"phase\":\"cancelled\",\"done\":0,\"total\":21,\"message\":\"cancelled\"}");
    check_text("after thru cancelled: pending cleared", state_field("pending"), "null");
    for (const char* ph : {"aligning", "measuring", "analyzing"}) {
        g_phase_now = ph;
        const size_t first = g_sent.size();
        send_imp("{\"type\":\"impedance\",\"action\":\"cancel\"}");
        const std::string nm = std::string("FRA phase ") + ph + ", other run, Cancel";
        check_int(nm + ": engine commands sent", static_cast<int64_t>(g_sent.size() - first), 0);
        check_text(nm + ": the page's message", state_field("message"), "The FRA page's measurement holds the engine.");
        check_text(nm + ": in the Sweep panel, impedance.messages.device", state_field("messages.device"),
                   "The FRA page's measurement holds the engine.");
        check_text(nm + ": impedance.levels.device", state_field("levels.device"), "error");
    }
    {
        g_phase_now = "analyzing";
        const size_t first = g_sent.size();
        send_imp("{\"type\":\"impedance\",\"action\":\"spot_start\"}");
        check_int("FRA phase analyzing, spot_start: engine commands sent",
                  static_cast<int64_t>(g_sent.size() - first), 0);
        check_text("FRA phase analyzing, spot_start: the page's message", state_field("message"),
                   "The FRA page's measurement holds the engine.");
        check_text("FRA phase analyzing, spot_start: in the spot's panel, impedance.spot.message",
                   state_field("spot.message"), "The FRA page's measurement holds the engine.");
        check_text("FRA phase analyzing, spot_start: impedance.spot.level", state_field("spot.level"), "error");
    }
    g_phase_now = "idle";
    gw_set_command_hook(nullptr);
    impedance_set_hooks(ImpedanceHooks{fra_phase, gen_fra_warning});  // as gw_init wired them (wiring.cpp)
}

// ---- 4. Each panel's reply, its level and its tag -------------------------------------------------------------------
// interfaces.md, Sections 8.3 and 13.1; ui_audit.md, IMP-2 and IMP-3. Requests from pages 3 and 5 (the core tags what
// it stores while it handles a page's request with that page's number); a sweep's end read while another page's
// request is handled (page 7) still answers the page that started the sweep.
static const char* const kWarning = "Output 1 also plays Source 2: the response contains it.";
// IMP-3: the warning in the impedance page's own words, with the generator's outputs and signals (GEN-23, SWP-21)
static const char* const kOwnWarning = "Output 1 also plays Source 2: the impedance measured includes it.";
static bool g_warn_now = false;
static std::string warning_stand_in(uint32_t) { return g_warn_now ? kWarning : ""; }

static long long tag_of(const std::string& path) {  // the state's replies[path], -1 when it names none
    std::string state = gw_state_message();
    yyjson_doc* sd = yyjson_read(state.data(), state.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
    yyjson_val* r = sd ? get(yyjson_doc_get_root(sd), "replies") : nullptr;
    yyjson_val* v = r ? yyjson_obj_getn(r, path.data(), path.size()) : nullptr;
    long long out = v && yyjson_is_int(v) ? static_cast<long long>(yyjson_get_sint(v)) : -1;
    if (sd) yyjson_doc_free(sd);
    return out;
}

// The reply at a panel's path (impedance.messages.<panel> or impedance.spot.message): its text ("*" any text that is
// not empty), its level and its tag (-1: none).
static void expect_reply(const std::string& name, const std::string& panel, const std::string& text,
                         const std::string& level, long long tag) {
    const bool spot = panel == "spot";
    const std::string path = spot ? "impedance.spot.message" : "impedance.messages." + panel;
    const std::string level_path = spot ? "impedance.spot.level" : "impedance.levels." + panel;
    const std::string got = state_path(path);
    if (text == "*")
        report(!got.empty() && got != "(none)", name + ": " + path, "\"" + clip(got) + "\"", "a reply", 0.0, 0);
    else
        check_text(name + ": " + path, got, text);
    check_text(name + ": " + level_path, state_path(level_path), level);
    check_int(name + ": replies[\"" + path + "\"]", tag_of(path), tag);
}

static void panel_tags() {
    std::printf("--- 4. Each panel's reply, its level and its tag\n");
    impedance_set_hooks(ImpedanceHooks{phase_stand_in, warning_stand_in});
    gw_set_command_hook(command_hook);
    g_phase_now = "idle";
    auto send_from = [](int page, const std::string& body) {
        Msg m;
        if (msg_parse(body.data(), body.size(), &m)) {
            m.page = page;
            gw_handle("impedance", &m);
            msg_free(&m);
        }
    };
    const std::string refused = "U1 and U2 must be different inputs.";
    send_from(3, R"({"type":"impedance","action":"settings","u1":0,"u2":0})");
    send_from(3, R"({"type":"impedance","action":"measure","role":"device"})");
    expect_reply("Measure device refused, from page 3", "device", refused, "error", 3);
    check_int("Measure device refused, from page 3: replies[\"impedance.message\"], the last reply",
              tag_of("impedance.message"), 3);
    send_from(5, R"({"type":"impedance","action":"measure","role":"thru"})");
    expect_reply("the thru's Measure refused, from page 5: in the thru's row", "thru", refused, "error", 5);
    expect_reply("the thru's Measure refused, from page 5: the Sweep panel's reply kept", "device", refused, "error",
                 3);
    send_from(5, R"({"type":"impedance","action":"measure","role":"short"})");
    expect_reply("the short's Measure refused, from page 5: in the short's row", "short", refused, "error", 5);
    send_from(3, R"({"type":"impedance","action":"measure","role":"load"})");
    expect_reply("the load's Measure refused, from page 3: in the load's row", "load", refused, "error", 3);
    send_from(5, R"({"type":"impedance","action":"settings","u1":0,"u2":1})");
    expect_reply("a setting taken makes no reply: the thru's row kept", "thru", refused, "error", 5);

    // IMP-3: the warning of other signals on the driven outputs, alone in the step's row, at the level warning, in the
    // impedance page's words (the hook gives the FRA's)
    g_warn_now = true;
    send_from(3, R"({"type":"impedance","action":"measure","role":"open"})");
    g_warn_now = false;
    const int open_run = g_run_no;
    expect_reply("the open's sweep started from page 3 while other sources play: the warning in its row", "open",
                 kOwnWarning, "warning", 3);
    check_text("and the last reply keeps the whole text", state_field("message"),
               std::string("Measuring the open: 21 steps. ") + kOwnWarning);
    check_text("at the level warning", state_field("level"), "warning");
    {
        const GwOrigin other(7);  // the poll that reads the end runs while page 7's request is handled
        impedance_on_fra_status("{\"run\":" + std::to_string(open_run) +
                                ",\"phase\":\"failed\",\"done\":0,\"total\":21,\"message\":\"no signal\"}");
    }
    expect_reply("the open's sweep failed: in its row, for page 3 that started it", "open",
                 "The open sweep failed: no signal", "error", 3);
    expect_reply("the open's end leaves the thru's row alone", "thru", refused, "error", 5);

    // the device's sweep from page 5; its result, with a point of too little signal, a warning
    send_from(5, R"({"type":"impedance","action":"measure","role":"device"})");
    const int device_run = g_run_no;
    expect_reply("Measure device from page 5: a plain confirmation", "device", "Measuring the device: 21 steps.", "ok",
                 5);
    {
        const GwOrigin other(7);
        std::vector<RVec> rows(10, RVec{kNaN, kNaN, kNaN});
        rows[0] = {100.0, 1000.0, 10000.0};
        rows[1] = {-6.0, kNaN, -6.0};
        rows[2] = {0.0, 0.0, 0.0};
        rows[5] = {1.0, 1.0, 1.0};
        impedance_on_fra_result(device_run, rows, 0, 1);
    }
    expect_reply("the device's result with a point of too little signal: a warning, for page 5", "device",
                 "The device's sweep is in (run " + std::to_string(device_run) + "); 1 points had too little signal.",
                 "warning", 5);
    expect_reply("the device's result leaves the open's row alone", "open", "The open sweep failed: no signal", "error",
                 3);

    // the Calibration panel's line: a setting whose correction cannot be computed (a thru that reads 0 at 1 kHz)
    send_from(3, R"({"type":"impedance","action":"measure","role":"thru"})");
    const int thru_run = g_run_no;
    {
        const GwOrigin other(7);
        std::vector<RVec> rows(10, RVec{kNaN, kNaN, kNaN});
        rows[0] = {100.0, 1000.0, 10000.0};
        rows[1] = {-INFINITY, -INFINITY, -INFINITY};
        rows[2] = {0.0, 0.0, 0.0};
        rows[5] = {1.0, 1.0, 1.0};
        impedance_on_fra_result(thru_run, rows, 0, 1);
    }
    expect_reply("the thru's result, for page 3 that started it", "thru",
                 "The thru is in (run " + std::to_string(thru_run) + ").", "ok", 3);
    send_from(5, R"({"type":"impedance","action":"settings","interp":"linear"})");
    expect_reply("a setting from page 5 whose correction fails: the Calibration panel's line, in the page's words "
                 "(IMP-28)", "calibration", "The correction could not be computed: the thru's ratio is 0; measure the thru again", "error", 5);
    expect_reply("the thru's row kept", "thru", "The thru is in (run " + std::to_string(thru_run) + ").", "ok", 3);
    send_from(5, R"({"type":"impedance","action":"clear","role":"thru"})");
    expect_reply("the thru cleared from page 5: its row", "thru", "The thru reading was cleared.", "ok", 5);

    // the calibration sets
    send_from(3, R"({"type":"impedance","action":"set_delete","name":"no such set"})");
    expect_reply("a set that is not there deleted, from page 3: named, no path (IMP-28)", "sets",
                 "The set was not deleted: there is no saved set no such set", "error", 3);
    send_from(5, R"({"type":"impedance","action":"set_save","name":"../bad","comment":""})");
    expect_reply("a set saved with a name not allowed, from page 5", "sets",
                 "The set was not saved: a name of letters, digits, spaces, dots, dashes and underscores, up to 60 "
                 "characters",
                 "error", 5);
    expect_reply("the sets' reply leaves the Calibration panel's alone", "calibration",
                 "The correction could not be computed: the thru's ratio is 0; measure the thru again", "error", 5);

    // the spot: no engine, so the tone does not start
    send_from(3, R"({"type":"impedance","action":"spot_start"})");
    expect_reply("the spot started from page 3, refused", "spot", "*", "error", 3);
    check_int("the refusal names the tone (1 = yes)",
              state_path("impedance.spot.message").rfind("The tone did not start: ", 0) == 0, 1);
    send_from(5, R"({"type":"impedance","action":"spot_stop"})");
    expect_reply("the spot stopped from page 5", "spot", "Spot measurement stopped.", "ok", 5);
    expect_reply("the spot's reply leaves the Sweep panel's alone", "device",
                 "The device's sweep is in (run " + std::to_string(device_run) + "); 1 points had too little signal.",
                 "warning", 5);

    // Cancel is in the Sweep panel
    send_from(3, R"({"type":"impedance","action":"cancel"})");
    expect_reply("Cancel from page 3: the engine's reply in the Sweep panel", "device", "ok", "ok", 3);
    send_from(3, R"({"type":"impedance","action":"clear","role":"device"})");
    expect_reply("the device's sweep cleared from page 3", "device", "The device's sweep was cleared.", "ok", 3);

    gw_set_command_hook(nullptr);
    impedance_set_hooks(ImpedanceHooks{fra_phase, gen_fra_warning});  // as gw_init wired them (wiring.cpp)
}

static bool load(const char* name, std::string* text, yyjson_doc** doc) {
    std::string path = std::string(GATEWAY_SOURCE_DIR) + "/checks/data/" + name;
    std::ifstream in(path, std::ios::binary);
    if (!in) {
        std::printf("FAIL cannot read %s (reference data: restore it from the repository; gateway/README.md, Checks)\n", name);
        return false;
    }
    std::ostringstream ss;
    ss << in.rdbuf();
    *text = ss.str();
    *doc = yyjson_read(text->data(), text->size(), YYJSON_READ_ALLOW_INF_AND_NAN);
    if (*doc == nullptr) std::printf("FAIL %s is not JSON\n", name);
    return *doc != nullptr;
}

// The number at a dotted path of the state message, NaN when it is missing or not a number.
static double state_number(const std::string& path) {
    std::string state = gw_state_message();
    yyjson_doc* sd = yyjson_read(state.data(), state.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
    yyjson_val* v = sd ? yyjson_doc_get_root(sd) : nullptr;
    for (size_t start = 0; v != nullptr;) {
        const size_t dot = path.find('.', start);
        const std::string key = path.substr(start, dot == std::string::npos ? std::string::npos : dot - start);
        v = yyjson_is_obj(v) ? yyjson_obj_getn(v, key.data(), key.size()) : nullptr;
        if (dot == std::string::npos) break;
        start = dot + 1;
    }
    const double out = v != nullptr && yyjson_is_num(v) ? yyjson_get_num(v) : std::nan("");
    if (sd) yyjson_doc_free(sd);
    return out;
}

static void check_number(const std::string& name, double v, double r, double tol) {
    const double err = std::fabs(v - r);
    report(err <= tol, name, num(v), num(r), std::isnan(err) ? INFINITY : err, tol);
}

static void custom_type() {
    std::printf("--- 5. U2's type Custom\n");
    check_int("custom is an input type (1 = yes)", imp_is_input_type("custom") ? 1 : 0, 1);
    check_number("Custom with 12 kOhm entered stands in with it (Ohm)", imp_input_ohm("custom", 12e3), 12e3, 0);
    check_number("Custom with nothing entered: the line input's (Ohm)", imp_input_ohm("custom"), 60e3, 0);
    check_number("Line ignores a custom resistance (Ohm)", imp_input_ohm("line", 12e3), 60e3, 0);
    // the correction with every step skipped, where U2's input enters only as the stand-in: Custom at 1 MOhm is the
    // Instrument type exactly, and Custom at 12 kOhm in the series mode is Z_raw in parallel with -12 kOhm, so
    // that 1/Z = 1/Z_raw - 1/12 kOhm
    const RVec f = {100.0, 1000.0, 10000.0};
    const CVec h = {cx(0.5), Cx{0.3, 0.1}, Cx{0.1, -0.05}};
    const ImpStep* none[IMP_STEPS] = {nullptr, nullptr, nullptr, nullptr};
    const ImpElement r100{100.0, "none", 0.0, 0.0};
    for (bool series : {true, false}) {
        const std::string mode = series ? "series" : "shunt";
        const ImpResult a = imp_correct(series, f, h, none, r100, r100, "instrument", false);
        const ImpResult b = imp_correct(series, f, h, none, r100, r100, "custom", false, 1e6);
        check_cvec("Custom 1 MOhm against Instrument, every step skipped, " + mode + ": Z", b.z, a.z, 0.0);
    }
    const ImpResult s12 = imp_correct(true, f, h, none, r100, r100, "custom", false, 12e3);
    CVec want(f.size());
    for (size_t i = 0; i < f.size(); ++i) {
        const Cx zr = cx(100.0) * h[i] / (cx(1.0) - h[i]);
        want[i] = cx(1.0) / (cx(1.0) / zr - cx(1.0 / 12e3));
    }
    check_cvec("Custom 12 kOhm, series, every step skipped: 1/Z = 1/Z_raw - 1/12 kOhm", s12.z, want, 1e-9);
    // the settings through the page's messages
    auto send = [](const std::string& body) {
        Msg m;
        if (msg_parse(body.data(), body.size(), &m)) {
            m.page = 1;
            gw_handle("impedance", &m);
            msg_free(&m);
        }
    };
    send(R"({"type":"impedance","action":"settings","input_type":"instrument"})");
    const double before = state_number("impedance.cfg.input_ohm");
    send(R"({"type":"impedance","action":"settings","input_type":"custom"})");
    check_text("Custom chosen: the type", state_path("impedance.cfg.input_type"), "custom");
    if (std::isnan(before))
        check_number("Custom first chosen after Instrument starts at 1 MOhm (Ohm)",
                     state_number("impedance.cfg.input_ohm"), 1e6, 0);
    send(R"({"type":"impedance","action":"settings","input_ohm":12000})");
    check_number("12 kOhm entered (Ohm)", state_number("impedance.cfg.input_ohm"), 12e3, 0);
    send(R"({"type":"impedance","action":"settings","input_ohm":-5})");
    check_number("-5 Ohm refused: 12 kOhm kept (Ohm)", state_number("impedance.cfg.input_ohm"), 12e3, 0);
    send(R"({"type":"impedance","action":"settings","input_ohm":0})");
    check_number("0 Ohm refused: 12 kOhm kept (Ohm)", state_number("impedance.cfg.input_ohm"), 12e3, 0);
    send(R"({"type":"impedance","action":"settings","input_type":"mic"})");
    send(R"({"type":"impedance","action":"settings","input_type":"custom"})");
    check_number("Custom chosen again after Mic keeps the 12 kOhm entered (Ohm)",
                 state_number("impedance.cfg.input_ohm"), 12e3, 0);
    send(R"({"type":"impedance","action":"settings","input_type":"line"})");
}

// A lock-in snapshot of the spot's demodulators (7 and 8 of the lock-in) at capture index `index`, settled or not.
static void spot_snapshot(int64_t index, bool settled) {
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* snap = yyjson_mut_obj(d);
    yyjson_mut_val* ds = yyjson_mut_arr(d);
    for (int j = 0; j < 8; ++j) {
        yyjson_mut_val* o = yyjson_mut_obj(d);
        jset_bool(d, o, "enabled", j >= 6);
        jset_bool(d, o, "settled", settled);
        jset_num(d, o, "ref_hz", 1000.0);
        jset_num(d, o, "x", 0.5);
        jset_num(d, o, "y", 0.0);
        jset_num(d, o, "mean_x", 0.5);
        jset_num(d, o, "mean_y", 0.0);
        jset_num(d, o, "std_x", 0.0);
        jset_num(d, o, "std_y", 0.0);
        jset_int(d, o, "index", index);
        yyjson_mut_arr_append(ds, o);
    }
    jset_val(d, snap, "demods", ds);
    impedance_on_lockin(snap);
    yyjson_mut_doc_free(d);
}

// The spot's readings before it settled are left out of the history's spot CSV (impedance_plan.md, Section 9.4): with
// the spot mode on (stood in), snapshots unsettled at 1000 and 2000 and settled from 3000 mark the run's span before
// 3000; a second run that stops at 6000 before it settles marks its whole span after the first run's newest index.
static void spot_settling() {
    std::printf("--- 6. Spot readings before the lock-in settled\n");
    auto send = [](const std::string& body) {
        Msg m;
        if (msg_parse(body.data(), body.size(), &m)) {
            m.page = 1;
            gw_handle("impedance", &m);
            msg_free(&m);
        }
    };
    impedance_set_spot_on(true);  // a run begins, without the tone and the lock-in
    spot_snapshot(1000, false);
    spot_snapshot(2000, false);
    spot_snapshot(3000, true);
    spot_snapshot(4000, true);
    check_int("first run: a frame at 1500, before it settled, left out (0 = left out)",
              impedance_spot_frame_kept(1500) ? 1 : 0, 0);
    check_int("first run: a frame at 3000, its first settled reading, kept (1 = kept)", impedance_spot_frame_kept(3000) ? 1 : 0, 1);
    check_int("first run: a frame at 3500 kept (1 = kept)", impedance_spot_frame_kept(3500) ? 1 : 0, 1);
    send(R"({"type":"impedance","action":"spot_stop"})");
    impedance_set_spot_on(true);  // the second run, stopped before it settles
    spot_snapshot(5000, false);
    spot_snapshot(6000, false);
    send(R"({"type":"impedance","action":"spot_stop"})");
    check_int("second run, stopped unsettled: a frame at 4500, after the first run, left out (0 = left out)",
              impedance_spot_frame_kept(4500) ? 1 : 0, 0);
    check_int("second run: a frame at 6000, its last reading, left out (0 = left out)",
              impedance_spot_frame_kept(6000) ? 1 : 0, 0);
    check_int("the first run's settled frame at 4000 still kept (1 = kept)", impedance_spot_frame_kept(4000) ? 1 : 0, 1);
    // x on the Spot reading (impedance_plan.md, Section 9.5): code 65 starts the statistics of the spot's two
    // demodulators again (iargs[1] the mask of 7 and 8, bits 6 and 7), and sends nothing without the spot
    gw_set_command_hook(command_hook);
    impedance_set_spot_on(true);
    g_sent.clear();
    send(R"({"type":"impedance","action":"spot_clear"})");
    check_int("spot_clear with the spot on: one command", static_cast<int64_t>(g_sent.size()), 1);
    if (!g_sent.empty()) {
        check_int("  code 65, the lock-in's statistics", g_sent.back().code, CMD_LOCKIN_STATS);
        check_int("  iargs[0] 1: started again", g_sent.back().iargs.size() > 0 ? g_sent.back().iargs[0] : -1, 1);
        check_int("  iargs[1]: demodulators 7 and 8 only (mask)", g_sent.back().iargs.size() > 1 ? g_sent.back().iargs[1] : -1,
                  (1 << 6) | (1 << 7));
    }
    impedance_set_spot_on(false);
    g_sent.clear();
    send(R"({"type":"impedance","action":"spot_clear"})");
    check_int("spot_clear without the spot: no command", static_cast<int64_t>(g_sent.size()), 0);
    gw_set_command_hook(nullptr);
}

// The device's sweep drawn as it measures (impedance_plan.md, Section 9.6): a partial result of the device's run goes
// out marked partial with its points so far and leaves the stored sweep as it was; a partial result of another run
// goes nowhere; the complete result replaces the stored sweep, without the mark.
static void live_sweep() {
    std::printf("--- 7. The device's sweep drawn as it measures\n");
    impedance_set_hooks(ImpedanceHooks{phase_stand_in, nullptr});
    gw_set_command_hook(command_hook);
    g_phase_now = "idle";
    auto send = [](const std::string& body) {
        Msg m;
        if (msg_parse(body.data(), body.size(), &m)) {
            m.page = 1;
            gw_handle("impedance", &m);
            msg_free(&m);
        }
    };
    // a run left pending by the parts before ends first, as a cancelled one
    impedance_on_fra_status("{\"type\":\"fra_status\",\"run\":" + std::to_string(g_run_no) +
                            ",\"phase\":\"cancelled\",\"message\":\"\"}");
    send(R"({"type":"impedance","action":"settings","u1":0,"u2":1})");
    const double nan = std::numeric_limits<double>::quiet_NaN();
    const std::vector<std::vector<double>> first = {{50.0, 500.0, 5000.0}, {-6.0206, -6.0206, -6.0206},
                                                    {0.0, 0.0, 0.0}, {nan, nan, nan}, {nan, nan, nan}, {1.0, 1.0, 1.0}};
    send(R"({"type":"impedance","action":"measure","role":"device"})");  // a first complete sweep, stored
    impedance_on_fra_result(g_run_no, first, 0, 1);
    send(R"({"type":"impedance","action":"measure","role":"device"})");  // the run whose points come as it measures
    const int64_t run = g_run_no;
    const std::string stored = impedance_result_text(), before = impedance_partial_text();
    check_int("a first sweep stored before the run (1 = yes)", stored.empty() ? 0 : 1, 1);
    // a number field of a message, NaN when it is not there (impedance_plan.md, Section 9.8: the dwells)
    auto field = [](const std::string& text, const char* key) {
        yyjson_doc* doc = yyjson_read(text.data(), text.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
        yyjson_val* v = doc ? yyjson_obj_get(yyjson_doc_get_root(doc), key) : nullptr;
        const double x = v && yyjson_is_num(v) ? yyjson_get_num(v) : std::numeric_limits<double>::quiet_NaN();
        if (doc) yyjson_doc_free(doc);
        return x;
    };
    check_int("a sweep whose dwell is not known: no dwell_ms or dwell_max_ms (1 = none)",
              stored.find("\"dwell_ms\"") == std::string::npos && stored.find("\"dwell_max_ms\"") == std::string::npos
                  ? 1 : 0, 1);
    // the number of frequencies in a message, -1 when it is not JSON or has none
    auto f_count = [](const std::string& text) {
        yyjson_doc* doc = yyjson_read(text.data(), text.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
        yyjson_val* f = doc ? yyjson_obj_get(yyjson_doc_get_root(doc), "f") : nullptr;
        const int64_t n = f && yyjson_is_arr(f) ? static_cast<int64_t>(yyjson_arr_size(f)) : -1;
        if (doc) yyjson_doc_free(doc);
        return n;
    };
    // rows as the FRA sends them: frequency, H1 in dB and degrees, rows 3 and 4 unused here, the coherence
    const std::vector<std::vector<double>> two = {{100.0, 1000.0}, {-6.0206, -6.0206}, {0.0, 0.0}, {nan, nan},
                                                  {nan, nan}, {1.0, 1.0}};
    impedance_on_fra_partial(run + 99, two, 0, 1);
    check_text("a partial result of another run: nothing sent", impedance_partial_text(), before);
    impedance_on_fra_partial(run, two, 0, 1, 240.0, 800.0);
    const std::string part = impedance_partial_text();
    check_number("  the run's shortest point's dwell (dwell_ms, ms)", field(part, "dwell_ms"), 240.0, 0.0);
    check_number("  and its longest (dwell_max_ms, ms)", field(part, "dwell_max_ms"), 800.0, 0.0);
    check_int("the device run's partial result: sent marked partial (1 = yes)",
              part.find("\"partial\":true") != std::string::npos ? 1 : 0, 1);
    check_int("  with its run (1 = yes)", part.find("\"run\":" + std::to_string(run) + ",") != std::string::npos ? 1 : 0, 1);
    check_int("  and its two points so far (frequencies)", f_count(part), 2);
    check_text("the stored sweep unchanged by the partial result", impedance_result_text(), stored);
    const std::vector<std::vector<double>> three = {{100.0, 1000.0, 10000.0}, {-6.0206, -6.0206, -6.0206},
                                                    {0.0, 0.0, 0.0}, {nan, nan, nan}, {nan, nan, nan}, {1.0, 1.0, 1.0}};
    impedance_on_fra_result(run, three, 0, 1, 240.0, 800.0);
    const std::string done = impedance_result_text();
    check_int("the complete result: stored, its three points (frequencies)", f_count(done), 3);
    check_number("  the stored sweep's shortest point's dwell (dwell_ms, ms)", field(done, "dwell_ms"), 240.0, 0.0);
    check_number("  and its longest (dwell_max_ms, ms)", field(done, "dwell_max_ms"), 800.0, 0.0);
    check_int("  without the partial mark (1 = none)", done.find("\"partial\"") == std::string::npos ? 1 : 0, 1);
    gw_set_command_hook(nullptr);
}

// ---- 8. The automatic level ------------------------------------------------------------------------------------------
// framework_plan.md, Section 143.7; interfaces.md, Section 13.11. The page's settings carry "auto_level", whose hold
// defaults to the difference U1 - U2 here (the current); on, a Measure sends code 22 right before code 70, which
// starts at the start level; settings out of range while on are not taken; off, code 70 alone at the page's level; an
// engine without code 22 is named in the step's row.
static bool g_no_auto = false;
static void auto_hook(uint32_t code, uint32_t target, const std::vector<double>& args,
                      const std::vector<int64_t>& iargs, const char* text, CmdResult* out) {
    command_hook(code, target, args, iargs, text, out);
    if (code == CMD_FRA_AUTO_LEVEL && g_no_auto) {
        out->result_code = 5;  // the engine's answer to a code it does not know
        std::snprintf(out->reply, sizeof(out->reply), "unknown command");
    }
}

static void auto_level() {
    std::printf("--- 8. The automatic level\n");
    impedance_set_hooks(ImpedanceHooks{phase_stand_in, nullptr});
    gw_set_command_hook(auto_hook);
    g_phase_now = "idle";
    auto send = [](const std::string& body) {
        Msg m;
        if (msg_parse(body.data(), body.size(), &m)) {
            m.page = 1;
            gw_handle("impedance", &m);
            msg_free(&m);
        }
    };
    auto end_run = [] {
        impedance_on_fra_status("{\"type\":\"fra_status\",\"run\":" + std::to_string(g_run_no) +
                                ",\"phase\":\"cancelled\",\"message\":\"\"}");
    };
    end_run();
    check_text("the default hold: the difference U1 - U2", state_path("impedance.cfg.auto_level.hold"), "difference");
    send(R"({"type":"impedance","action":"settings","dbfs":-12,"auto_level":{"on":true}})");
    size_t first = g_sent.size();
    send(R"({"type":"impedance","action":"measure","role":"thru"})");
    check_int("auto level on, Measure: engine commands sent", static_cast<int64_t>(g_sent.size() - first), 2);
    if (g_sent.size() - first == 2) {
        const SentCommand &a = g_sent[first], &s = g_sent[first + 1];
        check_int("  code 22 first", a.code, CMD_FRA_AUTO_LEVEL);
        check_rvec("  its args: target, band, ceiling, other ceiling, start (the user's defaults)", a.args,
                   {-1.0, 2.0, -0.5, -0.5, -15.5}, 0.0);
        check_int("  its iargs[0]: on", a.iargs.size() > 0 ? a.iargs[0] : -1, 1);
        check_int("  its iargs[1]: the hold (2, the difference)", a.iargs.size() > 1 ? a.iargs[1] : -1, 2);
        check_int("  its iargs[2]: the tries", a.iargs.size() > 2 ? a.iargs[2] : -1, 4);
        check_int("  then code 70", s.code, CMD_FRA_START);
        check_number("  code 70's level, the start level (dBFS)", s.args[2], -15.5, 0.0);
    }
    end_run();
    send(R"({"type":"impedance","action":"settings","auto_level":{"on":true,"hold":"response","band_db":0}})");
    check_text("settings out of range while on: not taken (the hold kept)", state_path("impedance.cfg.auto_level.hold"),
               "difference");
    send(R"({"type":"impedance","action":"settings","auto_level":{"on":true,"hold":"reference","start_dbfs":-30,)"
         R"("tries":0}})");
    check_text("settings in range: taken (the hold)", state_path("impedance.cfg.auto_level.hold"), "reference");
    first = g_sent.size();
    send(R"({"type":"impedance","action":"measure","role":"open"})");
    if (g_sent.size() - first == 2) {
        check_int("  code 22's hold (1, the reference)", g_sent[first].iargs[1], 1);
        check_int("  and tries (0, no count)", g_sent[first].iargs[2], 0);
        check_number("  code 70's level (dBFS)", g_sent[first + 1].args[2], -30.0, 0.0);
    } else {
        check_int("settings in range, Measure: engine commands sent", static_cast<int64_t>(g_sent.size() - first), 2);
    }
    end_run();
    g_no_auto = true;
    first = g_sent.size();
    send(R"({"type":"impedance","action":"measure","role":"short"})");
    g_no_auto = false;
    check_int("an engine without code 22: code 22 alone", static_cast<int64_t>(g_sent.size() - first), 1);
    check_text("  named in the step's row", state_field("messages.short"), "This engine has no auto level.");
    check_text("  as an error", state_field("levels.short"), "error");
    send(R"({"type":"impedance","action":"settings","auto_level":{"on":false}})");
    first = g_sent.size();
    send(R"({"type":"impedance","action":"measure","role":"load"})");
    check_int("auto level off, Measure: code 70 alone", static_cast<int64_t>(g_sent.size() - first), 1);
    if (g_sent.size() - first == 1) check_number("  at the page's level (dBFS)", g_sent[first].args[2], -12.0, 0.0);
    end_run();
    send(R"({"type":"impedance","action":"settings","auto_level":{"on":false,"hold":"difference"}})");

    // The device's sweep made with the automatic level: its result carries each point's drive (row 11 of the stepped
    // table) as drive_dbfs for the page's readouts, the partial results too; a sweep whose row 12 has no mark (made
    // without it) carries none (framework_plan.md, Section 143.8).
    const double nan = std::numeric_limits<double>::quiet_NaN();
    const std::vector<double> nans(3, nan);
    std::vector<std::vector<double>> rows = {{100.0, 1000.0, 10000.0}, {-6.0206, -6.0206, -6.0206}, {0.0, 0.0, 0.0},
                                             nans, nans, {1.0, 1.0, 1.0}, nans, nans, nans, nans, nans,
                                             {-12.5, -3.0, -20.0}, {0.0, 1.0, 4.0}};
    auto drive_in = [](const std::string& text) {
        yyjson_doc* d = yyjson_read(text.data(), text.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
        yyjson_val* a = d ? get(yyjson_doc_get_root(d), "drive_dbfs") : nullptr;
        RVec v = a ? rvec(a) : RVec();
        const bool there = a != nullptr;
        if (d) yyjson_doc_free(d);
        return std::make_pair(there, v);
    };
    send(R"({"type":"impedance","action":"measure","role":"device"})");
    impedance_on_fra_partial(g_run_no, rows, 0, 1, 240.0, 240.0);
    const auto partial = drive_in(impedance_partial_text());
    check_int("the device's sweep under the automatic level: its partial result carries drive_dbfs (1 = yes)",
              partial.first ? 1 : 0, 1);
    impedance_on_fra_result(g_run_no, rows, 0, 1, 240.0, 240.0);
    const auto whole = drive_in(impedance_result_text());
    check_rvec("  and its result, the drive of each point (dBFS)", whole.second, {-12.5, -3.0, -20.0}, 0.0);
    rows[12] = nans;  // a sweep made without the automatic level: its row 11 is its one level, no drive given
    rows[11] = {-20.0, -20.0, -20.0};
    send(R"({"type":"impedance","action":"measure","role":"device"})");
    impedance_on_fra_result(g_run_no, rows, 0, 1, 240.0, 240.0);
    check_int("a sweep made without it: no drive_dbfs (1 = none)", drive_in(impedance_result_text()).first ? 0 : 1, 1);
    gw_set_command_hook(nullptr);
}

// ---- 9. a ZMA file imported as the device's result (framework_plan.md, Section 169) --------------------------------

// A field of a JSON text by a dotted path, as text ("(none)" when missing, "null" for null, numbers as %.9g).
static std::string json_path(const std::string& text, const std::string& path) {
    yyjson_doc* d = yyjson_read(text.data(), text.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
    yyjson_val* v = d ? yyjson_doc_get_root(d) : nullptr;
    for (size_t start = 0; v != nullptr;) {
        const size_t dot = path.find('.', start);
        const std::string key = path.substr(start, dot == std::string::npos ? std::string::npos : dot - start);
        v = yyjson_is_obj(v) ? yyjson_obj_getn(v, key.data(), key.size()) : nullptr;
        if (dot == std::string::npos) break;
        start = dot + 1;
    }
    std::string out = v == nullptr        ? "(none)"
                      : yyjson_is_null(v) ? "null"
                      : yyjson_is_str(v)  ? yyjson_get_str(v)
                      : yyjson_is_num(v)  ? num(yyjson_get_num(v))
                                          : "?";
    if (d) yyjson_doc_free(d);
    return out;
}

static void zma_import() {
    std::printf("--- 9. A ZMA file imported as the device's result\n");
    // the reader: comments, a header and an empty line skipped; spaces, tabs, commas and semicolons; CRLF; sorted, a
    // repeated frequency kept once (its first line); |Z| and phase into Z
    RVec f;
    CVec z;
    std::string why;
    const std::string text = "* written by a loudspeaker program\r\nFreq(Hz)\tMag(ohm)\tPhase(deg)\r\n\r\n"
                             "1000\t10\t90\r\n100 8 0\r\n10000,12,-90\r\n1000;99;0\r\n# the end\r\n";
    const bool read = imp_zma_parse(text, &f, &z, &why);
    check_int("a ZMA file with a comment, a header and four lines is read (1 = yes)", read ? 1 : 0, 1);
    check_rvec("  its frequencies, sorted, 1 kHz once (Hz)", f, {100.0, 1000.0, 10000.0}, 0.0);
    check_cvec("  its Z from |Z| and phase, 1 kHz from its first line (ohm)", z,
               {cx(8.0), Cx{0.0, 10.0}, Cx{0.0, -12.0}}, 1e-12);
    // our own export read back gives the same export
    const RVec f0 = {20.0, 85.5, 1234.5678, 19999.0};
    const CVec z0 = {Cx{6.1, 0.4}, Cx{30.2, -11.7}, Cx{7.05, 2.25}, Cx{9.5, 14.0}};
    const std::string ours = imp_zma_text(f0, z0);
    RVec f1;
    CVec z1;
    const bool back = imp_zma_parse(ours, &f1, &z1, &why);
    check_int("this program's own ZMA export is read (1 = yes)", back ? 1 : 0, 1);
    check_text("  and written again, the same text", back ? imp_zma_text(f1, z1) : std::string(), ours);
    check_cvec("  its Z within the export's digits (|Z| 9, phase 6)", z1, z0, 1e-6);
    check_int("a UTF-8 byte-order mark before the first line is left out (1 = read)",
              imp_zma_parse("\xEF\xBB\xBF" "100 8 0\n200 9 5\n", &f1, &z1, &why) && f1.size() == 2 ? 1 : 0, 1);
    struct Refused {
        const char* text;
        const char* why;
    };
    const Refused refused[] = {
        {"100 8\n200 9 5\n", "line 1 starts with a number but does not hold three: frequency, |Z| and phase"},
        {"100 8 0\n0 9 5\n", "line 2 has a frequency that is not above 0 Hz"},
        {"100 -8 0\n200 9 5\n", "line 1 has a negative |Z|"},
        {"100 8 0\n200 nan 5\n", "line 2 holds a value that is not a finite number"},
        {"100,5 8,25 10,0\n200,5 9,0 5,0\n", "line 1 writes a decimal comma: the reader takes a decimal point"},
        {"100;8,25;10\n200;9;5\n", "line 1 writes a decimal comma: the reader takes a decimal point"},
        {"100 8 0\n", "the file holds fewer than two points of frequency, |Z| and phase"},
        {"", "the file holds fewer than two points of frequency, |Z| and phase"},
    };
    for (const Refused& r : refused) {
        why.clear();
        const bool ok = imp_zma_parse(r.text, &f1, &z1, &why);
        check_text("refused, with its reason: " + clip(r.text, 30), ok ? std::string("(read)") : why, r.why);
    }

    // the service: the file stands as the device's result, its files and T/S capture follow, Clear and a sweep end it
    impedance_set_hooks(ImpedanceHooks{phase_stand_in, nullptr});
    gw_set_command_hook(command_hook);
    g_phase_now = "idle";
    auto send = [](const std::string& kind, const std::string& body) {
        Msg m;
        if (msg_parse(body.data(), body.size(), &m)) {
            m.page = 1;
            gw_handle(kind.c_str(), &m);
            msg_free(&m);
        }
    };
    const std::string file = R"({"type":"impedance","action":"device_import","name":"C:\\drivers\\cone.zma",)"
                             R"("text":"Freq Mag Phase\r\n100 8 0\r\n1000 10 90\r\n10000 12 -90\r\n"})";
    send("impedance", file);
    const std::string res = impedance_result_text();
    check_text("imported: the result names the file, without its folder", json_path(res, "imported.name"), "cone.zma");
    check_text("  its points", json_path(res, "imported.points"), "3");
    check_text("  run 0", json_path(res, "run"), "0");
    check_text("  measured_at, the time it was imported", json_path(res, "measured_at"), num(g_t0));
    check_text("  the device's reply", state_field("messages.device"),
               "Imported cone.zma: 3 points, 100 to 10000 Hz, shown as the device's result until its next sweep.");
    check_text("  the state's device: the file's name", state_field("device.imported"), "cone.zma");
    check_text("  the state's device: run 0", state_field("device.run"), "0");
    check_int("  a result for the Files page (1 = yes)", impedance_has_result() ? 1 : 0, 1);
    std::string csv;
    check_int("  the CSV is written (1 = yes)", impedance_csv(&csv) ? 1 : 0, 1);
    check_text("  its first line names the file", csv.substr(0, csv.find('\r')),
               "# impedance imported from cone.zma (a ZMA file: |Z| and phase; no calibration applied, no coherence or "
               "measured ratio)");
    std::string zma;
    check_int("  the ZMA is written (1 = yes)", impedance_zma(&zma) ? 1 : 0, 1);
    check_text("  as the file's points", zma, "100 8 0\r\n1000 10 90\r\n10000 12 -90\r\n");
    yyjson_mut_doc* td = yyjson_mut_doc_new(nullptr);
    check_int("  the Files page's trace (1 = given)", impedance_trace(td) != nullptr ? 1 : 0, 1);
    yyjson_mut_doc_free(td);
    send("impedance_ts", R"({"type":"impedance_ts","action":"capture_free"})");
    check_text("  captured as the free-air sweep for T/S: run 0", json_path(impedance_ts_text(), "free.run"), "0");
    check_text("  with its 3 points", json_path(impedance_ts_text(), "free.points"), "3");
    check_text("  naming the file", json_path(impedance_ts_text(), "free.imported"), "cone.zma");
    send("impedance_ts", R"({"type":"impedance_ts","action":"clear_all"})");
    // a file that is not read is refused in the device's panel, and the file in force stays
    send("impedance", R"({"type":"impedance","action":"device_import","name":"bad.zma","text":"100 8\n"})");
    check_text("a file that is not read: refused with its reason", state_field("messages.device"),
               "The file was not imported: line 1 starts with a number but does not hold three: frequency, |Z| and "
               "phase");
    check_text("  as an error", state_field("levels.device"), "error");
    check_text("  the file before stays", json_path(impedance_result_text(), "imported.name"), "cone.zma");
    // Clear of the device clears the file
    send("impedance", R"({"type":"impedance","action":"clear","role":"device"})");
    check_text("Clear: the device's reply", state_field("messages.device"), "The imported file was cleared.");
    check_text("  no result", json_path(impedance_result_text(), "f"), "(none)");
    check_text("  no device in the state", state_field("device"), "null");
    // refused while the device is being swept; the sweep's result replaces the file
    send("impedance", file);
    send("impedance", R"({"type":"impedance","action":"measure","role":"device"})");
    send("impedance", file);
    check_text("while the device is swept: refused", state_field("messages.device"),
               "The file was not imported: the device is being swept; wait for its sweep or cancel it");
    const double nan = std::numeric_limits<double>::quiet_NaN();
    const std::vector<double> nans(3, nan);
    const std::vector<std::vector<double>> rows = {{100.0, 1000.0, 10000.0}, {-6.0206, -6.0206, -6.0206},
                                                   {0.0, 0.0, 0.0}, nans, nans, {1.0, 1.0, 1.0}};
    impedance_on_fra_result(g_run_no, rows, 0, 1, 240.0, 240.0);
    check_text("the device's sweep replaces the file: the result names none", json_path(impedance_result_text(),
               "imported"), "(none)");
    check_text("  its run", json_path(impedance_result_text(), "run"), std::to_string(g_run_no));
    check_text("  nor the state's device", state_field("device.imported"), "(none)");
    gw_set_command_hook(nullptr);
}

int main() {
    std::string t1, t2;
    yyjson_doc *d1 = nullptr, *d2 = nullptr;
    if (!load("impedance_formulas.json", &t1, &d1) || !load("impedance_service.json", &t2, &d2)) return 1;
    formulas(yyjson_doc_get_root(d1));
    gw_init(30.0);
    gw_lock();
    service(yyjson_doc_get_root(d2));
    run_in_progress();
    panel_tags();
    custom_type();
    spot_settling();
    live_sweep();
    auto_level();
    zma_import();
    gw_unlock();
    yyjson_doc_free(d1);
    yyjson_doc_free(d2);
    std::printf("\n%d of %d checks failed\n", g_failed, g_count);
    return g_failed ? 1 : 0;
}
