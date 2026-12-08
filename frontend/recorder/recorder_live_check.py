"""Live check of the recorder with sound: starts the engine (shared input and output), plays a 1 kHz tone at -20 dBFS
through the speakers, and runs record.py as a process of its own, first for a fixed length of input and output with
half a second before its start, then without a length until `record.py --stop PID` ends it, then of the input while
the input is reopened (which must end the recording as "stream reopened"). Checks the files: the
frame count, the output's tone against the tone set (amplitude and frequency fitted over the steady part), the tone
in the input above its noise, the sidecars, and the WAV export.

    python frontend/recorder/recorder_live_check.py [--seconds 3] [--dbfs -20]

The engine executable comes from SCM_ENGINE_BIN or the build folder the end-to-end check uses. Only one engine can run
on a computer at a time (its directory name is fixed), so do not run this while another check or engine runs."""
import argparse
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / "checks"))
from end_to_end_check import engine_bin  # noqa: E402
from recorder import export as X  # noqa: E402
from recorder.record import REGISTRY  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402

FAILS = []


def check(name, value, reference, tolerance):
    err = abs(float(value) - float(reference))
    ok = err <= tolerance
    if not ok:
        FAILS.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {float(value):.6g}, reference {float(reference):.6g}, "
          f"error {err:.3g}, tolerance {tolerance:.3g}")


def check_at_least(name, value, minimum):
    ok = value >= minimum
    if not ok:
        FAILS.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.4g}, at least {minimum:.4g}")


def engines_running():
    """Process numbers of every engine.exe that runs now, whoever started it: the engine's directory name is fixed,
    so a second engine would take the directory from the first and disturb another session's checks."""
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq engine.exe", "/FO", "CSV", "/NH"], capture_output=True,
                         text=True).stdout
    return [int(row.split('","')[1]) for row in out.splitlines() if row.lower().startswith('"engine.exe"')]


def load(base):
    side = json.loads(base.with_name(base.name + ".json").read_text(encoding="utf-8"))
    d = np.fromfile(base.with_name(base.name + ".f32"), dtype="<f4").reshape(-1, int(side["channels"]))
    b = np.fromfile(base.with_name(base.name + ".blocks"), dtype=L.BLOCK_RECORD)
    return side, d, b


def fit_tone(x, rate, f0):
    """Least-squares fit of a + b cos + c sin at frequency f near f0 (refined by a parabola on the fitted power):
    returns the peak amplitude and the frequency."""
    t = np.arange(len(x)) / rate

    def amp(f):
        m = np.stack([np.ones_like(t), np.cos(2 * np.pi * f * t), np.sin(2 * np.pi * f * t)], axis=1)
        c = np.linalg.lstsq(m, x, rcond=None)[0]
        return np.hypot(c[1], c[2])

    fs = f0 + np.linspace(-0.05, 0.05, 11)
    a = np.array([amp(f) for f in fs])
    k = int(np.argmax(a))
    k = min(max(k, 1), len(fs) - 2)
    y0, y1, y2 = a[k - 1] ** 2, a[k] ** 2, a[k + 1] ** 2
    d = 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2) if (y0 - 2 * y1 + y2) != 0 else 0.0
    f = fs[k] + d * (fs[1] - fs[0])
    return amp(f), f


def tone_snr_db(x, rate, f0):
    """Peak bin at f0 over the median bin of a Hann-windowed spectrum, in dB."""
    w = np.hanning(len(x))
    p = np.abs(np.fft.rfft((x - x.mean()) * w)) ** 2
    f = np.fft.rfftfreq(len(x), 1 / rate)
    k = int(np.argmin(np.abs(f - f0)))
    return 10 * np.log10(p[k - 2:k + 3].max() / np.median(p))


def recorder(args, out):
    return subprocess.Popen([sys.executable, str(HERE / "record.py")] + args, stdout=out, stderr=subprocess.STDOUT)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=3.0)
    ap.add_argument("--dbfs", type=float, default=-20.0)
    ap.add_argument("--freq", type=float, default=1000.0)
    a = ap.parse_args()
    others = engines_running()
    if others:
        raise SystemExit(f"an engine runs already (process {', '.join(map(str, others))}): wait until it has stopped")
    bindir = engine_bin()
    work = Path(tempfile.mkdtemp(prefix="scm-rec-"))
    print(f"engine {bindir / 'engine.exe'}; files in {work}")
    elog = open(work / "engine.txt", "w")
    rlog = open(work / "record.txt", "w")
    eng = subprocess.Popen([str(bindir / "engine.exe"), "--capture-shared", "--render-shared"], stdout=elog,
                           stderr=subprocess.STDOUT)
    e = None
    try:
        t0 = time.monotonic()
        while True:
            pid = None
            try:
                e = Engine("recorder-check").connect()
                pid = e.pid
                if pid == eng.pid:
                    break
                e.close()
                e = None
            except EngineGone:
                pass
            if eng.poll() is not None or time.monotonic() - t0 > 10:
                raise RuntimeError(f"the engine did not start; see {work / 'engine.txt'}")
            time.sleep(0.2)
        amp = 10 ** (a.dbfs / 20)
        r = e.command(L.CMD_TONE_SET, target=0, args=(a.freq, amp), iargs=(0,))
        tone_index = int(r["results"][0])
        print(f"tone at {a.freq} Hz, {a.dbfs} dBFS from output index {tone_index}: {r['reply']}")
        time.sleep(1.0)  # half a second before the recording's start must hold the tone already

        print("a recording of fixed length, with half a second before its start")
        p = recorder(["--streams", "input,output", "--seconds", str(a.seconds), "--pre", "0.5", "--dir", str(work),
                      "--name", "fixed"], rlog)
        p.wait(a.seconds + 30)
        check("recorder's exit code", p.returncode, 0, 0)
        for stream in ("input", "output"):
            side, d, b = load(work / f"fixed_{stream}")
            rate = int(side["sample_rate"])
            check(f"{stream}: frames", len(d), round(a.seconds * rate), 0)
            check(f"{stream}: frames missed", side["frames_missed"], 0, 0)
            check(f"{stream}: ended complete (0: yes)", int(side["ended"] != "complete"), 0, 0)
            check(f"{stream}: half a second before the start (s)", side["stream"]["pre_seconds"], 0.5, 1.0 / rate)
            fi = b["first_index"].astype(np.int64)
            check(f"{stream}: block records cover the first frame (0: yes)", int(fi[0] > side["first_index"]), 0, 0)
            first_qpc = None
            k = np.nonzero((fi <= side["first_index"]) & (fi + b["frames"].astype(np.int64) > side["first_index"]))[0]
            if len(k):
                first_qpc = int(b["qpc_100ns"][k[0]])
            print(f"  {stream}: first index {side['first_index']}, its packet's time {first_qpc} x 100 ns, "
                  f"device {side['stream']['device']!r}, {side['stream']['share_mode']}")
            if stream == "output":
                skip = max(0, tone_index + rate // 10 - side["first_index"])  # past the tone's ramp
                steady = d[skip:, 0].astype(np.float64)
                fa, ff = fit_tone(steady, rate, a.freq)
                check("output: tone's peak amplitude (FS)", fa, amp, 1e-4)
                check("output: tone's frequency (Hz)", ff, a.freq, 1e-3)
            else:
                for ch in range(d.shape[1]):
                    check_at_least(f"input channel {ch}: tone over the median bin (dB)",
                                   tone_snr_db(d[:, ch].astype(np.float64), rate, a.freq), 20.0)
            out, fmt, frames = X.export(work / f"fixed_{stream}.json")
            try:
                from scipy.io import wavfile
                wr, w = wavfile.read(out)
                check(f"{stream}: WAV export, largest difference", np.abs(w - d).max(), 0, 0)
            except ImportError:
                print("  (scipy not available; WAV read-back skipped)")

        print("a recording without a length, stopped by record.py --stop")
        p = recorder(["--streams", "output", "--dir", str(work), "--name", "open"], rlog)
        time.sleep(2.0)
        s = subprocess.run([sys.executable, str(HERE / "record.py"), "--stop", str(p.pid)], capture_output=True,
                           text=True)
        print(f"  {s.stdout.strip()}")
        p.wait(30)
        side, d, b = load(work / "open_output")
        check("open recording: ended by the stop event (0: yes)", int(side["ended"] != "stopped"), 0, 0)
        check_at_least("open recording: seconds recorded", len(d) / side["sample_rate"], 1.0)
        check("open recording: frames missed", side["frames_missed"], 0, 0)
        check("open recording: its status file left the registry (0: yes)",
              int((REGISTRY / f"{p.pid}.json").exists()), 0, 0)

        print("a recording of the input while the input is reopened (a new stream generation)")
        p = recorder(["--streams", "input", "--dir", str(work), "--name", "reopen"], rlog)
        time.sleep(2.0)
        r = e.command(L.CMD_INPUT_REOPEN, target=0, iargs=(0,), timeout=10.0)
        print(f"  input reopened: {r['reply']}")
        p.wait(30)
        side, d, b = load(work / "reopen_input")
        check("reopen: the recording ended with the old stream (0: yes)", int(side["ended"] != "stream reopened"), 0, 0)
        check_at_least("reopen: seconds recorded", len(d) / side["sample_rate"], 1.0)
        e.command(L.CMD_TONE_OFF, target=0)
    finally:
        try:
            if e is None:
                e = Engine("recorder-check-stop").connect()
            print(f"engine: {e.command(L.CMD_SHUTDOWN)['reply']}")
            e.close()
            eng.wait(10)
        except Exception as ex:
            print(f"engine did not stop by command ({ex}); terminating it")
            eng.terminate()
        elog.close()
        rlog.close()
    print((work / "record.txt").read_text(encoding="utf-8", errors="replace"))
    print("all checks passed" if not FAILS else f"{len(FAILS)} checks failed: {FAILS}")
    print(f"files in {work}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
