"""Live check of the ASIO choices of the Settings dialog (notes/framework/framework_plan.md, Section 110.19): starts an
engine built with ASIO on a device's Windows endpoints in exclusive mode, starts the gateway, and acts as the page over
the WebSocket, sending what the dialog sends. Nothing is played.

1. The device list holds the ASIO driver in both directions (backend "asio", its buffer sizes, the preferred one).
2. The driver chosen in the input's list, at the rate and a buffer asked: both streams on it, named "ASIO: <driver>",
   mode ASIO, the buffer and rate asked; the gateway's reply; the live processing follows; the input runs at its rate.
3. Another buffer from the output's list: both streams reopened on the driver with it.
4. A Windows endpoint chosen in the input's list: the input on it in exclusive mode, the output back on the endpoint it
   used before the driver.
5. A buffer asked off the driver (ms), then the default (-1): the input's buffer_asked_ms follows.
6. The driver chosen in the output's list: both on it again; a mode in the output's list: off it again.
7. A driver that does not exist: refused, the streams as before.

    python frontend/checks/asio_switch_live_check.py [--port 8779] [--device E2x2] [--rate 192000]
                                                     [--driver "TOPPING Pro USB Audio Device"]

The engine comes from SCM_ENGINE_BIN or the preset builds (it must be built with ASIO: build.ps1 -Asio on), the gateway
from SCM_GATEWAY_BIN or its preset builds."""
import argparse
import asyncio
import json
import os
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


def check_true(name, ok, detail=""):
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}" + (f": {detail}" if detail else ""))


class Page:
    """The page's side of the WebSocket: keeps the newest state message and counts the traces."""

    def __init__(self, ws):
        self.ws = ws
        self.state = None
        self.states = 0
        self.frames = 0

    async def send(self, **m):
        await self.ws.send_str(json.dumps(m))

    async def pump(self):
        async for msg in self.ws:
            if msg.type == WSMsgType.BINARY:
                self.frames += 1
            elif msg.type == WSMsgType.TEXT:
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
            except (KeyError, TypeError):
                pass  # a stream is being reopened: none for a moment
            if time.monotonic() - t0 > timeout:
                print(f"  (timed out after {timeout} s waiting for {what})")
                return False
            await asyncio.sleep(0.05)

    async def request(self, kind, cond, what, timeout=20.0, **m):
        """Send an input or output message, wait for the engine's reply to reach the state and then for `cond`."""
        n0 = self.states
        await self.send(type=kind, **m)
        await self.wait(lambda: self.states > n0 + 2, 5, "state after the request")
        key = "input_message" if kind == "input" else "output_message"
        await self.wait(lambda: self.state.get(key, "") not in ("", "reopening the input"), timeout, "the reply")
        ok = await self.wait(cond, timeout, what)
        return ok, self.state.get(key, "")

    async def live_again(self, what):
        """After a reopen: the engine computes the traces again for the new input, and the gateway sends them."""
        ok = await self.wait(lambda: self.state["engine_live"] is True, 10, "engine_live")
        n0 = self.frames
        ok2 = await self.wait(lambda: self.frames >= n0 + 3, 10, "traces")
        check_true(f"{what}: the live processing followed (engine_live, traces)", ok and ok2,
                   f"engine_live {self.state.get('engine_live')}, {self.frames - n0} traces")


def streams(page):
    s = page.state
    out = []
    for d in ("input", "output"):
        x = s.get(d)
        out.append("none" if x is None else
                   f"{d} {x['device']} [{x['device_id']}], {x['share_mode']}, asio {x.get('asio')}, {x['rate']} Hz, "
                   f"buffer {x['buffer_frames']} frames, asked {x.get('buffer_asked_ms')} ms, {x['state']}")
    return "; ".join(out)


def both_on(page, driver_id, rate=None, frames=None):
    s = page.state
    ok = all(s[d] is not None and s[d]["device_id"] == driver_id and s[d].get("asio") is True
             and s[d]["state"] == "running" for d in ("input", "output"))
    if ok and rate:
        ok = all(s[d]["rate"] == rate for d in ("input", "output"))
    if ok and frames:
        ok = all(s[d]["buffer_frames"] == frames for d in ("input", "output"))
    return ok


async def measured_rate(page, rate):
    """The input's measured rate after a few seconds on the driver: within 0.1 % of the rate (the stream runs)."""
    await asyncio.sleep(3.0)
    m = page.state["input"]["measured_rate_hz"]
    check_true(f"  the input runs at its rate (measured {m:.1f} Hz, {rate} Hz within 0.1 %)",
               abs(m - rate) <= 1e-3 * rate)


async def run(args):
    page_url = f"http://127.0.0.1:{args.port}"
    driver_id = "asio:" + args.driver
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
        ok = await page.wait(lambda: page.state["input"]["state"] == "running"
                             and page.state["output"]["state"] == "running", 15, "both streams")
        check_true("the engine runs on the Windows endpoints", ok, streams(page) if page.state else "no state")
        if not ok:
            return
        endpoint_in = page.state["input"]["device_id"]
        endpoint_out = page.state["output"]["device_id"]

        print("1. The device list")
        dv = page.state["devices"]
        drv = [d for d in dv["inputs"] + dv["outputs"] if d["id"] == driver_id]
        check_true("the driver is listed in both directions, backend asio",
                   len(drv) == 2 and all(d.get("backend") == "asio" for d in drv),
                   f"{[(d['direction'], d['name'], d.get('backend')) for d in drv]}")
        if len(drv) != 2:
            return
        sizes, preferred = drv[0]["sizes"], drv[0]["preferred_size"]
        check_true(f"  its buffer sizes and preferred size (sizes {sizes}, preferred {preferred})",
                   len(sizes) > 1 and preferred in sizes and drv[1]["sizes"] == sizes)
        check_true(f"  its rates hold {args.rate} Hz ({drv[0]['rates']})", args.rate in drv[0]["rates"])
        small = 256 if 256 in sizes else sizes[len(sizes) // 2]
        other = 512 if 512 in sizes and small != 512 else sizes[-1]

        print("2. The driver chosen in the input's list")
        ok, reply = await page.request("input", lambda: both_on(page, driver_id, args.rate, small), "both on the driver",
                                       action="asio", device=driver_id, rate=args.rate, buffer=small)
        print(f"  reply: {reply}; {streams(page)}")
        check_true(f"both streams on the driver at {args.rate} Hz with {small} frames", ok)
        check_true("  the reply says both reopened", reply == "input and output reopened", reply)
        check_true("  the streams are named ASIO: and the driver",
                   all(page.state[d]["device"] == "ASIO: " + args.driver for d in ("input", "output")),
                   page.state["input"]["device"])
        used = [d for d in page.state["devices"]["inputs"] + page.state["devices"]["outputs"] if d["in_use"]]
        check_true("  the device list marks the driver in use in both directions",
                   len(used) == 2 and all(d["id"] == driver_id for d in used), f"{[d['id'] for d in used]}")
        # the driver's records written again from the open stream: its rate, and its sizes at that rate (Section 110.20)
        check_true(f"  the driver's records describe it at {args.rate} Hz (before the switch: {drv[0]['rate']} Hz, "
                   f"preferred {preferred}; now preferred {used[0]['preferred_size'] if used else '?'} frames)",
                   len(used) == 2 and all(d["rate"] == args.rate and d["preferred_size"] in d["sizes"] for d in used))
        await page.live_again("on the driver")
        await measured_rate(page, args.rate)

        print("3. Another buffer from the output's list")
        ok, reply = await page.request("output", lambda: both_on(page, driver_id, args.rate, other), "the new buffer",
                                       mode="asio", device=driver_id, buffer=other)
        print(f"  reply: {reply}; {streams(page)}")
        check_true(f"both streams on the driver with {other} frames, the rate kept", ok)
        await page.live_again("the new buffer")

        print("4. A Windows endpoint chosen in the input's list")
        ok, reply = await page.request(
            "input", lambda: page.state["input"]["device_id"] == endpoint_in and not page.state["input"].get("asio")
            and page.state["output"]["device_id"] == endpoint_out and page.state["input"]["state"] == "running"
            and page.state["output"]["state"] == "running", "off the driver", action="exclusive", device=endpoint_in)
        print(f"  reply: {reply}; {streams(page)}")
        check_true("the input on its endpoint, the output back on the one it used before the driver", ok)
        check_true("  exclusive mode for both, as before the driver",
                   page.state["input"]["share_mode"] == "exclusive" and page.state["output"]["share_mode"] == "exclusive")
        await page.live_again("off the driver")

        print("5. A buffer off the driver")
        ok, reply = await page.request("input", lambda: page.state["input"]["buffer_asked_ms"] == 20
                                       and page.state["input"]["state"] == "running", "20 ms asked",
                                       action="exclusive", device=endpoint_in, buffer=20)
        b = page.state["input"]
        print(f"  reply: {reply}; {streams(page)}")
        check_true(f"the input asked for 20 ms (in use {b['buffer_frames']} frames = "
                   f"{1000 * b['buffer_frames'] / b['rate']:.3f} ms)", ok)
        ok, reply = await page.request("input", lambda: page.state["input"]["buffer_asked_ms"] == 0
                                       and page.state["input"]["state"] == "running", "the default",
                                       action="exclusive", device=endpoint_in, buffer=-1)
        print(f"  reply: {reply}; {streams(page)}")
        check_true("  the default asked again (-1): buffer_asked_ms 0", ok)

        print("6. The driver chosen in the output's list, then a mode")
        ok, reply = await page.request("output", lambda: both_on(page, driver_id), "both on the driver",
                                       mode="asio", device=driver_id, rate=args.rate)
        print(f"  reply: {reply}; {streams(page)}")
        check_true(f"both streams on the driver again, with the size asked so far ({other} frames)",
                   ok and both_on(page, driver_id, args.rate, other))
        await page.live_again("on the driver from the output's list")
        ok, reply = await page.request(
            "output", lambda: not page.state["output"].get("asio") and page.state["output"]["device_id"] == endpoint_out
            and page.state["input"]["device_id"] == endpoint_in and page.state["output"]["state"] == "running",
            "off the driver", mode="exclusive", device=driver_id)
        print(f"  reply: {reply}; {streams(page)}")
        check_true("Exclusive in the output's list: both back on the endpoints used before the driver", ok)

        print("7. A driver that does not exist")
        before = (page.state["input"]["device_id"], page.state["output"]["device_id"])
        ok, reply = await page.request("input", lambda: page.state["input_message"] != "reopening the input"
                                       and page.state["input"] is not None and page.state["output"] is not None
                                       and page.state["input"]["state"] == "running", "a reply",
                                       action="asio", device="asio:No such driver here")
        print(f"  reply: {reply}; {streams(page)}")
        check_true("refused with the reply ASIO failed", reply == "ASIO failed; see the console", reply)
        check_true("  the streams as before, running",
                   (page.state["input"]["device_id"], page.state["output"]["device_id"]) == before
                   and page.state["output"]["state"] == "running")
        await ws.close()
        task.cancel()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--port", type=int, default=8779)
    ap.add_argument("--device", default="E2x2", help="a word of the Windows endpoints' names (the engine's device options)")
    ap.add_argument("--rate", type=int, default=192000)
    ap.add_argument("--driver", default="TOPPING Pro USB Audio Device", help="the ASIO driver's name in the registry")
    args = ap.parse_args()
    if os.name != "nt":
        print("ASIO is a Windows interface: nothing to check here")
        return 0
    if programs.engines_running():
        print("an engine runs already: stop it first")
        return 1
    bindir = programs.engine_dir()
    logdir = Path(tempfile.mkdtemp(prefix="scm-asio-switch-"))
    print(f"engine {bindir / programs.ENGINE}; logs in {logdir}")
    elog = open(logdir / "engine.txt", "w")
    glog = open(logdir / "gateway.txt", "w")
    eargs = ["--capture-device", args.device, "--render-device", args.device, "--rate", str(args.rate)]
    eng = subprocess.Popen([str(bindir / programs.ENGINE)] + eargs, stdout=elog, stderr=subprocess.STDOUT)
    gw = None
    try:
        t0 = time.monotonic()
        while True:  # the engine is up once its directory names it
            pid = None
            try:
                probe = Engine("asio-switch-probe").connect()
                pid = probe.pid
                probe.close()
            except EngineGone:
                pass
            if pid == eng.pid:
                break
            if eng.poll() is not None or time.monotonic() - t0 > 20:
                raise RuntimeError(f"the engine did not start; see {logdir / 'engine.txt'}")
            time.sleep(0.2)
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)], stdout=glog, stderr=subprocess.STDOUT)
        asyncio.run(run(args))
    finally:
        if gw is not None:
            gw.terminate()
            gw.wait(5)
        try:
            e = Engine("asio-switch-stop").connect()
            r = e.command(L.CMD_SHUTDOWN)
            print(f"engine: {r['reply']}")
            e.close()
            eng.wait(15)
        except Exception as ex:
            print(f"engine did not stop by command ({ex}); terminating it")
            eng.terminate()
        elog.close()
        glog.close()
    asio_lines = [l.rstrip() for l in open(logdir / "engine.txt", errors="replace") if "ASIO" in l]
    print("the engine's ASIO lines:")
    for l in asio_lines:
        print("  " + l)
    if not FAILED:
        shutil.rmtree(logdir, ignore_errors=True)
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}; logs in {logdir}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
