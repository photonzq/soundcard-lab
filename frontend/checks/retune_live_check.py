"""Live check of the lock-in's live retune and of the frequency and level knob (notes/framework/interfaces.md, Sections
16.8 and 8.8): starts the engine (both streams in shared mode) and the gateway, plays a tone from the speakers to the
microphone, and checks through the gateway's WebSocket, as the page talks to it:

- a demodulator on a fixed oscillator at the tone's frequency retuned by delta (page message "retune", command 76)
  against an untouched twin and a third one given an ordinary Set to the same new frequency: the retuned one's R does
  not collapse (its filter keeps its state) while the Set one's starts again from 0; the twins' phase difference,
  which cancels the room's phase wander and the clocks' drift, turns at exactly -360 delta degrees per second, and
  its line crosses the filter's phase at the new offset, n atan(2 pi delta tau) plus the means' delay, at the moment
  of the retune, so the oscillator's phase did not jump; R in the ratio |H(-delta)|; the snapshot's reference
  frequency; the settled flag dropping and coming back;
- a fast demodulator retuned (fast_retune): its output not valid for a moment, then valid at about the same R;
- a demodulator with a synchronous mean retuned: the reply says the mean started again;
- refusals (above half the rate, a demodulator that is off), the stored frequency kept;

and then, in a headless Microsoft Edge with a fresh temporary profile, the pages themselves: on the Lock-in page three
quick presses of + on the 0.1 Hz digit of the demodulator's knob (the first sent at once, the last after 50 ms, the
field and the gateway's state at the last value), and on the main page the tone level stepped by 0.01 dB and by 1e-6
FS in its absolute form, accepted by the browser's own field check (the level fields take any value) and played.
At the end the tone and the demodulators go off and the engine is stopped with the SHUTDOWN command. Each check prints
its value, the reference, the error and the tolerance.

    python frontend/checks/retune_live_check.py [--port 8779] [--dbfs -30] [--freq 1500] [--delta 0.1]

The engine and the gateway are found as the other live checks find them (SCM_ENGINE_BIN, SCM_GATEWAY_BIN, else the
preset builds)."""
import argparse
import asyncio
import base64
import json
import math
import shutil
import struct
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
from end_to_end_check import FAILED, check, check_at_least, engine_bin  # noqa: E402
from scm_client import programs  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402
from gateway_cmd import gateway_command  # noqa: E402
import page_render_check as prc  # noqa: E402

HEADER = struct.Struct("<IIIIdd")
TAU, POLES, RATE, CDP = 0.05, 4, 100.0, 9298
DEMOD = {"input": "single", "a": 0, "b": 1, "ref": "oscillator", "ref_index": 0, "freq_hz": 1000.0, "harmonic": 1,
         "phase_deg": 0.0, "poles": POLES, "tau": TAU, "periods": 1, "ratio_to": -1, "window": 0.5}


class Page:
    def __init__(self, ws):
        self.ws = ws
        self.state = self.snap = None
        self.snaps = []  # (wall time, snapshot)
        self.frames = []  # (x0, dx, channels x points)

    async def send(self, **m):
        await self.ws.send_str(json.dumps(m))

    async def pump(self):
        async for msg in self.ws:
            if msg.type == WSMsgType.TEXT:
                m = json.loads(msg.data)
                if m["type"] == "state":
                    self.state = m
                elif m["type"] == "lockin":
                    self.snap = m
                    self.snaps.append((time.monotonic(), m))
            elif msg.type == WSMsgType.BINARY:
                kind, ch, pts, flags, x0, dx = HEADER.unpack_from(msg.data)
                if kind == 4:
                    self.frames.append((x0, dx, np.frombuffer(msg.data, dtype="<f4", offset=32).reshape(ch, pts)))

    async def wait(self, cond, timeout, what):
        t0 = time.monotonic()
        while not cond():
            if time.monotonic() - t0 > timeout:
                raise TimeoutError(what)
            await asyncio.sleep(0.02)

    def stream_now(self):
        """The capture time (s) just after the newest lock-in frame received."""
        x0, dx, a = self.frames[-1]
        return x0 + a.shape[1] * dx

    async def message_after(self, panel="demod", **m):
        """Send a lock-in action and return the panel's next line from the gateway."""
        old = (self.state["lockin"].get("messages") or {}).get(panel)
        await self.send(type="lockin", **m)
        await self.wait(lambda: (self.state["lockin"].get("messages") or {}).get(panel) != old, 5, "lock-in reply")
        return self.state["lockin"]["messages"][panel]

    async def settled(self, j, timeout):
        await self.wait(lambda: self.snap is not None and self.snap["demods"][j]["settled"], timeout,
                        f"demodulator {j + 1} settled")


def series(frames, j):
    """Capture times and X + iY of demodulator j from the lock-in stream's frames."""
    t = np.concatenate([x0 + dx * np.arange(a.shape[1]) for x0, dx, a in frames])
    z = np.concatenate([a[2 * j] + 1j * a[2 * j + 1] for x0, dx, a in frames]).astype(complex)
    return t, z


async def part_ws(page, args):
    f, d = args.freq, args.delta
    print(f"tone {f} Hz at {args.dbfs} dBFS; demodulators 1 to 3 on fixed oscillators at {f} Hz, {POLES} poles, "
          f"tau {TAU * 1e3:.0f} ms, {RATE:.0f} Sa/s")
    await page.send(type="tone", on=True, freq_hz=f, dbfs=args.dbfs, channels=0xFFFFFFFF)
    await page.wait(lambda: page.state["tone"]["on"], 5, "tone on")
    for j in range(3):
        print("  gateway:", await page.message_after(action="set", index=j, rate=RATE, settings=dict(DEMOD, freq_hz=f)))
    for j in range(3):
        await page.settled(j, 5)
    await asyncio.sleep(1.5)
    page.frames.clear()
    await asyncio.sleep(1.5)

    # the retune of demodulator 1 and, for comparison, a Set of demodulator 3 to the same frequency
    t_send = page.stream_now()
    n_snap = len(page.snaps)
    msg = await page.message_after(action="retune", index=0, freq_hz=f + d)
    t_reply = page.stream_now()
    print("  gateway:", msg)
    await page.message_after(action="set", index=2, rate=RATE, settings=dict(DEMOD, freq_hz=f + d))
    await asyncio.sleep(4.0)
    check("retune: the panel's line", float(msg == f"demodulator 1: retuned to {f + d:.3f} Hz"), 1.0, 0)
    check("retune: the stored frequency (Hz)", page.state["lockin"]["demods"][0]["freq_hz"], f + d, 0)
    check("retune: the snapshot's reference frequency (Hz)", page.snap["demods"][0]["ref_hz"], f + d, 1e-9)
    after = [s for _, s in page.snaps[n_snap:]]
    check("retune: a snapshot after it reports demodulator 1 not settled (1 = yes)",
          float(any(not s["demods"][0]["settled"] for s in after)), 1.0, 0)
    check("retune: settled again within 4 s (1 = yes)", float(page.snap["demods"][0]["settled"]), 1.0, 0)

    t, z1 = series(page.frames, 0)
    _, z2 = series(page.frames, 1)
    _, z3 = series(page.frames, 2)
    before = (t > t_send - 1.0) & (t < t_send - 0.05)
    r_before = float(np.median(np.abs(z1[before])))
    print(f"  R before: {r_before:.4g} FS rms ({20 * math.log10(r_before):.1f} dBFS); retune sent at capture time "
          f"{t_send:.3f} s, answered by {t_reply:.3f} s")
    check_at_least("the tone through the room: R above 1e-4 FS rms (FS rms)", r_before, 1e-4)
    dth_before = np.degrees(np.angle(z1[before] * np.conj(z2[before])))
    check("before: the twins' phase difference (deg, largest)", float(np.max(np.abs(dth_before))), 0.0, 1e-3)
    win = (t > t_send) & (t < t_reply + 0.6)
    r1_min, r3_min = float(np.min(np.abs(z1[win]))), float(np.min(np.abs(z3[win])))
    print(f"  smallest R in the 0.6 s after: retuned {r1_min / r_before:.3f}, Set {r3_min / r_before:.3f} of R before")
    check_at_least("retuned: R does not collapse, its smallest in the 0.6 s after (fraction of R before)",
                   r1_min / r_before, 0.9)
    check("Set for comparison: R starts again from near 0 (1 = its smallest below half R before)",
          float(r3_min < 0.5 * r_before), 1.0, 0)

    late = t > t_reply + 1.0
    dth = np.degrees(np.unwrap(np.angle(z1[late] * np.conj(z2[late]))))
    b, a = np.polyfit(t[late], dth, 1)
    resid = float(np.std(dth - (a + b * t[late])))
    check("after: the twins' phase difference turns at -360 delta (deg/s)", b, -360.0 * d, 0.5)
    print(f"  line through it: {a:.2f} deg {b:+.4f} deg/s x t, rms residual {resid:.3f} deg")
    # continuity: at the retune moment t0 the line equals the filter's phase at the offset -delta plus the means'
    # delay (K = 2 means over D frames delay by D - 1 frames), so t0 = (phi - a) / b must fall between the send and the
    # reply (the newest frame at hand lags the capture by up to a few hundred ms)
    D = round(page.state["input"]["rate"] / RATE) if page.state.get("input") else 480
    fs = page.state["input"]["rate"]
    phi = math.degrees(POLES * math.atan(2 * math.pi * d * TAU)) + 360.0 * d * (D - 1) / fs
    # the phase is known modulo 360 degrees: take the crossing nearest the send
    t0 = (phi - a) / b
    k = round((t0 - t_send) * b / 360.0)
    t0 = (phi + 360.0 * k - a) / b
    print(f"  the filter's phase at the offset: {phi:.3f} deg; the line crosses it at capture time {t0:.3f} s")
    check("continuity: the crossing between the send and 0.5 s after the reply (1 = yes)",
          float(t_send - 0.1 <= t0 <= t_reply + 0.5), 1.0, 0)
    ratio = float(np.median(np.abs(z1[late])) / np.median(np.abs(z2[late])))
    want = (1 + (2 * math.pi * d * TAU) ** 2) ** (-POLES / 2)
    check("after: R of the retuned over the untouched one, |H(-delta)|", ratio, want, 0.01)
    check("after: R of the Set one over the retuned one (same frequency)",
          float(np.median(np.abs(z3[late])) / np.median(np.abs(z1[late]))), 1.0, 0.01)

    print("fast demodulator 1: fixed oscillator, one-period mean and one section of 100 ms")
    print("  gateway:", await page.message_after(panel="fast", action="fast_set", index=0, settings={
        "input": 0, "ref": "oscillator", "tone": 0, "freq_hz": f, "harmonic": 1, "phase_deg": 0.0, "poles": 2,
        "tau": 0.1}))
    await page.wait(lambda: page.snap["fast"][0]["valid"], 5, "fast valid")
    await asyncio.sleep(1.0)
    rf_before = float(np.median([s["fast"][0]["r"] for _, s in page.snaps[-8:]]))
    n_snap = len(page.snaps)
    msg = await page.message_after(panel="fast", action="fast_retune", index=0, freq_hz=f + d)
    print("  gateway:", msg)
    await asyncio.sleep(2.0)
    after = [s for _, s in page.snaps[n_snap:]]
    check("fast_retune: the panel's line", float(msg == f"fast demodulator 1: retuned to {f + d:.3f} Hz"), 1.0, 0)
    check("fast_retune: the stored frequency (Hz)", page.state["lockin"]["fast"][0]["freq_hz"], f + d, 0)
    check("fast_retune: the snapshot's reference frequency (Hz)", page.snap["fast"][0]["ref_hz"], f + d, 1e-9)
    check("fast_retune: a snapshot after it reports it not valid (1 = yes)",
          float(any(not s["fast"][0]["valid"] for s in after)), 1.0, 0)
    check("fast_retune: valid again within 2 s (1 = yes)", float(page.snap["fast"][0]["valid"]), 1.0, 0)
    rf_after = float(np.median([s["fast"][0]["r"] for _, s in page.snaps[-8:]]))
    check("fast_retune: R after over R before", rf_after / rf_before, 1.0, 0.1)
    await page.message_after(panel="fast", action="fast_off", index=0)

    print("demodulator 4: a synchronous mean over 10 periods, retuned")
    await page.message_after(action="set", index=3, rate=RATE, settings=dict(DEMOD, freq_hz=f, poles=0, periods=10))
    msg = await page.message_after(action="retune", index=3, freq_hz=f + d)
    print("  gateway:", msg)
    check("synchronous mean: the reply says it started again (1 = yes)",
          float(msg == f"demodulator 4: retuned to {f + d:.3f} Hz, the synchronous mean started again"), 1.0, 0)

    fs2 = page.state["input"]["rate"] / 2
    msg = await page.message_after(action="retune", index=1, freq_hz=fs2)
    print("  gateway:", msg)
    check("refused at half the rate: its line (1 = yes)",
          float(msg == "demodulator 2: refused: h times Hz must be below fs/2; the settings in force stay"), 1.0, 0)
    check("refused: the stored frequency kept (Hz)", page.state["lockin"]["demods"][1]["freq_hz"], f, 0)
    msg = await page.message_after(action="retune", index=5, freq_hz=f)
    print("  gateway:", msg)
    check("refused for a demodulator that is off: its line (1 = yes)",
          float(msg == "demodulator 6: refused: demodulator is off; the settings in force stay"), 1.0, 0)
    for j in (1, 2, 3):
        await page.message_after(action="off", index=j)


async def browser_tab(http, port, path):
    t0 = time.monotonic()
    while True:
        try:
            targets = await (await http.get(f"http://127.0.0.1:{CDP}/json/list")).json()
            tgt = next(t for t in targets if t.get("type") == "page")
            break
        except Exception:
            if time.monotonic() - t0 > 20:
                raise
            await asyncio.sleep(0.3)
    ws = await http.ws_connect(tgt["webSocketDebuggerUrl"], max_msg_size=0)
    cdp = prc.Cdp(ws)
    task = asyncio.create_task(cdp.pump())
    for domain in ("Page", "Runtime", "Log", "Network"):
        await cdp.call(f"{domain}.enable")
    await cdp.call("Network.setCacheDisabled", cacheDisabled=True)
    await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1100, deviceScaleFactor=1, mobile=False)
    await cdp.call("Page.navigate", url=f"http://127.0.0.1:{port}{path}")
    await asyncio.sleep(3.0)
    return cdp, ws, task


async def part_pages(http, page, args, out):
    global CDP
    f, d = args.freq, args.delta
    CDP = prc.free_port(CDP)  # never a browser left from an earlier run
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-"))
    # the system's flags first (programs.BROWSER_FLAGS: on Linux, without them every request waits for the keyring)
    edge = subprocess.Popen([str(prc.EDGE), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={CDP}", f"--user-data-dir={profile}", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        print("the Lock-in page: three quick presses of + on the 0.1 Hz digit of demodulator 1's knob")
        cdp, ws, task = await browser_tab(http, args.port, "/lockin")
        field = await cdp.js("document.getElementById('li-freq').value")
        check("the page's field shows the retuned frequency (Hz)", float(field), f + d, 1e-9)
        await cdp.js("document.getElementById('li-freq-knob').click(); Knob.choose(-1); "
                     "for (let i = 0; i < 3; ++i) document.getElementById('knob-plus').click(); true")
        note = await cdp.js("document.getElementById('knob-note').textContent")
        check("the knob's line: a step retunes at once (1 = yes)", float(note == "Each step retunes the demodulator at once."),
              1.0, 0)
        await asyncio.sleep(1.0)
        want = round(f + d + 0.3, 3)
        check("after the presses: the gateway's stored frequency is the last value (Hz)",
              page.state["lockin"]["demods"][0]["freq_hz"], want, 1e-9)
        check("  and the snapshot's reference frequency (Hz)", page.snap["demods"][0]["ref_hz"], want, 1e-9)
        await asyncio.sleep(2.0)
        check("  and the field, after the state has followed (Hz)",
              float(await cdp.js("document.getElementById('li-freq').value")), want, 1e-9)
        shot = await cdp.call("Page.captureScreenshot", format="png")
        (out / "retune_lockin_page.png").write_bytes(base64.b64decode(shot["data"]))
        print("  page errors:", [e for e in cdp.errors if "favicon" not in e] or "none")
        task.cancel()
        await ws.close()

        print("the main page: the tone level stepped by 0.01 dB, then by 1e-6 FS in its absolute form")
        cdp, ws, task = await browser_tab(http, args.port, "/")
        await cdp.js("document.getElementById('fold-tone').open = true; "
                     "document.getElementById('level-knob').click(); Knob.choose(-2); "
                     "document.getElementById('knob-plus').click(); true")
        await asyncio.sleep(1.0)
        lv = args.dbfs + 0.01
        check("level +0.01 dB: the browser accepts the field (1 = no 'Enter a valid value')",
              float(not (await cdp.js("document.getElementById('tone-msg').textContent")).startswith("Enter")), 1.0, 0)
        check("level +0.01 dB: the tone plays at it (dBFS)", page.state["tone"]["dbfs"], lv, 1e-9)
        await cdp.js("const s = document.getElementById('knob-form'); s.value = '1'; "
                     "s.dispatchEvent(new Event('change')); Knob.choose(-6); "
                     "document.getElementById('knob-plus').click(); true")
        await asyncio.sleep(1.0)
        # the knob holds the level on its 1e-6 FS grid (N = round(x 10^6)) and steps from there
        want = 20 * math.log10(round(10 ** (lv / 20) * 1e6) / 1e6 + 1e-6)
        check("level +1e-6 FS in FS: the tone plays at 20 log10(round(10^(L/20), 1e-6) + 1e-6) (dBFS)",
              page.state["tone"]["dbfs"], want, 1e-6)
        print("  page errors:", [e for e in cdp.errors if "favicon" not in e] or "none")
        task.cancel()
        await ws.close()
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        prc.stop_edge(profile)  # the launcher hands over to a browser process of its own
        shutil.rmtree(profile, ignore_errors=True)


async def run(args, out):
    async with ClientSession() as http:
        t0 = time.monotonic()
        while True:
            try:
                ws = await http.ws_connect(f"http://127.0.0.1:{args.port}/ws")
                break
            except OSError:
                if time.monotonic() - t0 > 15:
                    raise
                await asyncio.sleep(0.2)
        page = Page(ws)
        task = asyncio.create_task(page.pump())
        await page.send(type="views", scope=False, spectrum=False, spectrogram=False, lockin=True)
        await page.wait(lambda: page.state is not None and page.state["engine_live"], 15, "engine live")
        try:
            await part_ws(page, args)
            await part_pages(http, page, args, out)
        finally:
            await page.send(type="tone", on=False)
            await page.send(type="lockin", action="off", index=0)
            await asyncio.sleep(0.5)
            task.cancel()
            await ws.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8779)
    ap.add_argument("--dbfs", type=float, default=-30.0)
    ap.add_argument("--freq", type=float, default=1500.0)
    ap.add_argument("--delta", type=float, default=0.1)
    args = ap.parse_args()
    bindir = engine_bin()
    try:  # only one engine can run on a computer: never start a second one or stop another program's
        probe = Engine("retune-check-probe")
        probe.connect()
        pid = probe.pid
        probe.close()
        print(f"an engine is already running (process {pid}); not started. Run this check when no engine runs.")
        sys.exit(2)
    except (EngineGone, FileNotFoundError, ValueError, OSError):
        pass
    logs = Path(tempfile.mkdtemp(prefix="scm-retune-check-"))
    elog = open(logs / "engine.log", "w")
    glog = open(logs / "gateway.log", "w")
    eng = subprocess.Popen([str(bindir / programs.ENGINE), "--capture-shared", "--render-shared"], stdout=elog,
                           stderr=subprocess.STDOUT)
    gw = None
    try:
        time.sleep(1.5)
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)], stdout=glog, stderr=subprocess.STDOUT)
        asyncio.run(run(args, logs))
    finally:
        if gw is not None:
            gw.terminate()
            gw.wait(5)
        try:
            e = Engine("retune-check")
            e.connect()
            if e.pid == eng.pid:  # SHUTDOWN only to the engine this check started
                e.command(L.CMD_SHUTDOWN)
            e.close()
        except (EngineGone, FileNotFoundError, ValueError, OSError):
            pass
        try:
            eng.wait(10)
        except subprocess.TimeoutExpired:
            eng.kill()
        print("logs and the page's picture in", logs)
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
