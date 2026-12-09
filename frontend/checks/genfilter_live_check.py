"""Live check of the filter on each generator source (notes/framework/interfaces.md, Section 25.6), against the engine
directly, read back from the output ring (what the engine gives the output device). It starts its own engine (both
streams in shared mode) and refuses to start while another engine runs. One filter (a fourth-order Butterworth
high-pass at 200 Hz, a peaking section at 2 kHz, +6 dB, Q 1, and a 255-tap FIR from a wanted response) is designed by
the gateway's module (scm_client/genfilter.py) and loaded with codes 93 to 95 into the slot under test. Each case
plays for under a second at -30 dBFS on outputs 1 and 2, one case after another:

  1. Tone 2 (the engine's tone 1) at fs/48 through the filter: its complex amplitude against the frame count equals
     A H(f) (plan Eq. 87).
  2. Two identical pulse waves (duty 0.3) at fs/48, source 1 filtered on output 1 and source 2 unfiltered on output 2:
     each harmonic below 0.40 fs of the first is the second's times H(k f) (Eq. 88).
  3. Two identical periodic white noises (period 16384 frames), filtered and unfiltered: the filtered period equals
     the unfiltered one filtered circularly (Eq. 90), sample by sample, after aligning the two periods.
  4. Two identical white noises (same seed), filtered and unfiltered: the filtered output equals the unfiltered output
     run through the same sections and FIR offline, once the offline filter's own start has died away (Eq. 91).
  5. Code 43's results[2] has the bits of the filtered slots; code 96 removes them.

Each check prints its value, the reference, the error and the tolerance. At the end the engine is stopped with
SHUTDOWN.

    python frontend/checks/genfilter_live_check.py          (SCM_ENGINE_BIN: the folder of engine.exe)"""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from scipy import signal

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
from scm_client import genfilter as GF  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone, StreamMapping  # noqa: E402
from scm_client.reader import copy_range  # noqa: E402

FAILED = []
A = 10.0 ** (-30.0 / 20.0)
BLOCKS = [
    {"kind": "highpass", "type": "butterworth", "order": 4, "corner_hz": 200.0},
    {"kind": "peaking", "freq_hz": 2000.0, "q": 1.0, "gain_db": 6.0},
    {"kind": "response", "points": [[100.0, 0.0], [1000.0, -3.0], [10000.0, 3.0]], "taps": 255},
]
SEED = 12345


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


def ok(r, what):
    if int(r["result_code"]) != 0:
        raise RuntimeError(f"{what} refused: code {r['result_code']}, {r['reply']}")
    return r


def load_filter(eng, slot, d, number):
    """The gateway's load sequence: sections (code 93), taps in eights (94), apply (95)."""
    for k, row in enumerate(GF.rows(d)):
        ok(eng.command(L.CMD_GEN_FILTER_LOAD, target=slot, args=row, iargs=(k, number)), "code 93")
    for first, taps in GF.tap_groups(d):
        ok(eng.command(L.CMD_GEN_FILTER_TAPS, target=slot, args=taps, iargs=(first, number)), "code 94")
    ok(eng.command(L.CMD_GEN_FILTER_APPLY, target=slot, args=(d["fs"],),
                   iargs=(d["sections"], number, d["parallel"], d["length"])), "code 95")


def record(sm, n):
    """The newest n frames of the output ring: (index of the first, frames x channels)."""
    end = sm.write_count()
    data = copy_range(sm, end - n, end)
    if data is None:
        raise RuntimeError("the output ring could not be read")
    return end - n, data.astype(np.float64)


def source(eng, number, kind, sub, mask, args, iargs=()):
    a = list(args) + [0.0] * (8 - len(args))
    ia = [kind + 256 * sub, mask] + list(iargs)
    ok(eng.command(L.CMD_SOURCE_SET, target=number, args=tuple(a), iargs=tuple(ia)), f"source {number + 1}")


def offline(d, x):
    """The design's sections and FIR applied to x from zero state, as the streaming filter does."""
    y = signal.sosfilt(d["sos"], x) if len(d["sos"]) else x.copy()
    if len(d["par"]):
        y = sum(signal.sosfilt(row[None, :], y) for row in d["par"])
    if d["length"]:
        y = signal.lfilter(d["taps"], [1.0], y)
    return y


def run(eng):
    sm = output_mapping(eng)
    fs = sm.rate
    if sm.channels < 2:
        raise RuntimeError("the output has fewer than two channels")
    d = GF.design(BLOCKS, fs)
    if not d["ok"]:
        raise RuntimeError(f"the design was refused: {d['problems']}")
    print(f"  output: {fs} Hz, {sm.channels} channels; filter: {d['summary']}; {d['sections']} sections, "
          f"{d['length']} taps")
    f0 = fs / 48.0

    print("1. a filtered tone")
    load_filter(eng, GF.SLOTS["tone1"], d, 1)
    ok(eng.command(L.CMD_TONE_SET, target=1, args=(f0, A, 0.0), iargs=(1,)), "tone 2")
    time.sleep(0.7)
    first, x = record(sm, 48 * 200)  # 200 periods
    n = np.arange(first, first + len(x), dtype=np.float64)
    z = np.sum(x[:, 0] * np.exp(-2j * np.pi * f0 * n / fs)) * 2.0 / len(x) * 1j  # x = Re(c e^{i w n}) form: c = A H
    h = GF.response(d, [f0])[0]
    check("tone at fs/48: complex amplitude against A H(f), relative error", abs(z - A * h) / abs(A * h), 0.0, 1e-5)
    check("tone: output 2 silent (peak)", float(np.max(np.abs(x[:, 1]))), 0.0, 0.0)
    ok(eng.command(L.CMD_TONE_OFF, target=1), "tone off")
    time.sleep(0.3)

    print("2. a filtered pulse wave against the same wave unfiltered")
    load_filter(eng, GF.SLOTS["source0"], d, 2)
    for number, mask in ((0, 1), (1, 2)):
        source(eng, number, 5, 0, mask, (f0, A, 0.3, 0.0, 0.0, 0.0, 0.0, 0.0))
    time.sleep(0.7)
    first, x = record(sm, 48 * 200)
    X = np.fft.rfft(x, axis=0)
    period_bins = len(x) // 48
    worst, used = 0.0, 0
    ref = abs(X[period_bins, 1])
    for k in range(1, int(0.40 * fs / f0) + 1):
        b = k * period_bins
        if abs(X[b, 1]) < 1e-3 * ref:
            continue  # a zero of the pulse's spectrum (duty 0.3: every tenth harmonic)
        ratio = X[b, 0] / X[b, 1]
        worst = max(worst, abs(ratio - GF.response(d, [k * f0])[0]) / abs(GF.response(d, [k * f0])[0]))
        used += 1
    check(f"pulse: harmonics below 0.40 fs ({used}), filtered over unfiltered against H(k f), largest relative "
          f"error", worst, 0.0, 1e-5)
    for number in (0, 1):
        ok(eng.command(L.CMD_SOURCE_OFF, target=number), "source off")
    time.sleep(0.3)

    print("3. a filtered periodic noise against the same noise unfiltered")
    load_filter(eng, GF.SLOTS["source2"], d, 3)
    period = 16384
    for number, mask in ((2, 1), (3, 2)):
        source(eng, number, 8, 0, mask, (20.0, A, 0.0, 20000.0), (period, SEED))
    time.sleep(1.0)
    first, x = record(sm, period)
    y1, y2 = x[:period, 0], x[:period, 1]
    expect = np.fft.irfft(np.fft.rfft(y2) * GF.response(d, np.arange(period // 2 + 1) * fs / period), period)
    lag = int(np.argmax(np.fft.irfft(np.fft.rfft(y1) * np.conj(np.fft.rfft(expect)), period)))
    expect = np.roll(expect, lag)
    print(f"  the filtered period is aligned with the unfiltered one by a shift of {lag} frames")
    check("periodic noise: filtered period against the unfiltered one filtered circularly, largest error (FS)",
          float(np.max(np.abs(y1 - expect))), 0.0, 1e-7)
    for number in (2, 3):
        ok(eng.command(L.CMD_SOURCE_OFF, target=number), "source off")
    time.sleep(0.3)

    print("4. a filtered white noise against the same noise unfiltered, filtered offline")
    load_filter(eng, GF.SLOTS["source4"], d, 4)
    for number, mask in ((4, 1), (5, 2)):
        source(eng, number, 3, 0, mask, (0.0, A), (SEED,))
    time.sleep(0.8)
    first, x = record(sm, int(0.4 * fs))
    settle = int(0.1 * fs) + d["length"]
    y = offline(d, x[:, 1])
    err = float(np.max(np.abs(x[settle:, 0] - y[settle:])))
    check(f"white noise: streaming output against the offline filter after {settle} frames, largest error (FS)",
          err, 0.0, 1e-7)
    check("white noise: the filtered output is not the unfiltered one (rms of the difference, FS, at least)",
          min(float(np.std(x[:, 0] - x[:, 1])), 1e-3), 1e-3, 0.0)

    print("5. the status bits and switching the filters off")
    st = eng.command(L.CMD_SOURCE_STATUS)
    bits = int(st["results"][2])
    want = sum(1 << GF.SLOTS[s] for s in ("tone1", "source0", "source2", "source4"))
    check("code 43 results[2]: the four filtered slots", float(bits), float(want), 0.0)
    for s in ("tone1", "source0", "source2", "source4"):
        ok(eng.command(L.CMD_GEN_FILTER_OFF, target=GF.SLOTS[s]), "code 96")
    time.sleep(0.1)
    check("after code 96 on all four: no bits", float(int(eng.command(L.CMD_SOURCE_STATUS)["results"][2])), 0.0, 0.0)
    for number in (4, 5):
        ok(eng.command(L.CMD_SOURCE_OFF, target=number), "source off")
    time.sleep(0.3)
    sm.close()


def main():
    if engines_running():
        print("another engine is running: this check starts its own engine and would collide with it; not started")
        return 2
    bindir = engine_bin()
    logdir = Path(tempfile.mkdtemp(prefix="scm-genfilter-"))
    print(f"engine {bindir / 'engine.exe'}; logs in {logdir}")
    elog = open(logdir / "engine.txt", "w")
    proc = subprocess.Popen([str(bindir / "engine.exe"), "--capture-shared", "--render-shared"], stdout=elog,
                            stderr=subprocess.STDOUT)
    try:
        t0 = time.monotonic()
        while True:
            try:
                eng = Engine("genfilter-live-check").connect()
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
