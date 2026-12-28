// The input filter (framework_plan.md, Section 27; interfaces.md, Section 20): the design of the high-pass and
// low-pass ahead of the measurements (a port of frontend/scm_client/input_filter.py), and what other parts of the
// gateway use of the filter in force: its response for the FRA's correction (Section 20.4) and the loading of the
// calibration's equalisers with it (Section 22.2). Besides the two sides it takes an imported part (interfaces.md,
// Section 32; framework_plan.md, Section 64): coefficients designed by another tool at the input's rate, its sections
// chained after the sides' and its taps run with the Gaussian low-pass's (convolved, at most 255 taps together).
#pragma once

#include <complex>
#include <cstdint>
#include <memory>
#include <string>
#include <vector>

#include "coeff_import.h"
#include "filter_design.h"
#include "json.h"

// The limits are the user's (framework_plan.md, Section 27.10).
// (Table 52 there: the lowest high-pass corner 0.1 Hz, chosen over 0.01 Hz, whose pole error at 192 kHz is 2.9e-4
// against 2.0e-6; the highest low-pass corner 0.45 fs, chosen over 0.40 and 0.49 fs; orders 1 to 8. The 255 taps and
// 16 sections are the engine's limits, which the static_asserts in input_filter.cpp tie to it; 80 dB is the decay the
// engine waits for before its second break, plan Eq. 66, t_s = ln(10^4) / (-fs ln |p_max|). 2^20 frames, about 22 s
// at 48 kHz and 5.5 s at 192 kHz, bounds the Filters page's time responses, a design choice.)
constexpr double kFilterMinCornerHz = 0.1;
constexpr double kFilterMaxCornerFs = 0.45;
constexpr int kFilterMaxOrder = 8;
constexpr int kFilterMaxTapsDesign = 255;
constexpr int kFilterMaxSectionsDesign = 16;  // the engine's kFilterMaxSections
constexpr double kFilterSettleDbDesign = 80.0;  // the engine's second break (input_filter.h, kFilterSettleDb)
constexpr int kFilterTimeFramesMax = 1 << 20;   // time responses are computed over at most this many frames

// One side's settings: types "butterworth", "bessel" (both sides), "bessel_step" and "gaussian" (low-pass only).
struct FilterSide {
    bool on;
    std::string type;
    int64_t order;
    double corner_hz;
};

// The imported part: on, the coefficients, and the reason they could not be read from the page's message (empty
// when they could; the design then names it among its problems).
struct FilterImport {
    bool on;
    CoeffSet coeffs;
    std::string error;
};

struct FilterCfg {
    FilterSide highpass, lowpass;
    FilterImport imported;
};

bool filter_cfg_on(const FilterCfg& c);  // a side or the imported part is on
bool operator==(const FilterSide& a, const FilterSide& b);
bool operator==(const FilterCfg& a, const FilterCfg& b);

// A design: chained sections (rows b0 b1 b2 1 a1 a2), the high-pass's first; the step-invariant Bessel's parallel
// group; the Gaussian FIR's width in frames (0 for none); the reasons the settings cannot be used; the summary text;
// the normalised settings. `serial` tells designs apart (the gateway's cache of the applied design's plots).
struct FilterDesign {
    std::vector<Biquad> sos;
    std::vector<Biquad> par;
    double sigma;
    std::vector<double> taps;  // the imported part's taps (the Gaussian not yet convolved in)
    std::vector<std::string> problems;
    FilterCfg cfg;
    std::string summary;
    uint64_t serial;
};

// A section as the engine takes it (code 90): b0, b1, b2, a1, a2 (a0 = 1).
struct FilterRow {
    double v[5];
};

// ---- the design (input_filter.py) ---------------------------------------------------------------------------------

FilterCfg filter_default_cfg();
// normalize: complete settings from a page's partial ones (the object with "highpass" and "lowpass", for example the
// page's message itself; null for none); unknown values fall back to the default.
FilterCfg filter_normalize(yyjson_val* cfg);
// design: the settings (normalised) at the sample rate fs.
FilterDesign filter_design(const FilterCfg& cfg, double fs);
// The engine's Gaussian taps (filter_gaussian_taps): k = -L..L, L = ceil(4 sigma), normalised to a sum of 1.
std::vector<double> filter_gaussian_taps(double sigma);
// The width for which the Gaussian FIR is -3 dB at fc; false if none of at most 255 taps is.
bool filter_gaussian_sigma(double fc, double fs, double* sigma);
// The step-invariant Bessel low-pass of analog corner fa (Hz) as parallel sections.
bool filter_step_invariant_bessel(int order, double fa, double fs, std::vector<Biquad>* rows);
// The largest pole modulus of the sections (np.roots of 1, a1, a2).
// (By filter_design.h's poly_roots, whose closed form for degree 2 gives the same moduli as NumPy's eigenvalues to
// rounding; a first-order row, a2 = 0, has the single pole -a1.)
double filter_max_pole(const std::vector<Biquad>& sos);
// The engine's filter_settle_frames: the slowest pole's decay by 80 dB, plus the FIR's length (fir_len, or the
// Gaussian's 2 ceil(4 sigma) + 1 when fir_len is negative).
// (Plan Eq. 66: |p_max|^n = 10^(-80/20) gives n = ln(10^4) / (-ln |p_max|) frames.)
int64_t filter_settle_frames(const std::vector<Biquad>& sos, double sigma, const std::vector<Biquad>& par,
                             int64_t fir_len = -1);
// The design's FIR as the engine runs it: the Gaussian's taps, the imported taps, or the two convolved; empty for none.
std::vector<double> filter_fir_taps(const FilterDesign& d);
// The complex response of a design at n frequencies (Hz).
void filter_response(const FilterDesign& d, const double* f, size_t n, double fs, std::complex<double>* h);
// Run a design on a signal as the engine does (from rest): the chain, the parallel group summed, the FIR.
std::vector<double> filter_signal(const FilterDesign& d, const std::vector<double>& x);
// The sections as the engine takes them (code 90): the chained ones first, the parallel group last.
std::vector<FilterRow> filter_sos_rows(const FilterDesign& d);
std::vector<FilterRow> filter_rows_of(const std::vector<Biquad>& sos);
// "20 Hz", "1.5 kHz" (input_filter.py, _hz).
std::string filter_hz_text(double f);

// What the Filters page plots and reads out for one design (interfaces.md, Section 20.5; input_filter.py, analysis).
struct FilterAnalysis {
    std::vector<double> f, mag_db, phase_deg, group_delay_s;
    double f_ref;
    bool has_enbw;  // false: None
    double enbw_hz;
    double settle_s;
    bool hp_corner, lp_corner;          // gain_at_corner_db has the side
    bool hp_corner_ok, lp_corner_ok;    // false: None
    double hp_corner_db, lp_corner_db;
    bool has_time;
    std::vector<double> impulse_t_s, impulse_per_s, step_t_s, step;
    int64_t time_frames;
    bool has_lp_step;
    double lp_overshoot_pct;
    bool has_lp_rise;
    double lp_rise_s;
};

FilterAnalysis filter_analysis(const FilterDesign& d, double fs, bool time_responses);
// The plots as the page receives them: each value of the arrays rounded to 6 significant digits (_sig), None for one
// that is not finite. False (and nothing made) if a scalar is not finite, where Python's json.dumps(allow_nan=False)
// raises.
bool filter_analysis_finite(const FilterAnalysis& a);
yyjson_mut_val* filter_analysis_json(yyjson_mut_doc* d, const FilterAnalysis& a);
yyjson_mut_val* filter_cfg_json(yyjson_mut_doc* d, const FilterCfg& c);
double filter_sig6(double v);  // float(f"{v:.6g}")

// ---- the gateway's input filter (gateway.py, input_filter.cpp) -----------------------------------------------------

// A page's filter request taken from its message (_filter_message): the channels as given (Python's
// _filter_channels before the stream's channel count is applied), whether highpass or lowpass were given, the
// normalised settings, whether the time responses are wanted. False with the text of the Python exception (for the
// pages' request line) when the channels are not a list of whole numbers.
struct FilterRequest {
    bool all_channels;
    std::vector<int64_t> channels;
    bool has_highpass, has_lowpass, has_imported;
    FilterCfg cfg;
    bool want_time;
};
bool filter_request_from(const Msg* m, FilterRequest* out, std::string* error);
// The filter_view message (interfaces.md, Section 20.5) for a request at the input's present rate, as text; empty
// without an input. The applied design's plots are kept, since they change only on an apply. Runs with the lock held
// and releases it while the plots are computed (the Python gateway computes them in a worker thread).
std::string filter_view_text(const FilterRequest& req);

// The engine's filter slot (Section 20.3) as read: what _read_filter_slot keeps from a result of the slot.
struct Result;
void filter_slot_take(const Result& r);

// ---- for the FRA (Section 20.4) -------------------------------------------------------------------------------------

// H_response / H_reference of the input filter as it is set now (H_reference = 1 against the generator, ref < 0), kept
// as it was when taken, so that a later change of the filter does not change a measurement's correction
// (gateway.py, _filter_ratio).
struct FilterRatio {
    std::shared_ptr<const FilterDesign> response, reference;
    double fs;
};
FilterRatio filter_ratio(int response, int ref);
void filter_ratio_eval(const FilterRatio& r, const double* f, size_t n, std::complex<double>* out);
// The applied filter's response of an input channel at f (1 for none): gateway.py, _filter_correction.
void filter_correction(int ch, const double* f, size_t n, std::complex<double>* out);
double filter_applied_fs();  // the rate of the applied designs (filt_fs), 0 before any
bool filter_active();        // a filter is applied on some channel (bool(filt_applied))
void filter_set_fra_filtered(bool on);  // the last FRA run was asked to measure on the filtered input
bool filter_fra_filtered();

// ---- for the calibration's equalisers (Section 22.2) ----------------------------------------------------------------

// What the calibration gives the input filter. Each function runs with the lock held. Without hooks (or with a null
// function) the compensation is off, no channel has an equaliser and filter.compensation is empty.
struct FilterEqualiserHooks {
    bool (*compensation_on)();                                  // calibrationweb.py, compensation_on
    void (*eq_rows)(int channel, std::vector<FilterRow>* out);  // eq_rows: code 90 rows, empty when none at this rate
    void (*refresh_for_rate)();  // refresh_for_rate: design again the equalisers made for another rate (may release
                                 // the lock as gw_cmd does)
    void (*compensation_state)(yyjson_mut_doc* d, yyjson_mut_val* obj);  // filter_compensation(): fills obj
};
void filter_set_equaliser_hooks(const FilterEqualiserHooks* hooks);  // kept by pointer
// Every input channel's filter and equaliser loaded again (gateway.py, _filter_reload_all): the message, also kept as
// the filter's message; "" without an engine or an input. With keep_message (the calibration's reload, ui_audit
// CAL-15) the filter's message (filter.message, the Filters page's reply) stays as it was, and the text returned is
// this reload's alone ("" when it said nothing).
std::string filter_reload_all(bool keep_message = false);
// What went wrong in the last reload alone (filt_problems), and its reset before a reload.
const std::vector<std::string>& filter_problems();
void filter_clear_problems();
// The settings applied on an input channel (filt_applied.get(ch)); false for none.
bool filter_applied_cfg(int ch, FilterCfg* out);
double filter_input_fs();  // the input's rate (_filter_fs), 0 without an input
