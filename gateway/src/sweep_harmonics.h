// The harmonics from a synchronised sweep (interfaces.md, Section 13.3; framework_plan.md, Section 46): the levels of
// the 2nd to the K-th harmonic against frequency, read from the impulse result of a synchronised sweep, where the
// deconvolution places the k-th harmonic's response L ln k ahead of the linear response (Eq. 159). Plain functions on
// the saved impulse (FraImpulse), so that gateway/checks/sweep_harmonics_check.cpp can feed them known responses.
#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "fra_calc.h"
#include "json.h"

struct SweepHarmonic {
    int k;
    double low_hz, high_hz;   // its range (Eq. 163); low > high when it is read nowhere
    double offset_ms;         // -1000 L ln k: its place relative to the linear response
    std::vector<double> dbc;  // its level at each frequency (dB re the fundamental), NaN outside its range
    std::vector<double> noise_dbc;  // the noise floor of that reading (Eq. 166), NaN outside its range or without one
};

struct SweepHarmonics {
    bool ok = false;  // computed: the complete impulse result of a synchronised sweep (excitation 0)
    uint64_t run = 0;
    int sample_rate = 0;
    double low_hz = 0.0, high_hz = 0.0;
    double rate_constant_s = 0.0;                       // L
    int highest = 1;                                    // K = min(5, floor(f2/f1)); below 2 no levels
    double window_ms = 0.0, pre_ms = 0.0;               // w and p of Eq. (161)
    double resolution_hz = 0.0;                         // 1 / (w + p)
    std::vector<double> freq_hz;                        // f_j = f1 2^(j/24) up to f2
    std::vector<double> thd_dbc;                        // Eq. (164), NaN where no harmonic is read
    std::vector<double> thd_noise_dbc;                  // the THD's floor, from the same harmonics' floors
    double noise_from_ms = 0.0;                         // where the noise window starts (ms from the origin), NaN: none
    std::vector<SweepHarmonic> harmonics;               // k = 2 .. K
    std::vector<int> cut;                               // the harmonics whose window starts before the first frame
    bool filter_corrected = false;
    std::string message;                                // empty, or why some or all are missing, with the remedy
};

// L of the engine's synchronised sweep for the band f1 .. f2 and the length played (gen_sweep_frames): f1 L is the whole
// number of cycles round(f1 T / ln(f2/f1)), at least 1.
double sweep_rate_constant(double f1, double f2, double played_s);

// The levels from a saved impulse (Eqs. 161 to 164). ok is false, with no message, for another excitation, a partial
// impulse or an invalid band. `unfilter`, when not null, is the input filter's response ratio during the run: each
// level is multiplied by |F(f)| / |F(k f)| (interfaces.md, Section 20.4).
SweepHarmonics sweep_harmonics(const FraImpulse& imp, const FilterRatio* unfilter);

// The message `fra_harmonics` (interfaces.md, Section 13.3).
yyjson_mut_val* sweep_harmonics_json(yyjson_mut_doc* d, const SweepHarmonics& h);
