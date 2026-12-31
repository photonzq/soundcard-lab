// Pure numerical and formatting functions of the FRA part (a port of frontend/scm_client/fra.py and the FRA helpers of
// frontend/gateway.py: _thd_follows, _renormalize, _gate_divide, _fra_unfilter; interfaces.md, Sections 13 and 20.4).
#pragma once

#include <complex>
#include <cstdint>
#include <string>
#include <vector>

#include "engine_link.h"
#include "input_filter.h"
#include "json.h"

// Saved impulse response from RES_IMPULSE (scm_client/fra.py, ImpulseResponse).
struct FraImpulse {
    uint64_t run;
    double level_dbfs, low_hz, high_hz, sweep_s, tail_s;
    int64_t first_frame, end_frame, peak_frame;
    int32_t sample_rate;
    uint32_t output, response;
    int32_t reference;
    uint32_t excitation;
    double rms_dbfs;      // the excitation's rms as played, dB re a full-scale sine's rms; NaN for the external trigger
    uint32_t periods;     // periodic excitations: the periods averaged; 0 otherwise
    bool level_rms;       // the level was asked for as the rms
    bool filtered;        // RESF_FILTERED on the impulse result
    bool partial;         // RESF_PARTIAL: the impulse of the periods averaged so far (Section 13.2)
    bool has_unfilter;    // unfilter holds the input filter's H_response / H_reference as set during this run
    FilterRatio unfilter;
    std::vector<float> samples;
    std::vector<float> noise;  // the noise impulse on the same frames (the slot's second channel), or empty (plan 43)
    // The unity path's impulse on the same frames (the slot's last channel, flagged RESF_UNITY), or empty: what the
    // engine's division gives for its reference divided by itself, which the gate cuts as it cuts the impulse to give
    // the gate's own error (fra_impulse_review.md, finding 1, option D).
    std::vector<float> unity;
    // The band the excitation played and the division regularised over (layout version 16): low_hz to high_hz, the
    // analysis band, widened by the margins asked for (option B). A synchronised sweep's rate follows from it.
    double excite_low_hz = 0.0, excite_high_hz = 0.0;
};

// Gated frequency response from a saved impulse (ImpulseResponse.gate, plus optional filter / calibration corrections).
struct FraGateResult {
    bool ok;
    std::string error;
    double start_ms, end_ms, taper_ms, gate_resolution_hz;
    bool at_peak;
    bool filter_corrected;
    bool equaliser_corrected;
    std::vector<double> freq_hz;
    std::vector<double> mag_db;
    std::vector<double> phase_deg;            // NaN where Python emits None
    std::vector<double> unwrapped_phase_deg;  // NaN where Python emits None
    // The SNR of each point in dB (plan Section 45.6, Eq. 163): |H|^2 over the gated noise impulse's power averaged over
    // +-1/12 octave (at least the bin and its two neighbours); empty when the impulse has no noise impulse.
    std::vector<double> snr_db;
    // The gate's own error at each point (fra_impulse_review.md, finding 1, option D): the gain in dB and the phase in
    // degrees of the impulse's unity path, delayed to the impulse's peak, through the same gate with its phase origin
    // at the peak; empty when the impulse has no unity path or the gate leaves out the peak.
    std::vector<double> gate_error_db, gate_error_deg;
};

// Unpack RES_IMPULSE (ImpulseResultInfo at byte 152 and float32 samples). Returns false if the header or length is bad.
bool fra_impulse_from_result(const Result& r, FraImpulse* out);

// Impulse metadata message (ImpulseResponse.message(): type "fra_impulse").
yyjson_mut_val* fra_impulse_json(yyjson_mut_doc* d, const FraImpulse& imp);

// Gated frequency response of a saved impulse (ImpulseResponse.gate). On invalid gate settings, returns ok = false with
// the exact error message of fra.py.
FraGateResult fra_impulse_gate(const FraImpulse& imp, double start_ms, double end_ms, double taper_ms, bool at_peak);

// Gated response JSON message (type "fra_gate"); copies revision if non-null.
yyjson_mut_val* fra_gate_json(yyjson_mut_doc* d, const FraImpulse& imp, const FraGateResult& g,
                              yyjson_val* revision);

// 32-bit float IEEE WAV file with fmt, fact, cue (at -first_frame) and data chunks (ImpulseResponse.wav()).
std::string fra_impulse_wav(const FraImpulse& imp);

// Divide a gated impulse response by H(f) (gateway.py, _gate_divide; Section 20.4).
void fra_gate_divide(FraGateResult* res, const FilterRatio& ratio);

// Row 6 (THD, dB) updated after rows 7..9 (HD2..HD4, dBc) were corrected (gateway.py, _thd_follows).
void fra_thd_follows(const std::vector<std::vector<double>>& measured, std::vector<std::vector<double>>* corrected);

// Divide H1's and H2's gains (rows 1 and 3) by the magnitude of a correction's value at 1 kHz (gateway.py,
// _renormalize, which divided the phases, rows 2 and 4, by its phase too; the normalization at 1 kHz divides the gain
// only since framework_plan.md, Section 115).
void fra_renormalize(std::vector<std::vector<double>>* rows, std::complex<double> h1k);

// Divide a stepped-sine FRA result measured on the filtered input by the applied input filter's response
// (gateway.py, _fra_unfilter; Section 20.4); a normalized result by that response divided by its magnitude at 1 kHz,
// so that its gain stays normalized there and its phase is the corrected one (plan Section 115).
void fra_unfilter(std::vector<std::vector<double>>* rows, int response, int ref, bool normalized);

// Constant-Q fractional-octave power smoothing of a frequency response (scm_client/fra.py, smooth_fractional_octave).
std::vector<double> fra_smooth_fractional_octave(const std::vector<double>& freqs, const std::vector<double>& mag_db,
                                                 double bands_per_octave);

// Direct-IFFT impulse and step response from a measured frequency response (e.g. stepped-sine FRA).
// Interpolates log-magnitude vs log(f) and unwrapped phase vs f onto a uniform FFT grid, handles the DC band
// (hold or smooth AC taper) and high-frequency roll-off taper, and returns h[n] * fs (1/s) and cumulative step s[n].
// The defaults (48 kHz, DC held, 5 ms before and 50 ms after t = 0) are design choices; fra_time_from_response
// raises the rate when it does not exceed 2.05 times the highest frequency and clamps the window (fra_calc.cpp).
// oversample pads the spectrum with zeros to that many times its length, so that the samples come that many times as
// finely (framework_plan.md, Section 180.2, Eq. 579): 4, the user's choice, by default; 1 gives one sample per sample
// period, as before; at most 8.
struct FraTimeRequest {
    std::vector<double> freq_hz;
    std::vector<double> mag_db;
    std::vector<double> phase_deg;
    double sample_rate = 48000.0;
    bool dc_hold = true;
    double pre_ms = 5.0;
    double post_ms = 50.0;
    uint32_t oversample = 4;
};

struct FraTimeResult {
    bool ok = false;
    std::string error;
    std::string warning;
    double sample_rate = 0.0;  // the rate of the samples returned: oversample times the rate transformed at
    uint32_t n_fft = 0;        // the length of the inverse transform, padded
    uint32_t oversample = 1;   // the factor the spectrum was padded by (framework_plan.md, Section 180.2)
    double t0_ms = 0.0;
    double dt_ms = 0.0;
    std::vector<double> impulse;
    std::vector<double> step;
    double steady_state = 0.0;
    double peak_impulse = 0.0;
    double peak_time_ms = 0.0;
    double step_overshoot_pct = std::numeric_limits<double>::quiet_NaN();
    double step_rise_ms = std::numeric_limits<double>::quiet_NaN();
};

FraTimeResult fra_time_from_response(const FraTimeRequest& rq);

// The Time response of a measured impulse, the FRA page's newest (framework_plan.md, Section 180.3, way (a), the
// user's choice; the page's Impulse response panel still draws the samples as measured): the window from pre_ms before
// the origin (the peak with at_peak, else t = 0) to post_ms after it, oversample times as finely by padding the
// spectrum of a stretch around the window with zeros (Eq. 579); the impulse times ratio (the units' scale the page
// applies) and times the rate, in 1/s, the step the running sum from the window's start, steady_state the last step
// value sent.
struct FraTimeMeasuredRequest {
    bool at_peak = false;
    double pre_ms = 5.0;
    double post_ms = 50.0;
    double ratio = 1.0;
    uint32_t oversample = 4;
};

FraTimeResult fra_time_from_impulse(const FraImpulse& imp, const FraTimeMeasuredRequest& rq);

// Minimum phase, excess phase, and minimum/excess group delay from a measured frequency response via Bode's
// log-frequency Hilbert integral (FFT linear convolution on a padded uniform ln(f) grid with clamped band-edge
// log-magnitude slope continuation).
// The integral and its sources (Bode 1945, Eq. (14-11); Bechhoefer 2011; Astrom and Murray, Eqs. (10.9) and (10.10))
// are given at bode_cell_weight in fra_calc.cpp; the excess phase is the measured phase minus the minimum phase, and
// the excess group delay its group delay, the quantities Room EQ Wizard's help on minimum phase describes.
struct FraMinPhaseRequest {
    std::vector<double> freq_hz;
    std::vector<double> mag_db;
    std::vector<double> phase_deg;  // optional: when provided, excess_phase_deg and excess_gd_s are computed
    bool phase_unwrapped = false;   // true when phase_deg is already continuous/unwrapped
};

struct FraMinPhaseResult {
    bool ok = false;
    std::string error;
    std::vector<double> min_phase_deg;
    std::vector<double> excess_phase_deg;
    std::vector<double> min_gd_s;
    std::vector<double> excess_gd_s;
};

FraMinPhaseResult fra_min_phase(const FraMinPhaseRequest& rq);
