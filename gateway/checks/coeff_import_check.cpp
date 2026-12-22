// Checks of the imported coefficients (coeff_import.cpp; the generator filter's "coefficients" block in
// genfilter_design.cpp; the input filter's imported part in input_filter.cpp) against SciPy, from the reference values
// notes/framework/scripts_archive/fir_import/coeff_reference.py wrote into gateway/checks/data/coeff_import.json
// (framework_plan.md, Section 64; interfaces.md, Section 32):
//   1. the generator filter's designs: ok, the counts, linear phase, the delay, the summary, the sections against
//      SciPy's (1e-9 of each row's largest), the taps (1e-12 of the largest), the response at 23 frequencies (1e-9 of
//      |H|, or of 1e-8 of the largest |H| where |H| is smaller), the refusals' texts, and the blocks written and read
//      again;
//   2. the plots of each design that is not refused, at the plots' own frequencies where the level lies within 40 dB
//      of the largest: the level against gfd_response (1e-3 dB), the phase against gfd_response's angle with the
//      constant delay of a linear-phase FIR taken out (modulo 360 degrees, 1e-3 degree plus 1e-6 of the phase), and
//      the group delay against the central difference of that angle over +-1e-5 of the frequency (1e-4 of the delay
//      plus 1e-6 ms), each tolerance widened by how far the reference moves within the 5e-6 to which the plots round
//      their frequencies;
//   3. the input filter's designs: the problems, the summary, the sections, the imported taps, the FIR the engine runs
//      (the Gaussian convolved in), the response, the settling frames, filter_signal against sosfilt and the FIR (1e-10
//      of the output's largest), and the settings written and read again;
//   4. the commands the input filter sends (a stand-in for the engine): the sections (code 90), the taps in groups of
//      eight (code 98) under the load number and apply (code 91) with the taps' count in args[2], and the Gaussian
//      alone as before (its width in args[1], two args).
// Each line: ok or FAIL, the name, the value, the reference, the error and the tolerance; at the end the count failed.
#include <chrono>
#include <cmath>
#include <complex>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

#include "coeff_import.h"
#include "genfilter_design.h"
#include "gw.h"
#include "input_filter.h"
#include "modules.h"

#include "../../engine/src/command_ring.h"

typedef std::complex<double> C;
static const double kPi = 3.14159265358979323846;
static int g_failed = 0, g_checks = 0;

static void check(const std::string& name, double value, double ref, double tol) {
    const double err = std::fabs(value - ref);
    const bool ok = (err <= tol) || (std::isnan(value) && std::isnan(ref));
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

// ---- JSON --------------------------------------------------------------------------------------------------------------

static yyjson_val* get(yyjson_val* o, const char* k) { return o ? yyjson_obj_get(o, k) : nullptr; }
static double num(yyjson_val* o, const char* k) {
    yyjson_val* v = get(o, k);
    return v && yyjson_is_num(v) ? yyjson_get_num(v) : NAN;
}
static std::string str(yyjson_val* v) { return v && yyjson_is_str(v) ? std::string(yyjson_get_str(v)) : ""; }
static std::vector<double> nums(yyjson_val* a) {
    std::vector<double> out;
    size_t i, n;
    yyjson_val* v;
    yyjson_arr_foreach(a, i, n, v) out.push_back(yyjson_get_num(v));
    return out;
}
static std::vector<std::vector<double>> rows_of(yyjson_val* a) {
    std::vector<std::vector<double>> out;
    size_t i, n;
    yyjson_val* v;
    yyjson_arr_foreach(a, i, n, v) out.push_back(nums(v));
    return out;
}
static std::vector<C> cplx_of(yyjson_val* a) {
    std::vector<C> out;
    for (const auto& r : rows_of(a)) out.push_back(C(r[0], r[1]));
    return out;
}

// The largest difference of two lists of rows, each relative to its reference row's largest value.
static double rows_error(const std::vector<std::array<double, 6>>& mine, const std::vector<std::vector<double>>& ref,
                         bool* same_count) {
    *same_count = mine.size() == ref.size();
    double e = 0.0;
    for (size_t i = 0; i < mine.size() && i < ref.size(); ++i) {
        double s = 0.0;
        for (double v : ref[i]) s = std::max(s, std::fabs(v));
        for (size_t k = 0; k < 6 && k < ref[i].size(); ++k)
            e = std::max(e, std::fabs(mine[i][k] - ref[i][k]) / std::max(s, 1e-300));
    }
    return e;
}

static double list_error(const std::vector<double>& mine, const std::vector<double>& ref) {
    double s = 0.0, e = 0.0;
    for (double v : ref) s = std::max(s, std::fabs(v));
    if (mine.size() != ref.size()) return HUGE_VAL;
    for (size_t i = 0; i < ref.size(); ++i) e = std::max(e, std::fabs(mine[i] - ref[i]) / std::max(s, 1e-300));
    return e;
}

static double resp_error(const std::vector<C>& mine, const std::vector<C>& ref) {
    double big = 0.0, e = 0.0;
    for (const C& h : ref) big = std::max(big, std::abs(h));
    if (mine.size() != ref.size()) return HUGE_VAL;
    for (size_t i = 0; i < ref.size(); ++i)
        e = std::max(e, std::abs(mine[i] - ref[i]) / std::max(std::abs(ref[i]), 1e-8 * big));
    return e;
}

// ---- 1 and 2: the generator filter --------------------------------------------------------------------------------------

// The level (dB), the phase with a linear-phase FIR's constant delay taken out (degrees) and the group delay from the
// angle's central difference over +-1e-5 of f (ms), from gfd_response at f.
struct PlotRef {
    double mag, phase, gd;
};
static PlotRef plot_ref(const GfDesign& d, double f, double c) {
    const std::vector<C> h = gfd_response(d, {f, f * (1 - 1e-5), f * (1 + 1e-5)});
    const C shown = h[0] * std::exp(C(0.0, 2.0 * kPi * f / d.fs * c));
    return {20.0 * std::log10(std::abs(h[0])), std::arg(shown) * 180.0 / kPi,
            -std::arg(h[2] / h[1]) / (2.0 * kPi * 2e-5 * f) * 1000.0};
}

static double wrap_deg(double v) { return v - 360.0 * std::nearbyint(v / 360.0); }

// The plots give their frequencies to six significant digits, up to 5e-6 of the frequency from the one they were
// computed at: each value is compared with the reference at the frequency given, its tolerance the base one plus how
// far the reference moves within +-5e-6 of that frequency.
static void plot_checks(const std::string& name, const GfDesign& d) {
    GfPlots pl;
    gfd_plots(d, &pl);
    double top = -HUGE_VAL;
    for (double m : pl.mag_db)
        if (std::isfinite(m)) top = std::max(top, m);
    const int sym = coeff_fir_symmetry(d.taps);
    const double c = d.length && sym != 0 ? (d.length - 1) / 2.0 : 0.0;
    double worst[3] = {0, 0, 0}, tol_at[3] = {1, 1, 1}, err_at[3] = {0, 0, 0};
    int used = 0;
    for (size_t i = 0; i < pl.f.size(); ++i) {
        if (!std::isfinite(pl.mag_db[i]) || pl.mag_db[i] < top - 40.0 || !std::isfinite(pl.gd_ms[i])) continue;
        const double f = pl.f[i];
        ++used;
        const PlotRef r = plot_ref(d, f, c), lo = plot_ref(d, f * (1 - 5e-6), c), hi = plot_ref(d, f * (1 + 5e-6), c);
        const double err[3] = {std::fabs(pl.mag_db[i] - r.mag), std::fabs(wrap_deg(pl.phase_deg[i] - r.phase)),
                               std::fabs(pl.gd_ms[i] - r.gd)};
        const double tol[3] = {
            1e-3 + std::max(std::fabs(lo.mag - r.mag), std::fabs(hi.mag - r.mag)),
            1e-3 + 1e-6 * std::fabs(pl.phase_deg[i]) +
                std::max(std::fabs(wrap_deg(lo.phase - r.phase)), std::fabs(wrap_deg(hi.phase - r.phase))),
            1e-4 * std::fabs(r.gd) + 1e-6 + std::max(std::fabs(lo.gd - r.gd), std::fabs(hi.gd - r.gd))};
        for (int k = 0; k < 3; ++k)
            if (err[k] / tol[k] > worst[k]) worst[k] = err[k] / tol[k], tol_at[k] = tol[k], err_at[k] = err[k];
    }
    check(name + ": plot points compared (level within 40 dB of the largest)", used > 20 ? 1 : 0, 1, 0);
    check(name + ": plot level against gfd_response (dB, the worst point against its tolerance)", err_at[0], 0.0,
          tol_at[0]);
    check(name + ": plot phase against gfd_response's angle (degrees, the worst point)", err_at[1], 0.0, tol_at[1]);
    check(name + ": plot group delay against the angle's central difference (ms, the worst point)", err_at[2], 0.0,
          tol_at[2]);
}

static void generator_checks(yyjson_val* root) {
    std::printf("1. The generator filter's coefficients block against SciPy's designs, and 2. its plots\n");
    const std::vector<double> F = nums(get(root, "freqs"));
    size_t i, n;
    yyjson_val* e;
    yyjson_arr_foreach(get(root, "generator"), i, n, e) {
        const std::string name = str(get(e, "name"));
        GfDesign d;
        gfd_design_json(get(e, "blocks"), num(e, "fs"), &d);
        const bool want_ok = yyjson_get_bool(get(e, "ok"));
        check(name + ": accepted", d.ok ? 1 : 0, want_ok ? 1 : 0, 0);
        if (!want_ok) {
            check_text(name + ": the reason", d.problems.empty() ? "" : d.problems[0], str(get(e, "problem")));
            continue;
        }
        if (!d.ok) {
            check_text(name + ": the reason it was refused", d.problems.empty() ? "" : d.problems[0], "");
            continue;
        }
        check(name + ": sections", d.sections, num(e, "sections"), 0);
        check(name + ": taps", d.length, num(e, "length"), 0);
        check(name + ": linear phase", d.linear_phase ? 1 : 0, yyjson_get_bool(get(e, "linear_phase")) ? 1 : 0, 0);
        check(name + ": delay (ms; NaN for none)", d.delay_ms, num(e, "delay_ms"), 1e-12);
        check_text(name + ": summary", d.summary, str(get(e, "summary")));
        bool same = false;
        const double er = rows_error(d.sos, rows_of(get(e, "sos")), &same);
        check(name + ": the section count against SciPy's", same ? 1 : 0, 1, 0);
        check(name + ": sections against SciPy's, largest difference relative to the row's largest", er, 0.0, 1e-9);
        check(name + ": taps, largest difference relative to the largest", list_error(d.taps, nums(get(e, "taps"))),
              0.0, 1e-12);
        check(name + ": response at 23 frequencies against sosfreqz and freqz, largest relative difference",
              resp_error(gfd_response(d, F), cplx_of(get(e, "response"))), 0.0, 1e-9);
        // the blocks written and read again
        yyjson_mut_doc* md = yyjson_mut_doc_new(nullptr);
        yyjson_mut_val* arr = gfd_blocks_json(md, d.blocks);
        yyjson_mut_doc_set_root(md, arr);
        size_t len = 0;
        char* text = yyjson_mut_write(md, 0, &len);
        yyjson_doc* back = yyjson_read(text, len, 0);
        std::vector<GfBlock> again;
        std::string why;
        const bool read = gfd_normalize(yyjson_doc_get_root(back), &again, &why);
        check(name + ": the blocks written and read again are the same", read && gfd_blocks_equal(again, d.blocks), 1,
              0);
        yyjson_doc_free(back);
        std::free(text);
        yyjson_mut_doc_free(md);
        plot_checks(name, d);
    }
}

// ---- 3: the input filter ---------------------------------------------------------------------------------------------------

static std::vector<std::array<double, 6>> design_rows(const std::vector<Biquad>& b) {
    std::vector<std::array<double, 6>> out;
    for (const Biquad& r : b) out.push_back({r.c[0], r.c[1], r.c[2], r.c[3], r.c[4], r.c[5]});
    return out;
}

static void input_filter_checks(yyjson_val* root) {
    std::printf("3. The input filter's imported part against SciPy's designs\n");
    const std::vector<double> F = nums(get(root, "freqs"));
    const std::vector<double> x = nums(get(root, "x"));
    size_t i, n;
    yyjson_val* e;
    yyjson_arr_foreach(get(root, "input_filter"), i, n, e) {
        const std::string name = str(get(e, "name"));
        const double fs = num(e, "fs");
        const FilterCfg cfg = filter_normalize(get(e, "cfg"));
        const FilterDesign d = filter_design(cfg, fs);
        const std::string first = d.problems.empty() ? "" : d.problems[0];
        if (get(e, "problem") != nullptr) {
            check_text(name + ": the problem", first, str(get(e, "problem")));
            continue;
        }
        if (get(e, "problem_prefix") != nullptr) {
            const std::string pre = str(get(e, "problem_prefix"));
            check_text(name + ": the problem's start", first.substr(0, pre.size()), pre);
            continue;
        }
        check_text(name + ": no problems", first, "");
        check_text(name + ": summary", d.summary, str(get(e, "summary")));
        check(name + ": the imported taps, largest difference relative to the largest",
              list_error(d.taps, nums(get(e, "taps"))), 0.0, 1e-15);
        const std::vector<double> fir = filter_fir_taps(d);
        if (get(e, "gaussian") != nullptr) {  // the FIR the engine runs: the Gaussian convolved with the taps
            const std::vector<double> g = filter_gaussian_taps(d.sigma);
            std::vector<double> want(g.size() + d.taps.size() - 1, 0.0);
            for (size_t a = 0; a < g.size(); ++a)
                for (size_t b = 0; b < d.taps.size(); ++b) want[a + b] += g[a] * d.taps[b];
            check(name + ": a Gaussian width", d.sigma > 0 ? 1 : 0, 1, 0);
            check(name + ": the FIR's length, the Gaussian's plus the taps' less one", static_cast<double>(fir.size()),
                  static_cast<double>(want.size()), 0);
            check(name + ": the FIR against the convolution", list_error(fir, want), 0.0, 1e-15);
            std::vector<C> h(F.size()), href(F.size());
            filter_response(d, F.data(), F.size(), fs, h.data());
            for (size_t k = 0; k < F.size(); ++k) {
                C s(0.0, 0.0);
                for (size_t m = 0; m < want.size(); ++m) s += want[m] * std::exp(C(0.0, -2.0 * kPi * F[k] / fs * m));
                href[k] = s;
            }
            // Deep in the Gaussian's stopband the response is a sum of terms that cancel to below 1e-8 of their
            // size, and resp_error measures against a floor of 1e-8 of the largest response: two evaluations whose
            // angles round differently (the response's rotation from tap to tap, framework_plan.md, Section 137, and
            // this sum's exp per term) then differ by some 5e-17 of the largest, 5e-9 of the floor, about 4e-8 dB
            // at -160 dB. 1e-8 keeps the check to within 1e-16 of the largest response.
            check(name + ": response against the FIR's sum", resp_error(h, href), 0.0, 1e-8);
            check(name + ": settling frames, the FIR's length", static_cast<double>(filter_settle_frames(
                      d.sos, d.sigma, d.par, static_cast<int64_t>(fir.size()))), static_cast<double>(want.size()), 0);
        } else {
            bool same = false;
            const double er = rows_error(design_rows(d.sos), rows_of(get(e, "sos")), &same);
            check(name + ": the section count against SciPy's", same ? 1 : 0, 1, 0);
            check(name + ": sections against SciPy's, largest difference relative to the row's largest", er, 0.0, 1e-9);
            check(name + ": the FIR is the imported taps", list_error(fir, nums(get(e, "taps"))), 0.0, 1e-15);
            std::vector<C> h(F.size());
            filter_response(d, F.data(), F.size(), fs, h.data());
            check(name + ": response at 23 frequencies, largest relative difference", resp_error(h, cplx_of(get(e, "response"))),
                  0.0, 1e-9);
            check(name + ": settling frames", static_cast<double>(filter_settle_frames(d.sos, d.sigma, d.par,
                                                                                         static_cast<int64_t>(fir.size()))),
                  num(e, "settle_frames"), 0);
            check(name + ": filter_signal against sosfilt and the FIR, relative to the output's largest",
                  list_error(filter_signal(d, x), nums(get(e, "y"))), 0.0, 1e-10);
        }
        // the settings written and read again
        yyjson_mut_doc* md = yyjson_mut_doc_new(nullptr);
        yyjson_mut_doc_set_root(md, filter_cfg_json(md, cfg));
        size_t len = 0;
        char* text = yyjson_mut_write(md, 0, &len);
        yyjson_doc* back = yyjson_read(text, len, 0);
        check(name + ": the settings written and read again are the same", filter_normalize(yyjson_doc_get_root(back)) == cfg,
              1, 0);
        yyjson_doc_free(back);
        std::free(text);
        yyjson_mut_doc_free(md);
    }
}

// ---- 4: the commands ------------------------------------------------------------------------------------------------------

struct Sent {
    uint32_t code;
    std::vector<double> args;
    std::vector<int64_t> iargs;
};
static std::mutex g_mu;
static std::vector<Sent> g_sent;

static void stand_in(uint32_t code, uint32_t target, const std::vector<double>& args, const std::vector<int64_t>& iargs,
                     const char* text, CmdResult* out) {
    (void)target;
    (void)text;
    std::lock_guard<std::mutex> lock(g_mu);
    g_sent.push_back({code, args, iargs});
    std::memset(out, 0, sizeof(*out));
    out->status = CS_DONE;
    if (code == CMD_FILTER_APPLY) out->results[2] = 0.01;
}

static std::vector<Sent> apply_message(const std::string& text) {
    {
        std::lock_guard<std::mutex> lock(g_mu);
        g_sent.clear();
    }
    Msg m;
    msg_parse(text.data(), text.size(), &m);
    m.page = 0;
    gw_handle("filter", &m);
    msg_free(&m);
    std::lock_guard<std::mutex> lock(g_mu);
    return g_sent;
}

static std::string codes_of(const std::vector<Sent>& s) {
    std::string t;
    for (const Sent& x : s) t += (t.empty() ? "" : " ") + std::to_string(x.code);
    return t;
}

static void command_checks() {
    std::printf("4. The commands the input filter sends, through a stand-in for the engine\n");
    gw_set_command_hook(stand_in);
    G->engine = std::shared_ptr<EngineLink>(new EngineLink(), [](EngineLink*) {});
    StreamMap* sm = new StreamMap();
    sm->rate = 48000;
    sm->channels = 2;
    sm->name = "scm-coeff-1";
    G->stream = sm;
    G->stream_key = "scm-str-1";
    G->stream_key_gen = 1;
    gw_lock();
    std::vector<double> taps;
    std::string list;
    for (int k = 0; k < 20; ++k) {
        taps.push_back(std::pow(0.8, k) * (k % 3 == 2 ? -0.5 : 1.0));
        char b[32];
        std::snprintf(b, sizeof(b), "%.17g", taps.back());
        list += (k ? "," : "") + std::string(b);
    }
    const std::string imported = "\"imported\":{\"on\":true,\"form\":\"fir\",\"fs_hz\":48000,\"fir\":[" + list + "]}";
    {
        const std::vector<Sent> s =
            apply_message("{\"type\":\"filter\",\"action\":\"apply\",\"channels\":[0]," + imported + "}");
        check_text("imported taps alone: the commands", codes_of(s), "98 98 98 91");
        if (s.size() == 4) {
            const int64_t load = s[3].iargs[1];
            bool groups = true;
            for (int g = 0; g < 3; ++g) {
                groups = groups && s[g].iargs.size() == 2 && s[g].iargs[0] == 8 * g && s[g].iargs[1] == load &&
                         s[g].args.size() == 8;
                for (int k = 0; k < 8 && groups; ++k) {
                    const size_t t = static_cast<size_t>(8 * g + k);
                    groups = groups && s[g].args[k] == (t < taps.size() ? taps[t] : 0.0);
                }
            }
            check("imported taps alone: three groups of eight from taps 0, 8 and 16 under the apply's load number, "
                  "zeros past the end", groups ? 1 : 0, 1, 0);
            check("imported taps alone: apply's args are three", static_cast<double>(s[3].args.size()), 3, 0);
            if (s[3].args.size() == 3) {
                check("imported taps alone: apply's rate", s[3].args[0], 48000, 0);
                check("imported taps alone: apply's Gaussian width (none)", s[3].args[1], 0, 0);
                check("imported taps alone: apply's taps' count", s[3].args[2], 20, 0);
            }
            check("imported taps alone: apply's sections, mask, parallel",
                  s[3].iargs.size() == 4 && s[3].iargs[0] == 0 && s[3].iargs[2] == 1 && s[3].iargs[3] == 0 ? 1 : 0, 1,
                  0);
        }
    }
    {
        const std::vector<Sent> s = apply_message(
            "{\"type\":\"filter\",\"action\":\"apply\",\"channels\":[1],\"highpass\":{\"on\":true,\"type\":"
            "\"butterworth\",\"order\":2,\"corner_hz\":50}," + imported + "}");
        check_text("a high-pass and the imported taps: the commands", codes_of(s), "90 98 98 98 91");
        if (s.size() == 5)
            check("a high-pass and the imported taps: apply's sections, mask, taps' count",
                  s[4].iargs[0] == 1 && s[4].iargs[2] == 2 && s[4].args.size() == 3 && s[4].args[2] == 20 ? 1 : 0, 1, 0);
    }
    {
        const std::vector<Sent> s = apply_message(
            "{\"type\":\"filter\",\"action\":\"apply\",\"channels\":[0],\"lowpass\":{\"on\":true,\"type\":"
            "\"gaussian\",\"corner_hz\":5000}}");
        check_text("the Gaussian low-pass alone: the commands (no taps sent)", codes_of(s), "91");
        if (s.size() == 1)
            check("the Gaussian low-pass alone: apply's args are the rate and the width, as before",
                  s[0].args.size() == 2 && s[0].args[1] > 0 ? 1 : 0, 1, 0);
    }
    {
        FilterCfg cfg = filter_default_cfg();
        cfg.lowpass = {true, "gaussian", 4, 5000.0};
        cfg.imported.on = true;
        cfg.imported.coeffs = coeff_default(48000.0);
        cfg.imported.coeffs.fir = taps;
        const std::vector<double> fir = filter_fir_taps(filter_design(cfg, 48000.0));
        const std::vector<Sent> s = apply_message(
            "{\"type\":\"filter\",\"action\":\"apply\",\"channels\":[0],\"lowpass\":{\"on\":true,\"type\":"
            "\"gaussian\",\"corner_hz\":5000}," + imported + "}");
        const size_t groups = (fir.size() + 7) / 8;
        check("the Gaussian and the imported taps: commands, one code 98 per eight taps and one apply",
              static_cast<double>(s.size()), static_cast<double>(groups + 1), 0);
        if (s.size() == groups + 1) {
            bool same = true;
            for (size_t g = 0; g < groups; ++g)
                for (size_t k = 0; k < 8; ++k) {
                    const size_t t = 8 * g + k;
                    same = same && s[g].code == CMD_FILTER_TAPS && s[g].args[k] == (t < fir.size() ? fir[t] : 0.0);
                }
            check("the Gaussian and the imported taps: the taps sent are the convolution", same ? 1 : 0, 1, 0);
            const Sent& a = s[groups];
            check("the Gaussian and the imported taps: apply's width 0 and the taps' count",
                  a.code == CMD_FILTER_APPLY && a.args.size() == 3 && a.args[1] == 0 &&
                          a.args[2] == static_cast<double>(fir.size()) ? 1 : 0, 1, 0);
        }
    }
    gw_unlock();
    std::this_thread::sleep_for(std::chrono::milliseconds(300));  // the views the applies started
    gw_set_command_hook(nullptr);
}

int main() {
    const std::string path = std::string(GATEWAY_SOURCE_DIR) + "/checks/data/coeff_import.json";
    yyjson_read_err err;
    yyjson_doc* d = yyjson_read_file(path.c_str(), 0, nullptr, &err);
    if (d == nullptr) {
        std::printf("failed: %s is missing (restore it from the repository, or run "
                    "notes/framework/scripts_archive/fir_import/coeff_reference.py)\n", path.c_str());
        return 1;
    }
    yyjson_val* root = yyjson_doc_get_root(d);
    generator_checks(root);
    input_filter_checks(root);
    command_checks();
    std::printf("%d checks, %d failed\n", g_checks, g_failed);
    yyjson_doc_free(d);
    return g_failed ? 1 : 0;
}
