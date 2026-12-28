// Loudspeaker Thiele-Small parameter extraction from calibrated complex impedance sweeps Z(f)
// (notes/framework/framework_plan.md, Section 49; interfaces.md, Section 13.2).
//
// Pure math on calibrated impedance sweeps from the Impedance page:
//   - Single-sweep resonance extraction (Tier 1): classic 3-point algebraic method (f_s, Z_max, f_1, f_2 at
//     sqrt(R_e * Z_max), Q_ms, Q_es, Q_ts, L_e at 1 kHz / 10 kHz) and complex nonlinear least-squares model fit
//     (LR-2 voice-coil inductance model with R_e, f_s, Q_ms, R_es, L_e, R_2, L_2 via lsq_trf).
//   - Two-sweep mechanical & motor extraction (Tier 2): added-mass method (M_add) or closed-box method (V_b),
//     producing M_ms, C_ms, R_ms, V_as, Bl, eta_0, SPL (1 W / 2.83 V at 1 m), and EBP.
#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "impedance_calc.h"

// Standard dry air at 20 degC, 1 atm (matching LIMP / REW).
constexpr double kTsAirDensity = 1.204;   // rho_0 (kg/m^3)
constexpr double kTsSoundSpeed = 343.2;   // c_0 (m/s)
constexpr double kTsRefPressure = 20e-6;  // p_ref = 20 uPa

// One calibrated impedance sweep snapshot (frequencies in Hz, complex Z in ohm, optional impedance flags).
struct TsSweep {
    RVec f;
    CVec z;
    std::vector<int64_t> flags;
    int64_t run = 0;
    double measured_at = 0.0;
    std::string imported;  // the name of the ZMA file it was imported from (framework_plan.md, Section 169), "" if swept
};

// User settings for Thiele-Small extraction. NaN (or <= 0) means "unset / auto".
struct TsConfig {
    std::string method = "free";      // "free" | "mass" | "box"
    std::string fit_mode = "model";   // "model" | "three_point"
    double re_ohm = 0.0;              // <= 0 or NaN -> auto-fit / estimate from sweep
    double diameter_mm = 0.0;         // effective cone diameter D_d (mm); used when sd_cm2 <= 0
    double sd_cm2 = 0.0;              // effective piston area S_d (cm^2); overrides diameter_mm when > 0
    double added_mass_g = 0.0;        // added mass M_add (g) for method == "mass"
    double box_volume_l = 0.0;        // test enclosure net internal volume V_b (L) for method == "box"
    double air_density = kTsAirDensity;
    double sound_speed = kTsSoundSpeed;
};

// Extracted parameters from a single impedance sweep.
struct TsSweepFit {
    bool ok = false;
    std::string error;
    std::string fit_used;    // "model" | "three_point"
    std::string re_source;   // "entered" | "fitted" | "estimated"
    bool used_lr2 = false;   // true when the LR-2 eddy-current branch (R2 || L2) was fitted

    double re_ohm = 0.0;
    double fs_hz = 0.0;
    double zmax_ohm = 0.0;
    double r0 = 0.0;         // Z_max / R_e
    double f1_hz = 0.0;      // lower sqrt(R_e * Z_max) crossing (Hz), NaN if unavailable
    double f2_hz = 0.0;      // upper sqrt(R_e * Z_max) crossing (Hz), NaN if unavailable
    double qms = 0.0;
    double qes = 0.0;
    double qts = 0.0;
    double res_ohm = 0.0;    // motional resistance R_es = R_e * Q_ms / Q_es
    double le_mh = 0.0;      // voice-coil inductance L_e (mH): fitted L_e (+ L_2 at low f) or 1 kHz estimate
    double le_1k_mh = 0.0;   // Im(Z(1 kHz)) / (2*pi*1000) in mH, NaN if 1 kHz unavailable
    double le_10k_mh = 0.0;  // Im(Z(10 kHz)) / (2*pi*10000) in mH, NaN if 10 kHz unavailable
    double r2_ohm = 0.0;     // LR-2 parallel eddy-current resistance (ohm), NaN if not used
    double l2_mh = 0.0;      // LR-2 parallel eddy-current inductance (mH), NaN if not used
    double rms_error_pct = 0.0;  // relative complex RMS fit residual (%)

    // Evaluated model curve on a dense frequency grid (or at measured points for 3-point) for plot overlay.
    RVec fit_f;
    CVec fit_z;

    std::vector<std::string> warnings;
};

// Full Thiele-Small computation result (Tier 1 free-air + optional Tier 2 electromechanical).
struct TsResult {
    bool ok = false;
    int tier = 0;            // 0 = none/error, 1 = free-air only, 2 = full electromechanical
    std::string method_used; // "free" | "mass" | "box"
    std::string error;

    TsSweepFit free_fit;
    bool has_loaded = false;
    TsSweepFit loaded_fit;

    double sd_cm2 = 0.0;              // resolved effective piston area (cm^2), NaN if unknown
    double ebp_hz = 0.0;              // f_s / Q_es (Hz)
    double compliance_shift_pct = 0.0;// 100 * (f_s' * Q_es' / (f_s * Q_es) - 1) in added-mass mode, NaN otherwise

    // Tier 2 mechanical / motor / acoustic parameters (NaN when not computed).
    double mms_g = 0.0;
    double cms_mm_per_n = 0.0;
    double rms_kg_per_s = 0.0;
    double vas_l = 0.0;
    double bl_tm = 0.0;
    double eta0_pct = 0.0;
    double spl_1w_db = 0.0;
    double spl_283v_db = 0.0;

    std::vector<std::string> warnings;
};

// Evaluate the LR-2 loudspeaker complex impedance model at frequency f_hz:
//   Z(jw) = R_e + jw L_e + (jw L_2 R_2) / (R_2 + jw L_2) + R_es / (1 + j Q_ms (f/f_s - f_s/f))
// Set l2_h <= 0 or r2_ohm <= 0 to disable the LR-2 eddy-current branch.
Cx ts_model_z(double f_hz, double re_ohm, double fs_hz, double qms, double res_ohm, double le_h,
              double l2_h = 0.0, double r2_ohm = 0.0);

// Resolve effective piston area S_d in cm^2 from TsConfig (NaN if neither sd_cm2 nor diameter_mm is positive).
double ts_effective_sd_cm2(const TsConfig& cfg);

// Analyze a single impedance sweep (fixed_re_ohm > 0 holds R_e fixed; <= 0 estimates/fits R_e).
TsSweepFit ts_analyze_sweep(const TsSweep& sweep, double fixed_re_ohm, bool use_model_fit);

// Compute Tier 1 (free-air) and, when configured and supplied, Tier 2 (added-mass or closed-box) T/S parameters.
TsResult ts_compute(const TsConfig& cfg, const TsSweep* free_sweep, const TsSweep* loaded_sweep);

// Format a TsResult (and its inputs/warnings) as a CSV file body.
std::string ts_csv_text(const TsConfig& cfg, const TsResult& res, const std::string& header_note = "");
