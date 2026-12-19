"""Shared loading and event definitions for the review checks of the E2x2 slip-test statistics (the stats_*.py
scripts in this folder). It is imported by them and does nothing when run on its own.

Conventions, taken from scripts_archive/e2x2_rate/slip_lattice.py, slip_runs_compare.py and slip_event_paths.py:

- An opening is one line of a results file (JSON lines); a line with a truthy "failed" field is skipped.
- The recorded span of an opening is [recorded_from_s, recorded_from_s + recorded_s] in seconds from stream start.
- The test's "slips" entries are sorted by time; an entry within MERGE_S (0.1 s) of the previous merged event whose
  size agrees with it modulo the tone's period (rate // freq = 192 frames at 1 kHz and 192 kHz) is merged into it
  (slip_lattice.py, load). So a step listed as -97 frames on one input and +95 on the others is one event.
- An event's path follows slip_event_paths.py, classify: the longest exact-zero run within ZERO_WINDOW_S (0.05 s) of
  the event on each input; "capture" if an analog input (input 1 or 2) has one, else "playback".
- "Later" events are those at or after LATER_S (20 s); "early" events are those before EARLY_S (10 s).
- The lattice is t_k = LATTICE_T0 + k LATTICE_T with T = 11.5074 s and t0 = 3.16 s (the note's Eq. 9, fitted by
  slip_lattice.py to the first 58 openings of 500 s); an event's lattice point is the nearest k.

The runs are given by their paths relative to the slip_test folder, which each script takes as --root DIR.
"""
import json
import math
from pathlib import Path

MERGE_S = 0.1
ZERO_WINDOW_S = 0.05
ANALOG = ("input 1", "input 2")
DIGITAL = "input 3"
LATER_S = 20.0
EARLY_S = 10.0
LATTICE_T = 11.5074  # s, the note's Eq. (9)
LATTICE_T0 = 3.16  # s, the note's Eq. (9)

# name, path relative to the slip_test folder, playback-first flag set
RUNS = [
    ("100s_power", "slip_results_extpowerconnected_typeCcbl_NUC.jsonl", False),
    ("100s_nopower", "slip_results_NOextpowerconnected_typeCcbl_NUC.jsonl", False),
    ("500s", "linux_500s/slip_results_all64.jsonl", False),
    ("1200s", "linux_1200s/slip_results_all20.jsonl", False),
    ("control", "linux_control/slip_results_control.jsonl", False),
    ("capture_first", "linux_sequenced/slip_results_sequenced.jsonl", False),
    ("flag500", "linux_playback_first/slip_results_playback_first.jsonl", True),
    ("flag1200", "linux_playback_first_1200s/slip_results_fixed.jsonl", True),
]
FIRST19 = "linux_1200s/slip_results_first19.jsonl"  # the first 19 openings of 1200 s (Table 13, first two rows)
POOL100 = ("500s", "1200s", "control", "capture_first")  # Table 13's last row: every opening of 500 s or longer
# without the flag


def root_arg(argv, default="."):
    return Path(argv[argv.index("--root") + 1]) if "--root" in argv else Path(default)


def opt(argv, name, default, cast=float):
    return cast(argv[argv.index(name) + 1]) if name in argv else default


def load(path, run=None):
    """The successful openings of a results file, each a dict with its run, opening number, start, recorded span,
    merged events (time, frames, steps, zero runs per input, path) and the raw step entries."""
    rows = []
    for ln in Path(path).read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        r = json.loads(ln)
        if r.get("failed"):
            continue
        period = r["rate"] // r["freq"]
        ev = []
        for s in sorted(r.get("slips", []), key=lambda s: s["t_s"]):
            if ev and abs(s["t_s"] - ev[-1]["t"]) < MERGE_S and (s["frames"] - ev[-1]["frames"]) % period == 0:
                ev[-1]["steps"].append(s)
                continue
            ev.append({"t": s["t_s"], "frames": s["frames"], "steps": [s]})
        for e in ev:
            runs = {}
            for ch, c in r.get("channels", {}).items():
                if not ch.startswith("input"):
                    continue
                near = [z["frames"] for z in c.get("zero_runs", []) if abs(z["t_s"] - e["t"]) <= ZERO_WINDOW_S]
                runs[ch] = max(near) if near else 0
            e["zero_runs"] = runs
            e["path"] = "capture" if any(runs.get(a, 0) for a in ANALOG) else "playback"
            e["zero_frames"] = max(s.get("zero_frames", 0) for s in e["steps"])
        rows.append({"run": run, "opening": r.get("opening"), "started": r.get("started"),
                     "from": r["recorded_from_s"], "to": r["recorded_from_s"] + r["recorded_s"],
                     "period": period, "events": ev, "raw_steps": r.get("slips", []), "record": r})
    return rows


def load_runs(root, names=None):
    """{run name: openings} for the runs of RUNS (all, or those named)."""
    out = {}
    for name, rel, _flag in RUNS:
        if names is None or name in names:
            out[name] = load(Path(root) / rel, name)
    return out


def pooled(runs, names=POOL100):
    return [o for n in names for o in runs[n]]


def later(o, t_min=LATER_S, path="playback"):
    """The times of an opening's events at or after t_min (playback path by default; None for any path)."""
    return [e["t"] for e in o["events"] if e["t"] >= t_min and (path is None or e["path"] == path)]


def later_events(o, t_min=LATER_S, path="playback"):
    return [e for e in o["events"] if e["t"] >= t_min and (path is None or e["path"] == path)]


def lattice_k(t, T=LATTICE_T, t0=LATTICE_T0):
    return int(round((t - t0) / T))


def lattice_residual(t, T=LATTICE_T, t0=LATTICE_T0):
    return t - t0 - lattice_k(t, T, t0) * T


def rayleigh(times, T=LATTICE_T):
    """Rayleigh's R = |mean exp(2 pi i t / T)|, the mean phase (rad), and the p-value of Rayleigh's test against
    uniform phases with Zar's correction (Biostatistical Analysis, Eq. 27.4)."""
    n = len(times)
    if n == 0:
        return float("nan"), float("nan"), float("nan")
    c = sum(math.cos(2 * math.pi * t / T) for t in times)
    s = sum(math.sin(2 * math.pi * t / T) for t in times)
    R = math.hypot(c, s) / n
    z = n * R * R
    p = math.exp(-z) * (1 + (2 * z - z * z) / (4 * n) - (24 * z - 132 * z ** 2 + 76 * z ** 3 - 9 * z ** 4)
                        / (288 * n * n))
    return R, math.atan2(s, c), min(max(p, 0.0), 1.0)
