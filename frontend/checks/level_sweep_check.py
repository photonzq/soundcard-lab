"""Checks of distortion against level (notes/framework/interfaces.md, Section 21) without the engine, the browser or
sound: the list of levels, the measurement of one block (a sine with a known third harmonic and known noise), and the
gateway's sweep driven through a stand-in for the engine and the input, whose device under test is y = g x - c x^3,
so that its THD at a peak input A is known exactly: (c A^2 / 4) / (g - 3 c A^2 / 4). Also the sweep's end at an input
that clips, by Cancel and by Stop output, the tone it restores, and what it refuses while it runs. Each check prints
its value, the reference, the error and the tolerance.

    python frontend/checks/level_sweep_check.py"""
import asyncio
import json
import math
import sys
from pathlib import Path

import numpy as np

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
import gateway  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client import levelsweep as LS  # noqa: E402

FAILED = []


def check(name, value, reference, tolerance):
    err = abs(value - reference)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value}, reference {reference}, error {err}, tolerance {tolerance}")


def db20(x):
    return 20.0 * math.log10(x)


print("1. The list of levels")
lv = LS.levels(-60.0, 0.0, 2.0)
check("levels from -60 to 0 dBFS in steps of 2 dB: count", len(lv), 31, 0)
check("first level (dBFS)", lv[0], -60.0, 0)
check("last level (dBFS)", lv[-1], 0.0, 1e-12)
check("from -60 to -1 in steps of 2: the last falls short of the stop (dBFS)", LS.levels(-60.0, -1.0, 2.0)[-1], -2.0,
      1e-12)
refused = 0
for args in ((-10.0, -20.0, 1.0), (-60.0, 0.0, 0.0), (-60.0, 3.0, 1.0), (-130.0, 0.0, 1.0), (math.nan, 0.0, 1.0)):
    try:
        LS.levels(*args)
    except ValueError:
        refused += 1
check("refused: start above stop, step 0, stop above 0 dBFS, over 121 levels, not a number", refused, 5, 0)

print("2. One block: a sine of -6.02 dBFS at 1 kHz with a third harmonic at -60 dBc and white noise, 0.5 s at 48 kHz")
fs, n, f0, amp, h3, sigma = 48000.0, 24000, 1000.0, 0.5, 1e-3, 1e-5
rng = np.random.default_rng(7)
t = np.arange(n) / fs
x = amp * np.sin(2 * math.pi * f0 * t) + h3 * amp * np.sin(2 * math.pi * 3 * f0 * t) + sigma * rng.standard_normal(n)
m = LS.measure_point(x, fs, f0, 20.0, 20000.0)
check("fundamental (dBFS)", m["level_dbfs"], db20(amp), 0.01)
check("THD (dB)", m["thd_db"], db20(h3), 0.01)
# THD+N: the harmonic's power and the noise in the band (20 Hz to 20 kHz of 0 to 24 kHz), over the fundamental's
p1 = amp ** 2 / 2
p_noise = sigma ** 2 * (20000.0 - 20.0) / (fs / 2)
ref = 10 * math.log10((p1 * h3 ** 2 + p_noise) / p1)
# the noise power of 12 000 bins scatters by about sqrt(1/12000) = 0.9 %, and THD+N carries the noise's share of it
check("THD+N (dB), the harmonic and the noise in the band", m["thdn_db"], ref, 0.05)
check("noise alone: no tone found, no point", float(LS.measure_point(sigma * rng.standard_normal(n), fs, f0, 20.0,
                                                                     20000.0) is None), 1.0, 0)
check("a tone elsewhere than asked: no point", float(LS.measure_point(x, fs, 1500.0, 20.0, 20000.0) is None), 1.0, 0)


# ---- the gateway's sweep through stand-ins ------------------------------------------------------------------------
class FakeStream:
    def __init__(self, rate, channels):
        self.rate, self.channels = rate, channels
        self.count = 10 ** 6

    def write_count(self):
        self.count += int(self.rate)  # a second of input arrives between two looks: the wait ends at once
        return self.count


def make_gateway(dut, clip_at=None):
    gw = gateway.Gateway(30.0)  # its loop is not started: no engine is looked for
    gw.engine = object()
    gw.stream = FakeStream(48000, 2)
    sent, pages = [], []
    state = {"amp": 0.0}
    rng = np.random.default_rng(3)

    async def fake_cmd(code, target=0, args=(), iargs=(), text=""):
        sent.append((code, target, tuple(args), tuple(iargs)))
        if code == L.CMD_TONE_SET:
            state["amp"] = args[1]
        return {"status": L.CS_DONE, "result_code": 0, "reply": "", "results": [0.0, args[1] if args else 0.0, 0, 0]}

    def fake_copy(stream, first, end):
        k = end - first
        tt = np.arange(k) / stream.rate
        xin = state["amp"] * np.sin(2 * math.pi * 1000.0 * tt + 0.3)
        y = dut(xin) + 1e-10 * rng.standard_normal(k)  # noise far below every harmonic's lobe, so THD reads the DUT
        if clip_at is not None:
            y = np.clip(y, -clip_at, clip_at)
        out = np.zeros((k, 2), dtype=np.float32)
        out[:, 1] = y
        return out

    async def fake_broadcast(data, view=None, sockets=None):
        pages.append(json.loads(data))

    gw._cmd = fake_cmd
    gw._broadcast = fake_broadcast
    gw._wanted = lambda view: {None}  # one page, the check, shows every view
    gateway.copy_range = fake_copy
    return gw, sent, pages


async def sweep(gw, pages, **extra):
    msg = {"type": "fra", "action": "level_start", "freq_hz": 1000.0, "start_dbfs": -40.0, "stop_dbfs": -4.0,
           "step_db": 4.0, "settle_ms": 100.0, "dwell_ms": 500.0, "response": 1, "outputs": 1}
    msg.update(extra)
    ok, message, run, total = gw._level_start(msg)
    task = gw.level_task
    return ok, message, total, task


async def run():
    g, c = 0.5, 0.2  # y = g x - c x^3
    dut = lambda v: g * v - c * v ** 3  # noqa: E731

    print("3. The gateway's sweep, from -40 to -4 dBFS in steps of 4 dB, through y = 0.5 x - 0.2 x^3")
    gw, sent, pages = make_gateway(dut)
    ok, message, total, task = await sweep(gw, pages)
    check("the start is accepted", float(ok), 1.0, 0)
    check("levels", total, 10, 0)
    # while it runs: an FRA start and a change of the main page's tone are refused
    replies = []

    async def capture(data, view=None, sockets=None):
        replies.append(json.loads(data))
    keep = gw._broadcast
    gw._broadcast = capture
    await gw._fra_message({"type": "fra", "action": "start", "_socket": None})
    gw._broadcast = keep
    before = len(sent)
    await gw._tone({"dbfs": -3.0, "on": True})
    check("an FRA start while the sweep runs is refused", float(bool(replies) and replies[0].get("ok") is False), 1.0, 0)
    check("a change of the main page's tone while the sweep runs sends nothing", len(sent) - before, 0, 0)
    await task
    result = [p for p in pages if p["type"] == "fra_level_result"][-1]
    pts = result["points"]
    check("points measured", len(pts), 10, 0)
    check("phase at the end", float(result["phase"] == "complete"), 1.0, 0)
    worst_thd = worst_gain = 0.0
    for p in pts:
        a = 10 ** (p["generator_dbfs"] / 20)
        thd = (c * a * a / 4) / (g - 3 * c * a * a / 4)
        worst_thd = max(worst_thd, abs(p["thd_db"] - db20(thd)))
        worst_gain = max(worst_gain, abs(p["gain_db"] - db20(g - 3 * c * a * a / 4)))
    check("THD at every level against (c A^2/4) / (g - 3 c A^2/4): largest error (dB)", worst_thd, 0.0, 0.02)
    check("gain at every level against g - 3 c A^2 / 4: largest error (dB)", worst_gain, 0.0, 0.001)
    tones = [s for s in sent if s[0] in (L.CMD_TONE_SET, L.CMD_TONE_OFF)]
    check("tone commands: one per level, then the tone off as it was", len(tones), 11, 0)
    check("the last tone command is TONE_OFF", float(tones[-1][0] == L.CMD_TONE_OFF), 1.0, 0)
    check("tone 0 on the output mask asked for", float(all(s[1] == 0 and s[3] == (1,) for s in tones[:-1])), 1.0, 0)
    check("a page that opens now gets the result: kept", float(gw.level_result is not None), 1.0, 0)

    print("4. A device with a gain of 5 into an input that clips at full scale: the sweep stops at the first clip")
    gw, sent, pages = make_gateway(lambda v: 5.0 * v, clip_at=1.0)
    gw.tone.update(on=True, freq_hz=440.0, dbfs=-20.0, channels=2, phase_deg=0.0)
    ok, message, total, task = await sweep(gw, pages)
    await task
    result = [p for p in pages if p["type"] == "fra_level_result"][-1]
    # 5 A reaches full scale at A = 0.2 (-14 dBFS): -16 dBFS gives 0.79 FS, -12 dBFS clips
    check("points kept, the last one clipped (-40 to -12 dBFS)", len(result["points"]), 8, 0)
    check("the last point is marked clipped", float(result["points"][-1]["clipped"]), 1.0, 0)
    check("its message says so", float("clipped" in result["message"]), 1.0, 0)
    last = [s for s in sent if s[0] in (L.CMD_TONE_SET, L.CMD_TONE_OFF)][-1]
    check("the tone that played before comes back: TONE_SET at 440 Hz", float(last[0] == L.CMD_TONE_SET and
                                                                              last[2][0] == 440.0), 1.0, 0)
    check("at its level, -20 dBFS (peak amplitude)", last[2][1], 0.1, 1e-12)

    print("5. Cancel and Stop output")
    for reason, restores in (("cancel", True), ("stop", False)):
        gw, sent, pages = make_gateway(dut)
        ok, message, total, task = await sweep(gw, pages)
        while len([p for p in pages if p["type"] == "fra_level_status" and p["done"] >= 3]) == 0:
            await asyncio.sleep(0.001)
        gw.level_cancel = reason
        await task
        result = [p for p in pages if p["type"] == "fra_level_result"][-1]
        check(f"{reason}: the sweep ends early, with fewer than 10 points", float(len(result["points"]) < 10), 1.0, 0)
        check(f"{reason}: phase cancelled", float(result["phase"] == "cancelled"), 1.0, 0)
        off = [s for s in sent if s[0] == L.CMD_TONE_OFF]
        check(f"{reason}: the tone is {'set back (TONE_OFF)' if restores else 'left as Stop output left it'}",
              len(off), 1 if restores else 0, 0)
        check(f"{reason}: a new sweep may start", float(gw.level_task is None), 1.0, 0)

    print("6. Refused settings")
    gw, sent, pages = make_gateway(dut)
    for extra, name in (({"freq_hz": 25000.0}, "a frequency outside the band"),
                        ({"settle_ms": 5.0}, "a settling time below 10 ms"),
                        ({"response": 5}, "an input that does not exist"),
                        ({"start_dbfs": 0.0}, "a start not below the stop")):
        ok, message, total, task = await sweep(gw, pages, **extra)
        check(f"refused: {name}", float(not ok and task is None), 1.0, 0)


asyncio.run(run())
print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")
sys.exit(1 if FAILED else 0)
