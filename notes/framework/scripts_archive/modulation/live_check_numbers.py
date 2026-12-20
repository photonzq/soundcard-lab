"""The reference numbers that framework_plan.md, Section 105, quotes for the modulation's live check
(frontend/checks/genmod_live_check.py): the highest line at or above -140 dBc in each case with an own oscillator
(the band rule of interfaces.md, Section 42.3), the steps and roundings behind the check's tolerances, and the phase
that the corrected integrator's delay gives the first lines of FM by a row (Eq. 430). The output goes to
research_records/modulation/live_e2x2/local/live_check_numbers_output.txt.

Run:  python live_check_numbers.py"""
import math
from pathlib import Path

import numpy as np
from scipy import special

HERE = Path(__file__).resolve().parent
OUT = HERE.parent.parent / "research_records" / "modulation" / "live_e2x2" / "local" / "live_check_numbers_output.txt"
FLOOR = 1e-7  # -140 dBc, the band rule's floor (framework_plan.md, Table 235)
FS = 48000  # Hz, the run's rate
UNIT = 480  # the check's frequencies are whole multiples of u = fs / UNIT
N = 100 * UNIT  # frames in a window
A = 0.1  # FS, the carrier at -20 dBFS


def main():
    u = FS / UNIT
    lines = [f"u = fs / {UNIT} = {u:g} Hz; window {N} frames; carrier A = {A} FS at 10 u = {10 * u:g} Hz"]
    lines.append("Highest Bessel order at or above the floor 1e-7 (a sine's angle part: lines J_k(beta)):")
    for beta, fm_units in ((1.0, 1), (2.0, 1), (15.0, 10)):
        k = np.arange(0, 400)
        v = np.abs(special.jv(k, beta))
        km = int(k[v >= FLOOR].max())
        lines.append(f"  beta {beta:g}: k = {km}, |J_{km}| = {v[km]:.4e}, |J_{km + 1}| = {v[km + 1]:.4e}; highest line "
                     f"{10 * u + km * fm_units * u:g} Hz")
    m, fc, fm = 0.5, 120, 10
    K = (216 - fc) // fm
    b = 4.0 / (math.pi * K)
    lines.append(f"AM by a square, m = {m}, carrier {fc * u:g} Hz, f_m = {fm * u:g} Hz: band 0.45 fs - fc = "
                 f"{0.45 * FS - fc * u:g} Hz, harmonics kept K = {K}; b_K m / 2 = {b * m / 2:.4e}; highest line "
                 f"{(fc + K * fm) * u:g} Hz")
    lines.append("Expected lines in FS (A = 0.1):")
    lines.append(f"  AM m = 0.5: carrier {A:.7f}, sidebands {A * 0.25:.7f}")
    lines.append(f"  AM-SC m = 0.8: sidebands {A * 0.4:.7f}")
    lines.append("  PM beta = 1: " + ", ".join(f"k={k}: {A * abs(special.jv(k, 1.0)):.7f}" for k in range(0, 6)))
    lines.append("  FM beta = 2: " + ", ".join(f"k={k}: {A * abs(special.jv(k, 2.0)):.7f}" for k in range(0, 8)))
    lines.append("  AM by a square: " + ", ".join(f"k={k}: {A * 4 / (math.pi * k) * m / 2:.7f}" for k in range(1, 10, 2)))
    lines.append(f"  FM beta = 2, smallest line checked J_7(2): {abs(special.jv(7, 2.0)):.4e} of A, "
                 f"{20 * math.log10(abs(special.jv(7, 2.0))):.1f} dBc")
    lsb24 = 2.0 ** -23
    lines.append(f"A step of 24 bits: 2^-23 = {lsb24:.4e} FS; half a step 2^-24 = {2.0 ** -24:.4e} FS")
    lines.append(f"float32 rounding of a sample in [0.125, 0.25) FS: half its step 2^-27 = {2.0 ** -27:.4e} FS")
    lines.append(f"Quantization noise of 24 bits in one line of the window: 2^-23 / sqrt(12) * sqrt(2 / N) = "
                 f"{lsb24 / math.sqrt(12) * math.sqrt(2 / N):.2e} FS")
    w = 2 * math.pi / UNIT
    lines.append(f"FM by a row, f_m = u: w_m = 2 pi / {UNIT} = {w:.6f} rad per frame; a delay of 15 frames gives "
                 f"arg(c_1 / c_-1) = -2 w_m D = {-2 * w * 15:.6f} rad")
    text = "\n".join(lines) + "\n"
    print(text, end="")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
