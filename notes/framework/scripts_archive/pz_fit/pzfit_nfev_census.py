"""Where the time of response E's climb goes (plan Section 111.15): for each fit of the climb and the reduction, the
refinements it ran (from the reweighted fit, and from the largest peak when the reweighted fit is not good), each with
its parameters, evaluations, SciPy's status (0: the 100 evaluations used up; 2: ftol; 4: ftol and xtol) and time.

Run:  python pzfit_nfev_census.py   (about 10 s)
"""
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pzfit_reference as pr  # noqa: E402
import pz_fit_candidates as pc  # noqa: E402

calls = []
steps = []
orig_lsq = pr.least_squares
orig_fit_once = pr.fit_once


def lsq_spy(fun, x0, jac=None, **kw):
    t0 = time.perf_counter()
    sol = orig_lsq(fun, x0, jac=jac, **kw)
    calls.append((x0.size, sol.nfev, sol.status, time.perf_counter() - t0))
    return sol


def fit_once_spy(D, p, z, t0):
    n0 = len(calls)
    out = orig_fit_once(D, p, z, t0)
    steps.append((p, z, out.score if out else None, calls[n0:]))
    return out


def main():
    pr.least_squares = lsq_spy
    pr.fit_once = fit_once_spy
    rng = np.random.default_rng(pc.RNG_SEED)
    pc.case_a(rng), pc.case_b(rng), pc.case_c(rng)  # the same draws as the reference: E is the fourth response
    ce = pc.case_e(rng)
    base = {"mode": "max", "poles": 20, "zeros": 20, "test": "chi2", "k": 3.0, "s0": 2.0, "weights": "snr",
            "floor": 0.0}
    pr.fit(ce["f"], ce["h"], pr.snr_of(ce["h"], ce["sig"]), base)
    total = sum(c[3] for _, _, _, cl in steps for c in cl)
    second = sum(cl[1][3] for _, _, _, cl in steps if len(cl) > 1)
    for p, z, sc, cl in steps:
        desc = "; ".join(f"{c[0]} parameters, {c[1]} evaluations, status {c[2]}, {c[3] * 1e3:.0f} ms" for c in cl)
        print(f"({p:2d},{z:2d}) score {sc:10.4g}: {desc}")
    print(f"refinements {total:.1f} s, of which the second starts {second:.1f} s")


if __name__ == "__main__":
    main()
