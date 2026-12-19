"""Claims 3 and 4 of the review check, on the later playback events (at or after 20 s) of the E2x2 slip test.

Claim 3. Each opening's time from 20 s to the end of its recording is split at its first later event: the span before
(20 s to that event, or to the end if it has none) holds the first later events, the span after holds the later
events that follow. For the pooled set and each run: events, seconds and rates before and after, their ratio with an
exact interval (conditional binomial, Clopper-Pearson), and the conditional binomial test of equal rates. Then the
fixed-window comparison: openings with a later event in [20 s, s) against those without, and whether each had one in
[s, 500 s), for s = 100, 200 and 300 s: Fisher's exact test on the pooled table, on each run, and the exact test
stratified by run (the distribution of the summed top-left cells given every run's margins, by convolving
hypergeometric distributions) with the Mantel-Haenszel odds ratio.

Claim 4. Openings with an early event (before 10 s) against those without, and whether each had a later event, with
"later" taken both as at or after 20 s and as after 10 s; Fisher's exact test; and the later events per opening and
per second in each group.

    python stats_state_split.py --root SLIP_TEST_DIR [--runs 500s,1200s,control,capture_first]
"""
import math
import sys

from scipy.stats import beta, binomtest, chi2, fisher_exact, hypergeom

import stats_common as sc


def garwood(n, x):
    lo = 0.0 if n == 0 else chi2.ppf(0.025, 2 * n) / 2 / x
    return lo, chi2.ppf(0.975, 2 * n + 2) / 2 / x


def split(rows):
    n1 = n2 = 0
    e1 = e2 = 0.0
    for o in rows:
        a, b = max(sc.LATER_S, o["from"]), o["to"]
        t = sorted(sc.later(o))
        if t:
            n1 += 1
            n2 += len(t) - 1
            e1 += t[0] - a
            e2 += b - t[0]
        else:
            e1 += b - a
    return n1, e1, n2, e2


def ratio_ci(n1, e1, n2, e2):
    """Rate ratio lambda2 / lambda1 with the exact interval from the conditional binomial (n2 of n1 + n2)."""
    n = n1 + n2
    lo_p = 0.0 if n2 == 0 else beta.ppf(0.025, n2, n - n2 + 1)
    hi_p = 1.0 if n2 == n else beta.ppf(0.975, n2 + 1, n - n2)
    k = e1 / e2
    return (n2 / e2) / (n1 / e1), lo_p / (1 - lo_p) * k, hi_p / (1 - hi_p) * k


def has(o, a, b):
    return any(a <= t < b for t in sc.later(o))


def table(rows, s, end=500.0):
    A = [o for o in rows if has(o, sc.LATER_S, s)]
    nA = [o for o in rows if not has(o, sc.LATER_S, s)]
    a = sum(1 for o in A if has(o, s, end))
    c = sum(1 for o in nA if has(o, s, end))
    return [[a, len(A) - a], [c, len(nA) - c]]


def stratified_exact(tables):
    """Exact distribution of sum of top-left cells given each table's margins; returns (observed, expected, p_lower,
    p_two_sided, Mantel-Haenszel OR)."""
    dist = {0: 1.0}
    obs = 0
    exp_ = 0.0
    num = den = 0.0
    for t in tables:
        (a, b), (c, d) = t
        N = a + b + c + d
        r1, c1 = a + b, a + c
        obs += a
        if N == 0:
            continue
        rv = hypergeom(N, c1, r1)
        lo, hi = max(0, r1 + c1 - N), min(r1, c1)
        exp_ += r1 * c1 / N
        pmf = {x: rv.pmf(x) for x in range(lo, hi + 1)}
        new = {}
        for s0, p0 in dist.items():
            for x, px in pmf.items():
                new[s0 + x] = new.get(s0 + x, 0.0) + p0 * px
        dist = new
        num += a * d / N
        den += b * c / N
    p_lo = sum(p for s0, p in dist.items() if s0 <= obs)
    p_obs = dist.get(obs, 0.0)
    p_two = sum(p for p in dist.values() if p <= p_obs * (1 + 1e-7))
    return obs, exp_, p_lo, min(p_two, 1.0), (num / den if den else float("inf"))


def main():
    root = sc.root_arg(sys.argv)
    names = sc.opt(sys.argv, "--runs", ",".join(sc.POOL100), str).split(",")
    runs = sc.load_runs(root, names)
    sets = [("pooled " + "+".join(names), sc.pooled(runs, names))] + [(n, runs[n]) for n in names]

    print("=== Claim 3: rates before and after each opening's first later event (later = at or after 20 s)")
    for lab, rows in sets:
        n1, e1, n2, e2 = split(rows)
        r, lo, hi = ratio_ci(n1, e1, n2, e2)
        p = binomtest(n2, n1 + n2, e2 / (e1 + e2), alternative="two-sided").pvalue
        g1, g2 = garwood(n1, e1), garwood(n2, e2)
        print(f"  {lab} ({len(rows)} openings): before {n1} in {e1:.1f} s = {1000 * n1 / e1:.3f} per 1000 s "
              f"({1000 * g1[0]:.3f} to {1000 * g1[1]:.3f}); after {n2} in {e2:.1f} s = {1000 * n2 / e2:.3f} per 1000 s "
              f"({1000 * g2[0]:.3f} to {1000 * g2[1]:.3f}); ratio before/after {1 / r:.2f}, after/before {r:.4f} "
              f"(95 % {lo:.4f} to {hi:.4f}); conditional binomial p = {p:.3g}; total {n1 + n2} in {e1 + e2:.1f} s")

    print("\n=== Claim 3: fixed windows; rows: a later event in [20, s) or not; columns: an event in [s, 500) or not")
    for s in (100.0, 200.0, 300.0):
        print(f"  split s = {s:g} s:")
        tabs = []
        for lab, rows in sets:
            t = table(rows, s)
            (a, b), (c, d) = t
            orr, p2 = fisher_exact(t)
            p1 = fisher_exact(t, alternative="less")[1]
            print(f"    {lab}: with an event in [20, {s:g}): {a} of {a + b} had one in [{s:g}, 500); without: {c} of "
                  f"{c + d}; odds ratio {orr:.3f}; Fisher p two-sided {p2:.3g}, one-sided (fewer) {p1:.3g}")
            if lab in names:
                tabs.append(t)
        obs, ex, plo, p2s, mh = stratified_exact(tabs)
        print(f"    stratified by run: top-left cells sum {obs} against {ex:.2f} expected; exact p one-sided "
              f"{plo:.3g}, two-sided {p2s:.3g}; Mantel-Haenszel odds ratio {mh:.3f}")

    print("\n=== Claim 4: early events (before 10 s) and later ones")
    for lab, rows in sets:
        for lab_l, t_min in (("at or after 20 s", sc.LATER_S), ("after 10 s", sc.EARLY_S + 1e-9)):
            E = [o for o in rows if any(e["t"] < sc.EARLY_S for e in o["events"])]
            nE = [o for o in rows if not any(e["t"] < sc.EARLY_S for e in o["events"])]
            a = sum(1 for o in E if sc.later(o, t_min))
            c = sum(1 for o in nE if sc.later(o, t_min))
            t = [[a, len(E) - a], [c, len(nE) - c]]
            p2 = fisher_exact(t)[1]
            nev_E = sum(len(sc.later(o, t_min)) for o in E)
            nev_nE = sum(len(sc.later(o, t_min)) for o in nE)
            x_E = sum(o["to"] - max(t_min, o["from"]) for o in E)
            x_nE = sum(o["to"] - max(t_min, o["from"]) for o in nE)
            pr = binomtest(nev_E, nev_E + nev_nE, x_E / (x_E + x_nE)).pvalue if nev_E + nev_nE else float("nan")
            line = (f"  {lab}, later {lab_l}: with an early event {a} of {len(E)} had a later one, without {c} of "
                    f"{len(nE)}; Fisher p = {p2:.3g}; later events {nev_E} in {x_E:.0f} s "
                    f"({1000 * nev_E / x_E if x_E else float('nan'):.3f} per 1000 s) against {nev_nE} in "
                    f"{x_nE:.0f} s ({1000 * nev_nE / x_nE if x_nE else float('nan'):.3f}); conditional binomial "
                    f"p = {pr:.3g}")
            if lab.startswith("pooled") or t_min == sc.LATER_S:
                print(line)
        if lab.startswith("pooled"):
            # the first later event's rate, split by early status
            for grp, rows_g in (("with an early event", [o for o in rows if any(e["t"] < sc.EARLY_S
                                                                                for e in o["events"])]),
                                ("without", [o for o in rows if not any(e["t"] < sc.EARLY_S for e in o["events"])])):
                n1, e1, n2, e2 = split(rows_g)
                print(f"    {grp}: first later events {n1} in {e1:.0f} s ({1000 * n1 / e1:.3f} per 1000 s), "
                      f"subsequent {n2} in {e2:.0f} s ({1000 * n2 / e2:.3f} per 1000 s)")


if __name__ == "__main__":
    main()
