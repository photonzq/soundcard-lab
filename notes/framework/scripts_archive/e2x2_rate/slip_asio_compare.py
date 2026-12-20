"""The slip test's openings through ASIO under Windows (e2x2_frame_drops.md, Section 12; framework_plan.md, Section
110.18) against the openings of 500 s under Linux without and with the playback-first flag (the note's Sections 7.1 and
8.11) and the openings of 100 s under Windows through WASAPI's shared mode (Section 6.1), read statically with
slip_playback_first.py's reading of each opening (load) and of each run (summary), which this script imports.

Per ASIO opening: its events (lasting steps of whole frames; steps on different inputs within 0.1 s whose sizes agree
modulo the tone's period are one event), runs of exact zeros, other events (dips and steps that are not slips), the
engine's counter increments and the frames lost in reading. Per run: the openings that slipped with Clopper and
Pearson's 95 % interval, the events and the time recorded. Then Fisher's exact test of the share that slipped, the ASIO
run against each Linux run, and against the Windows run over the first 100 s, the span those openings recorded; and the
conditional binomial test of the rate (the note's Eq. 17): with n events in the time T_b of the Linux run of 500 s
without the flag and k in the time T_a of the ASIO run, the chance of k or fewer if both had the same rate, the
binomial tail with n + k trials and probability T_a / (T_b + T_a).

    python slip_asio_compare.py ASIO=FILE BASE500=FILE FLAG=FILE WINDOWS=FILE[,FILE...] [--json OUT]"""
import json
import sys
from pathlib import Path

from scipy.stats import binom, fisher_exact

from slip_playback_first import load, summary

WINDOW_S = 100.0  # the span after the streams started that the Windows openings recorded (the note's Section 6.1)


def within(rows, t_end):
    """The openings with only their events up to t_end after the streams started."""
    return [dict(r, events=[e for e in r["events"] if e[0] <= t_end]) for r in rows]


def fisher(a, b):
    """Fisher's exact test of two runs' shares of openings that slipped: two-sided, and one-sided for the first run
    slipping less often."""
    table = [[a["slipped"], a["openings"] - a["slipped"]], [b["slipped"], b["openings"] - b["slipped"]]]
    _, p2 = fisher_exact(table, alternative="two-sided")
    _, p1 = fisher_exact(table, alternative="less")
    return {"table": table, "p_two_sided": float(p2), "p_one_sided_less": float(p1)}


def main():
    args = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a and not a.startswith("--"))
    out_json = sys.argv[sys.argv.index("--json") + 1] if "--json" in sys.argv else None
    runs = {name: load(args[name]) for name in ("ASIO", "BASE500", "FLAG")}
    runs["WINDOWS"] = [r for path in args["WINDOWS"].split(",") for r in load(path)]
    res = {"runs": {name: summary(name, rows) for name, rows in runs.items()}, "tests": {}}

    print("=== the openings through ASIO, one line each")
    for i, r in enumerate(runs["ASIO"], 1):
        ev = "; ".join(f"{f:+d} frames at {t:.3f} s" for t, f in r["events"]) or "none"
        print(f"{i:3d} {r['started']}  recorded {r['from_s']:.2f} to {r['from_s'] + r['seconds']:.2f} s  events: {ev}  "
              f"zero runs {r['zero_runs']}  other events {r['other_events']}  counter increments "
              f"{r['counter_increments']}  frames lost {r['frames_lost']}")
    print()
    for name, s in res["runs"].items():
        print(f"{name}: {s['slipped']} of {s['openings']} openings slipped = {100 * s['share']:.0f} % (95 % interval "
              f"{100 * s['ci95'][0]:.0f} to {100 * s['ci95'][1]:.0f} %); {s['events']} events in {s['recorded_s']:.0f} s "
              f"recorded; first event before 2 s in {s['before_2_s']}, before 10 s in {s['before_10_s']}")
    print()
    a = res["runs"]["ASIO"]
    for name in ("BASE500", "FLAG"):
        t = fisher(a, res["runs"][name])
        res["tests"][f"fisher_vs_{name}"] = t
        print(f"openings that slipped, ASIO {t['table'][0][0]} of {a['openings']} against {name} {t['table'][1][0]} of "
              f"{sum(t['table'][1])}: Fisher's exact test, two-sided p = {t['p_two_sided']:.3g}, one-sided (ASIO less) "
              f"p = {t['p_one_sided_less']:.3g}")
    a100 = summary("ASIO, first 100 s", within(runs["ASIO"], WINDOW_S))
    w = res["runs"]["WINDOWS"]
    t = fisher(a100, w)
    res["tests"]["fisher_first_100s_vs_WINDOWS"] = t
    print(f"within the first {WINDOW_S:g} s: ASIO {a100['slipped']} of {a100['openings']} against WINDOWS {w['slipped']} "
          f"of {w['openings']}: Fisher's exact test, two-sided p = {t['p_two_sided']:.3g}")
    b = res["runs"]["BASE500"]
    n, k = b["events"], a["events"]
    q = a["recorded_s"] / (b["recorded_s"] + a["recorded_s"])
    expected = n * a["recorded_s"] / b["recorded_s"]
    p = float(binom.cdf(k, n + k, q))
    res["tests"]["rate_vs_BASE500"] = {"n_base": n, "k_asio": k, "T_base_s": b["recorded_s"], "T_asio_s": a["recorded_s"],
                                       "expected_asio": expected, "p": p}
    print(f"rate, the note's Eq. (17): {k} events in {a['recorded_s']:.0f} s against {n} in {b['recorded_s']:.0f} s; at "
          f"BASE500's rate {expected:.2f} expected; chance of {k} or fewer = {p:.3g}")
    if out_json:
        Path(out_json).write_text(json.dumps(res, indent=1), encoding="utf-8")
        print("wrote", out_json)


if __name__ == "__main__":
    main()
