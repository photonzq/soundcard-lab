"""The control run of 14 December (framework_plan.md, Sections 75.12 and 74.8): 8 openings of 500 s on the E2x2 at
192 kHz under Linux with the playback-first flag cleared and the device detected afresh, read statically against the
flag's run of the same evening and the runs without the flag of the night and the day (Sections 74.1 and 74.7).

Events are merged across inputs as in slip_lattice.py (steps within 0.1 s whose sizes agree modulo the tone's period
are one event). The script prints each control opening; the openings that slipped and the events of each run, with
Fisher's exact test of the flag against the control and of the control against the run of 500 s; the openings whose
first event came before 2 s and before 10 s; the events from 20 s on, against the control's own with the conditional
binomial test and against what Section 74.7's decaying rate predicts (Eq. 275 per opening, a Poisson test); the
control's events placed on the lattice of Eq. (270), t0 = 3.16 s and T = 11.5074 s, with the chance of so many within
the fit's rms residual (0.75 s) and its largest residual (2.19 s) for times at random; and the decaying rate
lam0 exp(-t / tau) of Eq. (274) fitted again by slip_runs_compare.decay, unchanged, to the openings without the flag
with the control added.

    python slip_control_compare.py CONTROL=FILE FLAG=FILE BASE500=FILE BASE1200=FILE [--json OUT]

BASE1200 is the complete run of 1200 s (20 openings); Section 74.7's fit used its first 19."""
import json
import math
import sys
from pathlib import Path

from scipy.stats import beta, binom, binomtest, fisher_exact, poisson

sys.path.insert(0, str(Path(__file__).resolve().parent))
import slip_runs_compare as src  # noqa: E402  load() and decay(), unchanged

START = 20.0  # the decay fit's start after the streams started, s (Section 74.7)
T0, T = 3.16, 11.5074  # the lattice of Eq. (270) (Section 74.2): origin and period, s
RMS, LARGEST = 0.75, 2.19  # the lattice fit's rms and largest residual, s (Section 74.2)
FIT = {"tau_s": 415.0, "lam0_per_s": 0.003397}  # Section 74.7's fit (decay_fit.json)


def cp(k, n):
    lo = 0.0 if k == 0 else float(beta.ppf(0.025, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(0.975, k + 1, n - k))
    return lo, hi


def summary(rows):
    n = len(rows)
    k = sum(1 for r in rows if r["times"])
    first = [r["times"][0] for r in rows if r["times"]]
    return {"openings": n, "slipped": k, "ci95": cp(k, n), "events": sum(len(r["times"]) for r in rows),
            "after_20": src.count(rows, START, 1e9), "exposure_after_20": src.exposure(rows, START, 1e9),
            "before_2": sum(1 for f in first if f < 2.0), "before_10": sum(1 for f in first if f < 10.0),
            "first": rows[0]["started"], "last": rows[-1]["started"]}


def main():
    args = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a and not a.startswith("--"))
    out_json = sys.argv[sys.argv.index("--json") + 1] if "--json" in sys.argv else None
    runs = {k: src.load(args[k]) for k in ("CONTROL", "FLAG", "BASE500", "BASE1200")}
    res = {"runs": {k: summary(v) for k, v in runs.items()}}

    print("=== the control's openings (events merged across inputs)")
    raw = [json.loads(ln) for ln in Path(args["CONTROL"]).read_text(encoding="utf-8").splitlines() if ln.strip()]
    for i, (r, j) in enumerate(zip(runs["CONTROL"], raw), 1):
        sizes = [round(s["frames"] / 24, 3) for s in j.get("slips", [])]
        print(f"{i:3d} {r['started']}  recorded {r['from']:.2f} to {r['to']:.2f} s  events at "
              f"{', '.join(f'{t:.2f}' for t in r['times']) or 'none'} s; steps in packets {sizes}")
    print()
    for k, s in res["runs"].items():
        print(f"{k}: {s['slipped']} of {s['openings']} openings slipped ({100 * s['ci95'][0]:.0f} to "
              f"{100 * s['ci95'][1]:.0f} %); {s['events']} events, {s['after_20']} from 20 s on in "
              f"{s['exposure_after_20']:.0f} opening-seconds; first event before 2 s in {s['before_2']}, before 10 s "
              f"in {s['before_10']}; openings from {s['first']} to {s['last']}")
    c, f, b = res["runs"]["CONTROL"], res["runs"]["FLAG"], res["runs"]["BASE500"]
    tests = {}
    print()
    t = [[f["slipped"], f["openings"] - f["slipped"]], [c["slipped"], c["openings"] - c["slipped"]]]
    tests["flag_vs_control_openings"] = float(fisher_exact(t, alternative="less")[1])
    print(f"openings that slipped, FLAG {f['slipped']} of {f['openings']} against CONTROL {c['slipped']} of "
          f"{c['openings']}: Fisher's exact test, one-sided, p = {tests['flag_vs_control_openings']:.2g}")
    n_tot = f["after_20"] + c["after_20"]
    share = f["exposure_after_20"] / (f["exposure_after_20"] + c["exposure_after_20"])
    tests["flag_vs_control_events_after_20"] = float(binom.cdf(f["after_20"], n_tot, share))
    print(f"events from 20 s on, FLAG {f['after_20']} in {f['exposure_after_20']:.0f} s against CONTROL "
          f"{c['after_20']} in {c['exposure_after_20']:.0f} s: chance of {f['after_20']} or fewer of the {n_tot} in "
          f"FLAG's share {share:.3f} = {tests['flag_vs_control_events_after_20']:.2g}")
    t = [[c["slipped"], c["openings"] - c["slipped"]], [b["slipped"], b["openings"] - b["slipped"]]]
    tests["control_vs_base500_openings"] = float(fisher_exact(t)[1])
    print(f"openings that slipped, CONTROL against BASE500 {b['slipped']} of {b['openings']}: Fisher's exact test, "
          f"two-sided, p = {tests['control_vs_base500_openings']:.2g}")
    for key, lab in (("before_2", "2 s"), ("before_10", "10 s")):
        for name in ("CONTROL", "FLAG"):
            s = res["runs"][name]
            t = [[s[key], s["openings"] - s[key]], [b[key], b["openings"] - b[key]]]
            p = float(fisher_exact(t, alternative="less")[1])
            tests[f"{name.lower()}_vs_base500_{key}"] = p
            print(f"first event before {lab}: {name} {s[key]} of {s['openings']} against BASE500 {b[key]} of "
                  f"{b['openings']}: Fisher's exact test, one-sided, p = {p:.3f}")
    tau, lam0 = FIT["tau_s"], FIT["lam0_per_s"]
    mu = sum(lam0 * tau * (math.exp(-START / tau) - math.exp(-r["to"] / tau)) for r in runs["CONTROL"])
    k = c["after_20"]
    p_lo, p_hi = float(poisson.cdf(k, mu)), float(poisson.sf(k - 1, mu))
    tests["control_vs_decay"] = {"expected": mu, "observed": k, "p_at_most": p_lo, "p_at_least": p_hi}
    print(f"CONTROL from 20 s on at Section 74.7's rate (Eq. 275 per opening): {mu:.2f} expected, {k} seen; "
          f"Poisson chance of {k} or fewer {p_lo:.2f}, of {k} or more {p_hi:.2f}")
    for a_, b_ in ((START, 100.0), (100.0, 1e9)):
        mu_s = sum(lam0 * tau * (math.exp(-a_ / tau) - math.exp(-min(b_, r["to"]) / tau)) for r in runs["CONTROL"])
        k_s = src.count(runs["CONTROL"], a_, b_)
        tests[f"control_vs_decay_{a_:g}_{b_:g}"] = {"expected": mu_s, "observed": k_s,
                                                     "p_at_least": float(poisson.sf(k_s - 1, mu_s)),
                                                     "p_at_most": float(poisson.cdf(k_s, mu_s))}
        print(f"  CONTROL from {a_:g} to {'the end' if b_ > 1e8 else f'{b_:g} s'}: {mu_s:.2f} expected, {k_s} seen; "
              f"Poisson chance of {k_s} or more {poisson.sf(k_s - 1, mu_s):.3f}, of {k_s} or fewer "
              f"{poisson.cdf(k_s, mu_s):.3f}")

    print("\nThe control's events on the lattice of Eq. (270), t0 = 3.16 s, T = 11.5074 s")
    resid = []
    for r in runs["CONTROL"]:
        for x in r["times"]:
            kk = round((x - T0) / T)
            resid.append((x, kk, x - (T0 + kk * T)))
            print(f"  {x:7.2f} s: k = {kk}, residual {x - (T0 + kk * T):+.2f} s")
    later = [d for x, kk, d in resid if x >= 10.0]
    for lim in (RMS, LARGEST):
        m = sum(1 for d in later if abs(d) <= lim)
        q = 2 * lim / T
        p = float(binomtest(m, len(later), q, alternative="greater").pvalue) if later else float("nan")
        tests[f"lattice_within_{lim}"] = {"within": m, "of": len(later), "chance_each": q, "p": p}
        print(f"  events after 10 s within {lim} s of a lattice point: {m} of {len(later)}; a time at random lies so "
              f"near with the chance {q:.3f}; {m} or more of {len(later)} at random: p = {p:.2g}")

    print("\nThe decaying rate lam0 exp(-t/tau) from 20 s on, fitted by slip_runs_compare.decay")
    fits = {}
    for name, rows in (("74.7: 500 s (64) and the first 19 of 1200 s", runs["BASE500"] + runs["BASE1200"][:19]),
                       ("with the control (8) added", runs["BASE500"] + runs["BASE1200"][:19] + runs["CONTROL"]),
                       ("all without the flag: 500 s (64), 1200 s (20), control (8)",
                        runs["BASE500"] + runs["BASE1200"] + runs["CONTROL"])):
        print(f"-- {name}")
        fits[name] = src.decay(rows, START)
    res["tests"] = tests
    res["fits"] = fits
    if out_json:
        Path(out_json).write_text(json.dumps(res, indent=1, default=float), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
