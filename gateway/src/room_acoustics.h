// Room-acoustic parameters from a measured impulse response (interfaces.md, Section 13.4; framework_plan.md, Section
// 47): in octave bands and broadband, the decay curve by Schroeder's backward integration after Lundeby's truncation
// and compensation of the noise, the reverberation times EDT, T20 and T30 from fits to it, the clarities C50 and C80,
// the definition D50 and the centre time Ts. Plain functions on the saved impulse (FraImpulse), so that
// gateway/checks/room_acoustics_check.cpp can feed them known decays.
//
// The parameters are those of ISO 3382-1:2009, "Acoustics - Measurement of room acoustic parameters - Part 1:
// Performance spaces", as the open-source counterparts that implement them cite it, each named where the code
// uses it in room_acoustics.cpp:
//   - pyfar v0.8.1 (MIT), https://github.com/pyfar/pyfar/blob/v0.8.1/pyfar/dsp/dsp.py,
//     find_impulse_response_start, lines 1568-1708: the start 20 dB below the peak (ISO 3382-1:2009, p. 22, as
//     pyfar cites it at lines 1575 and 1604-1605);
//   - pyrato v1.1.0 (MIT), https://github.com/pyfar/pyrato/blob/v1.1.0/pyrato/edc.py: intersection_time_lundeby and
//     _intersection_time_lundby, lines 862-1367 (Lundeby's truncation), energy_decay_curve_lundeby, lines 367-533
//     (the truncated Schroeder integral with Lundeby's compensation), _schroeder_integration, lines 148-187;
//   - pyrato v1.1.0, https://github.com/pyfar/pyrato/blob/v1.1.0/pyrato/parameters.py:
//     reverberation_time_linear_regression, lines 11-108 (the ranges of EDT, T20 and T30), clarity, lines 110-199,
//     definition, lines 277-362, and center_time, lines 1088-1163 (C50, C80, D50 and Ts, each cited there to ISO 3382).
// The decay curve is M. R. Schroeder's backward integration ("New Method of Measuring Reverberation Time", J. Acoust.
// Soc. Am. 37(3), 409-412, 1965, https://doi.org/10.1121/1.1909343, as pyrato cites it in parameters.py, lines
// 1138-1140), and the truncation is that of A. Lundeby, T. E. Vigran, H. Bietz and M. Vorlander, "Uncertainties of
// Measurements in Room Acoustics", Acta Acustica united with Acustica 81(4), 344-355, 1995 (no DOI; as pyrato cites
// it in edc.py, lines 432-434).
#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "fra_calc.h"
#include "json.h"

// One band's results; a value that cannot be given is NaN, with the reason in `note`.
struct RoomBand {
    std::string label;          // "63" .. "8k" (nominal octave), or "broadband"
    double centre_hz = 0.0;     // the exact base-10 midband frequency, 0 for broadband
    double low_hz = 0.0, high_hz = 0.0;  // the band's edges (broadband: the measurement's band)
    double edt_s = 0.0, t20_s = 0.0, t30_s = 0.0;  // reverberation times
    double r_edt = 0.0, r_t20 = 0.0, r_t30 = 0.0;  // the fits' correlation coefficients
    // The curvature of the decay, in percent: 0 for a single exponential (a straight line in dB), positive when the
    // later part decays more slowly, as in a coupled or non-diffuse room. The plan (Section 47) lists it among the
    // ISO 3382-1 items [AC1].
    double curvature_pct = 0.0;                    // 100 (T30 / T20 - 1)
    // C50 and C80: early (first 50 or 80 ms) over late energy, in dB; D50: early (50 ms) over total energy; Ts: the
    // centre of gravity of the squared response, in ms (room_acoustics.cpp, room_band, for the formulas and sources).
    double c50_db = 0.0, c80_db = 0.0, d50 = 0.0, ts_ms = 0.0;
    double inr_db = 0.0;        // the decay's start over the noise level (dB), from Lundeby's envelope
    double crossing_ms = 0.0;   // Lundeby's truncation point after the start (ms)
    std::string note;           // empty, or why a value is missing or doubtful
    std::vector<double> decay_db;  // the decay curve every `decay_step_ms` from the start, up to the truncation
};

struct RoomResult {
    bool ok = false;            // computed (an impulse result with a response to analyse)
    uint64_t run = 0;
    int sample_rate = 0;
    // (the 20 dB threshold as pyfar's find_impulse_response_start cites ISO 3382-1:2009, p. 22; room_acoustics.cpp)
    double start_ms = 0.0;      // the response's start relative to the origin (ISO 3382-1: the first rise to -20 dB)
    double end_ms = 0.0;        // the last frame analysed relative to the origin
    double decay_step_ms = 0.0; // the decay curves' step
    std::vector<RoomBand> bands;  // broadband first, then the octaves analysed
    std::string message;        // empty, or why nothing or little was computed
};

// The analysis of a saved impulse (Section 13.4). ok is false, with no message, for a partial impulse.
RoomResult room_acoustics(const FraImpulse& imp);

// The parameters of one band's squared response e (sampled at fs, from the response's start, bandwidth_hz wide) - for
// the checks.
RoomBand room_band(const std::vector<double>& e, double fs, double bandwidth_hz, double decay_step_ms);

// The message `fra_room` (interfaces.md, Section 13.4).
yyjson_mut_val* room_acoustics_json(yyjson_mut_doc* d, const RoomResult& r);
