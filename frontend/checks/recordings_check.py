"""Checks of the gateway's side of the recorder (frontend/scm_client/recordings.py), without the engine and without
sound: the list of running recorders from status files, a recorder left by a killed process, Stop through the named
event, Forget, the finished recordings of a folder and their export, the names the page may send, and starting a
recorder process, with stand-in recorder scripts (one registers, one fails). The real record.py is not started here:
an engine that another program starts in the meantime would be recorded. Everything is written in a temporary folder.
Each check prints its value, the reference, the error and the tolerance.

    python frontend/checks/recordings_check.py"""
import asyncio
import json
import os
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from recorder.record import signalled, stop_event  # noqa: E402
from scm_client import recordings as RC  # noqa: E402

FAILED = []


def check(name, value, reference, tolerance):
    err = abs(value - reference)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.6g}, reference {reference:.6g}, error {err:.3g}, "
          f"tolerance {tolerance:.3g}")


# A stand-in recorder that registers as record.py does (PID.json in the folder named by SCM_FAKE_REGISTRY) and ends.
REGISTERS = """import json, os, sys, time
from pathlib import Path
reg = Path(os.environ["SCM_FAKE_REGISTRY"]) / f"{os.getpid()}.json"
reg.write_text(json.dumps({"pid": os.getpid(), "name": sys.argv[sys.argv.index("--name") + 1], "dir": "",
                           "streams": []}), encoding="utf-8")
print("recording", " ".join(sys.argv[1:]), flush=True)
time.sleep(1.0)
reg.unlink()
"""
FAILS = """print("no engine: a stand-in that fails", flush=True)
raise SystemExit(1)
"""


def dead_pid():
    p = subprocess.Popen([sys.executable, "-c", "pass"])
    p.wait()
    return p.pid


def sidecar(folder, name, stream, frames, channels=2, rate=48000):
    base = folder / f"{name}_{stream}"
    (base.with_suffix(".f32")).write_bytes(np.zeros(frames * channels, dtype="<f4").tobytes())
    side = {"phase": "ended", "started_utc": "2026-12-08T10:00:00Z",
            "stream": {"direction": stream, "device": "stand-in device"}, "sample_rate": rate, "channels": channels,
            "files": {"samples": base.with_suffix(".f32").name, "blocks": base.with_suffix(".blocks").name},
            "ended": "complete", "frames": frames, "frames_missed": 0, "error": None}
    (base.with_suffix(".json")).write_text(json.dumps(side), encoding="utf-8")


async def run(tmp):
    reg, rec_dir = tmp / "registry", tmp / "recordings"
    reg.mkdir()
    rec_dir.mkdir()
    r = RC.Recordings(registry=reg)
    r.settings({"dir": str(rec_dir), "streams": "input,output", "seconds": 5, "pre": 1.5})

    print("settings")
    check("streams input and output (1 = yes)", float(r.cfg["streams"] == "input,output"), 1.0, 0)
    check("length (s)", r.cfg["seconds"], 5.0, 0)
    r.settings({"seconds": None})
    check("no length: until stopped (1 = None)", float(r.cfg["seconds"] is None), 1.0, 0)
    r.settings({"streams": "both", "pre": -3})
    check("an unknown stream choice is ignored (1 = still input,output)", float(r.cfg["streams"] == "input,output"),
          1.0, 0)
    check("a negative time before the start is held at 0 (s)", r.cfg["pre"], 0.0, 0)

    print("running recorders")
    sidecar_running = rec_dir / "live_input.json"
    sidecar_running.write_text(json.dumps({"phase": "recording", "sample_rate": 48000}), encoding="utf-8")
    me, gone = os.getpid(), dead_pid()
    (reg / f"{me}.json").write_text(json.dumps({"pid": me, "name": "live", "dir": str(rec_dir), "streams": [
        {"file": "live_input", "frames": 96000, "next_index": 1, "frames_missed": 10, "queue_seconds": 0.25,
         "ended": None, "error": None}]}), encoding="utf-8")
    (reg / f"{gone}.json").write_text(json.dumps({"pid": gone, "name": "killed", "dir": str(rec_dir), "streams": []}),
                                      encoding="utf-8")
    run_list = {x["pid"]: x for x in r.running(max_age=0)}
    check("both status files listed", len(run_list), 2, 0)
    check("this process's recorder: alive (1 = yes)", float(run_list[me]["alive"]), 1.0, 0)
    check("its length so far from frames and the sidecar's rate (s)", run_list[me]["streams"][0]["seconds"], 2.0, 1e-12)
    check("a killed recorder's file: not alive (1 = yes)", float(not run_list[gone]["alive"]), 1.0, 0)
    check("Forget of a running recorder is refused (1 = refused)", float(not r.forget(me)), 1.0, 0)
    check("Forget of the killed one removes its file (1 = removed)",
          float(r.forget(gone) and not (reg / f"{gone}.json").exists()), 1.0, 0)
    (reg / f"{me}.json").unlink()

    print("stop")
    fake = 4000000 + (os.getpid() % 100000)  # a number no process has: only its event exists
    check("Stop of a recorder without an event says so (1 = refused, message is an error)",
          float(not r.stop(fake) and r.level == "error"), 1.0, 0)
    h = stop_event(fake, create=True)
    check("Stop sets the recorder's event (1 = signalled)", float(r.stop(fake) and signalled(h)), 1.0, 0)

    print("finished recordings and export")
    sidecar(rec_dir, "rec-a", "input", 4800)
    time.sleep(0.02)
    sidecar(rec_dir, "rec-a", "output", 2400, channels=1)
    fin = r.finished(max_age=0)
    check("two finished sidecars (the one still recording is left out)", len(fin), 2, 0)
    check("the newest first: rec-a's output (1 = yes)", float(fin[0]["stream"] == "output" and fin[0]["name"] == "rec-a"),
          1.0, 0)
    check("its length (s)", fin[0]["seconds"], 0.05, 1e-12)
    check("not exported yet (1 = yes)", float(fin[0]["exported"] is None), 1.0, 0)
    await r.export("rec-a_input.json")
    wav = rec_dir / "rec-a_input.wav"
    data = wav.read_bytes() if wav.exists() else b""
    check("export writes the WAV beside the samples (1 = yes)", float(wav.exists()), 1.0, 0)
    check("its data chunk holds the frames (bytes)", struct.unpack_from("<I", data, data.find(b"data") + 4)[0]
          if data else -1, 4800 * 2 * 4, 0)
    fin = {f["file"]: f for f in r.finished(max_age=0)}
    check("the list then names the WAV (1 = yes)", float(fin["rec-a_input.json"]["exported"] == "rec-a_input.wav"), 1.0, 0)
    for bad in ("../rec-a_input.json", "rec-a_input.f32", "C:\\x.json", "live_input.json"):
        await r.export(bad)
        check(f"export refuses {bad!r} (1 = error)", float(r.level == "error"), 1.0, 0)

    print("starting a recorder")
    os.environ["SCM_FAKE_REGISTRY"] = str(reg)
    good, bad = tmp / "registers.py", tmp / "fails.py"
    good.write_text(REGISTERS, encoding="utf-8")
    bad.write_text(FAILS, encoding="utf-8")
    check("a name with a folder separator is refused (1 = no process)", float(r.start("a/b") is None), 1.0, 0)
    r.record_py = good
    t0 = time.monotonic()
    proc = r.start("take-1")
    check("start returns at once (s)", time.monotonic() - t0, 0.0, 0.5)
    check("the process is listed as starting (1 = yes)", float(r.state()["starting"] == ["take-1"]), 1.0, 0)
    await r.watch_start(proc, str(rec_dir), "take-1")
    check("a recorder that registers is reported as recording (1 = yes)",
          float(r.level == "ok" and r.message.startswith("Recording take-1")), 1.0, 0)
    log = (rec_dir / "take-1.log").read_text(encoding="utf-8")
    check("its command line carries the settings (1 = streams, pre and name in its log)",
          float("--streams input,output" in log and "--pre 0" in log and "--name take-1" in log), 1.0, 0)
    proc.wait(10)
    r.record_py = bad
    proc = r.start("take-2")
    await r.watch_start(proc, str(rec_dir), "take-2")
    check("a recorder that exits with 1 is reported with its last line (1 = yes)",
          float(r.level == "error" and "no engine: a stand-in that fails" in r.message), 1.0, 0)
    # a name already used: take-1 left its log in the folder, and a finished recording "old" its stream files
    check("a name already in the folder is refused (1 = no process)", float(r.start("take-1") is None), 1.0, 0)
    check("the refusal names the clash (1 = yes)", float(r.level == "error" and "already in" in r.message), 1.0, 0)
    sidecar(rec_dir, "old", "input", 480)
    check("a finished recording's name is refused too (1 = no process)", float(r.start("old") is None), 1.0, 0)


def main():
    with tempfile.TemporaryDirectory(prefix="scm-recordings-") as d:
        asyncio.run(run(Path(d)))
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
