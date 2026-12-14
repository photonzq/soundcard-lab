"""Two runs of the slip test compared statically (framework_plan.md, Section 74.7): the share of openings that slipped
before 2 s and before 10 s in each (Fisher's exact test); the slips per second in spans both runs recorded (conditional
binomial test of the counts against the opening-seconds); within the longer run, the rate before and after a split
time (conditional binomial test); and the slips that Section 67's lock-in record, from 237.6 to 7972.1 s of its
stream, would have held at the longer run's rates, with the chance of none. Slips on different inputs within 0.1 s
whose sizes agree modulo the tone's period are one event, as in slip_lattice.py.

    python slip_runs_compare.py SHORT=FILE LONG=FILE [--split 500] [--from 20] [--json OUT]"""
import json
import math
import sys
from pathlib import Path

from scipy.stats import binomtest, chi2, fisher_exact

MERGE_S = 0.1  # steps on different inputs within this many seconds are one event (Section 70.1)
RECORD = (237.6, 7972.1)  # the span of Section 67's lock-in record after its stream started (Section 67.1), s


def opt(name, default):
    return float(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default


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
                     "times": [e[0] for e in ev], "started": r["started"]})
    return rows


def count(rows, a, b):
    return sum(1 for r in rows for t in r["times"] if a <= t < b)


def exposure(rows, a, b):
    return sum(max(0.0, min(b, r["to"]) - max(a, r["from"])) for r in rows)


def garwood(n, x):
    lo = 0.0 if n == 0 else chi2.ppf(0.025, 2 * n) / 2 / x
    return lo, chi2.ppf(0.975, 2 * n + 2) / 2 / x


def compare_rates(lab, n1, x1, n2, x2):
    p = binomtest(n1, n1 + n2, x1 / (x1 + x2)).pvalue if n1 + n2 else float("nan")
    print(f"  {lab}: {n1} in {x1:.0f} s ({n1 / x1:.5f} per s) against {n2} in {x2:.0f} s ({n2 / x2:.5f} per s); "
          f"conditional binomial p = {p:.2g}")


def main():
    specs = [a for a in sys.argv[1:] if "=" in a and not a.startswith("--")]
    (n_s, f_s), (n_l, f_l) = (s.split("=", 1) for s in specs[:2])
    short, long_ = load(f_s), load(f_l)
    split, start = opt("--split", 500.0), opt("--from", 20.0)
    for name, rows in ((n_s, short), (n_l, long_)):
        print(f"{name}: {len(rows)} openings, recorded to {max(r['to'] for r in rows):.1f} s, first "
              f"{rows[0]['started']}, last {rows[-1]['started']}; {sum(len(r['times']) for r in rows)} events")
    for lim in (2.0, 10.0):
        k1 = sum(1 for r in short if any(t < lim for t in r["times"]))
        k2 = sum(1 for r in long_ if any(t < lim for t in r["times"]))
        p = fisher_exact([[k1, len(short) - k1], [k2, len(long_) - k2]])[1]
        print(f"slipped before {lim:g} s: {n_s} {k1} of {len(short)}, {n_l} {k2} of {len(long_)}; Fisher's p = {p:.2g}")
    common = min(max(r["to"] for r in short), max(r["to"] for r in long_))
    print("rates in the spans both runs recorded:")
    for a, b in ((start, 100.0), (100.0, common), (start, common)):
        compare_rates(f"{a:g} to {b:.0f} s, {n_s} against {n_l}", count(short, a, b), exposure(short, a, b),
                      count(long_, a, b), exposure(long_, a, b))
    end = max(r["to"] for r in long_)
    print(f"{n_l} before and after {split:g} s:")
    nb, xb = count(long_, start, split), exposure(long_, start, split)
    na, xa = count(long_, split, end + 1), exposure(long_, split, end + 1)
    compare_rates(f"{start:g} to {split:g} s against {split:g} s to the end", nb, xb, na, xa)
    lo_b, hi_b = garwood(nb, xb)
    lo_a, hi_a = garwood(na, xa)
    print(f"  Garwood's 95 % intervals: {lo_b:.5f} to {hi_b:.5f} per s before, {lo_a:.5f} to {hi_a:.5f} per s after")
    a, b = RECORD
    mu = nb / xb * (split - a) + na / xa * (b - split)
    mu_lo = lo_b * (split - a) + lo_a * (b - split)
    print(f"Section 67's record ({a:g} to {b:g} s) at {n_l}'s rates, the later one carried on past {end:.0f} s: "
          f"{nb / xb:.5f} x {split - a:.1f} + {na / xa:.5f} x {b - split:.1f} = {mu:.2f} slips expected, chance of "
          f"none exp(-{mu:.2f}) = {math.exp(-mu):.3f}; at the intervals' lower ends {mu_lo:.2f}, chance "
          f"{math.exp(-mu_lo):.3f}")
    fit = decay(short + long_, start)
    if "--json" in sys.argv:
        out = Path(sys.argv[sys.argv.index("--json") + 1])
        out.write_text(json.dumps(fit, indent=1), encoding="utf-8", newline="\n")


def decay(rows, start):
    """Both runs pooled from START on: a rate lam0 exp(-t / tau), fitted by maximum likelihood over the events'
    times and each opening's recorded span, against a constant rate (likelihood-ratio test, one degree of freedom);
    tau's 95 % interval from the profile likelihood (a drop of 1.92); the record of Section 67 at the fitted rate."""
    t = [x for r in rows for x in r["times"] if x >= start]
    ends = [r["to"] for r in rows]
    n = len(t)

    def loglik(tau):
        w = sum(tau * (math.exp(-start / tau) - math.exp(-e / tau)) for e in ends)
        lam0 = n / w
        return sum(math.log(lam0) - x / tau for x in t) - n, lam0

    taus = [10 ** (1.5 + 0.001 * i) for i in range(3001)]  # 32 s to 32 000 s
    ll = [loglik(tau)[0] for tau in taus]
    i = max(range(len(taus)), key=lambda j: ll[j])
    tau, (lmax, lam0) = taus[i], loglik(taus[i])
    expo = sum(e - start for e in ends)
    l_const = n * math.log(n / expo) - n
    lr = 2 * (lmax - l_const)
    inside = [taus[j] for j in range(len(taus)) if ll[j] >= lmax - 1.92]
    print(f"both runs pooled from {start:g} s: {n} events in {expo:.0f} s; a decaying rate lam0 exp(-t/tau) fits best "
          f"at tau = {tau:.0f} s (95 % interval {min(inside):.0f} to {max(inside):.0f} s), lam0 = {lam0:.5f} per s; "
          f"against a constant rate the likelihood ratio is {lr:.1f}, p = {chi2.sf(lr, 1):.2g}")
    a, b = RECORD
    mu = lam0 * tau * (math.exp(-a / tau) - math.exp(-b / tau))
    mus = []
    for tj in inside:
        l0 = loglik(tj)[1]
        mus.append(l0 * tj * (math.exp(-a / tj) - math.exp(-b / tj)))
    print(f"  Section 67's record ({a:g} to {b:g} s) at the fitted rate: lam0 tau (exp(-{a:g}/tau) - "
          f"exp(-{b:g}/tau)) = {mu:.2f} slips expected, chance of none {math.exp(-mu):.3f}; over tau's interval "
          f"{min(mus):.2f} to {max(mus):.2f} slips, chance of none {math.exp(-max(mus)):.3f} to {math.exp(-min(mus)):.3f}")
    return {"from_s": start, "events": n, "seconds": round(expo, 1), "tau_s": round(tau, 1),
            "tau_lo_s": round(min(inside), 1), "tau_hi_s": round(max(inside), 1), "lam0_per_s": round(lam0, 6),
            "lr": round(lr, 2), "p_const": float(f"{chi2.sf(lr, 1):.3g}"), "record_expected": round(mu, 3),
            "record_expected_range": [round(min(mus), 3), round(max(mus), 3)]}


if __name__ == "__main__":
    main()
