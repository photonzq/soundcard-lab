// Decay views of a measured impulse response (interfaces.md, Section 13.10; framework_plan.md, Section 122): the
// spectrum of what is left of the response after a delay, slice by slice, as REW computes its spectral decay and its
// waterfall (framework_plan.md, Table 304): the sliding window, a Hann left side of the rise time ending at the delay
// and a Tukey 0.25 right side, moved whole from slice to slice (Eq. 481); the cumulative spectral decay, its right end
// held where the first slice's ends (Eq. 480); and the burst decay, the envelope of the response through a Gaussian
// band of 1/3 or 1/6 octave around each frequency, read in periods of that frequency (Eqs. 483 and 484). The reference
// is the impulse's peak. Plain functions on the saved impulse (FraImpulse), so that
// gateway/checks/decay_views_check.cpp can feed them responses of known decay.
#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "fra_calc.h"
#include "json.h"

enum class DecayView { Window, Csd, Burst };

// A request as the page sends it (interfaces.md, Section 13.10); every field has the Room case's value by default.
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
double decay_wavelet_periods(int bandwidth);

// The message fra_decay (interfaces.md, Section 13.10); revision is echoed as it came (null when absent).
yyjson_mut_val* decay_json(yyjson_mut_doc* d, const DecayResult& r, const DecayRequest& rq, uint64_t run,
                           yyjson_val* revision);
