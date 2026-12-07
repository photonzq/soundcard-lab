"""Diagnostics of the device positions in an FFT-demo run (fft_demo --out DIR --blocks).

The block log holds one record per packet the engine wrote, and a zero-length record (flag BLK_REPEAT_DROPPED, 128)
for every packet it dropped as a repeat of the previous one. For the packets written it computes
  - the position residual r = p_k - (p_{k-1} + N_{k-1}) against the previous written packet: 0 if the device position
    advances by exactly the previous packet's frame count N_{k-1}, as the plan's Eq. (4) assumes;
  - the clock residual: engine index minus performance-counter time times f_s, relative to the first packet of the
    last session, in frames, which stays near 0 if no frames are lost or repeated;
and it counts the repeats dropped and the packets whose position was corrected (flag BLK_POSITION_CORRECTED, 64).
Prints a summary per run folder; with --json writes the summaries as well.

Run:  python position_diagnostics.py DIR [DIR ...] [--json OUT]
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.stdout.reconfigure(encoding="utf-8")
SESSION_START, CORRECTED, REPEAT = 32, 64, 128


def analyse(folder):
    d = Path(folder)
    s = json.loads((d / "summary.json").read_text(encoding="utf-8"))
    b = np.loadtxt(d / "blocks.csv", delimiter=",", skiprows=1, dtype=np.int64, ndmin=2)
    fs = s["sample_rate"]
    written = b[b[:, 3] > 0]
    repeats = int(np.sum((b[:, 4] & REPEAT) > 0))
    corrected = int(np.sum((written[:, 4] & CORRECTED) > 0))
    pos, n = written[:, 1], written[:, 3]
    r = pos[1:] - (pos[:-1] + n[:-1])
    starts = np.where((written[:, 4] & SESSION_START) > 0)[0]
    last = written[starts[-1]:]
    clock = (last[:, 0] - last[0, 0]) - (last[:, 2] - last[0, 2]) * 1e-7 * fs
    span_t = (last[-1, 2] - last[0, 2]) * 1e-7
    out = {
        "run": d.name,
        "mode": "test source" if s.get("test_source") else f"{s['share_mode']}, {s['wait_mode']}-driven",
        "format": s["device_format"],
        "buffer_frames": s["buffer_frames"],
        "packets_written": int(len(written)),
        "repeats_dropped": repeats,
        "positions_corrected": corrected,
        "sessions": int(len(starts)),
        "position_residual_zero": int(np.sum(r == 0)),
        "position_residual_min": int(r.min()) if len(r) else 0,
        "position_residual_max": int(r.max()) if len(r) else 0,
        "clock_residual_frames_min": float(clock.min()),
        "clock_residual_frames_max": float(clock.max()),
        "clock_residual_frames_end": float(clock[-1]),
        "rate_last_session_hz": float((last[-1, 0] - last[0, 0]) / span_t) if span_t > 0 else None,
    }
    print(f"{out['run']}: {out['mode']}, {out['format']}, buffer {out['buffer_frames']} frames")
    print(f"  packets written {out['packets_written']}, repeats dropped {repeats}, positions corrected {corrected}, "
          f"sessions {out['sessions']}")
    print(f"  position residual between written packets: 0 for {out['position_residual_zero']} of {len(r)}, "
          f"range {out['position_residual_min']} to {out['position_residual_max']} frames")
    print(f"  index minus clock over the last session: {out['clock_residual_frames_min']:.1f} to "
          f"{out['clock_residual_frames_max']:.1f} frames, {out['clock_residual_frames_end']:.1f} at the end; "
          f"rate {out['rate_last_session_hz']:.2f} Hz")
    return out


if __name__ == "__main__":
    args = sys.argv[1:]
    out_json = None
    if "--json" in args:
        i = args.index("--json")
        out_json = args[i + 1]
        args = args[:i] + args[i + 2:]
    results = [analyse(f) for f in args]
    if out_json:
        Path(out_json).write_text(json.dumps(results, indent=2), encoding="utf-8")
