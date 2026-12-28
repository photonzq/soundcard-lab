// Decay views of a measured impulse response (interfaces.md, Section 13.10; framework_plan.md, Section 122): the
// spectrum of what is left of the response after a delay, slice by slice, as REW computes its spectral decay and its
// waterfall (framework_plan.md, Table 304): the sliding window, a Hann left side of the rise time ending at the delay
// and a Tukey 0.25 right side, moved whole from slice to slice (Eq. 481); the cumulative spectral decay, its right end
// held where the first slice's ends (Eq. 480); and the burst decay, the envelope of the response through a Gaussian
// band of 1/3 or 1/6 octave around each frequency, read in periods of that frequency (Eqs. 483 and 484). The reference
// is the impulse's peak. Plain functions on the saved impulse (FraImpulse), so that
// gateway/checks/decay_views_check.cpp can feed them responses of known decay.
//
// The views follow REW's help (J. Mulcahy, Room EQ Wizard, freeware, help pages read on 27 December 2026):
//   - "Waterfall Graph", https://www.roomeqwizard.com/help/help_en-GB/html/graph_waterfall.html, section "How a
//     Fourier Waterfall Plot is Generated": each slice the spectrum of the response under a window of a left side
//     (Hann by default) ending at the reference and a right side (Tukey 0.25, flat for 75 % of its width and a Hann
//     half over the last 25 %); the overall width, left plus right, sets the frequency resolution; the window moves
//     by the time range over the slices less one (300 ms over 51 slices, 6 ms a step); "Rise Time" is the left
//     side's whole width and "Window" the right side's; CSD mode anchors the window's right end and moves only its
//     left side, and its window should be longer than the time range. Section "How a Burst Decay Waterfall Plot is
//     Generated": the response convolved with a complex Morlet wavelet (a Gaussian-windowed complex exponential) of
//     1/3 or 1/6 octave bandwidth, its envelope read on an axis of periods, at 48 points per octave from 10 Hz up to
//     where the burst's band stays below half the sample rate; 40 periods over 201 slices are 0.2 periods a step;
//   - "Spectral Decay Graph", https://www.roomeqwizard.com/help/help_en-GB/html/graph_csd.html: 96 points per octave
//     with 1/48 octave smoothing, the window's reference point the impulse's peak.
// Where this file departs from REW (the top frequency, the burst's level scale) is said at the code.
#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "fra_calc.h"
#include "json.h"

enum class DecayView { Window, Csd, Burst };

// A request as the page sends it (interfaces.md, Section 13.10); every field has the Room case's value by default.
// The Room case is the user's choice (framework_plan.md, Section 122.7): REW's default rise time of 100 ms and its
// 1/48 octave smoothing at 96 points per octave, its example of 300 ms in 51 slices and of a burst span of 40
// periods, a window of 500 ms (a resolution of 1 / (0.1 s + 0.5 s) = 1.67 Hz, Eq. 481) and a burst of 1/3 octave.
// The limits in the comments (2 to 401 slices, 1 to 192 points per octave) are design choices of the interface.
struct DecayRequest {
    DecayView view = DecayView::Window;
    double low_hz = 20.0, high_hz = 20000.0;      // the band shown; clipped to the response's rate
    double rise_ms = 100.0;                        // the left side's width before the delay (window, csd)
    double window_ms = 500.0;                      // the right side's width after the delay, REW's Window (window, csd)
    double range_ms = 300.0;                       // the last slice's delay (window, csd)
    int slices = 51;                               // slices, 2 to 401
    int ppo = 96;                                  // points per octave, 1 to 192
    int smoothing = 48;                            // 1/N octave smoothing (window, csd); 0 for none
    int bandwidth = 3;                             // the burst decay's band, 1/3 (3) or 1/6 (6) octave
    double periods = 40.0;                         // the burst decay's last slice, in periods
};

struct DecayResult {
    bool ok = false;
    std::string error;                             // why nothing was computed
    std::vector<double> freq_hz;                   // the points, rising
    std::vector<double> delays;                    // each slice's delay: ms, or periods for the burst decay
    std::vector<std::vector<double>> levels;       // [slice][point], dB of the response's gain; NaN where none
    // 1 / (rise + window) is the first slice's resolution, REW's "overall width of the window ... determines the
    // frequency resolution" (graph_waterfall.html), framework_plan.md, Eq. 481.
    double resolution_hz = 0.0;                    // 1 / (rise + window) (window, csd); 0 for the burst decay
    double peak_ms = 0.0;                          // the reference, the impulse's peak, relative to the origin (ms)
    std::string note;                              // empty, or what the user should know (points left out)
};

// The view from its name, "window", "csd" or "burst"; false for another name.
bool decay_view_of(const std::string& name, DecayView* out);
const char* decay_view_name(DecayView v);

// The sentence that refuses the request, or "" when it can be computed from the impulse.
std::string decay_refusal(const FraImpulse& imp, const DecayRequest& rq);

// The slices (the request refused gives ok false and the refusal as error).
DecayResult decay_compute(const FraImpulse& imp, const DecayRequest& rq);

// The burst decay's wavelet width in periods of its frequency for a band of 1/N octave (Eq. 484):
// sigma_t f = sqrt(ln 2) / (pi (2^(b/2) - 2^(-b/2))), b = 1/N.
// Derivation (framework_plan.md, Section 122.2): the band b is taken as the wavelet's -3 dB (half-power) width. The
// Gaussian exp(-t^2 / (2 sigma_t^2)) has the spectrum exp(-(f' - f)^2 / (2 sigma_f^2)) with sigma_f = 1/(2 pi sigma_t);
// its power exp(-(f' - f)^2 / sigma_f^2) halves where (f' - f)^2 = sigma_f^2 ln 2, so the -3 dB width is
// 2 sigma_f sqrt(ln 2). Setting it equal to the band from f 2^(-b/2) to f 2^(b/2), f (2^(b/2) - 2^(-b/2)), gives
// sigma_f = f (2^(b/2) - 2^(-b/2)) / (2 sqrt(ln 2)) and sigma_t f = f / (2 pi sigma_f) = the formula above. For
// b = 1/3: 2^(1/6) - 2^(-1/6) = 0.23156, so sigma_t f = 0.83255 / (pi x 0.23156) = 1.1444 periods; for b = 1/6,
// 2.2927 periods (the values decay_views_check compares, Table 306). REW names the bandwidth but not how it is
// measured on the wavelet; the -3 dB width is this program's reading.
double decay_wavelet_periods(int bandwidth);

// The message fra_decay (interfaces.md, Section 13.10); revision is echoed as it came (null when absent).
yyjson_mut_val* decay_json(yyjson_mut_doc* d, const DecayResult& r, const DecayRequest& rq, uint64_t run,
                           yyjson_val* revision);
