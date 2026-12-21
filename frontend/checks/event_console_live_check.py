"""Live check of the engine's console lines for runs of exact zeros (framework_plan.md, Section 110.21): starts the
engine on the E2x2's digital loop through WASAPI in exclusive mode (output "Playback 3/4", input "Loopback 1/2", which
returns what plays there sample for sample) and the gateway, plays tone 1 on the loop, stops it and starts it again,
and reads the engine's console. The stop begins a run of exact zeros on both loop channels: one line when it has
passed 10 frames and one with its length when the tone comes back, each naming the run's first frame and its local
time to the millisecond. That time must lie after the stop by no more than the loop's delay and a margin, and the
length must match the time the tone was off within the same margin. With --asio the engine then moves both
directions onto the E2x2's ASIO driver (code 60, mode 3) and the check does the same on output 3 and input 3.
Nothing reaches the analog outputs: only the digital loop's channels play.

    python frontend/checks/event_console_live_check.py [--port 8785] [--rate 48000] [--asio]
                                                       [--driver "TOPPING Pro USB Audio Device"]

The engine comes from SCM_ENGINE_BIN or the preset builds (with --asio built with ASIO: build.ps1 -Asio on), the
gateway from SCM_GATEWAY_BIN or its preset builds."""
import argparse
import asyncio
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession, WSMsgType

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
from scm_client import programs  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402
from gateway_cmd import gateway_command  # noqa: E402

FAILED = []
# The engine's lines (engine_main.cpp, events_to_console): a run that has passed 10 frames, and one that has ended.
STARTED = re.compile(r"input: (?P<who>.+?) exactly zero from (?P<t>\d\d:\d\d:\d\d\.\d\d\d), longer than (?P<flag>\d+) "
                     r"frames so far \(frame (?P<frame>\d+)\)")
ENDED = re.compile(r"input: (?P<who>.+?) exactly zero from (?P<t>\d\d:\d\d:\d\d\.\d\d\d) for (?P<len>\d+) frames"
                   r".*\(frame (?P<frame>\d+)\)")


def check(name, value, reference, tolerance, unit=""):
    err = abs(value - reference)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.6g}{unit}, reference {reference:.6g}{unit}, "
          f"error {err:.3g}{unit}, tolerance {tolerance:.3g}{unit}")


def check_true(name, ok, detail=""):
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}" + (f": {detail}" if detail else ""))


class Page:
    """The page's side of the WebSocket: keeps the newest state message."""

    def __init__(self, ws):
        self.ws = ws
        self.state = None
        self.states = 0

    async def send(self, **m):
        await self.ws.send_str(json.dumps(m))

    async def pump(self):
        async for msg in self.ws:
            if msg.type == WSMsgType.TEXT:
                m = json.loads(msg.data)
                if m.get("type") == "state":
                    self.state = m
                    self.states += 1

    async def wait(self, cond, timeout, what):
        t0 = time.monotonic()
        while True:
            try:
                if cond():
                    return True
            except (KeyError, TypeError, AttributeError):
                pass  # a stream is being reopened: none for a moment
            if time.monotonic() - t0 > timeout:
                print(f"  (timed out after {timeout} s waiting for {what})")
                return False
            await asyncio.sleep(0.05)


def local_seconds(clock_text, near):
    """The local time "HH:MM:SS.mmm" as seconds of the epoch, on the day of `near` (seconds of the epoch)."""
    day = datetime.datetime.fromtimestamp(near).date()
    t = datetime.datetime.strptime(clock_text, "%H:%M:%S.%f").time()
    return datetime.datetime.combine(day, t).timestamp()


def lines_after(path, offset):
    with open(path, encoding="utf-8", errors="replace") as f:
        f.seek(offset)
        text = f.read()
    return text.splitlines()


async def one_loop(page, elog, label, mask, who_expected, rate, margin_s):
    """Tone on the loop, off for 1.5 s, on again: the run of zeros the stop begins, as the console says it."""
    print(f"{label}")
    await page.send(type="tone", on=True, freq_hz=997.0, dbfs=-20.0, channels=mask)
    await asyncio.sleep(1.0)
    offset = os.path.getsize(elog)
    t_stop = time.time()
    await page.send(type="tone", on=False, freq_hz=997.0, dbfs=-20.0, channels=mask)
    await asyncio.sleep(1.5)
    t_start = time.time()
    await page.send(type="tone", on=True, freq_hz=997.0, dbfs=-20.0, channels=mask)
    await asyncio.sleep(1.0)
    lines = lines_after(elog, offset)
    started = [m for m in (STARTED.search(l) for l in lines) if m]
    ended = [m for m in (ENDED.search(l) for l in lines) if m]
    for l in lines:
        if "exactly zero" in l:
            print(f"  console: {l.strip()}")
    check_true("one line when the run passed 10 frames, one when it ended", len(started) == 1 and len(ended) == 1,
               f"{len(started)} and {len(ended)}")
    if not started or not ended:
        return
    s, e = started[0], ended[0]
    check_true(f"the lines name {who_expected}", s["who"] == who_expected and e["who"] == who_expected,
               f"'{s['who']}', '{e['who']}'")
    check_true("both name the same first frame and time", s["frame"] == e["frame"] and s["t"] == e["t"],
               f"frame {s['frame']} and {e['frame']}, {s['t']} and {e['t']}")
    t_run = local_seconds(s["t"], t_stop)
    check(f"the run's start after the stop (s; the loop's delay, at most {margin_s} s)", t_run - t_stop,
          margin_s / 2, margin_s / 2 + 0.02, " s")
    off = int(e["len"]) / rate
    check("the run's length against the time the tone was off (s)", off, t_start - t_stop, margin_s, " s")
    await page.send(type="tone", on=False, freq_hz=997.0, dbfs=-20.0, channels=mask)
    await asyncio.sleep(0.3)


async def run(args, elog):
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
        ok = await page.wait(lambda: page.state["input"]["state"] == "running"
                             and page.state["output"]["state"] == "running", 15, "both streams")
        check_true("the engine runs on the E2x2's digital loop", ok,
                   f"input {page.state['input']['device']}, output {page.state['output']['device']}"
                   if page.state and page.state.get("input") and page.state.get("output") else "no streams")
        if not ok:
            return
        await asyncio.sleep(1.0)
        # WASAPI, exclusive and timer-driven: buffers of 200 ms each way and the output's queue of 100 ms
        await one_loop(page, elog, "1. WASAPI: tone 1 on Playback 3/4, read on Loopback 1/2", 3, "all 2 channels",
                       args.rate, 0.8)
        if args.asio:
            driver = "asio:" + args.driver
            await page.send(type="input", action="asio", device=driver, rate=args.rate, buffer=256)
            ok = await page.wait(lambda: page.state["input"].get("asio") and page.state["output"].get("asio")
                                 and page.state["input"]["state"] == "running", 20, "the driver")
            check_true("both directions on the ASIO driver", ok, page.state.get("input_message", ""))
            if ok:
                await asyncio.sleep(1.0)
                await one_loop(page, elog, "2. ASIO: tone 1 on output 3, read on input 3", 4, "channel 3",
                               args.rate, 0.3)
        await ws.close()
        task.cancel()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--port", type=int, default=8785)
    ap.add_argument("--rate", type=int, default=48000)
    ap.add_argument("--asio", action="store_true", help="also check on the E2x2's ASIO driver")
    ap.add_argument("--driver", default="TOPPING Pro USB Audio Device", help="the ASIO driver's name in the registry")
    args = ap.parse_args()
    if os.name != "nt":
        print("the E2x2's WASAPI endpoints and its ASIO driver are Windows': nothing to check here")
        return 0
    if programs.engines_running():
        print("an engine runs already: stop it first")
        return 1
    bindir = programs.engine_dir()
    logdir = Path(tempfile.mkdtemp(prefix="scm-event-console-"))
    print(f"engine {bindir / programs.ENGINE}; logs in {logdir}")
    elog = logdir / "engine.txt"
    ef = open(elog, "w")
    gf = open(logdir / "gateway.txt", "w")
    eargs = ["--capture-device", "Loopback 1/2", "--render-device", "Playback 3/4", "--rate", str(args.rate)]
    eng = subprocess.Popen([str(bindir / programs.ENGINE)] + eargs, stdout=ef, stderr=subprocess.STDOUT)
    gw = None
    try:
        t0 = time.monotonic()
        while True:  # the engine is up once its directory names it
            pid = None
            try:
                probe = Engine("event-console-probe").connect()
                pid = probe.pid
                probe.close()
            except EngineGone:
                pass
            if pid == eng.pid:
                break
            if eng.poll() is not None or time.monotonic() - t0 > 20:
                raise RuntimeError(f"the engine did not start; see {elog}")
            time.sleep(0.2)
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)], stdout=gf, stderr=subprocess.STDOUT)
        asyncio.run(run(args, elog))
    finally:
        if gw is not None:
            gw.terminate()
            gw.wait(5)
        try:
            e = Engine("event-console-stop").connect()
            r = e.command(L.CMD_SHUTDOWN)
            print(f"engine: {r['reply']}")
            e.close()
            eng.wait(15)
        except Exception as ex:
            print(f"engine did not stop by command ({ex}); terminating it")
            eng.terminate()
        ef.close()
        gf.close()
    if not FAILED:
        shutil.rmtree(logdir, ignore_errors=True)
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}; logs in {logdir}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
