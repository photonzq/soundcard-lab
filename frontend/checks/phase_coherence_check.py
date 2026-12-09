"""Live check of phases counted from output frame 0 (notes/framework/interfaces.md, Section 8.6), against the engine
directly, read back from the output ring (what the engine gives the output device). It starts its own engine (both
streams in shared mode) and refuses to start while another engine runs. It starts tone 1 (the engine's tone 0) at
1 kHz, phase 0, on output 1, and 0.37 s later tone 2 (the engine's tone 1) at 1 kHz, phase 90 degrees, on output 2;
then it reads 0.2 s of the output ring and measures each channel's phase against the frame count (the phase of
sum x[n] e^(-i 2 pi f n / fs) over the absolute frame numbers n). It checks each phase against the one asked for and
their difference, changes tone 2's phase to 180 degrees and checks again, and restarts tone 1 and checks that it
returns to phase 0. The tones play at -50 dBFS for about three seconds. At the end the engine is stopped with SHUTDOWN.

    python frontend/checks/phase_coherence_check.py"""
import math
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone, StreamMapping  # noqa: E402
from scm_client.reader import copy_range  # noqa: E402

FAILED = []
F = 1000.0
A = 10.0 ** (-50.0 / 20.0)


def check(name, value, reference, tolerance):
    err = abs(value - reference)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.6g}, reference {reference:.6g}, error {err:.3g}, "
          f"tolerance {tolerance:.3g}")


def engine_bin():
    env = os.environ.get("SCM_ENGINE_BIN")
    if env:
        return Path(env)
    root = Path(os.environ.get("LOCALAPPDATA", "")) / "soundcard-engine-build"
    for name in ("msvc-release", "msvc-debug", "msvc-asan"):
        if (root / name / "engine.exe").is_file():
            return root / name
    raise FileNotFoundError("engine.exe not found; set SCM_ENGINE_BIN to the build directory")


def engines_running():
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq engine.exe", "/FO", "CSV", "/NH"], capture_output=True,
                         text=True).stdout
    return out.count("engine.exe")


def output_mapping(eng):
    st = eng.state()
    for i in range(int(st["stream_count"])):
        s = st["streams"][i]
        if int(s["in_use"]) and int(s["direction"]) == 1:
            return StreamMapping(bytes(s["stream_mapping"]).split(b"\0", 1)[0].decode())
    raise RuntimeError("the engine has no output stream")


def phases(sm, seconds=0.2):
    """Each channel's phase (degrees, 0 to 360) of a sine of frequency F against the absolute frame count."""
    end = sm.write_count()
    n = int(seconds * sm.rate)
    first = end - n
    data = copy_range(sm, first, end)
    if data is None:
        raise RuntimeError("the output ring could not be read")
    idx = np.arange(first, end, dtype=np.float64)
    w = np.exp(-2j * np.pi * F * idx / sm.rate)
    out = []
    for c in range(data.shape[1]):
        z = np.sum(data[:, c] * w)  # x = A sin(phi + 2 pi f n / fs): z ~ (A n / 2) e^(i (phi - pi/2))
        out.append((math.degrees(np.angle(z)) + 90.0) % 360.0)
    return out


def ang(a, b):
    """a - b in degrees, wrapped to -180 .. 180."""
    return (a - b + 180.0) % 360.0 - 180.0


def run(eng):
    sm = output_mapping(eng)
    eng.command(L.CMD_TONE_SET, target=0, args=(F, A, 0.0), iargs=(1,))
    time.sleep(0.37)
    eng.command(L.CMD_TONE_SET, target=1, args=(F, A, math.radians(90.0)), iargs=(2,))
    time.sleep(0.6)
    p = phases(sm)
    print(f"  phases measured: output 1 {p[0]:.3f} degrees, output 2 {p[1]:.3f} degrees")
    check("output 1: tone 1's phase against the frame count (degrees from 0)", ang(p[0], 0.0), 0.0, 0.05)
    check("output 2: tone 2's phase against the frame count (degrees from 90)", ang(p[1], 90.0), 0.0, 0.05)
    check("their difference (degrees from 90, on the circle)", ang(ang(p[1], p[0]), 90.0), 0.0, 0.05)
    eng.command(L.CMD_TONE_SET, target=1, args=(F, A, math.radians(180.0)), iargs=(2,))
    time.sleep(0.6)
    p = phases(sm)
    check("tone 2 set to 180 degrees: difference (degrees from 180, on the circle)", ang(ang(p[1], p[0]), 180.0), 0.0, 0.05)
    eng.command(L.CMD_TONE_OFF, target=0)
    time.sleep(0.43)
    eng.command(L.CMD_TONE_SET, target=0, args=(F, A, 0.0), iargs=(1,))
    time.sleep(0.6)
    p = phases(sm)
    check("tone 1 stopped and started again: its phase (degrees from 0)", ang(p[0], 0.0), 0.0, 0.05)
    check("and the difference again (degrees from 180, on the circle)", ang(ang(p[1], p[0]), 180.0), 0.0, 0.05)
    for t in (0, 1):
        eng.command(L.CMD_TONE_OFF, target=t)
    sm.close()


def main():
    if engines_running():
        print("another engine is running: this check starts its own engine and would collide with it; not started")
        return 2
    bindir = engine_bin()
    logdir = Path(tempfile.mkdtemp(prefix="scm-phase-"))
    print(f"engine {bindir / 'engine.exe'}; logs in {logdir}")
    elog = open(logdir / "engine.txt", "w")
    proc = subprocess.Popen([str(bindir / "engine.exe"), "--capture-shared", "--render-shared"], stdout=elog,
                            stderr=subprocess.STDOUT)
    try:
        t0 = time.monotonic()
        while True:
            try:
                eng = Engine("phase-coherence-check").connect()
                if eng.pid == proc.pid:
                    break
                eng.close()
            except EngineGone:
                pass
            if proc.poll() is not None or time.monotonic() - t0 > 10:
                raise RuntimeError(f"the engine did not start; see {logdir / 'engine.txt'}")
            time.sleep(0.2)
        time.sleep(0.5)
        try:
            run(eng)
        finally:
            try:
                eng.command(L.CMD_SHUTDOWN)
            except Exception:
                pass
            eng.close()
        proc.wait(10)
    finally:
        if proc.poll() is None:
            proc.terminate()
        elog.close()
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}; logs in {logdir}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
