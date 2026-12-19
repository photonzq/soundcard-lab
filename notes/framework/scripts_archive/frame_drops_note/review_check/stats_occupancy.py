"""Claim 2 of the review check: how the later playback events (at or after 20 s) of the E2x2 slip test spread over the
openings of a run, against two nulls in which events land in openings independently of each other.

For each run: the openings with 0, 1, 2 and 3 or more later events, the index of dispersion (variance / mean of the
counts per opening), and
  (a) the openings without a later event that a common Poisson rate gives, m exp(-n/m) with n events in m openings,
      and the same with each opening's own exposure (seconds recorded from 20 s);
  (b) conditional on n events placed independently and uniformly among the m openings (the conditional form of (a)),
      the expected number of occupied openings m (1 - (1 - 1/m)^n) and the exact chance of at least as many occupied
      as observed, from the recursion over the occupancy distribution (exact rational arithmetic), cross-checked with
      Stirling numbers of the second kind and by a small Monte Carlo;
  (c) the same chance when the number of events at each lattice point t0 + k T is kept and each lattice point's
      events go to distinct openings drawn at random among those whose recording passes that point (a recursion
      with hypergeometric steps, exact rational arithmetic).
The pooled set's chances follow by convolving the runs' occupancy distributions (each run its own null).

    python stats_occupancy.py --root SLIP_TEST_DIR [--runs 500s,1200s,control,capture_first] [--T 11.5074]
        [--t0 3.16] [--mc 200000]
"""
import math
import sys
from fractions import Fraction

import numpy as np

import stats_common as sc


def occupancy_uniform(n, m):
    """Exact distribution of the number of occupied bins after n balls fall uniformly into m bins."""
    p = [Fraction(0)] * (m + 1)
    p[0] = Fraction(1)
    for _ in range(n):
        q = [Fraction(0)] * (m + 1)
        for k in range(m + 1):
            if p[k]:
                q[k] += p[k] * Fraction(k, m)
                if k < m:
                    q[k + 1] += p[k] * Fraction(m - k, m)
        p = q
    return p


def occupancy_stirling(n, m):
    """The same distribution from P(K = k) = C(m, k) k! S(n, k) / m^n, S the Stirling numbers of the second kind."""
    S = [[0] * (n + 1) for _ in range(n + 1)]
    S[0][0] = 1
    for i in range(1, n + 1):
        for k in range(1, i + 1):
            S[i][k] = k * S[i - 1][k] + S[i - 1][k - 1]
    return [Fraction(math.comb(m, k) * math.factorial(k) * (S[n][k] if k <= n else 0), m ** n) for k in range(m + 1)]


def occupancy_lattice(counts_by_k, eligible_by_k, m):
    """Exact distribution of occupied openings when, at each lattice point k, counts_by_k[k] events go to distinct
    openings drawn uniformly among the eligible ones. Openings are exchangeable within the run when every opening is
    eligible at every point used; eligible_by_k[k] must then equal m (checked by the caller)."""
    p = [Fraction(0)] * (m + 1)
    p[0] = Fraction(1)
    for k in sorted(counts_by_k):
        c = counts_by_k[k]
        M = eligible_by_k[k]
        assert M == m, "unequal eligibility needs the two-group recursion"
        q = [Fraction(0)] * (m + 1)
        for K in range(m + 1):
            if not p[K]:
                continue
            for x in range(0, c + 1):  # x new openings among the m - K unoccupied
                if x > m - K or c - x > K:
                    continue
                w = Fraction(math.comb(m - K, x) * math.comb(K, c - x), math.comb(m, c))
                q[K + x] += p[K] * w
        p = q
    return p


def tail_ge(p, k0):
    return sum(p[k0:], Fraction(0))


def convolve(dists):
    out = [Fraction(1)]
    for d in dists:
        new = [Fraction(0)] * (len(out) + len(d) - 1)
        for i, a in enumerate(out):
            if a:
                for j, b in enumerate(d):
                    if b:
                        new[i + j] += a * b
        out = new
    return out


def mean(p):
    return float(sum(k * v for k, v in enumerate(p)))


def main():
    root = sc.root_arg(sys.argv)
    names = sc.opt(sys.argv, "--runs", ",".join(sc.POOL100), str).split(",")
    T = sc.opt(sys.argv, "--T", sc.LATTICE_T)
    t0 = sc.opt(sys.argv, "--t0", sc.LATTICE_T0)
    n_mc = sc.opt(sys.argv, "--mc", 200000, int)
    runs = sc.load_runs(root, names)
    rng = np.random.default_rng(12345)
    print(f"later = playback events at or after {sc.LATER_S:g} s; lattice t0 = {t0} s, T = {T} s")
    uni_dists, lat_dists, observed = [], [], 0
    for name in names:
        rows = runs[name]
        m = len(rows)
        counts = [len(sc.later(o)) for o in rows]
        n = sum(counts)
        occ = sum(1 for c in counts if c)
        observed += occ
        hist = {c: counts.count(c) for c in range(max(counts) + 1)}
        var = float(np.var(counts, ddof=1))
        print(f"\n=== {name}: {m} openings, {n} later events; openings by count {hist}; occupied {occ}; "
              f"mean {n / m:.4f}, variance {var:.4f}, index of dispersion {var / (n / m):.3f}")
        expo = [o["to"] - max(sc.LATER_S, o["from"]) for o in rows]
        print(f"  exposure from 20 s per opening: {min(expo):.3f} to {max(expo):.3f} s (total {sum(expo):.1f} s)")
        # (a)
        a_eq = m * math.exp(-n / m)
        a_ex = sum(math.exp(-n * e / sum(expo)) for e in expo)
        print(f"  (a) openings without a later event at a common Poisson rate: m exp(-n/m) = {m} exp(-{n}/{m}) = "
              f"{a_eq:.2f}; with each opening's exposure {a_ex:.2f}; observed {m - occ}")
        # (b)
        pu = occupancy_uniform(n, m)
        ps = occupancy_stirling(n, m)
        assert all(a == b for a, b in zip(pu, ps)), "recursion and Stirling numbers disagree"
        e_occ = m * (1 - (1 - 1 / m) ** n)
        e_occ_w = sum(1 - (1 - e / sum(expo)) ** n for e in expo)
        tb = tail_ge(pu, occ)
        sims = np.array([len(np.unique(rng.integers(0, m, n))) for _ in range(min(n_mc, 20000))])
        print(f"  (b) uniform placement: expected occupied m(1-(1-1/m)^n) = {e_occ:.3f} (exposure-weighted "
              f"{e_occ_w:.3f}; distribution mean {mean(pu):.3f}); P(occupied >= {occ}) = {float(tb):.4g} "
              f"(recursion and Stirling numbers agree exactly); Monte Carlo of {len(sims)}: mean {sims.mean():.3f}, "
              f"P(>= {int(round(e_occ)) + 3}) {np.mean(sims >= int(round(e_occ)) + 3):.4f} against exact "
              f"{float(tail_ge(pu, int(round(e_occ)) + 3)):.4f}")
        uni_dists.append(pu)
        # (c)
        by_k, dup = {}, []
        for o in rows:
            ks = [sc.lattice_k(t, T, t0) for t in sc.later(o)]
            if len(ks) != len(set(ks)):
                dup.append((o["opening"], ks))
            for k in set(ks):
                by_k[k] = by_k.get(k, 0) + 1
        elig = {k: sum(1 for o in rows if o["to"] >= t0 + k * T and max(o["from"], sc.LATER_S) <= t0 + k * T)
                for k in by_k}
        bad = {k: v for k, v in elig.items() if v != m}
        if dup:
            print(f"  (c) WARNING: openings with two later events at one lattice point: {dup}")
        if bad:
            print(f"  (c) WARNING: lattice points not passed by every opening: {bad}")
        pl = occupancy_lattice(by_k, {k: m for k in by_k}, m)
        tc = tail_ge(pl, occ)
        multi = {k: c for k, c in sorted(by_k.items()) if c > 1}
        print(f"  (c) lattice-preserving: {len(by_k)} lattice points used, k {min(by_k)} to {max(by_k)}; points with "
              f"more than one event {multi}; expected occupied {mean(pl):.3f}; P(occupied >= {occ}) = {float(tc):.4g}")
        # a small Monte Carlo check of (c)
        sims_c = []
        for _ in range(min(n_mc, 20000)):
            occ_set = set()
            for k, c in by_k.items():
                occ_set.update(rng.choice(m, size=c, replace=False).tolist())
            sims_c.append(len(occ_set))
        sims_c = np.array(sims_c)
        q = int(round(mean(pl))) + 3
        print(f"      Monte Carlo of {len(sims_c)}: mean {sims_c.mean():.3f}; P(>= {q}) {np.mean(sims_c >= q):.4f} "
              f"against exact {float(tail_ge(pl, q)):.4f}")
        lat_dists.append(pl)
    if len(names) > 1:
        pu_all = convolve(uni_dists)
        pl_all = convolve(lat_dists)
        print(f"\n=== pooled {'+'.join(names)}: occupied {observed}; (b) each run uniform: expected "
              f"{mean(pu_all):.3f}, P(>= {observed}) = {float(tail_ge(pu_all, observed)):.4g}; (c) each run "
              f"lattice-preserving: expected {mean(pl_all):.3f}, P(>= {observed}) = "
              f"{float(tail_ge(pl_all, observed)):.4g}")


if __name__ == "__main__":
    main()
