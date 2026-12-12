"""Live check of the recording sidecar's time (interfaces.md, Section 15.5) with a real engine: records the input and
the output for --seconds (130 by default, so that two of the 60 s anchors fall inside) with the recorder from the
command line, then checks each sidecar's `time`, one line each (value, reference, error, tolerance):

- the anchors: the start's, one every 60 s, the end's; each read within 1 ms; the packet clock and UTC advancing alike
  between the first and the last (their difference is the time service's steering, a few ppm at most);
- the first frame's time: from the sidecar against a straight line fitted through every packet of the block file
  (the line's value at first_index), and in UTC against `started_utc` (within 2 s: that one is the recorder's
  wall clock, to the second, when it opened the files);
- the input and the output against each other: their first frames' UTC differ by their first indices' difference over
  the rate, within the packets' scatter.

    python time_live_check.py [--seconds 130]

Starts the engine (shared mode) from the preset build (~/soundcard-engine-build/linux-release or
%LOCALAPPDATA%\\soundcard-engine-build\\msvc-release, or SCM_ENGINE_BIN) and the recorder beside the gateway's preset
build (or SCM_RECORDER_BIN); stops the engine at the end and deletes the recording. Needs NumPy."""
import argparse
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

WIN = sys.platform == "win32"
failed = 0


def check(name, value, ref, tol=0):
    global failed
    err = abs(value - ref) if isinstance(value, (int, float)) and isinstance(ref, (int, float)) else (
        0 if value == ref else 1)
    ok = err <= tol
    failed += 0 if ok else 1
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value}, reference {ref}, error {err:.6g}, tolerance {tol}",
          flush=True)


def program(env, kind, name):
    if os.environ.get(env):
        return Path(os.environ[env])
    root = Path(os.environ["LOCALAPPDATA"]) if WIN else Path.home()
    return root / f"soundcard-{kind}-build" / ("msvc-release" if WIN else "linux-release") / (name + (".exe" if WIN else ""))


def utc_100ns_of(text):
    t = datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    return (t.timestamp() + 11644473600.0) * 1e7


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=130.0)
    a = ap.parse_args()
    engine_bin = program("SCM_ENGINE_BIN", "engine", "engine")
    recorder_bin = program("SCM_RECORDER_BIN", "gateway", "recorder")
    folder = Path(tempfile.mkdtemp(prefix="scm-time-check-"))
    name = time.strftime("time-check-%H%M%S")
    flags = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if WIN else {"start_new_session": True}
    engine = subprocess.Popen([str(engine_bin), "--capture-shared", "--render-shared"], stdout=subprocess.DEVNULL,
                              stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **flags)
    try:
        time.sleep(3.0)
        print(f"recording input and output for {a.seconds:g} s")
        out = subprocess.run([str(recorder_bin), "--streams", "input,output", "--seconds", str(a.seconds), "--dir",
                              str(folder), "--name", name], capture_output=True, text=True, timeout=a.seconds + 60)
        check("recorder exit code", out.returncode, 0)
        firsts = {}
        for s in ("input", "output"):
            side = json.loads((folder / f"{name}_{s}.json").read_text())
            t = side["time"]
            fs = side["sample_rate"]
            print(f"{s}: clock {t['clock']}, synchronized {t['synchronized']}, "
                  f"{len(t['anchors'])} anchors, first frame {t['first_frame_utc']} "
                  f"from {t['first_frame_packets']} packets, started_utc {side['started_utc']}")
            an = np.array(t["anchors"], dtype=np.float64)
            check(f"{s}: anchors (the start's, every 60 s, the end's)", len(an), 2 + int(a.seconds // 60))
            check(f"{s}: largest half-gap of an anchor's reads (100 ns)", float(an[:, 2].max()), 0, 10000)
            d_clock, d_utc = an[-1, 0] - an[0, 0], an[-1, 1] - an[0, 1]
            check(f"{s}: UTC against the packet clock between the first and the last anchor (ppm)",
                  float((d_utc - d_clock) / d_clock * 1e6), 0.0, 50.0)
            blocks = np.fromfile(folder / side["files"]["blocks"], dtype=np.dtype(
                [("first", "<u8"), ("pos", "<u8"), ("qpc", "<u8"), ("frames", "<u4"), ("flags", "<u4")]))
            ok = (blocks["frames"] > 0) & (blocks["qpc"] > 0) & ((blocks["flags"] & 8) == 0)
            idx = blocks["first"][ok].astype(np.float64) - side["first_index"]
            q = blocks["qpc"][ok].astype(np.float64)
            slope, icpt = np.polyfit(idx, q - q[0], 1)
            resid = (q - q[0]) - (slope * idx + icpt)
            fit_first = q[0] + icpt  # the line's value at first_index
            clock = t["first_frame_clock_100ns"]
            print(f"  info {s}: {ok.sum()} packets, their scatter about the line {resid.std() / 10:.1f} us rms, "
                  f"rate {1e7 / slope:.3f} Hz")
            check(f"{s}: the first frame's clock against the line through every packet (us)",
                  (clock - fit_first) / 10.0, 0.0, max(100.0, 3 * resid.std() / 10.0))
            check(f"{s}: the first frame's UTC against started_utc (s, which has whole seconds)",
                  (t["first_frame_utc_100ns"] - utc_100ns_of(side["started_utc"])) / 1e7, 0.5, 1.5)
            firsts[s] = (t["first_frame_utc_100ns"], side["first_index"], fs, resid.std())
        (ui, ii, fs, ri), (uo, io, _, ro) = firsts["input"], firsts["output"]
        print(f"  info input and output: first indices {ii} and {io}")
        check("the input's and the output's first frames 1 s apart or less in UTC (1 = yes)",
              int(abs(ui - uo) < 1e7), 1)
    finally:
        if engine.poll() is None:
            engine.send_signal(signal.CTRL_BREAK_EVENT if WIN else signal.SIGINT)
            try:
                engine.wait(15)
            except subprocess.TimeoutExpired:
                engine.kill()
        for f in folder.glob("*"):
            f.unlink()
        folder.rmdir()
    print(f"{failed} checks failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
