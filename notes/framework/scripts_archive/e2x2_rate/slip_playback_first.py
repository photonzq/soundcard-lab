"""The slip test's openings with Linux's playback-first flag on the E2x2 (framework_plan.md, Section 75.11) against the
openings of 500 s and of 1200 s without it (Sections 74.1 and 74.7), read statically.

Per opening: the events (steps on different inputs within 0.1 s whose sizes agree modulo the tone's period are one
event, as in slip_lattice.py), zero runs, other events, counters, frames lost in reading, and the kernel's debug lines
on how the two endpoints started. Per run: the openings that slipped with Clopper and Pearson's 95 % interval, and
Fisher's exact test of the flag's run against each run without it and against both together; the openings whose first
event came before 2 s and before 10 s, against the run of 500 s; and the conditional binomial test of Eq. (285): with
n events in the recorded time T_b of the run of 500 s and k in the time T_p of the flag's run, the chance of k or fewer
in T_p if both had the same rate, the binomial tail with n + k trials and probability T_p / (T_b + T_p).

    python slip_playback_first.py FLAG=FILE BASE500=FILE BASE1200=FILE [--json OUT]"""
import json
import sys
from pathlib import Path

from scipy.stats import beta, binom, fisher_exact

MERGE_S = 0.1  # steps on different inputs within this many seconds are one event (Section 70.1)
EARLY_S = (2.0, 10.0)  # first-event times compared with the run of 500 s (Table 156 of the plan)


def cp(k, n):
    """Clopper and Pearson's 95 % interval of a share k / n."""
    lo = 0.0 if k == 0 else float(beta.ppf(0.025, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(0.975, k + 1, n - k))
    return lo, hi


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
        kernel = r.get("kernel") or []  # None under Windows, where the test reads no kernel messages
        start = {
            "playback_urbs": [ln_ for ln_ in kernel if "URBs submitted for EP 0x1" in ln_],
            "held_back": any("No URB submission due to implicit fb sync" in ln_ for ln_ in kernel),
            "playback_started_first": None,
        }
        names = [ln_.split(": ", 1)[-1] for ln_ in kernel]
        if "Starting data EP 0x1 (running 0)" in names and "Starting data EP 0x81 (running 0)" in names:
            start["playback_started_first"] = (names.index("Starting data EP 0x1 (running 0)")
                                               < names.index("Starting data EP 0x81 (running 0)"))
        other = sum(len(c.get("events", [])) for c in r["channels"].values())
        zero = sum(len(c.get("zero_runs", [])) for c in r["channels"].values())
        counters = sum(v for side in r["counters"].values() for v in side.values())
        rows.append({"started": r["started"], "from_s": r["recorded_from_s"], "seconds": r["recorded_s"],
                     "events": ev, "other_events": other, "zero_runs": zero, "counter_increments": counters,
                     "frames_lost": sum(r["frames_lost_reading"].values()), "kernel_lines": len(kernel),
                     "start": start})
    return rows


def summary(name, rows):
    n = len(rows)
    k = sum(1 for r in rows if r["events"])
    lo, hi = cp(k, n)
    events = sum(len(r["events"]) for r in rows)
    seconds = sum(r["seconds"] for r in rows)
    first = [r["events"][0][0] for r in rows if r["events"]]
    early = {f"before_{t:g}_s": sum(1 for f in first if f < t) for t in EARLY_S}
    return {"name": name, "openings": n, "slipped": k, "share": k / n, "ci95": [lo, hi], "events": events,
            "recorded_s": seconds, "first_runs": rows[0]["started"], "last_runs": rows[-1]["started"], **early}


def main():
    args = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a and not a.startswith("--"))
    out_json = sys.argv[sys.argv.index("--json") + 1] if "--json" in sys.argv else None
    runs = {name: load(args[name]) for name in ("FLAG", "BASE500", "BASE1200")}
    res = {"runs": {name: summary(name, rows) for name, rows in runs.items()}}

    flag = runs["FLAG"]
    print("=== the playback-first openings, one line each")
    for i, r in enumerate(flag, 1):
        s = r["start"]
        print(f"{i:3d} {r['started']}  recorded {r['from_s']:.2f} to {r['from_s'] + r['seconds']:.2f} s  events "
              f"{len(r['events'])}  zero runs {r['zero_runs']}  other events {r['other_events']}  counter increments "
              f"{r['counter_increments']}  frames lost {r['frames_lost']}  kernel lines {r['kernel_lines']}  "
              f"playback started first {s['playback_started_first']}  playback held back {s['held_back']}  "
              f"{'; '.join(x.split(': ', 1)[-1] for x in s['playback_urbs'])}")
    print()
    for name, s in res["runs"].items():
        print(f"{name}: {s['slipped']} of {s['openings']} openings slipped = {100 * s['share']:.0f} % (95 % interval "
              f"{100 * s['ci95'][0]:.0f} to {100 * s['ci95'][1]:.0f} %); {s['events']} events in {s['recorded_s']:.0f} "
              f"opening-seconds; first event before 2 s in {s['before_2_s']}, before 10 s in {s['before_10_s']}; "
              f"openings from {s['first_runs']} to {s['last_runs']}")
    f = res["runs"]["FLAG"]
    tests = {}
    print()
    for name in ("BASE500", "BASE1200", "both"):
        if name == "both":
            k = res["runs"]["BASE500"]["slipped"] + res["runs"]["BASE1200"]["slipped"]
            n = res["runs"]["BASE500"]["openings"] + res["runs"]["BASE1200"]["openings"]
        else:
            k, n = res["runs"][name]["slipped"], res["runs"][name]["openings"]
        table = [[f["slipped"], f["openings"] - f["slipped"]], [k, n - k]]
        p = float(fisher_exact(table, alternative="less")[1])
        tests[f"fisher_slipped_vs_{name}"] = {"table": table, "p_one_sided": p}
        print(f"openings that slipped, FLAG {f['slipped']} of {f['openings']} against {name} {k} of {n}: Fisher's "
              f"exact test, one-sided, p = {p:.2e}")
    b = res["runs"]["BASE500"]
    for t in EARLY_S:
        key = f"before_{t:g}_s"
        table = [[f[key], f["openings"] - f[key]], [b[key], b["openings"] - b[key]]]
        p = float(fisher_exact(table, alternative="less")[1])
        tests[f"fisher_first_event_{key}"] = {"table": table, "p_one_sided": p}
        print(f"first event {key.replace('_', ' ')}: FLAG {f[key]} of {f['openings']} against BASE500 {b[key]} of "
              f"{b['openings']}: Fisher's exact test, one-sided, p = {p:.3f}")
    share = f["recorded_s"] / (f["recorded_s"] + b["recorded_s"])
    p_rate = float(binom.cdf(f["events"], b["events"] + f["events"], share))
    expected = b["events"] * f["recorded_s"] / b["recorded_s"]
    tests["rate_vs_BASE500"] = {"n_base": b["events"], "k_flag": f["events"], "T_base_s": b["recorded_s"],
                                "T_flag_s": f["recorded_s"], "share": share, "p": p_rate, "expected_flag": expected}
    print(f"rate, Eq. (285): {f['events']} events in {f['recorded_s']:.0f} s against {b['events']} in "
          f"{b['recorded_s']:.0f} s; at BASE500's rate {expected:.2f} expected; chance of {f['events']} or fewer = "
          f"{p_rate:.2e}")
    res["tests"] = tests
    res["flag_openings"] = [{"started": r["started"], "events": r["events"], "zero_runs": r["zero_runs"],
                             "other_events": r["other_events"], "counter_increments": r["counter_increments"],
                             "frames_lost": r["frames_lost"], "start": r["start"]} for r in flag]
    if out_json:
        Path(out_json).write_text(json.dumps(res, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
