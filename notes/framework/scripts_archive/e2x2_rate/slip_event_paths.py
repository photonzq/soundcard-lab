"""Which path each event of the slip test came from (framework_plan.md, Section 75.16), read statically from the
results files: for every merged event (the test's own merging, the `slips` of each opening), the step in frames and,
per input, the exact-zero runs that the test found within 0.05 s of it.

Inputs 1 and 2 of the E2x2's loop are analog (line out 1 cabled to them, Section 65); input 3 is the device's digital
loopback of output 3 (USB channels 3 to 6, out k to in k inside the device, exact zeros otherwise). Silence that the
playback inserts reaches the analog inputs through the converters and their filters and the cable, with the inputs'
noise of about -110 dBFS rms (Section 65) on top, so it shows as exact zeros only on the digital input. Zeros inserted
after the converters, in the capture's path inside the device or on the host, show as exact zeros on every input at
once. The script prints each event with its zero runs and its class:

- playback: exact zeros on the digital input only (or on none);
- capture: exact zeros on the analog inputs as well.

For each file it then prints the run's openings, recorded seconds, openings with a playback-path event, playback-path
events, openings whose first event came within 10 s, and capture-path events (plan Table 168). With `--all` it lists
every event, not only the capture-path ones. With `--hours H1 H2` it also counts, per run, the openings started from
H1:00 to H2:59 and those of them whose first event came within 10 s, and with `--against NAME` it compares each run's
count with that run's by Fisher's exact test, one-sided (fewer early openings than NAME).

    python slip_event_paths.py NAME=FILE [NAME=FILE ...] [--window 0.05] [--all] [--hours H1 H2 --against NAME]"""
import json
import sys
from pathlib import Path

from scipy.stats import fisher_exact

DIGITAL = "input 3"  # the digital loopback of output 3 (plan Section 65)
ANALOG = ("input 1", "input 2")  # the analog loop of output 1 (plan Section 65)


def classify(rec, slip, window):
    runs = {}
    for name, ch in rec.get("channels", {}).items():
        if not name.startswith("input"):
            continue
        near = [z["frames"] for z in ch.get("zero_runs", []) if abs(z["t_s"] - slip["t_s"]) <= window]
        runs[name] = max(near) if near else 0
    analog_zero = any(runs.get(a, 0) for a in ANALOG)
    return ("capture" if analog_zero else "playback"), runs


def main():
    window = float(sys.argv[sys.argv.index("--window") + 1]) if "--window" in sys.argv else 0.05
    hours = None
    if "--hours" in sys.argv:
        i = sys.argv.index("--hours")
        hours = (int(sys.argv[i + 1]), int(sys.argv[i + 2]))
    against = sys.argv[sys.argv.index("--against") + 1] if "--against" in sys.argv else None
    args = [a for a in sys.argv[1:] if "=" in a and not a.startswith("--")]
    total, in_hours = {}, {}
    for arg in args:
        name, path = arg.split("=", 1)
        recs = [json.loads(ln) for ln in Path(path).read_text(encoding="utf-8").splitlines() if ln.strip()]
        recs = [r for r in recs if "failed" not in r]
        print(f"=== {name}: {len(recs)} openings, {sum(len(r.get('slips', [])) for r in recs)} events ({path})")
        counts = {"playback": 0, "capture": 0}
        slipped, early, seconds = 0, 0, 0.0
        h_early, h_n = 0, 0
        for i, r in enumerate(recs, 1):
            seconds += r.get("recorded_s", r.get("seconds", 0.0))
            times = sorted(s["t_s"] for s in r.get("slips", []))
            early += bool(times) and times[0] < 10.0
            if hours and r.get("started") and hours[0] <= int(r["started"][11:13]) <= hours[1]:
                h_n += 1
                h_early += bool(times) and times[0] < 10.0
            kinds = []
            for s in r.get("slips", []):
                kind, runs = classify(r, s, window)
                counts[kind] += 1
                kinds.append(kind)
                if kind == "capture" or "--all" in sys.argv:
                    print(f"  opening {r.get('opening', i):3d} {r.get('started', '')}  {s['t_s']:9.3f} s  step "
                          f"{s['frames']:+5d} frames  exact zeros {runs}  -> {kind}")
            slipped += "playback" in kinds
        print(f"  {name}: openings {len(recs)}, recorded {seconds:.0f} s, openings with a playback-path event "
              f"{slipped}, playback-path events {counts['playback']}, openings with a first event within 10 s {early}, "
              f"capture-path events {counts['capture']}")
        total[name] = dict(counts, openings=len(recs), seconds=round(seconds), slipped=slipped, early=early)
        if hours:
            in_hours[name] = (h_early, h_n)
    if hours:
        print(f"\nopenings started from {hours[0]:02d}:00 to {hours[1]:02d}:59 whose first event came within 10 s")
        ref = in_hours.get(against)
        for name, (k, n) in in_hours.items():
            line = f"  {name}: {k} of {n}"
            if ref and name != against and n:
                p = fisher_exact([[k, n - k], [ref[0], ref[1] - ref[0]]], alternative="less")[1]
                line += f"; against {against} {ref[0]} of {ref[1]}: Fisher's exact test, one-sided, p = {p:.2g}"
            print(line)
    print("\nsummary:", json.dumps(total))


if __name__ == "__main__":
    main()
