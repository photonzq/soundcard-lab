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

// 0 dBu = sqrt(0.6) V: the voltage across 600 ohm dissipating 1 mW, V = sqrt(P R) = sqrt(1e-3 W x 600 ohm) =
// sqrt(0.6) V = 0.7745966692414834 V (B. Metzler, Audio Measurement Handbook, 2nd ed., Audio Precision, 2005, plan
// reference [A3], pp. 9-10: "dBu ... referred to 0.7746 V ... the voltage across a 600 ohm resistor when dissipating
// one milliwatt"; plan Eq. 76). 20 log10 sqrt(0.6) = -2.2185 dB, so L_dBu = L_dBV + 2.2185 dB.
constexpr double kCalDbuRef = 0.7745966692414834;  // sqrt(0.6) V, 0 dBu
// 0 dB SPL = 20 uPa (Metzler, glossary, p. 147: "0 dBspl corresponds to a sound pressure of 20 micropascal"); a 94 dB
// calibrator is therefore 20 log10(1 Pa / 20 uPa) = 93.98 dB, i.e. 1 Pa (plan Section 29.3).
constexpr double kCalPRef = 20e-6;                 // Pa, 0 dB SPL
constexpr const char* kCalFormat = "scm-calibration-1";
// engine input filter max sections (Section 20.1): interfaces.md, Section 20.1, and engine/src/input_filter.h,
// kFilterMaxSections = 16 second-order sections per channel, which the equaliser shares with the filters.
constexpr int kCalMaxSections = 16;  // engine input filter max sections (Section 20.1)

// ---- conversions (plan, Eqs. 75 to 79) ------------------------------------------------------------------------------
// K in V/FS turns a sample s into the voltage K s (Eq. 75). A full-scale sine (peak 1 FS) is 1/sqrt(2) FS rms, so
// it reads K / sqrt(2) V rms, and a level in dBFS (re a full-scale sine) converts by 20 log10(K / sqrt(2)) to dBV
// (Eq. 76; cal_dbv_offset) and by a further -20 log10(0.7746) to dBu (cal_dbu_offset). An output's factor follows
// from the peak a it plays and the rms voltage a true-rms meter reads, K_out = sqrt(2) V_DMM / a; an input's from the
// meter's reading and the program's rms reading of the same tone, K_in = V_DMM / x_rms (Eq. 77). A microphone
// channel's full-scale SPL is L_FS = L_cal - L_dBFS,cal from a calibrator, or 20 log10((K / sqrt(2)) / (S p_0))
// from the microphone's sensitivity S in V/Pa: a full-scale sine is K / sqrt(2) V rms, which S turns into
// (K / sqrt(2)) / S Pa rms, and p_0 = 20 uPa (Eq. 79).

double cal_dbv_offset(double k);
double cal_dbu_offset(double k);
double cal_k_output(double v_dmm, double a_fs);
double cal_k_input(double v_dmm, double x_rms_fs);
double cal_fs_spl_from_calibrator(double l_cal_db, double level_dbfs);
double cal_fs_spl_from_sensitivity(double k, double s_v_per_pa);

// ---- curves and CSV files (plan, Table 54) --------------------------------------------------------------------------
// Curves are read as REW reads a calibration file (J. Mulcahy, REW help, "Calibration Files", calfiles.html; plan
// reference [M6]; local copy notes/sources/rew/betahelp/calfiles.txt): frequency in Hz, gain in dB and optionally
// phase in degrees per line, separated by spaces, tabs or commas; "Only lines which begin with a number are loaded";
// frequencies rising and at least two points; a sensitivity line "Sens Factor =1.2345dB" (a USB microphone's) or
// "Sensitivity -12.34 dBFS" (an analogue microphone's dBFS reading at 94 dB SPL). The semicolon with a decimal comma
// is this program's addition (plan Table 54), for files from spreadsheets set to a European locale.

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
// (Python 3.13 documentation, csv module, csv.QUOTE_MINIMAL: "only quote those fields which contain special
// characters such as delimiter, quotechar, '\r', '\n' or any of the characters in lineterminator", with the default
// doublequote; https://docs.python.org/3.13/library/csv.html. The same rules are RFC 4180, "Common Format and MIME
// Type for Comma-Separated Values (CSV) Files", October 2005, Section 2, rules 6 and 7: fields with line breaks,
// double quotes or commas enclosed in double quotes, and a double quote inside escaped by another;
// https://www.rfc-editor.org/rfc/rfc4180.)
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
// Biquad cookbook reference (framework_plan.md [D3], [D7]): R. Bristow-Johnson, "Cookbook formulae for audio equalizer
// biquad filter coefficients" (Audio EQ Cookbook), ed. R. Toy, W3C Working Group Note, 8 June 2021, sections
// "peakingEQ", "lowShelf", "highShelf", and "APF: All-Pass Filter", https://www.w3.org/TR/2021/NOTE-audio-eq-cookbook-20210608/.
// (All in the note's Section 2, "Biquad Filter Formulae", with A = 10^(dBgain/40), w0 = 2 pi f0 / Fs and, for the Q
// case, alpha = sin(w0) / (2 Q); the formulas in cal_biquad and cal_biquad_allpass were compared with the note term
// by term.)

std::vector<double> cal_curve_db_at(const std::vector<CalCurvePoint>& points, const std::vector<double>& f);
// The curve's phase at the frequencies f (interfaces.md, Section 22.4, response_deg): the points' phase unwrapped,
// interpolated linearly in Hz, wrapped to (-180, 180]. Empty when a point has no phase.
std::vector<double> cal_curve_deg_at(const std::vector<CalCurvePoint>& points, const std::vector<double>& f);
// An angle in degrees wrapped to (-180, 180].
double cal_wrap_deg(double deg);
// Unwrapped phase in radians interpolated linearly in Hz. Empty when any point has no phase.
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
// The equaliser's target -20 log10 |C_n(f)| of plan Eq. (80): the curve normalised to 0 dB at f_cal and inverted;
// beyond the curve's range either tapered to 0 dB over taper_octaves (a third of an octave by default, a design
// choice) by a raised cosine, or held at the edge value ("hold"); the boost capped at boost_limit_db where set.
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
// Second-order all-pass ("APF") section in Q form from R. Bristow-Johnson's Audio EQ Cookbook (W3C Working Group Note,
// 8 June 2021; framework_plan.md [D7], Section 29.4; calibration_file_format.md [J4], Eq. 11):
//   H(s) = (s^2 - s/Q + 1) / (s^2 + s/Q + 1), w0 = 2*pi*f0/fs, alpha = sin(w0)/(2*Q),
//   b0 = a2 = 1 - alpha, b1 = a1 = -2*cos(w0), b2 = a0 = 1 + alpha (normalised by a0).
Biquad cal_biquad_allpass(double f0, double q, double fs);
// Second-order all-pass parameterised directly by pole frequency f0 and radius r:
//   H(z) = (r^2 - 2*r*cos(w0)*z^-1 + z^-2) / (1 - 2*r*cos(w0)*z^-1 + r^2*z^-2), 0 <= r < 1.
// The denominator is (1 - r e^{j w0} z^-1)(1 - r e^{-j w0} z^-1), poles at r e^{+-j w0}; the numerator is the
// denominator's coefficients reversed, z^-2 D(1/z), so on |z| = 1 it is e^{-2 j w} times the conjugate of the
// denominator and |H| = 1 at every frequency. r < 1 keeps the poles inside the unit circle.
Biquad cal_biquad_allpass_pole(double f0, double r, double fs);
// First-order causal all-pass: H_AP1(z) = (a + z^-1) / (1 + a*z^-1), |a| < 1 (framework_plan.md, Section 29.4).
// Pole at z = -a (stable for |a| < 1); its group delay at dc is (1 - a) / (1 + a) samples (J. O. Smith III, Physical
// Audio Signal Processing, W3K Publishing, 2010, ISBN 978-0-9745607-2-4, online edition, "First-Order Allpass
// Interpolation", Eqs. (4.2) and (4.3), https://ccrma.stanford.edu/~jos/pasp/First_Order_Allpass_Interpolation.html,
// where eta is a).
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
    // The curve is the Match reference itself and no other input is fitted with it: its phase target is its own phase
    // with its gain sections' phase, so it gets no all-pass section, no added delay and no sections held back for them.
    bool ref_is_self = false;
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
