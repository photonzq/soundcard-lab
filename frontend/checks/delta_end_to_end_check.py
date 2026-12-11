"""End-to-end check of the offset Delta through the gateway (framework_plan.md, Section 24.5; interfaces.md, Section 8):
starts the engine (both streams in shared mode) and the gateway, acts as the page over the WebSocket, and checks a
measurement from a noise burst (accepted, peak ratio, the part beyond the time stamps, the loop estimate of Eqs. 41
and 42), its repeatability, the offset set by hand and through the scope's field, the offset turning stale when the
input is reopened, and fresh again after a new measurement. Plays two to three noise bursts of 0.5 s at -20 dBFS
through the default output; measure through a loopback cable, or through the room for this check's acoustic form.
Refuses to start while another engine runs, and stops only the engine it started. Each check prints its value, the
reference, the error and the tolerance.

    python frontend/checks/delta_end_to_end_check.py [--port 8774] [--dbfs -20] [--seconds 0.5]"""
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
from end_to_end_check import FAILED, check, check_at_least, engine_bin  # noqa: E402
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

    async def measure(self, args):
        """Ask for a measurement and wait for its end; returns the delta record."""
        n0 = self.states
        await self.send(type="delta", action="measure", level_db=args.dbfs, seconds=args.seconds, outputs=0, input=0)
        await self.until(lambda: self.states > n0 and self.state["delta"]["measuring"], 5, "measuring")
        await self.until(lambda: not self.state["delta"]["measuring"], 30, "measurement done")
        d = self.state["delta"]
        print(f"  {d['message']}")
        return d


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
        p = Page(ws)
        task = asyncio.create_task(p.pump())
        await p.until(lambda: p.state is not None and p.state["input"] is not None and p.state["output"] is not None
                      and "delta" in p.state, 20, "state with input, output and delta")
        d = p.state["delta"]
        check("before any measurement the offset is not set (1 = yes)", float(d["source"] == "none"), 1.0, 0)
        rate = p.state["input"]["rate"]

        print("measurement from a noise burst")
        d = await p.measure(args)
        check("accepted: source measured (1 = yes)", float(d["source"] == "measured"), 1.0, 0)
        if d["source"] != "measured":
            task.cancel()
            return
        check_at_least("peak over the next peak (the gateway's acceptance ratio)", d["ratio"], 2.0)
        print(f"  offset {d['frames']:.3f} frames, coarse {d['coarse']:.1f}, quality {d['quality']:.3f}")
        outside = d["outside_ms"]
        print(f"  beyond the time stamps {outside:.2f} ms (Table 27 on this laptop: 26.0 to 98.6 ms)")
        # from -5 ms: the coarse offset from the time stamps carries about a millisecond of uncertainty (one session
        # gave -1.1 ms, repeatably); a wrong peak lies hundreds of milliseconds away
        check("beyond the time stamps within -5 to 200 ms (1 = yes)", float(-5.0 < outside < 200.0), 1.0, 0)
        check("loop estimate = queue + beyond the time stamps + 4 ms (ms)", d["loop_ms"],
              d["queue_ms"] + d["outside_ms"] + 4.0, 1e-6)
        check("crossover = 45 deg / (360 deg loop) (Hz)", d["crossover_hz"], 45.0 / (360.0 * d["loop_ms"] * 1e-3),
              1e-9)
        print(f"  loop {d['loop_ms']:.1f} ms (queue {d['queue_ms']:.1f} ms), crossover {d['crossover_hz']:.3f} Hz")
        check("the scope's offset follows (frames)", p.state["scope"]["delta"], d["frames"], 1e-9)
        check("not stale right after the measurement (1 = stale)", float(d["stale"]), 0.0, 0)
        first = d["frames"]

        print("repeatability: a second measurement")
        d = await p.measure(args)
        check("second measurement accepted (1 = yes)", float(d["source"] == "measured"), 1.0, 0)
        # one clock: Table 27 found at most 0.02 frames over 9.2 s; the room can move a little more
        check("second offset against the first (frames)", d["frames"], first, 0.5)

        print("set by hand, and through the scope's field")
        await p.send(type="delta", action="set", frames=1234.5)
        await p.until(lambda: p.state["delta"]["frames"] == 1234.5, 5, "set by hand")
        check("set by hand: source hand (1 = yes)", float(p.state["delta"]["source"] == "hand"), 1.0, 0)
        check("set by hand: the scope's offset (frames)", p.state["scope"]["delta"], 1234.5, 1e-9)
        await p.send(type="scope", delta=2000.0)
        await p.until(lambda: p.state["delta"]["frames"] == 2000.0, 5, "set through the scope")
        check("set through the scope: source hand (1 = yes)", float(p.state["delta"]["source"] == "hand"), 1.0, 0)

        print("reopen the input: the offset turns stale")
        key0 = p.state["delta"]["in_key"]
        await p.send(type="input", action="raw")
        await p.until(lambda: p.state["delta"]["stale"], 15, "stale after the reopen")
        print(f"  input key before {key0}, now {p.state['delta']['in_key']} (the record keeps the old one)")
        check("stale after the input was reopened (1 = yes)", float(p.state["delta"]["stale"]), 1.0, 0)
        await p.until(lambda: p.state["input"] is not None and p.state["input"]["state"] in ("running", 2, "2"), 15,
                      "input running again")
        await asyncio.sleep(1.0)
        d = await p.measure(args)
        check("measured again after the reopen: fresh (1 = stale)", float(d["stale"]), 0.0, 0)
        print(f"  offset after the reopen {d['frames']:.3f} frames (before {first:.3f}; a new session gives a new "
              f"offset)")
        task.cancel()
        await ws.close()
        return rate


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8774)
    ap.add_argument("--dbfs", type=float, default=-20.0)
    ap.add_argument("--seconds", type=float, default=0.5)
    args = ap.parse_args()
    bindir = engine_bin()
    try:  # only one engine can run on a computer: never start a second one or stop another program's
        probe = Engine("delta-check-probe")
        probe.connect()
        pid = probe.pid
        probe.close()
        print(f"an engine is already running (process {pid}); not started. Run this check when no engine runs.")
        sys.exit(2)
    except (EngineGone, FileNotFoundError, ValueError, OSError):
        pass
    logs = Path(tempfile.mkdtemp(prefix="scm-delta-check-"))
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
            e = Engine("delta-check-stop")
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
