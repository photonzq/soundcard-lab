"""Check of recording_guide.md with sound: records the input and the output while white noise (rms 0.05 of full scale,
Gaussian) plays for 2 s, then runs the guide's Python blocks, taken from the guide's text, on the files (the HDF5
block on an HDF5 export made first with scm_client.datafiles.export_hdf5, where h5py is installed). It then
measures the offset Delta between the streams by cross-correlating the input with the output frame by frame, as a
loopback measurement does, and compares it with the offset Delta_t that the time stamps alone give (Eq. (5) of the
guide): the difference is the path delay tau that the device positions leave out. Last, it looks at Delta_t over the
recording for jitter and drift.

    python frontend/recorder/guide_check.py              (records, then checks)
    python frontend/recorder/guide_check.py --files DIR  (checks a recording made earlier, guide_*.* in DIR)

Recording starts the engine with shared input and output, like recorder_live_check.py, so it must not run while
another engine runs. The numbers it prints are the ones Section 8 of the guide quotes.

Noise, not a tone, is used because the built-in speakers' processing mutes roughly the first 40 ms of a sound that
follows silence: a tone's onset then reaches the microphones late, while a correlation over 2 s of noise is not
affected by the part that is missing."""
import argparse
import contextlib
import io
import re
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
from recorder.record import REGISTRY  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client import datafiles as DF  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402

GUIDE = HERE / "recording_guide.md"
EXAMPLE = "rec-20261208-101500"
NOISE_RMS, NOISE_S = 0.05, 2.0
WHITE_GAUSSIAN = 3 + 256 * 1  # code 40: kind 3 (white noise), sub-kind 1 (Gaussian)
FAILS = []


def verdict(name, ok, text):
    if not ok:
        FAILS.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: {text}")


def guide_blocks():
    return re.findall(r"```python\n(.*?)```", GUIDE.read_text(encoding="utf-8"), flags=re.S)


def engines_running():
    """Process numbers of every engine.exe that runs now, whoever started it: the engine's directory name is fixed,
    so a second engine would take the directory from the first and disturb another session's checks."""
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq engine.exe", "/FO", "CSV", "/NH"], capture_output=True,
                         text=True).stdout
    return [int(row.split('","')[1]) for row in out.splitlines() if row.lower().startswith('"engine.exe"')]


def lag_of_best_match(a, b, max_lag):
    """The lag L (frames, refined by a parabola) of the largest cross-correlation c[L] = sum_k a[k + L] b[k], for
    |L| <= max_lag, and the peak's height over the largest |c| more than 5 ms (at 48 kHz, 240 frames) away from it."""
    a = a - a.mean()
    b = b - b.mean()
    n = 1 << int(np.ceil(np.log2(len(a) + len(b))))
    c = np.fft.irfft(np.fft.rfft(a, n) * np.conj(np.fft.rfft(b, n)), n)
    lags = np.arange(-max_lag, max_lag + 1)
    cl = c[lags % n]
    i = int(np.argmax(cl))
    d = 0.0
    if 0 < i < len(cl) - 1:
        y0, y1, y2 = cl[i - 1], cl[i], cl[i + 1]
        d = 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2)
    far = np.abs(lags - lags[i]) > 240
    return lags[i] + d, cl[i] / np.max(np.abs(cl[far]))


def record(work):
    others = engines_running()
    if others:
        raise SystemExit(f"an engine runs already (process {', '.join(map(str, others))}): wait until it has stopped")
    bindir = engine_bin()
    print(f"engine {bindir / 'engine.exe'}; files in {work}")
    elog = open(work / "engine.txt", "w")
    rlog = open(work / "record.txt", "w")
    eng = subprocess.Popen([str(bindir / "engine.exe"), "--capture-shared", "--render-shared"], stdout=elog,
                           stderr=subprocess.STDOUT)
    e = None
    try:
        t0 = time.monotonic()
        while True:
            try:
                e = Engine("guide-check").connect()
                if e.pid == eng.pid:
                    break
                e.close()
                e = None
            except EngineGone:
                pass
            if eng.poll() is not None or time.monotonic() - t0 > 10:
                raise RuntimeError(f"the engine did not start; see {work / 'engine.txt'}")
            time.sleep(0.2)
        time.sleep(0.5)
        p = subprocess.Popen([sys.executable, str(HERE / "record.py"), "--streams", "input,output", "--dir", str(work),
                              "--name", "guide"], stdout=rlog, stderr=subprocess.STDOUT)
        t0 = time.monotonic()
        while not (REGISTRY / f"{p.pid}.json").exists() and time.monotonic() - t0 < 10:
            time.sleep(0.05)
        time.sleep(1.0)
        r = e.command(L.CMD_SOURCE_SET, target=0, args=(0.0, NOISE_RMS, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
                      iargs=(WHITE_GAUSSIAN, 0, 1, 0))
        print(f"white noise, rms {NOISE_RMS} FS: {r['reply']}")
        time.sleep(NOISE_S)
        e.command(L.CMD_SOURCE_OFF, target=0)
        time.sleep(0.5)
        subprocess.run([sys.executable, str(HERE / "record.py"), "--stop", str(p.pid)], capture_output=True)
        p.wait(30)
    finally:
        try:
            if e is None:
                e = Engine("guide-check-stop").connect()
            e.command(L.CMD_SHUTDOWN)
            e.close()
            eng.wait(10)
        except Exception as ex:
            print(f"engine did not stop by command ({ex}); terminating it")
            eng.terminate()
        elog.close()
        rlog.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--files", default=None, help="check the recording guide_*.* in this folder instead of recording")
    a = ap.parse_args()
    if a.files:
        work = Path(a.files)
        print(f"files in {work}")
    else:
        work = Path(tempfile.mkdtemp(prefix="scm-guide-"))
        record(work)

    print("the guide's Python blocks, run on the recording")
    h5 = None
    if DF.h5py is not None:  # the HDF5 block reads an export, made here as the gateway would make it
        h5, _, h5_frames = DF.export_hdf5(str(work / "guide_input.json"))
        print(f"  HDF5 export {Path(h5).name}: {h5_frames} frames")
    ns = {}
    blocks = guide_blocks()
    run = 0
    for k, code in enumerate(blocks):
        if "h5py" in code and h5 is None:
            print(f"  block {k + 1} skipped: h5py is not installed")
            continue
        code = code.replace(f'"{EXAMPLE}_input.json"', repr(str(work / "guide_input.json")))
        code = code.replace(f'"{EXAMPLE}_output.json"', repr(str(work / "guide_output.json")))
        if h5 is not None:
            code = code.replace(f'"{EXAMPLE}_input.h5"', repr(str(h5)))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            exec(compile(code, f"guide block {k + 1}", "exec"), ns)
        run += 1
        for line in out.getvalue().splitlines():
            print(f"  block {k + 1} prints: {line}")
    verdict("guide blocks", len(blocks) == 5 and run == (5 if h5 is not None else 4),
            f"{len(blocks)} found, {run} run; 5 expected, all run where h5py is installed")
    missing = int(np.count_nonzero(~ns["ok"]))
    verdict("input frames without data", missing == 0, f"{missing}, 0 expected")
    if h5 is not None:
        same = np.array_equal(ns["first_second"], np.asarray(ns["x"][:len(ns["first_second"])]))
        verdict("HDF5 samples equal the raw file's", same, "the first second compared frame by frame")
        verdict("HDF5 first index", ns["first_index_h5"] == ns["side"]["first_index"],
                f"{ns['first_index_h5']} against the sidecar's {ns['side']['first_index']}")
        verdict("HDF5 block records", len(ns["blocks_h5"]) == len(ns["blocks"]),
                f"{len(ns['blocks_h5'])} against {len(ns['blocks'])} in the .blocks file")

    print("the offset by correlation, the offset by the time stamps, and the path delay between them (Section 8)")
    side_in, side_out = ns["side_in"], ns["side_out"]
    x_in, x_out = ns["x_in"], ns["x_out"]
    rate = side_in["sample_rate"]
    delta_t = float(ns["delta_t"].mean())
    start_gap = side_in["first_index"] - side_out["first_index"]  # n_in0 - n_out0
    taus = []
    for ch in range(x_in.shape[1]):
        lag, clarity = lag_of_best_match(x_in[:, ch].astype(np.float64), x_out[:, 0].astype(np.float64),
                                         max_lag=int(0.5 * rate))
        delta = start_gap + lag  # n_in = n_out + Delta for an output frame and the input frame that captured it
        delta_guide = ns["measured_offset"](side_in, x_in, side_out, x_out, ch_in=ch)
        verdict(f"channel {ch}: the guide's measured_offset agrees", abs(delta_guide - delta) < 0.01,
                f"{delta_guide:.3f} against {delta:.3f} frames")
        tau = (delta - delta_t) / rate
        taus.append(tau)
        print(f"  input channel {ch}: Delta = {delta:.1f} frames by correlation (peak {clarity:.1f} times the largest "
              f"more than 5 ms away), Delta_t = {delta_t:.1f} frames, tau = (Delta - Delta_t) / f_s = "
              f"{tau * 1e3:.3f} ms")
        verdict(f"channel {ch}: clear correlation peak", clarity > 2.0, f"{clarity:.1f}, more than 2 expected")
        verdict(f"channel {ch}: causal delay", 0 < tau < 0.25, f"{tau * 1e3:.3f} ms, between 0 and 250 ms expected")
    spread = (max(taus) - min(taus)) * 1e3
    verdict("channels agree", spread < 1.0, f"delays differ by {spread:.3f} ms, less than 1 ms expected "
                                            f"(the microphones are centimetres apart)")
    # The offset from the time stamps alone over the frames where both recordings overlap: its spread is the time
    # stamps' jitter, and a trend is drift between the devices' clocks (or between each and the performance counter).
    dt = ns["delta_t"]
    ti = ns["t_in"][ns["inside"]]
    span = ti[-1] - ti[0]
    slope = np.polyfit(ti - ti[0], dt, 1)[0]
    print(f"  Delta_t over {span:.2f} s of overlap: mean {dt.mean():.2f} frames, spread {np.ptp(dt):.2f} frames, "
          f"trend {slope:+.3f} frames/s ({slope / rate * 1e6:+.2f} ppm)")
    verdict("Delta_t spread over the overlap", np.ptp(dt) <= 480.0,
            f"{np.ptp(dt):.3g} frames, at most 480 (one 10 ms packet) expected")
    print("all checks passed" if not FAILS else f"{len(FAILS)} checks failed: {FAILS}")
    print(f"files in {work}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
