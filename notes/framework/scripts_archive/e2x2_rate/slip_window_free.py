"""How probable is an opening of the slip test without a slip between A and B seconds after the streams started
(framework_plan.md, Section 74.6)? For each results file given as NAME=FILE, and for the Linux files pooled, it counts
the openings recorded over the whole window and those with no event in it (steps on different inputs within 0.1 s whose
sizes agree modulo the tone's period are one event, as in slip_lattice.py), with Clopper and Pearson's 95 % interval;
the same share among the openings that did and did not slip before A (Fisher's exact test); and, as a check, the
Poisson chance exp(-mu) with mu the events per opening-second in the window times its length.

    python slip_window_free.py NAME=FILE [NAME=FILE ...] [--from 3] [--to 60] [--pool NAME,NAME]"""
import json
import math
import sys
from pathlib import Path

from scipy.stats import beta, binomtest, fisher_exact

MERGE_S = 0.1  # steps on different inputs within this many seconds are one event (Section 70.1)


def opt(name, default):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def cp(k, n):
    lo = 0.0 if k == 0 else float(beta.ppf(0.025, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(0.975, k + 1, n - k))
    return lo, hi


def load(path):
    rows = []
    for ln in Path(path).read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        r = json.loads(ln)
        if "failed" in r:
            continue
        period = r["rate"] // r["freq"]
        ev = []
        for s in sorted(r.get("slips", []), key=lambda s: s["t_s"]):
            if ev and abs(s["t_s"] - ev[-1][0]) < MERGE_S and (s["frames"] - ev[-1][1]) % period == 0:
                continue
            ev.append([s["t_s"], s["frames"]])
        rows.append({"from": r["recorded_from_s"], "to": r["recorded_from_s"] + r["recorded_s"],
                     "times": [e[0] for e in ev]})
    return rows


def report(name, rows, a, b):
    cover = [r for r in rows if r["from"] <= a and r["to"] >= b]
    free = [r for r in cover if not any(a <= t < b for t in r["times"])]
    n, k = len(cover), len(free)
    if n == 0:
        print(f"{name}: no opening recorded the whole window")
        return
    lo, hi = cp(k, n)
    events = sum(1 for r in cover for t in r["times"] if a <= t < b)
    mu = events / n
    print(f"{name}: {k} of {n} openings had no slip from {a:g} to {b:g} s = {100 * k / n:.0f} % "
          f"(95 % interval {100 * lo:.0f} to {100 * hi:.0f} %); {events} events in the window, {mu:.3f} per opening, "
          f"Poisson chance of none exp(-{mu:.3f}) = {100 * math.exp(-mu):.0f} %")
    early = [r for r in cover if any(t < a for t in r["times"])]
    late = [r for r in cover if not any(t < a for t in r["times"])]
    ke = sum(1 for r in early if not any(a <= t < b for t in r["times"]))
    kl = sum(1 for r in late if not any(a <= t < b for t in r["times"]))
    if early and late:
        p = fisher_exact([[ke, len(early) - ke], [kl, len(late) - kl]])[1]
        print(f"  after a slip before {a:g} s: {ke} of {len(early)} free; without one: {kl} of {len(late)} free; "
              f"Fisher's p = {p:.2g}")
        # The events from A to the end of each recording, by whether the opening slipped before A, compared as
        # Poisson counts: the share of the events in the openings with an early slip against their share of the
        # opening-seconds (conditional binomial test).
        ne = sum(1 for r in early for t in r["times"] if t >= a)
        nl = sum(1 for r in late for t in r["times"] if t >= a)
        xe = sum(r["to"] - a for r in early)
        xl = sum(r["to"] - a for r in late)
        pb = binomtest(ne, ne + nl, xe / (xe + xl)).pvalue if ne + nl else float("nan")
        print(f"  from {a:g} s to the end of the recording: {ne} events in {xe:.0f} s ({ne / xe:.5f} per s) after "
              f"a slip before {a:g} s, {nl} in {xl:.0f} s ({nl / xl:.5f} per s) without one; conditional binomial "
              f"p = {pb:.2g}")


def main():
    a, b = float(opt("--from", 3)), float(opt("--to", 60))
    data = {}
    for spec in [x for x in sys.argv[1:] if "=" in x and not x.startswith("--")]:
        name, path = spec.split("=", 1)
        data.setdefault(name, []).extend(load(path))
    for name, rows in data.items():
        report(name, rows, a, b)
    pool = opt("--pool", "")
    if pool:
        names = pool.split(",")
        report(" + ".join(names), [r for nm in names for r in data[nm]], a, b)


if __name__ == "__main__":
    main()
