// The impedance analyser's formulas (notes/framework/impedance_plan.md), a port of frontend/scm_client/impedance.py:
// plain functions that the impedance page (impedance.cpp) and the checks call without the engine.
//
// The fixture is a reference resistor R in series with the device, driven from an output, with input 1 reading the
// voltage U1 at the driven end and input 2 the voltage U2 across whichever part goes to ground. The measured ratio is
// H_m = U2 / U1 (the stepped sine's H1 with input 1 as the reference, or the ratio of two lock-in demodulators).
//
// - Eqs. (1) and (2): the raw impedance of the series mode (device to ground) and of the shunt mode (R to ground).
// - Eq. (6): the thru, H = H_m / H_thru.
// - Eqs. (7) to (12): the parameters each calibration step solves for, in the coordinate w = 1/H - 1 (series) or
//   v = 1/H - 1 (shunt), and the device's impedance from them.
// - Table 3: what stands in for a skipped step's parameter.
// - Eqs. (28) and (29): the corrected impedance in the forms the page shows, each parameter appearing once.
// - Eq. (30): the impedance of R and of the load standard, a resistance alone, with a parallel capacitance or with a
//   series inductance.
// - Eq. (27): the representations (series and parallel R, C, L, G, B, Q and D).
// - Section 7: the flags of each point, Section 5.6 the swap check, Section 5.7 the checks of each step's parameter.
// - The ZMA and CSV writers.
//
// Arrays are vectors over frequency. Complex arithmetic follows numpy's exactly (Cx below), including a division by
// zero, which gives infinities and NaN as numpy does rather than stopping, so that the flags see the same points as
// not finite.
#pragma once

#include <cstdint>
#include <string>
#include <vector>

// ---- complex numbers with numpy's arithmetic ---------------------------------------------------------------------------

struct Cx {
    double re, im;
};

inline Cx cx(double re, double im = 0.0) { return Cx{re, im}; }
Cx operator+(Cx a, Cx b);
Cx operator-(Cx a, Cx b);
Cx operator-(Cx a);
Cx operator*(Cx a, Cx b);
Cx operator/(Cx a, Cx b);  // numpy's division (Smith's method; 0 + 0j in the denominator gives inf or NaN parts)
double cabs(Cx a);          // np.abs: the hypotenuse
double carg(Cx a);          // np.angle: atan2(im, re)
bool cfinite(Cx a);         // np.isfinite of a complex value: both parts finite
Cx csqrt_np(Cx a);          // np.sqrt of a complex value: the principal root

typedef std::vector<double> RVec;
typedef std::vector<Cx> CVec;

// ---- constants --------------------------------------------------------------------------------------------------------

enum { IMP_THRU = 0, IMP_OPEN, IMP_SHORT, IMP_LOAD, IMP_STEPS };
extern const char* const kImpSteps[IMP_STEPS];  // "thru", "open", "short", "load"

// The stated input resistance of each input type of the interface the plan was written for (impedance_plan.md,
// Section 5.2): mic 3 kOhm, line 60 kOhm, instrument 1 MOhm. Used only where the open (series mode) or the load (shunt
// mode) is skipped (Table 3) and for the checks of Section 5.7. The type "custom" takes a real resistance the user
// enters instead (custom_ohm below; impedance_plan.md, Section 8.3), not one of these.
enum { IMP_INPUT_TYPES = 3 };
extern const char* const kImpInputTypes[IMP_INPUT_TYPES];  // "mic", "line", "instrument"
extern const double kImpInputOhm[IMP_INPUT_TYPES];
bool imp_is_input_type(const std::string& type);  // one of kImpInputTypes, or "custom"
// The type's stated resistance; for "custom" custom_ohm when it is above 0. The line input's for an unknown type, as
// INPUT_TYPES.get(..., line), and for "custom" with no resistance entered.
double imp_input_ohm(const std::string& type, double custom_ohm = 0.0);

// The flags of Section 7, one bit each, as exported.
enum : int64_t {
    IMP_FLAG_RATIO = 1 << 0,          // |Z|/R outside the window
    IMP_FLAG_NO_SIGNAL = 1 << 1,      // the engine returned no value at this step (insufficient signal)
    IMP_FLAG_COHERENCE = 1 << 2,      // gamma^2 below the limit
    IMP_FLAG_SUPPRESSION = 1 << 3,    // the secondary value is unreliable: Q or D large
    IMP_FLAG_COMPENSATION = 1 << 4,   // the corrected Z far from the raw Z_m
    IMP_FLAG_NEAR_STANDARD = 1 << 5,  // |Z| comparable to what the short or the open measured: the correction dominates
    IMP_FLAG_LOADING = 1 << 6,        // series mode: |Z| not small against input 2's impedance
    IMP_FLAG_BAND_EDGE = 1 << 7,      // near the low or the high end of the interface's band
    IMP_FLAG_CALIBRATION = 1 << 8,    // outside a used step's frequency range
    IMP_FLAG_NEGATIVE = 1 << 9        // a negative resistance: Q and D not representable
};
enum { IMP_FLAG_COUNT = 10 };
extern const char* const kImpFlagNames[IMP_FLAG_COUNT];  // the names of bits 0 to 9, in that order

// Where each flag sits: software settings (impedance_plan.md, Section 10, item 3). The ratio window and the coherence
// limit are the owner's choice (LIMP's 0.01 to 100, and 0.9). The others are starting settings that the owner has not
// decided yet; each line says what a smaller or larger value does.
struct ImpLimits {
    double ratio_low;           // decided: |Z|/R below it is flagged
    double ratio_high;          // decided: |Z|/R above it is flagged
    double coherence;           // decided: gamma^2 below it is flagged
    double suppression;         // not decided: Q or D above it flags the secondary value (smaller flags more points)
    double compensation;        // not decided: |Z - Z_m| / |Z| above it is flagged (smaller flags more points)
    double near_standard;       // not decided: |Z| below this times the short's |Z_L|, or (shunt mode) above the open's
                                // 1/|Y_p| divided by it, is flagged; in the series mode the loading flag covers the open
    double loading;             // not decided: series mode, |Z| |Y_sh| above it is flagged
    double band_low_hz;         // not decided: frequencies below it are flagged (the inputs' high-pass corner)
    double band_high_fraction;  // not decided: frequencies above this fraction of the sample rate are flagged
};
extern const ImpLimits kImpLimits;
// The names of ImpLimits' fields in the order of the Python dictionary LIMITS, and their values, for the state message.
enum { IMP_LIMIT_COUNT = 9 };
extern const char* const kImpLimitNames[IMP_LIMIT_COUNT];
double imp_limit_value(const ImpLimits& lim, int i);

// The checks of Section 5.7 on each step's parameter: what is expected, as starting settings (not decided). A step
// outside is kept and used, with the reason shown; whether it should be refused instead is the owner's choice.
struct ImpChecks {
    double thru_db;      // |20 log10 |H_thru|| within this (REW's 2 dB)
    double y_sh_factor;  // series: 1/Re(Y_sh) within this factor of input 2's stated resistance
    double z_l_ohm;      // |Z_L| below this
    double r_series;     // series: |R'/R - 1| below this
    double r_shunt;      // shunt: |R'/(R || R_in2) - 1| below this
};
extern const ImpChecks kImpChecks;

// An entered R or load standard (Eq. 30): {"ohm", "extra": none | c | l, "c_pf", "l_nh"}.
struct ImpElement {
    double ohm;
    std::string extra;
    double c_pf, l_nh;
};

// ---- Eqs. (1), (2), (6) and (30) ----------------------------------------------------------------------------------------

// Eq. (1) (series: Z = R H/(1 - H)) or Eq. (2) (shunt: Z = R (1 - H)/H); r an impedance per frequency.
CVec imp_raw_z(const CVec& h, const CVec& r, bool series);
// Eq. (30): the impedance of a resistance alone, with a capacitance in parallel or with an inductance in series.
CVec imp_element_z(const ImpElement& spec, const RVec& f);
CVec imp_parallel(const CVec& a, const CVec& b);
// w (series) or v (shunt) = 1/H - 1 with H = H_m / H_thru (Eqs. 6, 7 and 10).
CVec imp_coordinate(const CVec& h_m, const CVec& h_thru);

// ---- the parameters of each mode, with the stand-ins of Table 3 ----------------------------------------------------------

struct ImpParams {
    CVec r_eff, y, z_l;  // R', Y_sh (series) or Y_p (shunt), Z_L
};

// The series mode's parameters R', Y_sh and Z_L (Eq. 8) from the coordinates of the steps measured (null when the step
// was skipped); z_std the load standard's impedance (Eq. 30); z_r the reference resistor as entered (Eq. 30), used
// for R' when the load is skipped; y_in2 = 1/R_in2 of input 2's type, the stand-in for Y_sh when the open is skipped.
// Model (Eq. 7): w = R' (Y_sh + 1/(Z + Z_L)). With the load and the short measured and the open skipped, R' solves a
// quadratic, and the root nearer the entered R is taken.
ImpParams imp_series_parameters(const CVec* w_o, const CVec* w_s, const CVec* w_l, const CVec& z_std, const CVec& z_r,
                                Cx y_in2);
// The shunt mode's parameters R', Y_p and Z_L (Eq. 11) from the coordinates of the steps measured; model (Eq. 10)
// v = (Z_L + 1/(Y_p + 1/Z))/R'. Stand-ins (Table 3): Y_p = 0, Z_L = 0, R' = R || R_in2 with R as entered.
ImpParams imp_shunt_parameters(const CVec* v_o, const CVec* v_s, const CVec* v_l, const CVec& z_std, const CVec& z_r,
                               Cx y_in2);
// Eq. (28) (series) or Eq. (29) (shunt): the device's impedance from the measured ratio and the parameters.
CVec imp_corrected(bool series, const CVec& h_m, const CVec& h_thru, const ImpParams& p);
// Eq. (5): the open/short/load correction in any bilinear coordinate m of Z (for the checks).
CVec imp_osl(const CVec& m_o, const CVec& m_s, const CVec& m_l, const CVec& m_x, const CVec& z_std);

// ---- interpolation of a stored step onto the device's frequencies (Section 5.7) ------------------------------------------

// A step's complex readings `values` on its frequencies `f_cal`, at the frequencies `f`: in log f, the real and the
// imaginary part separately, linearly or by PCHIP (monotone cubic). Outside the calibrated range the edge value is
// held, and `outside` marks those frequencies. Points without a value (NaN) are left out.
void imp_interpolate(const RVec& f_cal, const CVec& values, const RVec& f, bool pchip, CVec* out,
                     std::vector<char>* outside);

// ---- the correction of a sweep with the steps measured --------------------------------------------------------------------

struct ImpStep {
    RVec f;
    CVec h;
};

struct ImpResult {
    CVec z;       // the corrected impedance
    CVec z_raw;   // Eq. 1 or 2 with R as entered and no correction
    CVec h_thru;  // the thru at f (1 when it is not used)
    CVec x;       // the device's coordinate
    bool have_coord[IMP_STEPS];  // open, short and load: the coordinates at f (for the flags)
    CVec coord[IMP_STEPS];
    std::vector<char> outside;  // a frequency outside a used step's range
    ImpParams p;
};

// The corrected impedance of a measurement, with its parameters. f, h_m: the device's frequencies and measured ratios.
// steps: per step its reading, or null when skipped. r_spec, std_spec: R and the load standard as entered (Eq. 30).
// input_type: input 2's type (kImpInputTypes or "custom"), for the stand-ins; custom_ohm: the resistance entered for
// "custom" (imp_input_ohm).
ImpResult imp_correct(bool series, const RVec& f, const CVec& h_m, const ImpStep* const steps[IMP_STEPS],
                      const ImpElement& r_spec, const ImpElement& std_spec, const std::string& input_type, bool pchip,
                      double custom_ohm = 0.0);

// ---- Eq. (27): the representations ----------------------------------------------------------------------------------------

// Every quantity of Eq. (27) at the frequencies f for the impedances z: |Z| (ohm), phase (deg), Rs, Xs (ohm), Cs (F),
// Ls (H), Gp, Bp (S), Cp (F), Lp (H), Rp (ohm), Q = |Xs|/Rs and D = Rs/|Xs|, which take the sign of Rs (negative for a
// negative resistance, which the flags mark). The quantities are in the order of kImpRepNames.
enum { IMP_REP_COUNT = 13 };
extern const char* const kImpRepNames[IMP_REP_COUNT];  // abs, phase_deg, rs, xs, cs, ls, gp, bp, cp, lp, rp, q, d
struct ImpRep {
    RVec v[IMP_REP_COUNT];
};
enum { REP_ABS = 0, REP_PHASE, REP_RS, REP_XS, REP_CS, REP_LS, REP_GP, REP_BP, REP_CP, REP_LP, REP_RP, REP_Q, REP_D };
ImpRep imp_representations(const RVec& f, const CVec& z);

// ---- Section 7: the flags ---------------------------------------------------------------------------------------------------

// The flag bits of each point (Section 7) for the result of imp_correct. r_ohm: R as entered (the ratio flag);
// coherence: gamma^2 per point or null; sample_rate: 0 when unknown. A skipped step's stand-in adds no flag of its own,
// but it enters the flags that use its parameter: in series mode the input loading uses Y_sh, which is 1/R_in2 (the
// input type) when the open was skipped, since the input's loading is then exactly what the flag warns of; near a
// standard uses Z_L and Y_p, whose stand-ins of 0 flag nothing.
std::vector<int64_t> imp_flags(bool series, const RVec& f, const ImpResult& result, double r_ohm, const RVec* coherence,
                               double sample_rate, const ImpLimits& lim);
std::string imp_flag_text(int64_t bits);

// ---- Section 5.6: swapped inputs, and the wrong mode ------------------------------------------------------------------------

// "" when the open and the short read the right way round, else the reason. In the series mode the short gives |H_s|
// near 0 and the open |H_o| near 1; in the shunt mode the reverse. The medians over frequency are compared.
std::string imp_swap_check(bool series, const CVec& h_open, const CVec& h_short);

// ---- Section 5.7: the checks of each step's parameter -----------------------------------------------------------------------

// Text for each measured step whose parameter lies outside its expected size (kImpChecks), "" for those that pass. The
// median over frequency is checked. measured: the steps measured.
void imp_step_checks(bool series, const ImpResult& result, const ImpElement& r_spec, const std::string& input_type,
                     const bool measured[IMP_STEPS], std::string out[IMP_STEPS], double custom_ohm = 0.0);

// A resistance as text: "100 Ω", "4.7 kΩ", "infinity" when not finite.
std::string imp_ohm_text(double v);

// ---- files: ZMA and CSV -----------------------------------------------------------------------------------------------------

// The ZMA format that loudspeaker programs read: one line per frequency, "frequency |Z| phase", in Hz, ohm and degrees,
// separated by spaces; points without a value are left out.
std::string imp_zma_text(const RVec& f, const CVec& z);

// A ZMA file read back (framework_plan.md, Section 169): each line "frequency |Z| phase" in Hz, ohm and degrees, the
// fields separated by spaces, tabs, commas or semicolons, a decimal point only. A line whose first field is not a
// number is a comment and skipped (a header, or one starting with *, # or ;); an empty line too. The points come out
// sorted by frequency, a frequency repeated kept once (its first line). False, with the reason in why, for a line that
// starts with a number but holds fewer than three, a value not finite, a frequency not above 0 Hz, a negative |Z|, more
// than kImpZmaMaxPoints points, or fewer than two points in all; also for a decimal comma (a comma between two digits
// on a line whose fields are separated by spaces, tabs or semicolons), which would otherwise be read as other
// numbers. A UTF-8 byte-order mark at the start is left out.
constexpr size_t kImpZmaMaxPoints = 200000;
bool imp_zma_parse(const std::string& text, RVec* f, CVec* z, std::string* why);

// The flags of an imported impedance, which no measurement stands behind: only what the values themselves show, no
// value (IMP_FLAG_NO_SIGNAL) and a negative resistance (IMP_FLAG_NEGATIVE).
std::vector<int64_t> imp_import_flags(const CVec& z);
// The corrected sweep as CSV, every representation of Eq. (27) and the flags, with comment lines (#) first.
std::string imp_csv_text(const RVec& f, const CVec& z, const CVec& h_m, const RVec* coherence,
                         const std::vector<int64_t>& flag_bits, const std::vector<std::string>& header_lines);

// ---- the stepped sine's rows ------------------------------------------------------------------------------------------------

// The frequencies, H_m (H1, complex) and gamma^2 from the stepped sine's rows (frequency, H1 gain in dB, H1 phase in
// degrees, H2 gain, H2 phase, coherence, ...); a missing value is NaN.
void imp_from_fra_rows(const std::vector<RVec>& rows, RVec* f, CVec* h, RVec* coherence);

// ---- numerical and text helpers that follow numpy and Python ----------------------------------------------------------------

double imp_nanmedian(const RVec& v);  // NaN when every value is NaN
double imp_nanmin(const RVec& v);
double imp_nanmax(const RVec& v);
// A number formatted as Python's format(v, spec) for a printf-like format of one double ("%.4g", "%+.3f", "%g"):
// infinities and NaN are written as Python writes them ("inf", "-inf", "nan", "+nan").
std::string pyfmt(const char* fmt, double v);
// Python's repr of a float: the shortest text that reads back to the same value ("1000.0", "1e-05", "nan", "inf").
std::string py_float_repr(double v);
