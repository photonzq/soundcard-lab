"""Claim 1 of the review check: per run of the E2x2 slip test, the openings, the openings with a playback-path event,
the playback-path events (merged across inputs as in stats_common.py), the capture-path events, and the raw step
entries of the test's "slips" lists; totals without and with the playback-first flag; Table 19's per-run counts as
slip_event_paths.py makes them (every raw entry classified, no merging); every merged event made of more than one raw
entry; and every event of the runs with the flag, with its exact-zero runs on each input.

    python stats_counts.py --root SLIP_TEST_DIR

SLIP_TEST_DIR is research_records/e2x2_link/slip_test/ (the runs' relative paths are in stats_common.RUNS).
"""
import sys

import stats_common as sc


def raw_paths(o):
    """slip_event_paths.py's counting: each raw entry of "slips" classified by the zero runs near its own time."""
    out = []
    for s in o["raw_steps"]:
        runs = {}
        for ch, c in o["record"].get("channels", {}).items():
            if ch.startswith("input"):
                near = [z["frames"] for z in c.get("zero_runs", []) if abs(z["t_s"] - s["t_s"]) <= sc.ZERO_WINDOW_S]
                runs[ch] = max(near) if near else 0
        out.append("capture" if any(runs.get(a, 0) for a in sc.ANALOG) else "playback")
    return out


def main():
    root = sc.root_arg(sys.argv)
    runs = sc.load_runs(root)
    flags = {n: f for n, _, f in sc.RUNS}
    print("run            flag  openings  with playback event  playback events  capture events  raw entries  "
          "raw playback entries (Table 19's way)  openings with first event < 10 s")
    tot = {False: [0, 0, 0, 0, 0, 0, 0], True: [0, 0, 0, 0, 0, 0, 0]}
    for name, rows in runs.items():
        n_open = len(rows)
        with_pb = sum(1 for o in rows if any(e["path"] == "playback" for e in o["events"]))
        pb = sum(1 for o in rows for e in o["events"] if e["path"] == "playback")
        cap = sum(1 for o in rows for e in o["events"] if e["path"] == "capture")
        raw = sum(len(o["raw_steps"]) for o in rows)
        raw_pb = sum(p == "playback" for o in rows for p in raw_paths(o))
        early = sum(1 for o in rows if o["events"] and min(e["t"] for e in o["events"]) < sc.EARLY_S)
        f = flags[name]
        for i, v in enumerate((n_open, with_pb, pb, cap, raw, raw_pb, early)):
            tot[f][i] += v
        print(f"{name:14s} {str(f):5s} {n_open:8d} {with_pb:20d} {pb:16d} {cap:15d} {raw:12d} {raw_pb:38d} "
              f"{early:10d}")
    for f in (False, True):
        t = tot[f]
        print(f"total flag={f}: openings {t[0]}, with a playback event {t[1]}, playback events {t[2]}, capture "
              f"events {t[3]}, raw entries {t[4]}, raw playback entries {t[5]}, early openings {t[6]}")

    print("\nmerged events made of more than one raw entry (all runs):")
    for name, rows in runs.items():
        for o in rows:
            for e in o["events"]:
                if len(e["steps"]) > 1:
                    steps = "; ".join(f"{s['frames']:+d} frames on {','.join(s['inputs'])} (zero_frames "
                                      f"{s.get('zero_frames')})" for s in e["steps"])
                    print(f"  {name} opening {o['opening']} ({o['started']}): t = {e['t']:.3f} s; {steps}; zero runs "
                          f"near it {e['zero_runs']}; path {e['path']}")

    print("\nevents whose step and zero run disagree by more than 2 frames (the 192-frame ambiguity):")
    for name, rows in runs.items():
        for o in rows:
            for e in o["events"]:
                z = e["zero_runs"].get(sc.DIGITAL, 0)
                if z and abs(abs(e["frames"]) - z) > 2:
                    print(f"  {name} opening {o['opening']}: t = {e['t']:.3f} s, step {e['frames']:+d} frames, zero "
                          f"run on {sc.DIGITAL} {z} frames; step mod 192 = {e['frames'] % o['period']}")

    print("\nevents of the runs with the playback-first flag:")
    for name, rows in runs.items():
        if not flags[name]:
            continue
        for o in rows:
            for e in o["events"]:
                zr = {ch: c.get("zero_runs", []) for ch, c in o["record"]["channels"].items() if ch.startswith("input")}
                print(f"  {name} opening {o['opening']} ({o['started']}): t = {e['t']:.4f} s, step {e['frames']:+d} "
                      f"frames on {[s['inputs'] for s in e['steps']]}, path {e['path']}; zero runs per input {zr}; "
                      f"lattice point k = {sc.lattice_k(e['t'])}, residual {sc.lattice_residual(e['t']):+.2f} s")
        print(f"  {name}: {len(rows)} openings, {sum(len(o['events']) for o in rows)} events, recorded "
              f"{sum(o['to'] - o['from'] for o in rows):.0f} s")


if __name__ == "__main__":
    main()
