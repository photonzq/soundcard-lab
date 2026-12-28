// Loudspeaker Thiele-Small parameter extraction from calibrated complex impedance sweeps Z(f)
// (notes/framework/framework_plan.md, Section 49; interfaces.md, Section 13.2).
//
// Pure math on calibrated impedance sweeps from the Impedance page:
//   - Single-sweep resonance extraction (Tier 1): classic 3-point algebraic method (f_s, Z_max, f_1, f_2 at
//     sqrt(R_e * Z_max), Q_ms, Q_es, Q_ts, L_e at 1 kHz / 10 kHz) and complex nonlinear least-squares model fit
//     (LR-2 voice-coil inductance model with R_e, f_s, Q_ms, R_es, L_e, R_2, L_2 via lsq_trf).
//   - Two-sweep mechanical & motor extraction (Tier 2): added-mass method (M_add) or closed-box method (V_b),
//     producing M_ms, C_ms, R_ms, V_as, Bl, eta_0, SPL (1 W / 2.83 V at 1 m), and EBP.
//
// The readable source for every formula here is the manual of ARTA's impedance program: I. Mateljan, "LIMP: Program
// for Loudspeaker Impedance Measurement, User Manual", version 1.9.8, December 2024 (plan reference [M4]; copy at
// notes/framework/sources/distortion/limp_manual/LIMP-user-manual.pdf;
// https://www.artalabs.hr/download/LIMP-user-manual.pdf), Chapter 5 (printed page numbers): Table 5.1, p. 32 (the
// definitions of f_s, Q_ms, Q_es, Q_ts, V_as, eta_0 and the
// sensitivities, which it credits to Thiele and Small), Fig. 5.1, p. 32 (the low-frequency circuit R_E, L_CES, R_ES,
// C_MES, and the "L2R" voice-coil model L_E + (L_2 || R_2) that this code calls LR-2), Section 5.2.2, pp. 34-35 (the
// classic three-point method), Section 5.3.1, p. 36 (the added-mass method) and Section 5.3.2, p. 37 (the closed-box
// method). The manual credits the closed-box relation and the definitions to its reference [6], R. H. Small,
// "Direct-Radiator Loudspeaker System Analysis", J. Audio Eng. Soc. 20 (June 1972), a paper of the same title and
// author also in IEEE Trans. Audio Electroacoust. 19(4), 269-281 (1971), https://doi.org/10.1109/TAU.1971.1162200;
// and the parameters to its reference [7], A. N. Thiele, "The Thiele-Small Parameters for Measuring, Specifying and
// Designing Loudspeakers", PALA International Conference, Singapore, 2004. Each formula is also derived where it is
// used (ts_params.cpp), so that it can be checked without the papers.
#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "impedance_calc.h"

// Standard dry air at 20 degC, 1 atm (plan Section 49). Neither LIMP nor REW uses exactly these: LIMP's Table 5.1
// (manual v1.9.8, p. 32) takes rho_0 = 1.18 kg/m^3 and c = 345 m/s, and REW computes the air's properties from the
// temperature and pressure the user enters (REW help, "Thiele Small Parameters", roomeqwizard.com help page
// thielesmall.html). The values here are the ideal gas's at T = 293.15 K and p = 101 325 Pa:
//   rho_0 = p M / (R T) = 101325 x 0.0289644 / (8.314462618 x 293.15) = 1.2041 kg/m^3,
//   c_0 = sqrt(gamma R T / M) = sqrt(1.4 x 8.314462618 x 293.15 / 0.0289644) = 343.24 m/s,
// with M = 28.9644 kg/kmol, the mean molecular weight of dry air at sea level, and gamma = 1.40, both from the U.S.
// Standard Atmosphere, 1976 (NOAA, NASA, USAF; NOAA-S/T 76-1562, NASA-TM-X-74335), Section 1.3.10, Eq. (50), p. 18
// (c = (gamma R* T / M0)^(1/2), gamma "taken to be 1.40 exact") and Table 10, p. 20 (M0, and P0 = 1.01325 x 10^5 Pa),
// read from https://ntrs.nasa.gov/citations/19770009539; and R = 8.314 462 618 J mol^-1 K^-1 (exact), the CODATA 2022
// molar gas constant (https://physics.nist.gov/cgi-bin/cuu/Value?r). Against LIMP's pair, rho_0 c_0^2 is 0.97 %
// larger (V_as from a measured C_ms 0.97 % larger, Eq. V_as = rho_0 c_0^2 S_d^2 C_ms) and the 1 W sensitivity's
// constant 10 log10(rho_0 c_0 / (2 pi p_ref^2)) is 112.16 dB against LIMP's 112.09 dB (its "112,1").
constexpr double kTsAirDensity = 1.204;   // rho_0 (kg/m^3)
constexpr double kTsSoundSpeed = 343.2;   // c_0 (m/s)
// p_ref = 20 uPa, the reference of the sound pressure level: LIMP manual v1.9.8, Table 5.1, p. 32 ("p_ref = 20 uPa"),
// and B. Metzler, Audio Measurement Handbook, 2nd ed., Audio Precision, 2005, glossary, p. 147 ("0 dBspl corresponds
// to a sound pressure of 20 micropascal").
constexpr double kTsRefPressure = 20e-6;  // p_ref = 20 uPa
// 2.83 V rms, the drive voltage of the second sensitivity figure: LIMP manual v1.9.8, Table 5.1, p. 32, which gives
// L_p(2.83 V / 1 m) = L_p(1 W / 1 m) + 20 log(2.83 / sqrt(R_E)). (2.83 V is the voltage that puts 1 W into 8 ohm,
// rounded: sqrt(8) = 2.828.)
constexpr double kTsSensitivityVolts = 2.83;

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
// The blocked part is LIMP's "L2R" model (manual v1.9.8, Fig. 5.1c, p. 32, and p. 33: R_E in series with L_E and
// the parallel pair L_2 || R_2, "the most commonly used equivalent circuit"); the motional part is the parallel
// circuit L_CES, R_ES, C_MES of its Fig. 5.1b, whose admittance 1/R_ES + j w C_MES + 1/(j w L_CES) equals
// (1/R_ES)(1 + j Q_ms (f/f_s - f_s/f)) with w_s = 1/sqrt(L_CES C_MES) and Q_ms = w_s C_MES R_ES (Table 5.1's
// Q_MS = w_s M_MS / R_MS, mapped through L_CES = Bl^2 C_MS, R_ES = Bl^2 / R_MS, C_MES = M_MS / Bl^2 of p. 31).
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
