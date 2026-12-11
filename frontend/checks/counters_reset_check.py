"""Live check of the streams' counters reset (command 66; interfaces.md, Section 8): starts the engine (both streams in
shared mode, nothing played: the output renders silence) and the gateway, acts as the page over the WebSocket, and
checks that a reset of the input's counters brings its packet count back to what arrives after the reset while the
output's count keeps rising, that a reset of the output's counters does the same for the output, and that the gateway's
reply reaches the state. Refuses to start while another engine runs, and stops only the engine it started. Each check
prints its value, the reference, the error and the tolerance.

    python frontend/checks/counters_reset_check.py [--port 8776]"""
import argparse
import asyncio
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession, WSMsgType

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from end_to_end_check import FAILED, check, engine_bin  # noqa: E402
from scm_client import programs  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402
from gateway_cmd import gateway_command  # noqa: E402


class Page:
    def __init__(self, ws):
        self.ws, self.state, self.states = ws, None, 0

    async def pump(self):
        async for msg in self.ws:
            if msg.type == WSMsgType.TEXT:
                m = json.loads(msg.data)
                if m["type"] == "state":
                    self.state = m
                    self.states += 1

    async def send(self, **m):
        await self.ws.send_str(json.dumps(m))

    async def until(self, cond, timeout, what):
        t0 = time.monotonic()
        while not cond():
            if time.monotonic() - t0 > timeout:
                raise TimeoutError(what)
            await asyncio.sleep(0.05)

    def packets(self, which):
        s = self.state[which]
        return s["counters"]["packets"] if s else None


async def reset_and_follow(page, streams, label):
    """Reset `streams` after 3 s in which both counts grow past what 1.5 s brings; returns the packet counts of input
    and output before, and 1.5 s after the reset."""
    await asyncio.sleep(3.0)
    before = (page.packets("input"), page.packets("output"))
    old = page.state.get("counters_message", "")
    await page.send(type="counters", action="reset", streams=streams)
    await page.until(lambda: page.state.get("counters_message", "") != old, 5, "the gateway's reply")
    print(f"  {label}: gateway: {page.state['counters_message']}")
    await asyncio.sleep(1.5)
    after = (page.packets("input"), page.packets("output"))
    print(f"  {label}: packets before input {before[0]}, output {before[1]}; 1.5 s after input {after[0]}, "
          f"output {after[1]}")
    return before, after


async def run(args):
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
        await page.send(type="views", scope=False, spectrum=False, spectrogram=False)
        await page.until(lambda: page.state is not None and page.state["input"] and page.state["output"], 20,
                         "both streams")
        print("reset of the input's counters")
        before, after = await reset_and_follow(page, "input", "input")
        # after the reset the input counts only what arrived since: fewer than before, unless the stream had run less
        # than 1.5 s; the output was not reset and keeps rising
        check("input packets fell back after its reset (1 = yes)", float(after[0] < before[0]), 1.0, 0)
        check("output packets kept rising (1 = yes)", float(after[1] > before[1]), 1.0, 0)
        print("reset of the output's counters")
        before, after = await reset_and_follow(page, "output", "output")
        check("output packets fell back after its reset (1 = yes)", float(after[1] < before[1]), 1.0, 0)
        check("input packets kept rising (1 = yes)", float(after[0] > before[0]), 1.0, 0)
        print("reset of both")
        before, after = await reset_and_follow(page, "both", "both")
        check("both fell back (1 = yes)", float(after[0] < before[0] and after[1] < before[1]), 1.0, 0)
        check("the reply names both streams (1 = yes)", float("input and output" in page.state["counters_message"]),
              1.0, 0)
        task.cancel()
        await ws.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8776)
    args = ap.parse_args()
    bindir = engine_bin()
    try:  # only one engine can run on a computer: never start a second one or stop another program's
        probe = Engine("counters-check-probe")
        probe.connect()
        pid = probe.pid
        probe.close()
        print(f"an engine is already running (process {pid}); not started. Run this check when no engine runs.")
        sys.exit(2)
    except (EngineGone, FileNotFoundError, ValueError, OSError):
        pass
    logs = Path(tempfile.mkdtemp(prefix="scm-counters-check-"))
    eng = subprocess.Popen([str(bindir / programs.ENGINE), "--capture-shared", "--render-shared"],
                           stdout=open(logs / "engine.log", "w"), stderr=subprocess.STDOUT)
    gw = None
    try:
        time.sleep(1.5)
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)],
                              stdout=open(logs / "gateway.log", "w"), stderr=subprocess.STDOUT)
        asyncio.run(run(args))
    finally:
        if gw is not None:
            gw.terminate()
            gw.wait(5)
        try:
            e = Engine("counters-check-stop")
            e.connect()
            if e.pid == eng.pid:  # SHUTDOWN only to the engine this check started
                e.command(L.CMD_SHUTDOWN)
            e.close()
            eng.wait(10)
        except (EngineGone, FileNotFoundError, ValueError, OSError, subprocess.TimeoutExpired):
            if eng.poll() is None:
                eng.kill()
        print("logs in", logs)
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
