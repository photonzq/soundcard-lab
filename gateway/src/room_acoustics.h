// Room-acoustic parameters from a measured impulse response (interfaces.md, Section 13.4; framework_plan.md, Section
// 47): in octave bands and broadband, the decay curve by Schroeder's backward integration after Lundeby's truncation
// and compensation of the noise, the reverberation times EDT, T20 and T30 from fits to it, the clarities C50 and C80,
// the definition D50 and the centre time Ts. Plain functions on the saved impulse (FraImpulse), so that
// gateway/checks/room_acoustics_check.cpp can feed them known decays.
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
    double curvature_pct = 0.0;                    // 100 (T30 / T20 - 1)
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
