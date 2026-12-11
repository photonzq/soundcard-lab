"""Windows' volume settings in the engine's stream status (interfaces.md, Section 22.1), live: starts the engine on the
default input and output in shared mode, waits for two of its once-a-second readings, and prints and checks each
stream's volume fields. Nothing is played (the output stays silent). Each check prints its value and reference.

    python frontend/checks/volume_live_check.py [path to the engine's build folder]"""
import subprocess
import sys
import time
from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import page_render_check as prc  # noqa: E402
from scm_client import programs  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402

FAILED = []


def check(name, ok, detail=""):
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}{': ' + detail if detail else ''}")


def main():
    bindir = Path(sys.argv[1]) if len(sys.argv) > 1 else prc.engine_bin()
    eng = subprocess.Popen([str(bindir / programs.ENGINE), "--capture-shared", "--render-shared"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    try:
        t0 = time.monotonic()
        e = None
        while e is None:
            try:
                e = Engine("volume-check").connect()
            except EngineGone:
                if eng.poll() is not None or time.monotonic() - t0 > 10:
                    raise RuntimeError("the engine did not start")
                time.sleep(0.2)
        time.sleep(2.5)  # two or more readings, once a second
        st = e.state()
        streams = [s for s in st["streams"] if int(s["in_use"])]
        check("two streams open (input and output)", len(streams) == 2, str(len(streams)))
        for s in streams:
            d = "input" if int(s["direction"]) == 0 else "output"
            print(f"  {d}: known {int(s['volume_known'])}, mute {int(s['volume_mute'])}, level "
                  f"{float(s['volume_db']):.2f} dB, scalar {float(s['volume_scalar']):.3f}, hardware "
                  f"{int(s['volume_hardware'])}, changes {int(s['volume_changes'])}")
            check(f"{d}: the volume was read", int(s["volume_known"]) == 1)
            check(f"{d}: the scalar lies in 0 to 1", 0.0 <= float(s["volume_scalar"]) <= 1.0,
                  f"{float(s['volume_scalar']):.3f}")
            # an input's level can be a gain above 0 dB (a built-in microphone read +16.25 dB at 0.875), so only a
            # finite number is asked for
            check(f"{d}: a finite level in dB", abs(float(s["volume_db"])) < 200.0, f"{float(s['volume_db']):.2f} dB")
        e.command(L.CMD_SHUTDOWN)
        e.close()
        eng.wait(10)
    finally:
        if eng.poll() is None:
            eng.terminate()
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
