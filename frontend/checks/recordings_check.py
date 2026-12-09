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

    print("size estimate and limit")
    r2 = RC.Recordings(registry=reg, streams=lambda: {"input": {"rate": 48000, "channels": 2}})
    r2.record_py = good
    r2.settings({"dir": str(rec_dir), "streams": "input"})
    e = r2.estimate()
    check("data rate of a stereo input at 48 kHz: 4-byte samples and 3200 B/s of block records (B/s)",
          e["bytes_per_s"], 4 * 2 * 48000 + 3200, 0)
    check("the free space of the folder's disk is read (1 = positive)", float(e["free_bytes"] > 0), 1.0, 0)
    check("how long it lasts is free space over the rate (s)", e["free_seconds"], e["free_bytes"] / 387200, 1e-6)
    check("until stopped and without a limit: no size (1 = None)", float(e["bytes"] is None), 1.0, 0)
    r2.settings({"limit_gb": 1})
    check("a 1 GB limit becomes the length 10^9 / 387200 (s)", r2.estimate()["seconds"], 1e9 / 387200, 1e-6)
    r2.settings({"seconds": 60})
    check("a set length shorter than the limit stays (s)", r2.estimate()["seconds"], 60.0, 0)
    check("its size is the length times the rate (B)", r2.estimate()["bytes"], 60 * 387200, 1e-6)
    r2.settings({"seconds": None})
    proc = r2.start("lim-1")
    await r2.watch_start(proc, str(rec_dir), "lim-1")
    log = (rec_dir / "lim-1.log").read_text(encoding="utf-8")
    check("the recorder gets the limit as its length (1 = --seconds 2582.64 in its log)", float("--seconds 2582.64" in log),
          1.0, 0)
    proc.wait(10)
    r2.settings({"streams": "input,output"})
    check("a stream that is not open: no rate (1 = None)", float(r2.estimate()["bytes_per_s"] is None), 1.0, 0)
    check("a size limit then refuses to start (1 = no process, error)",
          float(r2.start("lim-2") is None and r2.level == "error"), 1.0, 0)
    r2.settings({"streams": "input", "limit_gb": 1e9})  # 10^18 bytes: more than any disk
    check("a recording that would not fit is not started (1 = refused, the message gives the free space)",
          float(r2.start("big-1") is None and r2.level == "error" and "GB free" in r2.message), 1.0, 0)

    print("the export when a recording ends")
    r2.settings({"limit_gb": None, "export": "h5"})
    proc = r2.start("auto-1")
    await r2.watch_start(proc, str(rec_dir), "auto-1")
    check("the export chosen is kept for the recorder (1 = h5)", float(r2.state()["exports"].get(str(proc.pid)) == "h5"),
          1.0, 0)
    proc.wait(10)  # the stand-in has ended; its recording's files are written here as the recorder would leave them
    sidecar(rec_dir, "auto-1", "input", 4800)
    (rec_dir / "auto-1_input.blocks").write_bytes(bytes(32))
    await r2.export_ended()
    check("when the recorder has ended the gateway writes the HDF5 file (1 = auto-1_input.h5)",
          float((rec_dir / "auto-1_input.h5").exists()), 1.0, 0)
    check("and forgets the recorder (watched recorders)", len(r2.watch), 0, 0)
    import h5py
    with h5py.File(rec_dir / "auto-1_input.h5", "r") as f:
        check("HDF5: the samples' shape, frames x channels (1 = 4800 x 2)", float(f["samples"].shape == (4800, 2)), 1.0, 0)
        check("HDF5: one block record from the 32-byte file", len(f["blocks"]), 1, 0)
        check("HDF5: the sample rate (Hz)", float(f["samples"].attrs["sample_rate"]), 48000.0, 0)


def main():
    with tempfile.TemporaryDirectory(prefix="scm-recordings-") as d:
        asyncio.run(run(Path(d)))
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
