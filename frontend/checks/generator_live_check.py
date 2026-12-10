"""Live check of the Generator page's operations through a gateway (interfaces.md, Sections 8.1, 12, 23.6, 25.4 and
25.5; framework_plan.md, Section 36.8 and Table 76, the row "Generator page"). It starts its own engine (both streams
in shared mode) and a gateway (gateway.py, or the compiled one when SCM_GATEWAY_BIN names it), talks to the gateway
over its WebSocket as the Generator page does, and judges what the engine renders by reading the output ring back
from the engine's shared memory, so that the room does not enter and the tolerances can be tight. What plays is
moderate: a sine at -20 dBFS and a two-tone multitone at -26 dBFS per tone, on output 1 only, for a few seconds.

  1. The rows at the start: the inputs' rows (source6, source7), the tone generator and the FRA excitation; nothing
     added; no slot filtered in the engine; the output ring silent.
  2. Add: the first free tone slot (tone1) becomes a row; it plays a sine set with a `tone` message, whose amplitude
     and frequency are measured in the output ring.
  3. Convert: the row becomes a multitone, which moves it to the first free source slot (source0); the multitone's
     two lines are measured (their bins, their amplitudes, nothing else in the spectrum).
  4. A generator filter on source0 (a fourth-order Butterworth low-pass at 2 kHz and a peaking section at the lower
     line, +6 dB, Q 1, as genfilter.js sends them): the state's filter entry and engine_slots, and each line of the
     filtered multitone against the unfiltered one, compared with the designed H(f) in magnitude and in phase.
  5. The filter off: the lines return to their unfiltered values; the engine's bit is cleared.
  6. The filter on again and the row removed: Remove stops the source and switches its filter off; the output ring
     is silent; the rows are those of the start.
  7. Add until every slot has a row: Add takes tone1 to tone3 and source0 to source5, never the inputs' slots, and
     is then refused; the tone generator, the FRA excitation and an input's row cannot be removed, and an input's row
     cannot be converted; every added row is removed again.
  8. The inputs' rows: their kind (the pass-through), input, output and gain as the contract gives them, and a
     `source` message that tries to change their kind and input changes neither but takes the gain.
  9. At the end nothing plays, no filter is set, and the output ring is silent.

Each check prints its value, the reference or bound, the error and the tolerance. At the end the gateway is stopped
and the engine is stopped with SHUTDOWN, also after an error.

    python frontend/checks/generator_live_check.py [--port 8784]
        (SCM_ENGINE_BIN: the folder of engine.exe; SCM_GATEWAY_BIN: the compiled gateway, if it is the one to check)"""
import argparse
import asyncio
import json
import math
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from aiohttp import ClientSession, WSMsgType

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from scm_client import genfilter as GF  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone, StreamMapping, _text  # noqa: E402
from scm_client.reader import copy_range  # noqa: E402
from gateway_cmd import gateway_command, gateway_name  # noqa: E402

FAILED = []
TONE_DBFS = -20.0  # the sine's peak level
LINE_DBFS = -26.0  # each multitone line's peak level; the two lines' sum stays below -20 dBFS
PERIOD = 32768  # the multitone's period (frames), a power of two
# The filter as the editor of genfilter.js sends it: each block with its kind, bypass and the kind's fields.
LOWPASS = {"kind": "lowpass", "bypass": False, "type": "butterworth", "order": 4, "corner_hz": 2000.0}
INITIAL_ROWS = ["source6", "source7", "tone0", "fra"]


def check(name, value, reference, tolerance):
    err = abs(value - reference)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.6g}, reference {reference:.6g}, error {err:.3g}, "
          f"tolerance {tolerance:.3g}")


def check_same(name, value, reference):
    """A check of a value that is not a number (a list, a name, a flag): it must equal the reference exactly."""
    ok = value == reference
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {json.dumps(value)}, reference {json.dumps(reference)}, "
          f"error {'none' if ok else 'differs'}, tolerance exact")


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
    """The engine's output ring (interfaces.md, Section 15.3): what the engine gives the output device."""
    st = eng.state()
    for i in range(int(st["stream_count"])):
        s = st["streams"][i]
        if int(s["in_use"]) and int(s["direction"]) == 1:
            return StreamMapping(_text(bytes(s["stream_mapping"])))
    return None


class Page:
    """The Generator page's side of the WebSocket: keeps the newest state and the rows' replies."""

    def __init__(self, ws):
        self.ws = ws
        self.state = None
        self.states = 0
        self.replies = []

    async def send(self, **m):
        await self.ws.send_str(json.dumps(m))

    async def pump(self):
        async for msg in self.ws:
            if msg.type == WSMsgType.TEXT:
                m = json.loads(msg.data)
                if m.get("type") == "state":
                    self.state = m
                    self.states += 1
                elif m.get("type") == "generator_rows_reply":
                    self.replies.append(m)

    async def wait(self, cond, timeout, what):
        t0 = time.monotonic()
        while time.monotonic() - t0 < timeout:
            try:
                if self.state is not None and cond(self.state):
                    return True
            except (KeyError, TypeError, IndexError, AttributeError):
                pass
            await asyncio.sleep(0.05)
        print(f"  (waited {timeout} s for {what} without seeing it)")
        return False

    async def fresh_state(self):
        """A state sent after this call, so that it reflects every message sent before it."""
        n = self.states
        await self.wait(lambda s: self.states >= n + 2, 5, "a fresh state")
        return self.state

    async def rows(self, timeout=5, **m):
        """A generator_rows message and its reply (Section 25.4), or None without one."""
        n = len(self.replies)
        await self.send(type="generator_rows", **m)
        t0 = time.monotonic()
        while len(self.replies) <= n and time.monotonic() - t0 < timeout:
            await asyncio.sleep(0.05)
        if len(self.replies) <= n:
            print(f"  (no generator_rows_reply to {m} within {timeout} s)")
            return None
        return self.replies[n]


class Ring:
    """The output ring read back: the newest frames after a wait for the generator to settle."""

    def __init__(self, sm):
        self.sm = sm
        self.fs = float(sm.rate)

    async def newest(self, frames, settle_s):
        """(index of the first frame, frames x channels as float64) of `frames` frames that all lie at least
        settle_s after this call."""
        need = self.sm.write_count() + int(settle_s * self.fs) + frames
        t0 = time.monotonic()
        while self.sm.write_count() < need:
            if time.monotonic() - t0 > 10 + settle_s + frames / self.fs:
                raise RuntimeError("the output ring stopped growing")
            await asyncio.sleep(0.02)
        for _ in range(20):
            end = self.sm.write_count()
            data = copy_range(self.sm, end - frames, end)
            if data is not None:
                return end - frames, np.asarray(data, dtype=np.float64)
            await asyncio.sleep(0.01)
        raise RuntimeError("the output ring could not be read")


def tone_fit(x, first, f, fs):
    """Complex amplitude c of x = Re(c e^{i 2 pi f n / fs}) over absolute frame indices n, for whole periods."""
    n = np.arange(first, first + len(x), dtype=np.float64)
    return np.sum(x * np.exp(-2j * np.pi * f * n / fs)) * 2.0 / len(x)


def lines(x, first):
    """Complex amplitudes per bin of one period of a periodic signal, referred to absolute frame 0, so that two
    captures of the same periodic signal agree bin by bin wherever they start."""
    P = len(x)
    X = np.fft.rfft(x) * 2.0 / P
    k = np.arange(len(X))
    return X * np.exp(-2j * np.pi * k * (first % P) / P)


def silent_peak(data):
    return float(np.max(np.abs(data))) if data.size else 0.0


async def run(args, sm):
    ring = Ring(sm)
    fs = ring.fs
    url = f"http://127.0.0.1:{args.port}"
    async with ClientSession() as http:
        t0 = time.monotonic()
        while True:
            try:
                ws = await http.ws_connect(url + "/ws")
                break
            except OSError:
                if time.monotonic() - t0 > 20:
                    raise
                await asyncio.sleep(0.2)
        page = Page(ws)
        task = asyncio.create_task(page.pump())
        try:
            await steps(page, ring, fs)
        finally:
            # Stop everything this check may have started, whatever happened: the sine, the multitone and the
            # filters of source0 (codes 21, 41 and 96 through the gateway), then the rows it added.
            try:
                await page.send(type="tone", index=1, on=False)
                for k in range(6):
                    await page.send(type="source", slot=k, on=False)
                for slot in ("tone1", "source0"):
                    await page.send(type="genfilter", slot=slot, action="off")
                st = page.state or {}
                for slot in list((st.get("generator") or {}).get("added") or []):
                    await page.send(type="generator_rows", action="remove", slot=slot)
                await asyncio.sleep(0.5)
            except Exception as e:
                print(f"  (stopping through the gateway: {e})")
            task.cancel()
            await ws.close()


async def steps(page, ring, fs):
    sm = ring.sm
    C = sm.channels
    print(f"gateway: {gateway_name()}; output ring: {fs:g} Hz, {C} channels, capacity {sm.capacity} frames")

    # ---- 1. the rows at the start (Section 25.4) ----
    print("1. the rows at the start")
    ok = await page.wait(lambda s: s["output"] is not None and s["generator"]["engine_slots"] is not None, 20,
                         "a state with the output stream and the engine's filter bits")
    check_same("the state has the output stream and engine_slots (the first status was read)", ok, True)
    if not ok:
        return
    check("state output rate against the output ring's (Hz)", float(page.state["output"]["rate"]), fs, 0.0)
    g = page.state["generator"]
    check_same("generator.rows: the inputs' rows, the tone generator, the FRA excitation", g["rows"], INITIAL_ROWS)
    check_same("generator.inputs: source6 (input 1) first, then source7", g["inputs"], ["source6", "source7"])
    check_same("generator.added: none", g["added"], [])
    check_same("generator.engine_slots: none", g["engine_slots"], [])
    first, x = await ring.newest(int(0.3 * fs), 0.2)
    check("output ring silent at the start (peak, FS)", silent_peak(x), 0.0, 0.0)

    # ---- 2. Add: tone1 as a sine (Sections 25.4, 8.5 and 12) ----
    print("2. Add: a sine row")
    r = await page.rows(action="add")
    check_same("Add: reply ok", bool(r and r["ok"]), True)
    check_same("Add: the first free tone slot", r and r["slot"], "tone1")
    await page.wait(lambda s: "tone1" in s["generator"]["added"], 5, "tone1 added")
    g = (await page.fresh_state())["generator"]
    check_same("generator.added after Add", g["added"], ["tone1"])
    check_same("generator.rows after Add: the added row after the tone generator", g["rows"],
               ["source6", "source7", "tone0", "tone1", "fra"])
    f_t = fs / 48.0  # whole periods in a capture of a multiple of 48 frames, so the fit has no leakage
    await page.send(type="tone", index=1, on=True, freq_hz=f_t, dbfs=TONE_DBFS, channels=1)
    ok = await page.wait(lambda s: s["tones"][0]["on"], 5, "tone 2 on")
    check_same("state tones[0] (tone 2) on", ok, True)
    t = page.state["tones"][0]
    check("state tones[0].applied_dbfs, the level after the engine's limit (dBFS)",
          float(t["applied_dbfs"] if t["applied_dbfs"] is not None else math.nan), TONE_DBFS, 1e-6)
    first, x = await ring.newest(48 * 400, 0.5)
    A = 10.0 ** (TONE_DBFS / 20.0)
    c = tone_fit(x[:, 0], first, f_t, fs)
    check(f"sine on output 1: amplitude at {f_t:g} Hz, relative to {TONE_DBFS:g} dBFS", abs(c) / A, 1.0, 1e-5)
    half = len(x) // 2
    c1, c2 = tone_fit(x[:half, 0], first, f_t, fs), tone_fit(x[half:, 0], first + half, f_t, fs)
    f_est = f_t + float(np.angle(c2 / c1)) / (2.0 * np.pi * half) * fs
    check("sine: frequency from the phase advance between the two halves of the capture (Hz)", f_est, f_t, 1e-4)
    resid = x[:, 0] - np.real(c * np.exp(2j * np.pi * f_t * np.arange(first, first + len(x)) / fs))
    check("sine: largest residual after the fitted sine (FS; float32 rounding is 6e-9 at 0.1)",
          float(np.max(np.abs(resid))), 0.0, 1e-7)
    if C > 1:
        check("sine: the other outputs silent (peak, FS)", silent_peak(x[:, 1:]), 0.0, 0.0)

    # ---- 3. Convert: the row becomes a multitone in source0 (Section 25.4) ----
    print("3. Convert: the row becomes a multitone")
    r = await page.rows(action="convert", slot="tone1", kind="multitone")
    check_same("Convert tone1 to a multitone: reply ok", bool(r and r["ok"]), True)
    check_same("Convert: the row's new slot, the first free source slot", r and r["slot"], "source0")
    check_same("Convert: reply 'from'", r and r.get("from"), "tone1")
    await page.wait(lambda s: s["generator"]["added"] == ["source0"] and s["sources"][0]["on"], 5, "source0 playing")
    st = await page.fresh_state()
    check_same("generator.added after Convert: source0 in tone1's place", st["generator"]["added"], ["source0"])
    check_same("Convert: tone 2 stopped", st["tones"][0]["on"], False)
    check_same("Convert: source0's kind", st["sources"][0]["kind"], "multitone")
    check_same("Convert: source0 started, as tone 2 played", st["sources"][0]["on"], True)
    check_same("Convert: the outputs carried over (channel mask)", st["sources"][0]["channels"], 1)
    k_lo, k_hi = int(round(500.0 * PERIOD / fs)), int(round(8000.0 * PERIOD / fs))
    f_lo, f_hi = k_lo * fs / PERIOD, k_hi * fs / PERIOD
    await page.send(type="source", slot=0, kind="multitone", sub=0, period=PERIOD,
                    tones=[[f_lo, LINE_DBFS], [f_hi, LINE_DBFS]], channels=1, ramp_ms=10.0, on=True)
    await page.wait(lambda s: s["sources"][0]["tones"] == [[f_lo, LINE_DBFS], [f_hi, LINE_DBFS]], 5, "the lines set")
    st = await page.fresh_state()
    check_same("source0 after the source message: on and playing (code 43)",
               [st["sources"][0]["on"], st["sources"][0]["playing"]], [True, True])
    check_same("source0's message has no refusal", "refused" in str(st["sources"][0]["message"]), False)
    first, x = await ring.newest(PERIOD, 0.6)
    X0 = lines(x[:, 0], first)
    mags = np.abs(X0)
    A = 10.0 ** (LINE_DBFS / 20.0)
    order = np.argsort(mags)[::-1]
    check_same("multitone: the two strongest bins are the lines asked for", sorted(order[:2].tolist()),
               [k_lo, k_hi])
    check(f"multitone: frequency of the lower line (Hz; bin {k_lo})", order[:2].min() * fs / PERIOD, f_lo, 0.0)
    check(f"multitone: frequency of the upper line (Hz; bin {k_hi})", order[:2].max() * fs / PERIOD, f_hi, 0.0)
    check(f"multitone: amplitude of the line at {f_lo:.3f} Hz relative to {LINE_DBFS:g} dBFS", mags[k_lo] / A,
          1.0, 1e-5)
    check(f"multitone: amplitude of the line at {f_hi:.3f} Hz relative to {LINE_DBFS:g} dBFS", mags[k_hi] / A,
          1.0, 1e-5)
    rest = np.delete(mags, [k_lo, k_hi])
    check("multitone: largest other bin relative to a line (at most)", float(np.max(rest)) / A, 0.0, 1e-6)
    if C > 1:
        check("multitone: the other outputs silent (peak, FS)", silent_peak(x[:, 1:]), 0.0, 0.0)

    # ---- 4. a generator filter on source0 (Sections 25.2 and 25.4) ----
    print("4. a generator filter on the multitone")
    blocks = [LOWPASS, {"kind": "peaking", "bypass": False, "freq_hz": round(f_lo, 3), "q": 1.0, "gain_db": 6.0}]
    d = GF.design(blocks, fs)
    H = GF.response(d, [f_lo, f_hi])
    print(f"  designed here: {d['summary']}; {d['sections']} sections; H at the lines "
          f"{20 * np.log10(abs(H[0])):.4f} dB and {20 * np.log10(abs(H[1])):.4f} dB")
    await page.send(type="genfilter", slot="source0", action="apply", blocks=blocks)
    ok = await page.wait(lambda s: "source0" in s["generator"]["filters"] and
                         s["generator"]["engine_slots"] == ["source0"], 6, "the filter in the engine")
    st = await page.fresh_state()
    gen = st["generator"]
    f0 = gen["filters"].get("source0") or {}
    check_same("generator.filters.source0 present and engine_slots == [source0]", ok, True)
    check_same("generator.filters.source0.loaded", f0.get("loaded"), True)
    check_same("generator.filters.source0.in_engine (code 43)", f0.get("in_engine"), True)
    check("generator.filters.source0.sections (two Butterworth sections and one peaking)",
          float(f0.get("sections", -1)), float(d["sections"]), 0.0)
    check("generator.filters.source0.taps", float(f0.get("taps", -1)), 0.0, 0.0)
    check_same("generator.filter_messages.source0 says applied",
               str(gen["filter_messages"].get("source0", "")).startswith("applied"), True)
    first, x = await ring.newest(PERIOD, 0.6)
    X1 = lines(x[:, 0], first)
    for k, h, what in ((k_lo, H[0], "lower line, pass band with the peak"), (k_hi, H[1], "upper line, stop band")):
        ratio = X1[k] / X0[k]
        check(f"filter: {what}: |filtered/unfiltered| against |H(f)| = {20 * np.log10(abs(h)):.3f} dB, relative error",
              abs(abs(ratio) - abs(h)) / abs(h), 0.0, 1e-5)
        dphi = float(np.angle(ratio / h))
        check(f"filter: {what}: phase of filtered/unfiltered against arg H(f) (rad)", dphi, 0.0, 1e-5)
    rest = np.delete(np.abs(X1), [k_lo, k_hi])
    check("filter: largest other bin relative to an unfiltered line (at most)", float(np.max(rest)) / A, 0.0, 1e-6)

    # ---- 5. the filter off (Section 25.3, code 96) ----
    print("5. the filter off")
    await page.send(type="genfilter", slot="source0", action="off")
    ok = await page.wait(lambda s: "source0" not in s["generator"]["filters"] and
                         s["generator"]["engine_slots"] == [], 6, "the filter off")
    st = await page.fresh_state()
    check_same("filter off: generator.filters has no source0, engine_slots empty", ok, True)
    check_same("filter off: generator.filter_messages.source0", st["generator"]["filter_messages"].get("source0"),
               "off")
    first, x = await ring.newest(PERIOD, 0.6)
    X2 = lines(x[:, 0], first)
    for k, what in ((k_lo, "lower"), (k_hi, "upper")):
        check(f"filter off: {what} line against the unfiltered one, relative complex error",
              float(abs(X2[k] / X0[k] - 1.0)), 0.0, 1e-6)

    # ---- 6. the filter on again, and the row removed (Section 25.4: Remove stops it and sends code 96) ----
    print("6. Remove a filtered, playing row")
    await page.send(type="genfilter", slot="source0", action="apply", blocks=blocks)
    ok = await page.wait(lambda s: s["generator"]["engine_slots"] == ["source0"], 6, "the filter on again")
    check_same("the filter on again: engine_slots == [source0]", ok, True)
    r = await page.rows(action="remove", slot="source0")
    check_same("Remove source0: reply ok", bool(r and r["ok"]), True)
    ok = await page.wait(lambda s: s["generator"]["added"] == [] and not s["sources"][0]["on"] and
                         not s["sources"][0]["playing"] and s["generator"]["engine_slots"] == [] and
                         "source0" not in s["generator"]["filters"], 6, "source0 stopped and unfiltered")
    st = await page.fresh_state()
    check_same("Remove: source0 off and not playing, its filter gone from the state and the engine", ok, True)
    check_same("Remove: generator.rows back to those of the start", st["generator"]["rows"], INITIAL_ROWS)
    check_same("Remove: source0 keeps its settings (kind)", st["sources"][0]["kind"], "multitone")
    first, x = await ring.newest(int(0.3 * fs), 0.4)
    check("Remove: output ring silent (peak, FS)", silent_peak(x), 0.0, 0.0)

    # ---- 7. Add until every slot has a row; what cannot be removed or converted (Section 25.4) ----
    print("7. Add until every tone and source slot has a row")
    got = []
    for _ in range(9):
        r = await page.rows(action="add")
        got.append(r["slot"] if r and r["ok"] else None)
    want = ["tone1", "tone2", "tone3"] + [f"source{k}" for k in range(6)]
    check_same("nine Adds: tone1 to tone3, then source0 to source5 (never the inputs' slots)", got, want)
    r = await page.rows(action="add")
    check_same("a tenth Add is refused", bool(r and not r["ok"]), True)
    print(f"  (its message: {r and r.get('message')!r})")
    st = await page.fresh_state()
    check_same("generator.added holds the nine", st["generator"]["added"], want)
    check_same("no added row plays", [s["on"] for s in st["sources"][:6]] + [t["on"] for t in st["tones"]],
               [False] * 9)
    for slot in ("tone0", "fra", "source6", "source7"):
        r = await page.rows(action="remove", slot=slot)
        check_same(f"Remove {slot} is refused", bool(r and not r["ok"]), True)
    r = await page.rows(action="convert", slot="source6", kind="sine")
    check_same("Convert of an input's row (source6) is refused", bool(r and not r["ok"]), True)
    removed = []
    for slot in want:
        r = await page.rows(action="remove", slot=slot)
        removed.append(bool(r and r["ok"]))
    check_same("every added row removed again", removed, [True] * 9)
    st = await page.fresh_state()
    check_same("generator.added empty again", st["generator"]["added"], [])
    check_same("generator.rows those of the start again", st["generator"]["rows"], INITIAL_ROWS)

    # ---- 8. the inputs' rows (Sections 23.6 and 25.4) ----
    print("8. the inputs' rows")
    src = st["sources"]
    for k, c in ((6, 0), (7, 1)):
        s = src[k]
        check_same(f"source{k}: kind, ring (sub), input, outputs, gain (dB) as the contract gives them",
                   [s["kind"], s["sub"], s["input"], s["channels"], s["gain_db"]], ["pass", 0, c, 1 << c, 0.0])
        check_same(f"source{k}: not playing", [s["on"], s["playing"]], [False, False])
    # A source message that tries another kind and another input, with a new gain, and without `on`, so that nothing
    # starts (a pass-through from the microphone to the speaker could howl).
    await page.send(type="source", slot=6, kind="white", input=1, gain_db=-12.0)
    await page.send(type="source", slot=7, kind="multitone", input=0, gain_db=-12.0)
    await page.wait(lambda s: s["sources"][6]["gain_db"] == -12.0 and s["sources"][7]["gain_db"] == -12.0, 5,
                    "the gains taken")
    st = await page.fresh_state()
    for k, c in ((6, 0), (7, 1)):
        s = st["sources"][k]
        check_same(f"source{k} after a source message with another kind and input: kind and input kept",
                   [s["kind"], s["input"]], ["pass", c])
        check("source{0} after that message: the gain taken (dB)".format(k), float(s["gain_db"]), -12.0, 0.0)
        check_same(f"source{k} still not playing", [s["on"], s["playing"]], [False, False])
    await page.send(type="source", slot=6, gain_db=0.0)
    await page.send(type="source", slot=7, gain_db=0.0)
    ok = await page.wait(lambda s: s["sources"][6]["gain_db"] == 0.0 and s["sources"][7]["gain_db"] == 0.0, 5,
                         "the gains restored")
    check_same("the inputs' gains back at 0 dB", ok, True)

    # ---- 9. everything off at the end ----
    print("9. everything off")
    st = await page.fresh_state()
    check_same("no tone or source on", [st["tone"]["on"]] + [t["on"] for t in st["tones"]] +
               [s["on"] for s in st["sources"]], [False] * 12)
    check_same("no filter in the state, none in the engine",
               [sorted(st["generator"]["filters"]), st["generator"]["engine_slots"]], [[], []])
    first, x = await ring.newest(int(0.5 * fs), 0.3)
    check("output ring silent at the end, every channel (peak, FS)", silent_peak(x), 0.0, 0.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8784)
    args = ap.parse_args()
    if engines_running():
        print("another engine is running: this check starts its own engine and would collide with it; not started")
        return 2
    bindir = engine_bin()
    logdir = Path(tempfile.mkdtemp(prefix="scm-generator-"))
    print(f"engine {bindir / 'engine.exe'}; {gateway_name()} on port {args.port}; logs in {logdir}")
    elog, glog = open(logdir / "engine.txt", "w"), open(logdir / "gateway.txt", "w")
    proc = subprocess.Popen([str(bindir / "engine.exe"), "--capture-shared", "--render-shared"], stdout=elog,
                            stderr=subprocess.STDOUT)
    gw = eng = sm = None
    try:
        t0 = time.monotonic()
        while True:
            try:
                eng = Engine("generator-live-check").connect()
                if eng.pid == proc.pid:
                    break
                eng.close()
                eng = None
            except EngineGone:
                pass
            if proc.poll() is not None or time.monotonic() - t0 > 10:
                raise RuntimeError(f"the engine did not start; see {logdir / 'engine.txt'}")
            time.sleep(0.2)
        t0 = time.monotonic()
        while sm is None:
            sm = output_mapping(eng)
            if sm is None:
                if time.monotonic() - t0 > 10:
                    raise RuntimeError("the engine opened no output stream")
                time.sleep(0.2)
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)], stdout=glog, stderr=subprocess.STDOUT)
        asyncio.run(run(args, sm))
    except Exception as e:
        FAILED.append(f"the run stopped: {e!r}")
        print(f"  FAIL the run stopped: {e!r}")
    finally:
        if gw is not None:
            gw.terminate()
            try:
                gw.wait(10)
            except subprocess.TimeoutExpired:
                gw.kill()
        if sm is not None:
            sm.close()
        try:
            if eng is None:
                eng = Engine("generator-live-check-stop").connect()
            if eng.pid == proc.pid:
                print(f"engine: {eng.command(L.CMD_SHUTDOWN)['reply']}")
            eng.close()
            proc.wait(10)
        except Exception as e:
            print(f"the engine did not stop by command ({e}); terminating it")
        if proc.poll() is None:
            proc.terminate()
        elog.close()
        glog.close()
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}; logs in {logdir}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
