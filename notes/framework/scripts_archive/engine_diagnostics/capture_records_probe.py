"""Starts the engine in a given mode (default: exclusive, event-driven, 10 ms buffer), waits, and prints the input
stream's first block records: index, device position, time stamp and flags, with the position advance and the elapsed
time of the stamps from one record to the next, in frames, and their difference. A record of a packet the time rule
dropped has 0 frames and the flag BLK_TIME_MISMATCH (256). Nothing is played. Refuses to start while another engine
runs.

    python capture_records_probe.py [--seconds 1.5] [--records 40] [-- engine options]"""
import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "frontend"))
from scm_client.engine import Engine  # noqa: E402
from scm_client import layout as L  # noqa: E402

ENGINE = "engine.exe" if os.name == "nt" else "engine"


def engine_running():
    if os.name == "nt":
        out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {ENGINE}"], capture_output=True, text=True).stdout
        return ENGINE in out
    return subprocess.run(["pgrep", "-x", "-u", str(os.getuid()), ENGINE], capture_output=True).returncode == 0


FLAGS = {1: "disc", 2: "silent", 4: "ts-err", 8: "gap", 16: "after-refusal", 32: "session", 64: "pos-corr",
         128: "repeat", 256: "time-mismatch", 512: "filter-break"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine-dir", required=True, help="folder of the engine program")
    ap.add_argument("--seconds", type=float, default=1.5)
    ap.add_argument("--records", type=int, default=40)
    ap.add_argument("rest", nargs="*", help="engine options (default: --event --buffer-ms 10)")
    args = ap.parse_args()
    if engine_running():
        print("another engine runs; not starting")
        return 2
    opts = args.rest or ["--event", "--buffer-ms", "10"]
    eng = subprocess.Popen([str(Path(args.engine_dir) / ENGINE)] + opts, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)
    e = None
    try:
        t0 = time.monotonic()
        while True:
            try:
                e = Engine("records-probe")
                e.connect()
                break
            except Exception:
                if time.monotonic() - t0 > 15 or eng.poll() is not None:
                    raise
                time.sleep(0.2)
        time.sleep(args.seconds)
        st = e.state()
        for i in range(int(st["stream_count"])):
            s = st["streams"][i]
            if int(s["in_use"]) and int(s["direction"]) == 0:
                rate = float(s["sample_rate"])
                sm = e.stream(i)
                n = min(sm.block_count(), args.records)
                recs = sm.blocks[:n].copy()
                print(f"input at {rate:.0f} Hz, buffer {int(s['buffer_frames'])} frames; first {n} of "
                      f"{sm.block_count()} records")
                print(f"{'k':>3} {'index':>8} {'position':>10} {'qpc (100 ns)':>16} {'frames':>6}  "
                      f"{'d pos':>8} {'d time':>9} {'diff':>9}  flags")
                prev = None
                for k, r in enumerate(recs):
                    pos, qpc = int(r["device_position"]), int(r["qpc_100ns"])
                    d = ""
                    if prev is not None and qpc and prev[1]:
                        dp, dt = pos - prev[0], (qpc - prev[1]) * 1e-7 * rate
                        d = f"{dp:8d} {dt:9.1f} {dp - dt:9.1f}"
                    fl = ",".join(v for b, v in FLAGS.items() if int(r["flags"]) & b)
                    print(f"{k:3d} {int(r['first_index']):8d} {pos:10d} {qpc:16d} {int(r['frames']):6d}  {d:28s}  {fl}")
                    if qpc:
                        prev = (pos, qpc)
    finally:
        if e is not None:
            try:
                e.command(L.CMD_SHUTDOWN)
            except Exception:
                pass
        try:
            eng.wait(timeout=10)
        except subprocess.TimeoutExpired:
            eng.kill()
    return 0


if __name__ == "__main__":
    sys.exit(main())
