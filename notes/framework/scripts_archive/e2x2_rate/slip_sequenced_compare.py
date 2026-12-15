"""The sequenced start's run of 15 December (framework_plan.md, Sections 75.13 and 74.9): openings of 500 s on the E2x2
at 192 kHz under Linux with the kernel's playback-first flag cleared and the engine starting the capture first, the
output opened once the capture had delivered frames (commit 8fb416a7, reverted in 31a03d97), read statically against the
flag's run and the control of 14 December (Sections 75.11 and 75.12) and the runs of the night and the day before
(Sections 74.1 and 74.7).

Events are merged across inputs as in slip_lattice.py (steps within 0.1 s whose sizes agree modulo the tone's period
are one event), by slip_runs_compare.load, unchanged. The script prints each opening of the run with the start it
recorded (engine_start) and the order of the kernel's lines: whether the capture's PCM had started before the
playback's interface was set, and whether the playback's first transfers waited for the capture's packets ("No URB
submission due to implicit fb sync") or were submitted at once, as with the flag ("URBs submitted for EP 0x1"). It
then gives:

- the openings that slipped, with Fisher's exact test against the flag's run (two-sided and one-sided, the latter as
  Section 75.12 tests the control) and against the control (two-sided);
- the events from 20 s on against the flag's (the conditional binomial test of slip_control_compare.py) and against
  the decaying rate lam0 exp(-t / tau) of Eq. (274) as Table 166's last row fits it (Eq. 275 per opening, a Poisson
  test), in all, from 20 to 100 s and from 100 s on;
- the openings whose first event came before 2 s and before 10 s, against the evening's two runs pooled, the night's
  openings of 500 s and the day's openings of 1200 s (Fisher's exact test, two-sided);
- the events placed on the lattice of Eq. (270), t0 = 3.16 s and T = 11.5074 s, with the chance of so many within the
  fit's rms residual (0.75 s) and its largest residual (2.19 s) for times at random;
- the decaying rate fitted again by slip_runs_compare.decay, unchanged, to every opening without the flag (Table 166's
  last row) and with the sequenced start's openings added.

    python slip_sequenced_compare.py SEQUENCED=FILE FLAG=FILE CONTROL=FILE BASE500=FILE BASE1200=FILE [--json OUT]

BASE1200 is the complete run of 1200 s (20 openings), as in Table 166's last row and Table 163."""
import json
import math
import sys
from pathlib import Path

from scipy.stats import binom, binomtest, fisher_exact, poisson

sys.path.insert(0, str(Path(__file__).resolve().parent))
import slip_control_compare as scc  # noqa: E402  summary(), START, T0, T, RMS, LARGEST, unchanged
import slip_runs_compare as src  # noqa: E402  load(), count() and decay(), unchanged

# The decaying rate of Eq. (274) fitted from 20 s on to every opening without the flag: Table 166's last row,
# research_records/e2x2_link/slip_test/linux_control/analysis.json, fits["all without the flag: 500 s (64),
# 1200 s (20), control (8)"]: tau_s and lam0_per_s.
FIT = {"tau_s": 366.4, "lam0_per_s": 0.003773}

CAPTURE_STARTED = "2:1 Start Capture PCM"  # the capture's PCM trigger (sound/usb/pcm.c)
PLAYBACK_IFACE_SET = "Setting usb interface 1:1 for EP 0x1"  # the playback's alternate setting chosen
HELD = "No URB submission due to implicit fb sync"  # sound/usb/endpoint.c, line 1598 [U20]
PREFILLED = "URBs submitted for EP 0x1"  # sound/usb/endpoint.c, line 1644 [U20], with the flag


def kernel_order(lines):
    """Where the capture's start and the playback's interface come in the opening's kernel lines."""
    def first(text):
        return next((i for i, ln in enumerate(lines) if text in ln), None)

    i_cap, i_play = first(CAPTURE_STARTED), first(PLAYBACK_IFACE_SET)
    return {"capture_started_line": i_cap, "playback_interface_line": i_play,
            "capture_first": i_cap is not None and i_play is not None and i_cap < i_play,
            "playback_held": first(HELD) is not None, "playback_prefilled": first(PREFILLED) is not None}


def expected(rows, a, b, tau, lam0):
    """Eq. (275) summed over the openings: lam0 tau (exp(-a/tau) - exp(-min(b, end)/tau)) for each."""
    return sum(lam0 * tau * (math.exp(-a / tau) - math.exp(-min(b, r["to"]) / tau)) for r in rows if r["to"] > a)


def main():
    args = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a and not a.startswith("--"))
    out_json = sys.argv[sys.argv.index("--json") + 1] if "--json" in sys.argv else None
    runs = {k: src.load(args[k]) for k in ("SEQUENCED", "FLAG", "CONTROL", "BASE500", "BASE1200")}
    res = {"runs": {k: scc.summary(v) for k, v in runs.items()}, "fit": FIT}

    print("=== the sequenced start's openings (events merged across inputs)")
    raw = [json.loads(ln) for ln in Path(args["SEQUENCED"]).read_text(encoding="utf-8").splitlines() if ln.strip()]
    res["openings"] = []
    for i, (r, j) in enumerate(zip(runs["SEQUENCED"], raw), 1):
        sizes = [round(s["frames"] / 24, 3) for s in j.get("slips", [])]
        order = kernel_order(j.get("kernel", []))
        res["openings"].append({"opening": i, "started": r["started"], "engine_start": j.get("engine_start"),
                                "times": r["times"], "steps_packets": sizes, **order})
        print(f"{i:3d} {r['started']}  start {j.get('engine_start')}  recorded {r['from']:.2f} to {r['to']:.2f} s  "
              f"events at {', '.join(f'{t:.2f}' for t in r['times']) or 'none'} s; steps in packets {sizes}")
        print(f"      kernel: capture's PCM started (line {order['capture_started_line']}) before the playback's "
              f"interface was set (line {order['playback_interface_line']}): {order['capture_first']}; playback's "
              f"first transfers held for the capture: {order['playback_held']}; submitted at once: "
              f"{order['playback_prefilled']}")
    print()
    for k, s in res["runs"].items():
        print(f"{k}: {s['slipped']} of {s['openings']} openings slipped ({100 * s['ci95'][0]:.0f} to "
              f"{100 * s['ci95'][1]:.0f} %); {s['events']} events, {s['after_20']} from 20 s on in "
              f"{s['exposure_after_20']:.0f} opening-seconds; first event before 2 s in {s['before_2']}, before 10 s "
              f"in {s['before_10']}; openings from {s['first']} to {s['last']}")

    q, f, c = res["runs"]["SEQUENCED"], res["runs"]["FLAG"], res["runs"]["CONTROL"]
    tests = {}
    print()
    t = [[q["slipped"], q["openings"] - q["slipped"]], [f["slipped"], f["openings"] - f["slipped"]]]
    p2, p1 = float(fisher_exact(t)[1]), float(fisher_exact(t, alternative="greater")[1])
    tests["sequenced_vs_flag_openings"] = {"two_sided": p2, "one_sided": p1}
    print(f"openings that slipped, SEQUENCED {q['slipped']} of {q['openings']} against FLAG {f['slipped']} of "
          f"{f['openings']}: Fisher's exact test, two-sided p = {p2:.3g}, one-sided p = {p1:.3g}")
    t = [[q["slipped"], q["openings"] - q["slipped"]], [c["slipped"], c["openings"] - c["slipped"]]]
    tests["sequenced_vs_control_openings"] = float(fisher_exact(t)[1])
    print(f"openings that slipped, SEQUENCED {q['slipped']} of {q['openings']} against CONTROL {c['slipped']} of "
          f"{c['openings']}: Fisher's exact test, two-sided p = {tests['sequenced_vs_control_openings']:.3g}")
    n_tot = q["after_20"] + f["after_20"]
    share = q["exposure_after_20"] / (q["exposure_after_20"] + f["exposure_after_20"])
    p = float(binom.sf(q["after_20"] - 1, n_tot, share))
    tests["sequenced_vs_flag_events_after_20"] = {"events": n_tot, "share": share, "p_at_least": p}
    print(f"events from 20 s on, SEQUENCED {q['after_20']} in {q['exposure_after_20']:.0f} s against FLAG "
          f"{f['after_20']} in {f['exposure_after_20']:.0f} s: chance of {q['after_20']} or more of the {n_tot} in "
          f"SEQUENCED's share {share:.4f} = {p:.3g}")

    tau, lam0 = FIT["tau_s"], FIT["lam0_per_s"]
    per = [expected([r], scc.START, 1e9, tau, lam0) for r in runs["SEQUENCED"]]
    mu, k = sum(per), q["after_20"]
    tests["sequenced_vs_decay"] = {"expected_per_opening": per, "expected": mu, "observed": k,
                                   "p_at_most": float(poisson.cdf(k, mu)), "p_at_least": float(poisson.sf(k - 1, mu))}
    print(f"SEQUENCED from 20 s on at Table 166's last fit (tau = {tau} s, lam0 = {lam0} per s; Eq. 275 per opening: "
          f"lam0 tau (exp(-20/tau) - exp(-t_end/tau)) = {', '.join(f'{m:.4f}' for m in per)}): {mu:.3f} expected, "
          f"{k} seen; Poisson chance of {k} or fewer {poisson.cdf(k, mu):.3f}, of {k} or more {poisson.sf(k - 1, mu):.3f}")
    for a_, b_ in ((scc.START, 100.0), (100.0, 1e9)):
        mu_s = expected(runs["SEQUENCED"], a_, b_, tau, lam0)
        k_s = src.count(runs["SEQUENCED"], a_, b_)
        tests[f"sequenced_vs_decay_{a_:g}_{b_:g}"] = {"expected": mu_s, "observed": k_s,
                                                       "p_at_least": float(poisson.sf(k_s - 1, mu_s)),
                                                       "p_at_most": float(poisson.cdf(k_s, mu_s))}
        print(f"  SEQUENCED from {a_:g} to {'the end' if b_ > 1e8 else f'{b_:g} s'}: {mu_s:.2f} expected, {k_s} seen; "
              f"Poisson chance of {k_s} or more {poisson.sf(k_s - 1, mu_s):.3f}, of {k_s} or fewer "
              f"{poisson.cdf(k_s, mu_s):.3f}")

    print("\nThe openings whose first event came early (Fisher's exact test, two-sided)")
    evening = {"openings": f["openings"] + c["openings"], "before_2": f["before_2"] + c["before_2"],
               "before_10": f["before_10"] + c["before_10"]}
    others = (("evening", "the evening's flag and control runs pooled", evening),
              ("base500", "BASE500, the night's", res["runs"]["BASE500"]),
              ("base1200", "BASE1200, the day's", res["runs"]["BASE1200"]))
    for key, lab in (("before_2", "2 s"), ("before_10", "10 s")):
        for short, name, o in others:
            t = [[q[key], q["openings"] - q[key]], [o[key], o["openings"] - o[key]]]
            p = float(fisher_exact(t)[1])
            tests[f"early_{key}_vs_{short}"] = {"sequenced": [q[key], q["openings"]],
                                                "other": [o[key], o["openings"]], "p": p}
            print(f"  first event before {lab}: SEQUENCED {q[key]} of {q['openings']} against {name} {o[key]} of "
                  f"{o['openings']}: p = {p:.3g}")

    print(f"\nThe events on the lattice of Eq. (270), t0 = {scc.T0} s, T = {scc.T} s")
    resid = []
    for r in runs["SEQUENCED"]:
        for x in r["times"]:
            kk = round((x - scc.T0) / scc.T)
            resid.append((x, kk, x - (scc.T0 + kk * scc.T)))
            print(f"  {x:7.2f} s: k = {kk}, residual {x - (scc.T0 + kk * scc.T):+.3f} s")
    res["lattice_residuals"] = [{"t_s": x, "k": kk, "residual_s": d} for x, kk, d in resid]
    later = [d for x, kk, d in resid if x >= 10.0]
    for lim in (scc.RMS, scc.LARGEST):
        m = sum(1 for d in later if abs(d) <= lim)
        qq = 2 * lim / scc.T
        p = float(binomtest(m, len(later), qq, alternative="greater").pvalue) if later else float("nan")
        tests[f"lattice_within_{lim}"] = {"within": m, "of": len(later), "chance_each": qq, "p": p}
        print(f"  events after 10 s within {lim} s of a lattice point: {m} of {len(later)}; a time at random lies so "
              f"near with the chance {qq:.4f}; {m} or more of {len(later)} at random: p = {p:.3g}")

    print("\nThe decaying rate lam0 exp(-t/tau) from 20 s on, fitted by slip_runs_compare.decay")
    fits = {}
    base = runs["BASE500"] + runs["BASE1200"] + runs["CONTROL"]
    for name, rows in (("all without the flag: 500 s (64), 1200 s (20), control (8)", base),
                       ("the same and the sequenced start (8)", base + runs["SEQUENCED"])):
        print(f"-- {name}")
        fits[name] = src.decay(rows, scc.START)
    res["tests"] = tests
    res["fits"] = fits
    if out_json:
        Path(out_json).write_text(json.dumps(res, indent=1, default=float), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
