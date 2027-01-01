// Checks of the generator part (generator.cpp, genfilter.cpp, genfilter_design.cpp) against the Python gateway: the
// reference values came from notes/framework/scripts_archive/gateway_port/reference_tools/gen_reference.py (gateway/checks/data/gen_design.json and
// gen_messages.json). One line per check: ok or FAIL, the name, the value, the reference, the error and the
// tolerance; at the end the number that failed, and exit code 1 if any failed.
//
//   1. The generator filters' designs (genfilter.design) for every block kind, the limits and the refusals: the
//      structure (ok, problems, summary, blocks as stored, counts, delay, owners), the coefficients (sections, the
//      parallel group, the FIR's taps), the response, the plots of a view, the poles and zeros, the rows of code 93
//      and the tap groups of code 94.
//   2. The pieces of SciPy and the input filter they use: the Bessel and Butterworth prototypes, butter and bessel as
//      sections, the step-invariant Bessel, the Gaussian width, numpy.roots of quadratics, the snap to an FFT bin,
//      the cookbook sections, the FIR from a response.
//   3. The commands' arguments: code 40 for every source kind, code 20, code 44.
//   4. Page messages through gw_handle, with a stand-in for the engine's commands (gw_set_command_hook) that answers
//      as the Python reference's stand-in does: per step the commands sent, the messages to pages, and the state's
//      fields tone, tones, sources, passthrough, fra_out and generator, the request, counters, input and output
//      messages and the FRA's warning.
//   5. Reset counters and the input frames the gateway's reader missed: started again by a reset of the input that
//      the engine takes, kept otherwise (ui_audit.md, MAIN-3).
//
// Known difference, not counted: a value the Python gateway holds as NaN is written by it as NaN, by the compiled
// gateway as null (json.h); the comparison takes a null for a reference that is not finite.
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <map>
#include <mutex>
#include <sstream>
#include <string>
#include <thread>
#include <vector>

#include "command_ring.h"
#include "generator.h"
#include "genfilter_design.h"
#include "gw.h"
#include "modules.h"

static int g_failed = 0, g_count = 0;

static void report(bool ok, const std::string& name, const std::string& value, const std::string& ref, double err,
                   double tol) {
    ++g_count;
    if (!ok) ++g_failed;
    std::printf("%s  %s: value %s, reference %s, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL", name.c_str(),
                value.c_str(), ref.c_str(), err, tol);
}

static std::string num(double v) {
    char b[64];
    std::snprintf(b, sizeof(b), "%.10g", v);
    return b;
}

static void check_num(const std::string& name, double v, double r, double tol) {
    double err = std::fabs(v - r);
    bool ok = err <= tol || (std::isnan(v) && std::isnan(r));
    report(ok, name, num(v), num(r), err, tol);
}

static void check_text(const std::string& name, const std::string& v, const std::string& r) {
    report(v == r, name, "\"" + v + "\"", "\"" + r + "\"", v == r ? 0.0 : 1.0, 0.0);
}

// ---- JSON comparison ------------------------------------------------------------------------------------------------------

struct Diff {
    int count;
    double worst;  // the largest numeric error relative to its tolerance
    std::string first;
};

static std::string short_text(yyjson_val* v) {
    if (v == nullptr) return "(absent)";
    size_t len = 0;
    char* t = yyjson_val_write(v, YYJSON_WRITE_ALLOW_INF_AND_NAN, &len);
    std::string s = t ? std::string(t, len) : "?";
    std::free(t);
    if (s.size() > 120) s = s.substr(0, 117) + "...";
    return s;
}

static void note(Diff* d, const std::string& path, yyjson_val* v, yyjson_val* r) {
    if (d->count++ == 0) d->first = path + ": " + short_text(v) + " vs " + short_text(r);
}

static void compare(yyjson_val* v, yyjson_val* r, double rel, double abs_tol, const std::string& path, Diff* d) {
    if (r != nullptr && yyjson_is_num(r)) {
        double rv = yyjson_get_num(r);
        if (!std::isfinite(rv) && v != nullptr && yyjson_is_null(v)) return;  // NaN or infinity written as null
        if (v == nullptr || !yyjson_is_num(v)) return note(d, path, v, r);
        double x = yyjson_get_num(v);
        if (std::isnan(rv) && std::isnan(x)) return;
        if (std::isinf(rv) && x == rv) return;
        double err = std::fabs(x - rv), tol = abs_tol + rel * std::fabs(rv);
        if (tol > 0 && err / tol > d->worst) d->worst = err / tol;
        if (!(err <= tol)) note(d, path, v, r);
        return;
    }
    if (r == nullptr || yyjson_is_null(r)) {
        if (v != nullptr && !yyjson_is_null(v)) note(d, path, v, r);
        return;
    }
    if (yyjson_is_bool(r)) {
        if (v == nullptr || !yyjson_is_bool(v) || yyjson_get_bool(v) != yyjson_get_bool(r)) note(d, path, v, r);
        return;
    }
    if (yyjson_is_str(r)) {
        if (v == nullptr || !yyjson_is_str(v) || std::strcmp(yyjson_get_str(v), yyjson_get_str(r)) != 0)
            note(d, path, v, r);
        return;
    }
    if (yyjson_is_arr(r)) {
        if (v == nullptr || !yyjson_is_arr(v) || yyjson_arr_size(v) != yyjson_arr_size(r)) return note(d, path, v, r);
        for (size_t i = 0; i < yyjson_arr_size(r); ++i)
            compare(yyjson_arr_get(v, i), yyjson_arr_get(r, i), rel, abs_tol, path + "[" + std::to_string(i) + "]", d);
        return;
    }
    if (yyjson_is_obj(r)) {
        if (v == nullptr || !yyjson_is_obj(v)) return note(d, path, v, r);
        size_t i, n;
        yyjson_val *k, *e;
        yyjson_obj_foreach(r, i, n, k, e) {
            compare(yyjson_obj_get(v, yyjson_get_str(k)), e, rel, abs_tol, path + "." + yyjson_get_str(k), d);
        }
        yyjson_obj_foreach(v, i, n, k, e) {
            if (yyjson_obj_get(r, yyjson_get_str(k)) == nullptr) note(d, path + "." + yyjson_get_str(k), e, nullptr);
        }
    }
}

static void check_json(const std::string& name, yyjson_val* v, yyjson_val* r, double rel, double abs_tol) {
    Diff d{0, 0.0, ""};
    compare(v, r, rel, abs_tol, "", &d);
    std::string value = d.count ? std::to_string(d.count) + " differences, first " + d.first : "equal";
    report(d.count == 0, name, value, "the Python gateway's", d.worst * (abs_tol > 0 ? abs_tol : rel), abs_tol + rel);
}

// A mutable value as an immutable document (for compare); the caller frees it.
static yyjson_doc* imm(yyjson_mut_val* v) {
    size_t len = 0;
    char* t = yyjson_mut_val_write(v, YYJSON_WRITE_ALLOW_INF_AND_NAN, &len);
    yyjson_doc* d = yyjson_read(t, len, YYJSON_READ_ALLOW_INF_AND_NAN);
    std::free(t);
    return d;
}

// The groups of equal roots ({f, q, real, n}) expanded into one entry per root, [real, f, q], and sorted: roots that one
// root finder makes exactly equal and another one ulp apart (numpy.roots runs on the LAPACK NumPy was built with)
// group differently, and compare here as the same roots.
static void expand_groups(yyjson_mut_doc* d, yyjson_mut_val* roots) {
    yyjson_mut_val* blocks = roots ? yyjson_mut_obj_get(roots, "blocks") : nullptr;
    if (blocks == nullptr || !yyjson_mut_is_arr(blocks)) return;
    size_t i, n;
    yyjson_mut_val* b;
    yyjson_mut_arr_foreach(blocks, i, n, b) {
        for (const char* key : {"poles", "zeros"}) {
            yyjson_mut_val* g = yyjson_mut_obj_get(b, key);
            if (g == nullptr || !yyjson_mut_is_arr(g)) continue;
            std::vector<std::array<double, 3>> items;
            size_t j, m;
            yyjson_mut_val* e;
            yyjson_mut_arr_foreach(g, j, m, e) {
                yyjson_mut_val* fv = yyjson_mut_obj_get(e, "f");
                yyjson_mut_val* qv = yyjson_mut_obj_get(e, "q");
                double f = fv && yyjson_mut_is_num(fv) ? yyjson_mut_get_num(fv) : HUGE_VAL;
                double q = qv && yyjson_mut_is_num(qv) ? yyjson_mut_get_num(qv) : NAN;
                double real = yyjson_mut_get_bool(yyjson_mut_obj_get(e, "real")) ? 1.0 : 0.0;
                int64_t cnt = yyjson_mut_get_sint(yyjson_mut_obj_get(e, "n"));
                for (int64_t c = 0; c < cnt; ++c) items.push_back({real, f, q});
            }
            std::sort(items.begin(), items.end(), [](const std::array<double, 3>& x, const std::array<double, 3>& y) {
                if (x[0] != y[0]) return x[0] < y[0];
                if (x[1] != y[1]) return x[1] < y[1];
                double qx = std::isnan(x[2]) ? -1 : x[2], qy = std::isnan(y[2]) ? -1 : y[2];
                return qx < qy;
            });
            yyjson_mut_val* out = yyjson_mut_arr(d);
            for (const auto& it : items) {
                yyjson_mut_val* e2 = yyjson_mut_arr(d);
                yyjson_mut_arr_add_real(d, e2, it[0]);
                yyjson_mut_arr_add_real(d, e2, it[1]);
                yyjson_mut_arr_append(e2, std::isnan(it[2]) ? yyjson_mut_null(d) : yyjson_mut_real(d, it[2]));
                yyjson_mut_arr_append(out, e2);
            }
            yyjson_mut_obj_put(b, yyjson_mut_strcpy(d, key), out);
        }
    }
}

// Compare two root objects (genfilter.roots) with their groups expanded.
static void check_roots(const std::string& name, yyjson_val* v, yyjson_val* r, double rel, double abs_tol) {
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_mut_val* mv = jcopy_imm(d, v);
    yyjson_mut_val* mr = jcopy_imm(d, r);
    expand_groups(d, mv);
    expand_groups(d, mr);
    yyjson_doc* a = imm(mv);
    yyjson_doc* b = imm(mr);
    check_json(name, yyjson_doc_get_root(a), yyjson_doc_get_root(b), rel, abs_tol);
    yyjson_doc_free(a);
    yyjson_doc_free(b);
    yyjson_mut_doc_free(d);
}

static yyjson_doc* read_file(const std::string& path) {
    std::ifstream f(path, std::ios::binary);
    if (!f) return nullptr;
    std::stringstream ss;
    ss << f.rdbuf();
    std::string s = ss.str();
    return yyjson_read(s.data(), s.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
}

static double jn(yyjson_val* o, const char* k) {
    yyjson_val* v = yyjson_obj_get(o, k);
    return v && yyjson_is_num(v) ? yyjson_get_num(v) : NAN;
}

static std::string block_label(yyjson_val* blocks) {
    std::string s = short_text(blocks);
    return s.size() > 70 ? s.substr(0, 67) + "..." : s;
}

// ---- 1. designs -------------------------------------------------------------------------------------------------------------

static yyjson_mut_val* rows_json(yyjson_mut_doc* d, const std::vector<GfRow>& rows) {
    yyjson_mut_val* a = yyjson_mut_arr(d);
    for (const GfRow& r : rows) {
        yyjson_mut_val* e = yyjson_mut_arr(d);
        for (double x : r) yyjson_mut_arr_add_real(d, e, x);
        yyjson_mut_arr_append(a, e);
    }
    return a;
}

static yyjson_mut_val* nums_json(yyjson_mut_doc* d, const std::vector<double>& v) {
    yyjson_mut_val* a = yyjson_mut_arr(d);
    for (double x : v) yyjson_mut_arr_add_real(d, a, x);
    return a;
}

static void design_checks(yyjson_val* designs) {
    std::printf("1. The generator filters' designs against genfilter.design\n");
    size_t i, n;
    yyjson_val* rec;
    yyjson_arr_foreach(designs, i, n, rec) {
        double fs = jn(rec, "fs");
        GfDesign d;
        gfd_design_json(yyjson_obj_get(rec, "blocks_in"), fs, &d);
        std::string name = "design " + std::to_string(i) + " " + block_label(yyjson_obj_get(rec, "blocks_in")) + " at " +
                           gfd_fmt_g(fs) + " Hz";
        // the structure: everything but the coefficients, exactly
        yyjson_mut_doc* md = yyjson_mut_doc_new(nullptr);
        yyjson_mut_val* o = yyjson_mut_obj(md);
        yyjson_mut_obj_add_bool(md, o, "ok", d.ok);
        yyjson_mut_val* pr = yyjson_mut_arr(md);
        for (const std::string& p : d.problems) yyjson_mut_arr_add_strcpy(md, pr, p.c_str());
        yyjson_mut_obj_add_val(md, o, "problems", pr);
        yyjson_mut_obj_add_strcpy(md, o, "summary", d.summary.c_str());
        yyjson_mut_obj_add_val(md, o, "blocks", gfd_blocks_json(md, d.blocks));
        yyjson_mut_obj_add_int(md, o, "sections", d.sections);
        yyjson_mut_obj_add_int(md, o, "parallel", d.parallel);
        yyjson_mut_obj_add_int(md, o, "length", d.length);
        yyjson_mut_obj_add_real(md, o, "delay_ms", d.delay_ms);
        yyjson_mut_obj_add_bool(md, o, "streaming_ok", d.streaming_ok);
        yyjson_mut_val* sb = yyjson_mut_arr(md);
        for (int b : d.sos_block) yyjson_mut_arr_add_int(md, sb, b);
        yyjson_mut_obj_add_val(md, o, "sos_block", sb);
        yyjson_mut_obj_add_int(md, o, "par_block", d.par_block);
        yyjson_mut_obj_add_bool(md, o, "active", gfd_active(d));
        yyjson_mut_doc* rd = yyjson_mut_doc_new(nullptr);  // the same fields of the reference
        yyjson_mut_val* ro = yyjson_mut_obj(rd);
        const char* keys[] = {"ok", "problems", "summary", "blocks", "sections", "parallel", "length", "delay_ms",
                              "streaming_ok", "sos_block", "par_block", "active"};
        for (const char* k : keys) yyjson_mut_obj_add_val(rd, ro, k, jcopy_imm(rd, yyjson_obj_get(rec, k)));
        yyjson_doc* a = imm(o);
        yyjson_doc* b = imm(ro);
        check_json(name + ": structure", yyjson_doc_get_root(a), yyjson_doc_get_root(b), 0.0, 1e-12);
        yyjson_doc_free(a);
        yyjson_doc_free(b);
        yyjson_mut_doc_free(rd);
        // the coefficients: sections and the parallel group within 1e-8 relative (the corners found by Brent's method
        // agree to their tolerance, 1e-10 of the corner), the taps within 1e-12
        yyjson_mut_val* co = yyjson_mut_obj(md);
        yyjson_mut_obj_add_val(md, co, "sos", rows_json(md, d.sos));
        yyjson_mut_obj_add_val(md, co, "par", rows_json(md, d.par));
        yyjson_doc* c = imm(co);
        Diff df{0, 0.0, ""};
        compare(yyjson_obj_get(yyjson_doc_get_root(c), "sos"), yyjson_obj_get(rec, "sos"), 1e-8, 1e-13, "sos", &df);
        compare(yyjson_obj_get(yyjson_doc_get_root(c), "par"), yyjson_obj_get(rec, "par"), 1e-8, 1e-13, "par", &df);
        report(df.count == 0, name + ": sections", df.count ? df.first : "equal", "SciPy's", df.worst * 1e-8, 1e-8);
        yyjson_doc_free(c);
        yyjson_mut_val* tj = nums_json(md, d.taps);
        yyjson_doc* t = imm(tj);
        check_json(name + ": FIR taps", yyjson_doc_get_root(t), yyjson_obj_get(rec, "taps"), 1e-9, 1e-12);
        yyjson_doc_free(t);
        if (gfd_active(d) && yyjson_obj_get(rec, "plots") != nullptr) {
            // the response at five frequencies
            std::vector<double> f;
            yyjson_val* rf = yyjson_obj_get(rec, "response_f");
            for (size_t k = 0; k < yyjson_arr_size(rf); ++k) f.push_back(yyjson_get_num(yyjson_arr_get(rf, k)));
            std::vector<GfComplex> h = gfd_response(d, f);
            double worst = 0;
            for (size_t k = 0; k < h.size(); ++k) {
                yyjson_val* hr = yyjson_arr_get(yyjson_obj_get(rec, "response"), k);
                GfComplex ref(yyjson_get_num(yyjson_arr_get(hr, 0)), yyjson_get_num(yyjson_arr_get(hr, 1)));
                worst = std::max(worst, std::abs(h[k] - ref) / std::max(std::abs(ref), 1e-6));
            }
            check_num(name + ": response at 5 frequencies, largest |H - H_ref| / |H_ref|", worst, 0.0, 1e-8);
            // the plots, each value rounded to six digits by both
            GfPlots pl;
            gfd_plots(d, &pl);
            yyjson_mut_val* po = yyjson_mut_obj(md);
            gfd_plots_into(md, po, pl);
            yyjson_doc* p = imm(po);
            check_json(name + ": plots", yyjson_doc_get_root(p), yyjson_obj_get(rec, "plots"), 2e-5, 1e-6);
            yyjson_doc_free(p);
            // the poles and zeros
            GfRoots rt;
            gfd_roots(d, &rt);
            yyjson_doc* r = imm(gfd_roots_json(md, rt));
            check_roots(name + ": poles and zeros", yyjson_doc_get_root(r), yyjson_obj_get(rec, "roots"), 1e-6, 1e-7);
            yyjson_doc_free(r);
            // the rows of code 93 and the tap groups of code 94
            yyjson_mut_val* rows = yyjson_mut_arr(md);
            for (const auto& row : gfd_rows(d)) {
                yyjson_mut_val* e = yyjson_mut_arr(md);
                for (double x : row) yyjson_mut_arr_add_real(md, e, x);
                yyjson_mut_arr_append(rows, e);
            }
            yyjson_mut_val* groups = yyjson_mut_arr(md);
            for (const GfTapGroup& g : gfd_tap_groups(d)) {
                yyjson_mut_val* e = yyjson_mut_arr(md);
                yyjson_mut_arr_add_int(md, e, g.first);
                yyjson_mut_val* tv = yyjson_mut_arr(md);
                for (double x : g.taps) yyjson_mut_arr_add_real(md, tv, x);
                yyjson_mut_arr_append(e, tv);
                yyjson_mut_arr_append(groups, e);
            }
            yyjson_doc* rr = imm(rows);
            yyjson_doc* gg = imm(groups);
            Diff dr{0, 0.0, ""};
            compare(yyjson_doc_get_root(rr), yyjson_obj_get(rec, "rows"), 1e-8, 1e-13, "rows", &dr);
            compare(yyjson_doc_get_root(gg), yyjson_obj_get(rec, "tap_groups"), 1e-9, 1e-12, "tap_groups", &dr);
            report(dr.count == 0, name + ": rows of code 93 and tap groups of code 94", dr.count ? dr.first : "equal",
                   "genfilter.rows, tap_groups", dr.worst * 1e-8, 1e-8);
            yyjson_doc_free(rr);
            yyjson_doc_free(gg);
        }
        yyjson_mut_doc_free(md);
    }
}

// ---- 2. the pieces ----------------------------------------------------------------------------------------------------------

static void piece_checks(yyjson_val* pc) {
    std::printf("2. The pieces of SciPy and of the input filter\n");
    size_t i, n;
    yyjson_val* e;
    yyjson_arr_foreach(yyjson_obj_get(pc, "bessel"), i, n, e) {
        int order = static_cast<int>(jn(e, "n"));
        std::vector<GfComplex> p;
        double k;
        gfd_besselap_mag(order, &p, &k);
        yyjson_val* rp = yyjson_obj_get(e, "p");
        double worst = 0;
        bool same = p.size() == yyjson_arr_size(rp);
        for (size_t j = 0; same && j < p.size(); ++j) {
            yyjson_val* v = yyjson_arr_get(rp, j);
            GfComplex ref(yyjson_get_num(yyjson_arr_get(v, 0)), yyjson_get_num(yyjson_arr_get(v, 1)));
            worst = std::max(worst, std::abs(p[j] - ref) / std::abs(ref));
        }
        check_num("besselap(" + std::to_string(order) + ", norm=\"mag\"): poles in order, largest relative error",
                  same ? worst : 1.0, 0.0, 1e-12);
        check_num("besselap(" + std::to_string(order) + ", norm=\"mag\"): gain, relative error", std::fabs(k / jn(e, "k") - 1),
                  0.0, 1e-11);
    }
    yyjson_arr_foreach(yyjson_obj_get(pc, "butter"), i, n, e) {
        int order = static_cast<int>(jn(e, "n"));
        std::vector<GfComplex> p;
        gfd_buttap(order, &p);
        double worst = 0;
        for (size_t j = 0; j < p.size(); ++j) {
            yyjson_val* v = yyjson_arr_get(yyjson_obj_get(e, "p"), j);
            worst = std::max(worst, std::abs(p[j] - GfComplex(yyjson_get_num(yyjson_arr_get(v, 0)),
                                                              yyjson_get_num(yyjson_arr_get(v, 1)))));
        }
        check_num("buttap(" + std::to_string(order) + "): poles in order, largest error", worst, 0.0, 1e-15);
    }
    yyjson_arr_foreach(yyjson_obj_get(pc, "iir"), i, n, e) {
        bool bessel = yyjson_get_bool(yyjson_obj_get(e, "bessel")), hp = yyjson_get_bool(yyjson_obj_get(e, "highpass"));
        int order = static_cast<int>(jn(e, "n"));
        std::vector<GfRow> sos = gfd_iir_sos(bessel, hp, order, jn(e, "fc"), jn(e, "fs"));
        yyjson_mut_doc* md = yyjson_mut_doc_new(nullptr);
        yyjson_doc* a = imm(rows_json(md, sos));
        std::string name = std::string(bessel ? "bessel" : "butter") + "(" + std::to_string(order) + ", " +
                           gfd_fmt_g(jn(e, "fc")) + ", " + (hp ? "highpass" : "lowpass") + ", fs=" + gfd_fmt_g(jn(e, "fs")) +
                           ", output=\"sos\")";
        check_json(name, yyjson_doc_get_root(a), yyjson_obj_get(e, "sos"), 1e-9, 1e-14);
        yyjson_doc_free(a);
        yyjson_mut_doc_free(md);
    }
    yyjson_arr_foreach(yyjson_obj_get(pc, "step"), i, n, e) {
        std::vector<GfRow> rows = gfd_step_invariant_bessel(static_cast<int>(jn(e, "n")), jn(e, "fa"), jn(e, "fs"));
        yyjson_mut_doc* md = yyjson_mut_doc_new(nullptr);
        yyjson_doc* a = imm(rows_json(md, rows));
        check_json("step_invariant_bessel(" + gfd_fmt_g(jn(e, "n")) + ", " + gfd_fmt_g(jn(e, "fa")) + ", " +
                       gfd_fmt_g(jn(e, "fs")) + ")",
                   yyjson_doc_get_root(a), yyjson_obj_get(e, "rows"), 1e-10, 1e-15);
        yyjson_doc_free(a);
        yyjson_mut_doc_free(md);
    }
    yyjson_arr_foreach(yyjson_obj_get(pc, "sigma"), i, n, e) {
        double s = gfd_gaussian_sigma(jn(e, "fc"), jn(e, "fs"));
        yyjson_val* r = yyjson_obj_get(e, "sigma");
        double ref = r && yyjson_is_num(r) ? yyjson_get_num(r) : NAN;
        check_num("gaussian_sigma(" + gfd_fmt_g(jn(e, "fc")) + ", " + gfd_fmt_g(jn(e, "fs")) + ") (NaN: none)", s, ref, 1e-10);
    }
    yyjson_arr_foreach(yyjson_obj_get(pc, "roots"), i, n, e) {
        yyjson_val* c = yyjson_obj_get(e, "c");
        std::vector<double> cv;
        for (size_t j = 0; j < yyjson_arr_size(c); ++j) cv.push_back(yyjson_get_num(yyjson_arr_get(c, j)));
        std::vector<GfComplex> r = gfd_poly_roots(cv.data(), static_cast<int>(cv.size()));
        yyjson_val* rr = yyjson_obj_get(e, "roots");
        double worst = r.size() == yyjson_arr_size(rr) ? 0.0 : 1.0;
        for (size_t j = 0; j < r.size() && j < yyjson_arr_size(rr); ++j) {
            yyjson_val* v = yyjson_arr_get(rr, j);
            GfComplex ref(yyjson_get_num(yyjson_arr_get(v, 0)), yyjson_get_num(yyjson_arr_get(v, 1)));
            worst = std::max(worst, std::abs(r[j] - ref) / std::max(1.0, std::abs(ref)));
        }
        check_num("numpy.roots(" + short_text(c) + "): roots in order, largest error", worst, 0.0, 1e-12);
    }
    yyjson_arr_foreach(yyjson_obj_get(pc, "snap"), i, n, e) {
        yyjson_val* fv = yyjson_obj_get(e, "freq");
        double fr = fv && yyjson_is_num(fv) ? yyjson_get_num(fv) : NAN;
        int64_t bin;
        double f = gen_snap_to_fft_bin(fr, jn(e, "fs"), jn(e, "nfft"), &bin);
        yyjson_val* rb = yyjson_obj_get(e, "bin");
        double ref_bin = rb && yyjson_is_num(rb) ? yyjson_get_num(rb) : -1;
        yyjson_val* rf = yyjson_obj_get(e, "f");
        double ref_f = rf && yyjson_is_num(rf) ? yyjson_get_num(rf) : NAN;
        std::string name = "snap_to_fft_bin(" + gfd_fmt_g(fr) + ", " + gfd_fmt_g(jn(e, "fs")) + ", " + gfd_fmt_g(jn(e, "nfft")) + ")";
        check_num(name + ": frequency", f, ref_f, 1e-9);
        check_num(name + ": bin (-1: none)", static_cast<double>(bin), ref_bin, 0);
    }
    yyjson_arr_foreach(yyjson_obj_get(pc, "cookbook"), i, n, e) {
        std::string kind = yyjson_get_str(yyjson_obj_get(e, "kind"));
        GfRow row = gfd_cookbook(kind.c_str(), 2500.0, 3.0, 9.0, 48000.0);
        double worst = 0;
        for (int j = 0; j < 6; ++j)
            worst = std::max(worst, std::fabs(row[j] - yyjson_get_num(yyjson_arr_get(yyjson_obj_get(e, "row"), j))));
        check_num("cookbook(" + kind + ", 2500 Hz, Q 3, +9 dB, 48 kHz): largest error", worst, 0.0, 1e-14);
    }
    yyjson_arr_foreach(yyjson_obj_get(pc, "fir"), i, n, e) {
        std::vector<std::array<double, 2>> pts = {{100.0, 0.0}, {10000.0, -6.0}};
        std::vector<double> t = gfd_response_fir(pts, 31, 48000.0);
        yyjson_val* rt = yyjson_obj_get(e, "taps_out");
        double worst = t.size() == yyjson_arr_size(rt) ? 0.0 : 1.0;
        for (size_t j = 0; j < t.size() && j < yyjson_arr_size(rt); ++j)
            worst = std::max(worst, std::fabs(t[j] - yyjson_get_num(yyjson_arr_get(rt, j))));
        check_num("response_fir([[100, 0], [10000, -6]], 31, 48 kHz): largest error", worst, 0.0, 1e-13);
    }
}

// ---- 3. the commands' arguments ---------------------------------------------------------------------------------------------

static yyjson_mut_val* args_json(yyjson_mut_doc* d, const GenCommandArgs& a) {
    yyjson_mut_val* o = yyjson_mut_obj(d);
    yyjson_mut_obj_add_val(d, o, "args", nums_json(d, a.args));
    yyjson_mut_val* ia = yyjson_mut_arr(d);
    for (int64_t x : a.iargs) yyjson_mut_arr_add_sint(d, ia, x);
    yyjson_mut_obj_add_val(d, o, "iargs", ia);
    yyjson_mut_obj_add_strcpy(d, o, "text", a.text.c_str());
    return o;
}

static GenSource source_of(yyjson_val* s) {
    GenSource g{};
    auto num = [&](const char* k) { return jn(s, k); };
    auto in = [&](const char* k) { return static_cast<int64_t>(jn(s, k)); };
    g.kind = yyjson_get_str(yyjson_obj_get(s, "kind"));
    g.sub = in("sub"), g.freq = num("freq"), g.freq2 = num("freq2"), g.level_db = num("level_db"), g.value = num("value");
    g.duty = num("duty"), g.phase_deg = num("phase_deg"), g.seed = in("seed"), g.period = in("period"), g.order = in("order");
    g.length = num("length"), g.fade_ms = num("fade_ms"), g.repeat = num("repeat"), g.ramp_ms = num("ramp_ms");
    yyjson_val* tl = yyjson_obj_get(s, "tones");
    for (size_t k = 0; k < yyjson_arr_size(tl); ++k) {
        yyjson_val* t = yyjson_arr_get(tl, k);
        g.tones.push_back({yyjson_get_num(yyjson_arr_get(t, 0)), yyjson_get_num(yyjson_arr_get(t, 1))});
    }
    g.channels = in("channels"), g.gain_db = num("gain_db"), g.input = in("input"), g.demod = in("demod");
    g.scale = num("scale"), g.offset = num("offset");
    return g;
}

static void argument_checks(yyjson_val* root) {
    std::printf("3. The commands' arguments\n");
    size_t i, n;
    yyjson_val* e;
    yyjson_arr_foreach(yyjson_obj_get(root, "sources"), i, n, e) {
        yyjson_val* s = yyjson_obj_get(e, "source");
        GenCommandArgs a = gen_source_command(source_of(s));
        yyjson_mut_doc* md = yyjson_mut_doc_new(nullptr);
        yyjson_doc* d = imm(args_json(md, a));
        yyjson_mut_val* ro = yyjson_mut_obj(md);
        yyjson_mut_obj_add_val(md, ro, "args", jcopy_imm(md, yyjson_obj_get(e, "args")));
        yyjson_mut_obj_add_val(md, ro, "iargs", jcopy_imm(md, yyjson_obj_get(e, "iargs")));
        yyjson_mut_obj_add_val(md, ro, "text", jcopy_imm(md, yyjson_obj_get(e, "text")));
        yyjson_doc* r = imm(ro);
        check_json(std::string("code 40 for a ") + yyjson_get_str(yyjson_obj_get(s, "kind")) + " source (" +
                       std::to_string(i) + ")",
                   yyjson_doc_get_root(d), yyjson_doc_get_root(r), 1e-15, 0.0);
        yyjson_doc_free(d);
        yyjson_doc_free(r);
        yyjson_mut_doc_free(md);
    }
    yyjson_arr_foreach(yyjson_obj_get(root, "tones"), i, n, e) {
        yyjson_val* t = yyjson_obj_get(e, "tone");
        GenTone g{};
        g.freq_hz = jn(t, "freq_hz"), g.dbfs = jn(t, "dbfs"), g.phase_deg = jn(t, "phase_deg");
        g.channels = static_cast<int64_t>(jn(t, "channels"));
        GenCommandArgs a = gen_tone_command(g);
        for (int k = 0; k < 3; ++k)
            check_num("code 20: args[" + std::to_string(k) + "]", a.args[k],
                      yyjson_get_num(yyjson_arr_get(yyjson_obj_get(e, "args"), k)), 0.0);
        check_num("code 20: iargs[0]", static_cast<double>(a.iargs[0]),
                  yyjson_get_num(yyjson_arr_get(yyjson_obj_get(e, "iargs"), 0)), 0.0);
    }
    yyjson_arr_foreach(yyjson_obj_get(root, "pass"), i, n, e) {
        GenPass p{};
        p.margin_ms = jn(e, "margin_ms"), p.latency_ms = jn(e, "latency_ms"), p.gain_limit_db = jn(e, "gain_limit_db");
        GenCommandArgs a = gen_pass_command(p);
        for (int k = 0; k < 3; ++k)
            check_num("code 44: args[" + std::to_string(k) + "]", a.args[k],
                      yyjson_get_num(yyjson_arr_get(yyjson_obj_get(e, "args"), k)), 0.0);
    }
}

// ---- 4. page messages ---------------------------------------------------------------------------------------------------------

struct SentCommand {
    uint32_t code, target;
    std::vector<double> args;
    std::vector<int64_t> iargs;
    std::string text;
};

static std::mutex g_hook_mu;
static std::vector<SentCommand> g_sent;
static std::map<uint32_t, int> g_refuse;
static double g_bits = 0, g_playing = 0;

// The stand-in for the engine, answering as gen_reference.py's.
static void stand_in(uint32_t code, uint32_t target, const std::vector<double>& args, const std::vector<int64_t>& iargs,
                     const char* text, CmdResult* out) {
    std::lock_guard<std::mutex> lk(g_hook_mu);
    g_sent.push_back(SentCommand{code, target, args, iargs, text});
    out->status = CS_DONE;
    out->result_code = 0;
    std::snprintf(out->reply, sizeof(out->reply), "ok");
    auto it = g_refuse.find(code);
    if (it != g_refuse.end()) {
        out->result_code = it->second;
        for (double& r : out->results) r = 0.0;
        std::snprintf(out->reply, sizeof(out->reply), "a streaming source plays");
        return;
    }
    if (code == CMD_SOURCE_STATUS) {
        double r[4] = {g_playing, 0.0, g_bits, 0.0};
        std::memcpy(out->results, r, sizeof(r));
    } else if (code == CMD_PASS_STATUS) {
        double r0[4] = {2.0, 960.0, 1000.5, 3.0}, r1[4] = {900.0, 40.0, 30.0, 1.0};
        std::memcpy(out->results, target == 0 ? r0 : r1, sizeof(r0));
    } else {
        double r[4] = {4096.0, args.size() > 1 ? args[1] : 0.0, g_bits, 0.0};
        std::memcpy(out->results, r, sizeof(r));
    }
}

static void set_output(uint32_t generation) {
    std::memset(&G->state, 0, sizeof(G->state));
    G->state.stream_count = 2;
    StreamStatus& o = G->state.streams[1];
    o.in_use = 1;
    o.direction = DIR_RENDER;
    o.sample_rate = 48000;
    o.channels = 2;
    o.generation = generation;
    std::snprintf(o.stream_mapping, sizeof(o.stream_mapping), "scm-out-1");
    std::snprintf(o.device_name, sizeof(o.device_name), "Speakers (stand-in)");
    G->have_state = true;
}

static void settle() {  // wait for the tasks a step spawned, the lock released meanwhile
    for (int k = 0; k < 20000 && (gen_tasks() > 0 || genfilter_tasks() > 0); ++k) {
        gw_unlock();
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
        gw_lock();
    }
}

static std::string norm_time(const std::string& s) {  // HH:MM:SS -> T, as gen_reference.py writes it
    std::string out;
    for (size_t i = 0; i < s.size();) {
        if (i + 8 <= s.size() && isdigit(static_cast<unsigned char>(s[i])) && isdigit(static_cast<unsigned char>(s[i + 1])) &&
            s[i + 2] == ':' && isdigit(static_cast<unsigned char>(s[i + 3])) && isdigit(static_cast<unsigned char>(s[i + 4])) &&
            s[i + 5] == ':' && isdigit(static_cast<unsigned char>(s[i + 6])) && isdigit(static_cast<unsigned char>(s[i + 7]))) {
            out += "T";
            i += 8;
        } else {
            out += s[i++];
        }
    }
    return out;
}

static void compare_commands(const std::string& name, const std::vector<SentCommand>& sent, yyjson_val* ref) {
    size_t nr = yyjson_arr_size(ref);
    std::string first;
    int diffs = 0;
    double worst = 0;
    if (sent.size() != nr) {
        diffs++;
        first = std::to_string(sent.size()) + " commands, the reference " + std::to_string(nr);
    }
    for (size_t k = 0; k < sent.size() && k < nr; ++k) {
        yyjson_val* r = yyjson_arr_get(ref, k);
        const SentCommand& s = sent[k];
        bool same = s.code == yyjson_get_num(yyjson_arr_get(r, 0)) && s.target == yyjson_get_num(yyjson_arr_get(r, 1)) &&
                    s.text == yyjson_get_str(yyjson_arr_get(r, 4));
        yyjson_val* ra = yyjson_arr_get(r, 2);
        yyjson_val* ri = yyjson_arr_get(r, 3);
        same = same && s.args.size() == yyjson_arr_size(ra) && s.iargs.size() == yyjson_arr_size(ri);
        for (size_t j = 0; same && j < s.iargs.size(); ++j)
            same = static_cast<double>(s.iargs[j]) == yyjson_get_num(yyjson_arr_get(ri, j));
        for (size_t j = 0; same && j < s.args.size(); ++j) {
            double rv = yyjson_get_num(yyjson_arr_get(ra, j));
            double err = std::fabs(s.args[j] - rv), tol = 1e-13 + 1e-8 * std::fabs(rv);
            worst = std::max(worst, err / tol);
            if (err > tol) same = false;
        }
        if (!same && diffs++ == 0) {
            char b[160];
            std::snprintf(b, sizeof(b), "command %zu: code %u target %u vs the reference's %s", k, s.code, s.target,
                          short_text(r).c_str());
            first = b;
        }
    }
    std::string value = diffs ? std::to_string(diffs) + " differences, first " + first : std::to_string(sent.size()) + " commands, equal";
    report(diffs == 0, name + ": commands", value, "the Python gateway's", worst * 1e-8, 1e-8);
}

static void message_checks(yyjson_val* steps) {
    std::printf("4. Page messages through gw_handle, with a stand-in for the engine\n");
    gw_lock();
    json_store_init(&G->store);
    gen_init();
    genfilter_init();
    gw_set_command_hook(stand_in);
    genfilter_record_sends(true);
    std::shared_ptr<EngineLink> fake(new EngineLink(), [](EngineLink* e) { delete e; });
    StreamMap* in = new StreamMap();  // an input stream of 48 kHz, as the reference's
    in->rate = 48000;
    in->channels = 2;
    G->engine = fake;
    G->stream = in;
    set_output(1);
    size_t i, n;
    yyjson_val* rec;
    yyjson_arr_foreach(steps, i, n, rec) {
        yyjson_val* step = yyjson_obj_get(rec, "step");
        {
            std::lock_guard<std::mutex> lk(g_hook_mu);
            g_sent.clear();
        }
        genfilter_take_sent();
        G->request_message.clear();
        std::string label;
        yyjson_val* msg = yyjson_obj_get(step, "msg");
        if (msg != nullptr) {
            std::string text = short_text(msg);
            size_t len = 0;
            char* t = yyjson_val_write(msg, YYJSON_WRITE_ALLOW_INF_AND_NAN, &len);
            Msg m;
            if (msg_parse(t, len, &m)) {
                gw_handle(mstr(&m, "type", "").c_str(), &m);
                msg_free(&m);
            }
            std::free(t);
            settle();
            label = text.size() > 90 ? text.substr(0, 87) + "..." : text;
        } else if (yyjson_val* rf = yyjson_obj_get(step, "refuse")) {
            g_refuse.clear();
            size_t k, kn;
            yyjson_val *key, *val;
            yyjson_obj_foreach(rf, k, kn, key, val) {
                g_refuse[static_cast<uint32_t>(std::atoi(yyjson_get_str(key)))] = static_cast<int>(yyjson_get_num(val));
            }
            label = "refuse " + short_text(rf);
        } else {
            std::string c = yyjson_get_str(yyjson_obj_get(step, "call"));
            label = "call " + c;
            if (c == "poll") {
                g_playing = jn(step, "playing");
                g_bits = jn(step, "bits");
                gen_poll();
                settle();
            } else if (c == "output") {
                set_output(static_cast<uint32_t>(jn(step, "generation")));
            } else if (c == "check_genfilters") {
                genfilter_check();
                settle();
            } else if (c == "engine_setup") {
                gen_engine_setup();
            } else if (c == "stop_output") {
                gen_stop_output();
            } else if (c == "engine_lost" || c == "shutdown") {
                if (c == "shutdown") gen_shutdown();
                G->stream = nullptr;  // the core's _disconnect: the streams closed, then the parts told
                G->engine.reset();
                G->have_state = false;
                gen_engine_lost();
                genfilter_engine_lost();
            } else if (c == "reconnect") {
                G->engine = fake;
                G->stream = in;
                set_output(static_cast<uint32_t>(jn(step, "generation")));
            }
        }
        std::string name = "step " + std::to_string(i) + " (" + label + ")";
        std::vector<SentCommand> sent;
        {
            std::lock_guard<std::mutex> lk(g_hook_mu);
            sent = g_sent;
        }
        compare_commands(name, sent, yyjson_obj_get(rec, "commands"));
        // the messages to pages
        std::vector<std::string> pages = genfilter_take_sent();
        yyjson_val* rp = yyjson_obj_get(rec, "pages");
        if (pages.size() != yyjson_arr_size(rp) || !pages.empty()) {
            if (pages.size() != yyjson_arr_size(rp)) {
                report(false, name + ": messages to pages", std::to_string(pages.size()), std::to_string(yyjson_arr_size(rp)),
                       1, 0);
            } else {
                for (size_t k = 0; k < pages.size(); ++k) {
                    yyjson_doc* pd = yyjson_read(pages[k].data(), pages[k].size(), YYJSON_READ_ALLOW_INF_AND_NAN);
                    yyjson_val* pv = yyjson_doc_get_root(pd);
                    yyjson_val* pr = yyjson_arr_get(rp, k);
                    std::string pname = name + ": message to the page " + std::to_string(k);
                    if (yyjson_obj_get(pr, "roots") != nullptr) {  // a view: its roots with their groups expanded
                        yyjson_mut_doc* md2 = yyjson_mut_doc_new(nullptr);
                        yyjson_mut_val* a = jcopy_imm(md2, pv);
                        yyjson_mut_val* b = jcopy_imm(md2, pr);
                        expand_groups(md2, yyjson_mut_obj_get(a, "roots"));
                        expand_groups(md2, yyjson_mut_obj_get(b, "roots"));
                        yyjson_doc* ia = imm(a);
                        yyjson_doc* ib = imm(b);
                        check_json(pname, yyjson_doc_get_root(ia), yyjson_doc_get_root(ib), 2e-5, 1e-6);
                        yyjson_doc_free(ia);
                        yyjson_doc_free(ib);
                        yyjson_mut_doc_free(md2);
                    } else {
                        check_json(pname, pv, pr, 2e-5, 1e-6);
                    }
                    yyjson_doc_free(pd);
                }
            }
        }
        // the state's fields
        yyjson_mut_doc* md = yyjson_mut_doc_new(nullptr);
        yyjson_mut_val* st = yyjson_mut_obj(md);
        gen_state(md, st);
        genfilter_state(md, st);
        yyjson_doc* sd = imm(st);
        yyjson_val* fields = yyjson_obj_get(rec, "fields");
        const char* keys[] = {"tone", "tones", "sources", "passthrough", "fra_out", "generator"};
        for (const char* k : keys)
            check_json(name + ": state field " + k, yyjson_obj_get(yyjson_doc_get_root(sd), k), yyjson_obj_get(fields, k),
                       1e-9, 1e-12);
        yyjson_doc_free(sd);
        yyjson_mut_doc_free(md);
        check_text(name + ": request_message", norm_time(G->request_message), yyjson_get_str(yyjson_obj_get(rec, "request_message")));
        check_text(name + ": counters_message", norm_time(G->counters_message),
                   yyjson_get_str(yyjson_obj_get(rec, "counters_message")));
        check_text(name + ": input_message", G->input_message, yyjson_get_str(yyjson_obj_get(rec, "input_message")));
        check_text(name + ": output_message", G->output_message, yyjson_get_str(yyjson_obj_get(rec, "output_message")));
        check_text(name + ": FRA warning for outputs 1 and 2", gen_fra_warning(3), yyjson_get_str(yyjson_obj_get(rec, "fra_warning")));
    }
    gw_set_command_hook(nullptr);
    genfilter_record_sends(false);
    G->engine.reset();
    G->stream = nullptr;
    G->have_state = false;
    gw_unlock();
    delete in;
}

// 6. The note of other signals on a measurement's outputs (gen_shared_sentence; ui_audit.md, GEN-23 and SWP-21): the
// Generator page's names for its rows, one clause for outputs that carry the same signals, "them" for more than one.
static void shared_sentence_checks() {
    std::printf("6. The note of other signals on a measurement's outputs\n");
    check_text("tone 1 by its row's name", gen_slot_label("tone 1"), "the tone generator");
    check_text("tone 3 by its row's name", gen_slot_label("tone 3"), "Tone 3");
    check_text("source 2 by its row's name", gen_slot_label("source 2"), "Source 2");
    check_text("source 7, input 1's pass-through slot", gen_slot_label("source 7"), "input 1");
    check_text("source 8, input 2's pass-through slot", gen_slot_label("source 8"), "input 2");
    check_text("a name of another form, as it is", gen_slot_label("source x"), "source x");
    check_text("nothing shared: no note", gen_shared_sentence({}, "the response contains"), "");
    check_text("one signal on one output", gen_shared_sentence({{1, {"tone 1"}}}, "the response contains"),
               "Output 1 also plays the tone generator: the response contains it.");
    check_text("one signal on two outputs, listed out of order",
               gen_shared_sentence({{2, {"source 5"}}, {1, {"source 5"}}}, "the response contains"),
               "Outputs 1 and 2 also play Source 5: the response contains it.");
    check_text("three outputs, two clauses",
               gen_shared_sentence({{1, {"tone 2", "source 7"}}, {2, {"tone 2"}}, {3, {"tone 2", "source 7"}}},
                                   "the response contains"),
               "Outputs 1 and 3 also play Tone 2 and input 1; output 2 also plays Tone 2: the response contains them.");
    check_text("the Impedance page's words",
               gen_shared_sentence({{1, {"source 2"}}}, "the impedance measured includes"),
               "Output 1 also plays Source 2: the impedance measured includes it.");
}

// 5. Reset counters and the input frames the gateway's own reader missed (the main page's readout, missed_frames): a
// reset of the input's counters that the engine takes starts that count again at 0, so that the main page's warning
// of them goes with Reset counters (ui_audit.md, MAIN-3); a refused reset, or one of the output alone, leaves it.
static void missed_frames_checks() {
    std::printf("5. Reset counters and the frames the gateway's reader missed\n");
    gw_lock();
    gw_set_command_hook(stand_in);
    std::shared_ptr<EngineLink> fake(new EngineLink(), [](EngineLink* e) { delete e; });
    G->engine = fake;
    auto reset = [](const char* streams) {
        const std::string t = std::string("{\"type\":\"counters\",\"action\":\"reset\",\"streams\":\"") + streams + "\"}";
        Msg m;
        if (msg_parse(t.c_str(), t.size(), &m)) {
            gw_handle("counters", &m);
            msg_free(&m);
        }
        settle();
    };
    g_refuse.clear();
    G->reader.missed_total = 1234;
    reset("output");
    check_num("Reset counters of the output: the input's missed frames kept", static_cast<double>(G->reader.missed_total),
              1234, 0);
    g_refuse[CMD_COUNTERS_RESET] = 1;
    reset("input");
    check_num("a reset of the input that the engine refuses: kept", static_cast<double>(G->reader.missed_total), 1234, 0);
    g_refuse.clear();
    reset("input");
    check_num("a reset of the input: started again at 0", static_cast<double>(G->reader.missed_total), 0, 0);
    G->reader.missed_total = 99;
    reset("both");
    check_num("a reset of both streams: started again at 0", static_cast<double>(G->reader.missed_total), 0, 0);
    check_text("its reply as before", norm_time(G->counters_message), "input and output counters reset at T");
    gw_set_command_hook(nullptr);
    G->engine.reset();
    gw_unlock();
}

// 7. The input's runs of exact zeros (engine event 25; framework_plan.md, Section 77): the tally counts the events that
// mark a run passing 10 frames (arg1 0) for the input stream now open, keeps the channel (1-based) and length of the
// last run that ended, leaves out another slot, starts again with another generation, and goes back to zero with the
// input's counters; the state message carries it as the input's counters.zero_runs and zero_run_last.
static void zero_run_checks() {
    std::printf("7. The input's runs of exact zeros\n");
    auto ev = [](uint32_t stream, uint64_t channel, uint64_t length) {
        EventData e = {};
        e.code = EV_ZERO_RUN;
        e.stream = stream;
        e.index = 1000;
        e.arg0 = channel;
        e.arg1 = length;
        return e;
    };
    ZeroRunTally t;
    zero_runs_take(&t, ev(0, 2, 0), 0, 7);
    zero_runs_take(&t, ev(0, 2, 48), 0, 7);
    zero_runs_take(&t, ev(1, 0, 0), 0, 7);  // another slot: left out
    EventData gap = ev(0, 0, 0);
    gap.code = EV_GAP;                      // another event: left out
    zero_runs_take(&t, gap, 0, 7);
    check_num("one run counted for the input slot", static_cast<double>(t.count), 1, 0);
    check_num("its channel, 1-based (input 3)", static_cast<double>(t.last_channel), 3, 0);
    check_num("its length (frames)", static_cast<double>(t.last_frames), 48, 0);
    zero_runs_take(&t, ev(0, 0, 0), 0, 8);  // the input reopened: a new generation
    check_num("another generation starts the tally again (count)", static_cast<double>(t.count), 1, 0);
    check_num("  and forgets the last run's length", static_cast<double>(t.last_frames), 0, 0);

    gw_lock();
    std::memset(&G->state, 0, sizeof(G->state));
    G->state.stream_count = 1;
    StreamStatus& in = G->state.streams[0];
    in.in_use = 1;
    in.direction = DIR_CAPTURE;
    in.sample_rate = 192000;
    in.channels = 6;
    in.generation = 4;
    std::snprintf(in.stream_mapping, sizeof(in.stream_mapping), "scm-in-0");
    std::snprintf(in.device_name, sizeof(in.device_name), "Interface (stand-in)");
    G->have_state = true;
    G->zero_runs = ZeroRunTally{};
    zero_runs_take(&G->zero_runs, ev(0, 2, 0), 0, 4);
    zero_runs_take(&G->zero_runs, ev(0, 2, 72), 0, 4);
    zero_runs_take(&G->zero_runs, ev(0, 0, 0), 0, 4);
    const std::string s = gw_state_message();
    yyjson_doc* d = yyjson_read(s.data(), s.size(), 0);
    yyjson_val* input = d ? yyjson_obj_get(yyjson_doc_get_root(d), "input") : nullptr;
    yyjson_val* counters = input ? yyjson_obj_get(input, "counters") : nullptr;
    yyjson_val* last = input ? yyjson_obj_get(input, "zero_run_last") : nullptr;
    check_num("state: input.counters.zero_runs", counters ? yyjson_get_num(yyjson_obj_get(counters, "zero_runs")) : -1, 2, 0);
    check_num("state: input.zero_run_last.channel", last ? yyjson_get_num(yyjson_obj_get(last, "channel")) : -1, 3, 0);
    check_num("state: input.zero_run_last.frames", last ? yyjson_get_num(yyjson_obj_get(last, "frames")) : -1, 72, 0);
    yyjson_doc_free(d);

    gw_set_command_hook(stand_in);
    std::shared_ptr<EngineLink> fake(new EngineLink(), [](EngineLink* e) { delete e; });
    G->engine = fake;
    auto reset = [](const char* streams) {
        const std::string m_text = std::string("{\"type\":\"counters\",\"action\":\"reset\",\"streams\":\"") + streams + "\"}";
        Msg m;
        if (msg_parse(m_text.c_str(), m_text.size(), &m)) {
            gw_handle("counters", &m);
            msg_free(&m);
        }
        settle();
    };
    g_refuse.clear();
    reset("output");
    check_num("Reset counters of the output: the input's zero runs kept", static_cast<double>(G->zero_runs.count), 2, 0);
    reset("input");
    check_num("a reset of the input: its zero runs back to 0", static_cast<double>(G->zero_runs.count), 0, 0);
    check_num("  and the last run forgotten", static_cast<double>(G->zero_runs.last_channel), 0, 0);
    gw_set_command_hook(nullptr);
    G->engine.reset();
    G->have_state = false;
    gw_unlock();
}

// ---- 8. RACE-5: commands that got no answer in time ----------------------------------------------------------------------

static bool g_late = false;      // tone and source commands get no answer in time
static bool g_lost = false;      // source commands' answers are lost to later commands (RACE-12)
static double g_late_tones = 0;  // code 43's results[3]: the tones the engine plays

static void late_stand_in(uint32_t code, uint32_t target, const std::vector<double>& args, const std::vector<int64_t>& iargs,
                          const char* text, CmdResult* out) {
    if (g_late && (code == CMD_TONE_SET || code == CMD_TONE_OFF || code == CMD_SOURCE_SET || code == CMD_SOURCE_OFF)) {
        out->status = -1;
        out->result_code = kCmdNoAnswer;
        std::snprintf(out->reply, sizeof(out->reply), "no answer from the engine");
        return;
    }
    if (g_lost && (code == CMD_SOURCE_SET || code == CMD_SOURCE_OFF)) {
        out->status = -1;
        out->result_code = kCmdLost;
        std::snprintf(out->reply, sizeof(out->reply), "result lost: later commands took its record");
        return;
    }
    stand_in(code, target, args, iargs, text, out);
    if (code == CMD_SOURCE_STATUS) out->results[3] = g_late_tones;
}

static void page_says(const char* json) {
    Msg m;
    if (msg_parse(json, std::strlen(json), &m)) {
        gw_handle(mstr(&m, "type", "").c_str(), &m);
        msg_free(&m);
    }
    settle();
}

static void late_answer_checks() {
    std::printf("8. RACE-5: a tone or source command that got no answer in time, carried out by the engine later\n");
    gw_lock();
    json_store_init(&G->store);
    gen_init();
    genfilter_init();
    gw_set_command_hook(late_stand_in);
    std::shared_ptr<EngineLink> fake(new EngineLink(), [](EngineLink* e) { delete e; });
    StreamMap* in = new StreamMap();
    in->rate = 48000;
    in->channels = 2;
    G->engine = fake;
    G->stream = in;
    set_output(1);
    g_playing = 0;
    g_bits = 0;
    g_late_tones = 0;
    auto on = [](bool b) { return std::string(b ? "on" : "off"); };
    auto poll = []() {
        gen_poll();
        settle();
    };
    const std::string late_on = "on: the engine started it, but its answer did not reach the page";
    const std::string late_off = "off: the engine switched it off, but its answer did not reach the page";
    g_late = true;
    page_says("{\"type\": \"tone\", \"freq_hz\": 1000, \"dbfs\": -20, \"channels\": 1, \"on\": true}");
    check_text("tone 1 switched on, no answer: the page keeps it off", on(gen_tone_data(0)->on), "off");
    page_says("{\"type\": \"source\", \"slot\": 2, \"kind\": \"white\", \"sub\": 1, \"level_db\": -15, \"seed\": 7, \"on\": true}");
    check_text("source 3 switched on, no answer: the page keeps it off", on(gen_source_data(2)->on), "off");
    g_late = false;
    g_late_tones = 1;  // the engine carried both out when it reached them
    g_playing = 4;
    poll();
    check_text("the next status: tone 1 on", on(gen_tone_data(0)->on), "on");
    check_text("  with the reason", gen_tone_data(0)->message, late_on);
    check_text("the next status: source 3 on", on(gen_source_data(2)->on), "on");
    check_text("  with the reason", gen_source_data(2)->message, late_on);
    g_late_tones = 0;  // a tone not in doubt is left as the page has it
    poll();
    check_text("a later status without tone 1: the page, sure of it, keeps it on", on(gen_tone_data(0)->on), "on");
    g_late_tones = 1;
    g_late = true;
    page_says("{\"type\": \"tone\", \"on\": false}");
    check_text("tone 1 switched off, no answer: the page keeps it on", on(gen_tone_data(0)->on), "on");
    g_late = false;
    g_lost = true;  // RACE-12: the source's answer lost to later commands, the same doubt
    page_says("{\"type\": \"source\", \"slot\": 2, \"on\": false}");
    check_text("source 3 switched off, its answer lost: the page keeps it on", on(gen_source_data(2)->on), "on");
    g_lost = false;
    g_late_tones = 0;
    g_playing = 0;
    poll();
    check_text("the next status: tone 1 off", on(gen_tone_data(0)->on), "off");
    check_text("  with the reason", gen_tone_data(0)->message, late_off);
    check_text("the next status: source 3 off", on(gen_source_data(2)->on), "off");
    check_text("  with the reason", gen_source_data(2)->message, late_off);
    gw_set_command_hook(nullptr);
    G->engine.reset();
    G->stream = nullptr;
    G->have_state = false;
    gw_unlock();
    delete in;
}

// 9. A row's outputs (framework_plan.md, Section 119): a mask of 0 is no output, a row on and heard nowhere that can
// modulate another; the full mask is every output of the stream, whatever its outputs.
static void no_output_checks() {
    std::printf("9. A row's outputs: a mask of 0 is no output\n");
    gw_lock();
    set_output(7);
    check_num("every output of a stream of two (mask)", gen_every_output(), 3, 0);
    check_num("mask 0: no output", gen_outputs_mask(0), 0, 0);
    check_num("the full mask 0xFFFFFFFF: every output", gen_outputs_mask(0xFFFFFFFFll), 3, 0);
    check_num("output 2 alone", gen_outputs_mask(2), 2, 0);
    check_num("output 3, which the stream lacks: no output", gen_outputs_mask(4), 0, 0);
    gw_unlock();
}

// 10. A multitone's tones in the engine's text (framework_plan.md, Section 123): the 63 characters of CommandRecord's
// text hold four tones whose levels differ, each amplitude with fewer digits where six do not fit, and two tones keep
// the six digits of before.
static void multitone_text_checks() {
    std::printf("10. A multitone's tones in the engine's text\n");
    GenSource s{};
    s.kind = "multitone";
    s.period = 65536;
    s.channels = 3;
    s.tones = {{12345.6, -21.3}, {13456.7, -23.7}, {14567.8, -25.1}, {15678.9, -27.9}};
    char six[160];
    std::snprintf(six, sizeof(six), "%.6g %.6g %.6g %.6g %.6g %.6g %.6g %.6g", 12345.6, std::pow(10.0, -21.3 / 20.0),
                  13456.7, std::pow(10.0, -23.7 / 20.0), 14567.8, std::pow(10.0, -25.1 / 20.0), 15678.9,
                  std::pow(10.0, -27.9 / 20.0));
    check_num("four tones of uneven levels: six digits would take (characters, more than 63)",
              static_cast<double>(std::strlen(six)), 71, 0);
    GenCommandArgs a = gen_source_command(s);
    check_num("  the text sent fits the 63 characters (characters, 63 or fewer)",
              a.text.size() <= sizeof(CommandRecord::text) - 1 ? 1.0 : 0.0, 1.0, 0);
    const char* p = a.text.c_str();
    char* end = nullptr;
    for (size_t k = 0; k < s.tones.size(); ++k) {
        const double f = std::strtod(p, &end);
        p = end;
        const double amp = std::strtod(p, &end);
        p = end;
        const double want = std::pow(10.0, s.tones[k].second / 20.0);
        check_num("  tone " + std::to_string(k + 1) + ": its frequency read back (Hz)", f, s.tones[k].first, 1e-9);
        check_num("  tone " + std::to_string(k + 1) + ": its amplitude read back, relative error (5e-4: four digits)",
                  std::fabs(amp / want - 1.0), 0.0, 5e-4);
    }
    s.tones = {{19000.0, -26.0206}, {20000.0, -26.0206}};  // CCIF at -20 dBFS, the peak of the sum
    a = gen_source_command(s);
    char want[80];
    std::snprintf(want, sizeof(want), "19000 %.6g 20000 %.6g", std::pow(10.0, -26.0206 / 20.0),
                  std::pow(10.0, -26.0206 / 20.0));
    check_text("two tones: six digits, as before", a.text, want);
}

// 11. A pulse set by its width (framework_plan.md, Section 126.7): while a square's pulse_width is set, the duty sent
// follows it, d = w f / fs in output samples or w 1e-6 f in microseconds, also when only the frequency changes; a width
// not shorter than the period is refused and nothing is sent; any other shape takes its duty as given.
static void pulse_width_checks() {
    std::printf("11. A pulse set by its width\n");
    gw_lock();
    json_store_init(&G->store);
    gen_init();
    genfilter_init();
    gw_set_command_hook(stand_in);
    std::shared_ptr<EngineLink> fake(new EngineLink(), [](EngineLink* e) { delete e; });
    StreamMap* in = new StreamMap();
    in->rate = 48000;
    in->channels = 2;
    G->engine = fake;
    G->stream = in;
    set_output(1);
    auto sets = []() {
        std::lock_guard<std::mutex> lk(g_hook_mu);
        size_t n = 0;
        for (const SentCommand& c : g_sent) n += c.code == CMD_SOURCE_SET;
        return n;
    };
    auto last_duty = []() {
        std::lock_guard<std::mutex> lk(g_hook_mu);
        for (auto it = g_sent.rbegin(); it != g_sent.rend(); ++it)
            if (it->code == CMD_SOURCE_SET && it->args.size() > 2) return it->args[2];
        return -1.0;
    };
    page_says("{\"type\": \"source\", \"slot\": 1, \"kind\": \"wave\", \"sub\": 0, \"freq\": 1000, \"level_db\": -20, "
              "\"duty\": 0.5, \"pulse_width\": 1, \"pulse_unit\": \"samples\", \"channels\": 1, \"on\": true}");
    check_num("one sample at 1000 Hz and 48 kHz: the duty sent", last_duty(), 1000.0 / 48000.0, 1e-15);
    check_num("  the duty in the state", gen_source_data(1)->duty, 1000.0 / 48000.0, 1e-15);
    page_says("{\"type\": \"source\", \"slot\": 1, \"freq\": 250, \"on\": true}");
    check_num("the frequency alone to 250 Hz: the width kept (duty)", last_duty(), 250.0 / 48000.0, 1e-15);
    page_says("{\"type\": \"source\", \"slot\": 1, \"pulse_width\": 10, \"pulse_unit\": \"us\", \"on\": true}");
    check_num("10 us at 250 Hz (duty)", last_duty(), 10e-6 * 250.0, 1e-15);
    const size_t before = sets();
    page_says("{\"type\": \"source\", \"slot\": 1, \"pulse_width\": 5000, \"pulse_unit\": \"us\", \"on\": true}");
    check_text("5 ms at 250 Hz, a period of 4 ms: refused", gen_source_data(1)->message,
               "pulse width refused: not shorter than the period");
    check_num("  nothing sent (source sets)", static_cast<double>(sets() - before), 0, 0);
    page_says("{\"type\": \"source\", \"slot\": 1, \"sub\": 1, \"duty\": 0.3, \"on\": true}");
    check_num("a triangle with the width still set: its duty as given", last_duty(), 0.3, 0);
    page_says("{\"type\": \"source\", \"slot\": 1, \"sub\": 0, \"duty\": 0.4, \"pulse_width\": 0, \"on\": true}");
    check_num("the width cleared: the square's duty as given", last_duty(), 0.4, 0);
    gw_set_command_hook(nullptr);
    G->engine.reset();
    G->stream = nullptr;
    G->have_state = false;
    gw_unlock();
    delete in;
}

// 12. A knob's step (framework_plan.md, Section 154): a tone message marked continuous sends TONE_SET with iargs[1] =
// 1 while the tone plays, takes no phase from the message, and reads the tone's phase at frame 0 back from code 77
// (kind 4) once the reference's step is the frequency sent; a typed change goes as before, with the phase read back.
static double g_ks_freq[4] = {};

static void knob_step_stand_in(uint32_t code, uint32_t target, const std::vector<double>& args,
                               const std::vector<int64_t>& iargs, const char* text, CmdResult* out) {
    std::lock_guard<std::mutex> lk(g_hook_mu);
    g_sent.push_back(SentCommand{code, target, args, iargs, text});
    out->status = CS_DONE;
    out->result_code = 0;
    std::snprintf(out->reply, sizeof(out->reply), "ok");
    for (double& r : out->results) r = 0.0;
    if (code == CMD_TONE_SET && target < 4) {
        g_ks_freq[target] = args[0];
        out->results[0] = 96000.0;
        out->results[1] = args[1];
    } else if (code == CMD_GEN_REFERENCE && iargs.size() >= 2 && iargs[0] == 4 && iargs[1] >= 0 && iargs[1] < 4) {
        // as the engine answers kind 4: the step of the frequency last sent, and a phase at frame 0 of 0.3 cycle for
        // tone 1, a tenth of a cycle more for each further tone
        const double cyc = 0.3 + 0.1 * static_cast<double>(iargs[1]);
        const uint64_t origin = static_cast<uint64_t>(cyc * 18446744073709551616.0);
        out->results[0] = 96480.0;
        out->results[1] = static_cast<double>(origin >> 32);
        out->results[2] = static_cast<double>(origin & 0xffffffffull);
        out->results[3] = std::round(g_ks_freq[iargs[1]] / 48000.0 * 18446744073709551616.0);
    }
}

static void knob_step_checks() {
    std::printf("12. A knob's step: marked continuous, the tone's phase from frame 0 read back\n");
    gw_lock();
    json_store_init(&G->store);
    gen_init();
    genfilter_init();
    gw_set_command_hook(knob_step_stand_in);
    std::shared_ptr<EngineLink> fake(new EngineLink(), [](EngineLink* e) { delete e; });
    StreamMap* in = new StreamMap();
    in->rate = 48000;
    in->channels = 2;
    G->engine = fake;
    G->stream = in;
    set_output(1);
    const double rad = 3.14159265358979323846 / 180.0;
    const auto sent = [](uint32_t code, uint32_t target) {  // the commands of one code and target since the last clear
        std::lock_guard<std::mutex> lk(g_hook_mu);
        std::vector<SentCommand> v;
        for (const SentCommand& s : g_sent)
            if (s.code == code && s.target == target) v.push_back(s);
        return v;
    };
    const auto clear = []() {
        std::lock_guard<std::mutex> lk(g_hook_mu);
        g_sent.clear();
    };
    clear();
    page_says("{\"type\": \"tone\", \"on\": true, \"freq_hz\": 1000, \"dbfs\": -20, \"channels\": 1, "
              "\"phase_deg\": 90}");
    auto t = sent(CMD_TONE_SET, 0);
    check_num("tone 1 started: TONE_SET sent (commands)", static_cast<double>(t.size()), 1, 0);
    check_num("  not marked, since it did not play (integer arguments)",
              t.empty() ? -1.0 : static_cast<double>(t[0].iargs.size()), 1, 0);
    check_num("  no reference read (commands)", static_cast<double>(sent(CMD_GEN_REFERENCE, 0).size()), 0, 0);
    clear();
    page_says("{\"type\": \"tone\", \"freq_hz\": 1001, \"dbfs\": -20, \"continuous\": true}");
    t = sent(CMD_TONE_SET, 0);
    check_num("a knob step of the playing tone 1: TONE_SET sent (commands)", static_cast<double>(t.size()), 1, 0);
    check_num("  marked: iargs[1]", t.size() == 1 && t[0].iargs.size() > 1 ? static_cast<double>(t[0].iargs[1]) : -1.0,
              1, 0);
    check_num("  at 1001 Hz", t.size() == 1 ? t[0].args[0] : -1.0, 1001, 0);
    const auto refs = sent(CMD_GEN_REFERENCE, 0);
    check_num("  the reference read back with kind 4 for tone 1 (1 = yes)",
              !refs.empty() && refs.back().iargs.size() >= 2 && refs.back().iargs[0] == 4 && refs.back().iargs[1] == 0
                  ? 1.0 : 0.0, 1, 0);
    check_num("  the tone's phase is the one read back (degrees)", gen_tone_data(0)->phase_deg, 108.0, 1e-9);
    clear();
    page_says("{\"type\": \"tone\", \"freq_hz\": 1002, \"dbfs\": -20, \"phase_deg\": 45, \"continuous\": true}");
    t = sent(CMD_TONE_SET, 0);
    check_num("a knob step that carries a phase: the phase sent is the tone's, not the message's (degrees)",
              t.size() == 1 ? t[0].args[2] / rad : -1.0, 108.0, 1e-9);
    clear();
    page_says("{\"type\": \"tone\", \"freq_hz\": 1003, \"dbfs\": -20}");
    t = sent(CMD_TONE_SET, 0);
    check_num("a typed change: not marked (integer arguments)",
              t.size() == 1 ? static_cast<double>(t[0].iargs.size()) : -1.0, 1, 0);
    check_num("  the phase sent is the tone's, as read back (degrees)", t.size() == 1 ? t[0].args[2] / rad : -1.0,
              108.0, 1e-9);
    check_num("  no reference read (commands)", static_cast<double>(sent(CMD_GEN_REFERENCE, 0).size()), 0, 0);
    clear();
    page_says("{\"type\": \"tone\", \"index\": 1, \"freq_hz\": 2001, \"dbfs\": -20, \"continuous\": true}");
    check_num("tone 2 off, a knob step: nothing sent (commands)", static_cast<double>(sent(CMD_TONE_SET, 1).size()),
              0, 0);
    page_says("{\"type\": \"tone\", \"index\": 1, \"on\": true, \"freq_hz\": 2001, \"dbfs\": -20, \"channels\": 2}");
    clear();
    page_says("{\"type\": \"tone\", \"index\": 1, \"freq_hz\": 2002, \"dbfs\": -20, \"continuous\": true}");
    t = sent(CMD_TONE_SET, 1);
    check_num("tone 2 playing, a knob step: marked (iargs[1])",
              t.size() == 1 && t[0].iargs.size() > 1 ? static_cast<double>(t[0].iargs[1]) : -1.0, 1, 0);
    check_num("  its phase read back (degrees)", gen_tone_data(1)->phase_deg, 144.0, 1e-9);
    gw_set_command_hook(nullptr);
    G->engine.reset();
    G->stream = nullptr;
    G->have_state = false;
    gw_unlock();
    delete in;
}

// 13. A lost output (framework_plan.md, Section 61.5): gw_output_gone follows the output stream's state, lost or
// failed, which keeps the once-a-second status request from being sent; gen_output_lost turns the tones and
// sources off, those that played with the message that says why, the others as they were.
static void output_lost_checks() {
    std::printf("13. A lost output\n");
    gw_lock();
    json_store_init(&G->store);
    gen_init();
    genfilter_init();
    gw_set_command_hook(stand_in);
    std::shared_ptr<EngineLink> fake(new EngineLink(), [](EngineLink* e) { delete e; });
    StreamMap* in = new StreamMap();
    in->rate = 48000;
    in->channels = 2;
    G->engine = fake;
    G->stream = in;
    set_output(1);
    G->state.streams[1].stream_state = ST_RUNNING;
    check_num("the output running: not gone (1 = gone)", gw_output_gone() ? 1 : 0, 0, 0);
    page_says("{\"type\": \"source\", \"slot\": 1, \"kind\": \"wave\", \"sub\": 0, \"freq\": 1000, "
              "\"level_db\": -20, \"duty\": 0.5, \"channels\": 1, \"on\": true}");
    check_num("a source switched on (1 = on)", gen_source_data(1)->on ? 1 : 0, 1, 0);
    const std::string other = gen_source_data(2)->message;
    G->state.streams[1].stream_state = ST_DEVICE_LOST;
    check_num("its device lost: gone (1 = gone)", gw_output_gone() ? 1 : 0, 1, 0);
    gen_output_lost();
    check_num("  the source turned off (1 = on)", gen_source_data(1)->on ? 1 : 0, 0, 0);
    check_text("  its message", gen_source_data(1)->message, "stopped: the output device was lost");
    check_text("  a source that was off keeps its message", gen_source_data(2)->message, other);
    G->state.streams[1].stream_state = ST_ERROR;
    check_num("the stream failed: gone (1 = gone)", gw_output_gone() ? 1 : 0, 1, 0);
    G->state.streams[1].stream_state = ST_RUNNING;
    check_num("reopened, running: not gone (1 = gone)", gw_output_gone() ? 1 : 0, 0, 0);
    G->have_state = false;
    check_num("no state: not gone (1 = gone)", gw_output_gone() ? 1 : 0, 0, 0);
    gw_set_command_hook(nullptr);
    G->engine.reset();
    G->stream = nullptr;
    gw_unlock();
    delete in;
}

int main() {
    std::string dir = std::string(GATEWAY_SOURCE_DIR) + "/checks/data/";
    yyjson_doc* dd = read_file(dir + "gen_design.json");
    yyjson_doc* mdoc = read_file(dir + "gen_messages.json");
    if (dd == nullptr || mdoc == nullptr) {
        std::printf("FAIL  reference files: gateway/checks/data/gen_design.json and gen_messages.json are missing (restore them from "
                    "the repository; gateway/README.md, Checks)\n");
        return 1;
    }
    yyjson_val* root = yyjson_doc_get_root(dd);
    design_checks(yyjson_obj_get(root, "designs"));
    piece_checks(yyjson_obj_get(root, "pieces"));
    argument_checks(root);
    message_checks(yyjson_obj_get(yyjson_doc_get_root(mdoc), "steps"));
    missed_frames_checks();
    shared_sentence_checks();
    zero_run_checks();
    late_answer_checks();
    no_output_checks();
    multitone_text_checks();
    pulse_width_checks();
    knob_step_checks();
    output_lost_checks();
    yyjson_doc_free(dd);
    yyjson_doc_free(mdoc);
    std::printf("%d of %d checks failed\n", g_failed, g_count);
    return g_failed ? 1 : 0;
}
