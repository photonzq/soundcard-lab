// Calibration calculations (a port of frontend/scm_client/calibration.py; notes/framework/framework_plan.md,
// Section 29; interfaces.md, Section 22): physical-unit conversions, REW/CSV curve & factor readers and writers,
// Audio EQ Cookbook biquads, equaliser target, and bounded nonlinear least-squares IIR equaliser design.
#pragma once

#include <complex>
#include <cstdint>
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
// boost_limit_db = NaN for no boost limit.
std::vector<double> cal_target_db(const std::vector<CalCurvePoint>& points, const std::vector<double>& f, double f_cal,
                                  const std::string& range_rule = "taper", double boost_limit_db = 0.0 / 0.0,
                                  double taper_octaves = 1.0 / 3.0);

enum CalBiquadKind { CAL_BQ_PEAK = 0, CAL_BQ_LOW_SHELF = 1, CAL_BQ_HIGH_SHELF = 2 };
const char* cal_biquad_kind_name(int kind);

Biquad cal_biquad(int kind, double f0, double gain_db, double q, double fs);
void cal_response(const std::vector<Biquad>& sos, const double* f, size_t n, double fs, std::complex<double>* out);
double cal_max_pole_radius(const std::vector<Biquad>& sos);

struct CalEqualiserDesign {
    std::vector<Biquad> sos;
    double max_error_db;
    std::vector<double> f;
    std::vector<double> target_db;
    std::vector<double> realised_db;
    std::vector<int> kinds;  // CalBiquadKind
};

// boost_limit_db = NaN for no boost limit.
bool cal_design_equaliser(const std::vector<CalCurvePoint>& points, double fs, double f_cal,
                          const std::string& range_rule, double boost_limit_db, double tolerance_db, int max_sections,
                          int grid_points, CalEqualiserDesign* out, std::string* err);
