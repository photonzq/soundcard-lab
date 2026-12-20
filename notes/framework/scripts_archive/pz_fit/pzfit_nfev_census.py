"""Where the time of response E's climb goes (plan Section 111.15): for each fit of the climb and the reduction, the
refinements it ran (from the reweighted fit, and from the largest peak when the reweighted fit is not good), each with
its parameters, evaluations, SciPy's status (0: the 100 evaluations used up; 2: ftol; 4: ftol and xtol) and time.
Prints them and writes ../../research_records/pz_fit/pzfit_nfev_census.json for fig_pzfit_built.py. It runs the
reference with way (a), the second start at every fit of the climb, as the gateway was first built (Figure 356 shows
its cost); the gateway now takes way (b). With --case C
(response C's climb) or --case A66 (response A in Fixed Order 6/6 with the cancellation, the delay entered) it prints
the same for those fits only, to see where the gateway's and the reference's scores part (Table 285).

Run:  python pzfit_nfev_census.py [--case C|A66]   (about 10 s)
"""
import json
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


def fit_once_spy(D, p, z, t0, second):
    n0 = len(calls)
    out = orig_fit_once(D, p, z, t0, second)
    steps.append((p, z, out.score if out else None, calls[n0:]))
    return out


def main():
    pr.SECOND_START = "every"  # Figure 356 and Table 285's first runs: way (a), the second start at every fit
    pr.least_squares = lsq_spy
    pr.fit_once = fit_once_spy
    rng = np.random.default_rng(pc.RNG_SEED)
    ca, cb, cc = pc.case_a(rng), pc.case_b(rng), pc.case_c(rng)  # the reference's draws: E is the fourth response
    ce = pc.case_e(rng)
    base = {"mode": "max", "poles": 20, "zeros": 20, "test": "chi2", "k": 3.0, "s0": 2.0, "weights": "snr",
            "floor": 0.0}
    case = sys.argv[2] if len(sys.argv) > 2 and sys.argv[1] == "--case" else "E"
    if case != "E":
        if case == "C":
            pr.fit(cc["f"], cc["h"], pr.snr_of(cc["h"], cc["sig"]), base)
        else:
            pr.fit(ca["f"], ca["h"], pr.snr_of(ca["h"], ca["sig"]),
                   dict(base, mode="fixed", poles=6, zeros=6, cancel=True, delay_mode="entered", delay=ca["delay"]))
        for p, z, sc, cl in steps:
            desc = "; ".join(f"{c[0]} parameters, {c[1]} evaluations, status {c[2]}" for c in cl)
            print(f"({p:2d},{z:2d}) score {sc:10.4g}: {desc}")
        print("refinements after the climb (the cancellation's):",
              "; ".join(f"{c[0]} parameters, {c[1]} evaluations, status {c[2]}" for c in calls[sum(len(s[3]) for s in steps):]))
        return
    pr.fit(ce["f"], ce["h"], pr.snr_of(ce["h"], ce["sig"]), base)
    total = sum(c[3] for _, _, _, cl in steps for c in cl)
    second = sum(cl[1][3] for _, _, _, cl in steps if len(cl) > 1)
    record = {"source": "notes/framework/scripts_archive/pz_fit/pzfit_nfev_census.py", "case": "E",
              "steps": [{"poles": p, "zeros": z, "score": sc,
                         "refinements": [{"parameters": c[0], "evaluations": int(c[1]), "status": int(c[2]),
                                          "seconds": c[3]} for c in cl]} for p, z, sc, cl in steps],
              "seconds": total, "seconds_second_starts": second}
    out = HERE.parents[1] / "research_records" / "pz_fit" / "pzfit_nfev_census.json"
    out.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    for p, z, sc, cl in steps:
        desc = "; ".join(f"{c[0]} parameters, {c[1]} evaluations, status {c[2]}, {c[3] * 1e3:.0f} ms" for c in cl)
        print(f"({p:2d},{z:2d}) score {sc:10.4g}: {desc}")
    print(f"refinements {total:.1f} s, of which the second starts {second:.1f} s")


if __name__ == "__main__":
    main()
