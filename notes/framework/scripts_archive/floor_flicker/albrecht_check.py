"""Albrecht's 7-term minimum-sidelobe window against the engine's 7-term set (framework_plan.md, Section 63): Table 2's
parameters derived from Table 1's coefficients, Table 1's digits against the PTB catalog's, and the same parameters
for the engine's coefficients. Plain checks, each printing value, reference, error and tolerance.

Sources of the numbers typed in here:
  H.-H. Albrecht, "A family of cosine-sum windows for high-resolution measurements", Proc. IEEE ICASSP 2001, vol. 5,
  pp. 3081-3084, doi:10.1109/ICASSP.2001.940309: Table 1 (p. 3084), "7-term window", A_0 to A_6; Table 2 (p. 3084),
  row "7-term". The scan prints no minus signs; Table 2's sidelobe level and coherent gain are negative numbers.
  H.-H. Albrecht, "Tailored Minimum Sidelobe and Minimum Sidelobe Cosine-Sum Windows. A Catalog", Version 1.0, PTB,
  2012, doi:10.7795/110.20121022AA, p. 161, window w-06-00-18046, A0 to A6 (22 digits).
  The engine's coefficients: engine/src/spectrum.cpp (window_fill_d, bh7), whose source is A. Kapitanov,
  github.com/hukenovs/blackman_harris_win, README.md at commit c40ce8078ebe962a15b3f82b6f933950a98685b7, lines 45-51.

Argument: the repository root (for engine/src/spectrum.cpp). Its output is in
research_records/floor_flicker/albrecht_check_output.txt."""
import re
import sys
from decimal import Decimal
from pathlib import Path

import numpy as np

TABLE1_7 = ["2.712203605850388e-001", "4.334446123274422e-001", "2.180041228929303e-001", "6.578534329560609e-002",
            "1.076186730534183e-002", "7.700127105808265e-004", "1.368088305992921e-005"]
CATALOG_7 = ["2.712203605850387605610E-01", "4.334446123274423006561E-01", "2.180041228929302889780E-01",
             "6.578534329560607016345E-02", "1.076186730534182437886E-02", "7.700127105808260240841E-04",
             "1.368088305992919811040E-05"]
# Table 2, row "7-term": highest sidelobe level and coherent gain printed without their minus signs
TABLE2_7 = {"highest sidelobe (dB)": -180.468, "coherent gain (dB)": -11.33355, "scallop loss (dB)": 0.48523,
            "ENBW (bins)": 2.63025, "3.0-dB bandwidth (bins)": 2.47830, "6.0-dB bandwidth (bins)": 3.49095}
TOL = {"highest sidelobe (dB)": 5e-4, "coherent gain (dB)": 5e-6, "scallop loss (dB)": 5e-6, "ENBW (bins)": 5e-6,
       "3.0-dB bandwidth (bins)": 5e-6, "6.0-dB bandwidth (bins)": 5e-6}  # half a unit of the last printed digit

failures = 0


def check(name, value, reference, tolerance):
    global failures
    err = abs(value - reference)
    ok = err <= tolerance
    failures += not ok
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.10g}, reference {reference:.10g}, error {err:.3g}, "
          f"tolerance {tolerance:.3g}")


def response(a, q):
    """|W(Q)| of w(t) = sum_p (-1)^p A_p cos(2 pi p t / T_w) over one period (Albrecht's Eq. (6) with its minus signs):
    |sin(pi Q) / pi * sum_p (-1)^p A_p Q / (Q^2 - p^2)|; W(0) = A_0."""
    q = np.atleast_1d(np.asarray(q, dtype=float))
    p = np.arange(len(a))
    s = np.sum(((-1.0) ** p * np.asarray(a))[None, :] * q[:, None] / (q[:, None] ** 2 - p[None, :] ** 2), axis=1)
    return np.abs(np.sin(np.pi * q) / np.pi * s)


def width(a, db):
    """Full width in bins where the response falls db below its peak at 0 (bisection inside the main lobe)."""
    target = a[0] * 10 ** (-db / 20)
    lo, hi = 1e-9, 1.5  # stepped by whole bins from 1.5, never onto a whole Q, where the sum is 0 / 0
    while response(a, hi)[0] > target:
        hi += 1.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if response(a, mid)[0] > target:
            lo = mid
        else:
            hi = mid
    return 2 * 0.5 * (lo + hi)


def parameters(a):
    a = [float(x) for x in a]
    K = len(a)
    q = np.arange(K + 5e-4, 60.0, 1e-3)  # beyond the first zero at K bins, off the whole bins
    r = response(a, q)
    i = int(np.argmax(r))
    fine = np.arange(q[i] - 2e-3, q[i] + 2e-3, 1e-7)
    rf = response(a, fine)
    j = int(np.argmax(rf))
    return {
        "highest sidelobe (dB)": 20 * np.log10(rf[j] / a[0]),
        "its offset (bins)": fine[j],
        "coherent gain (dB)": 20 * np.log10(a[0]),
        "scallop loss (dB)": -20 * np.log10(response(a, 0.5)[0] / a[0]),
        "ENBW (bins)": (a[0] ** 2 + 0.5 * sum(x * x for x in a[1:])) / a[0] ** 2,
        "3.0-dB bandwidth (bins)": width(a, 3.0),
        "6.0-dB bandwidth (bins)": width(a, 6.0),
        "sum of A_p": sum(a),
        "w(0) = sum (-1)^p A_p": sum((-1) ** p * x for p, x in enumerate(a)),
    }


def main():
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()
    print("1. Table 1's 7-term digits against the PTB catalog's (relative difference)")
    worst = max(abs(Decimal(t) - Decimal(c)) / Decimal(c) for t, c in zip(TABLE1_7, CATALOG_7))
    for p, (t, c) in enumerate(zip(TABLE1_7, CATALOG_7)):
        print(f"   A{p}: Table 1 {t}, catalog {c}, relative difference "
              f"{float(abs(Decimal(t) - Decimal(c)) / Decimal(c)):.2e}")
    check("largest relative difference, Table 1 against the catalog", float(worst), 0.0, 1e-15)

    print("2. Table 2's 7-term parameters derived from Table 1's coefficients")
    got = parameters(TABLE1_7)
    for k, ref in TABLE2_7.items():
        check(k, got[k], ref, TOL[k])
    for k in ("its offset (bins)", "sum of A_p", "w(0) = sum (-1)^p A_p"):
        print(f"   {k}: {got[k]:.10g}")
    check("sum of A_p = 1 (Albrecht, Section 3.2, after Eq. (19))", got["sum of A_p"], 1.0, 1e-15)

    print("3. The same parameters for the engine's 7-term set (engine/src/spectrum.cpp)")
    text = re.sub(r"//[^\n]*", "", (root / "engine" / "src" / "spectrum.cpp").read_text(encoding="utf-8"))
    bh7 = [v.strip() for v in re.search(r"static const double bh7\[7\] = \{([^}]*)\}", text).group(1).split(",")]
    eng = parameters(bh7)
    for k in eng:
        print(f"   {k}: {eng[k]:.10g} (Albrecht's: {got[k]:.10g})")
    print(f"\n{failures} failed")


if __name__ == "__main__":
    main()
