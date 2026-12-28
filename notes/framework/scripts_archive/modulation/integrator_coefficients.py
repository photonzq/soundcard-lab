"""The corrected integrator of frequency modulation by another row or an input (framework_plan.md, Sections 100.10 and
105; Table 237): a symmetric FIR C of 32 taps, applied to the modulating signal before a running sum, so that the
two together integrate it.

The running sum acc[n] = acc[n - 1] + x[n] has the response 1 / (1 - exp(-i w)) = exp(i w / 2) / (2 i sin(w / 2)) at
w = 2 pi f / fs (rad per frame); the integral of a signal in frames has 1 / (i w). C, of even length L and symmetric,
has exp(-i w (L - 1) / 2) A(w) with A(w) = sum_{k=0}^{L/2-1} 2 c_k cos(w (k + 1/2)); with A(w) = 2 sin(w / 2) / w the
whole is exp(-i w ((L - 1) / 2 - 1 / 2)) / (i w): the integral, (L - 1) / 2 - 1 / 2 = L / 2 - 1 frames late (15 frames
for L = 32). A is fitted by least squares on 8001 frequencies from 0 to 0.30 fs, the band the plan's Table 237 quotes for
L = 32.

Prints the fit's largest relative error up to 0.10, 0.20, 0.30 and 0.40 fs, the delay found from the whole response's
phase, and writes engine/src/gen_mod_coeffs.h with the 32 taps in 17 significant digits.

Run:  python integrator_coefficients.py <repository root>
"""
import sys
from pathlib import Path

import numpy as np

L = 32
TOP = 0.30  # fs: the band of the fit


def fit():
    w = np.linspace(1e-9, 2 * np.pi * TOP, 8001)
    target = 2 * np.sin(w / 2) / w
    M = np.stack([2 * np.cos(w * (k + 0.5)) for k in range(L // 2)], axis=1)
    c, *_ = np.linalg.lstsq(M, target, rcond=None)
    return c


def taps(c):
    h = np.zeros(L)
    half = L // 2
    for k in range(half):
        h[half - 1 - k] = c[k]
        h[half + k] = c[k]
    return h


def main():
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[4]
    c = fit()
    h = taps(c)
    print(f"L = {L}, fitted from 0 to {TOP} fs; DC gain sum(h) = {h.sum():.17g}")
    for top in (0.10, 0.20, 0.30, 0.40):
        w = np.linspace(1e-6, 2 * np.pi * top, 4001)
        H = np.exp(-1j * np.outer(w, np.arange(L))) @ h            # the FIR's response
        S = np.exp(1j * w / 2) / (2j * np.sin(w / 2))            # the running sum's
        I = 1 / (1j * w)                                         # the integral's
        whole = H * S
        delay = L / 2 - 1
        err = np.max(np.abs(whole / (I * np.exp(-1j * w * delay)) - 1))
        print(f"  largest relative error up to {top:.2f} fs, against the integral {delay:g} frames late: {err:.3e}")
    # the delay from the phase at a low frequency
    w0 = 2 * np.pi * 1e-4
    H0 = np.exp(-1j * w0 * np.arange(L)) @ h
    ph = np.angle(H0 * np.exp(1j * w0 / 2) / (2j * np.sin(w0 / 2)) / (1 / (1j * w0)))
    print(f"  delay from the phase at 1e-4 fs: {-ph / w0:.6f} frames")
    out = root / "engine" / "src" / "gen_mod_coeffs.h"
    lines = [
        "// The corrected integrator of frequency modulation by another row or an input (gen_mod.h; framework_plan.md,",
        "// Sections 100.10 and 105, Table 237): a symmetric FIR of 32 taps applied before a running sum, the two together",
        "// the integral 15 frames late. Written by notes/framework/scripts_archive/modulation/integrator_coefficients.py,",
        f"// a least-squares fit of 2 sin(w / 2) / w from 0 to {TOP} fs; do not edit by hand.",
        '//',
        "// Why the FIR (the derivation in integrator_coefficients.py's docstring): the running sum acc[n] = acc[n - 1] + x[n]",
        '// has the response 1 / (1 - exp(-i w)) = exp(i w / 2) / (2 i sin(w / 2)) at w = 2 pi f / fs, while the integral of a',
        '// signal counted in frames has 1 / (i w): the running sum is too large by (w / 2) / sin(w / 2), 1.7 % at 0.1 fs and',
        '// 16.5 % at 0.3 fs, and leads by half a frame. A symmetric FIR of even length L has exp(-i w (L - 1) / 2) A(w) with',
        '// A(w) = sum_{k=0}^{L/2-1} 2 c_k cos(w (k + 1/2)), where c_k = kModFir[L/2 + k] = kModFir[L/2 - 1 - k]; with',
        '// A(w) = 2 sin(w / 2) / w the FIR and the running sum together give exp(-i w (L/2 - 1)) / (i w), the integral',
        '// L/2 - 1 = 15 frames late (kModFirDelay). The c_k are the least-squares fit of A(w) to that target on 8001',
        '// frequencies from 0 to 0.30 fs (numpy.linalg.lstsq). For the taps below, scripts_archive/dsp_comments/',
        '// gen_mod_coeffs_check.py finds the largest relative error of the whole against the late integral 4.5e-11 up to',
        "// 0.10 fs, 5.7e-11 up to 0.20 fs and 4.4e-10 up to 0.30 fs (the plan's Table 237 quotes 4.3e-10), and 1.5e-2 up to",
        '// 0.40 fs, beyond the fitted band; a DC gain of 1 - 4.1e-11; a delay from the phase at 1e-4 fs of 15.000000 frames;',
        "// and no response at fs/2, as for every symmetric FIR of even length (each cos(pi (k + 1/2)) is 0). The script's",
        '// fit, run with NumPy 2.3.5, gives these taps bit for bit.',
        "#pragma once",
        "",
        "constexpr int kModFirTaps = 32;",
        "constexpr int kModFirDelay = 15;  // frames: (taps - 1) / 2 of the FIR less the running sum's half frame",
        "constexpr double kModFir[kModFirTaps] = {",
    ]
    for j in range(0, L, 2):
        lines.append(f"    {h[j]:.17g}, {h[j + 1]:.17g},")
    lines.append("};")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("written", out)


if __name__ == "__main__":
    main()
