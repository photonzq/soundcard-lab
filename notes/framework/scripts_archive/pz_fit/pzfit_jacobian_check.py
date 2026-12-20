"""The refinement's analytic Jacobian (pzfit_reference.refine, and refine_jacobian in gateway/src/pz_fit.cpp, which is
the same formula) against SciPy's central differences: response A at 3 poles and 1 zero with the delay fitted, A at
4 poles and 3 zeros with a fixed pole and the delay fitted, and B at 10 poles and 9 zeros (complex zeros). Each
refinement's Jacobian is compared at a point moved slightly off its start; the largest difference over the largest
entry is printed. A wrong term shows at order one; the central differences' own error is about 1e-6.

Run:  python pzfit_jacobian_check.py   (a few seconds)
"""
import sys
from pathlib import Path

import numpy as np
from scipy.optimize._numdiff import approx_derivative

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pzfit_reference as pr  # noqa: E402
import pz_fit_candidates as pc  # noqa: E402

errs = []
orig = pr.least_squares


def spy(fun, x0, jac=None, **kw):
    if len(errs) < 40:
        xp = x0 * (1.0 + 1e-3 * np.cos(np.arange(x0.size)))  # away from the start, still inside the bounds
        xp = np.clip(xp, np.array(kw["bounds"][0]) + 1e-9, np.array(kw["bounds"][1]) - 1e-9)
        J1 = jac(xp)
        J2 = approx_derivative(fun, xp, method="3-point")
        errs.append((x0.size, float(np.max(np.abs(J1 - J2)) / np.max(np.abs(J2)))))
    return orig(fun, x0, jac=jac, **kw)


def main():
    pr.least_squares = spy
    rng = np.random.default_rng(pc.RNG_SEED)
    ca, cb = pc.case_a(rng), pc.case_b(rng)
    base = {"mode": "fixed", "test": "chi2", "k": 3.0, "s0": 2.0, "weights": "snr", "floor": 0.0}
    pr.fit(ca["f"], ca["h"], pr.snr_of(ca["h"], ca["sig"]), dict(base, poles=3, zeros=1, delay_mode="fitted"))
    pr.fit(ca["f"], ca["h"], pr.snr_of(ca["h"], ca["sig"]),
           dict(base, poles=4, zeros=3, delay_mode="fitted", fixed_poles=[[-20.0, 0.0]]))
    pr.fit(cb["f"], cb["h"], pr.snr_of(cb["h"], cb["sig"]), dict(base, poles=10, zeros=9, delay_mode="none"))
    for n, e in errs:
        print(f"parameters {n:2d}: largest |analytic - central| / largest |central| = {e:.2e}")


if __name__ == "__main__":
    main()
