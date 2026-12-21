"""Live check of the tone locked to an FFT bin, through the engine and the gateway: the snapped frequency and bin in the
gateway's state, the re-snap when nfft changes (with the tone still on), and the received spectrum (rectangular window,
no averaging): the peak in the snapped bin, and the leakage into the neighbouring bins with the lock on and off. Starts
its own engine (both streams in shared mode) and gateway, plays a tone at -30 dBFS through the speakers for about eight
seconds (1.5 kHz, away from the weak room path near 1 kHz), and stops the engine with the SHUTDOWN command.

    python frontend/checks/tone_bin_lock_check.py [--port 8773]"""
import argparse
import asyncio
import json
import math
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
from end_to_end_check import engine_bin  # noqa: E402
from scm_client import programs  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402
from gateway_cmd import gateway_command  # noqa: E402

HEADER = struct.Struct("<IIIIdd")
PORT = 8773  # set from --port in main()
DBFS = -30.0  # the tone's level (dBFS peak), --dbfs
FAILED = []


def check(name, value, ref, tol):
    ok = abs(value - ref) <= tol
    FAILED.extend([] if ok else [name])
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.10g}, reference {ref:.10g}, error {abs(value - ref):.3g}, "
          f"tolerance {tol:.3g}")


def at_least(name, value, minimum):
    ok = value >= minimum
    FAILED.extend([] if ok else [name])
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.4g}, at least {minimum:.4g}")


class Page:
    def __init__(self, ws):
        self.ws, self.state, self.spec, self.nspec = ws, None, None, 0

    async def pump(self):
        async for msg in self.ws:
            if msg.type == WSMsgType.TEXT:
                m = json.loads(msg.data)
                if m["type"] == "state":
                    self.state = m
            elif msg.type == WSMsgType.BINARY:
                kind, ch, pts, flags, x0, dx = HEADER.unpack_from(msg.data)
                if kind == 2:
                    self.spec = {"dx": dx, "data": np.frombuffer(msg.data, "<f4", offset=32).reshape(ch, pts)}
                    self.nspec += 1

    async def send(self, **m):
        await self.ws.send_str(json.dumps(m))

    async def until(self, cond, timeout, what):
        t0 = time.monotonic()
        while not cond():
            if time.monotonic() - t0 > timeout:
                raise TimeoutError(what)
            await asyncio.sleep(0.05)

    async def fresh(self, n=3):
        n0 = self.nspec
        await self.until(lambda: self.nspec >= n0 + n, 15, "spectra")
        return self.spec


def leakage(spec, k):
    """Peak bin of channel 1 near k, and the level of the neighbouring bins below the peak (dB)."""
    d = spec["data"][0]
    j = int(np.argmax(d[k - 5:k + 6])) + k - 5
    return j, d[j] - max(d[j - 1], d[j + 1])


async def run():
    async with ClientSession() as http:
        t0 = time.monotonic()
        while True:
            try:
                ws = await http.ws_connect(f"http://127.0.0.1:{PORT}/ws")
                break
            except OSError:
                if time.monotonic() - t0 > 15:
                    raise
                await asyncio.sleep(0.2)
        p = Page(ws)
        task = asyncio.create_task(p.pump())
        await p.until(lambda: p.state is not None and p.state["input"] is not None and p.state["engine_live"], 20,
                      "engine live")
        fs = float(p.state["input"]["rate"])
        req = 1520.0
        print(f"sample rate {fs:.0f} Hz; tone asked for at {req} Hz, -30 dBFS, on output 1")
        await p.send(type="spectrum", nfft=8192, window="rect", average="none", action="restart")
        await asyncio.sleep(0.5)
        # lock off: the tone at the requested frequency, 0.41 bin from a bin centre
        await p.send(type="tone", on=True, freq_hz=req, dbfs=DBFS, channels=0xFFFFFFFF, lock_fft_bin=False)
        await p.until(lambda: p.state["tone"]["on"], 5, "tone on")
        await asyncio.sleep(1.0)
        k_off = req * 8192 / fs
        j, leak_off = leakage(await p.fresh(), int(round(k_off)))
        print(f"lock off: {p.state['tone']['freq_hz']} Hz ({k_off:.2f} bins); peak in bin {j}, neighbours "
              f"{leak_off:.1f} dB below it")
        # lock on at nfft 8192
        await p.send(type="tone", on=True, freq_hz=req, dbfs=DBFS, channels=0xFFFFFFFF, lock_fft_bin=True)
        await p.until(lambda: p.state["tone"].get("lock_fft_bin") and p.state["tone"].get("fft_bin") is not None, 5,
                      "lock")
        k1 = int(round(req * 8192 / fs))
        t = p.state["tone"]
        print(f"lock on, nfft 8192: state says {t['freq_hz']} Hz, bin {t['fft_bin']}; engine: {t.get('message')}")
        check("nfft 8192: bin in the state", t["fft_bin"], k1, 0)
        check("nfft 8192: tone frequency in the state (Hz)", t["freq_hz"], k1 * fs / 8192, 1e-9)
        check("nfft 8192: requested frequency kept (Hz)", t["requested_freq_hz"], req, 0)
        await asyncio.sleep(1.0)
        j, leak_on = leakage(await p.fresh(), k1)
        print(f"  received: peak in bin {j}, neighbours {leak_on:.1f} dB below it")
        check("nfft 8192: received peak in the snapped bin", j, k1, 0)
        at_least("nfft 8192: neighbours below the peak, lock on, more than lock off (dB)", leak_on - leak_off, 10.0)
        # nfft changes: the gateway snaps again and sets the playing tone again
        await p.send(type="spectrum", nfft=16384, action="restart")
        k2 = int(round(req * 16384 / fs))
        await p.until(lambda: p.state["tone"].get("fft_bin") == k2, 5, "re-snap")
        t = p.state["tone"]
        print(f"nfft 16384: state says {t['freq_hz']} Hz, bin {t['fft_bin']}, tone on {t['on']}")
        check("nfft 16384: bin in the state", t["fft_bin"], k2, 0)
        check("nfft 16384: tone frequency in the state (Hz)", t["freq_hz"], k2 * fs / 16384, 1e-9)
        check("nfft 16384: tone still on (1 = yes)", float(t["on"]), 1.0, 0)
        await asyncio.sleep(1.5)
        sp = await p.fresh()
        check("nfft 16384: spectrum bin width (Hz)", sp["dx"], fs / 16384, 1e-9)
        j, leak2 = leakage(sp, k2)
        print(f"  received: peak in bin {j}, neighbours {leak2:.1f} dB below it")
        check("nfft 16384: received peak in the snapped bin", j, k2, 0)
        await p.send(type="tone", on=False, lock_fft_bin=False)
        await p.until(lambda: not p.state["tone"]["on"], 5, "tone off")
        task.cancel()
        await ws.close()


def main():
    global PORT, DBFS
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8773)
    ap.add_argument("--dbfs", type=float, default=-30.0, help="the tone's level (dBFS peak)")
    a = ap.parse_args()
    PORT, DBFS = a.port, a.dbfs
    ENGINE = engine_bin()
    try:  # only one engine can run on a computer: never start a second one or stop another program's
        probe = Engine("binlock-probe")
        probe.connect()
        pid = probe.pid
        probe.close()
        print(f"an engine is already running (process {pid}); not started. Run this check when no engine runs.")
        sys.exit(2)
    except (EngineGone, FileNotFoundError, ValueError, OSError):
        pass
    logs = Path(tempfile.mkdtemp(prefix="scm-binlock-"))
    eng = subprocess.Popen([str(ENGINE / programs.ENGINE), "--capture-shared", "--render-shared"],
                           stdout=open(logs / "engine.txt", "w"), stderr=subprocess.STDOUT)
    gw = None
    try:
        time.sleep(1.5)
        gw = subprocess.Popen(gateway_command() + ["--port", str(PORT)],
                              stdout=open(logs / "gateway.txt", "w"), stderr=subprocess.STDOUT)
        asyncio.run(run())
    finally:
        if gw is not None:
            gw.terminate()
            gw.wait(5)
        try:
            e = Engine("binlock-stop")
            e.connect()
            if e.pid == eng.pid:  # SHUTDOWN only to the engine this check started
                e.command(L.CMD_SHUTDOWN)
            e.close()
            eng.wait(10)
        except (EngineGone, FileNotFoundError, ValueError, OSError, subprocess.TimeoutExpired):
            if eng.poll() is None:
                eng.kill()
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}; logs in {logs}")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
