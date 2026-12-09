"""Live check of the FRA beside other signals (notes/framework/interfaces.md, Section 8.5), against the engine directly
(no gateway, no browser). It starts its own engine (both streams in shared mode) and refuses to start while another
engine runs. On output 2 alone it plays a 20 Hz tone above the level limit, so that output 2 is held at the limit
throughout; then it starts a stepped frequency response on output 1 (eight points, 300 Hz to 5 kHz, -24 dBFS, from the
speakers to input 1), which the engine used to refuse while anything played; while the response is measured it starts a
second tone on output 2, which used to be refused too. It checks that both are accepted and that the measurement does
not fail on the clipping of output 2, which is not one of its outputs. Whether the response completes depends on the
path from the speakers to the microphone; the check reports the outcome and its message. About ten seconds of sound,
mostly the 20 Hz tone, which laptop speakers barely play. At the end the engine is stopped with SHUTDOWN.

    python frontend/checks/fra_parallel_check.py [--alone]

With --alone the same measurement runs with nothing else playing, as a control for its outcome."""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402

FAILED = []
FRA_STATES = ("idle", "aligning", "measuring", "complete", "cancelled", "failed", "analyzing")


def check(name, value, reference, tolerance):
    err = abs(value - reference)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value}, reference {reference}, error {err}, tolerance {tolerance}")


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


def packed_outputs(mask):
    """The FRA's output argument: the mask in bits 32 to 63 and its lowest output in the low bits (Section 5)."""
    lowest = (mask & -mask).bit_length() - 1
    v = (mask << 32) | lowest
    return v - (1 << 64) if v >= 1 << 63 else v


def run(eng, alone):
    if alone:
        print("control: the measurement with nothing else playing")
    else:
        print("output 2 held at the level limit")
    if not alone:
        r = eng.command(L.CMD_TONE_SET, target=0, args=(20.0, 0.9), iargs=(2,))  # 0.9 FS against the -6 dBFS limit
        check("tone 1 at 20 Hz, 0.9 FS on output 2 accepted (result code)", r["result_code"], 0, 0)
        time.sleep(0.6)

    print("stepped frequency response on output 1")
    args = (300.0, 5000.0, -24.0, 0.05, 0.12, 0.0)  # low, high, level (dBFS), settle (s), dwell (s), normalize
    iargs = (8, packed_outputs(1), 0, -1)  # points, outputs, response input 1, no reference input
    r = eng.command(L.CMD_FRA_START, args=args, iargs=iargs, timeout=10.0)
    check(f"FRA started while tone 1 plays (result code; reply '{r['reply']}')", r["result_code"], 0, 0)
    if r["result_code"] != 0:
        return
    time.sleep(0.3)
    if not alone:
        r2 = eng.command(L.CMD_TONE_SET, target=1, args=(25.0, 0.2), iargs=(2,))
        check(f"tone 2 started during the measurement (result code; reply '{r2['reply']}')", r2["result_code"], 0, 0)
    t0, phase, msg = time.monotonic(), "aligning", ""
    while time.monotonic() - t0 < 60:
        s = eng.command(L.CMD_FRA_STATUS)
        phase, msg = FRA_STATES[int(s["results"][1])], s["reply"]
        if phase in ("complete", "failed", "cancelled"):
            break
        time.sleep(0.2)
    print(f"  measurement ended: {phase} ({msg})")
    check("the measurement ended within 60 s (1 = yes)", 1 if phase in ("complete", "failed", "cancelled") else 0, 1, 0)
    limited = phase == "failed" and ("level limit" in msg or "limited" in msg)
    check("not failed by the clipping of output 2, which it does not drive (1 = right)", 0 if limited else 1, 1, 0)
    for tone in (0, 1):
        eng.command(L.CMD_TONE_OFF, target=tone)


def main():
    if engines_running():
        print("another engine is running: this check starts its own engine and would collide with it; not started")
        return 2
    bindir = engine_bin()
    logdir = Path(tempfile.mkdtemp(prefix="scm-fra-parallel-"))
    print(f"engine {bindir / 'engine.exe'}; logs in {logdir}")
    elog = open(logdir / "engine.txt", "w")
    proc = subprocess.Popen([str(bindir / "engine.exe"), "--capture-shared", "--render-shared"], stdout=elog,
                            stderr=subprocess.STDOUT)
    try:
        t0 = time.monotonic()
        while True:
            try:
                eng = Engine("fra-parallel-check").connect()
                if eng.pid == proc.pid:
                    break
                eng.close()
            except EngineGone:
                pass
            if proc.poll() is not None or time.monotonic() - t0 > 10:
                raise RuntimeError(f"the engine did not start; see {logdir / 'engine.txt'}")
            time.sleep(0.2)
        time.sleep(1.0)  # the streams settle
        try:
            run(eng, "--alone" in sys.argv)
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
