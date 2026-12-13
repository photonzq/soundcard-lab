"""How fast the E2x2's two streams actually advance: starts the engine on the interface in exclusive mode, waits 3 s,
then over --seconds reads each stream's write count, the engine's measured rate and ALSA's hardware pointer of both
PCMs (/proc/asound/<card>/pcm0p and pcm0c, sub0/status) against the monotonic clock, and prints frames per second of
each against the nominal rate.

    python e2x2_rate_probe.py --frontend DIR --engine PATH [--seconds 15] [--rate 192000] [--card E2x2]"""
import argparse
import shlex
import subprocess
import sys
import time
from pathlib import Path


def hw_ptr(path):
    try:
        text = Path(path).read_text()
    except OSError:
        return None
    for line in text.splitlines():
        if line.strip().startswith("hw_ptr"):
            return int(line.split(":")[1])
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frontend", required=True)
    ap.add_argument("--engine", required=True)
    ap.add_argument("--seconds", type=float, default=15.0)
    ap.add_argument("--rate", type=int, default=192000)
    ap.add_argument("--card", default="E2x2")
    ap.add_argument("--extra", default="", help="more engine options, such as --no-render")
    args = ap.parse_args()
    sys.path.insert(0, args.frontend)
    from scm_client.engine import Engine, EngineGone
    try:
        Engine("rate-probe-check").connect()
        print("an engine already runs; not started")
        return 2
    except (EngineGone, FileNotFoundError, ValueError, OSError):
        pass
    eng = subprocess.Popen([args.engine] + shlex.split(
        f"--capture-device {args.card} --render-device {args.card} --rate {args.rate} {args.extra}"),
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    e = None
    t0 = time.monotonic()
    while time.monotonic() - t0 < 15 and e is None:
        try:
            e = Engine("rate-probe").connect()
        except (EngineGone, FileNotFoundError, ValueError, OSError):
            time.sleep(0.2)
    try:
        time.sleep(3.0)
        cardp = Path(f"/proc/asound/{args.card}")

        def sample():
            st = e.state()
            s = {int(x["direction"]): x for x in st["streams"] if int(x["in_use"])}
            g = lambda d, f, z: (int(s[d][f]) if f == "write_count" else float(s[d][f])) if d in s else z
            return (time.monotonic(), g(0, "write_count", None), g(1, "write_count", None),
                    g(0, "measured_rate_hz", 0.0), g(1, "measured_rate_hz", 0.0),
                    hw_ptr(cardp / "pcm0c/sub0/status"), hw_ptr(cardp / "pcm0p/sub0/status"))

        a = sample()
        time.sleep(args.seconds)
        b = sample()
        dt = b[0] - a[0]
        for name, i, j in (("capture write count", 1, None), ("render write count", 2, None),
                           ("ALSA capture hw_ptr", 5, None), ("ALSA playback hw_ptr", 6, None)):
            if a[i] is None or b[i] is None:
                print(f"{name}: not available")
                continue
            r = (b[i] - a[i]) / dt
            print(f"{name}: {r:10.1f} frames/s = {100 * r / args.rate:6.2f} % of {args.rate} Hz over {dt:.2f} s")
        print(f"engine's measured rate: capture {b[3]:.1f} Hz, render {b[4]:.1f} Hz")
    finally:
        try:
            from scm_client import layout as L
            e.command(L.CMD_SHUTDOWN)
            e.close()
            eng.wait(10)
        except Exception:
            eng.terminate()
    return 0


if __name__ == "__main__":
    sys.exit(main())
