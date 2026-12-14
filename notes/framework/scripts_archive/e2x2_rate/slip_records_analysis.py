"""The slip test's results under two conditions, read statically (framework_plan.md, Section 70.4): every opening with its
slips, zero runs, other events, counters and kernel messages; for each condition and for both pooled, the share of
openings that slipped with its 95 % Clopper-Pearson interval, the slips' times after the streams started and their
sizes; Fisher's exact test between the conditions; and, for the pooled openings, the share that had slipped by each
time with the slips per second in time bins, the rate from 20 s on with what it predicts for the 7735 s record of
Section 67.1, and the share with a slip in the window that the earlier openings of Sections 69.3 and 69.5 all
recorded. The condition of a file is given on the command line as NAME=FILE.

    python slip_records_analysis.py NAME=FILE [NAME=FILE ...] [--json OUT]"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy.stats import beta, chi2, fisher_exact


def cp(k, n):
    lo = 0.0 if k == 0 else float(beta.ppf(0.025, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(0.975, k + 1, n - k))
    return lo, hi


def load(spec):
    name, path = spec.split("=", 1)
    rows = [json.loads(ln) for ln in Path(path).read_text(encoding="utf-8").splitlines() if ln.strip()]
    for r in rows:
        r["condition"] = name
    return name, rows


def main():
    specs = [a for a in sys.argv[1:] if "=" in a and not a.startswith("--")]
    out_json = sys.argv[sys.argv.index("--json") + 1] if "--json" in sys.argv else None
    data = dict(load(s) for s in specs)
    report = {"conditions": {}}
    for name, rows in data.items():
        print(f"=== {name}: {len(rows)} openings")
        for r in rows:
            if "failed" in r:
                print(f"  {r.get('opening')} {r['started']}: FAILED {r['failed']}")
                continue
            ev = {ch: [e for e in c["events"]] for ch, c in r["channels"].items()}
            other = [(ch, e) for ch, es in ev.items() for e in es
                     if not any(abs(e["t_s"] - s["t_s"]) <= 0.1 for s in r["slips"])]
            zr = [(ch, z) for ch, c in r["channels"].items() for z in c.get("zero_runs", [])]
            cnt = sum(v for c in r.get("counters", {}).values() for v in c.values())
            kern = r.get("kernel") or []
            print(f"  {r.get('opening'):>2} {r['started']} label '{r['label']}' {r['seconds']:g} s from "
                  f"{r['recorded_from_s']:.2f} s: slips " + (", ".join(
                      f"{s['frames']} frames ({s['packets']:g} pk) at {s['t_s']:.2f} s on {len(s['inputs'])} inputs, "
                      f"zeros {s['zero_frames']}" for s in r["slips"]) or "none")
                  + f"; zero runs {len(zr)}; other events {len(other)}; counter increments {cnt}; kernel lines "
                  f"{len(kern)}")
            for ch, e in other[:4]:
                print(f"       other event on {ch}: {e}")
            for k in kern[:4]:
                print(f"       kernel: {k[:150]}")
    print()
    pooled = [r for rows in data.values() for r in rows if "failed" not in r]
    groups = dict(data)
    groups["pooled"] = pooled
    for name, rows in groups.items():
        ok = [r for r in rows if "failed" not in r]
        n = len(ok)
        k = sum(1 for r in ok if r["slips"])
        slips = [s for r in ok for s in r["slips"]]
        lo, hi = cp(k, n) if n else (0, 0)
        times = sorted(s["t_s"] for s in slips)
        sizes = {}
        for s in slips:
            sizes[s["packets"]] = sizes.get(s["packets"], 0) + 1
        rec_s = sorted({r["seconds"] for r in ok})
        print(f"{name}: {k} of {n} openings slipped = {100 * k / n:.0f} % (95 % interval {100 * lo:.0f} to "
              f"{100 * hi:.0f} %); slips {len(slips)}; per opening {len(slips) / n:.2f}; recording lengths {rec_s} s")
        rec_total = sum(r["recorded_s"] for r in ok)
        print(f"  slips per second recorded: {len(slips)} in {rec_total:g} s = {len(slips) / rec_total:.4f}")
        print(f"  slip times after the streams started: {[round(t, 2) for t in times]}")
        print(f"  sizes (packets: count): {dict(sorted(sizes.items()))}; with a zero run "
              f"{sum(1 for s in slips if s['zero_frames'])} of {len(slips)}; on all recorded inputs "
              f"{sum(1 for s in slips if len(s['inputs']) == 3)} of {len(slips)}")
        report["conditions"][name] = {"openings": n, "slipped": k, "ci95": [lo, hi], "slips": len(slips),
                                      "times": times, "sizes": {str(p): c for p, c in sizes.items()}}
    names = list(data)
    if len(names) == 2:
        a, b = (report["conditions"][x] for x in names)
        p = fisher_exact([[a["slipped"], a["openings"] - a["slipped"]], [b["slipped"], b["openings"] - b["slipped"]]])[1]
        # the slip counts per opening as Poisson rates, compared by the conditional binomial test
        from scipy.stats import binomtest
        na, nb = a["openings"], b["openings"]
        pr = binomtest(a["slips"], a["slips"] + b["slips"], na / (na + nb)).pvalue if a["slips"] + b["slips"] else 1.0
        print(f"\nFisher's exact test of the share that slipped, {names[0]} against {names[1]}: p = {p:.3f}")
        print(f"slips per opening compared as Poisson counts (conditional binomial test): p = {pr:.3f}")
        report["fisher_p"], report["poisson_p"] = p, pr
    # pooled: share of openings slipped by time t, and the slips per second in bins
    first = sorted(min(s["t_s"] for s in r["slips"]) for r in pooled if r["slips"])
    n = len(pooled)
    print("\npooled: share of openings that had slipped by time t (first slip of each opening):")
    for t in (1, 2, 5, 10, 20, 30, 50, 100):
        kk = sum(1 for x in first if x <= t)
        print(f"  by {t:>3} s: {kk} of {n} = {100 * kk / n:.0f} %")
    starts = [r["recorded_from_s"] for r in pooled]
    ends = [r["recorded_from_s"] + r["recorded_s"] for r in pooled]
    allt = [s["t_s"] for r in pooled for s in r["slips"]]
    print("pooled: slips per opening-second in time bins (exposure = recorded opening-seconds in the bin):")
    edges = [0.5, 2, 5, 10, 20, 30, 50, max(ends)]
    rates = []
    for lo_, hi_ in zip(edges[:-1], edges[1:]):
        expo = sum(max(0.0, min(e, hi_) - max(s, lo_)) for s, e in zip(starts, ends))
        cnt = sum(1 for t in allt if lo_ <= t < hi_)
        if expo > 0:
            rates.append((lo_, hi_, cnt, expo))
            print(f"  {lo_:>5g} to {hi_:>6.2f} s: {cnt} slips in {expo:7.1f} opening-seconds = {cnt / expo:.4f} per s")
    # the late rate, from 20 s to the end of each recording, with Garwood's 95 % interval for a Poisson count, and
    # what it predicts for a record of T_LONG seconds without a reopening (the lock-in record of Section 67.1)
    T_LONG = 7735.0
    late0 = 20.0
    expo = sum(max(0.0, e - max(s, late0)) for s, e in zip(starts, ends))
    cnt = sum(1 for t in allt if t >= late0)
    lo_r = chi2.ppf(0.025, 2 * cnt) / 2 / expo if cnt else 0.0
    hi_r = chi2.ppf(0.975, 2 * cnt + 2) / 2 / expo
    print(f"pooled: from {late0:g} s on {cnt} slips in {expo:.1f} opening-seconds = {cnt / expo:.5f} per s "
          f"(95 % interval {lo_r:.5f} to {hi_r:.5f}); over {T_LONG:g} s that predicts {cnt / expo * T_LONG:.1f} "
          f"slips ({lo_r * T_LONG:.1f} to {hi_r * T_LONG:.1f}); chance of none at the interval's lower end "
          f"{math.exp(-lo_r * T_LONG):.2e}")
    # the share with a slip in the window the earlier openings of Sections 69.3 and 69.5 all recorded
    w0, w1 = 1.9, 31.9
    kw = sum(1 for r in pooled if any(w0 <= s["t_s"] <= w1 for s in r["slips"]))
    pw = fisher_exact([[kw, n - kw], [4, 5]])[1]
    print(f"pooled: a slip between {w0:g} and {w1:g} s in {kw} of {n} openings = {100 * kw / n:.0f} %; the earlier "
          f"openings 4 of 9 = 44 %; Fisher p = {pw:.2f}")
    report["pooled_first_slip_times"] = first
    report["pooled_rate_bins"] = rates
    report["late"] = {"from_s": late0, "slips": cnt, "exposure_s": expo, "ci95_per_s": [lo_r, hi_r]}
    report["window"] = {"from_s": w0, "to_s": w1, "slipped": kw, "openings": n, "fisher_p_vs_4_of_9": pw}
    if out_json:
        Path(out_json).write_text(json.dumps(report, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
