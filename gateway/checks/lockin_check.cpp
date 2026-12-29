// Checks of the lock-in part (lockin.cpp, delta.cpp, delta_est.cpp) against the Python code, from the reference values
// notes/framework/scripts_archive/gateway_port/reference_tools/lockin_reference.py wrote into gateway/checks/data/lockin_*.json:
//   - the offset's estimation (scm_client/delta.py): cross-correlation with the fraction of a frame, the phase slope,
//     the coarse offset and the output queue from block records, the loop estimate, the newest records of a ring;
//   - the snapshot decoding (scm_client/lockin.py, read_snapshot) and the calibration's factors (lockin_cal);
//   - the commands' arguments (demod_command, fast_command, ctl_command);
//   - the handling of "lockin" and "delta" page messages through gw_handle with a stand-in for the engine's commands,
//     compared with the Python gateway's commands and state fields, ending with a whole offset measurement on synthetic
//     rings in shared memory.
// Each check prints ok or FAIL, its name, the value, the reference, the error and the tolerance; at the end the number
// that failed. Exit code 1 if any failed.
#include <atomic>
#include <chrono>
#include <cmath>
#include <complex>
#include <cstdio>
#include <cstring>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

#include "defaults.h"
#include "delta_est.h"
#include "fft.h"
#include "gw.h"
#include "lockin.h"
#include "modules.h"

#ifndef GATEWAY_SOURCE_DIR
#define GATEWAY_SOURCE_DIR "."
#endif

#ifdef _WIN32
#include <process.h>
#define getpid_ _getpid
#else
#include <unistd.h>
#define getpid_ getpid
#endif

static int g_failed = 0, g_checks = 0;

static void report(bool ok, const std::string& name, const std::string& value, const std::string& ref, double err,
                   double tol) {
    ++g_checks;
    if (!ok) ++g_failed;
    std::printf("%s  %s: value %s, reference %s, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL", name.c_str(),
                value.c_str(), ref.c_str(), err, tol);
}

static std::string num_text(double v) {
    char b[64];
    std::snprintf(b, sizeof(b), "%.17g", v);
    return b;
}

// |value - reference| <= tol (absolute); equal infinities count as equal.
static void check_num(const std::string& name, double v, double ref, double tol) {
    double err = (std::isinf(v) && std::isinf(ref) && (v > 0) == (ref > 0)) ? 0.0 : std::fabs(v - ref);
    if (std::isnan(err)) err = INFINITY;
    report(err <= tol, name, num_text(v), num_text(ref), err, tol);
}

static void check_int(const std::string& name, int64_t v, int64_t ref) {
    report(v == ref, name, std::to_string(v), std::to_string(ref), static_cast<double>(v > ref ? v - ref : ref - v), 0);
}

static void check_bool(const std::string& name, bool v, bool ref) {
    report(v == ref, name, v ? "true" : "false", ref ? "true" : "false", v == ref ? 0 : 1, 0);
}

static void check_str(const std::string& name, const std::string& v, const std::string& ref) {
    report(v == ref, name, "\"" + v + "\"", "\"" + ref + "\"", v == ref ? 0 : 1, 0);
}

// ---- reading the reference files ------------------------------------------------------------------------------------------

static yyjson_doc* load(const char* file) {
    std::string path = std::string(GATEWAY_SOURCE_DIR) + "/checks/data/" + file;
    yyjson_read_err err;
    yyjson_doc* d = yyjson_read_file(path.c_str(), YYJSON_READ_ALLOW_INF_AND_NAN, nullptr, &err);
    if (d == nullptr) {
        report(false, std::string("read ") + file, err.msg ? err.msg : "?", "a JSON file", 1, 0);
        return nullptr;
    }
    return d;
}

static yyjson_val* get(yyjson_val* o, const char* k) { return yyjson_obj_get(o, k); }

static double num(yyjson_val* v, double def = NAN) {  // numbers; "inf" and "-inf" as written by the reference script
    if (v == nullptr) return def;
    if (yyjson_is_num(v)) return yyjson_get_num(v);
    if (yyjson_is_str(v)) {
        if (std::strcmp(yyjson_get_str(v), "inf") == 0) return INFINITY;
        if (std::strcmp(yyjson_get_str(v), "-inf") == 0) return -INFINITY;
    }
    return def;
}

static int64_t inum(yyjson_val* v) { return yyjson_is_num(v) ? static_cast<int64_t>(yyjson_get_num(v)) : 0; }

static std::string text_of(yyjson_val* v) {
    size_t len = 0;
    char* s = yyjson_val_write(v, YYJSON_WRITE_ALLOW_INF_AND_NAN, &len);
    std::string out = s ? std::string(s, len) : "null";
    std::free(s);
    return out;
}

// ---- comparing JSON values ------------------------------------------------------------------------------------------------

struct Cmp {
    int leaves, bad;
    double rtol;
    std::vector<std::string> skip;                          // keys not compared (set_at)
    std::vector<std::pair<std::string, std::string>> names;  // strings of the value that stand for the reference's
};

static void cmp_bad(Cmp* c, const std::string& path, const std::string& v, const std::string& r, double err) {
    ++c->bad;
    report(false, path, v, r, err, c->rtol);
}

static void cmp_json(yyjson_val* v, yyjson_val* r, const std::string& path, Cmp* c) {
    if (r == nullptr || v == nullptr) {
        ++c->leaves;
        if (r != v) cmp_bad(c, path, v ? text_of(v) : "(missing)", r ? text_of(r) : "(missing)", 1);
        return;
    }
    if (yyjson_is_obj(r)) {
        if (!yyjson_is_obj(v)) return cmp_bad(c, path, text_of(v), "an object", 1);
        size_t i, n;
        yyjson_val *k, *x;
        yyjson_obj_foreach(r, i, n, k, x) {
            const char* key = yyjson_get_str(k);
            bool skip = false;
            for (const std::string& s : c->skip) skip = skip || s == key;
            if (skip) {
                ++c->leaves;
                yyjson_val* y = yyjson_obj_get(v, key);
                const bool same_kind = y != nullptr && (yyjson_is_null(y) == yyjson_is_null(x));
                if (!same_kind) cmp_bad(c, path + "." + key, y ? text_of(y) : "(missing)", text_of(x) + " (kind)", 1);
                continue;
            }
            cmp_json(yyjson_obj_get(v, key), x, path + "." + key, c);
        }
        yyjson_obj_foreach(v, i, n, k, x) {
            if (yyjson_obj_get(r, yyjson_get_str(k)) == nullptr) {
                ++c->leaves;
                cmp_bad(c, path + "." + yyjson_get_str(k), text_of(x), "(missing)", 1);
            }
        }
        return;
    }
    if (yyjson_is_arr(r)) {
        if (!yyjson_is_arr(v) || yyjson_arr_size(v) != yyjson_arr_size(r)) {
            ++c->leaves;
            return cmp_bad(c, path, text_of(v), text_of(r), 1);
        }
        for (size_t i = 0; i < yyjson_arr_size(r); ++i)
            cmp_json(yyjson_arr_get(v, i), yyjson_arr_get(r, i), path + "[" + std::to_string(i) + "]", c);
        return;
    }
    ++c->leaves;
    if (yyjson_is_num(r) || (yyjson_is_str(r) && std::isinf(num(r)))) {
        const double rv = num(r);
        if (std::isinf(rv) && yyjson_is_null(v)) return;  // the gateway writes infinities as null
        if (!yyjson_is_num(v)) return cmp_bad(c, path, text_of(v), text_of(r), 1);
        if (yyjson_is_int(r) != yyjson_is_int(v)) return cmp_bad(c, path, text_of(v), text_of(r) + " (integer or not)", 1);
        const double vv = yyjson_get_num(v);
        const double err = std::fabs(vv - rv);
        if (!(err <= c->rtol * std::fabs(rv)) && vv != rv) cmp_bad(c, path, num_text(vv), num_text(rv), err);
        return;
    }
    if (yyjson_is_str(r)) {
        std::string vs = yyjson_is_str(v) ? yyjson_get_str(v) : text_of(v);
        for (const auto& p : c->names)
            if (vs == p.first) vs = p.second;
        if (!yyjson_is_str(v) || vs != yyjson_get_str(r)) cmp_bad(c, path, text_of(v), text_of(r), 1);
        return;
    }
    if (yyjson_is_bool(r)) {
        if (!yyjson_is_bool(v) || yyjson_get_bool(v) != yyjson_get_bool(r)) cmp_bad(c, path, text_of(v), text_of(r), 1);
        return;
    }
    if (yyjson_is_null(r) && !yyjson_is_null(v)) cmp_bad(c, path, text_of(v), "null", 1);
}

static void compare_doc(const std::string& name, yyjson_val* v, yyjson_val* r, Cmp c) {
    c.leaves = c.bad = 0;
    cmp_json(v, r, name, &c);
    report(c.bad == 0, name + " (values compared " + std::to_string(c.leaves) + ")", std::to_string(c.bad) + " differ", "0",
           c.bad, c.rtol);
}

// ---- the signals (lockin_reference.py, Lcg) ---------------------------------------------------------------------------------

struct Lcg {
    uint64_t s;
};

static double lcg_next(Lcg* g) {
    g->s = g->s * 6364136223846793005ull + 1442695040888963407ull;
    return (static_cast<double>(g->s >> 11) / 9007199254740992.0) * 2.0 - 1.0;
}

static std::vector<double> lcg_array(uint64_t seed, size_t n) {
    Lcg g = {seed};
    std::vector<double> v(n);
    for (size_t i = 0; i < n; ++i) v[i] = lcg_next(&g);
    return v;
}

// y[i] = (1 - a) base[i - k + offset] + a base[i - k - 1 + offset] + scale noise[i]
static std::vector<double> delayed(const std::vector<double>& base, int64_t offset, int64_t k, double a,
                                   const std::vector<double>& noise, double scale) {
    std::vector<double> y(noise.size());
    for (size_t i = 0; i < y.size(); ++i) {
        const int64_t ii = static_cast<int64_t>(i);
        y[i] = (1.0 - a) * base[static_cast<size_t>(ii - k + offset)] + a * base[static_cast<size_t>(ii - k - 1 + offset)] +
               scale * noise[i];
    }
    return y;
}

// ---- the offset's estimation ----------------------------------------------------------------------------------------------

static void check_correlate(yyjson_val* cases) {
    size_t i, n;
    yyjson_val* c;
    yyjson_arr_foreach(cases, i, n, c) {
        const std::string name = std::string("correlate, ") + yyjson_get_str(get(c, "name"));
        const size_t nx = static_cast<size_t>(inum(get(c, "nx"))), ny = static_cast<size_t>(inum(get(c, "ny")));
        const int64_t off = 2000;
        std::vector<double> base = lcg_array(static_cast<uint64_t>(inum(get(c, "sb"))), ny + 2 * off);
        std::vector<double> x(nx);
        for (size_t m = 0; m < nx; ++m) x[m] = base[m + off];
        std::vector<double> y = delayed(base, off, inum(get(c, "k")), num(get(c, "a")),
                                        lcg_array(static_cast<uint64_t>(inum(get(c, "sn"))), ny), num(get(c, "scale")));
        const double sign = num(get(c, "sign"));
        for (double& v : y) v = sign * v;
        check_num(name + ": x[2] (generator)", x[2], num(yyjson_arr_get(get(c, "x_head"), 2)), 0.0);
        check_num(name + ": y[2] (generator)", y[2], num(yyjson_arr_get(get(c, "y_head"), 2)), 0.0);
        XcorrResult r;
        const bool ok = delta_correlate(x.data(), nx, y.data(), ny, inum(get(c, "lo")), inum(get(c, "hi")),
                                        inum(get(c, "guard")), &r);
        yyjson_val* ref = get(c, "result");
        check_bool(name + ": a result", ok, !yyjson_is_null(ref));
        if (!ok) continue;
        check_num(name + ": lag (frames)", r.lag, num(get(ref, "lag")), 1e-9);
        check_num(name + ": peak", r.peak, num(get(ref, "peak")), 1e-9 * std::fabs(num(get(ref, "peak"))));
        check_num(name + ": quality", r.quality, num(get(ref, "quality")), 1e-12);
        check_num(name + ": ratio", r.ratio, num(get(ref, "ratio")), 1e-9 * (std::isinf(num(get(ref, "ratio"))) ? 0 : num(get(ref, "ratio"))));
        check_int(name + ": next peak from the peak (lags)", r.next_from_peak, inum(get(ref, "next_from_peak")));
        check_bool(name + ": at the edge", r.at_edge, yyjson_get_bool(get(ref, "at_edge")));
    }
}

static void check_phase_slope(yyjson_val* cases) {
    size_t i, n;
    yyjson_val* c;
    yyjson_arr_foreach(cases, i, n, c) {
        const std::string name = std::string("phase slope, ") + yyjson_get_str(get(c, "name"));
        const size_t nf = static_cast<size_t>(inum(get(c, "n")));
        const int64_t off = 100;
        std::vector<double> base = lcg_array(static_cast<uint64_t>(inum(get(c, "seed"))), nf + 2 * off);
        if (yyjson_get_bool(get(c, "narrow")))
            for (size_t k = 0; k < base.size(); ++k)
                base[k] = std::sin(2 * 3.14159265358979323846 * 8 * static_cast<double>(k) / static_cast<double>(nf));
        std::vector<double> x(nf / 2);
        for (size_t m = 0; m < x.size(); ++m) x[m] = base[m + off];
        std::vector<double> y = delayed(base, off, inum(get(c, "k")), num(get(c, "a")), std::vector<double>(nf / 2, 0.0), 0.0);
        FftRealD* plan = fft_reald_create(static_cast<uint32_t>(nf));
        std::vector<double> buf(nf, 0.0), work(nf), X(nf + 2), Y(nf + 2);
        std::copy(x.begin(), x.end(), buf.begin());
        fft_reald_forward(plan, buf.data(), X.data(), work.data());
        std::fill(buf.begin(), buf.end(), 0.0);
        std::copy(y.begin(), y.end(), buf.begin());
        fft_reald_forward(plan, buf.data(), Y.data(), work.data());
        fft_reald_destroy(plan);
        std::vector<std::complex<double>> S(nf / 2 + 1);
        for (size_t k = 0; k < S.size(); ++k)
            S[k] = std::conj(std::complex<double>(X[2 * k], X[2 * k + 1])) * std::complex<double>(Y[2 * k], Y[2 * k + 1]);
        double frac = 0.0;
        const bool ok = delta_phase_slope_fraction(S, inum(get(c, "lag")), nf, 0.1, &frac);
        yyjson_val* ref = get(c, "frac");
        check_bool(name + ": a fraction", ok, !yyjson_is_null(ref));
        if (ok && !yyjson_is_null(ref)) check_num(name + ": fraction (frames)", frac, num(ref), 1e-9);
    }
}

static void check_fractional_delay_polarity() {
    constexpr size_t n = 8192;
    constexpr double lag = 120.35, two_pi = 6.283185307179586;
    std::vector<double> x(n, 0.0), work(n), half(n + 2), y(n);
    BlockRecord good{}, gap{}, bad{};
    good.qpc_100ns = 1000;
    good.frames = 128;
    good.first_index = 700;
    good.device_position = 600;
    gap = bad = good;
    gap.first_index = bad.first_index = 900;
    gap.flags = BLK_GAP;
    bad.flags = BLK_TIMESTAMP_ERROR;
    double coarse = 0, queue = 0;
    check_bool("bad timestamps and gaps skipped", delta_coarse_from_records({bad, good}, {gap, bad, good},
               48000, &coarse), true);
    check_num("valid timestamp pair", coarse, 100, 1e-9);
    check_bool("invalid timestamps alone cannot measure the queue",
               delta_output_queue_from_records({gap, bad}, 48000, &queue), false);
    XcorrResult silent{};
    check_bool("silent correlation", delta_correlate(x.data(), n, y.data(), n, 100, 140, 4, &silent), true);
    check_num("silence has no dominant peak", silent.ratio, 0, 0);
    const auto noise = lcg_array(91, 6144);
    for (size_t m = 0; m < noise.size(); ++m) {
        const double w = 0.5 - 0.5 * std::cos(two_pi * static_cast<double>(m) / static_cast<double>(noise.size() - 1));
        x[1024 + m] = w * noise[m];
    }
    // Apply the known fractional delay to a zero-padded burst without using the estimator.
    FftRealD* plan = fft_reald_create(n);
    check_bool("fractional delay FFT plan", plan != nullptr, true);
    if (!plan) return;
    fft_reald_forward(plan, x.data(), half.data(), work.data());
    for (size_t k = 0; k <= n / 2; ++k) {
        const std::complex<double> sample(half[2 * k], half[2 * k + 1]);
        const auto shifted = sample * std::polar(1.0, -two_pi * static_cast<double>(k) * lag / n);
        half[2 * k] = shifted.real();
        half[2 * k + 1] = shifted.imag();
    }
    fft_reald_inverse(plan, half.data(), y.data());
    fft_reald_destroy(plan);
    for (const bool inverted : {false, true}) {
        if (inverted)
            for (double& v : y) v = -v;
        const std::string name = inverted ? "inverted fractional delay" : "non-inverted fractional delay";
        XcorrResult r{};
        const bool ok = delta_correlate(x.data(), x.size(), y.data(), y.size(), 100, 140, 4, &r);
        check_bool(name + ": a result", ok, true);
        if (!ok) continue;
        check_num(name + " (frames)", r.lag, lag, 0.005);
        check_bool(name + ": negative peak", r.peak < 0, inverted);
    }
}

static BlockRecord block_of(yyjson_val* r) {
    BlockRecord b;
    b.first_index = static_cast<uint64_t>(yyjson_get_num(get(r, "first_index")));
    b.device_position = static_cast<uint64_t>(yyjson_get_num(get(r, "device_position")));
    b.qpc_100ns = static_cast<uint64_t>(yyjson_get_num(get(r, "qpc_100ns")));
    b.frames = static_cast<uint32_t>(yyjson_get_num(get(r, "frames")));
    b.flags = static_cast<uint32_t>(yyjson_get_num(get(r, "flags")));
    return b;
}

// A stream mapping in process memory with only its block ring (for delta_recent_records): records in the order written.
struct BlockOnly {
    StreamMap sm;
    std::vector<BlockRecord> recs;
    std::atomic<uint64_t> count;
};

static void block_only(BlockOnly* b, yyjson_val* list, uint64_t capacity) {
    b->recs.assign(static_cast<size_t>(capacity), BlockRecord());
    size_t i, n;
    yyjson_val* r;
    uint64_t c = 0;
    yyjson_arr_foreach(list, i, n, r) b->recs[static_cast<size_t>(c++ & (capacity - 1))] = block_of(r);
    b->count.store(c);
    blocks_view(&b->sm.v.blocks, b->recs.data(), &b->count, capacity);
}

static void check_records(yyjson_val* cases, yyjson_val* loops, yyjson_val* wrap) {
    size_t i, n;
    yyjson_val* c;
    yyjson_arr_foreach(cases, i, n, c) {
        const std::string name = std::string("records, ") + yyjson_get_str(get(c, "name"));
        BlockOnly bo, bi;
        block_only(&bo, get(c, "out"), 64);
        block_only(&bi, get(c, "inp"), 64);
        const double rate = num(get(c, "rate"));
        check_int(name + ": newest output records kept", static_cast<int64_t>(delta_recent_records(&bo.sm).size()),
                  inum(get(c, "recent_out")));
        double coarse = 0.0, q = 0.0;
        const bool have_c = delta_coarse_offset(&bo.sm, &bi.sm, rate, &coarse);
        check_bool(name + ": a coarse offset", have_c, !yyjson_is_null(get(c, "coarse")));
        if (have_c) check_num(name + ": coarse offset (frames)", coarse, num(get(c, "coarse")), 1e-9);
        const bool have_q = delta_output_queue(&bo.sm, rate, &q);
        check_bool(name + ": an output queue", have_q, !yyjson_is_null(get(c, "queue")));
        if (have_q) check_num(name + ": output queue (s)", q, num(get(c, "queue")), 1e-15);
    }
    yyjson_arr_foreach(loops, i, n, c) {
        double loop = 0, fc = 0;
        delta_loop_estimate(num(get(c, "t_q")), num(get(c, "t_x")), &loop, &fc);
        const std::string name = "loop estimate, T_q " + num_text(num(get(c, "t_q"))) + " s";
        check_num(name + ": loop (s)", loop, num(yyjson_arr_get(get(c, "result"), 0)), 1e-15);
        check_num(name + ": crossover (Hz)", fc, num(yyjson_arr_get(get(c, "result"), 1)), 1e-12);
    }
    BlockOnly bw;
    block_only(&bw, get(wrap, "records"), static_cast<uint64_t>(inum(get(wrap, "block_capacity"))));
    std::vector<BlockRecord> got = delta_recent_records(&bw.sm);
    yyjson_val* firsts = get(wrap, "firsts");
    check_int("records after the ring wrapped: count", static_cast<int64_t>(got.size()), static_cast<int64_t>(yyjson_arr_size(firsts)));
    for (size_t k = 0; k < got.size() && k < yyjson_arr_size(firsts); ++k)
        check_int("records after the ring wrapped: newest " + std::to_string(k), static_cast<int64_t>(got[k].first_index),
                  inum(yyjson_arr_get(firsts, k)));
}

// ---- the snapshot and the calibration -------------------------------------------------------------------------------------

static void check_snapshots(yyjson_val* cases) {
    size_t i, n;
    yyjson_val* c;
    yyjson_arr_foreach(cases, i, n, c) {
        Result r;
        std::memset(static_cast<void*>(&r.h), 0, sizeof(r.h));
        std::memset(r.raw_header, 0, sizeof(r.raw_header));
        const std::string name = yyjson_get_str(get(c, "name"));
        std::memcpy(r.raw_header + 160, name.data(), name.size());
        r.h.dx = num(get(c, "dx"));
        r.number = 7;
        yyjson_val* vals = get(c, "values");
        std::vector<double> v(yyjson_arr_size(vals));
        for (size_t k = 0; k < v.size(); ++k) v[k] = num(yyjson_arr_get(vals, k));
        r.values.resize(v.size() * 8);
        std::memcpy(r.values.data(), v.data(), r.values.size());
        LockinSnapshot s;
        const bool ok = lockin_decode_snapshot(&r, &s);
        const std::string label = "snapshot of " + std::to_string(inum(get(c, "rows"))) + " rows, stream \"" + name + "\"";
        check_bool(label + ": decoded", ok, true);
        if (!ok) continue;
        std::string text = lockin_snapshot_json(&s);
        yyjson_doc* d = yyjson_read(text.data(), text.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
        Cmp cmp = {};
        cmp.rtol = 0.0;
        compare_doc(label, yyjson_doc_get_root(d), get(c, "snapshot"), cmp);
        yyjson_doc_free(d);
    }
    // fewer than 10 rows: no snapshot (the Python code would fail on the missing rows)
    Result r;
    std::memset(static_cast<void*>(&r.h), 0, sizeof(r.h));
    std::memset(r.raw_header, 0, sizeof(r.raw_header));
    r.values.assign(9 * 16 * 8, 0);
    LockinSnapshot s;
    check_bool("snapshot of 9 rows: refused", lockin_decode_snapshot(&r, &s), false);
}

// The reference's stand-in factor (lockin_reference.py, calibration_case).
static bool cal_factor(int ch, double f, double* re, double* im) {
    if (ch == 3 || !(f > 0)) return false;
    if (ch == 4 || ch == 5 || ch == 6) {
        *re = 1.0 + (ch == 4 ? 0.0 : ch == 5 ? 0.005 : 0.02);
        *im = 0.0;
        return true;
    }
    *re = 1.0 + 0.1 * ch + f / 1e4;
    *im = -0.05 * ch;
    return true;
}

static std::string cal_name() { return "bench set 1"; }

static void check_calibration(yyjson_val* c) {
    yyjson_mut_doc* sd = G->store.doc;
    yyjson_mut_val* demods = jget(store_obj(&G->store, "lockin"), "demods");
    yyjson_val* cfgs = get(c, "cfg");
    for (size_t j = 0; j < 8; ++j) {
        yyjson_mut_val* d = yyjson_mut_arr_get(demods, j);
        yyjson_val* cf = yyjson_arr_get(cfgs, j);
        jset_bool(sd, d, "on", yyjson_get_bool(get(cf, "on")));
        jset_int(sd, d, "a", inum(get(cf, "a")));
        if (get(cf, "b") != nullptr) jset_int(sd, d, "b", inum(get(cf, "b")));
        jset_str(sd, d, "input", yyjson_get_str(get(cf, "input")));
        jset_int(sd, d, "ratio_to", inum(get(cf, "ratio_to")));
    }
    LockinSnapshot s = {};
    for (size_t j = 0; j < 8; ++j) s.demods[j].ref_hz = num(yyjson_arr_get(get(c, "ref_hz"), j));
    lockin_set_calibration_hooks(cal_factor, cal_name);
    lockin_apply_calibration(&s);
    lockin_set_calibration_hooks(nullptr, nullptr);
    check_str("calibration: name", s.calibration, "bench set 1");
    yyjson_val* cal = get(c, "cal");
    for (size_t j = 0; j < 8; ++j) {
        yyjson_val* r = yyjson_arr_get(cal, j);
        const std::string name = "calibration: demodulator " + std::to_string(j + 1);
        check_bool(name + " has a factor", s.demods[j].has_cal, !yyjson_is_null(r));
        if (s.demods[j].has_cal && !yyjson_is_null(r)) {
            check_num(name + " factor re", s.demods[j].cal_re, num(yyjson_arr_get(r, 0)), 1e-15);
            check_num(name + " factor im", s.demods[j].cal_im, num(yyjson_arr_get(r, 1)), 1e-15);
        }
    }
    // put the demodulators' settings back as they start (the message checks start from the defaults)
    store_default("lockin", "lockin");
}

// ---- the commands ---------------------------------------------------------------------------------------------------------

static void check_command_list(const char* what, yyjson_val* cases, LockinArgs (*fn)(yyjson_mut_val*)) {
    size_t i, n;
    yyjson_val* c;
    yyjson_arr_foreach(cases, i, n, c) {
        yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
        yyjson_mut_val* s = yyjson_val_mut_copy(d, get(c, "settings"));
        LockinArgs a = fn(s);
        const std::string name = std::string(what) + " " + text_of(get(c, "settings"));
        yyjson_val* args = get(c, "args");
        yyjson_val* iargs = get(c, "iargs");
        check_int(name + ": args count", a.nargs, static_cast<int64_t>(yyjson_arr_size(args)));
        check_int(name + ": iargs count", a.niargs, static_cast<int64_t>(yyjson_arr_size(iargs)));
        for (int k = 0; k < a.nargs && k < static_cast<int>(yyjson_arr_size(args)); ++k)
            check_num(name + ": args[" + std::to_string(k) + "]", a.args[k], num(yyjson_arr_get(args, k)), 0.0);
        for (int k = 0; k < a.niargs && k < static_cast<int>(yyjson_arr_size(iargs)); ++k)
            check_int(name + ": iargs[" + std::to_string(k) + "]", a.iargs[k], inum(yyjson_arr_get(iargs, k)));
        yyjson_mut_doc_free(d);
    }
}

// ---- the page messages through a stand-in for the engine ------------------------------------------------------------------

struct Sent {
    uint32_t code, target;
    std::vector<double> args;
    std::vector<int64_t> iargs;
};

static std::mutex g_sent_mu;
static std::vector<Sent> g_sent;
static yyjson_val* g_refuse = nullptr;  // {"code": [result code, reply]} for the step running
static double g_source_start = 0;
static bool g_retune_restarted = false;  // command 76's answer: a synchronous mean started again

// Answers as the reference's StandIn: CS_DONE, result code 0, results [0.25, 1.5, 100, 0] (code 40: the burst's first
// output index), reply "ok"; a code in the step's refusals with its result code and reply.
static void stand_in(uint32_t code, uint32_t target, const std::vector<double>& args, const std::vector<int64_t>& iargs,
                     const char* text, CmdResult* out) {
    (void)text;
    {
        std::lock_guard<std::mutex> g(g_sent_mu);
        g_sent.push_back(Sent{code, target, args, iargs});
    }
    std::memset(out, 0, sizeof(*out));
    out->status = CS_DONE;
    yyjson_val* rf = g_refuse ? yyjson_obj_get(g_refuse, std::to_string(code).c_str()) : nullptr;
    if (rf != nullptr) {
        out->result_code = static_cast<int>(inum(yyjson_arr_get(rf, 0)));
        std::snprintf(out->reply, sizeof(out->reply), "%s", yyjson_get_str(yyjson_arr_get(rf, 1)));
        return;
    }
    if (code == CMD_SOURCE_SET) {
        out->results[0] = g_source_start;
        out->results[3] = 5;  // the output generation in set_state
    } else if (code == CMD_LOCKIN_RETUNE) {  // as the engine: the frequency, and whether a mean started again
        out->results[0] = args.empty() ? 0.0 : args[0];
        out->results[1] = g_retune_restarted ? 1.0 : 0.0;
    } else {
        out->results[0] = 0.25;
        out->results[1] = 1.5;
        out->results[2] = 100.0;
    }
    std::snprintf(out->reply, sizeof(out->reply), "ok");
}

// A stream mapping in shared memory, filled as the reference's FakeStream.
struct ShmStream {
    SharedMapping m;
    StreamViews v;
    bool ok;
};

static void make_stream(ShmStream* s, const std::string& name, uint32_t rate, uint32_t channels, uint64_t capacity,
                        uint64_t largest, uint64_t block_capacity, uint64_t wc, yyjson_val* records) {
    char err[160];
    const uint64_t bytes = stream_layout(capacity, channels, block_capacity).total_bytes;
    s->ok = shm_create(&s->m, name.c_str(), bytes, err, sizeof(err)) &&
            stream_init(s->m.base, bytes, 1, rate, channels, capacity, largest, block_capacity, &s->v);
    if (!s->ok) {
        report(false, "shared memory for " + name, err, "created", 1, 0);
        return;
    }
    s->v.ring.counts->write_count.store(wc);
    size_t i, n;
    yyjson_val* r;
    uint64_t c = 0;
    yyjson_arr_foreach(records, i, n, r) s->v.blocks.recs[c++ & (block_capacity - 1)] = block_of(r);
    s->v.blocks.count->store(c);
}

// The synthetic rings of the measurement (lockin_reference.py, meas_streams).
static bool make_meas_streams(yyjson_val* meas, yyjson_val* streams, const std::string& in_name,
                              const std::string& out_name, ShmStream* si, ShmStream* so) {
    const uint32_t rate = static_cast<uint32_t>(inum(get(meas, "rate")));
    const uint32_t cho = static_cast<uint32_t>(inum(get(meas, "out_channels")));
    const uint32_t chi = static_cast<uint32_t>(inum(get(meas, "in_channels")));
    const uint64_t cap = static_cast<uint64_t>(inum(get(meas, "capacity")));
    const uint64_t largest = static_cast<uint64_t>(inum(get(meas, "largest")));
    const uint64_t bcap = static_cast<uint64_t>(inum(get(meas, "block_capacity")));
    const uint64_t wco = static_cast<uint64_t>(inum(get(meas, "wc_out"))), wci = static_cast<uint64_t>(inum(get(meas, "wc_in")));
    make_stream(so, out_name, rate, cho, cap, largest, bcap, wco, get(streams, "out_records"));
    make_stream(si, in_name, rate, chi, cap, largest, bcap, wci, get(streams, "in_records"));
    if (!so->ok || !si->ok) return false;
    const int64_t off = inum(get(meas, "base_offset"));
    std::vector<double> base = lcg_array(static_cast<uint64_t>(inum(get(meas, "base_seed"))), static_cast<size_t>(cap + 2 * off));
    std::vector<double> o0 = lcg_array(static_cast<uint64_t>(inum(get(meas, "out0_seed"))), static_cast<size_t>(wco));
    std::vector<double> i0 = lcg_array(static_cast<uint64_t>(inum(get(meas, "in0_seed"))), static_cast<size_t>(wci));
    std::vector<double> nz = lcg_array(static_cast<uint64_t>(inum(get(meas, "noise_seed"))), static_cast<size_t>(wci));
    const int64_t k = inum(get(meas, "k"));
    const double a = num(get(meas, "a")), scale = num(get(meas, "noise_scale"));
    for (uint64_t i = 0; i < wco; ++i) {
        float* f = so->v.ring.data + (i % cap) * cho;
        f[0] = static_cast<float>(o0[static_cast<size_t>(i)]);
        f[1] = static_cast<float>(base[static_cast<size_t>(static_cast<int64_t>(i) + off)]);
    }
    for (uint64_t i = 0; i < wci; ++i) {
        float* f = si->v.ring.data + (i % cap) * chi;
        const int64_t ii = static_cast<int64_t>(i);
        f[0] = static_cast<float>(i0[static_cast<size_t>(i)]);
        const double v = (1.0 - a) * base[static_cast<size_t>(ii - k + off)] + a * base[static_cast<size_t>(ii - k - 1 + off)] +
                         scale * nz[static_cast<size_t>(i)];
        f[1] = static_cast<float>(v);
    }
    return true;
}

static void set_state(const std::string& in_name, const std::string& out_name, uint32_t sess_in, uint32_t rate,
                      uint32_t chi, uint32_t cho) {
    std::memset(&G->state, 0, sizeof(G->state));
    G->state.stream_count = 2;
    StreamStatus& si = G->state.streams[0];
    si.in_use = 1;
    si.direction = DIR_CAPTURE;
    std::snprintf(si.stream_mapping, sizeof(si.stream_mapping), "%s", in_name.c_str());
    si.generation = 3;
    si.session = sess_in;
    si.sample_rate = rate;
    si.channels = chi;
    StreamStatus& so = G->state.streams[1];
    so.in_use = 1;
    so.direction = DIR_RENDER;
    std::snprintf(so.stream_mapping, sizeof(so.stream_mapping), "%s", out_name.c_str());
    so.generation = 5;
    so.session = 2;
    so.sample_rate = rate;
    so.channels = cho;
    G->have_state = true;
}

static bool measuring() {
    gw_lock();
    const bool on = jbool(store_obj(&G->store, "delta"), "measuring", false);
    gw_unlock();
    return on;
}

static void check_messages(yyjson_val* root, yyjson_val* meas) {
    const std::string pid = std::to_string(getpid_());
    const std::string ref_in = yyjson_get_str(get(root, "in_name")), ref_out = yyjson_get_str(get(root, "out_name"));
    const std::string in_name = ref_in + "-" + pid, out_name = ref_out + "-" + pid;
    ShmStream si = {}, so = {};
    const bool rings = make_meas_streams(meas, get(root, "streams"), in_name, out_name, &si, &so);
    check_bool("synthetic rings in shared memory", rings, true);
    g_source_start = num(get(meas, "source_start"));
    const uint32_t rate = static_cast<uint32_t>(inum(get(meas, "rate")));
    const uint32_t chi = static_cast<uint32_t>(inum(get(meas, "in_channels")));
    const uint32_t cho = static_cast<uint32_t>(inum(get(meas, "out_channels")));
    // an engine the handlers can ask for (they only ask whether there is one); commands go to the stand-in
    G->engine = std::shared_ptr<EngineLink>(new EngineLink(), [](EngineLink*) {});
    gw_set_command_hook(stand_in);
    set_state(in_name, out_name, 1, rate, chi, cho);

    // the default state's delta field (no stream keys yet in the Python gateway: compare what does not depend on them)
    {
        gw_lock();
        std::string text = gw_state_message();
        gw_unlock();
        yyjson_doc* d = yyjson_read(text.data(), text.size(), 0);
        yyjson_val* dl = get(yyjson_doc_get_root(d), "delta");
        yyjson_val* ref = get(root, "defaults");
        size_t i, n;
        yyjson_val *k, *x;
        int bad = 0, leaves = 0;
        yyjson_obj_foreach(ref, i, n, k, x) {
            ++leaves;
            yyjson_val* y = get(dl, yyjson_get_str(k));
            if (y == nullptr || text_of(y) != text_of(x)) {
                ++bad;
                report(false, std::string("delta default .") + yyjson_get_str(k), y ? text_of(y) : "(missing)", text_of(x), 1, 0);
            }
        }
        report(bad == 0 && yyjson_obj_size(dl) == yyjson_obj_size(ref),
               "delta field at start (values compared " + std::to_string(leaves) + ")", std::to_string(bad) + " differ, " +
               std::to_string(yyjson_obj_size(dl)) + " fields", "0 differ, " + std::to_string(yyjson_obj_size(ref)) + " fields",
               bad, 0);
        yyjson_doc_free(d);
    }

    yyjson_val* steps = get(root, "steps");
    size_t i, n;
    yyjson_val* st;
    yyjson_arr_foreach(steps, i, n, st) {
        {
            std::lock_guard<std::mutex> g(g_sent_mu);
            g_sent.clear();
        }
        g_refuse = get(st, "refuse");
        std::string label;
        if (get(st, "state") != nullptr) {
            label = "step " + std::to_string(i + 1) + " state " + text_of(get(st, "state"));
            gw_lock();
            set_state(in_name, out_name, static_cast<uint32_t>(inum(get(get(st, "state"), "sess_in"))), rate, chi, cho);
            gw_unlock();
        } else {
            yyjson_val* msg = get(st, "msg");
            const std::string text = text_of(msg);
            label = "step " + std::to_string(i + 1) + " " + text;
            if (label.size() > 110) label = label.substr(0, 107) + "...";
            Msg m;
            if (!msg_parse(text.data(), text.size(), &m)) {
                report(false, label + ": parsed", "no", "yes", 1, 0);
                continue;
            }
            m.page = 0;
            const std::string kind = mstr(&m, "type", "");
            gw_lock();
            gw_handle(kind.c_str(), &m);
            gw_unlock();
            msg_free(&m);
            const auto t0 = std::chrono::steady_clock::now();
            while (measuring() && std::chrono::steady_clock::now() - t0 < std::chrono::seconds(30))
                std::this_thread::sleep_for(std::chrono::milliseconds(20));
        }
        // the commands sent
        std::vector<Sent> sent;
        {
            std::lock_guard<std::mutex> g(g_sent_mu);
            sent = g_sent;
        }
        yyjson_val* ref_sent = get(st, "sent");
        check_int(label + ": commands sent", static_cast<int64_t>(sent.size()), static_cast<int64_t>(yyjson_arr_size(ref_sent)));
        for (size_t c = 0; c < sent.size() && c < yyjson_arr_size(ref_sent); ++c) {
            yyjson_val* rc = yyjson_arr_get(ref_sent, c);
            const std::string cl = label + ": command " + std::to_string(c + 1);
            check_int(cl + " code", sent[c].code, inum(yyjson_arr_get(rc, 0)));
            check_int(cl + " target", sent[c].target, inum(yyjson_arr_get(rc, 1)));
            yyjson_val* ra = yyjson_arr_get(rc, 2);
            yyjson_val* ri = yyjson_arr_get(rc, 3);
            check_int(cl + " args count", static_cast<int64_t>(sent[c].args.size()), static_cast<int64_t>(yyjson_arr_size(ra)));
            check_int(cl + " iargs count", static_cast<int64_t>(sent[c].iargs.size()), static_cast<int64_t>(yyjson_arr_size(ri)));
            for (size_t k = 0; k < sent[c].args.size() && k < yyjson_arr_size(ra); ++k) {
                const double rv = num(yyjson_arr_get(ra, k));
                // the measured offset comes through two FFTs and a weighted sum: allow their rounding
                const double tol = sent[c].code == CMD_DELTA_SET ? 1e-9 * std::fmax(1.0, std::fabs(rv)) : 0.0;
                check_num(cl + " args[" + std::to_string(k) + "]", sent[c].args[k], rv, tol);
            }
            for (size_t k = 0; k < sent[c].iargs.size() && k < yyjson_arr_size(ri); ++k)
                check_int(cl + " iargs[" + std::to_string(k) + "]", sent[c].iargs[k], inum(yyjson_arr_get(ri, k)));
        }
        // the state's fields lockin and delta
        gw_lock();
        std::string text = gw_state_message();
        gw_unlock();
        yyjson_doc* d = yyjson_read(text.data(), text.size(), 0);
        yyjson_val* root_v = yyjson_doc_get_root(d);
        Cmp cl = {};
        cl.rtol = 0.0;
        compare_doc(label + ": state.lockin", get(root_v, "lockin"), get(st, "lockin"), cl);
        Cmp cd = {};
        cd.rtol = 1e-9;
        cd.skip.push_back("set_at");
        cd.names.push_back({in_name, ref_in});
        cd.names.push_back({out_name, ref_out});
        compare_doc(label + ": state.delta", get(root_v, "delta"), get(st, "delta"), cd);
        yyjson_doc_free(d);
    }
    gw_set_command_hook(nullptr);
    G->engine.reset();
    if (si.ok) shm_close(&si.m);
    if (so.ok) shm_close(&so.m);
}

// ---- the live retune (command 76; interfaces.md, Section 16.8) ------------------------------------------------------

static std::string lockin_state_text() {
    gw_lock();
    std::string text = gw_state_message();
    gw_unlock();
    return text;
}

// A field of state.lockin: list[j].key as a number, or messages.panel as text (in *text).
static double state_field(const char* list, int j, const char* key, const char* panel, std::string* text) {
    const std::string s = lockin_state_text();
    yyjson_doc* d = yyjson_read(s.data(), s.size(), 0);
    yyjson_val* lk = get(yyjson_doc_get_root(d), "lockin");
    double v = NAN;
    if (list != nullptr) v = num(get(yyjson_arr_get(get(lk, list), static_cast<size_t>(j)), key));
    if (panel != nullptr && text != nullptr) {
        yyjson_val* t = get(get(lk, "messages"), panel);
        *text = t != nullptr && yyjson_is_str(t) ? yyjson_get_str(t) : "";
    }
    yyjson_doc_free(d);
    return v;
}

static void check_retune() {
    std::printf("the live retune: page messages retune and fast_retune (command 76)\n");
    G->engine = std::shared_ptr<EngineLink>(new EngineLink(), [](EngineLink*) {});
    gw_set_command_hook(stand_in);
    g_refuse = nullptr;
    auto handle = [](const std::string& text) {
        {
            std::lock_guard<std::mutex> g(g_sent_mu);
            g_sent.clear();
        }
        Msg m;
        if (!msg_parse(text.data(), text.size(), &m)) {
            report(false, "parsed: " + text, "no", "yes", 1, 0);
            return;
        }
        m.page = 0;
        gw_lock();
        gw_handle("lockin", &m);
        gw_unlock();
        msg_free(&m);
    };
    auto sent = []() {
        std::lock_guard<std::mutex> g(g_sent_mu);
        return g_sent;
    };
    std::string said;
    handle(R"({"type":"lockin","action":"set","index":0,"settings":{"ref":"oscillator","freq_hz":1000}})");
    handle(R"({"type":"lockin","action":"retune","index":0,"freq_hz":1500.125})");
    std::vector<Sent> s = sent();
    check_int("retune: commands sent", static_cast<int64_t>(s.size()), 1);
    if (s.size() == 1) {
        check_int("retune: code", s[0].code, CMD_LOCKIN_RETUNE);
        check_int("retune: target (demodulator 1)", s[0].target, 0);
        check_int("retune: iargs[0] (0, the bank)", s[0].iargs.empty() ? -1 : s[0].iargs[0], 0);
        check_num("retune: args[0] (Hz)", s[0].args.empty() ? NAN : s[0].args[0], 1500.125, 0.0);
    }
    check_num("retune: state.lockin.demods[0].freq_hz", state_field("demods", 0, "freq_hz", "demod", &said), 1500.125, 0.0);
    report(said == "demodulator 1: retuned to 1500.125 Hz", "retune: the panel's line", said,
           "demodulator 1: retuned to 1500.125 Hz", said == "demodulator 1: retuned to 1500.125 Hz" ? 0 : 1, 0);

    const char* refusal = R"({"76":[3,"demodulator is off"]})";
    yyjson_doc* rf = yyjson_read(refusal, std::strlen(refusal), 0);
    g_refuse = yyjson_doc_get_root(rf);
    handle(R"({"type":"lockin","action":"retune","index":0,"freq_hz":2000})");
    g_refuse = nullptr;
    check_num("refused retune: the stored frequency stays (Hz)", state_field("demods", 0, "freq_hz", "demod", &said),
              1500.125, 0.0);
    const std::string want_refused = "demodulator 1: refused: demodulator is off; the settings in force stay";
    report(said == want_refused, "refused retune: the panel's line", said, want_refused, said == want_refused ? 0 : 1, 0);
    yyjson_doc_free(rf);

    g_retune_restarted = true;
    handle(R"({"type":"lockin","action":"retune","index":0,"freq_hz":1500.125})");
    g_retune_restarted = false;
    state_field(nullptr, 0, nullptr, "demod", &said);
    const std::string want_mean = "demodulator 1: retuned to 1500.125 Hz, the synchronous mean started again";
    report(said == want_mean, "retune of a synchronous mean: the panel's line", said, want_mean, said == want_mean ? 0 : 1,
           0);

    handle(R"({"type":"lockin","action":"retune","index":0})");
    check_int("retune without freq_hz: commands sent", static_cast<int64_t>(sent().size()), 0);
    state_field(nullptr, 0, nullptr, "demod", &said);
    const std::string want_none = "demodulator 1: refused: no frequency given; the settings in force stay";
    report(said == want_none, "retune without freq_hz: the panel's line", said, want_none, said == want_none ? 0 : 1, 0);

    handle(R"({"type":"lockin","action":"fast_set","index":1,"settings":{"ref":"oscillator","freq_hz":1000}})");
    handle(R"({"type":"lockin","action":"fast_retune","index":1,"freq_hz":777})");
    s = sent();
    check_int("fast_retune: commands sent", static_cast<int64_t>(s.size()), 1);
    if (s.size() == 1) {
        check_int("fast_retune: code", s[0].code, CMD_LOCKIN_RETUNE);
        check_int("fast_retune: target (fast demodulator 2)", s[0].target, 1);
        check_int("fast_retune: iargs[0] (1, a fast one)", s[0].iargs.empty() ? -1 : s[0].iargs[0], 1);
        check_num("fast_retune: args[0] (Hz)", s[0].args.empty() ? NAN : s[0].args[0], 777.0, 0.0);
    }
    check_num("fast_retune: state.lockin.fast[1].freq_hz", state_field("fast", 1, "freq_hz", "fast", &said), 777.0, 0.0);
    report(said == "fast demodulator 2: retuned to 777.000 Hz", "fast_retune: the panel's line", said,
           "fast demodulator 2: retuned to 777.000 Hz", said == "fast demodulator 2: retuned to 777.000 Hz" ? 0 : 1, 0);
    handle(R"({"type":"lockin","action":"retune","index":8,"freq_hz":1000})");
    check_int("retune of demodulator 9, beyond the bank: commands sent", static_cast<int64_t>(sent().size()), 0);
    gw_set_command_hook(nullptr);
    G->engine.reset();
}

// ---- Auto phase waiting in the engine: the gateway follows it (command 52, iargs[0] 1) --------------------------------

// The engine's answers to command 52 in turn: the request waits (12.3 s left), the first question too (11.2 s), the
// second finds it applied at 0.6 rad. Any other command as stand_in.
static int g_ap_answers = 0;
static void ap_stand_in(uint32_t code, uint32_t target, const std::vector<double>& args,
                        const std::vector<int64_t>& iargs, const char* text, CmdResult* out) {
    if (code != CMD_LOCKIN_AUTOPHASE) {
        stand_in(code, target, args, iargs, text, out);
        return;
    }
    {
        std::lock_guard<std::mutex> g(g_sent_mu);
        g_sent.push_back(Sent{code, target, args, iargs});
    }
    std::memset(out, 0, sizeof(*out));
    out->status = CS_DONE;
    const int n = g_ap_answers++;
    const double left = n == 0 ? 12.3 : n == 1 ? 11.2 : 0.0;
    out->results[0] = n >= 2 ? 0.6 : 0.0;
    out->results[1] = left;
    out->results[2] = n >= 2 ? 1.0 : 2.0;  // LOCKIN_AP_APPLIED, LOCKIN_AP_WAITING (engine/src/lockin.h)
    std::snprintf(out->reply, sizeof(out->reply), "%s", n >= 2 ? "phase offset set" : "averaging 10 tau");
}

static void check_autophase_wait() {
    std::printf("Auto phase waiting in the engine: the time left said, the offset stored when it applies\n");
    G->engine = std::shared_ptr<EngineLink>(new EngineLink(), [](EngineLink*) {});
    gw_set_command_hook(ap_stand_in);
    g_refuse = nullptr;
    g_ap_answers = 0;
    auto handle = [](const std::string& text) {
        Msg m;
        if (!msg_parse(text.data(), text.size(), &m)) return;
        m.page = 0;
        gw_lock();
        gw_handle("lockin", &m);
        gw_unlock();
        msg_free(&m);
    };
    // a tick of the main loop, then time for the question's thread, which runs holding the lock: taking the lock after
    // it has started waits for its end
    auto tick = [](double t) {
        gw_lock();
        lockin_tick(t);
        gw_unlock();
        for (int i = 0; i < 3; ++i) {
            std::this_thread::sleep_for(std::chrono::milliseconds(30));
            gw_lock();
            gw_unlock();
        }
    };
    std::string said;
    handle(R"({"type":"lockin","action":"set","index":0,"settings":{"ref":"oscillator","freq_hz":1000,"phase_deg":0}})");
    {
        std::lock_guard<std::mutex> g(g_sent_mu);
        g_sent.clear();
    }
    handle(R"({"type":"lockin","action":"autophase","index":0})");
    double deg = state_field("demods", 0, "phase_deg", "demod", &said);
    const std::string want_wait = "demodulator 1: Auto phase averaging the newest 10 time constants, 13 s left";
    report(said == want_wait, "asked with too few settled outputs: the reply line", said, want_wait,
           said == want_wait ? 0 : 1, 0);
    check_num("  the stored offset stays (deg)", deg, 0.0, 0.0);
    tick(1000.0);  // the first tick sets the time of the first question
    check_int("  the first tick asks nothing yet: commands 52 sent", g_ap_answers, 1);
    tick(1000.6);
    state_field("demods", 0, "phase_deg", "demod", &said);
    const std::string want_left = "demodulator 1: Auto phase averaging the newest 10 time constants, 12 s left";
    report(said == want_left, "half a second on: asked, the time left said again", said, want_left,
           said == want_left ? 0 : 1, 0);
    {
        std::lock_guard<std::mutex> g(g_sent_mu);
        const bool asked = !g_sent.empty() && g_sent.back().code == CMD_LOCKIN_AUTOPHASE &&
                           !g_sent.back().iargs.empty() && g_sent.back().iargs[0] == 1;
        check_int("  the question: command 52 with iargs[0] 1 (1 = yes)", asked ? 1 : 0, 1);
    }
    tick(1001.2);
    deg = state_field("demods", 0, "phase_deg", "demod", &said);
    report(said == "demodulator 1: phase offset set", "applied: the reply line", said, "demodulator 1: phase offset set",
           said == "demodulator 1: phase offset set" ? 0 : 1, 0);
    check_num("  the stored offset: 0.6 rad (deg)", deg, 0.6 * 180.0 / 3.14159265358979323846, 1e-9);
    tick(1001.8);
    check_int("  no question after it applied: commands 52 sent", g_ap_answers, 3);
    // a Restart while it waits drops it: no question follows
    g_ap_answers = 0;
    handle(R"({"type":"lockin","action":"autophase","index":0})");
    handle(R"({"type":"lockin","action":"reset","index":0})");
    tick(1002.0);
    tick(1002.6);
    check_int("Restart while it waits: no question follows (commands 52 sent)", g_ap_answers, 1);
    gw_set_command_hook(nullptr);
    G->engine.reset();
}

// ---- Auto phase for a demodulator that is off: refused, its stored offset kept (framework_plan.md, 58.3, 58.4) -----

// The engine's answer to command 52 for a demodulator of the bank that is off: a refusal, result code 2, "demodulator
// is off" (engine/apps/engine_main.cpp, the case of CMD_LOCKIN_OFF, CMD_LOCKIN_AUTOPHASE and CMD_LOCKIN_RESET). Any
// other command as stand_in.
static int g_off_answers = 0;
static void ap_off_stand_in(uint32_t code, uint32_t target, const std::vector<double>& args,
                            const std::vector<int64_t>& iargs, const char* text, CmdResult* out) {
    if (code != CMD_LOCKIN_AUTOPHASE) {
        stand_in(code, target, args, iargs, text, out);
        return;
    }
    {
        std::lock_guard<std::mutex> g(g_sent_mu);
        g_sent.push_back(Sent{code, target, args, iargs});
    }
    std::memset(out, 0, sizeof(*out));
    out->status = CS_DONE;
    out->result_code = 2;
    ++g_off_answers;
    std::snprintf(out->reply, sizeof(out->reply), "%s", "demodulator is off");
}

static void check_autophase_off() {
    std::printf("Auto phase for a demodulator that is off: the engine's refusal said, its stored offset kept\n");
    G->engine = std::shared_ptr<EngineLink>(new EngineLink(), [](EngineLink*) {});
    gw_set_command_hook(ap_off_stand_in);
    g_refuse = nullptr;
    g_off_answers = 0;
    auto handle = [](const std::string& text) {
        Msg m;
        if (!msg_parse(text.data(), text.size(), &m)) return;
        m.page = 0;
        gw_lock();
        gw_handle("lockin", &m);
        gw_unlock();
        msg_free(&m);
    };
    std::string said;
    handle(R"({"type":"lockin","action":"set","index":2,)"
           R"("settings":{"ref":"oscillator","freq_hz":1000,"phase_deg":25}})");
    handle(R"({"type":"lockin","action":"off","index":2})");
    check_num("demodulator 3 set with 25 degrees, then off: the stored offset (deg)",
              state_field("demods", 2, "phase_deg", "demod", &said), 25.0, 0.0);
    handle(R"({"type":"lockin","action":"autophase","index":2})");
    const double deg = state_field("demods", 2, "phase_deg", "demod", &said);
    const std::string want = "demodulator 3: refused: demodulator is off";
    report(said == want, "Auto phase for it: the panel's line", said, want, said == want ? 0 : 1, 0);
    check_num("  the stored offset stays (deg)", deg, 25.0, 0.0);
    check_int("  commands 52 sent", g_off_answers, 1);
    gw_lock();
    lockin_tick(3000.0);
    lockin_tick(3000.6);
    gw_unlock();
    for (int i = 0; i < 3; ++i) {
        std::this_thread::sleep_for(std::chrono::milliseconds(30));
        gw_lock();
        gw_unlock();
    }
    check_int("  no wait follows the refusal: commands 52 sent", g_off_answers, 1);
    gw_set_command_hook(nullptr);
    G->engine.reset();
}

// ---- a phase offset set live: the page messages phase and fast_phase (command 78) -----------------------------------

static void check_phase() {
    std::printf("a phase offset set live: page messages phase and fast_phase (command 78)\n");
    G->engine = std::shared_ptr<EngineLink>(new EngineLink(), [](EngineLink*) {});
    gw_set_command_hook(ap_stand_in);
    g_refuse = nullptr;
    g_ap_answers = 0;
    auto handle = [](const std::string& text) {
        {
            std::lock_guard<std::mutex> g(g_sent_mu);
            g_sent.clear();
        }
        Msg m;
        if (!msg_parse(text.data(), text.size(), &m)) return;
        m.page = 0;
        gw_lock();
        gw_handle("lockin", &m);
        gw_unlock();
        msg_free(&m);
    };
    auto sent = []() {
        std::lock_guard<std::mutex> g(g_sent_mu);
        return g_sent;
    };
    const double kPiC = 3.14159265358979323846;
    std::string said;
    handle(R"({"type":"lockin","action":"set","index":0,"settings":{"ref":"oscillator","freq_hz":1000,"phase_deg":0}})");
    handle(R"({"type":"lockin","action":"phase","index":0,"phase_deg":30.25})");
    std::vector<Sent> s = sent();
    check_int("phase: commands sent", static_cast<int64_t>(s.size()), 1);
    if (s.size() == 1) {
        check_int("phase: code", s[0].code, CMD_LOCKIN_PHASE);
        check_int("phase: target (demodulator 1)", s[0].target, 0);
        check_int("phase: iargs[0] (0, the bank)", s[0].iargs.empty() ? -1 : s[0].iargs[0], 0);
        check_num("phase: args[0] (rad)", s[0].args.empty() ? NAN : s[0].args[0], 30.25 * kPiC / 180.0, 1e-15);
    }
    check_num("phase: state.lockin.demods[0].phase_deg", state_field("demods", 0, "phase_deg", "demod", &said), 30.25,
              0.0);
    const std::string want = "demodulator 1: phase offset set to 30.250°";
    report(said == want, "phase: the panel's line", said, want, said == want ? 0 : 1, 0);

    handle(R"({"type":"lockin","action":"fast_set","index":1,"settings":{"ref":"oscillator","freq_hz":1000}})");
    handle(R"({"type":"lockin","action":"fast_phase","index":1,"phase_deg":190})");
    s = sent();
    check_int("fast_phase: commands sent", static_cast<int64_t>(s.size()), 1);
    if (s.size() == 1) {
        check_int("fast_phase: target (fast demodulator 2)", s[0].target, 1);
        check_int("fast_phase: iargs[0] (1, a fast one)", s[0].iargs.empty() ? -1 : s[0].iargs[0], 1);
    }
    check_num("fast_phase 190: stored as -170 degrees", state_field("fast", 1, "phase_deg", "fast", &said), -170.0, 0.0);
    const std::string want_fast = "fast demodulator 2: phase offset set to -170.000°";
    report(said == want_fast, "fast_phase: the panel's line", said, want_fast, said == want_fast ? 0 : 1, 0);

    handle(R"({"type":"lockin","action":"phase","index":0})");
    check_int("phase without phase_deg: commands sent", static_cast<int64_t>(sent().size()), 0);
    state_field(nullptr, 0, nullptr, "demod", &said);
    const std::string want_none = "demodulator 1: refused: no phase given; the settings in force stay";
    report(said == want_none, "phase without phase_deg: the panel's line", said, want_none, said == want_none ? 0 : 1, 0);

    // a waiting Auto phase is cancelled by a phase set: no question follows it
    handle(R"({"type":"lockin","action":"autophase","index":0})");
    handle(R"({"type":"lockin","action":"phase","index":0,"phase_deg":-5})");
    gw_lock();
    lockin_tick(2000.0);
    lockin_tick(2000.6);
    gw_unlock();
    for (int i = 0; i < 3; ++i) {
        std::this_thread::sleep_for(std::chrono::milliseconds(30));
        gw_lock();
        gw_unlock();
    }
    check_int("a phase set while Auto phase waits: no question follows (commands 52 sent)", g_ap_answers, 1);
    gw_set_command_hook(nullptr);
    G->engine.reset();
}

// ---- the pass of the main loop: the snapshot and the lock-in stream (gateway.py, _send_lockin) ----------------------------

static int g_snap_calls = 0;
static uint64_t g_snap_number = 0;
static int g_hist_calls = 0;
static uint64_t g_hist_first = 0, g_hist_frames = 0, g_hist_step = 0;
static uint32_t g_hist_channels = 0;
static double g_hist_rate = 0, g_hist_index_rate = 0, g_hist_err = 0;
struct HistCall {
    uint64_t first, step, frames, lockin_first;  // lockin_first: the lock-in index of the first frame, from its values
    double rate, index_rate;
};
static std::vector<HistCall> g_hist_log;

static void snap_hook(const LockinSnapshot* s) {
    ++g_snap_calls;
    g_snap_number = s->number;
}

// The frames carry lock-in index * 16 + channel, so that each value says where it came from. By the lock-in index
// (index_rate 0) `first` is that index; by capture index the values give it, and the frames of a call must follow on
// from the first.
static void hist_hook(uint64_t first, uint64_t step, double rate, double index_rate, const float* data, uint64_t frames,
                      uint32_t channels) {
    ++g_hist_calls;
    g_hist_first = first;
    g_hist_frames = frames;
    g_hist_channels = channels;
    g_hist_rate = rate;
    g_hist_step = step;
    g_hist_index_rate = index_rate;
    const uint64_t lk = index_rate == 0.0 ? first : static_cast<uint64_t>(data[0]) / 16;
    g_hist_log.push_back({first, step, frames, lk, rate, index_rate});
    for (uint64_t i = 0; i < frames; ++i)
        for (uint32_t k = 0; k < channels; ++k)
            g_hist_err = std::fmax(g_hist_err, std::fabs(data[i * channels + k] - static_cast<float>((lk + i) * 16 + k)));
}

static void publish_lockin(void* base, const std::vector<double>& v, uint32_t rows, const std::string& stream, double dx) {
    ResultBuffer* b = results_begin(base, 0);
    b->kind = RES_LOCKIN;
    b->channels = rows;
    b->points = 16;
    b->dx = dx;
    unsigned char* hb = reinterpret_cast<unsigned char*>(b);
    std::memset(hb + 160, 0, 64);
    std::memcpy(hb + 160, stream.data(), stream.size());
    std::memcpy(results_values(b), v.data(), v.size() * sizeof(double));
    results_publish(base, 0, b);
}

// A results mapping with the lock-in's slot and a lock-in stream in shared memory, read by lockin_tick as the main loop
// calls it: a snapshot at most every 0.1 s and only when a newer one is published, the stream named in it opened, its
// first poll starting at the write count (scm_client/reader.py), later polls returning the frames written since.
static void check_tick(yyjson_val* snap_case) {
    const std::string pid = std::to_string(getpid_());
    const std::string rname = "scm-chk-lockin-results-" + pid, sname = "scm-chk-lockin-stream-" + pid;
    ResultSlotRequest req = {RES_LOCKIN, 0, 13, 32, "lockin"};
    const uint64_t rbytes = results_layout_bytes(&req, 1);
    SharedMapping rm, sm;
    char err[160];
    if (!shm_create(&rm, rname.c_str(), rbytes, err, sizeof(err)) || !results_init(rm.base, rbytes, &req, 1, 1)) {
        report(false, "tick: results mapping", err, "created", 1, 0);
        return;
    }
    StreamViews sv;
    const uint64_t sbytes = stream_layout(1024, 16, 64).total_bytes;
    if (!shm_create(&sm, sname.c_str(), sbytes, err, sizeof(err)) ||
        !stream_init(sm.base, sbytes, 1, 100, 16, 1024, 32, 64, &sv)) {
        report(false, "tick: lock-in stream", err, "created", 1, 0);
        shm_close(&rm);
        return;
    }
    for (uint64_t i = 0; i < 1024; ++i)
        for (uint32_t k = 0; k < 16; ++k) sv.ring.data[i * 16 + k] = static_cast<float>(i * 16 + k);
    sv.ring.counts->write_count.store(300);
    yyjson_val* vals = get(snap_case, "values");
    std::vector<double> v(yyjson_arr_size(vals));
    for (size_t k = 0; k < v.size(); ++k) v[k] = num(yyjson_arr_get(vals, k));
    publish_lockin(rm.base, v, 13, sname, 0.01);
    G->results = results_open(rname.c_str());
    check_bool("tick: results mapping opened", G->results != nullptr, true);
    if (G->results == nullptr) return;
    lockin_set_snapshot_hook(snap_hook);
    lockin_set_history_hooks(hist_hook, nullptr);
    lockin_tick(1000.0);
    check_int("tick 1: snapshots passed on", g_snap_calls, 1);
    check_int("tick 1: snapshot number", static_cast<int64_t>(g_snap_number), 1);
    check_int("tick 1: history calls (the first poll only starts the reader)", g_hist_calls, 0);
    const LockinSnapshot* s = lockin_snapshot();
    check_str("tick 1: stream named in the snapshot", s ? s->stream : "", sname);
    check_bool("tick 1: calibration fields added", s && s->has_cal, true);
    sv.ring.counts->write_count.store(350);
    lockin_tick(1000.05);  // before the next snapshot read: the stream only
    check_int("tick 2: snapshots passed on", g_snap_calls, 1);
    check_int("tick 2: history calls", g_hist_calls, 1);
    check_int("tick 2: first lock-in index", static_cast<int64_t>(g_hist_first), 300);
    check_int("tick 2: frames", static_cast<int64_t>(g_hist_frames), 50);
    check_int("tick 2: channels", g_hist_channels, 16);
    check_num("tick 2: rate (Hz)", g_hist_rate, 100.0, 0.0);
    check_num("tick 2: frames' values", g_hist_err, 0.0, 0.0);
    lockin_tick(1000.2);  // no newer snapshot, no new frames
    check_int("tick 3: snapshots passed on (none newer)", g_snap_calls, 1);
    check_int("tick 3: history calls (no new frames)", g_hist_calls, 1);
    publish_lockin(rm.base, v, 13, sname, 0.01);
    for (uint64_t i = 350; i < 1500; ++i)
        for (uint32_t k = 0; k < 16; ++k) sv.ring.data[(i % 1024) * 16 + k] = static_cast<float>(i * 16 + k);
    sv.ring.counts->write_count.store(1500);  // more than the ring holds since the last poll: the oldest are missed
    lockin_tick(1000.4);
    check_int("tick 4: snapshots passed on", g_snap_calls, 2);
    check_int("tick 4: snapshot number", static_cast<int64_t>(g_snap_number), 2);
    check_int("tick 4: history calls", g_hist_calls, 2);
    check_int("tick 4: first lock-in index (the oldest intact)", static_cast<int64_t>(g_hist_first), 1500 + 32 - 1024);
    check_int("tick 4: frames", static_cast<int64_t>(g_hist_frames), 1024 - 32);
    check_num("tick 4: frames' values", g_hist_err, 0.0, 0.0);
    check_num("tick 4: without a capture stream, the time by the lock-in index: step", static_cast<double>(g_hist_step),
              1.0, 0.0);
    check_num("tick 4: ... and indices per second 0, the lock-in index at the output rate", g_hist_index_rate, 0.0, 0.0);
    // By capture index (interfaces.md, Section 16.2): a capture stream at 48 kHz (D = 480 at 100 Sa/s) and the lock-in
    // stream's block records, the first record's device_position the capture index of its first output. Outputs
    // 1500 to 1599 in two records, the second 10 outputs later in the capture than the first's end (a capture gap):
    // two runs, each by capture index.
    StreamMap cap{};
    cap.rate = 48000;
    G->stream = &cap;
    const uint64_t c0 = 1500ull * 480 + 7;  // the capture index of output 1500 (any offset)
    const BlockRecord r1 = {1500, c0, 0, 60, 0}, r2 = {1560, c0 + 70 * 480, 0, 40, 0};
    blocks_append(&sv.blocks, &r1);
    blocks_append(&sv.blocks, &r2);
    for (uint64_t i = 1500; i < 1600; ++i)
        for (uint32_t k = 0; k < 16; ++k) sv.ring.data[(i % 1024) * 16 + k] = static_cast<float>(i * 16 + k);
    sv.ring.counts->write_count.store(1600);
    g_hist_log.clear();
    lockin_tick(1000.45);
    check_int("tick 5: by capture index, history calls (two runs)", static_cast<int64_t>(g_hist_log.size()), 2);
    if (g_hist_log.size() == 2) {
        const HistCall& a = g_hist_log[0];
        const HistCall& b = g_hist_log[1];
        check_int("tick 5: run 1, first capture index", static_cast<int64_t>(a.first), static_cast<int64_t>(c0));
        check_int("tick 5: run 1, step (capture frames per output)", static_cast<int64_t>(a.step), 480);
        check_int("tick 5: run 1, frames", static_cast<int64_t>(a.frames), 60);
        check_int("tick 5: run 1, its first lock-in frame", static_cast<int64_t>(a.lockin_first), 1500);
        check_num("tick 5: run 1, indices per second, the capture rate (Hz)", a.index_rate, 48000.0, 0.0);
        check_num("tick 5: run 1, output rate (Hz)", a.rate, 100.0, 0.0);
        check_int("tick 5: run 2, first capture index (after the gap)", static_cast<int64_t>(b.first),
                  static_cast<int64_t>(c0 + 70 * 480));
        check_int("tick 5: run 2, frames", static_cast<int64_t>(b.frames), 40);
        check_int("tick 5: run 2, its first lock-in frame", static_cast<int64_t>(b.lockin_first), 1560);
    }
    check_num("tick 5: frames' values", g_hist_err, 0.0, 0.0);
    G->stream = nullptr;
    lockin_results_closed();
    results_close(G->results);
    G->results = nullptr;
    lockin_set_snapshot_hook(nullptr);
    lockin_set_history_hooks(nullptr, nullptr);
    shm_close(&sm);
    shm_close(&rm);
}

int main() {
    // the parts' settings without the server and the engine: the store and the lock-in part's defaults
    json_store_init(&G->store);
    G->have_state = false;
    G->stream = nullptr;
    G->results = nullptr;
    G->devices = nullptr;
    G->running = true;
    lockin_init();

    yyjson_doc* dd = load("lockin_delta.json");
    yyjson_doc* ds = load("lockin_snapshot.json");
    yyjson_doc* dc = load("lockin_commands.json");
    yyjson_doc* dm = load("lockin_messages.json");
    if (dd != nullptr) {
        yyjson_val* r = yyjson_doc_get_root(dd);
        check_correlate(get(r, "correlate"));
        check_fractional_delay_polarity();
        check_phase_slope(get(r, "phase_slope"));
        check_records(get(r, "records"), get(r, "loops"), get(r, "wrap"));
    }
    if (ds != nullptr) {
        yyjson_val* r = yyjson_doc_get_root(ds);
        check_snapshots(get(r, "cases"));
        check_calibration(get(r, "calibration"));
        check_tick(yyjson_arr_get(get(r, "cases"), 1));
    }
    if (dc != nullptr) {
        yyjson_val* r = yyjson_doc_get_root(dc);
        check_command_list("demodulator", get(r, "demod"), lockin_demod_command);
        check_command_list("fast demodulator", get(r, "fast"), lockin_fast_command);
        check_command_list("controller", get(r, "ctl"), lockin_ctl_command);
    }
    if (dm != nullptr && dd != nullptr) check_messages(yyjson_doc_get_root(dm), get(yyjson_doc_get_root(dd), "meas"));
    check_retune();
    check_autophase_wait();
    check_autophase_off();
    check_phase();
    std::printf("%d of %d checks failed\n", g_failed, g_checks);
    return g_failed ? 1 : 0;
}
