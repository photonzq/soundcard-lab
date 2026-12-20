"""Prints what one opening of the slip test on the ASIO engine recorded (plan Section 110.18): the devices and rates
the engine reported, where the recording began, the frames lost in reading, the driver and its buffer size, and per
channel the tone's median level, its events and its runs of exact zeros, with the engine's counters. Used on the trial
opening of 20 s before the ten openings of 500 s.

    python slip_asio_trial_levels.py <results file> [<line, from 1; default 1>]"""
import json
import sys
from pathlib import Path


def main():
    lines = [ln for ln in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines() if ln.strip()]
    r = json.loads(lines[int(sys.argv[2]) - 1 if len(sys.argv) > 2 else 0])
    keys = ("capture_device", "render_device", "capture_rate", "render_rate", "recorded_from_s", "recorded_s",
            "frames_lost_reading", "engine_events", "asio", "asio_size")
    print({k: r.get(k) for k in keys})
    for name, c in r["channels"].items():
        print(name, c["median_dbfs"], "events", len(c["events"]), "zero runs", len(c.get("zero_runs", [])))
    print("counters", r["counters"])


if __name__ == "__main__":
    main()
