"""End-to-end check: starts the engine (both streams in shared mode, so other programs keep their devices) and the
gateway, connects to the gateway's WebSocket as the page does, and checks the scope and spectrum messages and a quiet
tone from the speakers to the microphone: its level at its frequency with the tone on and off, and after a change
of frequency. The tone plays for about four seconds at -36 dBFS. At the end the engine is stopped with the SHUTDOWN
command.

    python frontend/checks/end_to_end_check.py [--port 8766] [--dbfs -36]"""
import argparse
import asyncio
import json
import os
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
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402

HEADER = struct.Struct("<IIIIdd")
FAILED = []


def check(name, value, reference, tolerance):
    err = abs(value - reference)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.6g}, reference {reference:.6g}, error {err:.3g}, "
          f"tolerance {tolerance:.3g}")


def check_at_least(name, value, minimum):
    ok = value >= minimum
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.4g}, at least {minimum:.4g}")


def engine_bin():
    env = os.environ.get("SCM_ENGINE_BIN")
    if env:
        return Path(env)
    root = Path(os.environ.get("LOCALAPPDATA", "")) / "soundcard-engine-build"
    for name in ("msvc-release", "msvc-debug", "msvc-asan"):
        if (root / name / "engine.exe").is_file():
            return root / name
    raise FileNotFoundError("engine.exe not found")


class Page:
    """The page's side of the WebSocket: keeps the newest state, readout and traces."""

    def __init__(self, ws):
        self.ws = ws
        self.state = self.readout = self.scope = self.spectrum = None
        self.spectra = 0
        self.readouts = 0

    async def send(self, **m):
        await self.ws.send_str(json.dumps(m))

    async def pump(self):
        async for msg in self.ws:
            if msg.type == WSMsgType.TEXT:
                m = json.loads(msg.data)
                if m["type"] == "state":
                    self.state = m
                elif m["type"] == "readout":
                    self.readout = m
                    self.readouts += 1
            elif msg.type == WSMsgType.BINARY:
                kind, ch, pts, flags, x0, dx = HEADER.unpack_from(msg.data)
                data = np.frombuffer(msg.data, dtype="<f4", offset=32).reshape(ch, pts)
                frame = {"channels": ch, "points": pts, "flags": flags, "x0": x0, "dx": dx, "data": data}
                if kind == 1:
                    self.scope = frame
                elif kind == 2:
                    self.spectrum = frame
                    self.spectra += 1

    async def wait(self, cond, timeout, what):
        t0 = time.monotonic()
        while not cond():
            if time.monotonic() - t0 > timeout:
                raise TimeoutError(what)
            await asyncio.sleep(0.05)

    async def fresh_spectrum(self, segments):
        """Wait until the average holds `segments` new segments, and return the newest spectrum."""
        await self.send(type="spectrum", clear=True)
        n0 = self.spectra
        await self.wait(lambda: self.spectra >= n0 + segments, 10, "spectra")
        return self.spectrum

    def level_at(self, spec, f):
        k = int(round(f / spec["dx"]))
        return float(np.max(spec["data"][:, max(0, k - 3):k + 4]))


async def run(args):
    page_url = f"http://127.0.0.1:{args.port}"
    async with ClientSession() as http:
        t0 = time.monotonic()
        while True:
            try:
                ws = await http.ws_connect(page_url + "/ws")
                break
            except OSError:
                if time.monotonic() - t0 > 15:
                    raise
                await asyncio.sleep(0.2)
        page = Page(ws)
        task = asyncio.create_task(page.pump())
        print("gateway and page")
        await page.wait(lambda: page.state is not None and page.state["input"] is not None, 15, "state with input")
        st = page.state
        inp, out = st["input"], st["output"]
        print(f"  input: {inp['device']}, {inp['rate']} Hz, {inp['channels']} channels, {inp['share_mode']}")
        print(f"  output: {out['device'] if out else None}")
        check("input stream running (1 = yes)", float(inp["state"] == "running"), 1.0, 0)
        check("output stream present (1 = yes)", float(out is not None), 1.0, 0)
        r = await http.get(page_url + "/theme.css")
        css = await r.text()
        check("theme.css carries the accent variables (1 = yes)", float("--accent-dark1:" in css), 1.0, 0)
        r = await http.get(page_url + "/")
        check("page served (HTTP status)", r.status, 200, 0)
        await page.send(type="scope", span=0.01, mode="free", pixels=1000)
        await page.send(type="spectrum", nfft=8192, window="flattop", averages=2)
        await page.wait(lambda: page.scope is not None and page.scope["points"] == 480, 5, "scope frame")
        sc = page.scope
        rate = inp["rate"]
        check("scope: channels", sc["channels"], inp["channels"], 0)
        check("scope: values per channel in 10 ms", sc["points"], round(0.01 * rate), 0)
        check("scope: spacing (s)", sc["dx"], 1.0 / rate, 1e-12)
        sp = await page.fresh_spectrum(3)
        check("spectrum: bins", sp["points"], 8192 // 2 + 1, 0)
        check("spectrum: bin width (Hz)", sp["dx"], rate / 8192, 1e-9)
        f1, f2 = 1000.0, 1500.0
        off1, off2 = page.level_at(sp, f1), page.level_at(sp, f2)
        print(f"tone at {args.dbfs} dBFS from the speakers to the microphone")
        print(f"  tone off: {off1:.1f} dBFS at {f1:.0f} Hz, {off2:.1f} dBFS at {f2:.0f} Hz")
        await page.send(type="tone", on=True, freq_hz=f1, dbfs=args.dbfs, channels=0)
        await page.wait(lambda: page.state["tone"]["on"], 5, "tone on")
        check("tone: engine reply level (dBFS)", page.state["tone"]["applied_dbfs"], args.dbfs, 1e-9)
        await asyncio.sleep(0.3)
        sp = await page.fresh_spectrum(3)
        on1 = page.level_at(sp, f1)
        print(f"  tone on at {f1:.0f} Hz: {on1:.1f} dBFS")
        check_at_least(f"tone at {f1:.0f} Hz: rise of the level at its frequency (dB)", on1 - off1, 20.0)
        n0 = page.readouts
        await page.wait(lambda: page.readouts > n0 and page.readout["segments"] >= 2, 3, "readout")
        pk = max(page.readout["peaks"], key=lambda p: p["level_dbfs"])
        check("readout: frequency of the largest tone (Hz)", pk["freq_hz"], f1, 1.0)
        await page.send(type="tone", on=True, freq_hz=f2, dbfs=args.dbfs, channels=0)
        await asyncio.sleep(0.3)
        sp = await page.fresh_spectrum(3)
        on2, after1 = page.level_at(sp, f2), page.level_at(sp, f1)
        print(f"  changed to {f2:.0f} Hz: {on2:.1f} dBFS there, {after1:.1f} dBFS at {f1:.0f} Hz")
        check_at_least(f"tone moved to {f2:.0f} Hz: rise at the new frequency (dB)", on2 - off2, 20.0)
        check_at_least(f"tone moved: fall at {f1:.0f} Hz (dB)", on1 - after1, 15.0)
        await page.send(type="tone", on=False)
        await page.wait(lambda: not page.state["tone"]["on"], 5, "tone off")
        await asyncio.sleep(0.3)
        sp = await page.fresh_spectrum(3)
        end2 = page.level_at(sp, f2)
        print(f"  tone off again: {end2:.1f} dBFS at {f2:.0f} Hz")
        check_at_least(f"tone off: fall at {f2:.0f} Hz (dB)", on2 - end2, 15.0)
        c = page.state["input"]["counters"]
        print(f"  input counters: {c}; frames missed by the gateway: {page.readout['missed_frames']}")
        task.cancel()
        await ws.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8766)
    ap.add_argument("--dbfs", type=float, default=-36.0)
    args = ap.parse_args()
    bindir = engine_bin()
    logdir = Path(tempfile.mkdtemp(prefix="scm-e2e-"))
    print(f"engine {bindir / 'engine.exe'}; logs in {logdir}")
    elog = open(logdir / "engine.txt", "w")
    glog = open(logdir / "gateway.txt", "w")
    eng = subprocess.Popen([str(bindir / "engine.exe"), "--capture-shared", "--render-shared"], stdout=elog,
                           stderr=subprocess.STDOUT)
    gw = None
    try:
        t0 = time.monotonic()
        while True:  # the engine is up once its directory can be read
            try:
                Engine("e2e-probe").connect().close()
                break
            except EngineGone:
                if eng.poll() is not None or time.monotonic() - t0 > 10:
                    raise RuntimeError(f"the engine did not start; see {logdir / 'engine.txt'}")
                time.sleep(0.2)
        gw = subprocess.Popen([sys.executable, str(FRONTEND / "gateway.py"), "--port", str(args.port)], stdout=glog,
                              stderr=subprocess.STDOUT)
        asyncio.run(run(args))
    finally:
        if gw is not None:
            gw.terminate()
            gw.wait(5)
        try:
            e = Engine("e2e-stop").connect()
            r = e.command(L.CMD_SHUTDOWN)
            print(f"engine: {r['reply']}")
            e.close()
            eng.wait(10)
        except Exception as ex:
            print(f"engine did not stop by command ({ex}); terminating it")
            eng.terminate()
        elog.close()
        glog.close()
    if not FAILED:
        shutil.rmtree(logdir, ignore_errors=True)
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}; logs in {logdir}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
