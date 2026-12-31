// Checks of the FRA part (src/fra_calc.cpp, src/fra.cpp) against the Python code it ports (frontend/scm_client/fra.py
// and frontend/gateway.py), using reference values written by notes/framework/scripts_archive/gateway_port/reference_tools/fra_reference.py into checks/data/fra_calc.json.
//
// Each check prints ok or FAIL, its name, the value, the reference, the error and the tolerance; exits 1 if any failed.
// Does not start the engine.
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <limits>
#include <sstream>
#include <string>
#include <thread>
#include <vector>

#include "defaults.h"
#include "fra.h"
#include "fra_calc.h"
#include "generator.h"
#include "gw.h"
#include "impedance.h"
#include "input_filter.h"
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

static void check_num(const std::string& name, double v, double ref, double tol) {
    bool ok = (std::isnan(v) && std::isnan(ref)) || (std::isfinite(v) && std::isfinite(ref) && std::abs(v - ref) <= tol);
    double err = (std::isnan(v) && std::isnan(ref)) ? 0.0 : std::abs(v - ref);
    char bv[48], br[48];
    std::snprintf(bv, sizeof(bv), "%.9g", v);
    std::snprintf(br, sizeof(br), "%.9g", ref);
    report(ok, name, bv, br, err, tol);
}

static void check_str(const std::string& name, const std::string& v, const std::string& ref) {
    bool ok = v == ref;
    report(ok, name, v, ref, ok ? 0.0 : 1.0, 0.0);
}

static void check_bool(const std::string& name, bool v, bool ref) {
    report(v == ref, name, v ? "true" : "false", ref ? "true" : "false", v == ref ? 0.0 : 1.0, 0.0);
}

static std::vector<unsigned char> b64_decode(const char* s) {
    static const int8_t T[256] = {
        -1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,
        -1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,62,-1,-1,-1,63,52,53,54,55,56,57,58,59,60,61,-1,-1,-1,-1,-1,-1,
        -1, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,-1,-1,-1,-1,-1,
        -1,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50,51,-1,-1,-1,-1,-1,
        -1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,
        -1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,
        -1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,
        -1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1,
    };
    std::vector<unsigned char> out;
    uint32_t acc = 0;
    int bits = 0;
    for (const unsigned char* p = reinterpret_cast<const unsigned char*>(s); *p; ++p) {
        int8_t v = T[*p];
        if (v < 0) continue;
        acc = (acc << 6) | static_cast<uint32_t>(v);
        bits += 6;
        if (bits >= 8) {
            bits -= 8;
            out.push_back(static_cast<unsigned char>((acc >> bits) & 0xFFu));
        }
    }
    return out;
}

static std::vector<double> arr_num(yyjson_val* a) {
    std::vector<double> out;
    if (!a || !yyjson_is_arr(a)) return out;
    yyjson_arr_iter it = yyjson_arr_iter_with(a);
    yyjson_val* e;
    while ((e = yyjson_arr_iter_next(&it)) != nullptr) {
        out.push_back(yyjson_is_num(e) ? yyjson_get_num(e) : kNaN);
    }
    return out;
}

static std::vector<std::vector<double>> arr_2d(yyjson_val* a) {
    std::vector<std::vector<double>> out;
    if (!a || !yyjson_is_arr(a)) return out;
    yyjson_arr_iter it = yyjson_arr_iter_with(a);
    yyjson_val* r;
    while ((r = yyjson_arr_iter_next(&it)) != nullptr) out.push_back(arr_num(r));
    return out;
}

static void check_vec(const std::string& name, const std::vector<double>& v, const std::vector<double>& ref,
                      double tol) {
    if (v.size() != ref.size()) {
        check_num(name + " length", static_cast<double>(v.size()), static_cast<double>(ref.size()), 0.0);
        return;
    }
    double max_err = 0.0;
    bool ok = true;
    for (size_t i = 0; i < v.size(); ++i) {
        if (std::isnan(v[i]) && std::isnan(ref[i])) continue;
        if (!std::isfinite(v[i]) || !std::isfinite(ref[i])) {
            ok = false;
            max_err = std::numeric_limits<double>::infinity();
            break;
        }
        double e = std::abs(v[i] - ref[i]);
        if (e > max_err) max_err = e;
        if (e > tol) ok = false;
    }
    char b[48];
    std::snprintf(b, sizeof(b), "%.3e", max_err);
    report(ok, name, b, "0", max_err, tol);
}

static void check_gate_against(const std::string& label, const FraGateResult& g, yyjson_val* ref) {
    check_bool(label + ": ok", g.ok, true);
    check_num(label + ": start_ms", g.start_ms, yyjson_get_num(yyjson_obj_get(ref, "start_ms")), 1e-12);
    check_num(label + ": end_ms", g.end_ms, yyjson_get_num(yyjson_obj_get(ref, "end_ms")), 1e-12);
    check_num(label + ": taper_ms", g.taper_ms, yyjson_get_num(yyjson_obj_get(ref, "taper_ms")), 1e-12);
    check_num(label + ": gate_resolution_hz", g.gate_resolution_hz,
              yyjson_get_num(yyjson_obj_get(ref, "gate_resolution_hz")), 1e-12);
    yyjson_val* rows = yyjson_obj_get(ref, "rows");
    check_vec(label + ": freq_hz", g.freq_hz, arr_num(yyjson_arr_get(rows, 0)), 1e-9);
    check_vec(label + ": mag_db", g.mag_db, arr_num(yyjson_arr_get(rows, 1)), 1e-9);
    check_vec(label + ": phase_deg", g.phase_deg, arr_num(yyjson_arr_get(rows, 2)), 1e-7);
    check_vec(label + ": unwrapped_phase_deg", g.unwrapped_phase_deg,
              arr_num(yyjson_obj_get(ref, "unwrapped_phase_deg")), 1e-7);
}

// ---- stand-in hooks for service checks ---------------------------------------------------------------------------------

struct SentCmd {
    uint32_t code, target;
    std::vector<double> args;
    std::vector<int64_t> iargs;
};
static std::vector<SentCmd> g_cmds;
static std::vector<std::pair<int, std::string>> g_sent;
static bool g_fake_sweep_running = false;
static double g_fake_status[4] = {0, 0, 0, 0};
static std::string g_fake_reply = "ok";
// code 79's read: the offset (NaN: none kept), the quality, the age (s) and the packed output, input and flags
static double g_fake_align[4] = {NAN, NAN, NAN, 0.0};
static bool g_fake_no_refine = false;  // an engine without code 89 (plan Section 108.10)
static bool g_fake_no_auto = false;    // an engine without code 22 (plan Section 143)

static void cmd_hook(uint32_t code, uint32_t target, const std::vector<double>& args,
                     const std::vector<int64_t>& iargs, const char*, CmdResult* out) {
    g_cmds.push_back({code, target, args, iargs});
    std::memset(out, 0, sizeof(*out));
    out->status = CS_DONE;
    out->result_code = 0;
    if ((code == CMD_FRA_REFINE && g_fake_no_refine) || (code == CMD_FRA_AUTO_LEVEL && g_fake_no_auto)) {
        out->result_code = 5;  // the engine's answer to a code it does not know
        std::snprintf(out->reply, sizeof(out->reply), "unknown command");
    } else if (code == CMD_FRA_START || code == CMD_FRA_SWEEP_START) {
        out->results[0] = 42.0;
        out->results[1] = 20.0;
        std::snprintf(out->reply, sizeof(out->reply), "started");
    } else if (code == CMD_FRA_CANCEL) {
        std::snprintf(out->reply, sizeof(out->reply), "cancelled");
    } else if (code == CMD_FRA_STATUS) {
        for (int i = 0; i < 4; ++i) out->results[i] = g_fake_status[i];
        std::snprintf(out->reply, sizeof(out->reply), "%s", g_fake_reply.c_str());
    } else if (code == CMD_FRA_ALIGN) {
        const int64_t action = iargs.empty() ? -1 : iargs[0];
        if (action == 0) {
            for (int i = 0; i < 4; ++i) out->results[i] = g_fake_align[i];
            std::snprintf(out->reply, sizeof(out->reply), std::isfinite(g_fake_align[0]) ? "delay kept" : "no delay kept");
        } else if (action == 1) {
            out->results[0] = 43.0;
            out->results[1] = 0.0;
            std::snprintf(out->reply, sizeof(out->reply), "Aligning output and input.");
        } else {
            std::snprintf(out->reply, sizeof(out->reply), "delay forgotten");
        }
    } else {
        std::snprintf(out->reply, sizeof(out->reply), "ok");
    }
}

static void send_hook(int target, int, const std::string& text) { g_sent.push_back({target, text}); }

// The status polls among the commands sent.
static size_t status_polls() {
    size_t n = 0;
    for (const SentCmd& c : g_cmds) n += c.code == CMD_FRA_STATUS ? 1 : 0;
    return n;
}

// Let a poll that fra_tick started (a task, which takes the lock) run to its end.
static void let_tasks_run() {
    gw_unlock();
    std::this_thread::sleep_for(std::chrono::milliseconds(300));
    gw_lock();
}
static bool fake_sweep_running() { return g_fake_sweep_running; }

static void handle_json(const std::string& text) {
    Msg m = {};
    if (!msg_parse(text.data(), text.size(), &m)) return;
    m.page = 0;
    gw_handle("fra", &m);
    msg_free(&m);
}

// What happens while a gate's FFT runs with the lock released (fra_impulse_review.md, finding 6): the poller brings
// another impulse of the same run (a later partial average), or the page sends a newer gate that finishes first.
static FraImpulse g_gate_other;
static void replace_while_gating() {
    fra_set_gate_hook_for_check(nullptr);
    gw_lock();
    fra_set_impulse_for_check(&g_gate_other);
    gw_unlock();
}
static void newer_gate_while_gating() {
    fra_set_gate_hook_for_check(nullptr);
    gw_lock();
    handle_json(R"({"type":"fra","action":"gate","run":7,"revision":10,"start_ms":-3.0,"end_ms":15.0,"taper_ms":1.0,"at_peak":false})");
    gw_unlock();
}

static int time_reply_mode(const std::string& req_path, const std::string& out_path) {
    std::ifstream ifs(req_path, std::ios::binary);
    if (!ifs) return 1;
    std::ostringstream ss;
    ss << ifs.rdbuf();
    gw_init(30.0);
    gw_lock();
    fra_set_send_hook(send_hook);
    g_sent.clear();
    handle_json(ss.str());
    gw_unlock();
    if (g_sent.empty()) return 1;
    std::ofstream ofs(out_path, std::ios::binary);
    ofs << g_sent.back().second;
    return ofs ? 0 : 1;
}

int main(int argc, char** argv) {
    if (argc == 4 && std::string(argv[1]) == "--time-reply") return time_reply_mode(argv[2], argv[3]);
    const std::string path = std::string(GATEWAY_SOURCE_DIR) + "/checks/data/fra_calc.json";
    std::ifstream ifs(path, std::ios::binary);
    if (!ifs) {
        std::printf("FAIL cannot open %s\n", path.c_str());
        return 1;
    }
    std::ostringstream ss;
    ss << ifs.rdbuf();
    std::string raw = ss.str();
    yyjson_doc* doc = yyjson_read(raw.data(), raw.size(), 0);
    if (!doc) {
        std::printf("FAIL invalid json in %s\n", path.c_str());
        return 1;
    }
    yyjson_val* root = yyjson_doc_get_root(doc);

    // ---- 1. Numerical checks against Python reference -----------------------------------------------------------------
    yyjson_val* jimp = yyjson_obj_get(root, "impulse");
    auto sb = b64_decode(yyjson_get_str(yyjson_obj_get(jimp, "samples_f32_b64")));
    auto wb = b64_decode(yyjson_get_str(yyjson_obj_get(jimp, "wav_b64")));

    FraImpulse imp = {};
    imp.run = static_cast<uint64_t>(yyjson_get_int(yyjson_obj_get(jimp, "run")));
    imp.level_dbfs = -12.0;
    imp.low_hz = yyjson_get_num(yyjson_obj_get(jimp, "low_hz"));
    imp.high_hz = yyjson_get_num(yyjson_obj_get(jimp, "high_hz"));
    imp.sweep_s = 2.0;
    imp.tail_s = 0.5;
    imp.first_frame = yyjson_get_int(yyjson_obj_get(jimp, "first"));
    imp.peak_frame = yyjson_get_int(yyjson_obj_get(jimp, "peak"));
    imp.sample_rate = static_cast<int32_t>(yyjson_get_int(yyjson_obj_get(jimp, "rate")));
    imp.output = 0;
    imp.response = 0;
    imp.reference = -1;
    imp.excitation = 0;
    imp.samples.resize(sb.size() / sizeof(float));
    std::memcpy(imp.samples.data(), sb.data(), sb.size());
    imp.end_frame = imp.first_frame + static_cast<int64_t>(imp.samples.size());

    // Byte-for-byte WAV equality.
    std::string wav = fra_impulse_wav(imp);
    bool wav_eq = wav.size() == wb.size() && std::memcmp(wav.data(), wb.data(), wb.size()) == 0;
    check_bool("impulse WAV matches Python byte for byte", wav_eq, true);

    // Gate checks.
    FraGateResult gr_ref = fra_impulse_gate(imp, -2.0, 20.0, 1.0, false);
    check_gate_against("gate_ref", gr_ref, yyjson_obj_get(root, "gate_ref"));
    check_gate_against("gate_peak", fra_impulse_gate(imp, -2.0, 20.0, 1.0, true), yyjson_obj_get(root, "gate_peak"));
    check_gate_against("gate_late", fra_impulse_gate(imp, 2.0, 22.0, 0.5, false), yyjson_obj_get(root, "gate_late"));

    // The SNR of a gated response (plan Section 45.6, Eq. 163). The impulse above has no noise impulse: no snr_db.
    check_bool("impulse without a noise impulse: no SNR", gr_ref.snr_db.empty(), true);
    {
        // A unit impulse at frame 0 (|H| = 1 on every bin) and a noise impulse of Gaussian white noise of sigma = 1e-3
        // on the same 4096 frames; a rectangular gate over the whole impulse, 4096 frames. Every bin's noise power has
        // the mean sigma^2 n, so the noise power read back from each point, |H|^2 / 10^(SNR / 10), averages to it.
        FraImpulse w = imp;
        const int64_t first = -96;
        const size_t n = 4096;
        const double sigma = 1e-3;
        w.first_frame = first;
        w.peak_frame = 0;
        w.end_frame = first + static_cast<int64_t>(n);
        w.low_hz = 100.0;
        w.high_hz = 10000.0;
        w.sample_rate = 48000;
        w.samples.assign(n, 0.0f);
        w.samples[static_cast<size_t>(-first)] = 1.0f;
        w.noise.resize(n);
        uint64_t state = 12345;  // a fixed sequence: a linear congruential generator and the Box-Muller transform
        const auto uniform = [&]() {
            state = state * 6364136223846793005ull + 1442695040888963407ull;
            return (static_cast<double>(state >> 11) + 0.5) / 9007199254740992.0;
        };
        for (size_t i = 0; i < n; ++i)
            w.noise[i] = static_cast<float>(sigma * std::sqrt(-2.0 * std::log(uniform())) *
                                            std::cos(6.283185307179586 * uniform()));
        const double scale = w.sample_rate / 1000.0;
        const FraGateResult g = fra_impulse_gate(w, first / scale, w.end_frame / scale, 0.0, false);
        check_bool("unit impulse with a noise impulse: the gate is ok", g.ok, true);
        check_num("unit impulse with a noise impulse: one SNR per point", static_cast<double>(g.snr_db.size()),
                  static_cast<double>(g.freq_hz.size()), 0.0);
        double mean = 0.0;
        size_t count = 0;
        for (size_t k = 0; k < g.snr_db.size(); ++k)
            if (std::isfinite(g.snr_db[k])) {
                mean += std::pow(10.0, (g.mag_db[k] - g.snr_db[k]) / 10.0);
                ++count;
            }
        mean /= std::max<size_t>(count, 1);
        check_num("unit impulse with a noise impulse: noise power read from the SNR over sigma^2 n (ratio)",
                  mean / (sigma * sigma * static_cast<double>(n)), 1.0, 0.05);
        // the gated response JSON carries it, and the gate's gain is unchanged by the noise
        yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
        yyjson_mut_val* o = fra_gate_json(d, w, g, nullptr);
        yyjson_mut_val* s = yyjson_mut_obj_get(o, "snr_db");
        check_num("unit impulse with a noise impulse: fra_gate's snr_db length", s ? yyjson_mut_arr_size(s) : 0.0,
                  static_cast<double>(g.freq_hz.size()), 0.0);
        yyjson_mut_doc_free(d);
        FraImpulse quiet = w;
        quiet.noise.clear();
        const FraGateResult q = fra_impulse_gate(quiet, first / scale, w.end_frame / scale, 0.0, false);
        double worst = 0.0;
        for (size_t k = 0; k < q.mag_db.size() && k < g.mag_db.size(); ++k)
            worst = std::max(worst, std::fabs(q.mag_db[k] - g.mag_db[k]));
        check_num("unit impulse: the gain with and without a noise impulse (dB, largest difference)", worst, 0.0, 0.0);
    }

    // Gate validation errors.
    yyjson_val* errs = yyjson_obj_get(root, "gate_errors");
    yyjson_arr_iter eit = yyjson_arr_iter_with(errs);
    yyjson_val* ee;
    while ((ee = yyjson_arr_iter_next(&eit)) != nullptr) {
        std::string ename = yyjson_get_str(yyjson_obj_get(ee, "name"));
        yyjson_val* ea = yyjson_obj_get(ee, "args");
        double a0 = yyjson_is_num(yyjson_arr_get(ea, 0)) ? yyjson_get_num(yyjson_arr_get(ea, 0)) : kNaN;
        double a1 = yyjson_is_num(yyjson_arr_get(ea, 1)) ? yyjson_get_num(yyjson_arr_get(ea, 1)) : kNaN;
        double a2 = yyjson_is_num(yyjson_arr_get(ea, 2)) ? yyjson_get_num(yyjson_arr_get(ea, 2)) : kNaN;
        bool ap = yyjson_is_true(yyjson_obj_get(ee, "at_peak"));
        FraGateResult bad = fra_impulse_gate(imp, a0, a1, a2, ap);
        check_bool("gate error " + ename + ": !ok", bad.ok, false);
        check_str("gate error " + ename + ": message", bad.error, yyjson_get_str(yyjson_obj_get(ee, "error")));
    }

    // _gate_divide against Butterworth 80 Hz HP.
    {
        FilterCfg cfg = filter_default_cfg();
        cfg.highpass.on = true;
        cfg.highpass.type = "butterworth";
        cfg.highpass.order = 2;
        cfg.highpass.corner_hz = 80.0;
        cfg.lowpass.on = false;
        auto des = std::make_shared<FilterDesign>(filter_design(cfg, static_cast<double>(imp.sample_rate)));
        FilterRatio fr = {des, nullptr, static_cast<double>(imp.sample_rate)};
        FraGateResult gd = gr_ref;
        fra_gate_divide(&gd, fr);
        check_bool("gate_divide: filter_corrected", gd.filter_corrected, true);
        check_gate_against("gate_divide", gd, yyjson_obj_get(yyjson_obj_get(root, "gate_divide"), "result"));
    }

    // fra_impulse_review.md, finding 4: a unity device measured through an 8th-order low-pass at 2 kHz and a 201-tap FIR
    // (a delay of 100 frames), whose whole measured phase is the filter's. The corrected unwrapped row stays flat: the
    // filter's principal phase would put a whole turn wherever it crosses +-180 degrees, some twenty below 10 kHz.
    {
        const double fs = 48000.0, pi = 3.14159265358979323846;
        FilterCfg cfg = filter_default_cfg();
        cfg.highpass.on = false;
        cfg.lowpass.on = true;
        cfg.lowpass.type = "butterworth";
        cfg.lowpass.order = 8;
        cfg.lowpass.corner_hz = 2000.0;
        FilterDesign d = filter_design(cfg, fs);
        d.taps.assign(201, 0.0);  // a Hamming-windowed sinc low-pass at 15 kHz, its sum 1
        double sum = 0.0;
        for (int k = 0; k < 201; ++k) {
            const double x = k - 100.0, wc = 15000.0 / fs;
            d.taps[k] = (x == 0.0 ? 2.0 * wc : std::sin(2.0 * pi * wc * x) / (pi * x)) *
                        (0.54 - 0.46 * std::cos(2.0 * pi * k / 200.0));
            sum += d.taps[k];
        }
        for (double& t : d.taps) t /= sum;
        const auto des = std::make_shared<FilterDesign>(d);
        // the gateway's grid (fra_impulse_gate): 1800 log-spaced bins of a 32768-point FFT, here 20 Hz to 10 kHz
        const double df = fs / 32768.0;
        const int lo = static_cast<int>(std::ceil(20.0 / df)), hi = static_cast<int>(std::floor(10000.0 / df));
        std::vector<double> grid;
        for (int k = 0, last = -1; k < 1800; ++k) {
            const int b = static_cast<int>(std::lround(std::pow(10.0, std::log10(lo) +
                                                                          (std::log10(hi) - std::log10(lo)) * k / 1799.0)));
            if (b != last) grid.push_back(df * b);
            last = b;
        }
        for (const bool on_reference : {false, true}) {
            const FilterRatio fr = on_reference ? FilterRatio{nullptr, des, fs} : FilterRatio{des, nullptr, fs};
            // the measured phase: the ratio's own, followed on a 0.25 Hz grid (independently of the code under test)
            FraGateResult g = {};
            g.ok = true;
            g.freq_hz = grid;
            double acc = 0.0, prev = 0.0;
            for (size_t i = 0; i < grid.size(); ++i) {
                const double from = i ? grid[i - 1] : grid[0];
                const int steps = i ? std::max(1, static_cast<int>(std::ceil((grid[i] - from) / 0.25))) : 1;
                for (int s = 1; s <= steps; ++s) {
                    const double f = i ? from + (grid[i] - from) * s / steps : grid[0];
                    std::complex<double> h;
                    filter_ratio_eval(fr, &f, 1, &h);
                    const double a = std::arg(h);
                    if (i == 0) acc = a;
                    else acc += a - prev - 2.0 * pi * std::rint((a - prev) / (2.0 * pi));
                    prev = a;
                }
                std::complex<double> h;
                filter_ratio_eval(fr, &grid[i], 1, &h);
                g.mag_db.push_back(20.0 * std::log10(std::abs(h)));
                g.phase_deg.push_back(std::arg(h) * 180.0 / pi);
                g.unwrapped_phase_deg.push_back(acc * 180.0 / pi);
            }
            const double span = g.unwrapped_phase_deg.front() - g.unwrapped_phase_deg.back();
            fra_gate_divide(&g, fr);
            double worst = 0.0, worst_wrapped = 0.0;
            for (size_t i = 0; i < grid.size(); ++i) {
                worst = std::max(worst, std::fabs(g.unwrapped_phase_deg[i]));
                worst_wrapped = std::max(worst_wrapped, std::fabs(g.phase_deg[i]));
            }
            const std::string side = on_reference ? "on the reference" : "on the response";
            check_num("finding 4, filter " + side + ": the measured phase spans many turns (degrees, more than 3600)",
                      std::fabs(span) > 3600.0 ? 1.0 : 0.0, 1.0, 0.0);
            check_num("finding 4, filter " + side + ": the corrected unwrapped row stays at 0 (largest |degrees|)", worst,
                      0.0, 1e-6);
            check_num("finding 4, filter " + side + ": and the wrapped row (largest |degrees|)", worst_wrapped, 0.0, 1e-6);
        }
    }

    // _thd_follows.
    {
        yyjson_val* jt = yyjson_obj_get(root, "thd_follows");
        auto meas = arr_2d(yyjson_obj_get(jt, "measured"));
        auto corr = arr_2d(yyjson_obj_get(jt, "corrected_in"));
        auto ref_out = arr_2d(yyjson_obj_get(jt, "out"));
        fra_thd_follows(meas, &corr);
        check_vec("thd_follows: row 6 (THD)", corr[6], ref_out[6], 1e-12);
    }

    // _renormalize.
    {
        yyjson_val* jr = yyjson_obj_get(root, "renormalize");
        auto in = arr_2d(yyjson_obj_get(jr, "in"));
        auto ref_out = arr_2d(yyjson_obj_get(jr, "out"));
        std::complex<double> h1k(yyjson_get_num(yyjson_obj_get(jr, "h1k_re")),
                                 yyjson_get_num(yyjson_obj_get(jr, "h1k_im")));
        fra_renormalize(&in, h1k);
        for (int r : {1, 2, 3, 4}) check_vec("renormalize: row " + std::to_string(r), in[r], ref_out[r], 1e-12);
    }

    // smooth_fractional_octave.
    {
        yyjson_val* js = yyjson_obj_get(root, "smooth");
        auto f = arr_num(yyjson_obj_get(js, "f"));
        auto db = arr_num(yyjson_obj_get(js, "db"));
        check_vec("smooth 1/3 oct", fra_smooth_fractional_octave(f, db, 3.0), arr_num(yyjson_obj_get(js, "s3")), 1e-12);
        check_vec("smooth 1/12 oct", fra_smooth_fractional_octave(f, db, 12.0), arr_num(yyjson_obj_get(js, "s12")), 1e-12);
    }

    // ---- 2. Message handling, polling, HTTP body and hooks ------------------------------------------------------------
    gw_init(30.0);
    gw_lock();
    gw_set_command_hook(cmd_hook);
    fra_set_send_hook(send_hook);
    fra_set_sweep_running_hook(fake_sweep_running);

    // Start refused while a sweep runs.
    g_fake_sweep_running = true;
    g_cmds.clear();
    g_sent.clear();
    handle_json(R"({"type":"fra","action":"start","method":"stepped","low_hz":100,"high_hz":10000,"dbfs":-20,"settle_ms":70,"dwell_ms":240,"normalize":true,"points":20,"output":0,"response":0,"reference":-1})");
    check_num("start refused while sweep runs: cmds sent", static_cast<double>(g_cmds.size()), 0.0, 0.0);
    check_bool("start refused while sweep runs: ok false",
               !g_sent.empty() && g_sent.back().second.find("\"ok\":false") != std::string::npos, true);
    g_fake_sweep_running = false;

    // Stepped start command packing (outputs mask 0b101 -> lowest 0, mask << 32 | 0).
    g_cmds.clear();
    g_sent.clear();
    handle_json(R"({"type":"fra","action":"start","method":"stepped","low_hz":100,"high_hz":10000,"dbfs":-24,"settle_ms":70,"dwell_ms":240,"normalize":true,"points":20,"output":0,"outputs":5,"response":1,"reference":0})");
    check_num("stepped start: 1 cmd", static_cast<double>(g_cmds.size()), 1.0, 0.0);
    check_num("stepped start: CMD_FRA_START", static_cast<double>(g_cmds[0].code), static_cast<double>(CMD_FRA_START), 0.0);
    check_num("stepped start: settle_s", g_cmds[0].args[3], 0.07, 1e-12);
    check_num("stepped start: dwell_s", g_cmds[0].args[4], 0.24, 1e-12);
    check_num("stepped start: normalize", g_cmds[0].args[5], 1.0, 0.0);
    check_num("stepped start: iargs[0] points", static_cast<double>(g_cmds[0].iargs[0]), 20.0, 0.0);
    check_num("stepped start: iargs[1] packed mask", static_cast<double>(g_cmds[0].iargs[1]),
              static_cast<double>((5ull << 32) | 0ull), 0.0);
    check_num("stepped start: shared fra_outputs updated", static_cast<double>(gen_fra_outputs_mask()), 5.0, 0.0);

    // The automatic refinement (plan Section 108.10; interfaces.md, Section 13.7): a stepped start whose "refine" is on
    // sends code 89 right before code 70, with the rule's settings; off, a swept start or none sends no code 89; a
    // setting out of range is refused before anything is sent; an engine without code 89 refuses the start by name.
    {
        const std::string stepped = R"({"type":"fra","action":"start","method":"stepped","low_hz":100,"high_hz":10000,)"
                                    R"("dbfs":-24,"settle_ms":70,"dwell_ms":240,"normalize":true,"points":20,"output":0,)"
                                    R"("response":0,"reference":-1,"refine":)";
        g_cmds.clear();
        g_sent.clear();
        handle_json(stepped + R"({"on":true}})");
        check_num("refining start: 2 commands", static_cast<double>(g_cmds.size()), 2.0, 0.0);
        if (g_cmds.size() == 2) {
            check_num("refining start: code 89 first", static_cast<double>(g_cmds[0].code),
                      static_cast<double>(CMD_FRA_REFINE), 0.0);
            check_vec("refining start: args T, R, k, P (the decided defaults)", g_cmds[0].args, {2.0, 200.0, 3.0, 30.0},
                      0.0);
            check_num("refining start: iargs[0] on (bit 0)", static_cast<double>(g_cmds[0].iargs[0]), 1.0, 0.0);
            check_num("refining start: iargs[1] the cap", static_cast<double>(g_cmds[0].iargs[1]), 200.0, 0.0);
            check_num("refining start: then code 70", static_cast<double>(g_cmds[1].code),
                      static_cast<double>(CMD_FRA_START), 0.0);
        }
        g_cmds.clear();
        handle_json(stepped + R"({"on":true,"threshold_db":3,"finest":10,"k":2,"cap":7,"phase":true,"phase_deg":45,)"
                              R"("trend":true}})");
        if (g_cmds.size() == 2) {
            check_vec("refining start, every setting: args", g_cmds[0].args, {3.0, 10.0, 2.0, 45.0}, 0.0);
            check_num("refining start, every setting: iargs[0] on, phase and trend (1 + 2 + 4)",
                      static_cast<double>(g_cmds[0].iargs[0]), 7.0, 0.0);
            check_num("refining start, every setting: iargs[1] the cap", static_cast<double>(g_cmds[0].iargs[1]), 7.0,
                      0.0);
        } else {
            check_num("refining start, every setting: 2 commands", static_cast<double>(g_cmds.size()), 2.0, 0.0);
        }
        g_cmds.clear();
        handle_json(stepped + R"({"on":false,"cap":7}})");
        check_num("refinement off: code 70 alone", static_cast<double>(g_cmds.size()), 1.0, 0.0);
        g_cmds.clear();
        handle_json(R"({"type":"fra","action":"start","method":"impulse","low_hz":20,"high_hz":20000,"dbfs":-18,)"
                    R"("sweep_s":2.0,"tail_s":1.0,"trigger_level":0.1,"excitation":0,"order":15,"repeats":3,"output":1,)"
                    R"("outputs":2,"response":0,"reference":-1,"refine":{"on":true}})");
        check_num("refinement on a swept start: code 73 alone", static_cast<double>(g_cmds.size()), 1.0, 0.0);
        g_cmds.clear();
        g_sent.clear();
        handle_json(stepped + R"({"on":true,"threshold_db":0}})");
        check_num("refinement out of range: nothing sent", static_cast<double>(g_cmds.size()), 0.0, 0.0);
        check_bool("refinement out of range: refused by name",
                   !g_sent.empty() && g_sent.back().second.find("Invalid refinement settings.") != std::string::npos,
                   true);
        g_fake_no_refine = true;
        g_cmds.clear();
        g_sent.clear();
        handle_json(stepped + R"({"on":true}})");
        g_fake_no_refine = false;
        check_num("an engine without code 89: no start sent (code 89 alone)", static_cast<double>(g_cmds.size()), 1.0,
                  0.0);
        check_bool("an engine without code 89: refused by name",
                   !g_sent.empty() && g_sent.back().second.find("This engine has no refinement.") != std::string::npos,
                   true);
    }

    // The automatic level (plan Section 143.7; interfaces.md, Section 13.11): a stepped start whose "auto_level" is on
    // sends code 22 right before code 70, with the settings in args and on, hold and tries in iargs, and starts at the
    // start level instead of the form's; off, a swept start or none sends no code 22; with the refinement on, code 22,
    // then 89, then 70; settings out of range while on are refused before anything is sent, while off they refuse
    // nothing; an engine without code 22 refuses the start by name.
    {
        const std::string stepped = R"({"type":"fra","action":"start","method":"stepped","low_hz":100,"high_hz":10000,)"
                                    R"("dbfs":-24,"settle_ms":70,"dwell_ms":240,"normalize":true,"points":20,"output":0,)"
                                    R"("response":0,"reference":1,"auto_level":)";
        auto code_of = [](size_t i) { return i < g_cmds.size() ? static_cast<double>(g_cmds[i].code) : -1.0; };
        auto iargs_of = [](size_t i) {
            std::vector<double> v;
            if (i < g_cmds.size())
                for (int64_t x : g_cmds[i].iargs) v.push_back(static_cast<double>(x));
            return v;
        };
        g_cmds.clear();
        g_sent.clear();
        handle_json(stepped + R"({"on":true}})");
        check_num("auto level start: 2 commands", static_cast<double>(g_cmds.size()), 2.0, 0.0);
        check_num("auto level start: code 22 first", code_of(0), static_cast<double>(CMD_FRA_AUTO_LEVEL), 0.0);
        if (g_cmds.size() == 2) {
            check_vec("auto level start: args target, band, ceiling, other ceiling, start (the user's defaults)",
                      g_cmds[0].args, {-1.0, 2.0, -0.5, -0.5, -15.5}, 0.0);
            check_vec("auto level start: iargs on, hold (0 response), tries, 0", iargs_of(0), {1.0, 0.0, 4.0, 0.0}, 0.0);
            check_num("auto level start: then code 70", code_of(1), static_cast<double>(CMD_FRA_START), 0.0);
            check_num("auto level start: code 70's level is the start level (dBFS)", g_cmds[1].args[2], -15.5, 0.0);
        }
        g_cmds.clear();
        handle_json(stepped + R"({"on":true,"hold":"difference","target_dbfs":-3,"band_db":1,"ceiling_dbfs":-1,)"
                              R"("other_ceiling_dbfs":-2,"start_dbfs":-20,"tries":6}})");
        check_num("auto level, every setting: 2 commands", static_cast<double>(g_cmds.size()), 2.0, 0.0);
        if (g_cmds.size() == 2) {
            check_vec("auto level, every setting: args", g_cmds[0].args, {-3.0, 1.0, -1.0, -2.0, -20.0}, 0.0);
            check_vec("auto level, every setting: iargs on, hold (2 difference), tries", iargs_of(0),
                      {1.0, 2.0, 6.0, 0.0}, 0.0);
            check_num("auto level, every setting: code 70's level (dBFS)", g_cmds[1].args[2], -20.0, 0.0);
        }
        g_cmds.clear();
        handle_json(stepped + R"({"on":true,"hold":"reference","tries":0}})");
        check_vec("auto level, the reference held and no count of tries: iargs", iargs_of(0), {1.0, 1.0, 0.0, 0.0},
                  0.0);
        g_cmds.clear();
        handle_json(stepped + R"({"on":false,"target_dbfs":-3}})");
        check_num("auto level off: code 70 alone", static_cast<double>(g_cmds.size()), 1.0, 0.0);
        check_num("auto level off: code 70's level is the form's (dBFS)", g_cmds.empty() ? kNaN : g_cmds[0].args[2],
                  -24.0, 0.0);
        g_cmds.clear();
        g_sent.clear();
        handle_json(stepped + R"({"on":false,"start_dbfs":0,"band_db":0}})");
        check_num("auto level off, settings out of range: code 70 alone", static_cast<double>(g_cmds.size()), 1.0, 0.0);
        g_cmds.clear();
        handle_json(stepped + R"({"on":true},"refine":{"on":true}})");
        check_vec("auto level with the refinement: codes 22, 89, 70",
                  {code_of(0), code_of(1), code_of(2), static_cast<double>(g_cmds.size())},
                  {static_cast<double>(CMD_FRA_AUTO_LEVEL), static_cast<double>(CMD_FRA_REFINE),
                   static_cast<double>(CMD_FRA_START), 3.0},
                  0.0);
        g_cmds.clear();
        handle_json(R"({"type":"fra","action":"start","method":"impulse","low_hz":20,"high_hz":20000,"dbfs":-18,)"
                    R"("sweep_s":2.0,"tail_s":1.0,"trigger_level":0.1,"excitation":0,"order":15,"repeats":3,"output":1,)"
                    R"("outputs":2,"response":0,"reference":-1,"auto_level":{"on":true}})");
        check_num("auto level on a swept start: code 73 alone", static_cast<double>(g_cmds.size()), 1.0, 0.0);
        check_num("auto level on a swept start: the form's level (dBFS)", g_cmds.empty() ? kNaN : g_cmds[0].args[2],
                  -18.0, 0.0);
        const char* refused[] = {R"({"on":true,"band_db":0}})", R"({"on":true,"start_dbfs":-0.2}})",
                                 R"({"on":true,"hold":"sideways"}})", R"({"on":true,"tries":2.5}})",
                                 R"({"on":true,"target_dbfs":"loud"}})", R"(7})"};
        for (const char* r : refused) {
            g_cmds.clear();
            g_sent.clear();
            handle_json(stepped + r);
            const std::string nm = std::string("auto level refused (") + std::string(r).substr(0, std::strlen(r) - 1) + ")";
            check_num(nm + ": nothing sent", static_cast<double>(g_cmds.size()), 0.0, 0.0);
            check_bool(nm + ": refused by name",
                       !g_sent.empty() &&
                           g_sent.back().second.find("Invalid auto level settings.") != std::string::npos,
                       true);
        }
        g_fake_no_auto = true;
        g_cmds.clear();
        g_sent.clear();
        handle_json(stepped + R"({"on":true}})");
        g_fake_no_auto = false;
        check_num("an engine without code 22: no start sent (code 22 alone)", static_cast<double>(g_cmds.size()), 1.0,
                  0.0);
        check_bool("an engine without code 22: refused by name",
                   !g_sent.empty() && g_sent.back().second.find("This engine has no auto level.") != std::string::npos,
                   true);
    }

    // Swept start command packing (outputs mask 0b10 -> lowest 1).
    g_cmds.clear();
    g_sent.clear();
    handle_json(R"({"type":"fra","action":"start","method":"impulse","low_hz":20,"high_hz":20000,"dbfs":-18,"sweep_s":2.0,"tail_s":1.0,"trigger_level":0.1,"excitation":4,"order":15,"repeats":3,"output":1,"outputs":2,"response":0,"reference":-1})");
    check_num("swept start: CMD_FRA_SWEEP_START", static_cast<double>(g_cmds[0].code),
              static_cast<double>(CMD_FRA_SWEEP_START), 0.0);
    check_num("swept start: iargs[0] repeats", static_cast<double>(g_cmds[0].iargs[0]), 3.0, 0.0);
    check_num("swept start: iargs[1] packed mask", static_cast<double>(g_cmds[0].iargs[1]),
              static_cast<double>((2ull << 32) | 1ull), 0.0);
    check_num("swept start: args[6] excitation", g_cmds[0].args[6], 4.0, 0.0);

    // The level as the rms: bit 16 of iargs[0] beside the periods averaged; "peak" leaves it clear; any other value of
    // `level`, or more periods than 16 bits hold, is refused without a command.
    for (const auto& lv : {std::pair<const char*, double>{"\"rms\"", 65536.0 + 12.0}, {"\"peak\"", 12.0}}) {
        g_cmds.clear();
        g_sent.clear();
        handle_json(std::string(R"({"type":"fra","action":"start","method":"impulse","low_hz":20,"high_hz":20000,"dbfs":-18,"sweep_s":2.0,"tail_s":1.0,"trigger_level":0.1,"excitation":2,"order":15,"repeats":12,"level":)") +
                    lv.first + R"(,"output":0,"outputs":1,"response":0,"reference":-1})");
        check_num(std::string("swept start, level ") + lv.first + ": iargs[0] periods + 65536 x rms",
                  g_cmds.empty() ? -1.0 : static_cast<double>(g_cmds[0].iargs[0]), lv.second, 0.0);
    }
    for (const char* bad : {R"("level":"loud","repeats":12)", R"("level":"rms","repeats":65536)"}) {
        g_cmds.clear();
        g_sent.clear();
        handle_json(std::string(R"({"type":"fra","action":"start","method":"impulse","low_hz":20,"high_hz":20000,"dbfs":-18,"sweep_s":2.0,"tail_s":1.0,"trigger_level":0.1,"excitation":2,"order":15,"output":0,"outputs":1,"response":0,"reference":-1,)") +
                    bad + "}");
        check_num(std::string("swept start refused, no command: ") + bad, static_cast<double>(g_cmds.size()), 0.0, 0.0);
    }

    // The excitation's margins beyond the analysis band (fra_impulse_review.md, finding 1, option B): iargs[0] bits 17
    // to 26 below, 27 to 36 above, in hundredths of an octave; a margin outside 0 to 10.23 octaves goes as 10.23, which
    // the engine refuses by name.
    {
        const std::string head = R"({"type":"fra","action":"start","method":"impulse","low_hz":100,"high_hz":10000,"dbfs":-18,"sweep_s":2.0,"tail_s":1.0,"trigger_level":0.1,"excitation":0,"order":15,"repeats":3,"output":0,"outputs":1,"response":0,"reference":-1,)";
        g_cmds.clear();
        g_sent.clear();
        handle_json(head + R"("excite_below_oct":1,"excite_above_oct":0.5})");
        check_num("swept start, margins of 1 and 0.5 octaves: iargs[0] = 3 + 100 x 2^17 + 50 x 2^27",
                  g_cmds.empty() ? -1.0 : static_cast<double>(g_cmds[0].iargs[0]),
                  3.0 + 100.0 * 131072.0 + 50.0 * 134217728.0, 0.0);
        g_cmds.clear();
        g_sent.clear();
        handle_json(head + R"("excite_below_oct":-1,"excite_above_oct":12})");
        const int64_t a = g_cmds.empty() ? 0 : g_cmds[0].iargs[0];
        check_num("swept start, margins of -1 and 12 octaves: both sent as 1023 hundredths (below + 1024 x above)",
                  g_cmds.empty() ? -1.0 : static_cast<double>(((a >> 17) & 0x3FF) + 1024 * ((a >> 27) & 0x3FF)),
                  1023.0 + 1024.0 * 1023.0, 0.0);
    }

    // Cancel sends CMD_FRA_CANCEL.
    g_cmds.clear();
    g_sent.clear();
    handle_json(R"({"type":"fra","action":"cancel"})");
    check_num("cancel: CMD_FRA_CANCEL", static_cast<double>(g_cmds[0].code), static_cast<double>(CMD_FRA_CANCEL), 0.0);

    // Poll FRA with synthetic stepped result and impulse result.
    Result syn_fra = {};
    syn_fra.number = 1;
    syn_fra.h.channels = kFraRows;
    syn_fra.h.points = 3;
    syn_fra.h.sample_rate = 48000.0;
    syn_fra.h.flags = 0;
    FraResultInfo finfo = {7, -20.0, 0.07, 0.24, 12.5, 0, 0, -1, 1};
    std::memcpy(syn_fra.raw_header + 152, &finfo, sizeof(finfo));
    std::vector<float> fvals(kFraRows * 3, std::numeric_limits<float>::quiet_NaN());
    fvals[0] = 100.f; fvals[1] = 1000.f; fvals[2] = 10000.f;
    fvals[3] = -1.f;  fvals[4] = 0.f;    fvals[5] = -3.f;
    fvals[6] = 5.f;   fvals[7] = 0.f;    fvals[8] = -45.f;
    syn_fra.values.resize(fvals.size() * sizeof(float));
    std::memcpy(syn_fra.values.data(), fvals.data(), syn_fra.values.size());

    Result syn_imp = {};
    syn_imp.number = 1;
    syn_imp.h.channels = 1;
    syn_imp.h.points = static_cast<uint32_t>(imp.samples.size());
    syn_imp.h.sample_rate = 48000.0;
    syn_imp.h.flags = 0;
    ImpulseResultInfo iinfo = {7, -12.0, 20.0, 20000.0, 2.0, 0.5, imp.first_frame, imp.peak_frame, 0, 0, -1, 3,
                               -0.5, 6, 1, 20.0f, 20000.0f};
    std::memcpy(syn_imp.raw_header + 152, &iinfo, sizeof(iinfo));
    syn_imp.values.resize(imp.samples.size() * sizeof(float));
    std::memcpy(syn_imp.values.data(), imp.samples.data(), syn_imp.values.size());

    // a number field of the last fra_result (NaN where it is missing)
    const auto result_num = [](const char* key) {
        yyjson_doc* doc = yyjson_read(fra_result_json().data(), fra_result_json().size(), 0);
        yyjson_val* v = doc ? yyjson_obj_get(yyjson_doc_get_root(doc), key) : nullptr;
        const double x = v && yyjson_is_num(v) ? yyjson_get_num(v) : std::numeric_limits<double>::quiet_NaN();
        if (doc) yyjson_doc_free(doc);
        return x;
    };
    g_fake_status[0] = 7.0; g_fake_status[1] = 3.0; g_fake_status[2] = 3.0; g_fake_status[3] = 3.0;
    g_fake_reply = "Measurement complete.";
    g_sent.clear();
    fra_set_test_results(&syn_fra, &syn_imp);
    fra_poll_once_for_check();
    check_str("poll: fra_phase updated to complete", fra_phase(), "complete");
    check_bool("poll: fra_result populated", !fra_result_json().empty(), true);
    check_bool("poll: fra_impulse populated", fra_impulse() != nullptr && fra_impulse()->run == 7, true);
    if (fra_impulse() != nullptr) {
        check_num("poll: fra_impulse rms_dbfs", fra_impulse()->rms_dbfs, -0.5, 0.0);
        check_num("poll: fra_impulse periods", static_cast<double>(fra_impulse()->periods), 6.0, 0.0);
        check_bool("poll: fra_impulse level asked as the rms", fra_impulse()->level_rms, true);
        const std::string j = [] {
            yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
            std::string t = json_text(d, fra_impulse_json(d, *fra_impulse()));
            yyjson_mut_doc_free(d);
            return t;
        }();
        check_bool("poll: fra_impulse JSON has rms_dbfs, periods and level",
                   j.find("\"rms_dbfs\":-0.5") != std::string::npos && j.find("\"periods\":6") != std::string::npos &&
                       j.find("\"level\":\"rms\"") != std::string::npos, true);
    }
    // and, the phase having changed, the delay alignment the engine keeps (none here; interfaces.md, Section 13.5);
    // fra_sti follows fra_room (Section 13.6)
    check_num("poll: sent 7 messages (result, impulse, room, sti, status, the alignment to the FRA and the sweep view)",
              static_cast<double>(g_sent.size()), 7.0, 0.0);
    check_bool("poll: the alignment to the sweep view as well (target 3; plan Section 89.7)",
               g_sent.size() >= 2 && g_sent.back().first == 3 && g_sent[g_sent.size() - 2].first == 1 &&
                   g_sent.back().second == g_sent[g_sent.size() - 2].second, true);
    check_bool("poll: the alignment sent says none is kept",
               !g_sent.empty() && g_sent.back().second == "{\"type\":\"fra_align\",\"have\":false}", true);
    check_bool("poll: a stepped run's status has no kind (it is not an alignment)",
               g_sent.size() >= 3 && g_sent[g_sent.size() - 3].second.find("\"type\":\"fra_status\"") != std::string::npos &&
                   g_sent[g_sent.size() - 3].second.find("\"kind\"") == std::string::npos, true);
    check_bool("poll: a complete result has no partial field (Section 13.2)",
               fra_result_json().find("\"partial\"") == std::string::npos, true);
    // each step's own dwell (plan Section 90): dwell_ms the shortest, dwell_max_ms the longest; finfo leaves
    // dwell_max_s 0, and the gateway then gives the one dwell twice
    check_num("poll: dwell_ms, the shortest step's dwell (ms)", result_num("dwell_ms"), 240.0, 1e-9);
    check_num("poll: dwell_max_ms where the info's dwell_max_s is 0, equal to dwell_ms (ms; plan Section 90)",
              result_num("dwell_max_ms"), 240.0, 1e-9);

    // Results so far (interfaces.md, Section 13.2): RESF_PARTIAL on the stepped result and on the impulse.
    {
        Result& part_fra = syn_fra;  // (a Result is not copied; the synthetic ones are not used after this)
        Result& part_imp = syn_imp;
        part_fra.number = 2;
        part_fra.h.flags = RESF_PARTIAL;
        part_imp.number = 2;
        part_imp.h.flags = RESF_PARTIAL;
        g_fake_status[1] = 2.0;  // measuring
        g_fake_reply = "";
        fra_set_test_results(&part_fra, &part_imp);
        fra_poll_once_for_check();
        check_bool("partial: the stepped result says \"partial\": true",
                   fra_result_json().find("\"partial\":true") != std::string::npos, true);
        check_bool("partial: the gateway's impulse is partial", fra_impulse() != nullptr && fra_impulse()->partial, true);
        if (fra_impulse() != nullptr) {
            yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
            const std::string j = json_text(d, fra_impulse_json(d, *fra_impulse()));
            yyjson_mut_doc_free(d);
            check_bool("partial: the impulse message says \"partial\": true",
                       j.find("\"partial\":true") != std::string::npos, true);
        }
        g_fake_status[1] = 3.0;
        g_fake_reply = "Measurement complete.";
    }

    // The stepped table in windows (interfaces.md, Section 13.2; plan Section 57): each window's columns are appended
    // to the run's table, a window beyond the columns held is left out and asked for with the next status command
    // (iargs[0] = 1 + the first column lacking), and H1's gain is divided by the magnitude of the 1 kHz value of the
    // result's info, its phase not (plan Section 115).
    {
        const auto fill = [](Result& r, uint64_t number, uint32_t first, uint32_t width, uint32_t columns,
                             uint32_t flags, uint32_t normalized, double norm_db, double norm_deg) {
            r.number = number;
            r.h.channels = kFraRows;
            r.h.points = width;
            r.h.sample_rate = 48000.0;
            r.h.flags = flags;
            FraResultInfo wi = {9, -20.0, 0.07, 0.24, 12.5, 0, 0, -1, normalized, first, columns, norm_db, norm_deg,
                                1.6};  // the steps dwell 0.24 to 1.6 s (plan Section 90)
            std::memcpy(r.raw_header + 152, &wi, sizeof(wi));
            std::vector<float> v(kFraRows * width, std::numeric_limits<float>::quiet_NaN());
            for (uint32_t c = 0; c < width; ++c) {
                v[0 * width + c] = 100.0f + static_cast<float>(first + c);  // f
                v[1 * width + c] = static_cast<float>(first + c);           // H1 dB, un-normalized
                v[2 * width + c] = 170.0f;                                  // H1 deg
            }
            r.values.resize(v.size() * sizeof(float));
            std::memcpy(r.values.data(), v.data(), r.values.size());
        };
        // the rows of the last fra_result: row r's values (NaN for null)
        const auto row = [](int r) {
            std::vector<double> out;
            yyjson_doc* doc = yyjson_read(fra_result_json().data(), fra_result_json().size(), 0);
            yyjson_val* rows = doc ? yyjson_obj_get(yyjson_doc_get_root(doc), "rows") : nullptr;
            yyjson_val* jr = rows ? yyjson_arr_get(rows, static_cast<size_t>(r)) : nullptr;
            for (size_t i = 0; jr && i < yyjson_arr_size(jr); ++i) {
                yyjson_val* x = yyjson_arr_get(jr, i);
                out.push_back(yyjson_is_num(x) ? yyjson_get_num(x) : std::numeric_limits<double>::quiet_NaN());
            }
            if (doc) yyjson_doc_free(doc);
            return out;
        };
        // iargs[0] of the last status command sent
        const auto asked = [] {
            for (auto it = g_cmds.rbegin(); it != g_cmds.rend(); ++it)
                if (it->code == CMD_FRA_STATUS) return it->iargs.empty() ? -1.0 : static_cast<double>(it->iargs[0]);
            return -2.0;
        };
        g_fake_status[0] = 9.0; g_fake_status[1] = 2.0; g_fake_status[2] = 3.0; g_fake_status[3] = 7.0;
        g_fake_reply = "";
        Result w1 = {}, w2 = {}, w3 = {};
        fill(w1, 10, 0, 3, 3, RESF_PARTIAL, 0, 0.0, 0.0);
        fra_set_test_results(&w1, nullptr);
        fra_poll_once_for_check();
        check_num("windows: the first window's 3 columns held", static_cast<double>(row(0).size()), 3.0, 0.0);
        fill(w2, 11, 5, 2, 7, RESF_PARTIAL, 0, 0.0, 0.0);  // columns 5 and 6: columns 3 and 4 are missing
        fra_set_test_results(&w2, nullptr);
        fra_poll_once_for_check();
        check_num("windows: a window beyond the columns held is left out", static_cast<double>(row(0).size()), 3.0, 0.0);
        check_bool("windows: the table so far is partial", fra_result_json().find("\"partial\":true") != std::string::npos,
                   true);
        fra_set_test_results(nullptr, nullptr);
        g_cmds.clear();
        fra_poll_once_for_check();
        check_num("windows: the next status command asks from column 3 (iargs[0] = 4)", asked(), 4.0, 0.0);
        fill(w3, 12, 3, 4, 7, 0, 1, 2.0, -20.0);  // columns 3 to 6, the complete result, normalized
        g_fake_status[1] = 3.0;
        g_fake_reply = "Measurement complete.";
        fra_set_test_results(&w3, nullptr);
        fra_poll_once_for_check();
        const std::vector<double> f = row(0), h1 = row(1), ph = row(2);
        check_num("windows: all 7 columns held", static_cast<double>(f.size()), 7.0, 0.0);
        check_num("windows: column 6's frequency (Hz)", f.size() == 7 ? f[6] : -1.0, 106.0, 0.0);
        check_num("windows: column 4's H1 divided by the 1 kHz value (dB, 4 - 2)", h1.size() == 7 ? h1[4] : -1.0, 2.0,
                  1e-6);
        check_num("windows: column 0's phase as measured, the 1 kHz value's -20 deg not divided out (deg; Section 115)",
                  ph.size() == 7 ? ph[0] : -1.0, 170.0, 1e-6);
        check_bool("windows: the complete table is not partial",
                   fra_result_json().find("\"partial\"") == std::string::npos, true);
        check_num("windows: dwell_ms, the shortest step's dwell (ms)", result_num("dwell_ms"), 240.0, 1e-9);
        check_num("windows: dwell_max_ms, the info's dwell_max_s, the longest step's dwell (ms; plan Section 90)",
                  result_num("dwell_max_ms"), 1600.0, 1e-9);
        // the value H1 was divided by, sent with the normalized result for the page's 1k Norm switch (plan Section 88):
        // with no filter and no calibration, the 1 kHz value of the result's info
        const auto field = [](const char* name) {
            yyjson_doc* doc = yyjson_read(fra_result_json().data(), fra_result_json().size(), 0);
            yyjson_val* v = doc ? yyjson_obj_get(yyjson_doc_get_root(doc), name) : nullptr;
            const double out = yyjson_is_num(v) ? yyjson_get_num(v) : std::numeric_limits<double>::quiet_NaN();
            if (doc) yyjson_doc_free(doc);
            return out;
        };
        check_num("windows: the normalized result's norm_db, the 1 kHz value (dB)", field("norm_db"), 2.0, 1e-9);
        check_num("windows: the normalized result's norm_deg, 0: the phase is not divided (deg; Section 115)",
                  field("norm_deg"), 0.0, 1e-9);
        check_num("windows: H1 plus norm_db is H1 as measured (column 4, dB)", h1.size() == 7 ? h1[4] + field("norm_db") : -1.0,
                  4.0, 1e-6);
        // With the calibration's correction, which renormalizes a normalized result at 1 kHz by the magnitude of the
        // equaliser's response there: H1 plus norm_db and norm_deg is the corrected H1 as measured at every point. A stand-in equaliser
        // adds 0.5 dB and 3 degrees per hertz above 100 Hz.
        {
            static const auto eq_db = [](double f) { return 0.5 * (f - 100.0); };
            static const auto eq_deg = [](double f) { return 3.0 * (f - 100.0); };
            static const FraCalibrationHooks hooks = {
                [](std::vector<std::vector<double>>* rows, int, int, bool filtered) {
                    if (filtered) return false;
                    for (size_t c = 0; c < (*rows)[0].size(); ++c) {
                        const double f = (*rows)[0][c];
                        if (std::isfinite((*rows)[1][c])) (*rows)[1][c] += eq_db(f);
                        if (std::isfinite((*rows)[2][c])) {
                            const double p = (*rows)[2][c] + eq_deg(f);
                            (*rows)[2][c] = p - 360.0 * std::floor((p + 180.0) / 360.0);
                        }
                    }
                    return true;
                },
                [](int, double f) { return std::polar(std::pow(10.0, eq_db(f) / 20.0), eq_deg(f) * 3.14159265358979323846 / 180.0); },
                nullptr};
            fra_set_calibration_hooks(&hooks);
            Result w4 = {};
            fill(w4, 13, 0, 7, 7, 0, 1, 2.0, -20.0);  // the same run's complete result again, normalized
            fra_set_test_results(&w4, nullptr);
            fra_poll_once_for_check();
            fra_set_calibration_hooks(nullptr);
            const std::vector<double> h1c = row(1), phc = row(2);
            for (const int c : {0, 6}) {
                const double fc = 100.0 + c;
                const double want_deg_raw = 170.0 + eq_deg(fc);
                const double want_deg = want_deg_raw - 360.0 * std::floor((want_deg_raw + 180.0) / 360.0);
                const double got_deg_raw = (phc.size() == 7 ? phc[c] : NAN) + field("norm_deg");
                const double got_deg = got_deg_raw - 360.0 * std::floor((got_deg_raw + 180.0) / 360.0);
                check_num("calibration: H1 plus norm_db at column " + std::to_string(c) + " is the corrected H1 (dB)",
                          (h1c.size() == 7 ? h1c[c] : NAN) + field("norm_db"), c + eq_db(fc), 1e-6);
                check_num("calibration: H1's phase plus norm_deg at column " + std::to_string(c) +
                          " is the corrected phase (deg)", got_deg, want_deg, 1e-6);
            }
            fra_set_test_results(nullptr, nullptr);
        }
        fra_set_test_results(nullptr, nullptr);
        g_cmds.clear();
        fra_poll_once_for_check();
        check_num("windows: nothing asked for once all columns are held (iargs[0] = 0)", asked(), 0.0, 0.0);
    }

    // A refined run's table (plan Section 108.10): the engine appends the points the refinement added after the grid's;
    // the result's rows are in frequency order, each column's values with it.
    {
        Result r = {};
        const float f[5] = {100.0f, 200.0f, 400.0f, 300.0f, 150.0f};  // the grid's three, then two added
        r.number = 30;
        r.h.channels = kFraRows;
        r.h.points = 5;
        r.h.sample_rate = 48000.0;
        r.h.flags = 0;
        FraResultInfo wi = {21, -20.0, 0.07, 0.24, 12.5, 0, 0, -1, 0, 0, 5, 0.0, 0.0, 0.24};
        std::memcpy(r.raw_header + 152, &wi, sizeof(wi));
        std::vector<float> v(kFraRows * 5, std::numeric_limits<float>::quiet_NaN());
        for (uint32_t c = 0; c < 5; ++c) {
            v[0 * 5 + c] = f[c];
            v[1 * 5 + c] = f[c] / 100.0f;  // H1 dB: the frequency over 100, to follow each column
            v[2 * 5 + c] = 10.0f;
        }
        r.values.resize(v.size() * sizeof(float));
        std::memcpy(r.values.data(), v.data(), r.values.size());
        g_fake_status[0] = 21.0; g_fake_status[1] = 3.0; g_fake_status[2] = 5.0; g_fake_status[3] = 5.0;
        g_fake_reply = "Measurement complete.";
        fra_set_test_results(&r, nullptr);
        fra_poll_once_for_check();
        fra_set_test_results(nullptr, nullptr);
        std::vector<double> rf, rh;
        yyjson_doc* jd = yyjson_read(fra_result_json().data(), fra_result_json().size(), 0);
        yyjson_val* rows = jd ? yyjson_obj_get(yyjson_doc_get_root(jd), "rows") : nullptr;
        for (int k = 0; k < 2; ++k) {
            yyjson_val* jr = rows ? yyjson_arr_get(rows, static_cast<size_t>(k)) : nullptr;
            for (size_t i = 0; jr && i < yyjson_arr_size(jr); ++i) (k ? rh : rf).push_back(yyjson_get_num(yyjson_arr_get(jr, i)));
        }
        if (jd) yyjson_doc_free(jd);
        check_vec("refined table: the rows' frequencies rising (Hz)", rf, {100.0, 150.0, 200.0, 300.0, 400.0}, 0.0);
        check_vec("refined table: H1 follows its column (dB)", rh, {1.0, 1.5, 2.0, 3.0, 4.0}, 1e-6);
    }

    // The main loop's tick reads the FRA's status while a page shows the FRA or the impedance view, and also while
    // the phase last read is aligning, measuring or analyzing, so that a run whose page was closed is still followed
    // to its end (ui_audit.md, the FRA shown as running whenever a generator plays). No page is open in this check.
    {
        static ResultsMap rm;  // the engine's results mapping, with the FRA's slot
        ResultsSlot fslot = {};
        fslot.name = "fra";
        rm.slots.push_back(fslot);
        ResultsMap* const saved = G->results;
        G->results = &rm;
        double t = 1000.0;
        for (const auto& running : {std::pair<double, const char*>{1.0, "aligning"}, {2.0, "measuring"},
                                    {6.0, "analyzing"}}) {
            g_fake_status[1] = running.first;
            fra_poll_once_for_check();  // the phase as a page's poll read it
            const std::string name = std::string("tick while ") + running.second + ", no page shows the FRA";
            check_str(name + ": the phase read before", fra_phase(), running.second);
            g_fake_status[1] = 3.0;  // the run completes while no page shows the FRA
            g_cmds.clear();
            fra_tick(t += 1.0);
            let_tasks_run();
            check_num(name + ": status polls", static_cast<double>(status_polls()), 1.0, 0.0);
            check_str(name + ": the phase follows to complete", fra_phase(), "complete");
        }
        g_cmds.clear();
        fra_tick(t += 1.0);
        let_tasks_run();
        check_num("tick after the run completed, no page shows the FRA: status polls", static_cast<double>(status_polls()),
                  0.0, 0.0);
        g_fake_status[1] = 0.0;
        fra_poll_once_for_check();
        g_cmds.clear();
        fra_tick(t += 1.0);
        let_tasks_run();
        check_num("tick while idle, no page shows the FRA: status polls", static_cast<double>(status_polls()), 0.0, 0.0);
        g_fake_status[1] = 3.0;
        fra_poll_once_for_check();
        G->results = saved;
    }

    // The delay alignment (interfaces.md, Section 13.5; framework_plan.md, Section 89): Align delay and forget send
    // code 79; a poll whose phase changed reads the alignment kept and sends fra_align when it changed; the status of
    // an alignment, which counts no steps, says "kind": "align".
    {
        const auto last_of = [](uint32_t code, int64_t action) -> const SentCmd* {
            for (auto it = g_cmds.rbegin(); it != g_cmds.rend(); ++it)
                if (it->code == code && !it->iargs.empty() && it->iargs[0] == action) return &*it;
            return nullptr;
        };
        const auto count_of = [](uint32_t code) {
            size_t n = 0;
            for (const SentCmd& c : g_cmds) n += c.code == code ? 1 : 0;
            return static_cast<double>(n);
        };
        // the messages of a type sent to the FRA view or a page (the sweep view's copies, target 3, aside), and a field
        // of the last one
        const auto sent_of = [](const char* type) {
            const std::string tag = std::string("\"type\":\"") + type + "\"";
            std::vector<std::string> out;
            for (const auto& s : g_sent)
                if (s.first != 3 && s.second.find(tag) != std::string::npos) out.push_back(s.second);
            return out;
        };
        // those of a type sent to the sweep view (the Sweeps page shares the delay; plan Section 89.7)
        const auto sweep_view_of = [](const char* type) {
            const std::string tag = std::string("\"type\":\"") + type + "\"";
            std::vector<std::string> out;
            for (const auto& s : g_sent)
                if (s.first == 3 && s.second.find(tag) != std::string::npos) out.push_back(s.second);
            return out;
        };
        const auto field = [](const std::string& text, const char* name) {
            yyjson_doc* doc = yyjson_read(text.data(), text.size(), 0);
            yyjson_val* v = doc ? yyjson_obj_get(yyjson_doc_get_root(doc), name) : nullptr;
            std::string out = !v ? "(none)" : yyjson_is_str(v) ? yyjson_get_str(v) : yyjson_is_bool(v)
                ? (yyjson_get_bool(v) ? "true" : "false") : yyjson_is_num(v) ? std::to_string(yyjson_get_num(v)) : "?";
            if (doc) yyjson_doc_free(doc);
            return out;
        };
        const auto number = [](double x) { return std::to_string(x); };

        g_cmds.clear();
        g_sent.clear();
        handle_json(R"({"type":"fra","action":"align","seconds":2.5,"dbfs":-18,"output":1,"outputs":2,"response":1,"filtered":false})");
        const SentCmd* a = last_of(CMD_FRA_ALIGN, 1);
        check_bool("align: code 79 sent to measure (iargs[0] 1)", a != nullptr, true);
        if (a != nullptr) {
            check_num("align: args[0] the level (dBFS)", a->args.size() > 0 ? a->args[0] : NAN, -18.0, 0.0);
            check_num("align: args[1] the time (s)", a->args.size() > 1 ? a->args[1] : NAN, 2.5, 0.0);
            check_num("align: iargs[1] the outputs packed (mask 2 << 32 | lowest 1)", static_cast<double>(a->iargs[1]),
                      static_cast<double>((2ull << 32) | 1ull), 0.0);
            check_num("align: iargs[2] the response input", static_cast<double>(a->iargs[2]), 1.0, 0.0);
        }
        const std::vector<std::string> replies = sent_of("fra_reply");
        check_str("align: fra_reply's action", replies.empty() ? "" : field(replies.back(), "action"), "align");
        check_str("align: fra_reply ok", replies.empty() ? "" : field(replies.back(), "ok"), "true");
        check_str("align: fra_reply's run", replies.empty() ? "" : field(replies.back(), "run"), number(43.0));
        check_str("align: fra_reply's total (no steps)", replies.empty() ? "" : field(replies.back(), "total"), number(0.0));

        // the alignment's status: total 0, aligning; the phase changed, so the alignment is read
        g_fake_status[0] = 43.0; g_fake_status[1] = 1.0; g_fake_status[2] = 0.0; g_fake_status[3] = 0.0;
        g_fake_reply = "Aligning output and input.";
        g_cmds.clear();
        g_sent.clear();
        fra_poll_once_for_check();
        const std::vector<std::string> st = sent_of("fra_status");
        check_str("align: its status's kind", st.empty() ? "" : field(st.back(), "kind"), "align");
        check_bool("align: its status to the sweep view as well", !st.empty() && !sweep_view_of("fra_status").empty() &&
                   sweep_view_of("fra_status").back() == st.back(), true);
        check_bool("align: the phase changed: the alignment read (code 79, iargs[0] 0)",
                   last_of(CMD_FRA_ALIGN, 0) != nullptr, true);
        check_num("align: none kept yet, unchanged: no fra_align sent", static_cast<double>(sent_of("fra_align").size()),
                  0.0, 0.0);

        // complete: the alignment kept is sent (output 2, response input 2, by Align delay, 2.5 s)
        g_fake_status[1] = 3.0; g_fake_status[2] = 1.0;
        g_fake_reply = "Delay aligned.";
        g_fake_align[0] = 5137.25; g_fake_align[1] = 0.75; g_fake_align[2] = 1.5;
        g_fake_align[3] = 1.0 + 256.0 * 1.0 + 262144.0 * 2500.0;
        g_cmds.clear();
        g_sent.clear();
        fra_poll_once_for_check();
        std::vector<std::string> al = sent_of("fra_align");
        check_num("complete: one fra_align sent", static_cast<double>(al.size()), 1.0, 0.0);
        check_bool("  and the same to the sweep view", !al.empty() && sweep_view_of("fra_align").size() == 1 &&
                   sweep_view_of("fra_align").back() == al.back(), true);
        const std::string j = al.empty() ? "" : al.back();
        check_str("fra_align: have", field(j, "have"), "true");
        check_str("fra_align: frames", field(j, "frames"), number(5137.25));
        check_str("fra_align: quality", field(j, "quality"), number(0.75));
        check_str("fra_align: output (from 0)", field(j, "output"), number(1.0));
        check_str("fra_align: response (from 0)", field(j, "response"), number(1.0));
        check_str("fra_align: filtered", field(j, "filtered"), "false");
        check_str("fra_align: by", field(j, "by"), "align");
        check_str("fra_align: seconds", field(j, "seconds"), number(2.5));
        const double now = std::chrono::duration<double>(std::chrono::system_clock::now().time_since_epoch()).count();
        check_num("fra_align: at, now less the age (s)", j.empty() ? NAN : std::stod(field(j, "at")), now - 1.5, 2.0);

        // the same alignment read again, older: the message is unchanged and not sent again
        g_fake_status[1] = 0.0;
        g_fake_align[2] = 9.0;
        g_cmds.clear();
        g_sent.clear();
        fra_poll_once_for_check();
        check_bool("same alignment, later: read (the phase changed)", last_of(CMD_FRA_ALIGN, 0) != nullptr, true);
        check_num("same alignment, later: no fra_align sent", static_cast<double>(sent_of("fra_align").size()), 0.0, 0.0);
        // nothing changed: the poll does not read it
        g_cmds.clear();
        fra_poll_once_for_check();
        check_num("no change: code 79 not sent", count_of(CMD_FRA_ALIGN), 0.0, 0.0);

        // a run's own pilot (bit 17), 0.35 s on the filtered input (bit 16)
        g_fake_status[0] = 44.0; g_fake_status[1] = 2.0; g_fake_status[3] = 5.0;
        g_fake_align[0] = 5140.5; g_fake_align[1] = 0.5; g_fake_align[2] = 0.1;
        g_fake_align[3] = 0.0 + 256.0 * 1.0 + 65536.0 + 131072.0 + 262144.0 * 350.0;
        g_cmds.clear();
        g_sent.clear();
        fra_poll_once_for_check();
        al = sent_of("fra_align");
        check_str("run's own pilot: by", al.empty() ? "" : field(al.back(), "by"), "run");
        check_str("run's own pilot: filtered", al.empty() ? "" : field(al.back(), "filtered"), "true");
        check_str("run's own pilot: seconds", al.empty() ? "" : field(al.back(), "seconds"), number(0.35));
        const std::vector<std::string> st2 = sent_of("fra_status");
        check_str("a stepped run's status: no kind", st2.empty() ? "" : field(st2.back(), "kind"), "(none)");
        check_num("  and not to the sweep view", static_cast<double>(sweep_view_of("fra_status").size()), 0.0, 0.0);

        // forget: code 79 with iargs[0] 2, then the alignment read and sent at once
        g_fake_align[0] = NAN; g_fake_align[1] = NAN; g_fake_align[2] = NAN; g_fake_align[3] = 0.0;
        g_cmds.clear();
        g_sent.clear();
        handle_json(R"({"type":"fra","action":"forget"})");
        check_bool("forget: code 79 sent to forget (iargs[0] 2)", last_of(CMD_FRA_ALIGN, 2) != nullptr, true);
        check_bool("forget: then read (iargs[0] 0)", last_of(CMD_FRA_ALIGN, 0) != nullptr, true);
        al = sent_of("fra_align");
        check_str("forget: fra_align says none", al.empty() ? "" : field(al.back(), "have"), "false");
        const std::vector<std::string> fr = sent_of("fra_reply");
        check_str("forget: fra_reply's action", fr.empty() ? "" : field(fr.back(), "action"), "forget");

        // refused while a sweep runs, as Run is
        g_fake_sweep_running = true;
        g_cmds.clear();
        g_sent.clear();
        handle_json(R"({"type":"fra","action":"align","seconds":1,"dbfs":-24,"output":0,"outputs":1,"response":0})");
        check_num("align refused while a sweep runs: no command", static_cast<double>(g_cmds.size()), 0.0, 0.0);
        check_bool("align refused while a sweep runs: ok false",
                   !g_sent.empty() && g_sent.back().second.find("\"ok\":false") != std::string::npos, true);
        g_fake_sweep_running = false;
        g_fake_status[0] = 7.0; g_fake_status[1] = 3.0; g_fake_status[2] = 3.0; g_fake_status[3] = 3.0;
        g_fake_reply = "Measurement complete.";
    }

    // Gate message via fra_handle.
    g_sent.clear();
    handle_json(R"({"type":"fra","action":"gate","run":7,"revision":5,"start_ms":-2.0,"end_ms":20.0,"taper_ms":1.0,"at_peak":false})");
    check_bool("gate handle: fra_gated_json populated", !fra_gated_json().empty(), true);
    check_bool("gate handle: reply has revision 5",
               !g_sent.empty() && g_sent.back().second.find("\"revision\":5") != std::string::npos, true);
    // finding 6: the gate cache keeps only a gate of the impulse still kept, and the newest request's
    g_gate_other = imp;  // the same run, as a later partial average of a periodic run is
    fra_set_gate_hook_for_check(replace_while_gating);
    g_sent.clear();
    handle_json(R"({"type":"fra","action":"gate","run":7,"revision":6,"start_ms":-2.0,"end_ms":20.0,"taper_ms":1.0,"at_peak":false})");
    check_bool("finding 6: a gate of an impulse replaced while it ran is not kept for export", fra_gated_json().empty(),
               true);
    check_bool("finding 6: its page still gets the reply (revision 6)",
               !g_sent.empty() && g_sent.back().second.find("\"revision\":6") != std::string::npos, true);
    handle_json(R"({"type":"fra","action":"gate","run":7,"revision":8,"start_ms":-2.0,"end_ms":20.0,"taper_ms":1.0,"at_peak":false})");
    check_bool("finding 6: a gate of the impulse kept is kept", !fra_gated_json().empty(), true);
    fra_set_gate_hook_for_check(newer_gate_while_gating);
    handle_json(R"({"type":"fra","action":"gate","run":7,"revision":9,"start_ms":-2.0,"end_ms":20.0,"taper_ms":1.0,"at_peak":false})");
    check_bool("finding 6: of two gates, the newer request's is kept though the older finished last (start -3 ms)",
               fra_gated_json().find("\"start_ms\":-3") != std::string::npos, true);

    // HTTP /fra/impulse/{run} raw & WAV.
    std::string body, ctype, fname;
    check_bool("http impulse wrong run -> 404", fra_impulse_http_body("999", false, &body, &ctype, &fname), false);
    check_bool("http impulse raw -> 200", fra_impulse_http_body("7", false, &body, &ctype, &fname), true);
    check_str("http impulse raw content-type", ctype, "application/octet-stream");
    check_num("http impulse raw bytes", static_cast<double>(body.size()),
              static_cast<double>(imp.samples.size() * sizeof(float)), 0.0);
    check_bool("http impulse wav -> 200", fra_impulse_http_body("7", true, &body, &ctype, &fname), true);
    check_str("http impulse wav content-type", ctype, "audio/wav");
    check_str("http impulse wav filename", fname, "fra-run-7-impulse.wav");
    check_bool("http impulse wav matches Python", body.size() == wb.size() && std::memcmp(body.data(), wb.data(), wb.size()) == 0, true);

    // Direct-IFFT time response from a synthetic log-spaced stepped-sine RC low-pass (fc = 500 Hz).
    {
        FraTimeRequest trq;
        const double fc = 500.0, wc = 2.0 * 3.14159265358979323846 * fc;
        for (int i = 0; i < 120; ++i) {
            const double f = 10.0 * std::pow(2000.0, static_cast<double>(i) / 119.0);
            const std::complex<double> h = 1.0 / std::complex<double>(1.0, f / fc);
            trq.freq_hz.push_back(f);
            trq.mag_db.push_back(20.0 * std::log10(std::abs(h)));
            trq.phase_deg.push_back(std::arg(h) * 180.0 / 3.14159265358979323846);
        }
        trq.sample_rate = 48000.0;
        trq.dc_hold = true;
        trq.pre_ms = 2.0;
        trq.post_ms = 10.0;
        const FraTimeResult tres = fra_time_from_response(trq);
        check_bool("stepped IFFT RC: ok", tres.ok, true);
        check_num("stepped IFFT RC: steady_state ~ 1", tres.steady_state, 1.0, 1e-3);
        const size_t i_1ms = static_cast<size_t>(std::llround((1.0 - tres.t0_ms) / tres.dt_ms));
        const size_t i_5ms = static_cast<size_t>(std::llround((5.0 - tres.t0_ms) / tres.dt_ms));
        check_num("stepped IFFT RC: s(1 ms)", tres.step[i_1ms], 1.0 - std::exp(-wc * 0.001), 0.03);
        check_num("stepped IFFT RC: s(5 ms)", tres.step[i_5ms], 1.0 - std::exp(-wc * 0.005), 0.03);
        check_num("stepped IFFT RC: h(1 ms)", tres.impulse[i_1ms], wc * std::exp(-wc * 0.001), 120.0);

        trq.dc_hold = false;
        const FraTimeResult tac = fra_time_from_response(trq);
        check_bool("stepped IFFT AC taper: ok", tac.ok, true);
        check_num("stepped IFFT AC taper: steady_state == 0", tac.steady_state, 0.0, 1e-12);
    }

    // Section 180.2, Eq. 579: the spectrum padded with zeros to four times its length gives the same band-limited
    // response four times as finely. An RC low-pass (fc = 500 Hz) measured from 10 Hz to 10 kHz: every fourth sample of
    // the padded transform (oversample 4, the default) equals the unpadded one's (oversample 1); and since the taper
    // ends at 1.25 f_hi = 12.5 kHz, below half of either rate, the padded transform at 48 kHz holds the same half
    // spectrum on the same grid as the unpadded one at 192 kHz (N scales with the rate), so the two agree sample for
    // sample.
    {
        FraTimeRequest trq;
        const double fc = 500.0;
        for (int i = 0; i < 120; ++i) {
            const double f = 10.0 * std::pow(1000.0, static_cast<double>(i) / 119.0);
            const std::complex<double> h = 1.0 / std::complex<double>(1.0, f / fc);
            trq.freq_hz.push_back(f);
            trq.mag_db.push_back(20.0 * std::log10(std::abs(h)));
            trq.phase_deg.push_back(std::arg(h) * 180.0 / 3.14159265358979323846);
        }
        trq.sample_rate = 48000.0;
        trq.pre_ms = 2.0;
        trq.post_ms = 10.0;
        trq.oversample = 1;
        const FraTimeResult t1 = fra_time_from_response(trq);
        trq.oversample = 4;
        const FraTimeResult t4 = fra_time_from_response(trq);
        trq.sample_rate = 192000.0;
        trq.oversample = 1;
        const FraTimeResult t192 = fra_time_from_response(trq);
        check_bool("Eq. 579: the three transforms ok", t1.ok && t4.ok && t192.ok, true);
        check_num("Eq. 579: oversample reported", t4.oversample, 4.0, 0.0);
        check_num("Eq. 579: the samples' rate, 4 x 48 kHz", t4.sample_rate, 192000.0, 0.0);
        check_num("Eq. 579: the padded transform's length, 4 N", t4.n_fft, 4.0 * t1.n_fft, 0.0);
        check_num("Eq. 579: spacing a quarter of the unpadded (ms)", t4.dt_ms, t1.dt_ms / 4.0, 1e-15);
        check_num("Eq. 579: points 4 (n - 1) + 1", static_cast<double>(t4.impulse.size()),
                  4.0 * static_cast<double>(t1.impulse.size() - 1) + 1.0, 0.0);
        check_num("Eq. 579: as many points as unpadded at 192 kHz", static_cast<double>(t4.impulse.size()),
                  static_cast<double>(t192.impulse.size()), 0.0);
        double peak = 0.0, err4 = 0.0, err192 = 0.0;
        for (double v : t1.impulse) peak = std::max(peak, std::fabs(v));
        for (size_t n = 0; n < t1.impulse.size() && 4 * n < t4.impulse.size(); ++n)
            err4 = std::max(err4, std::fabs(t4.impulse[4 * n] - t1.impulse[n]));
        for (size_t m = 0; m < t4.impulse.size() && m < t192.impulse.size(); ++m)
            err192 = std::max(err192, std::fabs(t4.impulse[m] - t192.impulse[m]));
        check_num("Eq. 579: every 4th padded sample is the unpadded one (of the peak)", err4 / peak, 0.0, 1e-12);
        check_num("Eq. 579: padded at 48 kHz is unpadded at 192 kHz (of the peak)", err192 / peak, 0.0, 1e-12);
        check_num("Eq. 579: steady state unchanged", t4.steady_state, t1.steady_state, 1e-15);
    }

    // Section 180.3, way (a): the newest impulse padded four times as finely on the gateway. A Gaussian pulse of sigma
    // = 4 samples about frame 100, whose spectrum, exp(-(pi f sigma / fs)^2) of its peak, is e^-39.5 at half the rate, so
    // that the pulse is band-limited to rounding, sampled at 48 kHz as floats in a record from frame -4800 on: every
    // fourth point is a measured sample, the points between follow the pulse to its float rounding, the units' ratio
    // scales impulse and step, and the step ends at the pulse's sum, sigma sqrt(pi) per unit height, times the ratio.
    {
        FraImpulse gp = {};
        gp.run = 99;
        gp.sample_rate = 48000;
        gp.first_frame = -4800;
        gp.peak_frame = 100;
        gp.samples.resize(48000);
        gp.end_frame = gp.first_frame + static_cast<int64_t>(gp.samples.size());
        const double sigma = 4.0;
        auto pulse = [&](double frame) { return std::exp(-std::pow((frame - 100.0) / sigma, 2.0)); };
        for (size_t i = 0; i < gp.samples.size(); ++i)
            gp.samples[i] = static_cast<float>(pulse(static_cast<double>(gp.first_frame + static_cast<int64_t>(i))));
        FraTimeMeasuredRequest mq;
        mq.at_peak = true;
        mq.pre_ms = 1.0;
        mq.post_ms = 2.0;
        mq.ratio = 2.0;
        const FraTimeResult tm = fra_time_from_impulse(gp, mq);
        check_bool("measured, padded: ok", tm.ok, true);
        check_num("measured, padded: oversample", tm.oversample, 4.0, 0.0);
        check_num("measured, padded: t0, 48 samples before the peak (ms)", tm.t0_ms, -1.0, 1e-12);
        check_num("measured, padded: spacing, a quarter of a sample (ms)", tm.dt_ms, 1000.0 / (4.0 * 48000.0), 1e-15);
        check_num("measured, padded: points 4 x 144 + 1", static_cast<double>(tm.impulse.size()), 577.0, 0.0);
        double e_at = 0.0, e_between = 0.0;
        for (size_t m = 0; m < tm.impulse.size(); ++m) {
            const double frame = 100.0 - 48.0 + static_cast<double>(m) / 4.0;  // origin 100 (the peak), 48 before it
            const double v = tm.impulse[m] / (48000.0 * 2.0);                     // the measured scale, ratio out
            if (m % 4 == 0) {
                const size_t idx = static_cast<size_t>(static_cast<int64_t>(frame) - gp.first_frame);
                e_at = std::max(e_at, std::fabs(v - static_cast<double>(gp.samples[idx])));
            } else {
                e_between = std::max(e_between, std::fabs(v - pulse(frame)));
            }
        }
        check_num("measured, padded: every 4th point is a measured sample", e_at, 0.0, 1e-12);
        check_num("measured, padded: points between follow the pulse (float samples)", e_between, 0.0, 1e-6);
        check_num("measured, padded: steady state, the pulse's sum times the ratio", tm.steady_state,
                  2.0 * sigma * std::sqrt(3.14159265358979323846), 1e-5);
        mq.oversample = 1;
        const FraTimeResult t1m = fra_time_from_impulse(gp, mq);
        check_num("measured, oversample 1: the window's 145 samples", static_cast<double>(t1m.impulse.size()), 145.0,
                  0.0);
        double e1 = 0.0;
        for (size_t i = 0; i < t1m.impulse.size() && 4 * i < tm.impulse.size(); ++i)
            e1 = std::max(e1, std::fabs(t1m.impulse[i] - tm.impulse[4 * i]));
        check_num("measured, oversample 1: every 4th padded point (of the scale)", e1 / (48000.0 * 2.0), 0.0, 1e-12);
    }

    // time_response action via fra_handle (both mode=ifft and mode=pz).
    {
        g_sent.clear();
        handle_json(R"({"type":"fra","action":"time_response","id":"t1","mode":"ifft","f":[20,200,2000,20000],"mag_db":[0,0,-3,-20],"phase_deg":[0,-5,-45,-85],"sample_rate":48000,"dc_hold":true,"pre_ms":2,"post_ms":10})");
        check_bool("fra_handle time_response ifft replied", !g_sent.empty(), true);
        check_bool("fra_handle time_response ifft ok",
                   !g_sent.empty() && g_sent.back().second.find("\"type\":\"fra_time\"") != std::string::npos &&
                       g_sent.back().second.find("\"ok\":true") != std::string::npos &&
                       g_sent.back().second.find("\"id\":\"t1\"") != std::string::npos,
                   true);
        check_bool("fra_handle time_response ifft padded four times (Section 180.2)",
                   !g_sent.empty() && g_sent.back().second.find("\"oversample\":4") != std::string::npos, true);

        g_sent.clear();
        handle_json(R"({"type":"fra","action":"time_response","id":"t2","mode":"pz","gain":1000,"delay":0,"zeros":[],"poles":[[-1000,0]],"t_start_ms":-1,"t_end_ms":5,"n_points":101})");
        check_bool("fra_handle time_response pz replied", !g_sent.empty(), true);
        check_bool("fra_handle time_response pz ok",
                   !g_sent.empty() && g_sent.back().second.find("\"type\":\"fra_time\"") != std::string::npos &&
                       g_sent.back().second.find("\"ok\":true") != std::string::npos &&
                       g_sent.back().second.find("\"id\":\"t2\"") != std::string::npos,
                   true);

        // mode=measured (Section 180.3, way (a)): the impulse of run 7, which the gateway keeps; another run refused
        g_sent.clear();
        handle_json(R"({"type":"fra","action":"time_response","id":"t3","mode":"measured","run":7,"at_peak":true,"pre_ms":1,"post_ms":10,"ratio":1})");
        check_bool("fra_handle time_response measured ok, padded four times",
                   !g_sent.empty() && g_sent.back().second.find("\"mode\":\"measured\"") != std::string::npos &&
                       g_sent.back().second.find("\"ok\":true") != std::string::npos &&
                       g_sent.back().second.find("\"id\":\"t3\"") != std::string::npos &&
                       g_sent.back().second.find("\"oversample\":4") != std::string::npos,
                   true);
        g_sent.clear();
        handle_json(R"({"type":"fra","action":"time_response","id":"t4","mode":"measured","run":999,"pre_ms":1,"post_ms":10})");
        check_bool("fra_handle time_response measured of another run refused",
                   !g_sent.empty() && g_sent.back().second.find("\"ok\":false") != std::string::npos &&
                       g_sent.back().second.find("no longer available") != std::string::npos,
                   true);
    }

    // Minimum phase, excess phase, and excess group delay (Bode log-frequency Hilbert integral).
    {
        const double pi = std::acos(-1.0);

        // 0. Exact constant -20 dB/decade slope (1/f integrator): Bode integral must equal -90 deg across the band,
        // directly verifying the singular cell series and 4-point Gauss-Legendre quadrature sum to pi/2.
        {
            FraMinPhaseRequest rq;
            for (int i = 0; i < 60; ++i) {
                const double f = 10.0 * std::pow(2000.0, static_cast<double>(i) / 59.0);
                rq.freq_hz.push_back(f);
                rq.mag_db.push_back(-20.0 * std::log10(f / 1000.0));
            }
            const FraMinPhaseResult mp = fra_min_phase(rq);
            check_bool("min_phase -20 dB/dec integrator: ok", mp.ok, true);
            double max_err = 0.0;
            for (size_t i = 0; i < rq.freq_hz.size(); ++i)
                max_err = std::max(max_err, std::fabs(mp.min_phase_deg[i] - (-90.0)));
            check_num("min_phase -20 dB/dec integrator: max error from -90 deg", max_err, 0.0, 1e-3);
        }

        // 1. 1st-order RC low-pass (fc = 1 kHz, 10 Hz..20 kHz): pure minimum-phase, excess ~ 0.
        {
            FraMinPhaseRequest rq;
            const double fc = 1000.0;
            for (int i = 0; i < 120; ++i) {
                const double f = 10.0 * std::pow(2000.0, static_cast<double>(i) / 119.0);
                const std::complex<double> h = 1.0 / std::complex<double>(1.0, f / fc);
                rq.freq_hz.push_back(f);
                rq.mag_db.push_back(20.0 * std::log10(std::abs(h)));
                rq.phase_deg.push_back(std::arg(h) * 180.0 / pi);
            }
            const FraMinPhaseResult mp = fra_min_phase(rq);
            check_bool("min_phase RC LPF: ok", mp.ok, true);
            double max_min_err = 0.0, max_exc = 0.0;
            for (size_t i = 0; i < rq.freq_hz.size(); ++i) {
                const double exact = -std::atan(rq.freq_hz[i] / fc) * 180.0 / pi;
                max_min_err = std::max(max_min_err, std::fabs(mp.min_phase_deg[i] - exact));
                max_exc = std::max(max_exc, std::fabs(mp.excess_phase_deg[i]));
            }
            check_num("min_phase RC LPF: max phase error (deg)", max_min_err, 0.0, 0.15);
            check_num("min_phase RC LPF: max |excess phase| (deg)", max_exc, 0.0, 0.15);
            // Group delay at 1 kHz: 1 / (4*pi*fc) ~= 79.58 us.
            size_t i1k = 0;
            for (size_t i = 0; i < rq.freq_hz.size(); ++i)
                if (std::fabs(rq.freq_hz[i] - fc) < std::fabs(rq.freq_hz[i1k] - fc)) i1k = i;
            const double f1k = rq.freq_hz[i1k];
            const double exact_gd = (1.0 / (2.0 * pi * fc)) / (1.0 + (f1k / fc) * (f1k / fc));
            check_num("min_phase RC LPF: min_gd at 1 kHz (s)", mp.min_gd_s[i1k], exact_gd, 2e-6);
            check_num("min_phase RC LPF: excess_gd at 1 kHz (s)", mp.excess_gd_s[i1k], 0.0, 2e-6);
        }

        // 2. 1st-order CR high-pass (fc = 1 kHz, 10 Hz..20 kHz): positive minimum phase +atan(fc/f).
        {
            FraMinPhaseRequest rq;
            const double fc = 1000.0;
            for (int i = 0; i < 120; ++i) {
                const double f = 10.0 * std::pow(2000.0, static_cast<double>(i) / 119.0);
                const std::complex<double> jw(0.0, f / fc);
                const std::complex<double> h = jw / (1.0 + jw);
                rq.freq_hz.push_back(f);
                rq.mag_db.push_back(20.0 * std::log10(std::abs(h)));
                rq.phase_deg.push_back(std::arg(h) * 180.0 / pi);
            }
            const FraMinPhaseResult mp = fra_min_phase(rq);
            check_bool("min_phase CR HPF: ok", mp.ok, true);
            double max_err = 0.0;
            for (size_t i = 0; i < rq.freq_hz.size(); ++i) {
                const double exact = std::atan(fc / rq.freq_hz[i]) * 180.0 / pi;
                max_err = std::max(max_err, std::fabs(mp.min_phase_deg[i] - exact));
            }
            check_num("min_phase CR HPF: max phase error (deg)", max_err, 0.0, 0.15);
        }

        // 3. 2nd-order underdamped RLC (f0 = 500 Hz, Q = 2) + 1.0 ms pure delay: excess phase = -360*f*tau, excess GD = 1 ms.
        {
            FraMinPhaseRequest rq;
            const double f0 = 500.0, Q = 2.0, tau = 0.001;
            rq.phase_unwrapped = true;
            for (int i = 0; i < 180; ++i) {
                const double f = 10.0 * std::pow(2000.0, static_cast<double>(i) / 179.0);
                const std::complex<double> s(0.0, f);
                const std::complex<double> h_min = (f0 * f0) / (s * s + s * (f0 / Q) + f0 * f0);
                const double phi_min_exact = std::atan2(-f * f0 / Q, f0 * f0 - f * f) * 180.0 / pi;
                rq.freq_hz.push_back(f);
                rq.mag_db.push_back(20.0 * std::log10(std::abs(h_min)));
                rq.phase_deg.push_back(phi_min_exact - 360.0 * f * tau);
            }
            const FraMinPhaseResult mp = fra_min_phase(rq);
            check_bool("min_phase RLC+delay: ok", mp.ok, true);
            double max_exc_err = 0.0, max_gd_err = 0.0;
            for (size_t i = 2; i + 2 < rq.freq_hz.size(); ++i) {
                const double f = rq.freq_hz[i];
                const double exc_exact = -360.0 * f * tau;
                max_exc_err = std::max(max_exc_err, std::fabs(mp.excess_phase_deg[i] - exc_exact));
                max_gd_err = std::max(max_gd_err, std::fabs(mp.excess_gd_s[i] - tau));
            }
            check_num("min_phase RLC+delay: max excess phase error (deg)", max_exc_err, 0.0, 0.25);
            check_num("min_phase RLC+delay: max excess GD error (s)", max_gd_err, 0.0, 2e-5);
        }

        // 4. 1st-order all-pass (flat 0 dB mag, -2*atan(f/f0) phase): min_phase == 0, excess_phase == full phase.
        {
            FraMinPhaseRequest rq;
            const double f0 = 1000.0;
            for (int i = 0; i < 100; ++i) {
                const double f = 20.0 * std::pow(1000.0, static_cast<double>(i) / 99.0);
                rq.freq_hz.push_back(f);
                rq.mag_db.push_back(0.0);
                rq.phase_deg.push_back(-2.0 * std::atan(f / f0) * 180.0 / pi);
            }
            const FraMinPhaseResult mp = fra_min_phase(rq);
            check_bool("min_phase all-pass: ok", mp.ok, true);
            double max_min = 0.0, max_exc_err = 0.0;
            for (size_t i = 0; i < rq.freq_hz.size(); ++i) {
                max_min = std::max(max_min, std::fabs(mp.min_phase_deg[i]));
                max_exc_err = std::max(max_exc_err, std::fabs(mp.excess_phase_deg[i] - rq.phase_deg[i]));
            }
            check_num("min_phase all-pass: min_phase == 0", max_min, 0.0, 1e-9);
            check_num("min_phase all-pass: excess_phase == measured", max_exc_err, 0.0, 1e-9);
        }

        // 5. min_phase action via fra_handle.
        g_sent.clear();
        handle_json(R"({"type":"fra","action":"min_phase","id":"mp1","f":[20,200,2000,20000],"mag_db":[0,0,-3,-20],"phase_deg":[0,-5,-45,-85],"phase_unwrapped":true})");
        check_bool("fra_handle min_phase replied", !g_sent.empty(), true);
        check_bool("fra_handle min_phase ok",
                   !g_sent.empty() && g_sent.back().second.find("\"type\":\"fra_min_phase\"") != std::string::npos &&
                       g_sent.back().second.find("\"ok\":true") != std::string::npos &&
                       g_sent.back().second.find("\"id\":\"mp1\"") != std::string::npos &&
                       g_sent.back().second.find("\"excess_gd_s\"") != std::string::npos,
                   true);
    }

    // The impulse result's unity channel (RESF_UNITY, layout version 16; fra_impulse_review.md, finding 1) and the band
    // played: rows of 1 (the impulse), 2 and 3, read with and without the flag.
    {
        const uint32_t n = 64;
        std::vector<float> rows(3 * n);
        for (uint32_t i = 0; i < n; ++i) {
            rows[i] = 1.0f;
            rows[n + i] = 2.0f;
            rows[2 * n + i] = 3.0f;
        }
        Result r = {};
        r.number = 1;
        r.h.points = n;
        r.h.sample_rate = 48000.0;
        const ImpulseResultInfo info = {5, -12.0, 100.0, 10000.0, 2.0, 0.5, -8, 0, 0, 0, -1, 0, -15.0, 0, 0, 50.0f,
                                        14142.0f};
        std::memcpy(r.raw_header + 152, &info, sizeof(info));
        const auto read = [&](uint32_t channels, uint32_t flags, FraImpulse* out) {
            r.h.channels = channels;
            r.h.flags = flags;
            r.values.resize(static_cast<size_t>(channels) * n * sizeof(float));
            std::memcpy(r.values.data(), rows.data(), r.values.size());
            return fra_impulse_from_result(r, out);
        };
        FraImpulse a = {}, b = {}, c = {};
        const bool ok = read(2, RESF_UNITY, &a) && read(3, RESF_UNITY, &b) && read(2, 0, &c);
        check_bool("unity channel: the three results read", ok, true);
        check_num("two channels with RESF_UNITY: no noise", static_cast<double>(a.noise.size()), 0.0, 0.0);
        check_num("two channels with RESF_UNITY: the unity path from the second (value)",
                  a.unity.size() == n ? a.unity[0] : -1.0, 2.0, 0.0);
        check_num("three channels with RESF_UNITY: the noise from the second (value)",
                  b.noise.size() == n ? b.noise[0] : -1.0, 2.0, 0.0);
        check_num("three channels with RESF_UNITY: the unity path from the third (value)",
                  b.unity.size() == n ? b.unity[0] : -1.0, 3.0, 0.0);
        check_num("two channels without the flag: the noise from the second (value)",
                  c.noise.size() == n ? c.noise[0] : -1.0, 2.0, 0.0);
        check_num("two channels without the flag: no unity path", static_cast<double>(c.unity.size()), 0.0, 0.0);
        check_num("the band played, its low end (Hz)", a.excite_low_hz, 50.0, 0.0);
        check_num("the band played, its high end (Hz)", a.excite_high_hz, 14142.0, 0.0);
        yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
        const std::string j = json_text(d, fra_impulse_json(d, a));
        yyjson_mut_doc_free(d);
        check_bool("fra_impulse carries the band played",
                   j.find("\"excite_low_hz\":50") != std::string::npos &&
                       j.find("\"excite_high_hz\":14142") != std::string::npos, true);
    }

    // The gate's own error (fra_impulse_review.md, finding 1, option D): the unity path delayed to the impulse's peak
    // (frame 137) through the same gate, 5 ms before and 50 ms after the peak with tapers of 1 ms. A unity path without a
    // band limit gives 0 dB and 0 degrees, with the measurement's phase origin at the peak or at frame 0; one of
    // 1 + 0.5 z^-1 gives that response, which it would not if the path were delayed the wrong way or its origin taken
    // elsewhere; a gate without the peak, or an impulse without the channel, gives none.
    {
        const double pi = 3.14159265358979323846, scale = 48.0;
        FraImpulse u = {};
        u.run = 9;
        u.low_hz = 100.0;
        u.high_hz = 10000.0;
        u.sample_rate = 48000;
        u.first_frame = -4800;
        u.peak_frame = 137;
        const size_t n = 4800 + 9600;
        u.end_frame = u.first_frame + static_cast<int64_t>(n);
        u.samples.assign(n, 0.0f);
        u.samples[4800 + 137] = 1.0f;
        u.unity.assign(n, 0.0f);
        u.unity[4800] = 1.0f;
        const double g0 = (137 - 240) / scale, g1 = (137 + 2400) / scale;
        const auto largest = [](const std::vector<double>& v) {
            double w = v.empty() ? 1e9 : 0.0;
            for (double x : v) w = std::max(w, std::isfinite(x) ? std::fabs(x) : 1e9);
            return w;
        };
        const FraGateResult a = fra_impulse_gate(u, g0, g1, 1.0, true);
        check_num("gate error, a unity path without a band limit: one value per point",
                  static_cast<double>(a.gate_error_db.size()), static_cast<double>(a.freq_hz.size()), 0.0);
        check_num("gate error, a unity path without a band limit: largest |gain| (dB)", largest(a.gate_error_db), 0.0,
                  1e-9);
        check_num("gate error, a unity path without a band limit: largest |phase| (degrees)",
                  largest(a.gate_error_deg), 0.0, 1e-9);
        const FraGateResult a0 = fra_impulse_gate(u, g0, g1, 1.0, false);
        check_num("gate error with the measurement's origin at frame 0: still 0 degrees (largest |phase|)",
                  largest(a0.gate_error_deg), 0.0, 1e-9);
        u.unity[4801] = 0.5f;
        const FraGateResult b = fra_impulse_gate(u, g0, g1, 1.0, true);
        double eb = b.gate_error_db.empty() ? 1e9 : 0.0, ed = eb;
        for (size_t k = 0; k < b.gate_error_db.size(); ++k) {
            const std::complex<double> h = 1.0 + 0.5 * std::polar(1.0, -2.0 * pi * b.freq_hz[k] / 48000.0);
            eb = std::max(eb, std::fabs(b.gate_error_db[k] - 20.0 * std::log10(std::abs(h))));
            ed = std::max(ed, std::fabs(b.gate_error_deg[k] - std::arg(h) * 180.0 / pi));
        }
        check_num("gate error, a unity path 1 + 0.5 z^-1: largest |gain - 20 log10 |1 + 0.5 e^(-i w)|| (dB)", eb, 0.0,
                  1e-9);
        check_num("gate error, a unity path 1 + 0.5 z^-1: largest |phase - arg(1 + 0.5 e^(-i w))| (degrees)", ed, 0.0,
                  1e-9);
        const FraGateResult c = fra_impulse_gate(u, (137 + 480) / scale, g1, 1.0, true);
        check_num("gate error: none for a gate from 10 ms after the peak", static_cast<double>(c.gate_error_db.size()),
                  0.0, 0.0);
        FraImpulse plain = u;
        plain.unity.clear();
        check_num("gate error: none without a unity path",
                  static_cast<double>(fra_impulse_gate(plain, g0, g1, 1.0, true).gate_error_db.size()), 0.0, 0.0);
        yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
        const std::string j = json_text(d, fra_gate_json(d, u, b, nullptr));
        yyjson_mut_doc_free(d);
        check_bool("gate error: fra_gate carries gate_error_db and gate_error_deg",
                   j.find("\"gate_error_db\":[") != std::string::npos &&
                       j.find("\"gate_error_deg\":[") != std::string::npos, true);
    }

    // The FRA's external mode (framework_plan.md, Sections 176.8 to 176.10; interfaces.md, Section 13.14). With no
    // output ticked, the shared mask 0 (a fra_outputs message now takes it): the Stepped sine runs free (code 70,
    // iargs[1] bit 17 and no outputs, args[6] the delay); the External trigger takes the hits in iargs[0] bits 37 to 52
    // and the window's time constant in args[7]; another impulse method is refused by name, no command sent. A result
    // of the slot "xresponse" goes to the pages as a two-input stepped result of fifteen rows, the SNR in row 10 and the
    // run's counts under "external", and a free run's status, `total` 0, reads as external, not as an alignment's.
    // (The requests stay on one line each, as the other requests of this check.)
    {
        Msg om = {};
        const std::string none = R"({"type":"fra_outputs","mask":0})";
        if (msg_parse(none.data(), none.size(), &om)) {
            gen_handle("fra_outputs", &om);
            msg_free(&om);
        }
        check_num("external: a fra_outputs message takes the mask 0", static_cast<double>(gen_fra_outputs_mask()), 0.0,
                  0.0);
        g_cmds.clear();
        g_sent.clear();
        handle_json(R"({"type":"fra","action":"start","method":"stepped","low_hz":20,"high_hz":20000,"dbfs":-20,"settle_ms":50,"dwell_ms":100,"points":10,"output":0,"response":0,"reference":1,"delay_s":0.002})");
        const bool one = g_cmds.size() == 1 && g_cmds[0].code == CMD_FRA_START;
        check_bool("external, stepped with no output: one code 70", one, true);
        check_num("external, stepped with no output: iargs[1] = bit 17 alone (no outputs)",
                  one ? static_cast<double>(g_cmds[0].iargs[1]) : -1.0, 131072.0, 0.0);
        check_num("external, stepped with no output: args[6], the delay (s)",
                  one && g_cmds[0].args.size() > 6 ? g_cmds[0].args[6] : -1.0, 0.002, 0.0);
        g_fake_status[0] = 42.0; g_fake_status[1] = 2.0; g_fake_status[2] = 5.0; g_fake_status[3] = 0.0;
        g_fake_reply = "Averaging the inputs.";
        g_sent.clear();
        fra_poll_once_for_check();
        bool external_kind = false, align_kind = false;
        for (const auto& s : g_sent) {
            if (s.second.find("\"type\":\"fra_status\"") == std::string::npos) continue;
            external_kind = external_kind || s.second.find("\"kind\":\"external\"") != std::string::npos;
            align_kind = align_kind || s.second.find("\"kind\":\"align\"") != std::string::npos;
        }
        check_bool("external: the free run's status, total 0, reads as external", external_kind, true);
        check_bool("external: and not as an alignment's", align_kind, false);

        Result syn_x = {};
        syn_x.number = 1;
        syn_x.h.kind = RES_XRESPONSE;
        syn_x.h.channels = kXRows;
        syn_x.h.points = 3;
        syn_x.h.sample_rate = 48000.0;
        syn_x.h.flags = RESF_PARTIAL;
        XResponseResultInfo xinfo = {};
        xinfo.run_id = 42;
        xinfo.segments = 10;
        xinfo.rejected = 1;
        xinfo.breaks = 2;
        xinfo.equivalent = 10.0 / 1.05;
        xinfo.delay_frames = 96.0;
        xinfo.nfft = 8192;
        xinfo.hop = 4096;
        xinfo.mode = 1;
        xinfo.response_channel = 0;
        xinfo.reference_channel = 1;
        xinfo.first_bin = 4;
        xinfo.low_hz = 20.0f;
        xinfo.high_hz = 20000.0f;
        std::memcpy(syn_x.raw_header + 152, &xinfo, sizeof(xinfo));
        const std::vector<float> xv = {23.4375f, 29.296875f, 35.15625f,  // the bins' frequencies
                                       -6.0f, -6.1f, -6.2f,  0.0f, -1.0f, -2.0f,  // H1
                                       -5.9f, -6.0f, -6.1f,  0.0f, -1.0f, -2.0f,  // H2
                                       0.99f, 0.98f, 0.97f,                         // the coherence
                                       29.75f, 26.75f, 25.0f};                      // the SNR (dB)
        syn_x.values.resize(xv.size() * sizeof(float));
        std::memcpy(syn_x.values.data(), xv.data(), syn_x.values.size());
        g_fake_status[1] = 3.0;  // complete: the run's last result goes out whatever the throttle
        g_fake_reply = "Averaging stopped.";
        fra_set_test_xresult(&syn_x);
        fra_poll_once_for_check();
        yyjson_doc* xd = yyjson_read(fra_result_json().data(), fra_result_json().size(), 0);
        yyjson_val* xr = xd ? yyjson_doc_get_root(xd) : nullptr;
        const auto rows = arr_2d(xr ? yyjson_obj_get(xr, "rows") : nullptr);
        yyjson_val* ext = xr ? yyjson_obj_get(xr, "external") : nullptr;
        const auto ext_num = [ext](const char* key) {
            yyjson_val* v = ext ? yyjson_obj_get(ext, key) : nullptr;
            return v && yyjson_is_num(v) ? yyjson_get_num(v) : kNaN;
        };
        check_num("external result: fifteen rows, as a stepped run's", static_cast<double>(rows.size()), 15.0, 0.0);
        if (rows.size() == 15) {
            check_vec("external result: row 0, the bins' frequencies", rows[0], {23.4375, 29.296875, 35.15625}, 0.0);
            check_vec("external result: row 3, H2's gain", rows[3], {-5.9f, -6.0f, -6.1f}, 1e-6);
            check_vec("external result: row 5, the coherence", rows[5], {0.99f, 0.98f, 0.97f}, 1e-6);
            check_vec("external result: row 10, the SNR", rows[10], {29.75, 26.75, 25.0}, 0.0);
            check_vec("external result: row 6, no distortion (null)", rows[6], {kNaN, kNaN, kNaN}, 0.0);
            check_vec("external result: row 13, no H_r (null)", rows[13], {kNaN, kNaN, kNaN}, 0.0);
        }
        check_str("external result: method", xr ? std::string(yyjson_get_str(yyjson_obj_get(xr, "method"))) : "",
                  "stepped");
        check_num("external result: no output (-1)", xr ? yyjson_get_num(yyjson_obj_get(xr, "output")) : kNaN, -1.0,
                  0.0);
        check_num("external result: the reference input", xr ? yyjson_get_num(yyjson_obj_get(xr, "reference")) : kNaN,
                  1.0, 0.0);
        check_num("external result: mode 1, running free", ext_num("mode"), 1.0, 0.0);
        check_num("external result: segments", ext_num("segments"), 10.0, 0.0);
        check_num("external result: equivalent count", ext_num("equivalent"), 10.0 / 1.05, 1e-12);
        check_num("external result: rejected", ext_num("rejected"), 1.0, 0.0);
        check_num("external result: breaks", ext_num("breaks"), 2.0, 0.0);
        check_num("external result: the delay, 96 frames at 48 kHz (s)", ext_num("delay_s"), 0.002, 1e-15);
        check_num("external result: the bins' spacing (Hz)", ext_num("bin_hz"), 48000.0 / 8192.0, 1e-12);
        check_bool("external result: partial, as published",
                   xr && yyjson_is_true(yyjson_obj_get(xr, "partial")), true);
        if (xd) yyjson_doc_free(xd);

        g_cmds.clear();
        g_sent.clear();
        handle_json(R"({"type":"fra","action":"start","method":"impulse","low_hz":20,"high_hz":2000,"dbfs":0,"sweep_s":10,"tail_s":1,"trigger_level":0.1,"excitation":6,"order":15,"output":0,"response":0,"reference":1,"hits":5,"tau_w_s":0.25})");
        const bool hit = g_cmds.size() == 1 && g_cmds[0].code == CMD_FRA_SWEEP_START;
        check_bool("external, External trigger with no output: one code 73", hit, true);
        check_num("external, External trigger: the hits in iargs[0] bits 37 to 52",
                  hit ? static_cast<double>((g_cmds[0].iargs[0] >> 37) & 0xFFFF) : -1.0, 5.0, 0.0);
        check_num("external, External trigger: args[7], the window's time constant (s)",
                  hit && g_cmds[0].args.size() > 7 ? g_cmds[0].args[7] : -1.0, 0.25, 0.0);
        check_num("external, External trigger: iargs[1], no outputs",
                  hit ? static_cast<double>(g_cmds[0].iargs[1]) : -1.0, 0.0, 0.0);
        g_cmds.clear();
        g_sent.clear();
        handle_json(R"({"type":"fra","action":"start","method":"impulse","low_hz":20,"high_hz":2000,"dbfs":-18,"sweep_s":2,"tail_s":1,"trigger_level":0.1,"excitation":0,"order":15,"output":0,"response":0,"reference":-1})");
        check_num("external, a log sweep with no output: refused, no command", static_cast<double>(g_cmds.size()), 0.0,
                  0.0);
        check_bool("external, a log sweep with no output: the reply names the cause",
                   !g_sent.empty() && g_sent.back().second.find("No output is ticked") != std::string::npos, true);
        gen_set_fra_outputs_mask(1);
        g_fake_status[0] = 7.0; g_fake_status[1] = 3.0; g_fake_status[2] = 3.0; g_fake_status[3] = 3.0;
        g_fake_reply = "Measurement complete.";
    }

    gw_unlock();
    yyjson_doc_free(doc);
    std::printf("%d checks, %d failed\n", g_count, g_failed);
    return g_failed ? 1 : 0;
}
