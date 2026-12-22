// Checks of the input filter's port (input_filter.cpp, filter_design.cpp) against the Python code, from the reference
// values notes/framework/scripts_archive/gateway_port/reference_tools/filter_reference.py wrote into gateway/checks/data/filter_*.json:
//   1. SciPy's designs: butter and bessel (norm "mag") to zeros, poles, gain and sections, besselap, the analog Bessel;
//   2. sosfilt with sosfilt_zi, lfilter, lfilter_zi, freqz, sosfreqz, brentq, numpy.roots and the array helpers;
//   3. input_filter.py's designs at 44.1, 48, 96 and 192 kHz (every family, orders 1 to 8, both sides, the Gaussian
//      FIR, the parallel group, the refusals): settings, problems, summary, sections, width, rows, largest pole,
//      settling frames, response, filter_signal;
//   4. input_filter.analysis (the Filters page's plots);
//   5. the gateway's filter messages through a stand-in for the engine (gw_set_command_hook): the commands, the state's
//      field "filter", the filter_view messages, the request line, the reload for the calibration's equalisers.
// Each line: ok or FAIL, the name, the value, the reference, the error and the tolerance; at the end the count failed.
#include <algorithm>
#include <chrono>
#include <cmath>
#include <complex>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

#include "filter_design.h"
#include "gw.h"
#include "input_filter.h"
#include "meters.h"
#include "modules.h"

#ifndef GATEWAY_SOURCE_DIR
#define GATEWAY_SOURCE_DIR "."
#endif

static int g_failed = 0, g_checks = 0;

static void check(const std::string& name, double value, double ref, double tol) {
    const double err = std::fabs(value - ref);
    const bool ok = (err <= tol) || (std::isnan(value) && std::isnan(ref));
    ++g_checks;
    if (!ok) ++g_failed;
    std::printf("%s  %s: value %.10g, reference %.10g, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL",
                name.c_str(), value, ref, err, tol);
}

// A largest error against its tolerance (the reference is 0).
static void check_err(const std::string& name, double err, double tol) { check(name, err, 0.0, tol); }

static void check_text(const std::string& name, const std::string& value, const std::string& ref) {
    const bool ok = value == ref;
    ++g_checks;
    if (!ok) ++g_failed;
    std::printf("%s  %s: value \"%s\", reference \"%s\", error %d, tolerance 0\n", ok ? "ok  " : "FAIL", name.c_str(),
                value.c_str(), ref.c_str(), ok ? 0 : 1);
}

// ---- JSON helpers ---------------------------------------------------------------------------------------------------------

static yyjson_doc* load(const char* file) {
    const std::string path = std::string(GATEWAY_SOURCE_DIR) + "/checks/data/" + file;
    yyjson_read_err err;
    yyjson_doc* d = yyjson_read_file(path.c_str(), YYJSON_READ_ALLOW_INF_AND_NAN, nullptr, &err);
    if (d == nullptr) std::printf("FAIL  cannot read %s: %s\n", path.c_str(), err.msg);
    return d;
}

static yyjson_val* get(yyjson_val* o, const char* k) { return yyjson_obj_get(o, k); }
static double num(yyjson_val* o, const char* k) { return yyjson_get_num(get(o, k)); }
static std::string str(yyjson_val* v) { return v && yyjson_is_str(v) ? std::string(yyjson_get_str(v)) : ""; }

static std::vector<double> nums(yyjson_val* a) {
    std::vector<double> out;
    size_t i, mx;
    yyjson_val* v;
    yyjson_arr_foreach(a, i, mx, v) out.push_back(yyjson_get_num(v));
    return out;
}

static std::vector<cplx> cnums(yyjson_val* a) {
    std::vector<cplx> out;
    size_t i, mx;
    yyjson_val* v;
    yyjson_arr_foreach(a, i, mx, v) out.push_back(cplx(yyjson_get_num(yyjson_arr_get(v, 0)), yyjson_get_num(yyjson_arr_get(v, 1))));
    return out;
}

static std::vector<Biquad> biquads(yyjson_val* a) {
    std::vector<Biquad> out;
    size_t i, mx;
    yyjson_val* v;
    yyjson_arr_foreach(a, i, mx, v) {
        Biquad b;
        for (int k = 0; k < 6; ++k) b.c[k] = yyjson_get_num(yyjson_arr_get(v, static_cast<size_t>(k)));
        out.push_back(b);
    }
    return out;
}

static std::string strings(yyjson_val* a) {
    std::string s;
    size_t i, mx;
    yyjson_val* v;
    yyjson_arr_foreach(a, i, mx, v) s += (i ? " | " : "") + str(v);
    return s;
}

static std::string text_of(yyjson_val* v) {
    size_t len = 0;
    char* s = yyjson_val_write(v, 0, &len);
    std::string out = s ? std::string(s, len) : "";
    std::free(s);
    return out;
}

// Largest relative differences of sections: b part relative to the section's largest |b|, a part to max(1, |a|).
static double sos_err(const std::vector<Biquad>& a, const std::vector<Biquad>& b) {
    if (a.size() != b.size()) return HUGE_VAL;
    double e = 0.0;
    for (size_t s = 0; s < a.size(); ++s) {
        double bs = 0.0;
        for (int k = 0; k < 3; ++k) bs = std::max(bs, std::fabs(b[s].c[k]));
        for (int k = 0; k < 3; ++k) e = std::max(e, std::fabs(a[s].c[k] - b[s].c[k]) / std::max(bs, 1e-300));
        for (int k = 3; k < 6; ++k) e = std::max(e, std::fabs(a[s].c[k] - b[s].c[k]) / std::max(1.0, std::fabs(b[s].c[k])));
    }
    return e;
}

// Largest |a - b| / max(1, |b|) of two lists in order.
static double clist_err(const std::vector<cplx>& a, const std::vector<cplx>& b) {
    if (a.size() != b.size()) return HUGE_VAL;
    double e = 0.0;
    for (size_t i = 0; i < a.size(); ++i) e = std::max(e, std::abs(a[i] - b[i]) / std::max(1.0, std::abs(b[i])));
    return e;
}

// Largest |a - b| / max|b| (relative to the largest reference value).
static double vec_err(const std::vector<double>& a, const std::vector<double>& b) {
    if (a.size() != b.size()) return HUGE_VAL;
    double scale = 0.0, e = 0.0;
    for (double v : b) scale = std::max(scale, std::fabs(v));
    for (size_t i = 0; i < a.size(); ++i) e = std::max(e, std::fabs(a[i] - b[i]));
    return e / std::max(scale, 1e-300);
}

// A generic comparison of two JSON values (the C++ value against the Python one): structure (keys, types, lengths,
// texts, booleans, nulls) must agree; numbers within a tolerance. With sig6, numbers in arrays are values rounded to 6
// significant digits (input_filter.py, _sig): one unit of the sixth digit may flip, and near zero the tolerance is
// 1e-9 of the array's largest value; other numbers within rel * |ref| + 1e-12.
struct Cmp {
    bool sig6;
    double rel;
    int structural;
    std::string first;
    double worst;  // largest error / tolerance
    std::string worst_at;
};

static void cmp_val(Cmp* c, yyjson_val* a, yyjson_val* b, const std::string& path, double scale);

static double unit6(double v) {
    if (v == 0) return 0.0;
    return std::pow(10.0, std::floor(std::log10(std::fabs(v))) - 5);
}

static void mismatch(Cmp* c, const std::string& path) {
    if (c->structural++ == 0) c->first = path;
}

static void cmp_val(Cmp* c, yyjson_val* a, yyjson_val* b, const std::string& path, double scale) {
    if (a == nullptr || b == nullptr) {
        mismatch(c, path + " (missing)");
        return;
    }
    if (yyjson_is_num(b) || yyjson_is_num(a)) {
        if (!(yyjson_is_num(a) && yyjson_is_num(b))) {
            mismatch(c, path + " (number)");
            return;
        }
        const double x = yyjson_get_num(a), y = yyjson_get_num(b);
        double tol;
        if (c->sig6 && scale >= 0)
            tol = std::max(1.0001 * unit6(y), 1e-9 * scale);
        else
            tol = c->rel * std::fabs(y) + 1e-12;
        const double r = std::fabs(x - y) / std::max(tol, 1e-300);
        if (!(r <= 1.0)) {
            if (r > c->worst || std::isnan(r)) {
                c->worst = std::isnan(r) ? HUGE_VAL : r;
                c->worst_at = path + " (" + std::to_string(x) + " vs " + std::to_string(y) + ")";
            }
        } else if (r > c->worst) {
            c->worst = r;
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
            mismatch(c, path + " (length " + std::to_string(yyjson_arr_size(a)) + " vs " +
                            std::to_string(yyjson_arr_size(b)) + ")");
            return;
        }
        double sc = 0.0;
        size_t i, mx;
        yyjson_val* v;
        yyjson_arr_foreach(b, i, mx, v) if (yyjson_is_num(v)) sc = std::max(sc, std::fabs(yyjson_get_num(v)));
        yyjson_arr_foreach(b, i, mx, v) cmp_val(c, yyjson_arr_get(a, i), v, path + "[" + std::to_string(i) + "]", sc);
    } else if (yyjson_is_obj(b)) {
        if (yyjson_obj_size(a) != yyjson_obj_size(b)) mismatch(c, path + " (keys)");
        size_t i, mx;
        yyjson_val *k, *v;
        yyjson_obj_foreach(b, i, mx, k, v) cmp_val(c, yyjson_obj_get(a, yyjson_get_str(k)), v,
                                                   path + "." + yyjson_get_str(k), -1.0);
    }
}

static void check_json(const std::string& name, yyjson_val* mine, yyjson_val* ref, bool sig6, double rel) {
    Cmp c = {sig6, rel, 0, "", 0.0, ""};
    cmp_val(&c, mine, ref, "", -1.0);
    ++g_checks;
    const bool ok = c.structural == 0 && c.worst <= 1.0;
    if (!ok) ++g_failed;
    std::printf("%s  %s: structural differences %d%s%s, largest numeric error / tolerance %.3g%s%s (tolerance 1)\n",
                ok ? "ok  " : "FAIL", name.c_str(), c.structural, c.structural ? ", first at " : "", c.first.c_str(),
                c.worst, c.worst_at.empty() ? "" : " at ", c.worst_at.c_str());
}

static void check_json_text(const std::string& name, const std::string& mine, yyjson_val* ref, bool sig6, double rel) {
    yyjson_doc* d = yyjson_read(mine.data(), mine.size(), 0);
    check_json(name, d ? yyjson_doc_get_root(d) : nullptr, ref, sig6, rel);
    if (d) yyjson_doc_free(d);
}

// ---- 1, 2. SciPy and NumPy --------------------------------------------------------------------------------------------------

static double brent_fn(double x, void* ctx) {
    const int k = *static_cast<const int*>(ctx);
    switch (k) {
        case 0: return std::pow(x, 3.0) - 2 * x - 5;
        case 1: return std::cos(x) - x;
        case 2: return std::exp(x) - 10.0;
        case 3: return std::pow(x - 1.0, 3.0);
        default: return x * x + 1.0;
    }
}

static void scipy_checks(yyjson_val* s) {
    std::printf("-- 1. SciPy's designs (tolerances: poles and zeros 1e-14 of max(1, |p|); gain 1e-13 relative; sections: "
                "b and a 1e-13 of the section's largest |b| and of max(1, |a|))\n");
    size_t i, mx;
    yyjson_val* e;
    yyjson_arr_foreach(get(s, "zpk"), i, mx, e) {
        const std::string fam = str(get(e, "family")), band = str(get(e, "band"));
        const int n = static_cast<int>(num(e, "n"));
        const double fc = num(e, "fc"), fs = num(e, "fs");
        const FilterBand b = band == "lowpass" ? BAND_LOWPASS : BAND_HIGHPASS;
        Zpk z;
        std::vector<Biquad> sos;
        const bool ok = fam == "butter" ? butter_zpk(n, fc, fs, b, &z) && butter_sos(n, fc, fs, b, &sos)
                                        : bessel_zpk(n, fc, fs, b, &z) && bessel_sos(n, fc, fs, b, &sos);
        char name[160];
        std::snprintf(name, sizeof(name), "%s %s order %d, %g Hz at %g Hz", fam.c_str(), band.c_str(), n, fc, fs);
        if (!ok) {
            check_err(std::string(name) + ": designed", 1.0, 0.0);
            continue;
        }
        const double ez = std::max(clist_err(z.z, cnums(get(e, "z"))), clist_err(z.p, cnums(get(e, "p"))));
        check_err(std::string(name) + ": zeros and poles in SciPy's order", ez, 1e-14);
        check(std::string(name) + ": gain (relative)", z.k / num(e, "k"), 1.0, 1e-13);
        check_err(std::string(name) + ": sections (pairing and order as zpk2sos)", sos_err(sos, biquads(get(e, "sos"))),
                  1e-13);
    }
    yyjson_arr_foreach(get(s, "besselap"), i, mx, e) {
        const int n = static_cast<int>(num(e, "n"));
        Zpk z;
        besselap_mag(n, &z);
        check_err("besselap(" + std::to_string(n) + ", norm=\"mag\"): poles in SciPy's order",
                  clist_err(z.p, cnums(get(e, "p"))), 1e-14);
        check("besselap(" + std::to_string(n) + ", norm=\"mag\"): gain (relative)", z.k / num(e, "k"), 1.0, 1e-13);
    }
    yyjson_arr_foreach(get(s, "bessel_analog"), i, mx, e) {
        const int n = static_cast<int>(num(e, "n"));
        const double wn = num(e, "wn");
        Zpk z;
        bessel_analog_zpk(n, wn, BAND_LOWPASS, &z);
        std::vector<cplx> p = z.p, pr = cnums(get(e, "p"));
        for (cplx& v : p) v /= wn;
        for (cplx& v : pr) v /= wn;
        check_err("analog Bessel low-pass order " + std::to_string(n) + ": poles / wn", clist_err(p, pr), 1e-14);
        check("analog Bessel low-pass order " + std::to_string(n) + ": gain (relative)", z.k / num(e, "k"), 1.0, 1e-13);
    }

    std::printf("-- 2. Filters, responses, roots, arrays (tolerances: filter outputs 1e-13 of the largest reference value; "
                "brentq within its own tolerance xtol + 4 eps |x|; roots 1e-12 of max(1, |r|); arrays 4 eps relative or "
                "1e-12)\n");
    yyjson_val* sf = get(s, "sosfilt");
    {
        const std::vector<Biquad> sos = biquads(get(sf, "sos"));
        const std::vector<double> x = nums(get(sf, "x"));
        std::vector<double> zi;
        sosfilt_zi(sos, &zi);
        check_err("sosfilt_zi: the steady state of a unit step", vec_err(zi, nums(get(sf, "zi_unit"))), 1e-13);
        std::vector<double> z0 = zi;
        for (double& v : z0) v *= x[0];
        std::vector<double> y(x.size());
        sosfilt(sos, x.data(), x.size(), y.data(), z0.data());
        check_err("sosfilt from sosfilt_zi * x[0]: output", vec_err(y, nums(get(sf, "y"))), 1e-13);
        check_err("sosfilt from sosfilt_zi * x[0]: final state", vec_err(z0, nums(get(sf, "zf"))), 1e-13);
        sosfilt(sos, x.data(), x.size(), y.data(), nullptr);
        check_err("sosfilt from rest: output", vec_err(y, nums(get(sf, "y_rest"))), 1e-13);
    }
    yyjson_val* lf = get(s, "lfilter");
    {
        const std::vector<double> b = nums(get(lf, "b")), a = nums(get(lf, "a")), x = nums(get(lf, "x"));
        std::vector<double> y(x.size()), zi;
        lfilter(b.data(), static_cast<int>(b.size()), a.data(), static_cast<int>(a.size()), x.data(), x.size(), y.data(),
                nullptr);
        check_err("lfilter (a[0] = 2, normalised): output", vec_err(y, nums(get(lf, "y"))), 1e-13);
        lfilter_zi(b.data(), static_cast<int>(b.size()), a.data(), static_cast<int>(a.size()), &zi);
        check_err("lfilter_zi", vec_err(zi, nums(get(lf, "zi"))), 1e-13);
        yyjson_val* fz = get(s, "freqz");
        const std::vector<double> f = nums(get(fz, "f"));
        std::vector<cplx> h(f.size()), hs(f.size());
        for (size_t k = 0; k < f.size(); ++k)
            h[k] = freqz_at(b.data(), static_cast<int>(b.size()), a.data(), static_cast<int>(a.size()), f[k], 48000.0);
        sosfreqz(biquads(get(sf, "sos")), f.data(), f.size(), 48000.0, hs.data());
        check_err("freqz at given frequencies", clist_err(h, cnums(get(fz, "h"))), 1e-13);
        check_err("sosfreqz at given frequencies", clist_err(hs, cnums(get(fz, "hsos"))), 1e-13);
    }
    size_t k = 0;
    yyjson_arr_foreach(get(s, "brentq"), i, mx, e) {
        int which = static_cast<int>(k++);
        double root;
        const int st = brentq(brent_fn, &which, num(e, "a"), num(e, "b"), num(e, "xtol"), kBrentqRtol, kBrentqMaxiter, &root);
        const std::string name = "brentq " + str(get(e, "name"));
        if (get(e, "error") != nullptr) {
            check_text(name + ": refused for equal signs", st == BRENTQ_SIGN ? "f(a) and f(b) must have different signs" : "",
                       str(get(e, "error")));
        } else {
            const double ref = num(e, "root");
            check(name + ": root", root, ref, num(e, "xtol") + 4 * 2.22e-16 * std::fabs(ref));
            check_text(name + ": converged", st == BRENTQ_OK ? "true" : "false",
                       yyjson_get_bool(get(e, "converged")) ? "true" : "false");
        }
    }
    yyjson_arr_foreach(get(s, "roots"), i, mx, e) {
        const std::vector<cplx> r = poly_roots(nums(get(e, "c")));
        std::vector<cplx> ref = cnums(get(e, "roots"));
        double err = r.size() == ref.size() ? 0.0 : HUGE_VAL;
        std::vector<bool> used(ref.size(), false);
        for (const cplx& v : r) {  // each root against the nearest reference root not yet taken (the order may differ)
            size_t best = 0;
            double bd = HUGE_VAL;
            for (size_t j = 0; j < ref.size(); ++j)
                if (!used[j] && std::abs(v - ref[j]) < bd) {
                    bd = std::abs(v - ref[j]);
                    best = j;
                }
            if (bd == HUGE_VAL) break;
            used[best] = true;
            err = std::max(err, bd / std::max(1.0, std::abs(ref[best])));
        }
        check_err("roots of " + text_of(get(e, "c")) + " (as sets)", err, 1e-12);
    }
    yyjson_val* a = get(s, "arrays");
    check_err("np.unwrap", vec_err(np_unwrap(nums(get(a, "wrapped"))), nums(get(a, "unwrap"))), 1e-14);
    check_err("np.gradient on uneven points", vec_err(np_gradient(nums(get(a, "fg")), nums(get(a, "xg"))),
                                                      nums(get(a, "gradient"))), 1e-13);
    check_err("np.interp, also outside the points",
              vec_err(np_interp(nums(get(a, "xi")), nums(get(a, "xg")), nums(get(a, "fg"))), nums(get(a, "interp"))), 1e-14);
    auto rel_err = [](const std::vector<double>& x, const std::vector<double>& y) {
        if (x.size() != y.size()) return HUGE_VAL;
        double e2 = 0.0;
        for (size_t j = 0; j < x.size(); ++j) e2 = std::max(e2, std::fabs(x[j] - y[j]) / std::max(std::fabs(y[j]), 1e-300));
        return e2;
    };
    check_err("np.geomspace(0.05, 31.75, 400), relative", rel_err(np_geomspace(0.05, 31.75, 400), nums(get(a, "geomspace"))),
              4 * 2.22e-16);
    check_err("np.logspace(0.3, 4.6, 600), relative", rel_err(np_logspace(0.3, 4.6, 600), nums(get(a, "logspace"))),
              8 * 2.22e-16);
    check_err("np.linspace(0, 24000, 2049)", vec_err(np_linspace(0.0, 24000.0, 2049), nums(get(a, "linspace"))), 2.22e-16);
    check("np.trapezoid", np_trapezoid(nums(get(a, "fg")), nums(get(a, "xg"))), num(a, "trapezoid"), 1e-12);
}

// ---- 3. the designs ---------------------------------------------------------------------------------------------------------

// The condition of a response to rounding of the coefficients: the sum over the chained sections of
// (|b0| + |b1| + |b2|) / |B(e^jw)| + (1 + |a1| + |a2|) / |A(e^jw)|, the same for the parallel group relative to its
// sum, and for the Gaussian FIR the sum of its taps (1) over its response. Two correct implementations differ by
// about eps times this.
static double response_condition(const FilterDesign& d, double f, double fs) {
    const double w = 2 * 3.14159265358979323846 * f / fs;
    const cplx z1(std::cos(w), -std::sin(w)), z2 = z1 * z1;
    double k = 1.0;
    for (const Biquad& s : d.sos) {
        const cplx B = s.c[0] + s.c[1] * z1 + s.c[2] * z2, A = 1.0 + s.c[4] * z1 + s.c[5] * z2;
        k += (std::fabs(s.c[0]) + std::fabs(s.c[1]) + std::fabs(s.c[2])) / std::max(std::abs(B), 1e-300) +
             (1 + std::fabs(s.c[4]) + std::fabs(s.c[5])) / std::max(std::abs(A), 1e-300);
    }
    if (!d.par.empty()) {
        cplx sum = 0.0;
        double mag = 0.0;
        for (const Biquad& s : d.par) {
            const cplx B = s.c[0] + s.c[1] * z1 + s.c[2] * z2, A = 1.0 + s.c[4] * z1 + s.c[5] * z2;
            const cplx h = B / A;
            sum += h;
            mag += std::abs(h) * (1 + (1 + std::fabs(s.c[4]) + std::fabs(s.c[5])) / std::max(std::abs(A), 1e-300));
        }
        k += mag / std::max(std::abs(sum), 1e-300);
    }
    if (d.sigma > 0) {  // the FIR: its taps (summing to 1) over its response
        const std::vector<double> taps = filter_gaussian_taps(d.sigma);
        cplx h = 0.0;
        for (size_t n = 0; n < taps.size(); ++n) h += taps[n] * std::exp(cplx(0.0, -w * static_cast<double>(n)));
        k += 1.0 / std::max(std::abs(h), 1e-300);
    }
    return k;
}

static std::string case_name(yyjson_val* e, size_t i) {
    char buf[64];
    std::snprintf(buf, sizeof(buf), "design %zu at %g Hz ", i, num(e, "fs"));
    return buf + text_of(get(e, "cfg"));
}

static void design_checks(yyjson_val* designs) {
    std::printf("-- 3. input_filter.py's designs (tolerances: settings, problems, summary, rows' count, settling frames "
                "exact; sections as in 1; Gaussian width 1e-10 frames; largest pole 1e-13; response |H - H_ref| / "
                "|H_ref| below 1e-12 + 64 eps times the response's condition; filter_signal 1e-11 of the largest output)\n");
    size_t i, mx;
    yyjson_val* e;
    yyjson_arr_foreach(designs, i, mx, e) {
        const std::string name = case_name(e, i);
        const double fs = num(e, "fs");
        const FilterCfg cfg = filter_normalize(get(e, "cfg"));
        yyjson_mut_doc* md = yyjson_mut_doc_new(nullptr);
        const std::string ctext = json_text(md, filter_cfg_json(md, cfg));
        yyjson_mut_doc_free(md);
        check_json_text(name + ": normalised settings", ctext, get(e, "normalized"), false, 0.0);
        const FilterDesign d = filter_design(cfg, fs);
        std::string probs;
        for (size_t k = 0; k < d.problems.size(); ++k) probs += (k ? " | " : "") + d.problems[k];
        check_text(name + ": problems", probs, strings(get(e, "problems")));
        check_text(name + ": summary", d.summary, str(get(e, "summary")));
        check_err(name + ": chained sections", sos_err(d.sos, biquads(get(e, "sos"))), 1e-13);
        check_err(name + ": parallel sections", sos_err(d.par, biquads(get(e, "par"))), 1e-13);
        check(name + ": Gaussian width (frames)", d.sigma, num(e, "sigma"), 1e-10);
        const std::vector<FilterRow> rows = filter_sos_rows(d);
        check(name + ": rows for code 90", static_cast<double>(rows.size()), static_cast<double>(yyjson_arr_size(get(e, "rows"))), 0);
        if (get(e, "settle") == nullptr) continue;
        const std::vector<Biquad> all = [&]() {
            std::vector<Biquad> v = d.sos;
            v.insert(v.end(), d.par.begin(), d.par.end());
            return v;
        }();
        check(name + ": largest pole", all.empty() ? 0.0 : filter_max_pole(all), num(e, "max_pole"), 1e-13);
        check(name + ": settling frames", static_cast<double>(filter_settle_frames(d.sos, d.sigma, d.par)),
              num(e, "settle"), 0);
        const std::vector<double> f = nums(get(e, "f"));
        const std::vector<cplx> href = cnums(get(e, "h"));
        std::vector<cplx> h(f.size());
        filter_response(d, f.data(), f.size(), fs, h.data());
        double worst = 0.0;
        for (size_t k = 0; k < f.size(); ++k) {
            const double tol = 1e-12 + 64 * 2.22e-16 * response_condition(d, f[k], fs);
            worst = std::max(worst, std::abs(h[k] - href[k]) / std::max(std::abs(href[k]), 1e-300) / tol);
        }
        check_err(name + ": response, largest error / tolerance", worst, 1.0);
        if (get(e, "x") != nullptr) {
            const std::vector<double> y = filter_signal(d, nums(get(e, "x")));
            check_err(name + ": filter_signal on noise", vec_err(y, nums(get(e, "y"))), 1e-11);
        }
    }
}

// ---- 4. the analysis -------------------------------------------------------------------------------------------------------

static void analysis_checks(yyjson_val* cases) {
    std::printf("-- 4. input_filter.analysis (tolerances: arrays one unit of the 6th significant digit, as _sig rounds, "
                "or 1e-9 of the array's largest value; scalars 1e-9 relative; lengths and keys exact)\n");
    size_t i, mx;
    yyjson_val* e;
    yyjson_arr_foreach(cases, i, mx, e) {
        const double fs = num(e, "fs");
        const FilterDesign d = filter_design(filter_normalize(get(e, "cfg")), fs);
        const FilterAnalysis a = filter_analysis(d, fs, yyjson_get_bool(get(e, "time")));
        yyjson_mut_doc* md = yyjson_mut_doc_new(nullptr);
        const std::string t = json_text(md, filter_analysis_json(md, a));
        yyjson_mut_doc_free(md);
        char name[64];
        std::snprintf(name, sizeof(name), "analysis %zu at %g Hz ", i, fs);
        // FILTER_CHECK_DUMP set: each analysis as the gateway gives it, one line each, for keeping the reference data
        // up to date after a deliberate change (scripts_archive/ui_fixes/filter_analysis_reference.py)
        if (std::getenv("FILTER_CHECK_DUMP")) std::printf("ANALYSIS_JSON %zu %s\n", i, t.c_str());
        check_json_text(name + text_of(get(e, "cfg")), t, get(e, "plots"), true, 1e-9);
    }
}

// ---- 5. the gateway's messages through a stand-in for the engine -----------------------------------------------------------

struct Sent {
    uint32_t code, target;
    std::vector<double> args;
    std::vector<int64_t> iargs;
};

static std::mutex g_sent_mu;
static std::vector<Sent> g_sent;
static std::map<uint32_t, std::pair<int, std::string>> g_refuse;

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
    if (code == CMD_FILTER_APPLY) {
        out->results[0] = 7.0;
        out->results[1] = 1000.0;
        out->results[2] = 0.125;
        out->results[3] = 0.99;
    } else {
        out->results[0] = 4096.0;
    }
    std::snprintf(out->reply, sizeof(out->reply), "ok");
}

static size_t sent_count() {
    std::lock_guard<std::mutex> lock(g_sent_mu);
    return g_sent.size();
}

// Let the tasks a step spawned (gw_spawn) run to their end: the lock released until no command came for 0.4 s.
static void wait_tasks() {
    gw_unlock();
    size_t n = sent_count();
    for (int k = 0; k < 100; ++k) {
        std::this_thread::sleep_for(std::chrono::milliseconds(400));
        const size_t m = sent_count();
        if (m == n) break;
        n = m;
    }
    gw_lock();
}

// The calibration's equalisers as the hooks give them (the Python reference patches calibrationweb.py the same way).
static bool g_eq_on = false;
static std::map<int, std::vector<FilterRow>> g_eq_rows;

static bool eq_on() { return g_eq_on; }
static void eq_rows(int c, std::vector<FilterRow>* out) {
    out->clear();
    auto it = g_eq_rows.find(c);
    if (g_eq_on && it != g_eq_rows.end()) *out = it->second;
}
static void eq_refresh() {}
static void eq_state(yyjson_mut_doc* d, yyjson_mut_val* obj) {
    for (const auto& kv : g_eq_rows) {
        yyjson_mut_val* o = yyjson_mut_obj(d);
        std::vector<FilterRow> r;
        eq_rows(kv.first, &r);
        jset_bool(d, o, "on", !r.empty());
        jset_int(d, o, "biquads", static_cast<int64_t>(kv.second.size()));
        jset_num(d, o, "max_error_db", 0.05);
        jset_val(d, obj, std::to_string(kv.first).c_str(), o);
    }
}
static const FilterEqualiserHooks kEqHooks = {eq_on, eq_rows, eq_refresh, eq_state};

static void compare_commands(const std::string& name, const std::vector<Sent>& mine, yyjson_val* ref) {
    std::vector<yyjson_val*> r;
    size_t i, mx;
    yyjson_val* v;
    yyjson_arr_foreach(ref, i, mx, v) r.push_back(v);
    std::string codes, rcodes;
    for (const Sent& s : mine) codes += (codes.empty() ? "" : " ") + std::to_string(s.code);
    for (yyjson_val* x : r) rcodes += (rcodes.empty() ? "" : " ") + std::to_string(static_cast<int>(yyjson_get_num(yyjson_arr_get(x, 0))));
    check_text(name + ": command codes in order", codes, rcodes);
    if (mine.size() != r.size()) return;
    double aerr = 0.0;
    int bad = 0;
    for (size_t k = 0; k < r.size(); ++k) {
        const std::vector<double> ra = nums(yyjson_arr_get(r[k], 2)), ri = nums(yyjson_arr_get(r[k], 3));
        if (mine[k].target != static_cast<uint32_t>(yyjson_get_num(yyjson_arr_get(r[k], 1)))) ++bad;
        if (mine[k].iargs.size() != ri.size()) ++bad;
        for (size_t j = 0; j < ri.size() && j < mine[k].iargs.size(); ++j)
            if (static_cast<double>(mine[k].iargs[j]) != ri[j]) ++bad;
        if (mine[k].args.size() != ra.size()) {
            ++bad;
            continue;
        }
        double scale = 0.0;
        for (double x : ra) scale = std::max(scale, std::fabs(x));
        for (size_t j = 0; j < ra.size(); ++j) aerr = std::max(aerr, std::fabs(mine[k].args[j] - ra[j]) / std::max(scale, 1e-300));
    }
    check(name + ": targets and iargs that differ", bad, 0, 0);
    if (!r.empty()) check_err(name + ": args, largest difference relative to the command's largest arg", aerr, 1e-12);
}

static yyjson_val* state_field(yyjson_doc** keep, const char* field) {
    const std::string s = gw_state_message();
    *keep = yyjson_read(s.data(), s.size(), 0);
    return *keep ? yyjson_obj_get(yyjson_doc_get_root(*keep), field) : nullptr;
}

// The page message of a step: the step without the keys that start with "_".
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

static void message_checks(yyjson_val* ref) {
    std::printf("-- 5. The gateway's filter messages through a stand-in for the engine (tolerances: codes, targets, "
                "iargs, texts and keys exact; command args 1e-12 of the command's largest; state numbers 1e-12 "
                "relative; filter_view as in 4)\n");
    gw_set_command_hook(stand_in);
    filter_set_equaliser_hooks(&kEqHooks);
    G->engine = std::shared_ptr<EngineLink>(new EngineLink(), [](EngineLink*) {});  // asked only whether there is one
    StreamMap* sm = new StreamMap();
    sm->rate = 48000;
    sm->channels = 2;
    sm->name = "scm-flt-1";
    G->stream = sm;
    G->stream_key = "scm-str-1";
    G->stream_key_gen = 1;
    gw_lock();
    yyjson_doc* keep = nullptr;
    check_json("state field filter at start", state_field(&keep, "filter"), get(ref, "start_state"), false, 1e-12);
    yyjson_doc_free(keep);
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
        const size_t n0 = sent_count();
        G->request_message.clear();
        const std::string call = str(get(step, "call"));
        std::string name = "step " + std::to_string(i) + " ";
        std::string reload_result;
        bool did_reload = false;
        if (!call.empty()) {
            name += "(" + call + ")";
            if (call == "rate") {
                G->stream->rate = static_cast<uint32_t>(num(step, "rate"));
                filter_stream_attached(num(step, "rate"));
                wait_tasks();
            } else if (call == "engine_setup") {
                static ResultsMap rm;
                rm.slots.clear();
                ResultsSlot s1 = {};
                s1.name = "meters";
                ResultsSlot s2 = {};
                s2.name = "filter";
                rm.slots.push_back(s1);
                rm.slots.push_back(s2);
                G->results = &rm;
                G->results_name = "scm-res-1";
                meters_engine_setup();  // the core's engine_setup calls the parts in this order (main, meters, filter)
                filter_engine_setup();
            } else if (call == "slot") {
                Result r{};
                std::memset(r.raw_header, 0, sizeof(r.raw_header));
                const std::string nm = str(get(step, "name"));
                std::memcpy(r.raw_header + 160, nm.data(), std::min<size_t>(nm.size(), 63));
                r.number = static_cast<uint64_t>(num(step, "number"));
                std::vector<double> vals;
                size_t j, jm;
                yyjson_val* row;
                uint32_t rows = 0, pts = 0;
                yyjson_arr_foreach(get(step, "values"), j, jm, row) {
                    const std::vector<double> rv = nums(row);
                    vals.insert(vals.end(), rv.begin(), rv.end());
                    pts = static_cast<uint32_t>(rv.size());
                    ++rows;
                }
                r.h.channels = rows;
                r.h.points = pts;
                r.values.resize(vals.size() * sizeof(double));
                std::memcpy(r.values.data(), vals.data(), r.values.size());
                filter_slot_take(r);
            } else if (call == "equaliser") {
                g_eq_on = yyjson_get_bool(get(step, "on"));
                g_eq_rows.clear();
                size_t j, jm;
                yyjson_val *k, *v;
                yyjson_obj_foreach(get(step, "rows"), j, jm, k, v) {
                    std::vector<FilterRow> rows;
                    size_t q, qm;
                    yyjson_val* rv;
                    yyjson_arr_foreach(v, q, qm, rv) {
                        FilterRow fr;
                        for (int c = 0; c < 5; ++c) fr.v[c] = yyjson_get_num(yyjson_arr_get(rv, static_cast<size_t>(c)));
                        rows.push_back(fr);
                    }
                    g_eq_rows[std::atoi(yyjson_get_str(k))] = rows;
                }
            } else if (call == "reload") {
                filter_clear_problems();
                reload_result = filter_reload_all();
                did_reload = true;
            }
        } else {
            const std::string text = message_text(step);
            name += text.size() > 90 ? text.substr(0, 90) + "..." : text;
            Msg m;
            msg_parse(text.data(), text.size(), &m);
            m.page = static_cast<int>(num(step, "_page"));
            gw_handle(mstr(&m, "type", "").c_str(), &m);
            if (mstr_is(&m, "action", "preview")) wait_tasks();
            // the filter_view messages of the step, built from the same message
            size_t j, jm;
            yyjson_val* pg;
            yyjson_arr_foreach(get(e, "pages"), j, jm, pg) {
                FilterRequest req;
                std::string error;
                filter_request_from(&m, &req, &error);
                const std::string to = yyjson_get_bool(get(pg, "page")) ? "to the page that asked" : "to every page with the filter view";
                check_json_text(name + ": filter_view " + to, filter_view_text(req), get(pg, "data"), true, 1e-9);
            }
            if (yyjson_arr_size(get(e, "pages")) == 0) {
                FilterRequest req;
                std::string error;
                const bool parsed = filter_request_from(&m, &req, &error);
                check_text(name + ": no filter_view (the request was not understood)", parsed ? "parsed" : "refused",
                           get(e, "request_error") && !yyjson_is_null(get(e, "request_error")) ? "refused" : "parsed");
            }
            msg_free(&m);
        }
        std::vector<Sent> mine;
        {
            std::lock_guard<std::mutex> lock(g_sent_mu);
            mine.assign(g_sent.begin() + static_cast<std::ptrdiff_t>(n0), g_sent.end());
        }
        // the Python reference ran the whole of _engine_setup: only the meters' and the filter's commands are ours
        yyjson_mut_doc* fd = yyjson_mut_doc_new(nullptr);
        yyjson_mut_val* fl = yyjson_mut_arr(fd);
        size_t j, jm;
        yyjson_val* c;
        yyjson_arr_foreach(get(e, "commands"), j, jm, c) {
            const int code = static_cast<int>(yyjson_get_num(yyjson_arr_get(c, 0)));
            if (call != "engine_setup" || code == 80 || (code >= 90 && code <= 92)) yyjson_mut_arr_append(fl, jcopy_imm(fd, c));
        }
        const std::string ft = json_text(fd, fl);
        yyjson_mut_doc_free(fd);
        yyjson_doc* fdoc = yyjson_read(ft.data(), ft.size(), 0);
        compare_commands(name, mine, yyjson_doc_get_root(fdoc));
        yyjson_doc_free(fdoc);
        yyjson_val* rerr = get(e, "request_error");
        if (rerr != nullptr && !yyjson_is_null(rerr)) {
            const std::string want = "a filter request was not understood (" + str(rerr) + ")";
            const std::string& line = G->request_message.text;
            const std::string got = line.size() > 10 ? line.substr(10) : line;
            check_text(name + ": request line (after the time)", got, want);
        } else {
            check_text(name + ": request line", G->request_message, "");
        }
        if (did_reload) {
            check_text(name + ": reload's message", reload_result, str(get(e, "reload_result")));
            std::string probs;
            for (size_t k = 0; k < filter_problems().size(); ++k) probs += (k ? " | " : "") + filter_problems()[k];
            check_text(name + ": reload's problems", probs, strings(get(e, "reload_problems")));
        }
        check_json(name + ": state field filter", state_field(&keep, "filter"), get(e, "state"), false, 1e-12);
        yyjson_doc_free(keep);
    }
    // ui_audit CAL-15: the calibration's reload (keep_message) loads the filters again and says what it loaded, but
    // leaves the Filters page's reply (filter.message) as it was; the gateway's own reload (a new rate or engine)
    // still writes it
    {
        auto page_request = [](const char* json) {
            Msg m;
            msg_parse(json, std::strlen(json), &m);
            m.page = 2;
            gw_handle(mstr(&m, "type", "").c_str(), &m);
            msg_free(&m);
        };
        auto filter_message = []() {
            yyjson_doc* k = nullptr;
            const std::string s = str(get(state_field(&k, "filter"), "message"));
            yyjson_doc_free(k);
            return s;
        };
        page_request(R"({"type":"filter","action":"apply","channels":[0],"time":false,)"
                     R"("lowpass":{"on":true,"type":"butterworth","order":2,"corner_hz":1000}})");
        page_request(R"({"type":"filter","action":"apply","channels":[0],"time":false,"highpass":{"on":true,"order":12}})");
        const std::string before = filter_message();
        check_text("CAL-15: the Filters page's reply before the calibration's reload", before,
                   "the high-pass order must be 1 to 8");
        const std::string quiet = filter_reload_all(true);
        check_text("CAL-15: the calibration's reload says what it loaded (its beginning)", quiet.substr(0, 25),
                   "applied: low-pass 1 kHz (");
        check_text("CAL-15: the calibration's reload leaves filter.message", filter_message(), before);
        const std::string own = filter_reload_all();
        check_text("CAL-15: the gateway's own reload still writes filter.message", filter_message(), own);
        check_text("CAL-15: and says the same as the calibration's", own, quiet);
        page_request(R"({"type":"filter","action":"off","time":false})");
    }
    // the API the FRA uses: the ratio of the responses of channels 0 and 1 as applied, and the correction of channel 0
    {
        const double f[3] = {50.0, 1000.0, 10000.0};
        std::complex<double> r[3], h0[3], h1[3];
        filter_ratio_eval(filter_ratio(0, 1), f, 3, r);
        filter_correction(0, f, 3, h0);
        filter_correction(1, f, 3, h1);
        double e2 = 0.0;
        for (int k = 0; k < 3; ++k) e2 = std::max(e2, std::abs(r[k] * h1[k] - h0[k]) / std::max(std::abs(h0[k]), 1e-300));
        check_err("filter_ratio(0, 1) times channel 1's correction equals channel 0's correction", e2, 1e-14);
    }
    gw_unlock();
    gw_set_command_hook(nullptr);
}

// cdiv by a zero divisor as NumPy's complex division gives it (np.complex128(a) / 0): each part divided by +0, an
// infinity of the part's sign and NaN for a zero part. The references are NumPy's results.
static std::string part_text(double v) { return std::isnan(v) ? "nan" : std::isinf(v) ? (v > 0 ? "inf" : "-inf") : "finite"; }

// The FIR's two fast routines against the plain sums they replace (framework_plan.md, Section 137;
// performance_review.md, C24): an FIR of 255 taps of random values at 48 kHz. Its response by rotations with the angle
// taken exactly every 32 taps, at 600 frequencies to 0.499 fs, against a cosine and a sine per tap; its output over
// 20 000 frames, past a million products and so by overlap-add FFT convolution, against the direct sum. Both within
// 1e-12 of the scale: the sum of |taps| for the response, the largest output for the convolution.
static void fir_fast_checks() {
    std::printf("-- the FIR's response by rotations and its long convolution by FFT, against the plain sums\n");
    const double fs = 48000.0, pi = 3.14159265358979323846;
    FilterDesign d{};
    d.sigma = 0.0;
    uint64_t lcg = 7;
    double sum_abs = 0.0;
    for (int k = 0; k < 255; ++k) {
        lcg = lcg * 6364136223846793005ull + 1442695040888963407ull;
        d.taps.push_back(static_cast<double>(lcg >> 11) / 9007199254740992.0 - 0.5);
        sum_abs += std::fabs(d.taps.back());
    }
    std::vector<double> f(600);
    for (size_t i = 0; i < f.size(); ++i)
        f[i] = 0.499 * fs * static_cast<double>(i + 1) / static_cast<double>(f.size());
    std::vector<std::complex<double>> h(f.size());
    filter_response(d, f.data(), f.size(), fs, h.data());
    double worst = 0.0;
    for (size_t i = 0; i < f.size(); ++i) {
        double re = 0.0, im = 0.0;
        for (size_t k = 0; k < d.taps.size(); ++k) {
            const double ph = -2.0 * pi * (f[i] / fs * static_cast<double>(k));
            re += std::cos(ph) * d.taps[k];
            im += std::sin(ph) * d.taps[k];
        }
        worst = std::max(worst, std::abs(h[i] - std::complex<double>(re, im)));
    }
    check_err("FIR response by rotations: largest |H - plain sum| over the sum of |taps|", worst / sum_abs, 1e-12);
    std::vector<double> x(20000);
    for (double& v : x) {
        lcg = lcg * 6364136223846793005ull + 1442695040888963407ull;
        v = static_cast<double>(lcg >> 11) / 9007199254740992.0 - 0.5;
    }
    const std::vector<double> y = filter_signal(d, x);
    double err = 0.0, peak = 0.0;
    for (size_t i = 0; i < x.size(); ++i) {
        double s = 0.0;
        for (size_t k = 0; k <= std::min(i, d.taps.size() - 1); ++k) s += x[i - k] * d.taps[k];
        err = std::max(err, std::fabs(y[i] - s));
        peak = std::max(peak, std::fabs(s));
    }
    check("FIR output by FFT convolution: frames", static_cast<double>(y.size()), static_cast<double>(x.size()), 0.0);
    check_err("  largest |output - direct sum| over the largest output", err / peak, 1e-12);
}

static void zero_division_checks() {
    std::printf("complex division by zero, against NumPy\n");
    struct Case {
        cplx a;
        const char* re;
        const char* im;
    };
    const Case cases[] = {{cplx(1.0, 2.0), "inf", "inf"}, {cplx(-1.0, 0.0), "-inf", "nan"}, {cplx(0.0, -3.0), "nan", "-inf"},
                          {cplx(0.0, 0.0), "nan", "nan"}};
    for (const Case& c : cases) {
        const cplx q = cdiv(c.a, cplx(0.0, 0.0));
        char name[96];
        std::snprintf(name, sizeof(name), "(%g%+gj) / 0", c.a.real(), c.a.imag());
        check_text(std::string(name) + ", real part", part_text(q.real()), c.re);
        check_text(std::string(name) + ", imaginary part", part_text(q.imag()), c.im);
    }
    check_text("(1+2j) / -0 (a negative zero divisor too)", part_text(cdiv(cplx(1.0, 2.0), cplx(-0.0, 0.0)).real()), "inf");
}

int main() {
    yyjson_doc* dd = load("filter_design.json");
    yyjson_doc* da = load("filter_analysis.json");
    yyjson_doc* dm = load("filter_messages.json");
    if (dd == nullptr || da == nullptr || dm == nullptr) {
        std::printf("failed: the reference files in gateway/checks/data are missing (restore them from the repository; gateway/README.md, Checks)\n");
        return 1;
    }
    scipy_checks(get(yyjson_doc_get_root(dd), "scipy"));
    design_checks(get(yyjson_doc_get_root(dd), "designs"));
    analysis_checks(yyjson_doc_get_root(da));
    // The meter bank as a page's code 80 left it (no engine here to switch): engine_setup's code 80 carries the page's
    // interval, as the reference data were made (meters_bank_running; interfaces.md, Section 19.3).
    meters_set_bank_follow(false);
    message_checks(yyjson_doc_get_root(dm));
    zero_division_checks();
    fir_fast_checks();
    std::this_thread::sleep_for(std::chrono::milliseconds(500));  // a preview task may still be finishing
    std::printf("%d checks, %d failed\n", g_checks, g_failed);
    return g_failed ? 1 : 0;
}
