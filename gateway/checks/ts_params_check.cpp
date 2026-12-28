// Unit checks for loudspeaker Thiele-Small parameter extraction (src/ts_params.h, src/ts_params.cpp).
//
// Tests synthetic drivers generated directly from the physical electromechanical model:
//   1. Free-air 6.5" woofer (pure L_e): complex model fit (fixed R_e & auto-fitted R_e) and 3-point method,
//      including high-frequency inductive rise where |Z(20 kHz)| > Z_max(f_s).
//   2. Added-mass method (Tier 2): exact recovery of M_ms, C_ms, R_ms, V_as, Bl, eta_0, SPL (1 W & 2.83 V), EBP.
//   3. Closed-box method (Tier 2) WITH added air-load mass in the box (verifying f_c*Q_ec/(f_s*Q_es) - 1 cancels air load).
//   4. LR-2 eddy-current lossy voice-coil driver (R_2 || L_2): verifies LR-2 fit beats plain L_e and recovers Q_ms/Q_es.
//   5. Coarse 31-point log sweep (20 Hz..20 kHz) where f_s sits halfway between grid points, plus synthetic measurement noise.
//   6. CSV export format & edge-case refusals (flat resistor, too few points, inverted added-mass/box f_s', missing Sd).
#include <cmath>
#include <cstdio>
#include <limits>
#include <string>
#include <vector>

#include "gw.h"
#include "impedance.h"
#include "ts_params.h"

static constexpr double kPi = 3.14159265358979323846;
static int g_count = 0, g_failed = 0;

static void check_rel(const std::string& name, double val, double ref, double rel_tol) {
    ++g_count;
    const double err = (std::isfinite(val) && std::isfinite(ref))
                           ? std::fabs(val - ref) / (std::fabs(ref) + 1e-12)
                           : std::numeric_limits<double>::infinity();
    const bool ok = err <= rel_tol;
    if (!ok) ++g_failed;
    std::printf("%s %s: value %.6g, ref %.6g, rel_err %.2e, tol %.1e\n", ok ? "ok  " : "FAIL", name.c_str(), val, ref,
                err, rel_tol);
}

static void check_abs(const std::string& name, double val, double ref, double abs_tol) {
    ++g_count;
    const double err = (std::isfinite(val) && std::isfinite(ref))
                           ? std::fabs(val - ref)
                           : std::numeric_limits<double>::infinity();
    const bool ok = err <= abs_tol;
    if (!ok) ++g_failed;
    std::printf("%s %s: value %.6g, ref %.6g, abs_err %.2e, tol %.1e\n", ok ? "ok  " : "FAIL", name.c_str(), val, ref,
                err, abs_tol);
}

static void check_bool(const std::string& name, bool val, bool ref) {
    ++g_count;
    const bool ok = (val == ref);
    if (!ok) ++g_failed;
    std::printf("%s %s: value %d, ref %d\n", ok ? "ok  " : "FAIL", name.c_str(), val ? 1 : 0, ref ? 1 : 0);
}

struct DriverSpec {
    double re;       // ohm
    double mms_kg;   // kg
    double cms;      // m/N
    double rms;      // kg/s
    double bl;       // T*m
    double sd_m2;    // m^2
    double le_h;     // H
    double l2_h;     // H
    double r2_ohm;   // ohm
};

static TsSweep synth_sweep(const DriverSpec& d, double f_lo, double f_hi, int n, double m_add_kg = 0.0,
                           double vb_m3 = 0.0, double extra_box_mass_kg = 0.0, double noise_rel = 0.0) {
    const double m_eff = d.mms_kg + m_add_kg + extra_box_mass_kg;
    const double vas_m3 = kTsAirDensity * kTsSoundSpeed * kTsSoundSpeed * d.sd_m2 * d.sd_m2 * d.cms;
    const double alpha = (vb_m3 > 0.0) ? (vas_m3 / vb_m3) : 0.0;
    const double c_eff = d.cms / (1.0 + alpha);
    const double ws = 1.0 / std::sqrt(m_eff * c_eff);
    const double fs = ws / (2.0 * kPi);
    const double qms = (ws * m_eff) / d.rms;
    const double qes = (ws * m_eff * d.re) / (d.bl * d.bl);
    const double res_ohm = d.re * qms / qes;

    TsSweep sw;
    sw.f.resize(static_cast<size_t>(n));
    sw.z.resize(static_cast<size_t>(n));
    sw.flags.assign(static_cast<size_t>(n), 0);
    const double l0 = std::log(f_lo), l1 = std::log(f_hi);
    uint32_t rng = 0x12345678u;
    auto rand_sym = [&]() {
        rng = rng * 1664525u + 1013904223u;
        return (static_cast<double>(rng & 0xFFFFu) / 32767.5) - 1.0;
    };
    for (int i = 0; i < n; ++i) {
        const double t = (n > 1) ? static_cast<double>(i) / static_cast<double>(n - 1) : 0.0;
        const double f = std::exp(l0 + t * (l1 - l0));
        Cx z = ts_model_z(f, d.re, fs, qms, res_ohm, d.le_h, d.l2_h, d.r2_ohm);
        if (noise_rel > 0.0) {
            const double mag = cabs(z);
            z.re += mag * noise_rel * rand_sym();
            z.im += mag * noise_rel * rand_sym();
        }
        sw.f[static_cast<size_t>(i)] = f;
        sw.z[static_cast<size_t>(i)] = z;
    }
    return sw;
}

int main() {
    // Classic 6.5" woofer: Re=6.2 ohm, Mms=18 g, Cms=0.80 mm/N, Rms=0.85 kg/s, Bl=7.2 T*m, Dd=132 mm, Le=1.8 mH
    // Note: at 20 kHz, w*Le = 226 ohm >> Zmax (~67 ohm) — tests inductive peak rejection!
    DriverSpec drv{};
    drv.re = 6.2;
    drv.mms_kg = 0.018;
    drv.cms = 0.80e-3;
    drv.rms = 0.85;
    drv.bl = 7.2;
    const double dd_mm = 132.0;
    drv.sd_m2 = 0.25 * kPi * (dd_mm * 1e-3) * (dd_mm * 1e-3);
    drv.le_h = 1.8e-3;
    drv.l2_h = 0.0;
    drv.r2_ohm = 0.0;

    const double ws = 1.0 / std::sqrt(drv.mms_kg * drv.cms);
    const double fs_true = ws / (2.0 * kPi);
    const double qms_true = (ws * drv.mms_kg) / drv.rms;
    const double qes_true = (ws * drv.mms_kg * drv.re) / (drv.bl * drv.bl);
    const double qts_true = (qms_true * qes_true) / (qms_true + qes_true);
    const double vas_l_true = kTsAirDensity * kTsSoundSpeed * kTsSoundSpeed * drv.sd_m2 * drv.sd_m2 * drv.cms * 1e3;
    const double eta0_true = (4.0 * kPi * kPi * fs_true * fs_true * fs_true * (vas_l_true * 1e-3)) /
                             (kTsSoundSpeed * kTsSoundSpeed * kTsSoundSpeed * qes_true);
    const double spl1w_true =
        10.0 * std::log10((kTsAirDensity * kTsSoundSpeed * eta0_true) / (2.0 * kPi * kTsRefPressure * kTsRefPressure));
    // + 20 log10(2.83 / sqrt(R_e)), LIMP manual v1.9.8, Table 5.1, p. 32, written out
    const double spl283_true = spl1w_true + 20.0 * std::log10(2.83 / std::sqrt(drv.re));

    std::printf("--- 1. Free-air 6.5\" woofer (|Z(20 kHz)| = 226 ohm > Zmax)\n");
    TsSweep free_sw = synth_sweep(drv, 10.0, 20000.0, 81);
    {
        TsConfig cfg;
        cfg.method = "free";
        cfg.fit_mode = "model";
        cfg.re_ohm = drv.re;
        TsResult r = ts_compute(cfg, &free_sw, nullptr);
        check_bool("free model ok", r.ok, true);
        check_bool("free tier == 1", r.tier == 1, true);
        check_rel("free model fs", r.free_fit.fs_hz, fs_true, 1e-5);
        check_rel("free model Qms", r.free_fit.qms, qms_true, 1e-4);
        check_rel("free model Qes", r.free_fit.qes, qes_true, 1e-4);
        check_rel("free model Qts", r.free_fit.qts, qts_true, 1e-4);
        check_rel("free model Le", r.free_fit.le_mh, drv.le_h * 1e3, 1e-4);
        check_rel("free model Le_1k", r.free_fit.le_1k_mh, drv.le_h * 1e3, 5e-2);
        check_rel("free model Le_10k", r.free_fit.le_10k_mh, drv.le_h * 1e3, 5e-3);
        check_rel("free model EBP", r.ebp_hz, fs_true / qes_true, 1e-4);
        check_abs("free model rms_err_pct", r.free_fit.rms_error_pct, 0.0, 1e-3);
        check_bool("free model overlay populated", r.free_fit.fit_f.size() >= 160, true);
    }

    // Auto-fitted R_e (user leaves R_e blank)
    {
        TsConfig cfg;
        cfg.method = "free";
        cfg.fit_mode = "model";
        cfg.re_ohm = 0.0;
        TsResult r = ts_compute(cfg, &free_sw, nullptr);
        check_bool("free auto-Re ok", r.ok, true);
        check_bool("free auto-Re source == fitted", r.free_fit.re_source == "fitted", true);
        check_rel("free auto-Re Re", r.free_fit.re_ohm, drv.re, 1e-4);
        check_rel("free auto-Re fs", r.free_fit.fs_hz, fs_true, 1e-4);
        check_rel("free auto-Re Qts", r.free_fit.qts, qts_true, 1e-4);
    }

    // Classic 3-point method
    {
        TsConfig cfg;
        cfg.method = "free";
        cfg.fit_mode = "three_point";
        cfg.re_ohm = drv.re;
        TsResult r = ts_compute(cfg, &free_sw, nullptr);
        check_bool("free 3pt ok", r.ok, true);
        check_bool("free 3pt fit_used == three_point", r.free_fit.fit_used == "three_point", true);
        check_rel("free 3pt fs", r.free_fit.fs_hz, fs_true, 5e-3);
        check_rel("free 3pt Qms", r.free_fit.qms, qms_true, 2e-2);
        check_rel("free 3pt Qes", r.free_fit.qes, qes_true, 2e-2);
        check_rel("free 3pt Qts", r.free_fit.qts, qts_true, 2e-2);
    }

    std::printf("--- 2. Added-mass method (M_add = 20 g)\n");
    {
        const double m_add_g = 20.0;
        TsSweep mass_sw = synth_sweep(drv, 10.0, 20000.0, 81, m_add_g * 1e-3);
        TsConfig cfg;
        cfg.method = "mass";
        cfg.fit_mode = "model";
        cfg.re_ohm = drv.re;
        cfg.diameter_mm = dd_mm;
        cfg.added_mass_g = m_add_g;
        TsResult r = ts_compute(cfg, &free_sw, &mass_sw);
        check_bool("mass ok", r.ok, true);
        check_bool("mass tier == 2", r.tier == 2, true);
        check_rel("mass Sd (cm^2)", r.sd_cm2, drv.sd_m2 * 1e4, 1e-6);
        check_rel("mass Mms (g)", r.mms_g, drv.mms_kg * 1e3, 1e-4);
        check_rel("mass Cms (mm/N)", r.cms_mm_per_n, drv.cms * 1e3, 1e-4);
        check_rel("mass Rms (kg/s)", r.rms_kg_per_s, drv.rms, 1e-4);
        check_rel("mass Vas (L)", r.vas_l, vas_l_true, 1e-4);
        check_rel("mass Bl (T*m)", r.bl_tm, drv.bl, 1e-4);
        check_rel("mass eta0 (%)", r.eta0_pct, eta0_true * 100.0, 1e-4);
        check_abs("mass SPL 1W (dB)", r.spl_1w_db, spl1w_true, 1e-3);
        check_abs("mass SPL 2.83V (dB)", r.spl_283v_db, spl283_true, 1e-3);
        check_abs("mass compliance_shift (%)", r.compliance_shift_pct, 0.0, 1e-2);
    }

    std::printf("--- 3. Closed-box method (Vb = 15 L, with +1.5 g air-load mass)\n");
    {
        const double vb_l = 15.0;
        TsSweep box_sw = synth_sweep(drv, 10.0, 20000.0, 81, 0.0, vb_l * 1e-3, 0.0015);
        TsConfig cfg;
        cfg.method = "box";
        cfg.fit_mode = "model";
        cfg.re_ohm = drv.re;
        cfg.sd_cm2 = drv.sd_m2 * 1e4;
        cfg.box_volume_l = vb_l;
        TsResult r = ts_compute(cfg, &free_sw, &box_sw);
        check_bool("box ok", r.ok, true);
        check_bool("box tier == 2", r.tier == 2, true);
        check_rel("box Vas (L) cancels air mass", r.vas_l, vas_l_true, 1e-4);
        check_rel("box Mms (g)", r.mms_g, drv.mms_kg * 1e3, 1e-4);
        check_rel("box Cms (mm/N)", r.cms_mm_per_n, drv.cms * 1e3, 1e-4);
        check_rel("box Bl (T*m)", r.bl_tm, drv.bl, 1e-4);
        check_abs("box SPL 1W (dB)", r.spl_1w_db, spl1w_true, 1e-3);
    }

    std::printf("--- 4. LR-2 eddy-current lossy voice-coil driver\n");
    {
        DriverSpec lr2 = drv;
        lr2.le_h = 0.45e-3;
        lr2.l2_h = 0.85e-3;
        lr2.r2_ohm = 9.5;
        TsSweep sw_lr2 = synth_sweep(lr2, 15.0, 20000.0, 61);
        TsConfig cfg;
        cfg.method = "free";
        cfg.fit_mode = "model";
        cfg.re_ohm = lr2.re;
        TsResult r = ts_compute(cfg, &sw_lr2, nullptr);
        check_bool("LR-2 ok", r.ok, true);
        check_bool("LR-2 branch accepted", r.free_fit.used_lr2, true);
        check_rel("LR-2 fs", r.free_fit.fs_hz, fs_true, 1e-4);
        check_rel("LR-2 Qms", r.free_fit.qms, qms_true, 1e-3);
        check_rel("LR-2 Qes", r.free_fit.qes, qes_true, 1e-3);
        check_rel("LR-2 Le", r.free_fit.le_mh, lr2.le_h * 1e3, 5e-3);
        check_rel("LR-2 L2", r.free_fit.l2_mh, lr2.l2_h * 1e3, 5e-3);
        check_rel("LR-2 R2", r.free_fit.r2_ohm, lr2.r2_ohm, 5e-3);
        check_abs("LR-2 rms_err_pct", r.free_fit.rms_error_pct, 0.0, 5e-3);
    }

    std::printf("--- 5. Coarse 31-point sweep (20 Hz..20 kHz) with 0.5%% noise\n");
    {
        TsSweep coarse_free = synth_sweep(drv, 20.0, 20000.0, 31, 0.0, 0.0, 0.0, 0.005);
        TsSweep coarse_mass = synth_sweep(drv, 20.0, 20000.0, 31, 0.015, 0.0, 0.0, 0.005);
        TsConfig cfg;
        cfg.method = "mass";
        cfg.fit_mode = "model";
        cfg.re_ohm = drv.re;
        cfg.diameter_mm = dd_mm;
        cfg.added_mass_g = 15.0;
        TsResult r = ts_compute(cfg, &coarse_free, &coarse_mass);
        check_bool("coarse noisy ok", r.ok, true);
        check_bool("coarse noisy tier == 2", r.tier == 2, true);
        check_rel("coarse noisy fs", r.free_fit.fs_hz, fs_true, 5e-3);
        check_rel("coarse noisy Qts", r.free_fit.qts, qts_true, 1.5e-2);
        check_rel("coarse noisy Mms", r.mms_g, drv.mms_kg * 1e3, 3e-2);
        check_rel("coarse noisy Vas", r.vas_l, vas_l_true, 3e-2);
        check_rel("coarse noisy Bl", r.bl_tm, drv.bl, 2e-2);

        // Verify CSV contains key fields
        std::string csv = ts_csv_text(cfg, r, "synthetic check");
        check_bool("CSV has Re row", csv.find("Re,") != std::string::npos, true);
        check_bool("CSV has Vas row", csv.find("Vas,") != std::string::npos, true);
        check_bool("CSV has SPL_2.83V_1m row", csv.find("SPL_2.83V_1m,") != std::string::npos, true);
    }

    std::printf("--- 6. Edge cases and refusals\n");
    {
        // Flat 8 ohm resistor -> must refuse (no resonance peak)
        TsSweep flat;
        for (int i = 0; i < 21; ++i) {
            flat.f.push_back(20.0 * std::pow(1000.0, i / 20.0));
            flat.z.push_back(Cx{8.0, 0.0});
        }
        TsConfig cfg;
        TsResult r = ts_compute(cfg, &flat, nullptr);
        check_bool("flat resistor refused", r.ok, false);

        // Too few points -> must refuse
        TsSweep tiny;
        tiny.f = {20.0, 50.0, 100.0};
        tiny.z = {Cx{8.0, 1.0}, Cx{40.0, 0.0}, Cx{8.0, -1.0}};
        TsResult r_tiny = ts_compute(cfg, &tiny, nullptr);
        check_bool("too few points refused", r_tiny.ok, false);

        // Inverted added-mass sweep (higher f_s' instead of lower) -> Tier 1 only + warning
        TsSweep box_sw = synth_sweep(drv, 10.0, 20000.0, 51, 0.0, 0.015);
        cfg.method = "mass";
        cfg.re_ohm = drv.re;
        cfg.added_mass_g = 20.0;
        TsResult r_inv = ts_compute(cfg, &free_sw, &box_sw);
        check_bool("inverted mass keeps Tier 1 ok", r_inv.ok && r_inv.tier == 1, true);
        check_bool("inverted mass emits warning", !r_inv.warnings.empty(), true);

        // Added-mass without Sd -> Tier 2 with Mms/Bl computed, Vas NaN + warning
        TsSweep mass_sw = synth_sweep(drv, 10.0, 20000.0, 51, 0.020);
        cfg.diameter_mm = 0.0;
        cfg.sd_cm2 = 0.0;
        TsResult r_nosd = ts_compute(cfg, &free_sw, &mass_sw);
        check_bool("mass without Sd reaches Tier 2", r_nosd.ok && r_nosd.tier == 2, true);
        check_rel("mass without Sd still computes Mms", r_nosd.mms_g, drv.mms_kg * 1e3, 1e-3);
        check_rel("mass without Sd still computes Bl", r_nosd.bl_tm, drv.bl, 1e-3);
        check_bool("mass without Sd leaves Vas NaN", std::isnan(r_nosd.vas_l), true);
    }

    std::printf("--- 7. Gateway impedance_ts WebSocket & CSV integration\n");
    {
        gw_init(30.0);
        gw_lock();
        auto send_ts_msg = [](const std::string& body) {
            Msg m;
            if (msg_parse(body.data(), body.size(), &m)) {
                m.page = 1;
                gw_handle("impedance_ts", &m);
                msg_free(&m);
            }
        };
        auto send_imp_msg = [](const std::string& body) {
            Msg m;
            if (msg_parse(body.data(), body.size(), &m)) {
                m.page = 1;
                gw_handle("impedance", &m);
                msg_free(&m);
            }
        };
        // Refusal before any device sweep
        send_ts_msg(R"({"type":"impedance_ts","action":"capture_free"})");
        {
            std::string txt = impedance_ts_text();
            yyjson_doc* doc = yyjson_read(txt.data(), txt.size(), 0);
            yyjson_val* root = doc ? yyjson_doc_get_root(doc) : nullptr;
            yyjson_val* lvl = root ? yyjson_obj_get(root, "level") : nullptr;
            check_bool("gw capture_free without sweep returns error level",
                       lvl && yyjson_is_str(lvl) && std::string(yyjson_get_str(lvl)) == "error", true);
            if (doc) yyjson_doc_free(doc);
        }
        std::string csv_none;
        check_bool("gw ts.csv false before valid fit", impedance_ts_csv(&csv_none), false);

        // Inject synthetic device sweeps via impedance_on_fra_result (series mode, R = 10 ohm: H = Z / (R + Z))
        static int gw_run = 100;
        gw_set_command_hook([](uint32_t, uint32_t, const std::vector<double>&, const std::vector<int64_t>&,
                               const char*, CmdResult* out) {
            out->status = CS_DONE;
            out->result_code = 0;
            out->results[0] = ++gw_run;
            out->results[1] = 41.0;
            std::snprintf(out->reply, sizeof(out->reply), "ok");
        });
        send_imp_msg(R"({"type":"impedance","action":"settings","mode":"series","r":{"ohm":10,"extra":"none","c_pf":0,"l_nh":0}})");
        auto feed_sweep = [&](const TsSweep& sw) {
            send_imp_msg(R"({"type":"impedance","action":"measure","role":"device"})");
            const size_t n = sw.f.size();
            std::vector<RVec> rows(10, RVec(n, 0.0));
            for (size_t i = 0; i < n; ++i) {
                // Series divider without calibration: H = Z / (10 + Z)
                const Cx h = sw.z[i] / (cx(10.0) + sw.z[i]);
                rows[0][i] = sw.f[i];
                rows[1][i] = 20.0 * std::log10(cabs(h));
                rows[2][i] = std::atan2(h.im, h.re) * (180.0 / kPi);
                rows[5][i] = 1.0;
            }
            impedance_on_fra_result(gw_run, rows, 0, 1);
        };

        feed_sweep(free_sw);
        send_ts_msg(R"({"type":"impedance_ts","action":"capture_free"})");
        TsSweep mass_sw = synth_sweep(drv, 10.0, 20000.0, 81, 0.020);
        feed_sweep(mass_sw);
        send_ts_msg(R"({"type":"impedance_ts","action":"capture_loaded"})");
        send_ts_msg(R"({"type":"impedance_ts","action":"settings","method":"mass","fit_mode":"model","re_ohm":6.2,"diameter_mm":132,"added_mass_g":20})");

        {
            std::string txt = impedance_ts_text();
            yyjson_doc* doc = yyjson_read(txt.data(), txt.size(), 0);
            yyjson_val* root = doc ? yyjson_doc_get_root(doc) : nullptr;
            yyjson_val* res = root ? yyjson_obj_get(root, "result") : nullptr;
            check_bool("gw impedance_ts has result object", res && yyjson_is_obj(res), true);
            if (res && yyjson_is_obj(res)) {
                auto getd = [&](const char* k) {
                    yyjson_val* v = yyjson_obj_get(res, k);
                    return (v && yyjson_is_num(v)) ? yyjson_get_num(v) : std::numeric_limits<double>::quiet_NaN();
                };
                check_rel("gw ts fs_hz", getd("fs_hz"), fs_true, 1e-3);
                check_rel("gw ts Mms (g)", getd("mms_g"), drv.mms_kg * 1e3, 2e-3);
                check_rel("gw ts Vas (L)", getd("vas_l"), vas_l_true, 2e-3);
                check_rel("gw ts Bl (T*m)", getd("bl_tm"), drv.bl, 2e-3);
            }
            if (doc) yyjson_doc_free(doc);
        }
        std::string csv_ok;
        check_bool("gw ts.csv succeeds after fit", impedance_ts_csv(&csv_ok), true);
        check_bool("gw ts.csv includes Mms", csv_ok.find("Mms,") != std::string::npos, true);

        gw_set_command_hook(nullptr);
        gw_unlock();
    }

    std::printf("\n%d checks, %d failed\n", g_count, g_failed);
    return g_failed ? 1 : 0;
}
