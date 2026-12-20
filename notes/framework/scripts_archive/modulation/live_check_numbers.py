"""The reference numbers that framework_plan.md, Section 105, quotes for the modulation's live check
(frontend/checks/genmod_live_check.py): the highest line at or above -140 dBc in each case with an own oscillator
(the band rule of interfaces.md, Section 42.3), the steps and roundings behind the check's tolerances, and the phase
that the corrected integrator's delay gives the first lines of FM by a row (Eq. 430). The output goes to
research_records/modulation/live_e2x2/local/live_check_numbers_output.txt.

Run:  python live_check_numbers.py"""
import json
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


def analog_noise():
    """The analog loop's noise in one line, from the run's saved lines (genmod_live_48k.json): the lines the theory puts
    at zero hold the noise alone (and any distortion), each over the carrier's level after the loop; against the noise
    that a density of -146 dBFS/sqrt(Hz) (research_records/e2x2_loopback/loopback_48k.log, input 1; 0 dB = a
    full-scale sine's power in 1 Hz, interfaces.md, Section 13's units) puts into one bin of 1 Hz."""
    path = OUT.parent / "genmod_live_48k.json"
    if not path.exists():
        return ["(no saved lines: the analog loop's noise is not estimated)"]
    data = json.loads(path.read_text(encoding="utf-8"))
    rec = [r for r in data["cases"] if r["kind"] == "analog"]
    if not rec:
        return ["(the saved run has no analog lines)"]
    gain = rec[0]["gain"]
    zero = [p["measured_rel"] for r in rec for p in r["lines"] if p["expected_rel"] == 0.0]
    all_err = [abs(p["measured_rel"] - p["expected_rel"]) for r in rec for p in r["lines"]]
    big_err = [abs(p["measured_rel"] - p["expected_rel"]) for r in rec for p in r["lines"] if p["expected_rel"] > 0.0]
    carrier_in = A * gain
    density_line = 10 ** (-146 / 20)  # FS: the sine whose power in 1 Hz equals the noise's
    out = [f"Analog loop: gain {20 * math.log10(gain):.2f} dB; the carrier at the input A G = {carrier_in:.4e} FS",
           f"  lines compared {len(all_err)}, of which the theory puts {len(zero)} at zero",
           f"  the zero lines' rms {math.sqrt(sum(z * z for z in zero) / len(zero)):.2e} of the carrier, largest "
           f"{max(zero):.2e}",
           f"  the other lines' rms difference {math.sqrt(sum(e * e for e in big_err) / len(big_err)):.2e}, largest "
           f"{max(big_err):.2e}; largest of all {max(all_err):.2e}",
           f"  a density of -146 dBFS/sqrt(Hz) in one bin of 1 Hz: a line of {density_line:.2e} FS rms (complex), "
           f"{density_line / carrier_in:.2e} of the carrier; its part in phase with a line {density_line / math.sqrt(2):.2e} "
           f"FS rms, {density_line / math.sqrt(2) / carrier_in:.2e} of the carrier"]
    out.append("  each line of 1e-3 or more of the carrier, its relative error (measured / theory - 1), by case and Hz:")
    for r in rec:
        row = [f"{p['hz']:.0f}: {(p['measured_rel'] / p['expected_rel'] - 1) * 1e6:+.1f}" for p in r["lines"]
               if p["expected_rel"] >= 1e-3]
        out.append(f"    {r['case']} (ppm): " + ", ".join(row))
    return out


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
    lines += analog_noise()
    text = "\n".join(lines) + "\n"
    print(text, end="")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
