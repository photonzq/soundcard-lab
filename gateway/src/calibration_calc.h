// Calibration calculations (a port of frontend/scm_client/calibration.py; notes/framework/framework_plan.md,
// Section 29; interfaces.md, Section 22): physical-unit conversions, REW/CSV curve & factor readers and writers,
// Audio EQ Cookbook biquads, equaliser target, and bounded nonlinear least-squares IIR equaliser design.
#pragma once

#include <complex>
#include <cstdint>
#include <limits>
#include <string>
#include <vector>

#include "filter_design.h"

constexpr double kCalDbuRef = 0.7745966692414834;  // sqrt(0.6) V, 0 dBu
constexpr double kCalPRef = 20e-6;                 // Pa, 0 dB SPL
constexpr const char* kCalFormat = "scm-calibration-1";
constexpr int kCalMaxSections = 16;  // engine input filter max sections (Section 20.1)

// ---- conversions (plan, Eqs. 75 to 79) ------------------------------------------------------------------------------

double cal_dbv_offset(double k);
double cal_dbu_offset(double k);
double cal_k_output(double v_dmm, double a_fs);
double cal_k_input(double v_dmm, double x_rms_fs);
double cal_fs_spl_from_calibrator(double l_cal_db, double level_dbfs);
double cal_fs_spl_from_sensitivity(double k, double s_v_per_pa);

// ---- curves and CSV files (plan, Table 54) --------------------------------------------------------------------------

struct CalCurvePoint {
    double freq_hz;
    double gain_db;
    double phase_deg;
    bool has_phase;
};

struct CalCurveRead {
    std::vector<CalCurvePoint> points;
    bool has_sensitivity_dbfs;
    double sensitivity_dbfs;
    bool has_sens_factor_db;
    double sens_factor_db;
};

bool cal_read_curve(const std::string& text, CalCurveRead* out, std::string* err);
std::string cal_write_curve(const std::vector<CalCurvePoint>& points, const std::string& title);

// A text field of a CSV line, quoted as Python's csv module does (QUOTE_MINIMAL): only when it holds a comma, a double
// quote, CR or LF, its double quotes doubled.
std::string csv_escape(const std::string& s);

struct CalFactorRow {
    std::string kind;  // "input" or "output"
    int channel;
    double k_v_per_fs;
    double f_cal_hz;  // NaN for None
    std::string reference;
    std::string date;
    std::string note;
};

struct CalSplRow {
    int channel;
    double fs_spl_db;
    double l_cal_db;  // NaN for None
    double f_cal_hz;  // NaN for None
    std::string reference;
    std::string date;
    std::string note;
};

bool cal_read_factors(const std::string& text, std::vector<CalFactorRow>* out, std::string* err);
std::string cal_write_factors(const std::vector<CalFactorRow>& rows);
bool cal_read_spl(const std::string& text, std::vector<CalSplRow>* out, std::string* err);
std::string cal_write_spl(const std::vector<CalSplRow>& rows);

// ---- equaliser target, Audio EQ Cookbook biquads, and IIR equaliser design (plan, Eq. 80; Section 22.2) ------------

std::vector<double> cal_curve_db_at(const std::vector<CalCurvePoint>& points, const std::vector<double>& f);
// The curve's phase at the frequencies f (interfaces.md, Section 22.4, response_deg): the points' phase unwrapped,
// interpolated linearly in log f as the gain is, wrapped to (-180, 180]. Empty when a point has no phase.
std::vector<double> cal_curve_deg_at(const std::vector<CalCurvePoint>& points, const std::vector<double>& f);
// An angle in degrees wrapped to (-180, 180].
double cal_wrap_deg(double deg);
// Unwrapped phase in radians interpolated linearly in log f. Empty when any point has no phase.
std::vector<double> cal_curve_unwrapped_rad_at(const std::vector<CalCurvePoint>& points, const std::vector<double>& f);
// Designs a pair of Schur all-pass cascades (ap_a, ap_b) jointly so arg(H_a) - arg(H_b) matches phi_res_b - phi_res_a
// within phase_tol_deg using as few all-pass sections as possible (ideal for 2-channel Match channels).
bool cal_design_matched_allpass_pair(const std::vector<double>& f, const std::vector<double>& phi_res_a_rad,
                                     const std::vector<double>& phi_res_b_rad, const std::vector<double>& weight,
                                     double fs, double phase_tol_deg, int max_ap_a, int max_ap_b,
                                     std::vector<Biquad>* out_ap_a, std::vector<int>* out_kinds_a,
                                     std::vector<Biquad>* out_ap_b, std::vector<int>* out_kinds_b,
                                     double* out_max_phase_deg, double* out_rms_phase_deg, std::string* err);

// boost_limit_db = NaN for no boost limit.
std::vector<double> cal_target_db(const std::vector<CalCurvePoint>& points, const std::vector<double>& f, double f_cal,
                                  const std::string& range_rule = "taper", double boost_limit_db = 0.0 / 0.0,
                                  double taper_octaves = 1.0 / 3.0);

enum CalBiquadKind {
    CAL_BQ_PEAK = 0,
    CAL_BQ_LOW_SHELF = 1,
    CAL_BQ_HIGH_SHELF = 2,
    CAL_BQ_ALLPASS = 3,
    CAL_BQ_ALLPASS1 = 4,
};
const char* cal_biquad_kind_name(int kind);

Biquad cal_biquad(int kind, double f0, double gain_db, double q, double fs);
Biquad cal_biquad_allpass(double f0, double q, double fs);
Biquad cal_biquad_allpass_pole(double f0, double r, double fs);
Biquad cal_biquad_allpass1(double a);
void cal_response(const std::vector<Biquad>& sos, const double* f, size_t n, double fs, std::complex<double>* out);
double cal_max_pole_radius(const std::vector<Biquad>& sos);

struct CalEqualiserDesign {
    std::vector<Biquad> sos;
    double max_error_db = 0.0;
    std::vector<double> f;
    std::vector<double> target_db;
    std::vector<double> realised_db;
    std::vector<int> kinds;  // CalBiquadKind
    int mag_sections = 0;
    int ap_sections = 0;
    double max_phase_deg = std::numeric_limits<double>::quiet_NaN();
    double rms_phase_deg = std::numeric_limits<double>::quiet_NaN();
    double added_delay_samples = 0.0;
    std::vector<double> target_deg;
    std::vector<double> realised_deg;
};

struct CalPhaseDesignOptions {
    std::string mode = "gain";          // "gain" | "gain_phase" | "phase"
    double phase_tol_deg = 1.0;
    std::string phase_ref = "linear";   // "linear" | "match"
    const std::vector<CalCurvePoint>* ref_points = nullptr;
    const std::vector<Biquad>* ref_sos_mag = nullptr;
    double ref_f_cal = 1000.0;
    double fixed_common_delay_samples = std::numeric_limits<double>::quiet_NaN();
};

// Designs a pair of Schur all-pass cascades (ap_a, ap_b) jointly so arg(H_a) - arg(H_b) matches phi_res_b - phi_res_a
// within phase_tol_deg using as few all-pass sections as possible (ideal for 2-channel Match channels).
bool cal_design_matched_allpass_pair(const std::vector<double>& f, const std::vector<double>& phi_res_a_rad,
                                     const std::vector<double>& phi_res_b_rad, const std::vector<double>& weight,
                                     double fs, double phase_tol_deg, int max_ap_a, int max_ap_b,
                                     std::vector<Biquad>* out_ap_a, std::vector<int>* out_kinds_a,
                                     std::vector<Biquad>* out_ap_b, std::vector<int>* out_kinds_b,
                                     double* out_max_phase_deg, double* out_rms_phase_deg, std::string* err);

// boost_limit_db = NaN for no boost limit.
bool cal_design_equaliser(const std::vector<CalCurvePoint>& points, double fs, double f_cal,
                          const std::string& range_rule, double boost_limit_db, double tolerance_db, int max_sections,
                          int grid_points, CalEqualiserDesign* out, std::string* err);

bool cal_design_equaliser_ex(const std::vector<CalCurvePoint>& points, double fs, double f_cal,
                             const std::string& range_rule, double boost_limit_db, double tolerance_db,
                             int max_sections, int grid_points, const CalPhaseDesignOptions& opts,
                             CalEqualiserDesign* out, std::string* err);

// Designs a pure fractional/integer delay + residual phase-matching all-pass filter H_P against a desired target phase
// target_rad(f) (after optional residual phase phi_res(f)), or chooses a causal common delay d_common >= 0 when
// fixed_common_delay_samples is NaN. Used for Stage 2 and multi-channel Match channels alignment.
bool cal_design_allpass_phase(const std::vector<double>& f, const std::vector<double>& phi_res_rad,
                            const std::vector<double>& phi_ref_rad, const std::vector<double>& weight,
                            double fs, double phase_tol_deg, int max_ap_sections,
                            double fixed_common_delay_samples, std::vector<Biquad>* out_ap,
                            std::vector<int>* out_kinds, double* out_delay_samples,
                            double* out_max_phase_deg, double* out_rms_phase_deg, std::string* err);
