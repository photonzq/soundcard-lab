// The sweeper's part that needs no input or output (notes/framework/interfaces.md, Section 26.3; framework_plan.md,
// Sections 33 and 35): a port of the first part of frontend/scm_client/sweeper.py. The block's spectrum and
// measurement (moved there from the level sweep the frequency-response page had), the lists of levels, frequencies and
// steps, the twin tones, the parsing of the harmonics slot (Section 26.2), a point's record, the readings of an inner
// sweep, the stop rules and the output limits. The service (sweeper.cpp) runs a sweep with them.
//
// Python's None is NaN in the numbers here (an empty string for the texts, -1 for the counts); the *_json functions
// write them as the Python gateway does (None as null).
#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "json.h"
#include "measure.h"

struct Result;

// ---- the block's spectrum ------------------------------------------------------------------------------------------

// The engine's 7-term Blackman-Harris window (engine/src/spectrum.cpp, with its source), periodic like the engine's,
// and its main-lobe half width in bins, the number of terms (measure.LOBE_BY_CODE[4]).
constexpr int kSweepLobe = 7;
void sweep_window(size_t n, std::vector<double>* w);
// One-sided power spectrum of a block (FS^2 per bin, a sine of peak amplitude A centred on a bin reads A^2/2), bins 0
// to n/2, and the window's equivalent noise bandwidth in bins, as meas_spectrum takes them (sweeper.py, power_spectrum).
void sweep_power_spectrum(const double* x, size_t n, std::vector<double>* p, double* enbw);
// The spectrum measurements of a block x of one input: meas_spectrum of its spectrum, or false when the band holds too
// few bins or the largest line in the band is not the tone (more than two main lobes away from freq_hz, as at a level
// below the noise or the hum) (sweeper.py, measure_point). The calibration part uses it too.
bool sweep_measure_point(const double* x, size_t n, double fs, double freq_hz, double f_lo, double f_hi,
                         int harmonics, MeasSpectrum* out);

// ---- the steps -----------------------------------------------------------------------------------------------------

// Any number of steps, settle and dwell, and any level up to full scale (plan Section 57): the steps only below a
// memory guard, the dwell only inside the input ring the sweep reads (run_sweep refuses it by name), the times inside
// 10^9 s so that their frame counts stay in 64 bits.
constexpr int kSweepMaxSteps = 10000000;
constexpr double kSweepTimeMax = 1e9;     // s
constexpr double kSweepLevelMax = 0.0;   // dBFS, full scale
constexpr int kSweepMaxHarmonics = 10;
constexpr int kSweepTwinSlots = 6;  // two tones play on the first free one of engine sources 0 to 5 (Source 1 to 6);
                                    // 6 and 7 are the inputs' rows and are never taken
constexpr int kSweepTwinPhases = 2;  // code 40 multitone sub-kind: zero phases, so that the two peaks meet (a1 + a2)
constexpr double kSweepSnrSmallSignalDb = 40.0;  // steps whose SNR exceeds this give the small-signal gain (Section 26.3)
constexpr double kSweepDrLevelDbfs = -60.0;      // the dynamic range is read within 1 dB of this level (plan, Eq. 104)

// The stimuli: one tone, or the twin tones (framework_plan.md, Table 66; interfaces.md, Section 26.3).
enum SweepStimulus { STIM_TONE = 0, STIM_SMPTE, STIM_DIN, STIM_AES17, STIM_CCIF, STIM_COUNT };
extern const char* const kSweepStimuli[STIM_COUNT];
int sweep_stimulus_code(const std::string& name);  // -1 for an unknown one

// The generator's levels from start to stop (dBFS, peak), rising by step_db; the last may fall short of the stop by
// less than a step; one level when start equals stop. NaN stands for a level that is not a number (or None). False,
// with the reason in *err (Python's ValueError), for levels that are not numbers, a start above the stop, a step that
// is not positive, a level above 0 dBFS, more than kSweepMaxSteps levels (a memory guard).
bool sweep_level_list(double start_dbfs, double stop_dbfs, double step_db, std::vector<double>* out, std::string* err);
// The frequencies: start_hz alone (has_stop false, or a stop equal to the start), or from start_hz to stop_hz evenly
// spaced on a logarithmic axis, both ends included, with at least per_decade points per decade. False with the reason
// for a frequency that is not positive, a stop not above the start, fewer than 1 point per decade, more than
// kSweepMaxSteps.
bool sweep_freq_list(double start_hz, bool has_stop, double stop_hz, double per_decade, std::vector<double>* out,
                     std::string* err);
// The order the runner uses: one frequency gives a plain sweep of level, one level a plain sweep of frequency
// (Section 26.3); otherwise the order asked for ("levels_inner" or "freqs_inner").
std::string sweep_effective_order(size_t n_levels, size_t n_freqs, const std::string& order);

struct SweepStep {
    int64_t outer;
    double level_dbfs, freq_hz;
};
// The steps: the levels inside the frequencies (one inner sweep of level per frequency) or the frequencies inside the
// levels. False with the reason beyond kSweepMaxSteps steps.
bool sweep_step_list(const std::vector<double>& levels, const std::vector<double>& freqs, const std::string& order,
                     std::vector<SweepStep>* out, std::string* err);

// The multitone's period in frames: the smallest power of two of at least one second, so that its bins, the
// frequencies the two tones are locked to, lie at most 1 Hz apart.
int64_t sweep_twin_period(double fs);
// The frequency of the multitone bin nearest f (gen_add_multitone, engine/src/generator.cpp).
double sweep_bin_lock(double f, double fs, int64_t period);
// The two tones of a twin-tone step, lower first, locked to the multitone's bins, the step's level being the peak of
// the two together: a_low + a_high = 10^(L/20). freq[2], amp[2].
void sweep_twin_tones(int stimulus, double f, double level_dbfs, double fs, double freq[2], double amp[2]);
// The rms of a step's stimulus in FS: a tone's peak over sqrt 2; two tones' sqrt((a1^2 + a2^2) / 2).
double sweep_stimulus_rms(int stimulus, double level_dbfs, double freq_hz, double fs);
// A step's dwell in seconds (framework_plan.md, Section 90, Eq. 338): the longer of the Dwell and 16 periods of the
// step's lowest tone, the tone itself or the lower of the two sweep_twin_tones gives (for SMPTE, DIN and AES17 the
// method's tone, or the frequency swept where that is lower; for CCIF the frequency swept).
double sweep_step_dwell_s(int stimulus, double dwell_s, double freq_hz, double fs);

// ---- the harmonics slot (interfaces.md, Section 26.2) --------------------------------------------------------------

constexpr int kSweepHarmColumns = 25;
constexpr int kSweepHarmInfoOffset = 152;  // HarmonicsResultInfo in the buffer header: the request's number first
constexpr int64_t kSweepInputFilteredBit = 1048576;
constexpr int64_t kSweepWindowUnit = 65536;

// iargs[2] of code 97: the channel mask, the window (0 whole periods, 1 Hann) and the input (raw or filtered).
int64_t sweep_harmonics_iarg(uint32_t mask, int window_code, bool filtered);

struct SweepHarmRow {
    bool valid;
    double freq_hz;
    int64_t frames, periods;
    double thd;
    double amps[10], phases[10];  // harmonics 1 to 10; 0 above K or above 0.49 fs
    bool brk;                     // the result's break flag (RESF_BREAK), set by the service
};
// The rows of a harmonics result, one per input channel, or false when the result is not that of request number
// `request` (another client asked since) or there is no result (r null).
bool sweep_harmonics_rows(const Result* r, uint64_t request, std::vector<SweepHarmRow>* out);

// ---- points and readings -------------------------------------------------------------------------------------------

struct SweepPoint {
    int64_t index, outer;
    double level_dbfs, freq_hz;
    bool has_tones;
    double tones_hz[2];
    double input_dbfs, gain_db, phase_deg, thdn_db, thdn_pct, thd_db, thd_pct, snr_db, noise_dbfs;
    std::vector<double> hd_dbc;  // harmonics 2 to K
    double imd_pct, d2_pct, d3_pct, ref_dbfs;
    bool clipped;
    std::string stopped_by;  // "" for None
    int64_t frames;          // -1 for None
    bool brk;
    // how the automatic level ended the point (auto_level.h's AutoLevelMark: 0 in the band, 1 at a ceiling, 2 at a turn,
    // 3 at the count of tries, 4 left out as still overflowing; framework_plan.md, Section 143.7), -1 without it; its
    // level_dbfs is then the drive the point was measured at
    int auto_mark;
};

// A step's record before it is measured: every measured value null.
SweepPoint sweep_blank_point(int64_t index, int64_t outer, double level_dbfs, double freq_hz, int k);
// The fundamental and harmonics 2 to K of a tone step from the corrected amplitudes a_1 .. a_K (FS peak, amps[10]) and
// the fundamental's phase (rad, NaN for None): the received level, the gain, the phase and THD over the harmonics
// below 0.49 fs.
void sweep_fill_harmonics(SweepPoint* rec, const double* amps, double phase_rad, int k, double fs, double f);
// THD+N, the SNR and the noise of a tone step from meas_spectrum (m null: the tone was not found).
void sweep_fill_spectrum(SweepPoint* rec, const MeasSpectrum* m);
// IMD, d2 and d3 of a twin-tone step from meas_intermod (an invalid result: the second tone was not found).
void sweep_fill_intermod(SweepPoint* rec, const MeasIntermod* im);

// Whether a step's gain stands clear of the noise: its SNR exceeds 40 dB, or, for two tones, whose SNR is not
// measured, it has a gain; and its input did not clip.
bool sweep_clear(const SweepPoint& p);
// The median gain of the steps whose gain stands clear of the noise; NaN without such a step.
double sweep_small_signal_gain(const std::vector<SweepPoint>& points);
double sweep_median(std::vector<double> v);  // Python's statistics.median of a list that is not empty

struct SweepReadings {
    int64_t outer;
    std::string kind;  // "level" or "frequency"
    double freq_hz, level_dbfs;
    int64_t steps;
    double small_signal_gain_db, compression_dbfs, compression_input_dbfs, thdn_target_pct, thdn_target_dbfs,
        least_thdn_db, least_thdn_pct, least_thdn_dbfs, least_thdn_hz, dynamic_range_db, largest_unclipped_dbfs,
        clipped_dbfs;
    std::string stopped_by;  // "" for None
};
// The readings of one inner sweep (Section 26.3) from its points taken in the order of its own variable, which rises:
// the order measured, but for the steps the automatic refinement inserted (framework_plan.md, Section 108.10). kind is
// "level" for an inner sweep of level, "frequency" for one of frequency; thdn_target_pct NaN for None.
SweepReadings sweep_readings(const std::vector<SweepPoint>& points, const std::string& kind, double thdn_target_pct,
                             int64_t outer, double outer_value);
// The readings of every inner sweep that has points, in the order of the outer values.
std::vector<SweepReadings> sweep_all_readings(const std::vector<SweepPoint>& points, const std::string& order,
                                              const std::vector<double>& levels, const std::vector<double>& freqs,
                                              double thdn_target_pct);

// The stop rules' limits (Section 26.3), NaN where not set.
struct SweepStops {
    double thdn_db, compression_db, max_vrms, max_w, load_ohm;
};
// The stop rule a step meets, or "": clipping, the THD+N limit, the compression limit (in an inner sweep of level,
// against the median gain of the earlier steps that stand clear of the noise, at least three of them).
std::string sweep_stop_rule(const SweepStops& stops, const SweepPoint& rec, const std::vector<SweepPoint>& earlier,
                            bool level_kind);
const char* sweep_rule_words(const std::string& rule);
// The output limits checked before the sweep starts: "" or the reason the sweep is refused, naming the first step that
// would exceed a limit (V rms = K_out x the stimulus's rms in FS for the largest K_out among the outputs played on,
// P = V_rms^2 / R, plan Eq. 105). k_out[32]: K in V/FS of each output, NaN or 0 where it has none.
std::string sweep_output_limit_refusal(const SweepStops& stops, uint32_t outputs, int stimulus,
                                       const std::vector<SweepStep>& steps, const double* k_out, double fs);

// ---- messages ------------------------------------------------------------------------------------------------------

yyjson_mut_val* sweep_point_json(yyjson_mut_doc* d, const SweepPoint& p);
yyjson_mut_val* sweep_readings_json(yyjson_mut_doc* d, const SweepReadings& r);
// Python's format(v, ".{prec}g") ("g" with 6 digits by default), as the messages write numbers.
std::string sweep_fmt_g(double v, int prec = 6);
// Python's float % for a positive divisor (the result has the divisor's sign).
double sweep_py_mod(double x, double m);
