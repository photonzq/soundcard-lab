// The corrected integrator of frequency modulation by another row or an input (gen_mod.h; framework_plan.md,
// Sections 100.10 and 105, Table 237): a symmetric FIR of 32 taps applied before a running sum, the two together
// the integral 15 frames late. Written by notes/framework/scripts_archive/modulation/integrator_coefficients.py,
// a least-squares fit of 2 sin(w / 2) / w from 0 to 0.3 fs; do not edit by hand.
//
// Why the FIR (the derivation in integrator_coefficients.py's docstring): the running sum acc[n] = acc[n - 1] + x[n]
// has the response 1 / (1 - exp(-i w)) = exp(i w / 2) / (2 i sin(w / 2)) at w = 2 pi f / fs, while the integral of a
// signal counted in frames has 1 / (i w): the running sum is too large by (w / 2) / sin(w / 2), 1.7 % at 0.1 fs and
// 16.5 % at 0.3 fs, and leads by half a frame. A symmetric FIR of even length L has exp(-i w (L - 1) / 2) A(w) with
// A(w) = sum_{k=0}^{L/2-1} 2 c_k cos(w (k + 1/2)), where c_k = kModFir[L/2 + k] = kModFir[L/2 - 1 - k]; with
// A(w) = 2 sin(w / 2) / w the FIR and the running sum together give exp(-i w (L/2 - 1)) / (i w), the integral
// L/2 - 1 = 15 frames late (kModFirDelay). The c_k are the least-squares fit of A(w) to that target on 8001
// frequencies from 0 to 0.30 fs (numpy.linalg.lstsq). For the taps below, scripts_archive/dsp_comments/
// gen_mod_coeffs_check.py finds the largest relative error of the whole against the late integral 4.5e-11 up to
// 0.10 fs, 5.7e-11 up to 0.20 fs and 4.4e-10 up to 0.30 fs (the plan's Table 237 quotes 4.3e-10), and 1.5e-2 up to
// 0.40 fs, beyond the fitted band; a DC gain of 1 - 4.1e-11; a delay from the phase at 1e-4 fs of 15.000000 frames;
// and no response at fs/2, as for every symmetric FIR of even length (each cos(pi (k + 1/2)) is 0). The script's
// fit, run with NumPy 2.3.5, gives these taps bit for bit.
#pragma once

constexpr int kModFirTaps = 32;
constexpr int kModFirDelay = 15;  // frames: (taps - 1) / 2 of the FIR less the running sum's half frame
constexpr double kModFir[kModFirTaps] = {
    -4.7449799330252955e-08, 5.8788888855979396e-07,
    -3.9237997537588423e-06, 1.8567924482085161e-05,
    -6.9443994555816479e-05, 0.00021748625788065533,
    -0.00059121147472107204, 0.0014299172548619397,
    -0.0031349832718142322, 0.0063276679873077316,
    -0.011930587932117738, 0.021355605450071473,
    -0.037105187270721159, 0.065098707144267326,
    -0.12742861229056673, 0.58581545755556608,
    0.58581545755556608, -0.12742861229056673,
    0.065098707144267326, -0.037105187270721159,
    0.021355605450071473, -0.011930587932117738,
    0.0063276679873077316, -0.0031349832718142322,
    0.0014299172548619397, -0.00059121147472107204,
    0.00021748625788065533, -6.9443994555816479e-05,
    1.8567924482085161e-05, -3.9237997537588423e-06,
    5.8788888855979396e-07, -4.7449799330252955e-08,
};
