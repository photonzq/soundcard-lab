"""Claims 5 and 8 of the review check: point-process models of the later playback events (at or after 20 s) of the
E2x2 slip test, fitted by maximum likelihood with each opening's exact exposure (20 s to the end of its recording).

The log-likelihood of a point process with intensity lambda(t) observed on segments, with events t_i, is
    log L = sum_i log lambda(t_i) - sum over segments of the integral of lambda(t) dt.
An opening's state is 1 from 20 s up to and including its first later event and 2 after it. Models:
    (c)   constant rate lambda;
    (i)   lambda0 exp(-t/tau), t the time since the streams started (the note's Eq. 13, slip_runs_compare.py, decay);
    (ii)  lambda1 in state 1, lambda2 in state 2, constant in time;
    (iii) lambda_s exp(-t/tau), the state's rate times one common decay.
The rates are profiled out (lambda_s = n_s / integral of exp(-t/tau) over state s's segments) and 1/tau is found by
a bounded scalar search, allowed to be negative (a rising rate); tau's 95 % interval is where the profile drops 1.92.

It also prints the population-averaged rate that models (i) and (ii) give at several times, reproduces Table 13's
four fits of model (i) with the project's own grid (slip_runs_compare.py, decay), as a
check of the exposure handling; prints observed and expected (model) counts of first and of subsequent events in time
bins, and of subsequent events by the time since the opening's first later event (with the split at 60 and 100 s
after it); a decay fitted within each state alone; the counts per opening against each model; and (claim 8) the chance that Section 3's record, 237.6 to 7972.1 s of its stream, holds no event under
each model, with intervals.

    python stats_models.py --root SLIP_TEST_DIR [--runs 500s,1200s,control,capture_first]
"""
import math
import sys

import numpy as np
from scipy.integrate import quad
from scipy.optimize import brentq, minimize_scalar
from scipy.stats import binom, binomtest, chi2, poisson

import stats_common as sc

RECORD = (237.6, 7972.1)  # Section 3's record in seconds after its stream started (the note's Eq. 14)


def integ(a, b, beta):
    """Integral of exp(-beta t) from a to b."""
    if b <= a:
        return 0.0
    if abs(beta) < 1e-12:
        return b - a
    return math.exp(-beta * a) * (-math.expm1(-beta * (b - a))) / beta


def segments(rows, two_states=True):
    """Exposure segments (a, b, state) and events (t, state) of the openings, from 20 s on."""
    seg, ev = [], []
    for o in rows:
        a, b = max(sc.LATER_S, o["from"]), o["to"]
        t = sorted(sc.later(o))
        if not two_states:
            seg.append((a, b, 1))
            ev += [(x, 1) for x in t]
            continue
        if t:
            seg.append((a, t[0], 1))
            seg.append((t[0], b, 2))
            ev.append((t[0], 1))
            ev += [(x, 2) for x in t[1:]]
        else:
            seg.append((a, b, 1))
    return seg, ev


def profile(seg, ev, beta, states):
    """Profile log-likelihood at beta, with the rates of the given states profiled out; returns (logL, rates)."""
    ll = -beta * sum(t for t, _ in ev) - len(ev)
    rates = {}
    for s in states:
        n = sum(1 for _, q in ev if q == s)
        W = sum(integ(a, b, beta) for a, b, q in seg if q == s)
        rates[s] = n / W
        ll += n * math.log(n / W) if n else 0.0
    return ll, rates


def fit(seg, ev, states, free_beta=True, lo=-0.004, hi=0.03):
    if not free_beta:
        ll, r = profile(seg, ev, 0.0, states)
        return {"beta": 0.0, "ll": ll, "rates": r}
    f = lambda b: -profile(seg, ev, b, states)[0]
    grid = np.linspace(lo, hi, 400)
    vals = [f(b) for b in grid]
    i = int(np.argmin(vals))
    res = minimize_scalar(f, bounds=(grid[max(i - 1, 0)], grid[min(i + 1, len(grid) - 1)]), method="bounded",
                          options={"xatol": 1e-10})
    b = float(res.x)
    ll, r = profile(seg, ev, b, states)
    # 95 % profile interval of beta (drop of 1.92)
    g = lambda x: profile(seg, ev, x, states)[0] - (ll - 1.920729)
    try:
        b_lo = brentq(g, lo * 3, b) if g(lo * 3) < 0 else float("-inf")
    except ValueError:
        b_lo = float("nan")
    try:
        b_hi = brentq(g, b, hi * 3) if g(hi * 3) < 0 else float("inf")
    except ValueError:
        b_hi = float("nan")
    return {"beta": b, "ll": ll, "rates": r, "beta_lo": b_lo, "beta_hi": b_hi}


def tau_str(beta):
    if beta == 0:
        return "inf"
    return f"{1 / beta:.1f}"


def project_grid_decay(rows, start=20.0):
    """slip_runs_compare.py, decay, as written there (grid of tau from 10^1.5 to 10^4.5 in steps of 10^0.001)."""
    t = [x for o in rows for x in sc.later(o, start, path=None)]
    ends = [o["to"] for o in rows]
    n = len(t)

    def loglik(tau):
        w = sum(tau * (math.exp(-start / tau) - math.exp(-e / tau)) for e in ends)
        lam0 = n / w
        return sum(math.log(lam0) - x / tau for x in t) - n, lam0

    taus = [10 ** (1.5 + 0.001 * i) for i in range(3001)]
    ll = [loglik(tau)[0] for tau in taus]
    i = max(range(len(taus)), key=lambda j: ll[j])
    tau, (lmax, lam0) = taus[i], loglik(taus[i])
    expo = sum(e - start for e in ends)
    l_const = n * math.log(n / expo) - n
    lr = 2 * (lmax - l_const)
    inside = [taus[j] for j in range(len(taus)) if ll[j] >= lmax - 1.92]
    a, b = RECORD
    mu = lam0 * tau * (math.exp(-a / tau) - math.exp(-b / tau))
    return {"n": n, "expo": expo, "tau": tau, "tau_lo": min(inside), "tau_hi": max(inside), "lam0": lam0, "lr": lr,
            "p": chi2.sf(lr, 1), "mu": mu, "p0": math.exp(-mu), "ll": lmax}


def rate_fn(model, state, t):
    beta, r = model["beta"], model["rates"]
    lam = r.get(state, r.get(1))
    return lam * math.exp(-beta * t)


def expected(model, a, b, state):
    beta, r = model["beta"], model["rates"]
    lam = r.get(state, r.get(1))
    return lam * integ(a, b, beta)


def count_dist(model, a, b, kmax=4):
    """P(N = k) on [a, b] for a two-state model (one-state models give a Poisson count)."""
    beta, r = model["beta"], model["rates"]
    l1 = r.get(1)
    l2 = r.get(2, l1)
    L1 = lambda x, y: l1 * integ(x, y, beta)
    L2 = lambda x, y: l2 * integ(x, y, beta)
    p = [math.exp(-L1(a, b))]
    for k in range(1, kmax):
        val = quad(lambda s: l1 * math.exp(-beta * s) * math.exp(-L1(a, s)) * poisson.pmf(k - 1, L2(s, b)), a, b,
                   limit=200)[0]
        p.append(val)
    p.append(max(0.0, 1 - sum(p)))
    return p


def main():
    root = sc.root_arg(sys.argv)
    names = sc.opt(sys.argv, "--runs", ",".join(sc.POOL100), str).split(",")
    runs = sc.load_runs(root)

    print("=== Table 13 reproduced with slip_runs_compare.py's grid (model (i), every event of any path from 20 s)")
    first19 = sc.load(root / sc.FIRST19, "1200s_first19")
    sets13 = [("500s + first 19 of 1200s", runs["500s"] + first19),
              ("+ control", runs["500s"] + first19 + runs["control"]),
              ("500s + 1200s(20) + control", runs["500s"] + runs["1200s"] + runs["control"]),
              ("+ capture_first", runs["500s"] + runs["1200s"] + runs["control"] + runs["capture_first"])]
    for lab, rows in sets13:
        g = project_grid_decay(rows)
        seg, ev = segments(rows, two_states=False)
        m = fit(seg, ev, [1])
        print(f"  {lab}: {g['n']} events in {g['expo']:.1f} s; grid tau {g['tau']:.1f} s ({g['tau_lo']:.1f} to "
              f"{g['tau_hi']:.1f}), lam0 {g['lam0']:.4e} per s, LR {g['lr']:.2f}, p {g['p']:.2g}, record mu "
              f"{g['mu']:.3f}, chance of none {g['p0']:.3f}; continuous fit tau {tau_str(m['beta'])} s, lam0 "
              f"{m['rates'][1]:.4e}, log L {m['ll']:.3f}")

    rows = [o for n in names for o in runs[n]]
    print(f"\n=== Models fitted to {'+'.join(names)} ({len(rows)} openings)")
    seg1, ev1 = segments(rows, two_states=False)
    seg2, ev2 = segments(rows, two_states=True)
    mc = fit(seg1, ev1, [1], free_beta=False)
    mi = fit(seg1, ev1, [1])
    mii = fit(seg2, ev2, [1, 2], free_beta=False)
    miii = fit(seg2, ev2, [1, 2])
    n = len(ev1)
    print(f"  events {n}, exposure {sum(b - a for a, b, _ in seg1):.1f} s, sum of event times {sum(t for t, _ in ev1):.2f} s")
    for lab, m, k in (("(c) constant", mc, 1), ("(i) lam0 exp(-t/tau)", mi, 2), ("(ii) two states", mii, 2),
                      ("(iii) two states x exp(-t/tau)", miii, 3)):
        extra = ""
        if "beta_lo" in m:
            extra = (f"; 1/tau = {m['beta']:.6f} per s (95 % {m['beta_lo']:.6f} to {m['beta_hi']:.6f}), tau "
                     f"{tau_str(m['beta'])} s (95 % {tau_str(m['beta_hi'])} to {tau_str(m['beta_lo'])} s)")
        rates = ", ".join(f"lambda{s} {v:.4e} per s" for s, v in m["rates"].items())
        print(f"  {lab}: log L = {m['ll']:.3f}, AIC = {2 * k - 2 * m['ll']:.2f}; {rates}{extra}")
    print(f"  (i) against (c): LR {2 * (mi['ll'] - mc['ll']):.2f}; (iii) against (ii): log L gain "
          f"{miii['ll'] - mii['ll']:.3f}, LR {2 * (miii['ll'] - mii['ll']):.3f}, p {chi2.sf(2 * (miii['ll'] - mii['ll']), 1):.3g}; "
          f"(iii) against (i): LR {2 * (miii['ll'] - mi['ll']):.2f}, p {chi2.sf(2 * (miii['ll'] - mi['ll']), 1):.3g}; "
          f"AIC(i) - AIC(ii) = {2 * (mii['ll'] - mi['ll']):.2f}")

    l1, l2 = mii["rates"][1], mii["rates"][2]
    print("  population-averaged rate (per 1000 s) at time t: (i) lam0 exp(-t/tau); (ii) lambda2 + (lambda1 - lambda2) "
          "exp(-lambda1 (t - 20)), an approach to the floor lambda2 with time constant 1/lambda1 = "
          f"{1 / l1:.0f} s")
    print("    " + "; ".join(f"t {t:g} s: (i) {1000 * rate_fn(mi, 1, t):.3f}, (ii) "
                             f"{1000 * (l2 + (l1 - l2) * math.exp(-l1 * (t - 20))):.3f}"
                             for t in (50, 100, 200, 300, 500, 800, 1200, 3000)))

    print("\n=== Observed and expected first later events in time bins (state 1 exposure)")
    bins = [(20, 50), (50, 100), (100, 200), (200, 300), (300, 400), (400, 501), (501, 800), (800, 1201)]
    print("  bin (s)        first events   state-1 s   per 1000 s   E(i)   E(ii)   E(iii)")
    for lo, hi in bins:
        obs = sum(1 for t, s in ev2 if s == 1 and lo <= t < hi)
        x = sum(max(0.0, min(b, hi) - max(a, lo)) for a, b, s in seg2 if s == 1)
        ei = sum(expected(mi, max(a, lo), min(b, hi), 1) for a, b, s in seg2 if s == 1 and min(b, hi) > max(a, lo))
        eii = sum(expected(mii, max(a, lo), min(b, hi), 1) for a, b, s in seg2 if s == 1 and min(b, hi) > max(a, lo))
        eiii = sum(expected(miii, max(a, lo), min(b, hi), 1) for a, b, s in seg2 if s == 1 and min(b, hi) > max(a, lo))
        print(f"  {lo:4d} to {hi:4d}   {obs:12d} {x:11.1f} {1000 * obs / x if x else float('nan'):11.3f} {ei:7.2f} "
              f"{eii:7.2f} {eiii:7.2f}")
    print("\n=== Observed and expected subsequent later events in time bins (state 2 exposure)")
    print("  bin (s)        events   state-2 s   per 1000 s   E(i)   E(ii)   E(iii)")
    for lo, hi in bins:
        obs = sum(1 for t, s in ev2 if s == 2 and lo <= t < hi)
        x = sum(max(0.0, min(b, hi) - max(a, lo)) for a, b, s in seg2 if s == 2)
        ei = sum(expected(mi, max(a, lo), min(b, hi), 1) for a, b, s in seg2 if s == 2 and min(b, hi) > max(a, lo))
        eii = sum(expected(mii, max(a, lo), min(b, hi), 2) for a, b, s in seg2 if s == 2 and min(b, hi) > max(a, lo))
        eiii = sum(expected(miii, max(a, lo), min(b, hi), 2) for a, b, s in seg2 if s == 2 and min(b, hi) > max(a, lo))
        print(f"  {lo:4d} to {hi:4d}   {obs:6d} {x:11.1f} {1000 * obs / x if x else float('nan'):11.3f} {ei:7.2f} "
              f"{eii:7.2f} {eiii:7.2f}")
    tail = {}
    for lab, m in (("(i)", mi), ("(ii)", mii), ("(iii)", miii)):
        e = 0.0
        for a, b, s in seg2:
            if b > 501:
                e += expected(m, max(a, 501), b, s if lab != "(i)" else 1)
        tail[lab] = e
    n_tail = sum(1 for t, _ in ev2 if t >= 501)
    print(f"  beyond 501 s (1200 s openings only): observed {n_tail}; expected " +
          ", ".join(f"{k} {v:.2f} (P(<= {n_tail}) {poisson.cdf(n_tail, v):.3f})" for k, v in tail.items()))
    print("  totals: first events observed "
          f"{sum(1 for _, s in ev2 if s == 1)}, E(i) {sum(expected(mi, a, b, 1) for a, b, s in seg2 if s == 1):.2f}; "
          f"subsequent observed {sum(1 for _, s in ev2 if s == 2)}, E(i) "
          f"{sum(expected(mi, a, b, 1) for a, b, s in seg2 if s == 2):.2f}")

    print("\n=== Subsequent events by the time since the opening's first later event")
    ubins = [(0, 30), (30, 60), (60, 120), (120, 250), (250, 500), (500, 1200)]
    starts = {}
    for o in rows:
        t = sorted(sc.later(o))
        if t:
            starts[id(o)] = (t[0], o["to"], t[1:])
    print("  since first (s)   events   seconds   per 1000 s   E(i)   E(ii)   E(iii)")
    for u0, u1 in ubins:
        obs = sum(1 for c, b, rest in starts.values() for t in rest if u0 <= t - c < u1)
        x = sum(max(0.0, min(b, c + u1) - (c + u0)) for c, b, rest in starts.values())
        ei = sum(expected(mi, c + u0, min(b, c + u1), 1) for c, b, rest in starts.values() if min(b, c + u1) > c + u0)
        eii = sum(expected(mii, c + u0, min(b, c + u1), 2) for c, b, rest in starts.values() if min(b, c + u1) > c + u0)
        eiii = sum(expected(miii, c + u0, min(b, c + u1), 2) for c, b, rest in starts.values()
                   if min(b, c + u1) > c + u0)
        print(f"  {u0:4d} to {u1:4d}     {obs:6d} {x:9.1f} {1000 * obs / x if x else float('nan'):11.3f} {ei:7.2f} "
              f"{eii:7.2f} {eiii:7.2f}")
    gaps = sorted(round(t - c, 1) for c, b, rest in starts.values() for t in rest)
    print(f"  the subsequent events' times since the first: {gaps}")
    for cut in (60.0, 100.0):
        na = sum(1 for c, b, rest in starts.values() for t in rest if t - c < cut)
        nb = sum(1 for c, b, rest in starts.values() for t in rest if t - c >= cut)
        xa = sum(min(b, c + cut) - c for c, b, rest in starts.values())
        xb = sum(max(0.0, b - (c + cut)) for c, b, rest in starts.values())
        eia = sum(expected(mi, c, min(b, c + cut), 1) for c, b, rest in starts.values())
        eib = sum(expected(mi, c + cut, b, 1) for c, b, rest in starts.values() if b > c + cut)
        p = binomtest(na, na + nb, xa / (xa + xb)).pvalue
        print(f"  first {cut:g} s after the first later event: {na} in {xa:.0f} s ({1000 * na / xa:.3f} per 1000 s; "
              f"E(i) {eia:.2f}); afterwards {nb} in {xb:.0f} s ({1000 * nb / xb:.3f} per 1000 s; E(i) {eib:.2f}); "
              f"conditional binomial p = {p:.3g}; state 1 rate {1000 * mii['rates'][1]:.3f} per 1000 s")

    print("\n=== Decay within each state separately (rate lambda_s exp(-t/tau_s) fitted to that state's events only)")
    for s in (1, 2):
        segs = [(a, b, q) for a, b, q in seg2 if q == s]
        evs = [(t, q) for t, q in ev2 if q == s]
        ms = fit(segs, evs, [s])
        m0 = fit(segs, evs, [s], free_beta=False)
        lr = 2 * (ms["ll"] - m0["ll"])
        print(f"  state {s}: {len(evs)} events in {sum(b - a for a, b, _ in segs):.0f} s; 1/tau = {ms['beta']:.6f} per s "
              f"(95 % {ms['beta_lo']:.6f} to {ms['beta_hi']:.6f}), tau {tau_str(ms['beta'])} s; against a constant "
              f"rate LR {lr:.2f}, p {chi2.sf(lr, 1):.3g}")

    print("\n=== Later events per opening against each model (expected numbers of openings)")
    for L_lab, sel in (("500 s openings", lambda o: o["to"] < 600), ("1200 s openings", lambda o: o["to"] > 600)):
        grp = [o for o in rows if sel(o)]
        if not grp:
            continue
        a = sum(max(sc.LATER_S, o["from"]) for o in grp) / len(grp)
        b = sum(o["to"] for o in grp) / len(grp)
        obs = [sum(1 for o in grp if min(len(sc.later(o)), 4) == k) for k in range(5)]
        line = f"  {L_lab} ({len(grp)}, {a:.1f} to {b:.1f} s): observed 0..3, 4+: {obs}"
        for lab, m in (("(i)", mi), ("(ii)", mii), ("(iii)", miii)):
            if lab == "(i)":
                mu = expected(mi, a, b, 1)
                p = [poisson.pmf(k, mu) for k in range(4)] + [poisson.sf(3, mu)]
            else:
                p = count_dist(m, a, b)
            line += f"; {lab} " + "[" + ", ".join(f"{len(grp) * q:.1f}" for q in p) + "]"
        print(line)
    # chance of at most the observed number of openings without a later event, under (i) and (ii)
    for lab, m in (("(i)", mi), ("(ii)", mii)):
        dist = np.array([1.0])
        zeros_obs = 0
        for L_sel in (lambda o: o["to"] < 600, lambda o: o["to"] > 600):
            grp = [o for o in rows if L_sel(o)]
            if not grp:
                continue
            a = sum(max(sc.LATER_S, o["from"]) for o in grp) / len(grp)
            b = sum(o["to"] for o in grp) / len(grp)
            p0 = math.exp(-expected(m, a, b, 1))
            dist = np.convolve(dist, binom.pmf(np.arange(len(grp) + 1), len(grp), p0))
            zeros_obs += sum(1 for o in grp if not sc.later(o))
        print(f"  openings without a later event: observed {zeros_obs}; expected under {lab} "
              f"{float(np.dot(np.arange(len(dist)), dist)):.2f}; P(<= {zeros_obs}) = {dist[:zeros_obs + 1].sum():.3g}")
    cnt = np.array([len(sc.later(o)) for o in rows])
    print(f"  index of dispersion of the counts (all {len(rows)}, unequal exposures): {cnt.var(ddof=1) / cnt.mean():.3f}")

    print("\n=== Claim 8: chance that Section 3's record (237.6 to 7972.1 s of its stream) holds no event")
    ta, tb = RECORD
    for lab, rows13 in sets13:
        g = project_grid_decay(rows13)
        print(f"  (i) Table 13 fit '{lab}': tau {g['tau']:.1f} s, lam0 {g['lam0']:.4e}: mu {g['mu']:.3f}, chance "
              f"{g['p0']:.3f}")
    mu_i = mi["rates"][1] * integ(ta, tb, mi["beta"])
    print(f"  (i) continuous fit to the {len(rows)} openings: mu = {mu_i:.3f}, chance {math.exp(-mu_i):.3f}")
    # (i) over tau's profile interval
    vals = []
    for bb in np.linspace(mi["beta_lo"], mi["beta_hi"], 41):
        ll, r = profile(seg1, ev1, bb, [1])
        vals.append(r[1] * integ(ta, tb, bb))
    print(f"      over tau's 95 % interval: mu {min(vals):.3f} to {max(vals):.3f}, chance {math.exp(-max(vals)):.3f} to "
          f"{math.exp(-min(vals)):.3f}")
    l1, l2 = mii["rates"][1], mii["rates"][2]
    p_rev = math.exp(-l1 * (7735 - 20))
    p_state1 = math.exp(-l1 * (ta - sc.LATER_S))
    p_mix = math.exp(-l1 * (tb - sc.LATER_S)) + (1 - p_state1) * math.exp(-l2 * (tb - ta))
    print(f"  (ii) lambda1 {l1:.4e}, lambda2 {l2:.4e} per s: the reviewer's exp(-lambda1 (7735 - 20)) = {p_rev:.3g}; "
          f"for the record's span the state at 237.6 s matters: P(state 1 then) = exp(-lambda1 x {ta - 20:.1f}) = "
          f"{p_state1:.3f}; chance of none = exp(-lambda1 ({tb:.1f} - 20)) + (1 - {p_state1:.3f}) "
          f"exp(-lambda2 x {tb - ta:.1f}) = {p_mix:.4f}; in state 2 throughout: {math.exp(-l2 * (tb - ta)):.4f}")
    n2 = sum(1 for _, s in ev2 if s == 2)
    e2 = sum(b - a for a, b, s in seg2 if s == 2)
    lo2 = chi2.ppf(0.025, 2 * n2) / 2 / e2
    hi2 = chi2.ppf(0.975, 2 * n2 + 2) / 2 / e2
    for lab, l2x in (("lower", lo2), ("upper", hi2)):
        print(f"      lambda2 at Garwood's {lab} end {l2x:.4e}: chance {(1 - p_state1) * math.exp(-l2x * (tb - ta)):.4f}")
    # (ii') state 1 constant, state 2 decaying in time, fitted to state 2's events alone
    segs = [(a, b, q) for a, b, q in seg2 if q == 2]
    m2 = fit(segs, [(t, q) for t, q in ev2 if q == 2], [2])
    p_ii2 = math.exp(-l1 * (tb - sc.LATER_S)) + (1 - p_state1) * math.exp(-m2["rates"][2] * integ(ta, tb, m2["beta"]))
    print(f"  (ii') state 1 constant at lambda1, state 2 decaying with tau {tau_str(m2['beta'])} s (its own fit): "
          f"chance of none {p_ii2:.4f}")
    b3, r3 = miii["beta"], miii["rates"]
    ps1 = math.exp(-r3[1] * integ(sc.LATER_S, ta, b3))
    p3 = math.exp(-r3[1] * integ(sc.LATER_S, tb, b3)) + (1 - ps1) * math.exp(-r3[2] * integ(ta, tb, b3))
    print(f"  (iii) tau {tau_str(b3)} s, lambda1 {r3[1]:.4e}, lambda2 {r3[2]:.4e}: chance of none {p3:.4f}")
    for bb in (miii["beta_lo"], miii["beta_hi"]):
        if not math.isfinite(bb):
            continue
        ll, r = profile(seg2, ev2, bb, [1, 2])
        ps1b = math.exp(-r[1] * integ(sc.LATER_S, ta, bb))
        pb = math.exp(-r[1] * integ(sc.LATER_S, tb, bb)) + (1 - ps1b) * math.exp(-r[2] * integ(ta, tb, bb))
        print(f"      at the end of tau's interval tau = {tau_str(bb)} s: chance {pb:.4f}")


if __name__ == "__main__":
    main()
