// The harmonics from a synchronised sweep (interfaces.md, Section 13.3; framework_plan.md, Section 46): the levels of
// the 2nd to the K-th harmonic against frequency, read from the impulse result of a synchronised sweep, where the
// deconvolution places the k-th harmonic's response L ln k ahead of the linear response (Eq. 165). Plain functions on
// the saved impulse (FraImpulse), so that gateway/checks/sweep_harmonics_check.cpp can feed them known responses.
//
// The method and its sources. An exponential sweep x(t) = sin(phi(t)) whose instantaneous frequency is
// f(t) = f1 exp(t / L) reaches k f at the time L ln k after it reaches f. A device that distorts adds to its output a
// k-th harmonic sin(k phi(t)) filtered by that harmonic's own path, and deconvolving the output by the sweep therefore
// leaves every harmonic's impulse response at a fixed place, L ln k ahead of the linear one: A. Farina, "Simultaneous
// measurement of impulse response and distortion with a swept-sine technique", 108th AES Convention, Paris, February
// 2000, preprint 5093, p. 6 (the time delay "Delta t = T ln(N) / ln(omega2 / omega1)" for the N-th order, the same
// L ln N with L = T / ln(omega2 / omega1); read from the copy notes/framework/sources/distortion/farina/134-AES00.pdf,
// plan reference [A5]). For the shifted fundamental and the k-th harmonic to be in phase as well, f1 L must be a whole
// number: A. Novak, L. Simon, P. Lotton, "Synchronized Swept-Sine: Theory, Application, and Implementation", J. Audio
// Eng. Soc. 63(10), 786-798 (2015), https://doi.org/10.17743/jaes.2015.0071, Section 3.4, Eqs. (31) and (32)
// (k = round(f1 T~ / ln(f2 / f1)) for the length T~ asked for), Eq. (33) (x(t) = sin(2 pi f1 L exp(t / L)) with
// L = k / f1), Section 3.6, Eq. (34) (Delta t_n = L ln n) and Eq. (35) (f_i(t) = f1 exp(t / L)); the higher-harmonic
// responses h_n(t) of Eq. (10), y(t) = sum_n sin(n phi(t)) * h_n(t), are what the windows below cut out (read from
// the authors' version, HAL hal-02504321, pp. 4-9, notes/framework/sources/distortion/novak2/2015_JAES_sweep.pdf, plan
// reference [A6]). Symbols: Novak's L, f1, f2 and n are L, f1 (or s1), f2 (or s2) and k here.
#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "fra_calc.h"
#include "json.h"

struct SweepHarmonic {
    int k;
    double low_hz, high_hz;   // its range (Eq. 169); low > high when it is read nowhere
    double offset_ms;         // -1000 L ln k: its place relative to the linear response
    std::vector<double> dbc;  // its level at each frequency (dB re the fundamental), NaN outside its range
    std::vector<double> noise_dbc;  // the noise floor of that reading (Eq. 172), NaN outside its range or without one
};

struct SweepHarmonics {
    bool ok = false;  // computed: the complete impulse result of a synchronised sweep (excitation 0)
    uint64_t run = 0;
    int sample_rate = 0;
    double low_hz = 0.0, high_hz = 0.0;
    double rate_constant_s = 0.0;                       // L
    // K = min(5, floor(f2/f1)); below 2 no levels. The cap of 5 is the plan's design choice (Table 90: the harmonics
    // that the Sweeps page and the Meters page read); floor(f2/f1) is the highest k whose k-th harmonic of the band's
    // lowest frequency still lies inside the swept band, so that its response was excited at all.
    int highest = 1;
    double window_ms = 0.0, pre_ms = 0.0;               // w and p of Eq. (167)
    // 1 / (w + p): a window of length T_w resolves frequencies about 1 / T_w apart (the bin spacing of an
    // unpadded transform of that length), so the levels are smoothed over about this width.
    double resolution_hz = 0.0;
    // f_j = f1 2^(j/24) up to f2: 24 points per octave (plan Eq. 168; the plan's design choice, Table 90).
    std::vector<double> freq_hz;
    std::vector<double> thd_dbc;                        // Eq. (170), NaN where no harmonic is read
    std::vector<double> thd_noise_dbc;                  // the THD's floor, from the same harmonics' floors
    double noise_from_ms = 0.0;                         // where the noise window starts (ms from the origin), NaN: none
    std::vector<SweepHarmonic> harmonics;               // k = 2 .. K
    std::vector<int> cut;                               // the harmonics whose window starts before the first frame
    bool filter_corrected = false;
    std::string message;                                // empty, or why some or all are missing, with the remedy
};

// L of the engine's synchronised sweep for the band f1 .. f2 and the length played (gen_sweep_frames): f1 L is the whole
// number of cycles round(f1 T / ln(f2/f1)), at least 1. This is Novak, Simon and Lotton's rule (J. Audio Eng. Soc.
// 63(10), 786-798, 2015, https://doi.org/10.17743/jaes.2015.0071, Section 3.4, Eq. (32), k = round(f1 T~ / ln(f2/f1)),
// and Eq. (33), L = k / f1), and must give the L the engine used (engine/src/generator.cpp, gen_sweep_frames), since
// every harmonic's place L ln k is computed from it.
double sweep_rate_constant(double f1, double f2, double played_s);

// The levels from a saved impulse (Eqs. 167 to 170). ok is false, with no message, for another excitation, a partial
// impulse or an invalid band. `unfilter`, when not null, is the input filter's response ratio during the run: each
// level is multiplied by |F(f)| / |F(k f)| (interfaces.md, Section 20.4).
SweepHarmonics sweep_harmonics(const FraImpulse& imp, const FilterRatio* unfilter);

// The message `fra_harmonics` (interfaces.md, Section 13.3).
yyjson_mut_val* sweep_harmonics_json(yyjson_mut_doc* d, const SweepHarmonics& h);
