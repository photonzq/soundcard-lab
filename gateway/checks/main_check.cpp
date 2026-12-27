// Checks of the main page's part against the Python code it ports (reference values from notes/framework/scripts_archive/gateway_port/reference_tools/main_reference.py
// in gateway/checks/data/main_*.json):
//
// - processing.h against scm_client/processing.py: the helpers, the spectrogram's rows, the scope's traces, the
//   spectrum's powers, dBFS rows, cross-spectra and peaks, and the fractional-octave bands, on the same float32 signal;
// - measure.h against scm_client/measure.py: the spectrum measurements, intermodulation, multitone, crosstalk, the
//   waveform measurements and the frequency estimates, on the same spectra and frames;
// - main_page.cpp against gateway.py: the commands' arguments, the page messages' handling (the commands sent, through
//   the command stand-in, and the state fields after each message) and the readout of a spectrum result.
//
// Each check prints ok or FAIL, its name, the value, the reference, the error and the tolerance; a comparison of a
// JSON object prints one line with the count of values that agree and the largest error, and a line for each value
// that does not. At the end the count of failures; the exit code is 1 if any check failed.
#include <chrono>
#include <cmath>
#include <complex>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <limits>
#include <string>
#include <vector>

#include "arb_table.h"
#include "correlation.h"  // kCorrSearchFraction (framework_plan.md, Section 145.17)
#include "fft.h"
#include "gw.h"
#include "main_page.h"
#include "measure.h"
#include "meters_log.h"
#include "modules.h"
#include "processing.h"

#ifndef GATEWAY_SOURCE_DIR
#define GATEWAY_SOURCE_DIR "."
#endif

static const double kNaN = std::numeric_limits<double>::quiet_NaN();
static int g_checks = 0, g_failed = 0;

// ---- reporting ----------------------------------------------------------------------------------------------------------

static void report(bool ok, const std::string& name, const std::string& value, const std::string& ref, double err,
                   double tol) {
    ++g_checks;
    if (!ok) ++g_failed;
    std::printf("%-4s %s  value=%s  ref=%s  err=%.3g  tol=%.3g\n", ok ? "ok" : "FAIL", name.c_str(), value.c_str(),
                ref.c_str(), err, tol);
}

// A line under a failed summary check: printed, not counted.
static void detail(const std::string& name, const std::string& value, const std::string& ref, double err, double tol) {
    std::printf("FAIL   %s  value=%s  ref=%s  err=%.3g  tol=%.3g\n", name.c_str(), value.c_str(), ref.c_str(), err, tol);
}

static std::string num_text(double v) {
    if (std::isnan(v)) return "None";
    char b[40];
    std::snprintf(b, sizeof(b), "%.17g", v);
    return b;
}

// NaN stands for Python's None: two NaNs agree.
static bool check_num(const std::string& name, double v, double r, double atol, double rtol = 0.0) {
    const double tol = atol + rtol * std::fabs(r);
    double err = 0.0;
    bool ok;
    if (std::isnan(v) || std::isnan(r)) {
        ok = std::isnan(v) && std::isnan(r);
        err = ok ? 0.0 : std::numeric_limits<double>::infinity();
    } else {
        err = std::fabs(v - r);
        ok = err <= tol;
    }
    report(ok, name, num_text(v), num_text(r), err, tol);
    return ok;
}

static bool check_int(const std::string& name, int64_t v, int64_t r) {
    report(v == r, name, std::to_string(v), std::to_string(r), static_cast<double>(v > r ? v - r : r - v), 0.0);
    return v == r;
}

static bool check_str(const std::string& name, const std::string& v, const std::string& r) {
    report(v == r, name, v, r, v == r ? 0.0 : 1.0, 0.0);
    return v == r;
}

// Arrays: the largest absolute error against atol + rtol * (largest magnitude of the reference).
static bool check_arr(const std::string& name, const std::vector<double>& v, const std::vector<double>& r, double atol,
                      double rtol) {
    if (v.size() != r.size()) {
        report(false, name + " (length)", std::to_string(v.size()), std::to_string(r.size()), 1.0, 0.0);
        return false;
    }
    double big = 0.0, err = 0.0;
    size_t at = 0;
    for (size_t i = 0; i < r.size(); ++i) big = std::max(big, std::fabs(r[i]));
    for (size_t i = 0; i < r.size(); ++i) {
        double e = std::fabs(v[i] - r[i]);
        if (std::isnan(v[i]) != std::isnan(r[i])) e = std::numeric_limits<double>::infinity();
        if (std::isnan(v[i]) && std::isnan(r[i])) e = 0.0;
        if (e > err) {
            err = e;
            at = i;
        }
    }
    const double tol = atol + rtol * big;
    char vv[80], rr[80];
    std::snprintf(vv, sizeof(vv), "%zu values, [%zu]=%.10g", v.size(), at, v.empty() ? 0.0 : v[at]);
    std::snprintf(rr, sizeof(rr), "[%zu]=%.10g, max |ref| %.4g", at, r.empty() ? 0.0 : r[at], big);
    report(err <= tol, name, vv, rr, err, tol);
    return err <= tol;
}

// ---- reading the reference ----------------------------------------------------------------------------------------------

static yyjson_doc* read_ref(const char* file) {
    std::string path = std::string(GATEWAY_SOURCE_DIR) + "/checks/data/" + file;
    yyjson_read_err err;
    yyjson_doc* d = yyjson_read_file(path.c_str(), 0, nullptr, &err);
    if (d == nullptr) std::printf("FAIL cannot read %s: %s\n", path.c_str(), err.msg);
    return d;
}

static yyjson_val* J(yyjson_val* o, const char* k) { return yyjson_obj_get(o, k); }
static double D(yyjson_val* o, const char* k) {
    yyjson_val* v = J(o, k);
    return v && yyjson_is_num(v) ? yyjson_get_num(v) : kNaN;
}
static int64_t I(yyjson_val* o, const char* k) {
    yyjson_val* v = J(o, k);
    if (v == nullptr) return 0;
    if (yyjson_is_int(v)) return yyjson_get_sint(v);
    if (yyjson_is_bool(v)) return yyjson_get_bool(v) ? 1 : 0;
    return static_cast<int64_t>(yyjson_get_num(v));
}
static std::string Str(yyjson_val* o, const char* k) {
    yyjson_val* v = J(o, k);
    return v && yyjson_is_str(v) ? yyjson_get_str(v) : "";
}
static double num_of(yyjson_val* v) { return v && yyjson_is_num(v) ? yyjson_get_num(v) : kNaN; }

static std::vector<unsigned char> b64(const char* s) {
    static int t[256];
    static bool init = false;
    if (!init) {
        // the standard alphabet with N, S, U, n, s and u replaced by ! # $ % & * (main_reference.py)
        const char* a = "ABCDEFGHIJKLM!OPQR#T$VWXYZabcdefghijklm%opqr&t*vwxyz0123456789+/";
        for (int i = 0; i < 256; ++i) t[i] = -1;
        for (int i = 0; i < 64; ++i) t[static_cast<unsigned char>(a[i])] = i;
        init = true;
    }
    std::vector<unsigned char> out;
    int acc = 0, bits = 0;
    for (const char* p = s; *p; ++p) {
        const int v = t[static_cast<unsigned char>(*p)];
        if (v < 0) continue;
        acc = (acc << 6) | v;
        bits += 6;
        if (bits >= 8) {
            bits -= 8;
            out.push_back(static_cast<unsigned char>((acc >> bits) & 0xFF));
        }
    }
    return out;
}

// An array stored as {"f32": base64} or {"f64": base64}, as doubles.
static std::vector<double> arr(yyjson_val* v) {
    std::vector<double> out;
    if (v == nullptr) return out;
    if (yyjson_val* a = J(v, "f32")) {
        std::vector<unsigned char> b = b64(yyjson_get_str(a));
        out.resize(b.size() / 4);
        for (size_t i = 0; i < out.size(); ++i) {
            float f;
            std::memcpy(&f, b.data() + 4 * i, 4);
            out[i] = f;
        }
    } else if (yyjson_val* a8 = J(v, "f64")) {
        std::vector<unsigned char> b = b64(yyjson_get_str(a8));
        out.resize(b.size() / 8);
        for (size_t i = 0; i < out.size(); ++i) std::memcpy(&out[i], b.data() + 8 * i, 8);
    }
    return out;
}

static std::vector<float> arr32(yyjson_val* v) {
    std::vector<double> d = arr(v);
    std::vector<float> f(d.size());
    for (size_t i = 0; i < d.size(); ++i) f[i] = static_cast<float>(d[i]);  // float32 values, exactly
    return f;
}

// ---- comparing JSON values ----------------------------------------------------------------------------------------------

struct Cmp {
    int leaves, bad;
    double maxerr, tol_at_max;  // the largest error among the values that agree, and the tolerance there
};

static std::string val_text(yyjson_val* v) {
    if (v == nullptr) return "(absent)";
    char* s = yyjson_val_write(v, 0, nullptr);
    std::string t = s ? s : "?";
    std::free(s);
    if (t.size() > 120) t = t.substr(0, 117) + "...";
    return t;
}

// a: the value made here, b: the reference. Numbers agree within atol + rtol |b|; with `types`, an integer and a real
// number do not agree (Python writes 1 and 1.0 apart).
static void cmp_json(const std::string& path, yyjson_val* a, yyjson_val* b, double atol, double rtol, bool types, Cmp* c) {
    auto bad = [&](const std::string& why, double err) {
        ++c->leaves;
        ++c->bad;
        detail(path + why, val_text(a), val_text(b), err, atol + rtol * std::fabs(num_of(b)));
    };
    if (b == nullptr || yyjson_is_null(b)) {
        if (a != nullptr && yyjson_is_null(a)) {
            ++c->leaves;
            return;
        }
        bad("", 1.0);
        return;
    }
    if (yyjson_is_num(b)) {
        if (a == nullptr || !yyjson_is_num(a)) {
            bad("", 1.0);
            return;
        }
        const double e = std::fabs(yyjson_get_num(a) - yyjson_get_num(b));
        if (e > atol + rtol * std::fabs(yyjson_get_num(b))) {
            bad("", e);
            return;
        }
        if (types && yyjson_is_int(a) != yyjson_is_int(b)) {
            bad(" (integer or real)", 0.0);
            return;
        }
        ++c->leaves;
        if (e >= c->maxerr) {
            c->maxerr = e;
            c->tol_at_max = atol + rtol * std::fabs(yyjson_get_num(b));
        }
        return;
    }
    if (yyjson_is_bool(b) || yyjson_is_str(b)) {
        if (a == nullptr || !yyjson_equals(a, b)) {
            bad("", 1.0);
            return;
        }
        ++c->leaves;
        return;
    }
    if (yyjson_is_arr(b)) {
        if (a == nullptr || !yyjson_is_arr(a) || yyjson_arr_size(a) != yyjson_arr_size(b)) {
            bad(" (array)", 1.0);
            return;
        }
        for (size_t i = 0; i < yyjson_arr_size(b); ++i)
            cmp_json(path + "[" + std::to_string(i) + "]", yyjson_arr_get(a, i), yyjson_arr_get(b, i), atol, rtol, types, c);
        return;
    }
    if (yyjson_is_obj(b)) {
        if (a == nullptr || !yyjson_is_obj(a)) {
            bad(" (object)", 1.0);
            return;
        }
        yyjson_val *k, *v;
        yyjson_obj_iter it = yyjson_obj_iter_with(b);
        while ((k = yyjson_obj_iter_next(&it)) != nullptr) {
            v = yyjson_obj_iter_get_val(k);
            cmp_json(path + "." + yyjson_get_str(k), yyjson_obj_get(a, yyjson_get_str(k)), v, atol, rtol, types, c);
        }
        it = yyjson_obj_iter_with(a);
        while ((k = yyjson_obj_iter_next(&it)) != nullptr)
            if (yyjson_obj_get(b, yyjson_get_str(k)) == nullptr) {
                ++c->leaves;
                ++c->bad;
                detail(path + "." + yyjson_get_str(k) + " (not in the reference)",
                       val_text(yyjson_obj_iter_get_val(k)), "(absent)", 1.0, 0.0);
            }
    }
}

static void check_json(const std::string& name, yyjson_val* a, yyjson_val* b, double atol, double rtol, bool types) {
    Cmp c{0, 0, 0.0, atol};
    cmp_json(name, a, b, atol, rtol, types, &c);
    report(c.bad == 0, name, std::to_string(c.leaves - c.bad) + " values agree", std::to_string(c.leaves) + " values",
           c.maxerr, c.tol_at_max);
}

// A mutable value made here, compared through its JSON text.
static void check_json_mut(const std::string& name, yyjson_mut_doc* d, yyjson_mut_val* a, yyjson_val* b, double atol,
                           double rtol, bool types) {
    std::string t = json_text(d, a);
    yyjson_doc* ad = yyjson_read(t.data(), t.size(), 0);
    check_json(name, ad ? yyjson_doc_get_root(ad) : nullptr, b, atol, rtol, types);
    if (ad) yyjson_doc_free(ad);
}

// ---- processing ---------------------------------------------------------------------------------------------------------

struct Call {
    uint64_t first, frames;
    std::vector<DataPiece> pieces;
};

static std::vector<Call> read_calls(yyjson_val* calls) {
    std::vector<Call> out;
    for (size_t i = 0; i < yyjson_arr_size(calls); ++i) {
        yyjson_val* c = yyjson_arr_get(calls, i);
        Call k;
        k.first = static_cast<uint64_t>(I(c, "first"));
        k.frames = static_cast<uint64_t>(I(c, "frames"));
        yyjson_val* ps = J(c, "pieces");
        for (size_t j = 0; j < yyjson_arr_size(ps); ++j) {
            yyjson_val* p = yyjson_arr_get(ps, j);
            DataPiece dp;
            dp.first_index = static_cast<uint64_t>(yyjson_get_num(yyjson_arr_get(p, 0)));
            dp.frames = static_cast<uint64_t>(yyjson_get_num(yyjson_arr_get(p, 1)));
            dp.after_break = yyjson_get_bool(yyjson_arr_get(p, 2));
            k.pieces.push_back(dp);
        }
        out.push_back(k);
    }
    return out;
}

static void check_processing() {
    yyjson_doc* doc = read_ref("main_processing.json");
    if (doc == nullptr) {
        ++g_failed;
        return;
    }
    yyjson_val* R = yyjson_doc_get_root(doc);
    const std::vector<float> x = arr32(J(R, "signal"));
    const uint32_t C = static_cast<uint32_t>(I(R, "channels"));
    const double rate = D(R, "rate");
    const uint64_t base = static_cast<uint64_t>(I(R, "base"));
    const std::vector<Call> calls = read_calls(J(R, "calls"));
    auto data_of = [&](uint64_t first) { return x.data() + (first - base) * C; };

    // helpers
    yyjson_val* v;
    size_t i, n;
    yyjson_arr_foreach(J(R, "hop"), i, n, v) {
        const int64_t nfft = yyjson_get_sint(yyjson_arr_get(v, 0));
        const double o = yyjson_get_num(yyjson_arr_get(v, 1));
        check_int("hop_from_overlap(" + std::to_string(nfft) + ", " + num_text(o) + ")", hop_from_overlap(nfft, o),
                  yyjson_get_sint(yyjson_arr_get(v, 2)));
    }
    yyjson_arr_foreach(J(R, "segments"), i, n, v) {
        const double s = yyjson_get_num(yyjson_arr_get(v, 0)), r = yyjson_get_num(yyjson_arr_get(v, 1));
        const int64_t nf = yyjson_get_sint(yyjson_arr_get(v, 2)), h = yyjson_get_sint(yyjson_arr_get(v, 3));
        check_int("segments_for_seconds(" + num_text(s) + ", " + num_text(r) + ", " + std::to_string(nf) + ", " +
                      std::to_string(h) + ")",
                  segments_for_seconds(s, r, nf, h), yyjson_get_sint(yyjson_arr_get(v, 4)));
    }
    for (int k = 0; k < kProcWindows; ++k) {
        check_num(std::string("window_enbw_bins(") + kWindowNames[k] + ")", window_enbw_bins(k), D(J(R, "enbw"), kWindowNames[k]),
                  1e-14, 1e-14);
        check_int(std::string("LOBE_HALF_WIDTH[") + kWindowNames[k] + "]", kLobeHalfWidth[k], I(J(R, "lobe"), kWindowNames[k]));
        std::vector<double> w;
        window_values(k, 16, &w);
        check_arr(std::string("window(") + kWindowNames[k] + ", 16)", w, arr(J(J(R, "windows16"), kWindowNames[k])), 1e-15, 0);
    }
    yyjson_arr_foreach(J(R, "snap"), i, n, v) {
        const double f = num_of(yyjson_arr_get(v, 0)), fs = yyjson_get_num(yyjson_arr_get(v, 1));
        const int64_t nf = yyjson_get_sint(yyjson_arr_get(v, 2));
        int64_t bin;
        const double got = snap_to_fft_bin(f, fs, nf, &bin);
        const std::string nm = "snap_to_fft_bin(" + num_text(f) + ", " + num_text(fs) + ", " + std::to_string(nf) + ")";
        check_num(nm + " frequency", got, num_of(yyjson_arr_get(v, 3)), 1e-12, 0);
        check_int(nm + " bin", bin, yyjson_get_sint(yyjson_arr_get(v, 4)));
    }

    // spectrogram
    yyjson_arr_foreach(J(R, "spectrogram"), i, n, v) {
        yyjson_val* cfg = J(v, "cfg");
        const std::string nm = "spectrogram[" + std::to_string(i) + "]";
        Spectrogram g;
        spectrogram_init(&g, rate, C);
        const std::string win = Str(cfg, "window");
        spectrogram_configure(&g, D(cfg, "nfft"), win.c_str(), D(cfg, "overlap"), D(cfg, "channel"), kNaN, nullptr);
        check_int(nm + " nfft", g.nfft, I(v, "nfft"));
        check_int(nm + " hop", g.hop, I(v, "hop"));
        check_int(nm + " average", g.average, I(v, "average"));
        check_int(nm + " bins", spectrogram_bins(&g), I(v, "bins"));
        check_num(nm + " row_interval", spectrogram_row_interval(&g), D(v, "row_interval"), 1e-15, 0);
        yyjson_val* takes = J(v, "takes");
        for (size_t c = 0; c < calls.size(); ++c) {
            spectrogram_feed(&g, calls[c].first, data_of(calls[c].first), calls[c].pieces.data(),
                             static_cast<uint32_t>(calls[c].pieces.size()));
            std::vector<float> rows;
            std::vector<uint8_t> flags;
            double t0 = 0;
            const bool got = spectrogram_take(&g, &rows, &flags, &t0);
            yyjson_val* t = yyjson_arr_get(takes, c);
            const std::string tn = nm + " take " + std::to_string(c);
            if (yyjson_is_null(t)) {
                check_int(tn + " rows (none)", got ? 1 : 0, 0);
                continue;
            }
            check_int(tn + " rows", static_cast<int64_t>(flags.size()), I(t, "n"));
            std::string fl, fr;
            for (uint8_t f : flags) fl += static_cast<char>('0' + f);
            yyjson_val* fv;
            size_t fi, fn;
            yyjson_arr_foreach(J(t, "flags"), fi, fn, fv) fr += static_cast<char>('0' + yyjson_get_sint(fv));
            check_str(tn + " flags", fl, fr);
            check_num(tn + " t0", t0, D(t, "t0"), 1e-12, 0);
            const uint32_t B = spectrogram_bins(&g);
            std::vector<double> mine;
            yyjson_val* pv;
            size_t pi, pn;
            yyjson_arr_foreach(J(t, "pick"), pi, pn, pv) {
                const size_t r = static_cast<size_t>(yyjson_get_sint(pv));
                for (uint32_t k = 0; k < B; ++k) mine.push_back(r < flags.size() ? rows[r * B + k] : kNaN);
            }
            // dBFS in float32: rounding of the last float32 bit (8e-6 dB at 100 dB) and of the FFT's double sums
            check_arr(tn + " rows (dBFS, picked)", mine, arr(J(t, "rows")), 2e-5, 0);
        }
        spectrogram_free(&g);
    }

    // scope
    yyjson_val* chunks = J(R, "scope_chunks");
    yyjson_arr_foreach(J(R, "scope"), i, n, v) {
        yyjson_val* cfg = J(v, "cfg");
        const std::string nm = "scope[" + std::to_string(i) + "]";
        const uint32_t pixels = static_cast<uint32_t>(I(v, "pixels"));
        Scope s;
        scope_init(&s, rate, C);
        scope_configure(&s, D(cfg, "span"), name_index(kScopeModes, 3, Str(cfg, "mode").c_str()), D(cfg, "level"),
                        D(cfg, "channel"), name_index(kScopeSlopes, 2, Str(cfg, "slope").c_str()), D(cfg, "position"),
                        D(cfg, "holdoff"));
        int discrete_bad = 0, steps = 0;
        double x0_err = 0, val_err = 0;
        yyjson_val* st;
        size_t si, sn;
        yyjson_arr_foreach(J(v, "steps"), si, sn, st) {
            yyjson_val* ch = yyjson_arr_get(chunks, si);
            const uint64_t first = static_cast<uint64_t>(yyjson_get_num(yyjson_arr_get(ch, 0)));
            const uint64_t frames = static_cast<uint64_t>(yyjson_get_num(yyjson_arr_get(ch, 1)));
            DataPiece p{first, frames, yyjson_get_bool(yyjson_arr_get(ch, 2))};
            const std::string a = Str(st, "action");
            if (a == "single") scope_single(&s);
            if (a == "run") scope_run(&s);
            if (a == "stop") scope_stop(&s);
            scope_feed(&s, first, data_of(first), &p, 1);
            const RefScopeTrace* tr = scope_trace(&s, pixels);
            ++steps;
            const std::string sn2 = nm + " step " + std::to_string(si);
            bool ok = Str(st, "run_state") == kScopeRuns[s.run_state] && I(st, "triggered") == (s.triggered ? 1 : 0) &&
                      I(st, "seq") == static_cast<int64_t>(s.last_seq) && I(st, "first") == s.last_first_index &&
                      (J(st, "x0") != nullptr) == (tr != nullptr);
            if (ok && tr != nullptr) {
                ok = I(st, "minmax") == (tr->minmax ? 1 : 0) && I(st, "channels") == tr->channels &&
                     I(st, "points") == tr->points;
                x0_err = std::max(x0_err, std::fabs(tr->x0 - D(st, "x0")) + std::fabs(tr->dx - D(st, "dx")));
                std::vector<double> ref = arr(J(st, "values"));
                if (ref.size() != tr->values.size()) {
                    ok = false;
                } else {
                    for (size_t k = 0; k < ref.size(); ++k) val_err = std::max(val_err, std::fabs(tr->values[k] - ref[k]));
                }
            }
            if (!ok) {
                ++discrete_bad;
                detail(sn2 + " (run state, trigger, sequence, first frame, trace shape)",
                       std::string(kScopeRuns[s.run_state]) + " seq " + std::to_string(s.last_seq) + " first " +
                           std::to_string(s.last_first_index) + (tr ? " trace" : " none"),
                       Str(st, "run_state") + " seq " + std::to_string(I(st, "seq")) + " first " +
                           std::to_string(I(st, "first")) + (J(st, "x0") ? " trace" : " none"),
                       1.0, 0.0);
            }
        }
        report(discrete_bad == 0, nm + " run states, triggers, sequences, first frames, trace shapes",
               std::to_string(steps - discrete_bad) + " steps agree", std::to_string(steps) + " steps", discrete_bad, 0);
        check_num(nm + " x0 and dx (largest error over the steps)", x0_err, 0.0, 1e-12, 0);
        check_num(nm + " trace values (largest error over the steps; float32 copies)", val_err, 0.0, 0.0, 0);
    }

    // spectrum
    yyjson_arr_foreach(J(R, "spectrum"), i, n, v) {
        yyjson_val* cfg = J(v, "cfg");
        const std::string nm = "spectrum[" + std::to_string(i) + "]";
        Spectrum sp;
        spectrum_init(&sp, rate, C);
        yyjson_val* pair = J(cfg, "pair");
        const std::string wk = Str(cfg, "window_kind"), md = Str(cfg, "mode"), lb = Str(cfg, "length_by"),
                          cr = Str(cfg, "cross");
        spectrum_configure(&sp, D(cfg, "nfft"), J(cfg, "window_kind") ? window_code(wk.c_str()) : -1,
                           J(cfg, "mode") ? name_index(kAverageModes, 4, md.c_str()) : -1,
                           J(cfg, "length_by") ? name_index(kLengths, 3, lb.c_str()) : -1, D(cfg, "count"),
                           D(cfg, "seconds"), J(cfg, "cross") ? name_index(kCrossKinds, 3, cr.c_str()) : -1,
                           pair != nullptr, pair ? num_of(yyjson_arr_get(pair, 0)) : 0,
                           pair ? num_of(yyjson_arr_get(pair, 1)) : 0, D(cfg, "overlap"));
        check_int(nm + " nfft", sp.nfft, I(v, "nfft"));
        check_int(nm + " hop", sp.hop, I(v, "hop"));
        check_num(nm + " enbw_bins", sp.enbw_bins, D(v, "enbw_bins"), 0, 1e-13);
        check_int(nm + " pair a", sp.pair[0], yyjson_get_sint(yyjson_arr_get(J(v, "pair"), 0)));
        check_int(nm + " pair b", sp.pair[1], yyjson_get_sint(yyjson_arr_get(J(v, "pair"), 1)));
        check_str(nm + " cross", kCrossKinds[sp.cross], Str(v, "cross_kind"));
        const int64_t hold_after = I(v, "hold_after");
        yyjson_val* steps = J(v, "steps");
        for (size_t c = 0; c < calls.size(); ++c) {
            spectrum_feed(&sp, calls[c].first, data_of(calls[c].first), calls[c].pieces.data(),
                          static_cast<uint32_t>(calls[c].pieces.size()));
            yyjson_val* st = yyjson_arr_get(steps, c);
            const std::string sn2 = nm + " after call " + std::to_string(c);
            check_int(sn2 + " segments", sp.segments, I(st, "segments"));
            check_int(sn2 + " total", sp.total, I(st, "total"));
            check_int(sn2 + " target", spectrum_target(&sp), I(st, "target"));
            check_int(sn2 + " complete", spectrum_complete(&sp) ? 1 : 0, I(st, "complete"));
            check_num(sn2 + " equivalent_segments", spectrum_equivalent_segments(&sp), D(st, "equivalent_segments"), 0, 1e-12);
            check_num(sn2 + " data_seconds", spectrum_data_seconds(&sp), D(st, "data_seconds"), 1e-15, 0);
            std::vector<double> p;
            const bool has = spectrum_power(&sp, &p);
            check_int(sn2 + " has a power spectrum", has ? 1 : 0, J(st, "rows") ? 1 : 0);
            if (has && J(st, "power")) check_arr(sn2 + " power (FS^2)", p, arr(J(st, "power")), 0, 1e-10);
            if (has && J(st, "rows")) {
                std::vector<float> db;
                uint32_t rows = 0;
                bool cross = false;
                spectrum_dbfs(&sp, &db, &rows, &cross);
                check_int(sn2 + " dBFS rows", rows, I(st, "rows"));
                check_int(sn2 + " cross row", cross ? 1 : 0, I(st, "cross"));
                if (J(st, "dbfs")) check_arr(sn2 + " dBFS (float32)", std::vector<double>(db.begin(), db.end()), arr(J(st, "dbfs")), 2e-5, 0);
                std::vector<double> g;
                if (J(st, "cross_power")) {
                    check_int(sn2 + " has a cross-spectrum", spectrum_cross_power(&sp, &g) ? 1 : 0, 1);
                    check_arr(sn2 + " cross-spectrum (re, im)", g, arr(J(st, "cross_power")), 0, 1e-10);
                }
                yyjson_val* peaks = J(st, "peaks");
                for (uint32_t ch = 0; ch < 2; ++ch) {
                    double f = kNaN, l = kNaN;
                    spectrum_peak(&sp, p, ch, 10.0, &f, &l);
                    yyjson_val* pk = yyjson_arr_get(peaks, ch);
                    check_num(sn2 + " peak " + std::to_string(ch) + " frequency", f, D(pk, "freq_hz"), 0, 1e-12);
                    check_num(sn2 + " peak " + std::to_string(ch) + " level", l, D(pk, "level_dbfs"), 1e-9, 0);
                }
            }
            if (hold_after == static_cast<int64_t>(c)) sp.hold = true;
        }
        yyjson_val* st = yyjson_arr_get(steps, calls.size());
        const bool trig = spectrum_feed_triggered(&sp, x.data(), x.size() / C);
        check_int(nm + " feed_triggered", trig ? 1 : 0, I(st, "triggered_ok"));
        check_int(nm + " after feed_triggered segments", sp.segments, I(st, "segments"));
        check_int(nm + " after feed_triggered total", sp.total, I(st, "total"));
        std::vector<double> p;
        if (spectrum_power(&sp, &p) && J(st, "power")) check_arr(nm + " after feed_triggered power", p, arr(J(st, "power")), 0, 1e-10);
        spectrum_free(&sp);
    }
    yyjson_arr_foreach(J(R, "spectrum_configure"), i, n, v) {
        yyjson_val* cfg = J(v, "cfg");
        const std::string nm = "spectrum configure[" + std::to_string(i) + "]";
        Spectrum sp;
        spectrum_init(&sp, rate, static_cast<uint32_t>(I(v, "channels")));
        yyjson_val* pair = J(cfg, "pair");
        const std::string wk = Str(cfg, "window_kind"), md = Str(cfg, "mode"), lb = Str(cfg, "length_by"),
                          cr = Str(cfg, "cross");
        spectrum_configure(&sp, D(cfg, "nfft"), J(cfg, "window_kind") ? window_code(wk.c_str()) : -1,
                           J(cfg, "mode") ? name_index(kAverageModes, 4, md.c_str()) : -1,
                           J(cfg, "length_by") ? name_index(kLengths, 3, lb.c_str()) : -1, D(cfg, "count"),
                           D(cfg, "seconds"), J(cfg, "cross") ? name_index(kCrossKinds, 3, cr.c_str()) : -1,
                           pair != nullptr, pair ? num_of(yyjson_arr_get(pair, 0)) : 0,
                           pair ? num_of(yyjson_arr_get(pair, 1)) : 0, D(cfg, "overlap"));
        check_int(nm + " nfft", sp.nfft, I(v, "nfft"));
        check_str(nm + " window", kWindowNames[sp.window_kind], Str(v, "window"));
        check_num(nm + " overlap", sp.overlap, D(v, "overlap"), 0, 0);
        check_str(nm + " mode", kAverageModes[sp.mode], Str(v, "mode"));
        check_str(nm + " length_by", kLengths[sp.length_by], Str(v, "length_by"));
        check_int(nm + " count", sp.count, I(v, "count"));
        check_num(nm + " seconds", sp.seconds, D(v, "seconds"), 0, 0);
        check_str(nm + " cross", kCrossKinds[sp.cross], Str(v, "cross"));
        check_int(nm + " pair a", sp.pair[0], yyjson_get_sint(yyjson_arr_get(J(v, "pair"), 0)));
        check_int(nm + " pair b", sp.pair[1], yyjson_get_sint(yyjson_arr_get(J(v, "pair"), 1)));
        spectrum_free(&sp);
    }

    // fractional-octave bands
    yyjson_val* bands = J(R, "bands");
    const std::vector<double> p0 = arr(J(bands, "p"));
    yyjson_arr_foreach(J(bands, "cases"), i, n, v) {
        std::vector<double> fc, lo, hi, db;
        fractional_octave_bands(p0.data(), static_cast<uint32_t>(p0.size()), rate, 8192, D(bands, "enbw"),
                                static_cast<int>(I(v, "b")), D(v, "f_min"), D(v, "f_max"), &fc, &lo, &hi, &db);
        const std::string nm = "fractional_octave_bands[" + std::to_string(i) + "] (" + std::to_string(I(v, "b")) +
                               " per octave)";
        check_int(nm + " bands", static_cast<int64_t>(fc.size()), I(v, "n"));
        check_arr(nm + " fc", fc, arr(J(v, "fc")), 0, 1e-13);
        check_arr(nm + " f_lo", lo, arr(J(v, "lo")), 0, 1e-13);
        check_arr(nm + " f_hi", hi, arr(J(v, "hi")), 0, 1e-13);
        check_arr(nm + " level (dBFS)", db, arr(J(v, "db")), 1e-9, 0);
    }
    yyjson_doc_free(doc);
}

// ---- measure ------------------------------------------------------------------------------------------------------------

static void check_measure() {
    // The fundamental's main lobe by the engine's window code, as the readout's THD+N takes it (meas_lobe_by_code): every
    // window's half width, as kLobeHalfWidth gives it, 7 bins for the default Flat top, HFT144D (plan Section 83.4).
    for (int k = 0; k < kProcWindows; ++k)
        check_int(std::string("meas_lobe_by_code(") + kWindowNames[k] + ")", meas_lobe_by_code(k, -1), kLobeHalfWidth[k]);
    check_int("meas_lobe_by_code: a code beyond the windows takes the default", meas_lobe_by_code(kProcWindows, 5), 5);
    {
        // A sine of 0.5 FS half a bin off bin 1000 at N = 8192 and 48 kHz under HFT144D, its one-sided power per bin
        // c_k |X_k|^2 / S_1^2 as the engine gives it, from a direct DFT: with the window's own half width its THD+N lies
        // at the window's floor; with 5 bins part of its own lobe counts as noise.
        const uint32_t N = 8192, B = N / 2 + 1;
        const double fs = 48000.0, kf = 1000.5, pi = std::acos(-1.0);
        const int win = window_code("hft144d");
        std::vector<double> w, cs(N), sn(N), x(N), p(B);
        window_values(win, N, &w);
        double s1 = 0.0;
        for (uint32_t n = 0; n < N; ++n) {
            s1 += w[n];
            x[n] = 0.5 * std::sin(2.0 * pi * kf * n / N) * w[n];
            cs[n] = std::cos(2.0 * pi * n / N);
            sn[n] = std::sin(2.0 * pi * n / N);
        }
        for (uint32_t k = 0; k < B; ++k) {
            double re = 0.0, im = 0.0;
            uint32_t m = 0;  // k n mod N
            for (uint32_t n = 0; n < N; ++n) {
                re += x[n] * cs[m];
                im -= x[n] * sn[m];
                m += k;
                if (m >= N) m -= N;
            }
            p[k] = (k == 0 || k == N / 2 ? 1.0 : 2.0) * (re * re + im * im) / (s1 * s1);
        }
        const MeasSpectrum ok = meas_spectrum(p.data(), B, fs, N, window_enbw_bins(win), meas_lobe_by_code(win, 5));
        const MeasSpectrum narrow = meas_spectrum(p.data(), B, fs, N, window_enbw_bins(win), 5);
        std::printf("    HFT144D, a sine half a bin off: THD+N %.1f dB with the window's half width, %.1f dB with 5 bins\n",
                    ok.thdn_db, narrow.thdn_db);
        check_num("HFT144D, a sine half a bin off: THD+N with the window's half width below -120 dB (1 = yes)",
                  ok.thdn_db < -120.0 ? 1 : 0, 1, 0);
        check_num("  its level, 20 log10 0.5 (dBFS)", ok.level_dbfs, 20.0 * std::log10(0.5), 0.01);
        check_num("  with 5 bins, part of its own lobe counted as noise: THD+N above -70 dB (1 = yes)",
                  narrow.thdn_db > -70.0 ? 1 : 0, 1, 0);
    }
    yyjson_doc* doc = read_ref("main_measure.json");
    if (doc == nullptr) {
        ++g_failed;
        return;
    }
    yyjson_val* R = yyjson_doc_get_root(doc);
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    // The inputs are the same doubles, so the results agree to the rounding of sums taken in another order.
    const double atol = 1e-9, rtol = 1e-9;
    yyjson_val* v;
    size_t i, n;
    yyjson_arr_foreach(J(R, "cases"), i, n, v) {
        const std::vector<double> p = arr(J(v, "p"));
        const uint32_t B = static_cast<uint32_t>(p.size());
        const double fs = D(v, "fs"), nfft = D(v, "nfft"), enbw = D(v, "enbw"), f_lo = D(v, "f_lo"), f_hi = D(v, "f_hi");
        const int lobe = static_cast<int>(I(v, "lobe")), harm = static_cast<int>(I(v, "harmonics"));
        const std::string nm = "measure " + Str(v, "name");
        MeasSpectrum ms = meas_spectrum(p.data(), B, fs, nfft, enbw, lobe, f_lo, f_hi, harm);
        check_json_mut(nm + " spectrum", d, meas_spectrum_json(d, &ms), J(v, "spectrum"), atol, rtol, false);
        MeasIntermod im = meas_intermod(p.data(), B, fs, nfft, enbw, lobe, f_lo, f_hi);
        check_json_mut(nm + " intermod", d, meas_intermod_json(d, &im), J(v, "intermod"), atol, rtol, false);
        MeasMultitone mt = meas_multitone_tdn(p.data(), B, fs, nfft, enbw, lobe, f_lo, f_hi);
        check_json_mut(nm + " multitone", d, meas_multitone_json(d, &mt), J(v, "multitone"), atol, rtol, false);
    }
    yyjson_arr_foreach(J(R, "crosstalk"), i, n, v) {
        const std::vector<double> p = arr(J(v, "p"));
        const uint32_t C = static_cast<uint32_t>(I(v, "channels"));
        std::vector<MeasCrosstalk> xt = meas_crosstalk(p.data(), C, static_cast<uint32_t>(p.size() / C), D(v, "fs"),
                                                       D(v, "nfft"), D(v, "enbw"), static_cast<int>(I(v, "lobe")));
        yyjson_mut_val* a = yyjson_mut_arr(d);
        for (const MeasCrosstalk& x : xt) yyjson_mut_arr_append(a, meas_crosstalk_json(d, &x));
        check_json_mut("measure crosstalk " + Str(v, "name"), d, a, J(v, "result"), atol, rtol, false);
    }
    yyjson_val* W = J(R, "waveform");
    const std::vector<float> wsig = arr32(J(W, "signal"));
    yyjson_arr_foreach(J(W, "cases"), i, n, v) {
        const uint32_t C = static_cast<uint32_t>(I(v, "channels"));
        const uint64_t frames = static_cast<uint64_t>(I(v, "frames"));
        std::vector<double> hints;
        yyjson_val* hv = J(v, "hints");
        if (hv && yyjson_is_arr(hv))
            for (size_t k = 0; k < yyjson_arr_size(hv); ++k) hints.push_back(num_of(yyjson_arr_get(hv, k)));
        std::vector<MeasWaveform> w = meas_waveform(wsig.data(), frames, C, 48000.0, hints.empty() ? nullptr : hints.data(),
                                                    static_cast<uint32_t>(hints.size()));
        yyjson_mut_val* a = yyjson_mut_arr(d);
        for (const MeasWaveform& m : w) yyjson_mut_arr_append(a, meas_waveform_json(d, &m));
        check_json_mut("measure waveform " + Str(v, "name"), d, a, J(v, "result"), atol, rtol, false);
    }
    yyjson_arr_foreach(J(R, "freqs"), i, n, v) {
        const uint32_t ch = static_cast<uint32_t>(I(v, "channel"));
        const uint64_t frames = static_cast<uint64_t>(I(v, "frames"));
        std::vector<double> y(frames);
        for (uint64_t k = 0; k < frames; ++k) y[k] = wsig[k * 6 + ch];
        const std::string nm = "channel " + std::to_string(ch) + ", " + std::to_string(frames) + " frames";
        check_num("peak_frequency " + nm, meas_peak_frequency(y.data(), frames, 48000.0), D(v, "peak"), 0, 1e-9);
        check_num("crossing_frequency " + nm, meas_crossing_frequency(y.data(), frames, 48000.0, kNaN), D(v, "crossing"), 0, 1e-9);
    }
    // A constant trace holds no line, digital silence and a constant offset alike (performance_review.md, "Suggested
    // optimizations", C9): NaN, found before any transform.
    for (const double v0 : {0.0, 0.25, -1.0 / 32768.0}) {
        const std::vector<double> y(4096, v0);
        check_num("peak_frequency of a constant " + num_text(v0), meas_peak_frequency(y.data(), y.size(), 48000.0), kNaN, 0);
    }
    // Pulse measurements (framework_plan.md, Section 51) on a trapezoid train whose values follow in closed form: low
    // -0.4, high 0.6, a 20-frame rising ramp from frame 50 with a one-frame spike to 0.7 at its top (frame 70), the
    // top held to frame 220, a 10-frame falling ramp, the period 480 frames (100 Hz at 48 kHz), four periods. The state
    // levels are the centres of the histogram's modal bins (pp = 1.1, bins of 0.011): low -0.4 + 0.5 * 0.011, high
    // -0.4 + 90.5 * 0.011 (0.6 lies in bin floor(1.0 / 1.1 * 100) = 90), so the step is 0.99. On a ramp of slope 1/20
    // per frame the 10-to-90 % rise takes 20 * 0.8 * 0.99 frames, the fall 10 * 0.8 * 0.99 frames; the 50 % level
    // low + 0.495 is crossed upwards at 50 + 20 (level + 0.4) and downwards at 220 + 10 (0.6 - level); the overshoot
    // is (0.7 - high) / 0.99.
    {
        const double fs = 48000.0;
        const uint32_t period = 480, periods = 4;
        std::vector<float> x(period * periods);
        for (uint32_t k = 0; k < x.size(); ++k) {
            const double t = k % period;
            double y = -0.4;
            if (t >= 50 && t < 70) y = -0.4 + (t - 50) / 20.0;
            else if (t == 70) y = 0.7;
            else if (t > 70 && t < 220) y = 0.6;
            else if (t >= 220 && t < 230) y = 0.6 - (t - 220) / 10.0;
            x[k] = static_cast<float>(y);
        }
        const MeasWaveform w = meas_waveform(x.data(), x.size(), 1, fs, nullptr, 0)[0];
        const double bw = 1.1 / 100.0, low = -0.4 + 0.5 * bw, high = -0.4 + 90.5 * bw, step = high - low;
        const double l50 = low + 0.5 * step, up = 50.0 + 20.0 * (l50 + 0.4), down = 220.0 + 10.0 * (0.6 - l50);
        const double tol_lv = 1e-6, tol_s = 1e-6 / fs;  // float samples: a millionth of a frame
        check_num("pulse trapezoid: low level", w.low, low, tol_lv);
        check_num("pulse trapezoid: high level", w.high, high, tol_lv);
        check_num("pulse trapezoid: rise time 10 to 90 % (s)", w.rise_s, 20.0 * 0.8 * step / fs, tol_s);
        check_num("pulse trapezoid: fall time 90 to 10 % (s)", w.fall_s, 10.0 * 0.8 * step / fs, tol_s);
        check_num("pulse trapezoid: overshoot (%)", w.overshoot_pct, (0.7 - high) / step * 100.0, 1e-4);
        check_num("pulse trapezoid: width at 50 % (s)", w.width_s, (down - up) / fs, tol_s);
        check_num("pulse trapezoid: frequency (Hz)", w.freq_hz, fs / period, 1e-6, 1e-6);
        check_num("pulse trapezoid: duty cycle = width x frequency (%)", w.duty_pct, w.width_s * w.freq_hz * 100.0, 1e-9);
        // no level is given for a constant (no peak-to-peak range for the histogram)
        std::vector<float> dc(1000, 0.25f);
        const MeasWaveform c = meas_waveform(dc.data(), dc.size(), 1, fs, nullptr, 0)[0];
        check_num("pulse of a constant: no low level (NaN = none)", c.low, kNaN, 0);
        check_num("pulse of a constant: no rise time (NaN = none)", c.rise_s, kNaN, 0);
        // a sine spends about 41 % of its time within a tenth of the step of its levels (|x| > 0.8 A), under the half
        // a pulse train needs: no pulse values
        std::vector<float> sine(4800);
        for (size_t k = 0; k < sine.size(); ++k) sine[k] = static_cast<float>(0.5 * std::sin(2.0 * 3.14159265358979 * 1000.0 * k / fs));
        const MeasWaveform s = meas_waveform(sine.data(), sine.size(), 1, fs, nullptr, 0)[0];
        check_num("pulse of a sine: no low level (NaN = none)", s.low, kNaN, 0);
        check_num("pulse of a sine: no rise time (NaN = none)", s.rise_s, kNaN, 0);
        check_num("pulse of a sine: its frequency still read (Hz)", s.freq_hz, 1000.0, 1e-6, 1e-6);
    }
    // The correlation peak (Sections 51, 145.8): a parabola through the largest point and its neighbours finds the
    // vertex of a sampled parabola exactly; lags count from the centre index, a positive lag meaning the second input
    // is later.
    {
        auto meas_correlation_peak = [](const float* r, uint32_t n, uint32_t c, double fs, double lim) {
            return meas_correlation_peak_range(r, n, c, fs, -lim, lim, false);
        };
        const double fs = 48000.0;
        const uint32_t nr = 201, centre = 100;
        for (double lag : {37.3, -12.75, 0.0}) {
            std::vector<float> r(nr);
            for (uint32_t k = 0; k < nr; ++k) {
                const double dk = static_cast<double>(k) - centre - lag;
                r[k] = static_cast<float>(std::max(0.8 - 0.01 * dk * dk, -0.2));
            }
            const MeasCorrelation m = meas_correlation_peak(r.data(), nr, centre, fs, 1e9);  // the whole row
            const std::string nm = "correlation peak of a parabola at lag " + num_text(lag);
            check_num(nm + ": valid", m.valid ? 1.0 : 0.0, 1.0, 0);
            check_num(nm + ": lag (frames)", m.lag_frames, lag, 1e-5);
            check_num(nm + ": delay (s)", m.delay_s, lag / fs, 1e-5 / fs);
            check_num(nm + ": peak", m.peak, 0.8, 1e-6);
        }
        // An inverted pair (plan Section 85.6): the value of largest magnitude is the negative parabola's vertex, and
        // the height keeps its sign.
        for (double lag : {37.3, -12.75}) {
            std::vector<float> r(nr);
            for (uint32_t k = 0; k < nr; ++k) {
                const double dk = static_cast<double>(k) - centre - lag;
                r[k] = static_cast<float>(-std::max(0.8 - 0.01 * dk * dk, -0.2));
            }
            const MeasCorrelation m = meas_correlation_peak(r.data(), nr, centre, fs, 1e9);
            const std::string nm = "correlation peak of a negative parabola at lag " + num_text(lag);
            check_num(nm + ": valid", m.valid ? 1.0 : 0.0, 1.0, 0);
            check_num(nm + ": lag (frames)", m.lag_frames, lag, 1e-5);
            check_num(nm + ": peak, negative", m.peak, -0.8, 1e-6);
        }
        std::vector<float> zero(nr, 0.0f);
        check_num("correlation peak of a row of zeros: valid (0 = no)",
                  meas_correlation_peak(zero.data(), nr, centre, fs, 1e9).valid ? 1.0 : 0.0, 0.0, 0);
        std::vector<float> edge(nr, 0.0f);
        edge[0] = 1.0f;
        const MeasCorrelation e = meas_correlation_peak(edge.data(), nr, centre, fs, 1e9);
        check_num("correlation peak at the first lag: lag (frames, no interpolation)", e.lag_frames, -100.0, 0);
        // The lags sought (framework_plan.md, Section 91): artifacts of larger magnitude at the row's edges, beyond
        // 0.7 of its 100 lags each side, are left out, and the peak inside is found as before; over the whole row the
        // larger artifact wins.
        std::vector<float> art(nr);
        for (uint32_t k = 0; k < nr; ++k) {
            const double dk = static_cast<double>(k) - centre - 20.4;
            art[k] = static_cast<float>(std::max(0.6 - 0.01 * dk * dk, -0.2));
        }
        art[0] = 0.95f;        // lag -100
        art[nr - 1] = -0.99f;  // lag +100
        const MeasCorrelation in = meas_correlation_peak(art.data(), nr, centre, fs, kCorrSearchFraction * 100.0);
        check_num("correlation peak within 0.7 of the lags, artifacts at the edges: lag (frames)", in.lag_frames, 20.4,
                  1e-5);
        check_num("  its height", in.peak, 0.6, 1e-6);
        const MeasCorrelation all = meas_correlation_peak(art.data(), nr, centre, fs, 1e9);
        check_num("  over the whole row, the artifact at lag +100 instead (frames)", all.lag_frames, 100.0, 0);
        // a magnitude still rising at the limit: the value there, no parabola reaching past it
        std::vector<float> ramp(nr);
        for (uint32_t k = 0; k < nr; ++k) ramp[k] = 0.001f * static_cast<float>(k);
        const MeasCorrelation lim = meas_correlation_peak(ramp.data(), nr, centre, fs, 70.0);
        check_num("correlation rising at the limit of 70 lags: lag (frames, no interpolation)", lim.lag_frames, 70.0,
                  0);
        check_num("  its height, the value there", lim.peak, 0.170, 1e-6);
        check_num("correlation within a limit below one lag: lag 0 only (frames)",
                  meas_correlation_peak(art.data(), nr, centre, fs, 0.5).lag_frames, 0.0, 0);
        // a range of lags on one side, and the largest value instead of the largest magnitude (an
        // autocorrelation's echo past its first zero crossing, Section 145.8)
        const MeasCorrelation one = meas_correlation_peak_range(art.data(), nr, centre, fs, 10.0, 60.0, false);
        check_num("correlation peak within lags 10 to 60: lag (frames)", one.lag_frames, 20.4, 1e-5);
        check_num("a ramp within lags -50 to -20: the edge's lag, no parabola past it (frames)",
                  meas_correlation_peak_range(ramp.data(), nr, centre, fs, -50.0, -20.0, false).lag_frames, -20.0, 0);
        std::vector<float> echo(nr, 0.0f);
        echo[centre + 10] = -0.9f;  // a trough larger in magnitude
        echo[centre + 40] = 0.5f;   // the echo
        const MeasCorrelation pos = meas_correlation_peak_range(echo.data(), nr, centre, fs, 1.0, 70.0, true);
        check_num("largest value past a deeper trough: lag (frames)", pos.lag_frames, 40.0, 0);
        check_num("  its height", pos.peak, 0.5, 1e-6);
        check_num("largest magnitude there instead: the trough's lag (frames)",
                  meas_correlation_peak_range(echo.data(), nr, centre, fs, 1.0, 70.0, false).lag_frames, 10.0, 0);
        std::vector<float> neg(nr, -0.1f);
        check_num("no value above zero, largest value sought: valid (0 = no)",
                  meas_correlation_peak_range(neg.data(), nr, centre, fs, 1.0, 70.0, true).valid ? 1.0 : 0.0, 0.0, 0);
    }
    // The gateway's own spectrum with channel b taken with the opposite sign (plan Section 85.6): the setting starts
    // the average again, and the cross-spectrum of the same frames is exactly the negative.
    {
        const uint32_t nb = 1024;
        std::vector<float> x(2 * nb);
        for (uint32_t k = 0; k < nb; ++k) {
            const double t = static_cast<double>(k);
            x[2 * k] = static_cast<float>(0.5 * std::sin(2.0 * 3.14159265358979 * 37.0 * t / nb));
            x[2 * k + 1] = static_cast<float>(0.25 * std::sin(2.0 * 3.14159265358979 * 37.0 * t / nb + 0.7) +
                                              0.01 * std::cos(0.37 * t));
        }
        Spectrum sp;
        spectrum_init(&sp, 48000.0, 2);
        spectrum_configure(&sp, nb, window_code("hann"), SPEC_LINEAR, LEN_UNBOUNDED, 1, 1.0, XS_REAL, true, 0, 1, 0.5);
        std::vector<double> g0, g1;
        spectrum_feed_triggered(&sp, x.data(), nb);
        check_int("own spectrum: a cross-spectrum (1 = yes)", spectrum_cross_power(&sp, &g0) ? 1 : 0, 1);
        spectrum_set_invert(&sp, true);
        check_int("own spectrum, b taken with the opposite sign: the average starts again (segments)", sp.segments, 0);
        spectrum_feed_triggered(&sp, x.data(), nb);
        check_int("own spectrum, b taken with the opposite sign: a cross-spectrum (1 = yes)",
                  spectrum_cross_power(&sp, &g1) ? 1 : 0, 1);
        double worst = 0.0, big = 0.0;
        for (size_t k = 0; k < g0.size() && k < g1.size(); ++k) {
            worst = std::max(worst, std::fabs(g0[k] + g1[k]));
            big = std::max(big, std::fabs(g0[k]));
        }
        check_num("own spectrum, b taken with the opposite sign: largest |G + G'| (exactly the negative)", worst, 0.0, 0.0);
        check_int("... of a cross-spectrum that is not zero (1 = largest |G| above 0)", big > 0.0 ? 1 : 0, 1);
        spectrum_free(&sp);
    }
    yyjson_arr_foreach(J(R, "a_weighting"), i, n, v) {
        const double f = yyjson_get_num(yyjson_arr_get(v, 0));
        check_num("a_weighting_power(" + num_text(f) + ")", a_weighting_power(f), yyjson_get_num(yyjson_arr_get(v, 1)), 1e-300, 1e-13);
    }
    // Dynamic intermodulation (DIM 30) on y = x + a2 x^2 + a3 x^3:
    // 1) Exact analytic check at 192 kHz (oversampled 4x, nfft = 12800, rect window): verifies d2_pct, d3_pct,
    //    dim_pct and dim_db against closed-form harmonic-beating amplitudes.
    // 2) Windowed off-bin check using the real arb_preset("dim30", &dec, 96000.0) waveform with Blackman-Harris
    //    7-term window at nfft = 16384 (where 3.15 kHz is off-bin), verifying meas_spectrum detects DIM and
    //    suppresses the conflicting IMD Power reading.
    {
        const double fs_dim = 192000.0, fc = 30000.0, aq = 0.6, as = 0.15, a2 = 1e-3, a3 = 1e-3;
        const uint32_t nfft = 12800, os = 4, nos = nfft * os;
        const double df = fs_dim / nfft;
        const double pi = 3.14159265358979323846;
        std::vector<double> x(nos, 0.0), y(nos, 0.0), X(nos + 2, 0.0), work(nos, 0.0);
        std::vector<double> c_sq;
        std::vector<std::pair<int, std::complex<double>>> Q;
        double xq_sq_sum = 0.0;
        for (int h = 1; h * 3150.0 < 0.5 * fs_dim; h += 2) {
            const double f = 3150.0 * h, r = f / fc;
            const double cm = aq * (4.0 / (pi * h)) / std::sqrt(1.0 + r * r);
            const double ph = -std::atan(r);
            c_sq.push_back(cm);
            const std::complex<double> zm = std::polar(cm, ph);
            const std::complex<double> qpos = zm / std::complex<double>(0.0, 2.0);
            Q.push_back({h, qpos});
            Q.push_back({-h, std::conj(qpos)});
            xq_sq_sum += 0.5 * cm * cm;  // E[x_q^2] = sum_m C_m^2 / 2
            const double w = 2.0 * pi * f / (fs_dim * os);
            for (uint32_t t = 0; t < nos; ++t) x[t] += cm * std::sin(w * t + ph);
        }
        const double ws = 2.0 * pi * 15000.0 / (fs_dim * os);
        for (uint32_t t = 0; t < nos; ++t) {
            x[t] += as * std::sin(ws * t);
            y[t] = x[t] + a2 * x[t] * x[t] + a3 * x[t] * x[t] * x[t];
        }
        FftRealD* fp = fft_reald_create(nos);
        fft_reald_forward(fp, y.data(), X.data(), work.data());
        fft_reald_destroy(fp);
        std::vector<double> p(nfft / 2 + 1, 0.0);
        for (uint32_t k = 1; k <= nfft / 2; ++k) {
            const double re = X[2 * k] / nos, im = X[2 * k + 1] / nos;
            p[k] = 2.0 * (re * re + im * im);
        }
        // Expected 2nd-order products at (1, 3, 5, 7, 9) fq +- fs have amplitude a2 * C_m * as.
        double p2_ref = 0.0;
        for (int idx : {0, 1, 2, 3, 4}) {  // m = 1, 3, 5, 7, 9
            const double a = a2 * c_sq[idx] * as;
            p2_ref += 0.5 * a * a;
        }
        // Expected 3rd-order products at |fs - n fq| (n = 2, 4, 6, 8) from 3 a3 x_q^2 x_s have amplitude 3 a3 as |S_n|.
        double p3_ref = 0.0;
        for (int n_ev : {2, 4, 6, 8}) {
            std::complex<double> sn(0.0, 0.0);
            for (const auto& a : Q)
                for (const auto& b : Q)
                    if (a.first + b.first == n_ev) sn += a.second * b.second;
            const double amp3 = 3.0 * a3 * as * std::abs(sn);
            p3_ref += 0.5 * amp3 * amp3;
        }
        const double as_eff = as * (1.0 + 0.75 * a3 * as * as + 3.0 * a3 * xq_sq_sum);
        const double ps_ref = 0.5 * as_eff * as_eff;
        const double d2_ref = 100.0 * std::sqrt(p2_ref / ps_ref);
        const double d3_ref = 100.0 * std::sqrt(p3_ref / ps_ref);
        const double dim_ref = 100.0 * std::sqrt((p2_ref + p3_ref) / ps_ref);
        const double dim_db_ref = 10.0 * std::log10((p2_ref + p3_ref) / ps_ref);
        const MeasDim dm = meas_dim(p.data(), static_cast<uint32_t>(p.size()), fs_dim, nfft, 1.0, 1);
        check_int("dim30: detected (1 = yes)", dm.valid ? 1 : 0, 1);
        check_num("dim30: fq_hz", dm.fq_hz, 3150.0, 1e-6);
        check_num("dim30: fs_hz", dm.fs_hz, 15000.0, 1e-6);
        check_num("dim30: d2_pct vs analytic", dm.d2_pct, d2_ref, 1e-6);
        check_num("dim30: d3_pct vs analytic", dm.d3_pct, d3_ref, 1e-6);
        check_num("dim30: dim_pct vs analytic", dm.dim_pct, dim_ref, 1e-6);
        check_num("dim30: dim_db vs analytic", dm.dim_db, dim_db_ref, 1e-5);
        check_int("dim30: 9 products", static_cast<int64_t>(dm.products.size()), 9);
        // Windowed off-bin integration test using the real arb_preset("dim30", 96 kHz) table + BH7 at nfft = 16384.
        ArbDecoded d30;
        ArbPrepared p30;
        check_int("dim30 preset at 96 kHz prepared (1 = ok)",
                  arb_preset("dim30", &d30, 96000.0) &&
                          arb_prepare(d30, 96000.0, ARB_RATE_NATIVE, true, 262144, &p30)
                      ? 1
                      : 0,
                  1);
        const uint32_t nw = 16384;
        std::vector<float> sig(nw * 2);
        for (uint32_t t = 0; t < sig.size(); ++t) {
            const double xv = 0.5 * static_cast<double>(p30.samples[t % p30.samples.size()]);
            sig[t] = static_cast<float>(xv + a2 * xv * xv + a3 * xv * xv * xv);
        }
        Spectrum spw;
        spectrum_init(&spw, 96000.0, 1);
        spectrum_configure(&spw, nw, window_code("blackmanharris7"), SPEC_LINEAR, LEN_UNBOUNDED, 0, 0.0, XS_OFF,
                           false, 0, 0, 0.5);
        const DataPiece pc{0, static_cast<uint64_t>(sig.size()), false};
        spectrum_feed(&spw, 0, sig.data(), &pc, 1);
        std::vector<double> pw;
        check_int("dim30 BH7 off-bin: spectrum_power ready (1 = yes)", spectrum_power(&spw, &pw) ? 1 : 0, 1);
        const MeasSpectrum msw = meas_spectrum(pw.data(), static_cast<uint32_t>(pw.size()), 96000.0, nw, spw.enbw_bins, 7);
        check_int("dim30 BH7 off-bin: dim detected (1 = yes)", msw.dim.valid ? 1 : 0, 1);
        check_int("dim30 BH7 off-bin: intermod suppressed (0 = no)", msw.intermod.valid ? 1 : 0, 0);
        check_num("dim30 BH7 off-bin: fq_hz", msw.dim.fq_hz, 3150.0, 0.5);
        check_num("dim30 BH7 off-bin: fs_hz", msw.dim.fs_hz, 15000.0, 0.5);
        check_int("dim30 BH7 off-bin: dim_pct finite and positive (1 = yes)",
                  msw.dim.dim_pct > 0.01 && msw.dim.dim_pct < 0.2 ? 1 : 0, 1);
        spectrum_free(&spw);
        // Twin sine at 3150 + 15000 Hz without square harmonics must not trigger DIM.
        std::vector<double> p_twin(nfft / 2 + 1, 0.0);
        p_twin[static_cast<size_t>(std::llround(3150.0 / df))] = 0.18;
        p_twin[static_cast<size_t>(std::llround(15000.0 / df))] = 0.01125;
        check_int("dim: pure 3.15+15 kHz twin sine rejected (0 = no)",
                  meas_dim(p_twin.data(), static_cast<uint32_t>(p_twin.size()), fs_dim, nfft, 1.0, 1).valid ? 1 : 0, 0);
    }
    yyjson_mut_doc_free(d);
    yyjson_doc_free(doc);
}

// ---- the J-test reading (framework_plan.md, Section 87; interfaces.md, Section 18.1) ------------------------------------

// The power spectrum of the J-test preset of `bits` bits at fs through the gateway's own spectrum (the 7-term
// Blackman-Harris window, half overlap, a linear average over `frames` FFT frames), with white noise of rms `noise`
// (a fixed seed) and the tone at fs/4 moved by a sinusoidal timing jitter of `jitter_pp` s peak to peak at fj Hz:
// the table's square wave of period 4 is the sine (sqrt 2 / 2) sin(pi n / 2 - 3 pi / 4) at its samples, replaced by
// the same sine with the phase beta sin(2 pi fj n / fs), beta = omega_t J / 2, whose sidebands stand at beta / 2 =
// omega_t J / 4 of the tone (Eq. 188).
static bool jtest_power(int bits, double fs, uint32_t nfft, int frames, double noise, double jitter_pp, double fj,
                        std::vector<double>* p, double* enbw, int* lobe) {
    ArbDecoded dec;
    ArbPrepared prep;
    if (!arb_preset(bits == 16 ? "jtest16" : "jtest24", &dec, fs) ||
        !arb_prepare(dec, fs, ARB_RATE_NATIVE, false, 262144, &prep) || prep.samples.size() != 192)
        return false;
    const uint64_t n = static_cast<uint64_t>(nfft) * (frames + 1) / 2;
    std::vector<float> sig(n);
    uint64_t state = 0x9E3779B97F4A7C15ULL;  // a fixed generator, so the check reads the same on every compiler
    auto uniform = [&]() {
        state ^= state << 13;
        state ^= state >> 7;
        state ^= state << 17;
        return (static_cast<double>(state >> 11) + 0.5) * (1.0 / 9007199254740992.0);
    };
    const double pi = 3.14159265358979323846, beta = 2.0 * pi * fs / 4.0 * jitter_pp / 2.0;
    for (uint64_t i = 0; i < n; ++i) {
        double x = static_cast<double>(prep.samples[i % 192]);
        if (jitter_pp > 0.0) {
            const double ph = pi * static_cast<double>(i % 4) / 2.0 - 0.75 * pi;  // the tone's phase, period 4
            const double jit = beta * std::sin(2.0 * pi * fj * static_cast<double>(i) / fs);
            x += std::sqrt(0.5) * (std::sin(ph + jit) - std::sin(ph));
        }
        if (noise > 0.0) {  // Box-Muller
            const double u1 = uniform(), u2 = uniform();
            x += noise * std::sqrt(-2.0 * std::log(u1)) * std::cos(2.0 * pi * u2);
        }
        sig[i] = static_cast<float>(x);
    }
    Spectrum sp;
    spectrum_init(&sp, fs, 1);
    const int win = window_code("blackmanharris7");
    spectrum_configure(&sp, nfft, win, SPEC_LINEAR, LEN_UNBOUNDED, 0, 0.0, XS_OFF, false, 0, 0, 0.5);
    const DataPiece pc{0, n, false};
    spectrum_feed(&sp, 0, sig.data(), &pc, 1);
    const bool ok = spectrum_power(&sp, p);
    *enbw = sp.enbw_bins;
    *lobe = meas_lobe_by_code(win, 5);
    spectrum_free(&sp);
    return ok;
}

static void check_jtest() {
    // Eq. (187) against the plan's Table 204
    check_num("jtest: expected k = 47, 24 bit (Table 204)", jtest_expected_dbc(47, 24), -171.95, 0.005);
    check_num("jtest: expected k = 1, 16 bit (Table 204)", jtest_expected_dbc(1, 16), -91.22, 0.005);
    check_num("jtest: expected k = 61, 16 bit (Table 204)", jtest_expected_dbc(61, 16), -125.43, 0.005);
    const double fs = 48000.0;
    const uint32_t nfft = 65536;
    std::vector<double> p;
    double enbw = 0.0;
    int lobe = 0;
    // without noise or jitter: every line where Eq. (187) puts it, above the floor, the lower bounds near zero
    for (int bits : {16, 24}) {
        const std::string tag = "jtest " + std::to_string(bits) + " bit, clean: ";
        if (!check_int(tag + "spectrum made (1 = yes)", jtest_power(bits, fs, nfft, 8, 0.0, 0.0, 0.0, &p, &enbw, &lobe), 1))
            continue;
        const MeasJtest m = meas_jtest(p.data(), static_cast<uint32_t>(p.size()), fs, nfft, enbw, lobe, bits, 10.0);
        check_int(tag + "valid (1 = yes)", m.valid ? 1 : 0, 1);
        check_num(tag + "rate from the tone (Hz)", m.rate_hz, fs, 1e-6);
        check_num(tag + "tone (dBFS)", m.tone_dbfs, 20.0 * std::log10(std::sqrt(0.5)), 1e-6);
        check_int(tag + "16 lines", static_cast<int64_t>(m.lines.size()), 16);
        double worst = 0.0;
        int above = 0;
        for (const MeasJtestLine& ln : m.lines) {
            worst = std::max(worst, std::isnan(ln.dbc) ? 1e9 : std::fabs(ln.dbc - ln.expected_dbc));
            above += ln.above ? 1 : 0;
        }
        check_num(tag + "largest |measured - expected| over the lines (dB)", worst, 0.0, 0.01);
        check_int(tag + "lines above the floor", above, 16);
        check_num(tag + "summary jitter, the largest lower bound (ps)", m.jitter_s * 1e12, 0.0, 0.01);
    }
    // the 24-bit J-test under a floor of white noise at D = 120 dB over fs/2 (rms 10^(-120/20) / sqrt 2): the lines
    // beside the tone lie below it (Section 87.2), so none counts there and no jitter is claimed
    {
        const std::string tag = "jtest 24 bit, noise at 120 dB: ";
        const double sigma = std::pow(10.0, -120.0 / 20.0) / std::sqrt(2.0);
        if (check_int(tag + "spectrum made (1 = yes)", jtest_power(24, fs, nfft, 32, sigma, 0.0, 0.0, &p, &enbw, &lobe), 1)) {
            const MeasJtest m = meas_jtest(p.data(), static_cast<uint32_t>(p.size()), fs, nfft, enbw, lobe, 24, 10.0);
            // the floor in a line's lobe: (2 h + 1) bins of mean sigma^2 B / (N / 2) each, over B, over the tone's 0.25
            const double fp_ref = 10.0 * std::log10((2 * lobe + 1) * sigma * sigma / (nfft / 2.0) / 0.25);
            const MeasJtestLine* l47 = nullptr;
            for (const MeasJtestLine& ln : m.lines)
                if (ln.k == 47) l47 = &ln;
            check_int(tag + "line 47 read (1 = yes)", l47 != nullptr ? 1 : 0, 1);
            if (l47 != nullptr) {
                check_num(tag + "line 47's floor (dBc) against sigma^2", l47->floor_dbc, fp_ref, 0.5);
                check_int(tag + "line 47 above the floor (0 = no)", l47->above ? 1 : 0, 0);
            }
            for (const MeasJtestLine& ln : m.lines)  // what the plan's Section 87.6 quotes
                if (ln.k <= 3)
                    std::printf("       %sline %d: measured %.3f dBc, expected %.3f dBc, floor %.3f dBc\n", tag.c_str(), ln.k,
                                ln.dbc, ln.expected_dbc, ln.floor_dbc);
            int above = 0;
            for (const MeasJtestLine& ln : m.lines) above += ln.k >= 35 && ln.above ? 1 : 0;
            check_int(tag + "lines 35 to 61 above the floor", above, 0);
            // lines 1 and 3 (-139 and -149 dBc) stand above this floor but prove no jitter: the summary claims none
            check_int(tag + "no jitter claimed: the summary 0 or none (1 = yes)",
                      std::isnan(m.jitter_s) || m.jitter_s == 0.0 ? 1 : 0, 1);
            check_int(tag + "a bound on the jitter (1 = yes)", std::isfinite(m.bound_s) && m.bound_s > 0 ? 1 : 0, 1);
        }
    }
    // a timing jitter of 168 ps peak to peak at 3 f_s / 192 (750 Hz): sidebands at -110 dBc on lines 45 and 51 of the
    // 16-bit J-test; Eq. (325)'s bounds must hold the jitter, and the summary is the larger lower bound
    {
        const std::string tag = "jtest 16 bit, 168 ps at 750 Hz: ";
        const double jpp = 4.0 * std::pow(10.0, -110.0 / 20.0) / (2.0 * 3.14159265358979323846 * fs / 4.0);
        if (check_int(tag + "spectrum made (1 = yes)", jtest_power(16, fs, nfft, 8, 0.0, jpp, 750.0, &p, &enbw, &lobe), 1)) {
            const MeasJtest m = meas_jtest(p.data(), static_cast<uint32_t>(p.size()), fs, nfft, enbw, lobe, 16, 10.0);
            for (const MeasJtestLine& ln : m.lines) {
                if (ln.k != 45 && ln.k != 51) continue;
                const std::string lk = tag + "line " + std::to_string(ln.k) + ": ";
                check_int(lk + "above the floor (1 = yes)", ln.above ? 1 : 0, 1);
                // within the lobe sum's accuracy, 0.01 dB (0.12 % in amplitude): a sideband in phase with the line
                // makes |M - E| equal to S
                check_int(lk + "lower bound <= J <= upper bound, within 0.2 % (1 = yes)",
                          ln.jitter_lo_s <= jpp * 1.002 && jpp <= ln.jitter_hi_s * 1.002 ? 1 : 0, 1);
            }
            check_int(tag + "summary between half the jitter and the jitter, within 0.2 % (1 = yes)",
                      m.jitter_s >= 0.5 * jpp && m.jitter_s <= jpp * 1.002 ? 1 : 0, 1);
            std::printf("       %s jitter %.4g ps, summary %.4g ps, bound %.4g ps\n", tag.c_str(), jpp * 1e12,
                        m.jitter_s * 1e12, m.bound_s * 1e12);
        }
    }
}

// ---- the gateway --------------------------------------------------------------------------------------------------------

struct Rec {
    uint32_t code;
    std::vector<double> args;
    std::vector<int64_t> iargs;
};
static std::vector<Rec> g_rec;

// The stand-in engine, answering as main_reference.py's: refused (result 3, "no") for the persistence's command with
// the channel mask 2 and for the cross-spectrum in its real form; done ("ok") otherwise.
static void stand_in(uint32_t code, uint32_t target, const std::vector<double>& args, const std::vector<int64_t>& iargs,
                     const char* text, CmdResult* out) {
    (void)target;
    (void)text;
    g_rec.push_back({code, args, iargs});
    const bool refuse = (code == CMD_PERSIST_SET && iargs.size() > 3 && iargs[3] == 2) ||
                        (code == CMD_SPECTRUM_CROSS && !iargs.empty() && iargs[0] == 2);
    out->status = CS_DONE;
    out->result_code = refuse ? 3 : 0;
    std::snprintf(out->reply, sizeof(out->reply), "%s", refuse ? "no" : "ok");
}

static std::string cmd_text(uint32_t code, const std::vector<double>& a, const std::vector<int64_t>& ia) {
    std::string s = std::to_string(code) + " (";
    for (size_t k = 0; k < a.size(); ++k) s += (k ? ", " : "") + num_text(a[k]);
    s += ") (";
    for (size_t k = 0; k < ia.size(); ++k) s += (k ? ", " : "") + std::to_string(ia[k]);
    return s + ")";
}

// One command against a reference {"code", "args", "iargs"}: exact, since both build the same numbers.
static bool same_cmd(uint32_t code, const std::vector<double>& a, const std::vector<int64_t>& ia, yyjson_val* r,
                     std::string* ref_text) {
    std::vector<double> ra;
    std::vector<int64_t> ri;
    yyjson_val* v;
    size_t i, n;
    yyjson_arr_foreach(J(r, "args"), i, n, v) ra.push_back(yyjson_get_num(v));
    yyjson_arr_foreach(J(r, "iargs"), i, n, v) ri.push_back(yyjson_get_sint(v));
    *ref_text = cmd_text(static_cast<uint32_t>(I(r, "code")), ra, ri);
    return code == static_cast<uint32_t>(I(r, "code")) && a == ra && ia == ri;
}

static void check_commands(const std::string& name, const std::vector<Rec>& got, yyjson_val* ref) {
    const size_t nref = yyjson_arr_size(ref);
    std::string mine, theirs;
    bool ok = got.size() == nref;
    for (size_t k = 0; k < std::max(got.size(), nref); ++k) {
        std::string rt;
        if (k < got.size() && k < nref) {
            if (!same_cmd(got[k].code, got[k].args, got[k].iargs, yyjson_arr_get(ref, k), &rt)) ok = false;
        } else if (k < nref) {
            std::vector<double> dummy;
            same_cmd(0, dummy, {}, yyjson_arr_get(ref, k), &rt);
        }
        if (k < got.size()) mine += (mine.empty() ? "" : "; ") + cmd_text(got[k].code, got[k].args, got[k].iargs);
        if (k < nref) theirs += (theirs.empty() ? "" : "; ") + rt;
    }
    report(ok, name + " commands", mine.empty() ? "(none)" : mine, theirs.empty() ? "(none)" : theirs, ok ? 0.0 : 1.0, 0.0);
}

// A results mapping in memory with the main page's slots, laid out by the engine's own results_init; with_average
// adds the scope average's full-rate slot (Section 52).
static ResultsMap* make_results(std::vector<uint64_t>* mem, bool with_average = false) {
    ResultSlotRequest req[4] = {{RES_SCOPE, 0, 2, 8192, "scope"},
                                {RES_SPECTRUM, 0, 3, 8193, "spectrum"},
                                {RES_PERSIST, 0, 2, 1024, "persist"},
                                {RES_SCOPE_AVG, 0, 2, 8192, "scope_average"}};
    const uint32_t n = with_average ? 4 : 3;
    const uint64_t bytes = results_layout_bytes(req, n);
    mem->assign(static_cast<size_t>(bytes / 8 + 16), 0);
    void* base = mem->data();
    results_init(base, bytes, req, n, 1);
    ResultsMap* r = new ResultsMap();
    r->m.base = base;
    r->m.bytes = bytes;
    r->name = "stand-in";
    const ResultsHeader* h = static_cast<const ResultsHeader*>(base);
    for (uint32_t k = 0; k < h->slot_count; ++k) {
        ResultsSlot s;
        s.name = field_text(h->slots[k].name, sizeof(h->slots[k].name));
        s.index = k;
        s.kind = h->slots[k].kind;
        s.offset = h->slots[k].offset;
        s.buffer_bytes = h->slots[k].buffer_bytes;
        s.max_channels = h->slots[k].max_channels;
        s.max_points = h->slots[k].max_points;
        r->slots.push_back(s);
    }
    return r;
}

static void check_result_publication() {
    std::vector<uint64_t> mem;
    ResultsMap* r = make_results(&mem);
    void* base = r->m.base;
    ResultBuffer* b = results_begin(base, 0);
    b->kind = RES_SCOPE;
    b->channels = b->points = 1;
    results_values(b)[0] = 0.5f;
    results_publish(base, 0, b);
    Result got;
    check_int("result mapping: reads the published buffer", results_read_slot(r, "scope", 0, &got), 1);
    // A stale publication can select a buffer already filled for a newer result. The new buffer
    // sequence is even, but the writer has yet to advance the published count to that version.
    b->number = 3;
    b->seq.store(6, std::memory_order_release);
    check_int("result mapping: skips a completed buffer ahead of publication", results_read_slot(r, "scope", 0, &got), 0);
    results_control(base, 0)->published.store(3, std::memory_order_release);
    check_int("result mapping: reads the same buffer after publication", results_read_slot(r, "scope", 0, &got), 1);
    check_int("result mapping: a previously read result is skipped", results_read_slot(r, "scope", 3, &got), 0);
    delete r;
}

static void check_state_fields(const std::string& name, yyjson_val* ref) {
    std::string text = gw_state_message();
    yyjson_doc* sd = yyjson_read(text.data(), text.size(), 0);
    yyjson_val* root = sd ? yyjson_doc_get_root(sd) : nullptr;
    static const char* const kFields[] = {"scope", "spectrum", "spectrogram", "measure", "persist"};
    for (const char* f : kFields) check_json(name + " state." + f, J(root, f), J(ref, f), 1e-12, 1e-12, true);
    if (sd) yyjson_doc_free(sd);
}

static void check_gateway() {
    yyjson_doc* doc = read_ref("main_gateway.json");
    if (doc == nullptr) {
        ++g_failed;
        return;
    }
    yyjson_val* R = yyjson_doc_get_root(doc);
    yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
    yyjson_val* v;
    size_t i, n;

    // the commands' arguments
    yyjson_val* A = J(R, "args");
    yyjson_arr_foreach(J(A, "scope"), i, n, v) {
        if (J(v, "state") != nullptr) {
            yyjson_mut_val* cfg = yyjson_mut_obj(d);
            jset_str(d, cfg, "mode", Str(v, "cfg_mode"));
            check_str("scope mode for " + Str(v, "state") + " / " + Str(v, "cfg_mode"), main_scope_mode(cfg, Str(v, "state")),
                      Str(v, "mode"));
            continue;
        }
        yyjson_mut_val* cfg = jcopy_imm(d, J(v, "cfg"));
        MainCmd c = main_scope_command(cfg, Str(v, "mode").c_str());
        std::string rt;
        yyjson_mut_val* r = yyjson_mut_obj(d);
        jset_int(d, r, "code", CMD_SCOPE_SET);
        jset_val(d, r, "args", jcopy_imm(d, J(v, "args")));
        jset_val(d, r, "iargs", jcopy_imm(d, J(v, "iargs")));
        std::string t = json_text(d, r);
        yyjson_doc* rd = yyjson_read(t.data(), t.size(), 0);
        const bool ok = same_cmd(c.code, c.args, c.iargs, yyjson_doc_get_root(rd), &rt);
        report(ok, "scope command " + std::to_string(i) + " (" + Str(v, "mode") + ")", cmd_text(c.code, c.args, c.iargs), rt,
               ok ? 0 : 1, 0);
        yyjson_doc_free(rd);
    }
    yyjson_arr_foreach(J(A, "spectrum"), i, n, v) {
        yyjson_mut_val* cfg = jcopy_imm(d, J(v, "cfg"));
        const double fs = D(v, "fs");
        check_int("spectrum count " + std::to_string(i), main_spectrum_count(cfg, fs), I(v, "count"));
        std::vector<Rec> got;
        MainCmd c = main_spectrum_command(cfg, fs);
        got.push_back({c.code, c.args, c.iargs});
        MainCmd x;
        if (main_spectrum_cross_command(cfg, &x)) got.push_back({x.code, x.args, x.iargs});
        check_commands("spectrum " + std::to_string(i), got, J(v, "commands"));
    }
    yyjson_arr_foreach(J(A, "persist"), i, n, v) {
        yyjson_mut_val* cfg = jcopy_imm(d, J(v, "cfg"));
        std::vector<PersistRange> ranges;
        yyjson_val* rv;
        size_t ri, rn;
        yyjson_arr_foreach(J(v, "ranges"), ri, rn, rv) ranges.push_back({num_of(yyjson_arr_get(rv, 0)), num_of(yyjson_arr_get(rv, 1))});
        std::vector<MainCmd> cmds = main_persist_commands(cfg, ranges, D(v, "tag"));
        std::vector<Rec> got;
        for (const MainCmd& c : cmds) got.push_back({c.code, c.args, c.iargs});
        check_commands("persist " + std::to_string(i), got, J(v, "commands"));
    }
    // The triggered averages (framework_plan.md, Section 52): code 48's arguments for each setting, and bit 18 of
    // code 33's iargs[2] only for a vector average of triggered frames without peak hold.
    {
        struct SavgCase {
            const char* mode;
            const char* by;
            int64_t count, action, want_mode, want_count;
        };
        for (const SavgCase& k : {SavgCase{"linear", "count", 64, 0, 1, 64}, SavgCase{"linear", "unbounded", 64, 0, 1, 0},
                                  SavgCase{"exponential", "count", 16, 0, 2, 16}, SavgCase{"off", "count", 64, 0, 0, 64},
                                  SavgCase{"linear", "count", 64, 1, 1, 64}, SavgCase{"linear", "count", 64, 3, 1, 64}}) {
            yyjson_mut_val* cfg = yyjson_mut_obj(d);
            jset_str(d, cfg, "mode", k.mode);
            jset_str(d, cfg, "length_by", k.by);
            jset_int(d, cfg, "count", k.count);
            const MainCmd c = main_scope_average_command(cfg, k.action);
            const std::string nm = std::string("scope average ") + k.mode + ", " + k.by + ", action " + std::to_string(k.action);
            check_int(nm + ": code 48", c.code, CMD_SCOPE_AVERAGE);
            check_int(nm + ": iargs[0], the action", c.iargs.size() > 0 ? c.iargs[0] : -1, k.action);
            check_int(nm + ": iargs[1], the mode", c.iargs.size() > 1 ? c.iargs[1] : -1, k.want_mode);
            check_int(nm + ": iargs[2], the count (0: until stopped)", c.iargs.size() > 2 ? c.iargs[2] : -1, k.want_count);
        }
        // The scope settings the persistence picture is started under (plan Section 81.4): the points asked for and
        // Single's arming (the state, not the settings) leave them; a new trigger level, mode or position changes them.
        {
            yyjson_mut_val* sc = yyjson_mut_obj(d);
            jset_str(d, sc, "mode", "normal");
            jset_num(d, sc, "level", 0.1);
            jset_num(d, sc, "span", 0.01);
            jset_num(d, sc, "position", 0.1);
            jset_int(d, sc, "pixels", 800);
            const std::string k0 = main_scope_settings_key(sc);
            jset_int(d, sc, "pixels", 1200);
            check_int("persistence's scope settings: other points asked for, the same (1 = same)",
                      main_scope_settings_key(sc) == k0 ? 1 : 0, 1);
            check_int("persistence's scope settings: Single's arming is the state, not the settings (1 = same)",
                      main_scope_mode(sc, "armed") == "single" && main_scope_settings_key(sc) == k0 ? 1 : 0, 1);
            jset_num(d, sc, "level", 0.2);
            const std::string k1 = main_scope_settings_key(sc);
            check_int("persistence's scope settings: another trigger level, others (1 = other)", k1 != k0 ? 1 : 0, 1);
            jset_str(d, sc, "mode", "auto");
            const std::string k2 = main_scope_settings_key(sc);
            check_int("persistence's scope settings: another trigger mode, others (1 = other)", k2 != k1 ? 1 : 0, 1);
            jset_num(d, sc, "position", 0.5);
            check_int("persistence's scope settings: another trigger position, others (1 = other)",
                      main_scope_settings_key(sc) != k2 ? 1 : 0, 1);
        }
        // The X-Y picture's command 49 (interfaces.md, Section 33.5): input 2 along x and input 1 along y, 400 x 300
        // pixels, x over -0.5 .. 0.5 FS and y over -0.25 .. 0.25 FS, a length of 2 s, tag 5.
        {
            yyjson_mut_val* xy = yyjson_mut_obj(d);
            jset_bool(d, xy, "on", true);
            jset_str(d, xy, "length_by", "seconds");
            jset_num(d, xy, "length", 2.0);
            jset_int(d, xy, "width", 400);
            jset_int(d, xy, "height", 300);
            jset_int(d, xy, "x", 1);
            jset_int(d, xy, "y", 0);
            jset_num(d, xy, "x_lo", -0.5);
            jset_num(d, xy, "x_hi", 0.5);
            jset_num(d, xy, "y_lo", -0.25);
            jset_num(d, xy, "y_hi", 0.25);
            MainCmd c = main_xy_persist_command(xy, 5.0);
            check_int("X-Y picture: code 49", c.code, CMD_XY_PERSIST_SET);
            check_int("X-Y picture: iargs[0], the width", c.iargs.size() > 0 ? c.iargs[0] : -1, 400);
            check_int("X-Y picture: iargs[1], the height", c.iargs.size() > 1 ? c.iargs[1] : -1, 300);
            check_int("X-Y picture: iargs[2], on", c.iargs.size() > 2 ? c.iargs[2] : -1, 1);
            check_int("X-Y picture: iargs[3], x + 256 y (input 2 along x, input 1 along y)",
                      c.iargs.size() > 3 ? c.iargs[3] : -1, 1);
            check_num("X-Y picture: args[0], the length (s)", c.args.size() > 0 ? c.args[0] : -1, 2.0, 0);
            check_num("X-Y picture: args[2] and [3], x's range (sum of |lo| and hi)",
                      c.args.size() > 3 ? -c.args[2] + c.args[3] : -1, 1.0, 0);
            check_num("X-Y picture: args[4], the tag", c.args.size() > 4 ? c.args[4] : -1, 5.0, 0);
            check_num("X-Y picture: args[5] and [6], y's range (lo)", c.args.size() > 5 ? c.args[5] : 0, -0.25, 0);
            check_num("X-Y picture: args[6], y's range (hi)", c.args.size() > 6 ? c.args[6] : 0, 0.25, 0);
            jset_str(d, xy, "length_by", "infinite");
            check_num("X-Y picture, infinite: args[0], length 0", main_xy_persist_command(xy, 6.0).args[0], 0.0, 0);
            jset_bool(d, xy, "on", false);
            check_int("X-Y picture off: iargs[2] 0", main_xy_persist_command(xy, 7.0).iargs[2], 0);
            jset_bool(d, xy, "on", true);
            jset_int(d, xy, "height", 8);
            check_int("X-Y picture of 8 rows: off (iargs[2] 0)", main_xy_persist_command(xy, 8.0).iargs[2], 0);
        }
        struct VecCase {
            bool vector, triggered;
            const char* average;
            int64_t bit;
        };
        for (const VecCase& k : {VecCase{true, true, "linear", 1}, VecCase{true, true, "exponential", 1},
                                 VecCase{true, false, "linear", 0}, VecCase{true, true, "peak", 0},
                                 VecCase{false, true, "linear", 0}}) {
            yyjson_mut_val* cfg = yyjson_mut_obj(d);
            jset_bool(d, cfg, "vector", k.vector);
            jset_bool(d, cfg, "triggered", k.triggered);
            jset_str(d, cfg, "average", k.average);
            const MainCmd c = main_spectrum_command(cfg, 48000.0);
            check_int(std::string("spectrum, vector ") + (k.vector ? "on" : "off") + ", " +
                          (k.triggered ? "triggered" : "not triggered") + ", " + k.average + ": bit 18 (1 = set)",
                      (c.iargs[2] >> 18) & 1, k.bit);
        }
    }

    // the page messages, through gw_handle, with the commands sent and the state fields after each
    gw_set_command_hook(stand_in);
    std::vector<uint64_t> mem;
    ResultsMap* results = make_results(&mem);
    StreamMap* stream = new StreamMap();
    yyjson_val* key;
    yyjson_obj_iter it = yyjson_obj_iter_with(J(R, "scenarios"));
    while ((key = yyjson_obj_iter_next(&it)) != nullptr) {
        yyjson_val* sc = yyjson_obj_iter_get_val(key);
        const std::string sname = std::string("scenario ") + yyjson_get_str(key);
        main_init();  // a fresh part, as a fresh Python gateway
        G->stream = nullptr;
        G->results = nullptr;
        yyjson_val* sv = J(sc, "stream");
        if (sv != nullptr && yyjson_is_arr(sv)) {
            stream->rate = static_cast<uint32_t>(yyjson_get_num(yyjson_arr_get(sv, 0)));
            stream->channels = static_cast<uint32_t>(yyjson_get_num(yyjson_arr_get(sv, 1)));
            stream->name = "stand-in-str-0";
            G->stream = stream;
            main_stream_attached();
        }
        if (I(sc, "results")) G->results = results;
        yyjson_val* steps = J(sc, "steps");
        g_rec.clear();
        if (I(sc, "setup")) main_engine_setup();
        check_commands(sname + " step 0 (start)", g_rec, J(yyjson_arr_get(steps, 0), "commands"));
        check_state_fields(sname + " step 0", J(yyjson_arr_get(steps, 0), "fields"));
        for (size_t k = 1; k < yyjson_arr_size(steps); ++k) {
            yyjson_val* st = yyjson_arr_get(steps, k);
            char* mt = yyjson_val_write(J(st, "message"), 0, nullptr);
            Msg m;
            const bool parsed = msg_parse(mt, std::strlen(mt), &m);
            std::free(mt);
            const std::string step = sname + " step " + std::to_string(k) + " (" + Str(J(st, "message"), "type") + ")";
            if (!parsed) {
                report(false, step + " message parsed", "no", "yes", 1, 0);
                continue;
            }
            g_rec.clear();
            std::string kind = mstr(&m, "type", "");
            gw_handle(kind.c_str(), &m);
            msg_free(&m);
            check_commands(step, g_rec, J(st, "commands"));
            check_state_fields(step, J(st, "fields"));
        }
        if (G->stream != nullptr) main_stream_closed();
        G->stream = nullptr;
        G->results = nullptr;
        main_results_closed();
    }

    // the readout of a spectrum result (two channels and a cross row)
    {
        yyjson_val* ro = J(R, "readout");
        yyjson_val* h = J(ro, "header");
        main_init();
        std::vector<uint64_t> mem2;
        ResultsMap* r2 = make_results(&mem2);
        void* base = r2->m.base;
        ResultBuffer* b = results_begin(base, 1);
        b->kind = static_cast<uint32_t>(I(h, "kind"));
        b->channels = static_cast<uint32_t>(I(h, "channels"));
        b->points = static_cast<uint32_t>(I(h, "points"));
        b->flags = static_cast<uint32_t>(I(h, "flags"));
        b->first_index = static_cast<uint64_t>(I(h, "first_index"));
        b->end_index = static_cast<uint64_t>(I(h, "end_index"));
        b->x0 = D(h, "x0");
        b->dx = D(h, "dx");
        b->sample_rate = D(h, "sample_rate");
        b->segments = static_cast<uint64_t>(I(h, "segments"));
        b->window = static_cast<uint32_t>(I(h, "window"));
        b->average = static_cast<uint32_t>(I(h, "average"));
        b->average_count = static_cast<uint32_t>(I(h, "average_count"));
        b->scaling = static_cast<uint32_t>(I(h, "scaling"));
        b->enbw_bins = D(h, "enbw_bins");
        b->nfft = static_cast<uint32_t>(I(h, "nfft"));
        b->hop = static_cast<uint32_t>(I(h, "hop"));
        b->equivalent_segments = D(h, "equivalent_segments");
        b->cross_form = static_cast<uint32_t>(I(h, "cross_form"));
        b->cross_a = static_cast<uint32_t>(I(h, "cross_a"));
        b->cross_b = static_cast<uint32_t>(I(h, "cross_b"));
        const std::vector<float> vals = arr32(J(ro, "values"));
        std::memcpy(results_values(b), vals.data(), vals.size() * sizeof(float));
        results_publish(base, 1, b);
        stream->rate = 48000;
        stream->channels = 2;
        G->stream = stream;
        G->results = r2;
        yyjson_val* mc = J(ro, "measure");
        yyjson_mut_val* meas = store_obj(&G->store, "measure");
        jset_num(G->store.doc, meas, "f_lo", D(mc, "f_lo"));
        jset_num(G->store.doc, meas, "f_hi", D(mc, "f_hi"));
        jset_int(G->store.doc, meas, "harmonics", I(mc, "harmonics"));
        main_send_traces();  // reads the published spectrum
        check_int("readout: the spectrum result was read", main_spectrum_result() != nullptr ? 1 : 0, 1);
        std::string text = main_readout();
        yyjson_doc* rd = yyjson_read(text.data(), text.size(), 0);
        check_json("readout", rd ? yyjson_doc_get_root(rd) : nullptr, J(ro, "readout"), 1e-9, 1e-9, false);
        if (rd) yyjson_doc_free(rd);
        // The readout keeps its spectral measurements while neither the spectrum nor their settings change
        // (framework_plan.md, Section 104): a second readout gives the same text without measuring again, a new band
        // measures again, and the band set back measures again and gives the first text.
        {
            const uint64_t runs = main_spectral_measurement_runs();
            auto measured = [&]() { return static_cast<int64_t>(main_spectral_measurement_runs() - runs); };
            const std::string again = main_readout();
            check_int("readout again: the same text", again == text ? 1 : 0, 1);
            check_int("readout again: not measured again", measured(), 0);
            jset_num(G->store.doc, meas, "f_hi", D(mc, "f_hi") - 1000.0);
            const std::string narrower = main_readout();
            check_int("a narrower band: measured again", measured(), 1);
            check_int("a narrower band: another text", narrower != text ? 1 : 0, 1);
            jset_num(G->store.doc, meas, "f_hi", D(mc, "f_hi"));
            const std::string back = main_readout();
            check_int("the band set back: measured again", measured(), 2);
            check_int("the band set back: the first text", back == text ? 1 : 0, 1);
        }
        // The input frames the engine's analysis lost, from the results mapping's header (framework_plan.md, Section
        // 134.4): 0 as laid out, then the count the engine writes, the gateway's own count left as it was
        {
            auto field = [](const std::string& t, const char* k) {
                yyjson_doc* x = yyjson_read(t.data(), t.size(), 0);
                const int64_t v = x ? I(yyjson_doc_get_root(x), k) : -1;
                if (x) yyjson_doc_free(x);
                return v;
            };
            check_int("readout: the engine's lost frames as laid out", field(main_readout(), "engine_missed_frames"),
                      0);
            static_cast<ResultsHeader*>(base)->analysis_missed_frames.store(1234, std::memory_order_relaxed);
            const std::string t = main_readout();
            check_int("readout: the engine's lost frames from the header", field(t, "engine_missed_frames"), 1234);
            check_int("readout: the gateway's own count left as it was", field(t, "missed_frames"), 0);
        }
        G->stream = nullptr;
        G->results = nullptr;
        main_results_closed();
        delete r2;
    }
    gw_set_command_hook(nullptr);
    delete results;
    delete stream;
    yyjson_mut_doc_free(d);
    yyjson_doc_free(doc);
}

// The scope history with slack (framework_plan.md, Section 104): after every add of 1 to 25 000 frames of three
// channels into a history of 20 000 (so that the slack of 5000 fills and empties often, and some adds hold more than
// the whole history), with a break now and then, the newest frames it gives equal a plain copy of the newest frames
// fed.
static void check_history_slack() {
    ScopeHistory h;
    history_init(&h, 3, 20000);
    std::vector<float> ref;  // the frames fed since the last break, interleaved
    uint64_t index = 0, lcg = 11, adds = 0, wrong = 0, short_count = 0;
    std::vector<float> data;
    for (int step = 0; step < 600; ++step) {
        lcg = lcg * 6364136223846793005ull + 1442695040888963407ull;
        const uint64_t m = 1 + (lcg >> 33) % (step % 50 == 7 ? 25000 : 3000);
        const bool brk = (lcg >> 20) % 41 == 0;
        data.resize(m * 3);
        for (uint64_t i = 0; i < m * 3; ++i) data[i] = static_cast<float>(index * 3 + i);
        if (brk) {
            ref.clear();
            index += 777;  // the data do not follow on
        }
        history_add(&h, index, data.data(), m, brk);
        ref.insert(ref.end(), data.begin(), data.end());
        index += m;
        ++adds;
        const uint64_t keep = std::min<uint64_t>(ref.size() / 3, 20000);
        uint64_t got = 0;
        const float* y = history_newest(&h, keep, &got);
        short_count += got != keep || h.n != keep;
        if (got == keep && std::memcmp(y, ref.data() + ref.size() - keep * 3, keep * 3 * sizeof(float)) != 0) ++wrong;
        if (ref.size() > 3 * 20000) ref.erase(ref.begin(), ref.end() - 3 * 20000);
    }
    check_num("scope history with slack: adds", static_cast<double>(adds), 600.0, 0);
    check_num("scope history with slack: adds whose newest frames differ from the plain copy",
              static_cast<double>(wrong), 0.0, 0);
    check_num("scope history with slack: adds that held a wrong count", static_cast<double>(short_count), 0.0, 0);
}

// The state names the platform the gateway was built for (interfaces.md, Sections 27.5 and 27.6), which the main page
// words its Input and Output panels from.
static void check_platform() {
    std::string text = gw_state_message();
    yyjson_doc* sd = yyjson_read(text.data(), text.size(), 0);
#ifdef _WIN32
    const char* built = "windows";
#elif defined(__ANDROID__)
    const char* built = "android";
#else
    const char* built = "linux";
#endif
    check_str("state.platform, the build's", sd ? Str(yyjson_doc_get_root(sd), "platform") : "", built);
    if (sd) yyjson_doc_free(sd);
}

// The status every page shows while the input has breaks names no page's part (interfaces.md, Section 8.3); the counts
// go to the state's status_detail, which the pages put in the status's tooltip.
static void check_status_detail() {
    check_str("breaks text: none", gw_input_breaks_text(0, 0, 0, 0, 0), "");
    check_str("breaks text: one gap event", gw_input_breaks_text(1, 0, 0, 0, 0), "1 gap event");
    check_str("breaks text: all kinds", gw_input_breaks_text(3, 2, 1, 1, 4),
              "3 gap events, 2 discontinuities, 1 repeated packet, 1 time mismatch, 4 refused packets; "
              "discontinuities and time mismatches beyond one per stream session");
    // the status of the input's runs of exact zeros (framework_plan.md, Section 77), a suspicion worded as one
    check_str("zero runs text: none", gw_zero_runs_text(0, 3, 48, 192000.0), "");
    check_str("zero runs text: one, none ended yet", gw_zero_runs_text(1, 0, 0, 192000.0),
              "1 run of more than 10 exact zeros on the input since its counts were cleared. A suspicion only: an "
              "interface or a driver that replaces samples with silence gives such runs; the samples are left as they "
              "are. The \xC3\x97 beside the counts in the header, or beside Zero runs in the main page's Input panel, "
              "clears the count.");
    const std::string two = gw_zero_runs_text(2, 3, 48, 192000.0);
    check_str("zero runs text: two, the last with its length (48 frames at 192 kHz is 0.25 ms)",
              two.substr(0, two.find(". A suspicion")),
              "2 runs of more than 10 exact zeros on the input since its counts were cleared; the last: input 3, "
              "48 frames (0.25 ms)");
    check_str("zero runs text: no rate, no ms", gw_zero_runs_text(1, 1, 11, 0.0).find(" ms)") == std::string::npos
              ? "none" : "ms", "none");
    gw_set_status("running, with breaks in the input", "warning", gw_input_breaks_text(0, 0, 2, 0, 0));
    std::string text = gw_state_message();
    yyjson_doc* sd = yyjson_read(text.data(), text.size(), 0);
    yyjson_val* root = sd ? yyjson_doc_get_root(sd) : nullptr;
    check_str("state.status with breaks", root ? Str(root, "status") : "", "running, with breaks in the input");
    check_str("state.level with breaks", root ? Str(root, "level") : "", "warning");
    check_str("state.status_detail with breaks", root ? Str(root, "status_detail") : "", "2 repeated packets");
    if (sd) yyjson_doc_free(sd);
    gw_set_status("running", "ok");
    text = gw_state_message();
    sd = yyjson_read(text.data(), text.size(), 0);
    root = sd ? yyjson_doc_get_root(sd) : nullptr;
    check_str("state.status_detail cleared with the breaks", root ? Str(root, "status_detail") : "?", "");
    if (sd) yyjson_doc_free(sd);
}

// The readout keeps its waveform readings for the scope trace taken (framework_plan.md, Section 137): a second readout
// of the same trace measures nothing again and gives the same text, and a new trace is measured again. The trace is the
// triggered average's full-rate frames (slot 9), two channels of a 1 kHz sine at 48 kHz over 960 frames, so that no
// ring is needed; there is no spectrum, so that the crossing frequency takes its padded transform, the costly part.
static void check_readout_kept() {
    std::printf("the readout's waveform readings kept for the trace taken (plan Section 137)\n");
    main_init();
    std::vector<uint64_t> mem;
    ResultsMap* r = make_results(&mem, true);
    StreamMap* stream = new StreamMap();
    stream->rate = 48000;
    stream->channels = 2;
    stream->name = "stand-in-str-0";
    G->stream = stream;
    G->results = r;
    const uint32_t n = 960;
    auto publish = [&](uint64_t first) {
        for (int k = 0; k < 2; ++k) {  // the average, then the scope's result that names it
            const uint32_t slot = k == 0 ? 3 : 0;
            ResultBuffer* b = results_begin(r->m.base, slot);
            b->kind = k == 0 ? RES_SCOPE_AVG : RES_SCOPE;
            b->channels = 2;
            b->points = n;
            b->flags = k == 0 ? 0u : static_cast<uint32_t>(RESF_TRIGGERED | RESF_AVERAGED);
            b->first_index = first;
            b->end_index = first + n;
            b->trigger_time = static_cast<double>(first + 120);
            b->x0 = -120.0 / 48000.0;
            b->dx = 1.0 / 48000.0;
            b->sample_rate = 48000.0;
            b->trace_frames = n;
            float* v = results_values(b);
            for (uint32_t c = 0; c < 2; ++c)
                for (uint32_t i = 0; i < n; ++i)
                    v[c * n + i] = static_cast<float>(
                        0.5 * std::sin(2.0 * 3.14159265358979323846 * 1000.0 * i / 48000.0 + c));
            results_publish(r->m.base, slot, b);
        }
    };
    auto freq_of = [](const std::string& text) {
        yyjson_doc* x = yyjson_read(text.data(), text.size(), 0);
        yyjson_val* w = x ? J(J(yyjson_doc_get_root(x), "measurements"), "waveform") : nullptr;
        const double f = w != nullptr && yyjson_arr_size(w) == 2 ? D(yyjson_arr_get(w, 0), "freq_hz") : kNaN;
        if (x) yyjson_doc_free(x);
        return f;
    };
    publish(1000);
    main_send_traces();
    const uint64_t runs0 = main_waveform_measurement_runs();
    const std::string first = main_readout();
    const uint64_t runs1 = main_waveform_measurement_runs();
    const std::string again = main_readout();
    check_int("readout of a trace: its waveform readings made once", static_cast<int64_t>(runs1 - runs0), 1);
    report(std::fabs(freq_of(first) - 1000.0) < 1e-3, "  channel 1's frequency (Hz)", std::to_string(freq_of(first)),
           "1000", std::fabs(freq_of(first) - 1000.0), 1e-3);
    const uint64_t runs2 = main_waveform_measurement_runs();
    check_int("the same trace again: not measured again", static_cast<int64_t>(runs2 - runs1), 0);
    check_int("  the same text", again == first ? 1 : 0, 1);
    publish(2000);
    main_send_traces();
    const std::string next = main_readout();
    check_int("a new trace: measured again", static_cast<int64_t>(main_waveform_measurement_runs() - runs1), 1);
    report(std::fabs(freq_of(next) - 1000.0) < 1e-3, "  channel 1's frequency (Hz)", std::to_string(freq_of(next)),
           "1000", std::fabs(freq_of(next) - 1000.0), 1e-3);
    G->stream = nullptr;
    G->results = nullptr;
    main_results_closed();
    delete r;
    delete stream;
}

// The Meters trend's log takes its spectrum readings from the engine's newest result also when no page takes the results
// and under Hold plots, which the log ignores (framework_plan.md, Section 131), where it logged the result a page last
// took (meters_csv_and_dsp_review.md reproduced it): a one-channel 4096-point spectrum at 48 kHz with one line at
// -12 dBFS and the other bins at -140 dBFS, its line moved from bin to bin (a bin is 11.71875 Hz). main_readout_due is
// the gateway loop's readout, given whether the pages' copies were taken in its pass; main_readout is the pages' readout,
// which is what the log was given before. The log writes to a data folder of the check's own, removed at the end.
static void check_log_readout() {
    std::printf("the Meters log's readout from the engine's newest results (plan Section 131)\n");
    main_init();
    std::vector<uint64_t> mem;
    ResultsMap* r = make_results(&mem);
    StreamMap* stream = new StreamMap();
    stream->rate = 48000;
    stream->channels = 1;
    stream->name = "stand-in-str-0";
    G->stream = stream;
    G->results = r;
    gw_set_command_hook(stand_in);
    yyjson_mut_val* meas = store_obj(&G->store, "measure");
    jset_num(G->store.doc, meas, "f_lo", 20.0);
    jset_num(G->store.doc, meas, "f_hi", 20000.0);
    jset_int(G->store.doc, meas, "harmonics", 9);
    uint64_t end = 0;
    auto publish = [&](uint32_t bin) {
        ResultBuffer* b = results_begin(r->m.base, 1);
        b->kind = RES_SPECTRUM;
        b->channels = 1;
        b->points = 2049;
        b->flags = 0;
        b->first_index = end;
        end += 4096;
        b->end_index = end;
        b->x0 = 0.0;
        b->dx = 48000.0 / 4096.0;
        b->sample_rate = 48000.0;
        b->segments = 1;
        b->window = 1;  // Hann (kWindowNames)
        b->average = 0;
        b->average_count = 1;
        b->scaling = 0;
        b->enbw_bins = 1.5;
        b->nfft = 4096;
        b->hop = 2048;
        b->equivalent_segments = 1.0;
        b->cross_form = 0;
        b->cross_a = 0;
        b->cross_b = 0;
        float* v = results_values(b);
        for (uint32_t i = 0; i < 2049; ++i) v[i] = -140.0f;
        v[bin] = -12.0f;
        results_publish(r->m.base, 1, b);
    };

    // a data folder of the check's own, set as the Files page sets it
    std::error_code ec;
    const uint64_t nonce = static_cast<uint64_t>(std::chrono::steady_clock::now().time_since_epoch().count());
    const std::filesystem::path tmp =
        std::filesystem::temp_directory_path(ec) / ("scm-main-check-log-" + std::to_string(nonce));
    std::filesystem::create_directories(tmp, ec);
    {
        const std::string dir = tmp.generic_string();
        yyjson_mut_doc* md = yyjson_mut_doc_new(nullptr);
        yyjson_mut_val* rec = yyjson_mut_obj(md);
        yyjson_mut_obj_add_str(md, rec, "type", "record");
        yyjson_mut_obj_add_strncpy(md, rec, "dir", dir.data(), dir.size());
        char* txt = yyjson_mut_val_write(rec, 0, nullptr);
        Msg m;
        if (txt != nullptr && msg_parse(txt, std::strlen(txt), &m)) {
            gw_handle("record", &m);
            msg_free(&m);
        }
        std::free(txt);
        yyjson_mut_doc_free(md);
    }
    check_int("log: the data folder is the check's own",
              record_folder().find("scm-main-check-log-") != std::string::npos ? 1 : 0, 1);

    // one trend trace, the peak frequency of channel 1 in Hz, from page 7, saving
    MetersLog* lg = meters_log();
    const bool was_enabled = lg->enabled;
    meters_log_enable(true);
    MlogTrace tr;
    tr.key = "peak_freq:0:Hz";
    tr.reading = "peak_freq";
    tr.ch = 0;
    tr.unit = "Hz";
    mlog_set_page_traces(lg, 7, {tr});
    mlog_set_recording(lg, true);
    auto value_of = [&](const std::string& readout) {
        bool fed = false;
        const double x = mlog_value(tr, "readout", readout, &fed);
        return fed ? x : std::numeric_limits<double>::quiet_NaN();
    };
    const double nan = std::numeric_limits<double>::quiet_NaN();

    // 1. A page open: the pages' copies are taken in the pass, and the log is given the pages' readout.
    publish(80);
    main_send_traces();
    std::string logged = main_readout_due(true);
    check_num("log, a page open: the peak frequency logged (Hz)", value_of(logged), 937.5, 1e-9);
    // 2. The page closed (its trace held while saving) and a second result that no page takes.
    meters_log_page_closed(7);
    publish(160);
    logged = main_readout_due(false);
    check_num("log, no page: the engine's newest result logged (Hz)", value_of(logged), 1875.0, 1e-9);
    check_num("log, no page: the pages' readout, which the log was given before (Hz)", value_of(main_readout()), 937.5,
              1e-9);
    // 3. Nothing new: the same reading, not measured again.
    uint64_t runs = main_spectral_measurement_runs();
    logged = main_readout_due(false);
    check_num("log, nothing new: the same reading (Hz)", value_of(logged), 1875.0, 1e-9);
    check_int("log, nothing new: not measured again", static_cast<int64_t>(main_spectral_measurement_runs() - runs), 0);
    // 4. Hold plots with a page open: the pages' copies are not taken, the log follows the engine, and each readout
    // keeps its own measurements, so only the new spectrum is measured.
    publish(240);
    runs = main_spectral_measurement_runs();
    logged = main_readout_due(false);
    const std::string shown = main_readout();
    check_num("Hold plots: the log follows the engine (Hz)", value_of(logged), 2812.5, 1e-9);
    check_num("Hold plots: the pages' readout stays (Hz)", value_of(shown), 937.5, 1e-9);
    check_int("Hold plots: one measurement, of the new spectrum",
              static_cast<int64_t>(main_spectral_measurement_runs() - runs), 1);
    // 5. An engine reconnected with no page: the pages' copies are gone; the log reads the newest result again.
    main_results_closed();
    logged = main_readout_due(false);
    check_num("reconnect: the log reads the newest result (Hz)", value_of(logged), 2812.5, 1e-9);
    check_num("reconnect: the pages' readout has no spectrum (none)", value_of(main_readout()), nan, 0.0);
    // 6. A settings change (Restart): nothing of the old settings is logged, and the next result is.
    {
        const char* txt = "{\"type\":\"spectrum\",\"action\":\"restart\"}";
        Msg m;
        if (msg_parse(txt, std::strlen(txt), &m)) {
            gw_handle("spectrum", &m);
            msg_free(&m);
        }
    }
    logged = main_readout_due(false);
    check_num("restart: no reading of the old settings (none)", value_of(logged), nan, 0.0);
    publish(80);
    logged = main_readout_due(false);
    check_num("restart: the next result logged (Hz)", value_of(logged), 937.5, 1e-9);

    mlog_set_recording(lg, false);  // Stop saving writes what is pending
    check_int("log: rows written to the check's data folder",
              std::filesystem::exists(tmp / "meters_log" / "seg-1.mlg", ec) ? 1 : 0, 1);
    mlog_clear(lg);
    mlog_set_page_traces(lg, 7, {});
    meters_log_enable(was_enabled);
    gw_set_command_hook(nullptr);
    G->stream = nullptr;
    G->results = nullptr;
    main_results_closed();
    delete r;
    delete stream;
    std::filesystem::remove_all(tmp, ec);
}

// The spectrogram's row limit and combining (framework_plan.md, Section 156.7). With 2048 points and 75 % overlap at
// 48 kHz the segments come 93.75 times a second, under the default limit of 100, so that each row is one segment's
// power; at a limit of 25 the gateway combines ceil(93.75 / 25) = 4 segments into a row. Fed the same samples, each
// limited row is 10 log10 of the mean of the four unlimited rows' powers (combine "mean") or of the largest of them
// (combine "peak"), the rows a quarter as many and four times as far apart. A limit or a combining outside the lists
// leaves the settings as they were.
static void check_sgram_row_limit() {
    const double fs = 48000.0, pi = std::acos(-1.0);
    const uint32_t frames = 48000, C = 2;
    std::vector<float> data(static_cast<size_t>(frames) * C);
    uint32_t s = 12345u;
    for (uint32_t i = 0; i < frames; ++i) {
        s = s * 1664525u + 1013904223u;  // a linear congruential generator (Numerical Recipes, 2nd ed., Eq. 7.1.6)
        const double u = static_cast<double>(s >> 8) / 16777216.0 - 0.5, t = i / fs;
        // a 1 kHz tone whose level swings at 3 Hz, a burst of 5 kHz for 5 ms at 0.5 s, and noise
        double x = 0.25 * std::sin(2.0 * pi * 1000.0 * t) * (1.0 + 0.5 * std::sin(2.0 * pi * 3.0 * t)) + 0.01 * u;
        if (t >= 0.5 && t < 0.505) x += 0.5 * std::sin(2.0 * pi * 5000.0 * t);
        data[static_cast<size_t>(i) * C] = static_cast<float>(x);
        data[static_cast<size_t>(i) * C + 1] = 0.0f;
    }
    const DataPiece piece{0, frames, true};
    auto rows_of = [&](double max_rows, const char* combine, Spectrogram* g, std::vector<float>* rows) {
        spectrogram_init(g, fs, C);
        spectrogram_configure(g, 2048, "hann", 0.75, 0, max_rows, combine);
        spectrogram_feed(g, 0, data.data(), &piece, 1);
        std::vector<uint8_t> flags;
        double t0 = 0;
        if (!spectrogram_take(g, rows, &flags, &t0)) rows->clear();
    };
    Spectrogram a, b;
    std::vector<float> ra, rb;
    rows_of(kNaN, nullptr, &a, &ra);
    const uint32_t B = spectrogram_bins(&a);
    const size_t na = ra.size() / B;
    check_int("row limit: 100 a second by default, one segment a row at 93.75 segments a second", a.average, 1);
    for (const char* combine : {"mean", "peak"}) {
        const bool peak = std::strcmp(combine, "peak") == 0;
        rows_of(25, combine, &b, &rb);
        const std::string nm = std::string("row limit 25, ") + combine;
        check_int(nm + ": segments in a row", b.average, 4);
        check_num(nm + ": row interval (s)", spectrogram_row_interval(&b), 4.0 * 512.0 / fs, 1e-15);
        const size_t nb = rb.size() / B;
        check_int(nm + ": rows, a quarter of the unlimited rows", static_cast<int64_t>(nb),
                  static_cast<int64_t>(na / 4));
        double worst = 0.0;
        for (size_t j = 0; j < nb; ++j)
            for (uint32_t k = 0; k < B; ++k) {
                double sum = 0.0, top = 0.0;
                for (size_t q = 0; q < 4; ++q) {
                    const double p = std::pow(10.0, ra[(4 * j + q) * B + k] / 10.0);
                    sum += p;
                    top = std::max(top, p);
                }
                const double ref = 10.0 * std::log10(peak ? top : sum / 4.0);
                worst = std::max(worst, std::fabs(rb[j * B + k] - ref));
            }
        // the unlimited rows are float32 dBFS, rounded by up to 8e-6 dB at 100 dB, and the limited rows again
        check_num(nm + ": every bin of every row against the four unlimited rows' " +
                      (peak ? "largest power" : "mean power") + " (largest difference, dB)",
                  worst, 0.0, 2e-5);
        spectrogram_free(&b);
    }
    spectrogram_configure(&a, kNaN, nullptr, kNaN, kNaN, 37, "median");
    check_str("row limit 37 and combine median: the settings as they were",
              std::to_string(a.max_rows) + (a.peak ? " peak" : " mean"), "100 mean");
    spectrogram_free(&a);
}

int main() {
    gw_init(30.0);
    gw_lock();  // every part's function runs with the lock held
    check_processing();
    check_sgram_row_limit();
    check_measure();
    check_jtest();
    check_result_publication();
    check_platform();
    check_history_slack();
    check_status_detail();
    check_gateway();
    check_log_readout();
    check_readout_kept();
    gw_unlock();
    std::printf("%d checks, %d failed\n", g_checks, g_failed);
    return g_failed ? 1 : 0;
}
