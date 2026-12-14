"""The slip test's openings of the E2x2 under Windows (shared mode, the cabled analog loop only, plan Section 70.5)
against the pooled openings under Linux (exclusive mode, Section 70.4), read statically for plan Section 72: for each
Windows setting of the vendor's control panel and pooled, the openings that stepped with
their Clopper-Pearson intervals, every step with its size, time, inputs and depth of dip; Fisher's exact tests of
Windows against Linux (any step, a step of at least one USB packet, a step by 2 s); and the steps Windows would have
shown at Linux's rate in each span after the streams started, with the Poisson chance of seeing no more than it did,
and the conditional binomial test of the two systems' steps before and after 20 s.
Steps are found again from each opening's events with the rule of loopback_slip_test.py (a lasting step of a whole,
non-zero number of frames, merged across inputs within 0.1 s), each input counted once. Lines of a results file that
record a failed start are left out: they came from faults of earlier builds of the test and the engine.

    python slip_windows_compare.py --linux FILE [FILE ...] --windows NAME=FILE [NAME=FILE ...] [--json OUT]"""
import json
import math
import sys
from pathlib import Path

from scipy.stats import beta, binomtest, chi2, fisher_exact, poisson

WHOLE = 0.05          # frames: a step within this of a whole number is a slip (loopback_slip_test.py, WHOLE)
MERGE_S = 0.1         # s: events on several inputs within this are one slip (loopback_slip_test.py, slips_of)
PACKET_FRAMES = 24    # frames in a USB packet of 125 us at 192 kHz (plan Section 69.5)
EARLY_S = 2.0         # s: the span where Linux's slips are densest (plan Table 138)
LATE_S = 20.0         # s: from here on Linux's rate is flat (plan Section 70.4)


def cp(k, n):
    lo = 0.0 if k == 0 else float(beta.ppf(0.025, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(0.975, k + 1, n - k))
    return lo, hi


def rows(path):
    return [json.loads(ln) for ln in Path(path).read_text(encoding="utf-8").splitlines() if ln.strip()]


def steps(rec):
    found = []
    for name, c in rec["channels"].items():
        if name.startswith("input"):
            for ev in c["events"]:
                s = ev["step_frames"]
                if abs(s - round(s)) <= WHOLE and round(s) != 0:
                    found.append((ev["t_s"], int(round(s)), name, ev["min_amp_rel"]))
    found.sort()
    merged = []
    for t, s, name, amp in found:
        if merged and abs(t - merged[-1]["t_s"]) <= MERGE_S and merged[-1]["frames"] == s:
            m = merged[-1]
            if name not in m["inputs"]:
                m["inputs"].append(name)
            m["min_amp_rel"] = min(m["min_amp_rel"], amp)
        else:
            merged.append({"t_s": t, "frames": s, "inputs": [name], "min_amp_rel": amp})
    for m in merged:
        z = [zr["frames"] for c in rec["channels"].values() for zr in (c.get("zero_runs") or [])
             if abs(zr["t_s"] - m["t_s"]) <= 0.01]
        m["zero_frames"] = max(z) if z else 0
    return merged


def exposure(recs, lo, hi):
    return sum(max(0.0, min(r["recorded_from_s"] + r["recorded_s"], hi) - max(r["recorded_from_s"], lo)) for r in recs)


def describe(name, recs):
    n = len(recs)
    st = [(r, steps(r)) for r in recs]
    k = sum(1 for _, s in st if s)
    lo, hi = cp(k, n) if n else (0.0, 0.0)
    all_steps = [x for _, s in st for x in s]
    print(f"{name}: {n} openings recorded "
          f"(from {min(r['recorded_from_s'] for r in recs):.2f} to {max(r['recorded_from_s'] for r in recs):.2f} s, "
          f"{recs[0]['recorded_s']:g} s each); {k} stepped = {100 * k / n:.0f} % (95 % interval {100 * lo:.0f} to "
          f"{100 * hi:.0f} %); steps {len(all_steps)}")
    for r, s in st:
        for x in s:
            print(f"    {r['started']}: {x['frames']:+d} frames ({x['frames'] / PACKET_FRAMES:+.3f} packets) at "
                  f"{x['t_s']:.2f} s on {', '.join(x['inputs'])}; deepest dip {x['min_amp_rel']:.2f} of the median; "
                  f"zero run {x['zero_frames']}")
    return {"openings": n, "stepped": k, "ci95": [lo, hi], "steps": all_steps}


def main():
    argv = sys.argv[1:]
    out_json = argv[argv.index("--json") + 1] if "--json" in argv else None
    i_l, i_w = argv.index("--linux"), argv.index("--windows")
    linux_files = [a for a in argv[i_l + 1:i_w] if not a.startswith("--")]
    win_specs = [a for a in argv[i_w + 1:] if "=" in a and not a.startswith("--")]
    report = {"windows": {}}

    linux = [r for f in linux_files for r in rows(f) if "failed" not in r]
    report["linux"] = describe("Linux, exclusive, both power settings", linux)
    win_all = []
    for spec in win_specs:
        name, path = spec.split("=", 1)
        rs = rows(path)
        ok = [r for r in rs if "failed" not in r]
        report["windows"][name] = describe(f"Windows, shared, {name}", ok)
        win_all += ok
    report["windows_pooled"] = describe("Windows pooled", win_all)

    print("\nWindows against Linux, Fisher's exact test of the share of openings:")
    tests = {}
    for label, pick in (("with any step", lambda s: bool(s)),
                        ("with a step of at least one packet", lambda s: any(abs(x["frames"]) >= PACKET_FRAMES for x in s)),
                        (f"with a step by {EARLY_S:g} s", lambda s: any(x["t_s"] <= EARLY_S for x in s))):
        kw = sum(1 for r in win_all if pick(steps(r)))
        kl = sum(1 for r in linux if pick(steps(r)))
        p = fisher_exact([[kw, len(win_all) - kw], [kl, len(linux) - kl]])[1]
        print(f"  {label}: Windows {kw} of {len(win_all)}, Linux {kl} of {len(linux)}; p = {p:.2g}")
        tests[label] = {"windows": [kw, len(win_all)], "linux": [kl, len(linux)], "p": p}
    report["fisher"] = tests

    end = max(r["recorded_from_s"] + r["recorded_s"] for r in linux + win_all)
    edges = [0.5, 2, 5, 10, 20, 30, 50, end]
    lin_t = [x["t_s"] for r in linux for x in steps(r)]
    win_steps = [x for r in win_all for x in steps(r)]
    print("\nLinux's rate in each span and the steps it predicts for the Windows openings' recording:")
    exp_early = exp_late = 0.0
    spans = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        el, ew = exposure(linux, lo, hi), exposure(win_all, lo, hi)
        nl = sum(1 for t in lin_t if lo <= t < hi)
        nw = sum(1 for x in win_steps if lo <= x["t_s"] < hi)
        rate = nl / el if el else 0.0
        print(f"  {lo:>5g} to {hi:>6.2f} s: Linux {nl} in {el:7.1f} s = {rate:.4f} per s; Windows {ew:6.1f} s, "
              f"expected {rate * ew:5.2f}, seen {nw}")
        spans.append({"from_s": lo, "to_s": hi, "linux_slips": nl, "linux_s": el, "windows_s": ew,
                      "expected": rate * ew, "windows_steps": nw})
        if hi <= LATE_S:
            exp_early += rate * ew
        else:
            exp_late += rate * ew
    seen_early = sum(1 for x in win_steps if x["t_s"] < LATE_S)
    seen_late = sum(1 for x in win_steps if x["t_s"] >= LATE_S)
    seen_late_pk = sum(1 for x in win_steps if x["t_s"] >= LATE_S and abs(x["frames"]) >= PACKET_FRAMES)
    print(f"  before {LATE_S:g} s: expected {exp_early:.2f}, seen {seen_early}; chance of no more than that "
          f"{poisson.cdf(seen_early, exp_early):.2g}")
    print(f"  from {LATE_S:g} s on: expected {exp_late:.2f}, seen {seen_late} (of them {seen_late_pk} of at least one "
          f"packet); chance of no more than {seen_late}: {poisson.cdf(seen_late, exp_late):.2g}, of no more than "
          f"{seen_late_pk}: {poisson.cdf(seen_late_pk, exp_late):.2g}")
    # the same spans compared without taking Linux's rate as exact: of the steps of both systems in a span, the share
    # that falls in the Windows openings against their share of the recorded seconds (conditional binomial test)
    cond = {}
    for label, lo, hi in (("before", edges[0], LATE_S), ("from", LATE_S, end)):
        el, ew = exposure(linux, lo, hi), exposure(win_all, lo, hi)
        nl = sum(1 for t in lin_t if lo <= t < hi)
        nw = sum(1 for x in win_steps if lo <= x["t_s"] < hi)
        pb = binomtest(nw, nw + nl, ew / (ew + el)).pvalue if nw + nl else 1.0
        print(f"  {label} {LATE_S:g} s, Windows {nw} and Linux {nl} steps, Windows' share of the seconds "
              f"{ew / (ew + el):.3f}: conditional binomial p = {pb:.2g}")
        cond[label] = {"windows": nw, "linux": nl, "share_s": ew / (ew + el), "p": pb}
    ew_late = exposure(win_all, LATE_S, end)
    lo_r = chi2.ppf(0.025, 2 * seen_late) / 2 / ew_late if seen_late else 0.0
    hi_r = chi2.ppf(0.975, 2 * seen_late + 2) / 2 / ew_late
    print(f"  Windows from {LATE_S:g} s on: {seen_late} steps in {ew_late:.1f} s = {seen_late / ew_late:.4f} per s "
          f"(95 % interval {lo_r:.4f} to {hi_r:.4f})")
    amps = sorted(round(x["min_amp_rel"], 2) for r in linux for x in steps(r))
    print(f"\nLinux's slips, deepest dip of each (fraction of the median amplitude): {amps}")
    report["spans"] = spans
    report["conditional_binomial"] = cond
    report["expected"] = {"early": [exp_early, seen_early], "late": [exp_late, seen_late, seen_late_pk],
                          "windows_late_rate_ci95": [lo_r, hi_r], "windows_late_s": ew_late}
    if out_json:
        Path(out_json).write_text(json.dumps(report, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
