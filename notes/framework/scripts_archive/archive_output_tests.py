"""Copy the outputs of the loopback-probe runs into ../research_records/output_tests/, with the output folder's path
replaced by the run's name, and collect the main numbers of every run in one table.

For each run folder given (made with loopback_probe --out DIR) it copies response.csv, summary.json, correlation.csv,
blocks_output.csv, blocks_input.csv and console.txt, and writes ../research_records/output_tests/runs.json and
runs.csv with, per run, the modes, the output queue (median, frames and ms), the input packet size, the latency
outside the time stamps, the change of the offset between the noise bursts, the underruns, and the input packets
dropped by the time rule (empty for runs made before it existed). Give every run in one call: the tables are
written anew.

Run:  python archive_output_tests.py SOURCE_FOLDER RUN [RUN ...]
"""
import csv
import json
import re
import shutil
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
DEST = HERE.parent / "research_records" / "output_tests"
FILES = ("response.csv", "summary.json", "correlation.csv", "blocks_output.csv", "blocks_input.csv")


def main(source, runs):
    DEST.mkdir(parents=True, exist_ok=True)
    rows = []
    for run in runs:
        src, dst = Path(source) / run, DEST / run
        dst.mkdir(exist_ok=True)
        for name in FILES:
            if (src / name).exists():
                shutil.copyfile(src / name, dst / name)
        console = (src / "console.txt").read_text(encoding="utf-8", errors="replace")
        console = console.replace(str(src), run)
        # A run folder renamed after the run, or given as a relative path, still shows that path: keep only the name.
        console = re.sub(r"wrote \S+/response\.csv", f"wrote {run}/response.csv", console)
        (dst / "console.txt").write_text(console, encoding="utf-8")
        s = json.loads((src / "summary.json").read_text(encoding="utf-8"))
        fs = s["sample_rate"]
        rows.append({
            "run": run,
            "output_mode": s["output_mode"],
            "input_mode": s["input_mode"],
            "queue_target_ms": s["queue_ms"],
            "output_buffer_frames": s["output_buffer_frames"],
            "queue_median_frames": s["queue_frames_median"],
            "queue_median_ms": round(s["queue_frames_median"] / fs * 1e3, 1),
            "input_packet_frames": s["input_packet_frames_median"],
            "latency_outside_timestamps_ms": round(s["latency_outside_timestamps_ms"], 2),
            "offset_change_frames": round(s["shape_change_frames"], 3),
            "shape_match": round(s["shape_match"], 3),
            "underruns": s["output_underruns"],
            "skipped_frames": s["output_skipped_frames"],
            "input_repeats_dropped": s["input_repeats_dropped"],
            "input_positions_corrected": s["input_positions_corrected"],
            # Runs made before the time rule existed have no such field.
            "input_time_mismatches": s.get("input_time_mismatches"),
            "input_sessions": s["input_sessions"],
        })
        print(run, "copied")
    (DEST / "runs.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    with open(DEST / "runs.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(r)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
