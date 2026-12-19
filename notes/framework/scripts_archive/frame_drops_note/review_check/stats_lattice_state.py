"""Claims 6 and 7 of the review check, on the later playback events of the E2x2 slip test placed on the lattice
t_k = t0 + k T (the note's Eq. 9 by default), each event at its nearest lattice point k.

Claim 6.
  (a) The before/after contrast of stats_state_split.py with time counted in lattice opportunities: an opening is at
      risk at every lattice point from the first at or after 20 s to the last inside its recording; it is in state 1
      up to and including the point of its first later event and in state 2 after it.
  (b) A conditional analysis that removes any common time profile, the lattice's hot and cold points included: at
      each lattice point (stratum), given the number of events there, which of the openings at risk had them. With
      a hazard ratio theta of state 2 to state 1 the state-2 count in a stratum follows Fisher's noncentral
      hypergeometric distribution; theta's conditional maximum-likelihood estimate, its exact 95 % interval (from the
      convolution of the strata's distributions) and the exact one-sided p-value of theta = 1 are printed, with strata
      = lattice point and = (run, lattice point).
  (c) Whether the suppression depends on the time since the opening's first later event: state 2 split by the
      lattice points elapsed since it (d = k - k_first), each part with its own hazard ratio against state 1 in the
      same conditional likelihood (multi-group, by enumeration of each stratum's compositions), with profile
      intervals; and the observed and null-expected counts per part.
  (d) The size of each later event (its exact-zero run on the digital input) by its order: first later event of the
      opening or a subsequent one, with Fisher's exact test; the early events' sizes for comparison.
Claim 7. Rayleigh's R of the events' phases on the lattice period for the first event after 10 s of each opening and
      for the subsequent events after 10 s (and the same at or after 20 s), with Rayleigh's test and the mean lattice
      residuals of the two groups.

    python stats_lattice_state.py --root SLIP_TEST_DIR [--runs 500s,1200s,control,capture_first] [--T 11.5074]
        [--t0 3.16]
"""
import itertools
import math
import sys

import numpy as np
from scipy.optimize import brentq, minimize
from scipy.stats import binomtest, fisher_exact

import stats_common as sc


def risk_points(o, T, t0):
    """Lattice points at which the opening is at risk: from the first point at or after 20 s to the last inside its
    recording."""
    k_lo = math.ceil((max(sc.LATER_S, o["from"]) - t0) / T)
    k_hi = math.floor((o["to"] - t0) / T)
    return range(k_lo, k_hi + 1)


def build_strata(rows, T, t0, by_run=False, groups=None):
    """Per stratum: {group: (at risk, events)}; groups(o, k, k_first) gives the group label of an opening at risk at k
    (0 = state 1)."""
    strata = {}
    for o in rows:
        ks = [sc.lattice_k(t, T, t0) for t in sc.later(o)]
        k_first = min(ks) if ks else None
        evk = set(ks)
        for k in risk_points(o, T, t0):
            if k_first is None or k <= k_first:
                g = 0
            else:
                g = groups(o, k, k_first) if groups else 1
            key = (o["run"], k) if by_run else k
            st = strata.setdefault(key, {})
            n, x = st.get(g, (0, 0))
            st[g] = (n + 1, x + (1 if k in evk else 0))
        # events assigned to points outside the risk range would be lost; check
        for k in evk:
            if k not in risk_points(o, T, t0):
                print(f"  WARNING: event at lattice point {k} outside the risk range of {o['run']} opening "
                      f"{o['opening']}")
    return strata


def stratum_logden(st, logth):
    """log of sum over compositions y (sum y = m, y_g <= n_g) of prod C(n_g, y_g) theta_g^y_g."""
    gs = sorted(st)
    m = sum(st[g][1] for g in gs)
    terms = []
    for y in itertools.product(*[range(0, min(st[g][0], m) + 1) for g in gs]):
        if sum(y) != m:
            continue
        lt = 0.0
        for g, yg in zip(gs, y):
            lt += math.log(math.comb(st[g][0], yg)) + (logth[g] * yg if g else 0.0)
        terms.append(lt)
    mx = max(terms)
    return mx + math.log(sum(math.exp(t - mx) for t in terms))


def cond_loglik(strata, logth):
    ll = 0.0
    for st in strata.values():
        m = sum(x for _, x in st.values())
        if m == 0 or len(st) < 2:
            continue
        ll += sum(st[g][1] * (logth[g] if g else 0.0) for g in st) - stratum_logden(st, logth)
    return ll


def fit_groups(strata, groups):
    def f(v):
        return -cond_loglik(strata, {g: v[i] for i, g in enumerate(groups)})
    res = minimize(f, x0=np.full(len(groups), -1.5), method="Nelder-Mead",
                   options={"xatol": 1e-7, "fatol": 1e-9, "maxiter": 4000})
    best = res.x
    llmax = -res.fun
    out = {}
    for i, g in enumerate(groups):
        def prof(v, i=i):
            if len(groups) == 1:
                return cond_loglik(strata, {groups[0]: v}) - (llmax - 1.920729)
            others = [j for j in range(len(groups)) if j != i]
            r = minimize(lambda w: -cond_loglik(strata, {**{groups[j]: w[n] for n, j in enumerate(others)},
                                                          groups[i]: v}),
                         x0=best[others], method="Nelder-Mead", options={"xatol": 1e-6, "fatol": 1e-8})
            return -r.fun - (llmax - 1.920729)
        try:
            lo = brentq(prof, best[i] - 8, best[i])
        except ValueError:
            lo = float("-inf")
        try:
            hi = brentq(prof, best[i], best[i] + 8)
        except ValueError:
            hi = float("inf")
        out[g] = (math.exp(best[i]), math.exp(lo), math.exp(hi))
    return out, llmax


def exact_two_group(strata):
    """Exact conditional inference on theta (state 2 against state 1): observed state-2 events, their null
    expectation, the exact one-sided p (theta = 1, fewer than expected) and the exact 95 % interval of theta."""
    pieces = []
    obs = 0
    for st in strata.values():
        if 0 not in st or 1 not in st:
            continue
        n1, x1 = st[0]
        n2, x2 = st[1]
        m = x1 + x2
        if m == 0:
            continue
        obs += x2
        js = list(range(max(0, m - n1), min(n2, m) + 1))
        logc = [math.log(math.comb(n2, j)) + math.log(math.comb(n1, m - j)) for j in js]
        pieces.append((js, logc))

    def dist(logth):
        d = np.ones(1)
        for js, logc in pieces:
            w = np.array([lc + j * logth for j, lc in zip(js, logc)])
            w = np.exp(w - w.max())
            w /= w.sum()
            v = np.zeros(js[-1] + 1)
            v[js[0]:] = w
            d = np.convolve(d, v)
        return d

    d0 = dist(0.0)
    p_lo = float(d0[:obs + 1].sum())
    expect = float(np.dot(np.arange(len(d0)), d0))
    f_hi = lambda lt: float(dist(lt)[:obs + 1].sum()) - 0.025  # upper limit: P(S <= obs) = 0.025
    f_lo = lambda lt: float(dist(lt)[obs:].sum()) - 0.025  # lower limit: P(S >= obs) = 0.025
    hi = math.exp(brentq(f_hi, -10, 5))
    lo = math.exp(brentq(f_lo, -15, 5)) if obs > 0 else 0.0
    return obs, expect, p_lo, lo, hi


def main():
    root = sc.root_arg(sys.argv)
    names = sc.opt(sys.argv, "--runs", ",".join(sc.POOL100), str).split(",")
    T = sc.opt(sys.argv, "--T", sc.LATTICE_T)
    t0 = sc.opt(sys.argv, "--t0", sc.LATTICE_T0)
    runs = sc.load_runs(root, names)
    rows = sc.pooled(runs, names)
    print(f"lattice t0 = {t0} s, T = {T} s; later = playback events at or after {sc.LATER_S:g} s; "
          f"{len(rows)} openings of {'+'.join(names)}")

    print("\n=== Claim 6 (a): before/after in lattice opportunities")
    for lab, rs in [("pooled", rows)] + [(n, runs[n]) for n in names]:
        o1 = o2 = n1 = n2 = 0
        for o in rs:
            ks = sorted(sc.lattice_k(t, T, t0) for t in sc.later(o))
            pts = list(risk_points(o, T, t0))
            if ks:
                n1 += 1
                n2 += len(ks) - 1
                o1 += sum(1 for k in pts if k <= ks[0])
                o2 += sum(1 for k in pts if k > ks[0])
            else:
                o1 += len(pts)
        p = binomtest(n2, n1 + n2, o2 / (o1 + o2)).pvalue
        print(f"  {lab}: state 1 {n1} events at {o1} points = {n1 / o1:.4f} per point; state 2 {n2} at {o2} = "
              f"{n2 / o2:.4f} per point; ratio {(n1 / o1) / (n2 / o2):.2f}; conditional binomial p = {p:.3g}")

    print("\n=== Claim 6 (b): conditional analysis stratified by lattice point (any common time profile allowed)")
    for lab, by_run in (("strata = lattice point", False), ("strata = run x lattice point", True)):
        strata = build_strata(rows, T, t0, by_run=by_run)
        fitted, ll = fit_groups(strata, [1])
        obs, ex, p, lo, hi = exact_two_group(strata)
        th = fitted[1]
        print(f"  {lab}: state-2 events {obs} against {ex:.2f} expected at theta = 1; theta (state 2 / state 1) "
              f"conditional MLE {th[0]:.4f} (profile 95 % {th[1]:.4f} to {th[2]:.4f}; exact 95 % {lo:.4f} to "
              f"{hi:.4f}), 1/theta {1 / th[0]:.1f}; exact one-sided p (theta = 1) = {p:.3g}")
    strata500 = build_strata(runs[names[0]], T, t0) if names else None
    if strata500:
        fitted, ll = fit_groups(strata500, [1])
        obs, ex, p, lo, hi = exact_two_group(strata500)
        print(f"  {names[0]} alone, strata = lattice point: state-2 events {obs} against {ex:.2f}; theta "
              f"{fitted[1][0]:.4f} (exact 95 % {lo:.4f} to {hi:.4f}); exact one-sided p = {p:.3g}")

    print("\n=== Claim 6 (c): state 2 split by lattice points since the opening's first later event")
    for cuts in ((5,), (5, 20)):
        def grp(o, k, kf, cuts=cuts):
            d = k - kf
            for i, c in enumerate(cuts):
                if d <= c:
                    return i + 1
            return len(cuts) + 1
        labels = {}
        prev = 0
        for i, c in enumerate(cuts):
            labels[i + 1] = f"d {prev + 1} to {c} ({(prev + 1) * T:.0f} to {c * T:.0f} s)"
            prev = c
        labels[len(cuts) + 1] = f"d > {cuts[-1]} (> {cuts[-1] * T:.0f} s)"
        for lab, by_run in (("strata = lattice point", False), ("strata = run x lattice point", True)):
            strata = build_strata(rows, T, t0, by_run=by_run, groups=grp)
            gs = sorted({g for st in strata.values() for g in st if g})
            fitted, ll = fit_groups(strata, gs)
            # observed and null-expected (theta = 1) per group
            obs = {g: 0 for g in gs}
            ex = {g: 0.0 for g in gs}
            atrisk = {g: 0 for g in gs}
            for st in strata.values():
                m = sum(x for _, x in st.values())
                n = sum(nn for nn, _ in st.values())
                for g in gs:
                    if g in st:
                        obs[g] += st[g][1]
                        atrisk[g] += st[g][0]
                        ex[g] += m * st[g][0] / n
            print(f"  {lab}, cuts {cuts}:")
            for g in gs:
                th = fitted[g]
                print(f"    {labels[g]}: {obs[g]} events at {atrisk[g]} opening-points, {ex[g]:.2f} expected at "
                      f"theta = 1, O/E {obs[g] / ex[g]:.3f}; theta {th[0]:.4f} (profile 95 % {th[1]:.4f} to "
                      f"{th[2]:.4f})")
            if len(gs) == 2:
                s1 = build_strata(rows, T, t0, by_run=by_run, groups=lambda o, k, kf: 1)
                f1, ll1 = fit_groups(s1, [1])
                lr = 2 * (ll - ll1)
                from scipy.stats import chi2
                print(f"    one theta against two: LR {lr:.2f}, p {chi2.sf(lr, 1):.3g}")

    print("\n=== Claim 6 (d): event size (exact-zero run on the digital input) by order")
    first, subs, early = [], [], []
    for o in rows:
        ev = sc.later_events(o)
        for i, e in enumerate(sorted(ev, key=lambda e: e["t"])):
            (first if i == 0 else subs).append((e["zero_runs"].get(sc.DIGITAL, 0), e["t"], o["run"], o["opening"]))
        early += [(e["zero_runs"].get(sc.DIGITAL, 0), e["t"]) for e in o["events"] if e["t"] < sc.EARLY_S]
    big = lambda z: z > 60  # three packets or more (two packets of 23 to 25 frames are 46 to 50)
    a, b = sum(big(z) for z, *_ in first), sum(big(z) for z, *_ in subs)
    print(f"  first later events: {a} of {len(first)} of three packets or more; subsequent: {b} of {len(subs)}; "
          f"early events (< 10 s): {sum(big(z) for z, _ in early)} of {len(early)}")
    print(f"  Fisher's exact test, first against subsequent: p two-sided {fisher_exact([[a, len(first) - a], [b, len(subs) - b]])[1]:.3g}")
    print("  the events of three packets or more:")
    for z, t, run, op in sorted([(z, t, r, op) for z, t, r, op in first if big(z)] +
                                [(z, t, r, op) for z, t, r, op in subs if big(z)], key=lambda v: (v[2], v[3])):
        tag = "first" if any(t == tt for _, tt, _, _ in first) else "subsequent"
        o = next(o for o in rows if o["run"] == run and o["opening"] == op)
        prev = [x for x in sorted(sc.later(o)) if x < t]
        gap = f", {t - prev[-1]:.1f} s after the previous later event" if prev else ""
        print(f"    {run} opening {op}: {t:.3f} s, zero run {z} frames, {tag}{gap}")
    print(f"  subsequent events of two packets: {[(r, op, round(t, 1)) for z, t, r, op in subs if not big(z)]}")

    print("\n=== Claim 7: Rayleigh's R on the lattice period")
    for t_min, lab in ((sc.EARLY_S, "after 10 s"), (sc.LATER_S, "at or after 20 s")):
        f, s = [], []
        for o in rows:
            ts = sorted(e["t"] for e in o["events"] if e["t"] > t_min - 1e-12 and e["path"] == "playback"
                        and (e["t"] > t_min if t_min == sc.EARLY_S else True))
            if ts:
                f.append(ts[0])
                s += ts[1:]
        for g_lab, g in (("first", f), ("subsequent", s), ("all", f + s)):
            R, ang, p = sc.rayleigh(g, T)
            res = [sc.lattice_residual(t, T, t0) for t in g]
            print(f"  {lab}, {g_lab}: {len(g)} events, R = {R:.3f}, Rayleigh p = {p:.2g}, mean phase "
                  f"{ang / (2 * math.pi) * T:+.3f} s mod T; lattice residuals mean {np.mean(res):+.3f} s, rms "
                  f"{math.sqrt(np.mean(np.square(res))):.3f} s, largest |r| {np.max(np.abs(res)):.2f} s")
        # do the two groups' mean lattice phases differ? permutation of the group labels
        ph = np.exp(2j * np.pi * np.array(f + s) / T)
        nf = len(f)

        def diff(z):
            return abs(np.angle(z[:nf].mean() / z[nf:].mean()))
        d_obs = diff(ph)
        rng = np.random.default_rng(7)
        perm = np.array([diff(rng.permutation(ph)) for _ in range(20000)])
        print(f"  {lab}: mean-phase difference first against subsequent {d_obs / (2 * math.pi) * T:.3f} s; "
              f"permutation p (20000) = {np.mean(perm >= d_obs):.3f}")


if __name__ == "__main__":
    main()
