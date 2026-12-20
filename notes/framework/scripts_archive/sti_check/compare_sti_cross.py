"""Compares the program's STI with MATLAB's on the synthetic cases of gen_sti_cross_cases.py (plan Section 106.11).

Reads <folder>/matlab_results.csv (sti_matlab_cross.m) and the program's results, <folder>/program_results.csv or
the file named (sti_matlab_cross.cpp run on the Linux test computer; program_padded.csv with sti_pad_trial.py's
zeros); each line holds the case, the STI, the seven MTI and the 7 x 14 modulation transfer values (octave by
octave). Prints, per case, both STIs, their difference, the largest MTI difference and its octave, and for
the cases without levels the largest transfer difference with its octave and modulation frequency; then, for the
responses whose decay is the same in every octave (r1, r2, r3, r8), the closed-form STI of an exponential decay,
m(F) = 1 / sqrt(1 + (2 pi F T / 13.8)^2) in every octave (plan Section 106.7), whose MTI is the STI since the
weights sum to 1.381 and the redundancy factors to 0.381. Writes <folder>/<program file's stem>_summary.csv.
Usage: python compare_sti_cross.py <folder> [program results file]
"""
import math
import sys
from pathlib import Path

import numpy as np

OCT = ["125", "250", "500", "1k", "2k", "4k", "8k"]
F = [10 ** ((n - 2) / 10) for n in range(14)]
T_UNIFORM = {"r1": 0.5, "r2": 1.0, "r3": 2.0, "r8": 1.0}


def read(path):
    rows = {}
    for line in path.read_text().splitlines():
        p = line.split(",")
        v = np.array([float(x) for x in p[1:1 + 1 + 7 + 98]])
        rows[p[0]] = (v[0], v[1:8], v[8:106].reshape(7, 14))
    return rows


def closed_form_sti(t60):
    m = np.array([1 / math.sqrt(1 + (2 * math.pi * f * t60 / 13.8) ** 2) for f in F])
    snr = np.clip(10 * np.log10(m / (1 - m)), -15, 15)
    return float(np.mean((snr + 15) / 30))


def main():
    d = Path(sys.argv[1])
    mat = read(d / "matlab_results.csv")
    pname = sys.argv[2] if len(sys.argv) > 2 else "program_results.csv"
    prog = read(d / pname)
    out = ["case,sti_matlab,sti_program,d_sti,max_d_mti,octave,max_d_m,m_octave,m_hz"]
    print(f"{'case':8} {'MATLAB':>8} {'program':>8} {'diff':>8} {'max dMTI':>9} {'oct':>4} {'max dm':>8} {'oct':>4} {'F':>6}")
    for case in mat:
        sm, im, mm = mat[case]
        sp, ip, mp = prog[case]
        dmti = ip - im
        k = int(np.argmax(np.abs(dmti)))
        line = f"{case:8} {sm:8.4f} {sp:8.4f} {sp - sm:+8.4f} {dmti[k]:+9.4f} {OCT[k]:>4}"
        dm, mk, mf = math.nan, "", math.nan
        if case.endswith("_L0"):
            diff = mp - mm
            kk, jj = np.unravel_index(int(np.argmax(np.abs(diff))), diff.shape)
            dm, mk, mf = diff[kk, jj], OCT[kk], F[jj]
            line += f" {dm:+8.4f} {mk:>4} {mf:6.2f}"
        print(line)
        out.append(f"{case},{sm:.6f},{sp:.6f},{sp - sm:.6f},{dmti[k]:.6f},{OCT[k]},{dm:.6f},{mk},{mf:.4f}")
    print("closed form of an exponential decay, the response alone:")
    for r, t60 in T_UNIFORM.items():
        print(f"  {r} T = {t60} s: closed form {closed_form_sti(t60):.4f}, MATLAB {mat[r + '_L0'][0]:.4f}, "
              f"program {prog[r + '_L0'][0]:.4f}")
    (d / (Path(pname).stem + "_summary.csv")).write_text("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
