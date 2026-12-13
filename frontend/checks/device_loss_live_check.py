"""Live check: a lost audio device leaves the engine running, the results exportable, and the stream reopenable
(notes/framework/framework_plan.md, Section 61; interfaces.md, Section 8.12); an engine started without a device runs
on and opens one from the pages (Section 62).

Three runs. The third starts the engine with endpoint indexes that name none (an interface unplugged at the start): the
engine keeps running, the status says "no input device open", and the main page's Device list opens an input (results
arrive) and an output, as code 60 and 64 open a stream when none is open. The first two each with its own engine started in shared mode with SCM_TEST_DEVICE_LOSS, which ends one stream a few
seconds after the start exactly as a lost device ends it (its thread stopped, LOOP_DEVICE_LOST, EV_DEVICE_LOST):

- the input: the input stream turns "device lost" and the engine keeps beating; every page's status names the device
  as an error; the scope's and the spectrum's CSV downloads still answer with the results the engine had; Reopen (the
  input in its mode, the same device) brings the stream back to "running" and the status off "error";
- the output: the output stream turns "device lost"; the status names it; a tone is refused with "output device
  disconnected" (the engine's reply holds 31 characters); Reopen (the output in its mode, the same device) brings it back.

No tone has to reach the input, so the check runs without a loopback cable; it needs an input and an output device and
no other engine running. Each check prints value, reference, error and tolerance.

    python frontend/checks/device_loss_live_check.py [--port 8790] [--after 4]
"""
import argparse
import asyncio
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession, WSMsgType

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from end_to_end_check import FAILED, engine_bin  # noqa: E402
from scm_client import programs  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402
from gateway_cmd import gateway_command, gateway_name  # noqa: E402


def check_true(name, ok, detail=""):
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {1 if ok else 0}, reference 1{(' (' + detail + ')') if detail else ''}")


class Page:
    """A page's side of the WebSocket: the newest state."""

    def __init__(self, ws):
        self.ws = ws
        self.state = None

    async def send(self, **m):
        await self.ws.send_str(json.dumps(m))

    async def pump(self):
        async for msg in self.ws:
            if msg.type == WSMsgType.TEXT:
                m = json.loads(msg.data)
                if m.get("type") == "state":
                    self.state = m

    async def wait(self, cond, timeout):
        t0 = time.monotonic()
        while time.monotonic() - t0 < timeout:
            try:
                if self.state is not None and cond(self.state):
                    return True
            except (KeyError, TypeError, IndexError):
                pass
            await asyncio.sleep(0.05)
        return False


def stream_state(st, which):
    return (st.get(which) or {}).get("state")


def input_mode(st):
    """The input's mode as the main page's Mode list shows it (app.js, showDevices)."""
    i = st.get("input") or {}
    if i.get("share_mode") == "exclusive":
        return "exclusive"
    return "raw" if (i.get("processing") or {}).get("raw_active") else "default"


async def run_input(page, http, port, after):
    print("the input lost")
    await page.send(type="views", scope=True, spectrum=True, spectrogram=False, persist=False, readout=True)
    ok = await page.wait(lambda s: stream_state(s, "input") == "running", 10)
    check_true("the input runs before the loss", ok)
    t0 = time.monotonic()
    have = {"scope": False, "spectrum": False}
    while time.monotonic() - t0 < after - 0.5 and not all(have.values()):  # results before the loss
        for key in have:
            async with http.get(f"http://127.0.0.1:{port}/api/trace/{key}.csv") as r:
                have[key] = r.status == 200
        await asyncio.sleep(0.3)
    check_true("the scope and the spectrum have results before the loss", all(have.values()), str(have))
    ok = await page.wait(lambda s: stream_state(s, "input") == "device lost", after + 10)
    check_true("the input stream turns 'device lost'", ok, str(stream_state(page.state or {}, "input")))
    hb0 = (page.state.get("engine") or {}).get("heartbeat_ms")
    await asyncio.sleep(2.0)
    st = page.state
    check_true("the engine keeps running: still attached, its heartbeat still fresh",
               st.get("engine") is not None and (st["engine"].get("heartbeat_ms") or 1e9) < 1500,
               f"heartbeat_ms {hb0} then {(st.get('engine') or {}).get('heartbeat_ms')}")
    check_true("the status names the lost input device as an error",
               st.get("level") == "error" and "input device was disconnected" in st.get("status", ""),
               f"{st.get('level')}: {st.get('status')}")
    check_true("the status's detail says what to do (Reopen)", "Reopen" in st.get("status_detail", ""),
               st.get("status_detail", "")[:80])
    for key in ("scope", "spectrum", "measurements"):
        async with http.get(f"http://127.0.0.1:{port}/api/trace/{key}.csv") as r:
            body = await r.text()
            check_true(f"{key}.csv still downloads after the loss", r.status == 200 and body.startswith("#"),
                       f"HTTP {r.status}")
    await page.send(type="input", action=input_mode(st))  # the main page's Reopen: no device, the same one
    ok = await page.wait(lambda s: stream_state(s, "input") == "running", 15)
    check_true("Reopen brings the input back to 'running'", ok, str(stream_state(page.state or {}, "input")))
    ok = await page.wait(lambda s: s.get("level") != "error", 10)
    check_true("  and the status leaves 'error'", ok, f"{page.state.get('level')}: {page.state.get('status')}")


async def run_output(page, http, port, after):
    print("the output lost")
    await page.send(type="views", scope=False, spectrum=False, spectrogram=False, persist=False, readout=True)
    ok = await page.wait(lambda s: stream_state(s, "output") == "running", 10)
    check_true("the output runs before the loss", ok)
    ok = await page.wait(lambda s: stream_state(s, "output") == "device lost", after + 10)
    check_true("the output stream turns 'device lost'", ok, str(stream_state(page.state or {}, "output")))
    await asyncio.sleep(1.5)
    st = page.state
    check_true("the status names the lost output device as an error",
               st.get("level") == "error" and "output device was disconnected" in st.get("status", ""),
               f"{st.get('level')}: {st.get('status')}")
    check_true("the engine keeps running", st.get("engine") is not None)
    await page.send(type="tone", on=True, freq_hz=1000.0, dbfs=-30.0, channels=1, lock_fft_bin=False)
    ok = await page.wait(lambda s: "output device disconnected" in ((s.get("tone") or {}).get("message") or ""), 5)
    check_true("a tone is refused: 'output device disconnected'", ok,
               str((page.state.get("tone") or {}).get("message")))
    mode = (st.get("output") or {}).get("share_mode", "shared")
    await page.send(type="output", mode=mode, device="")  # the Reopen button: the same device
    ok = await page.wait(lambda s: stream_state(s, "output") == "running", 15)
    check_true("Reopen brings the output back to 'running'", ok, str(stream_state(page.state or {}, "output")))


def pick(devices, linux):
    """The device a page would choose: PipeWire's default on Linux (shared mode takes only it), else the first."""
    if linux:
        for d in devices:
            if d.get("id") == "default":
                return d
    return devices[0] if devices else None


async def run_none(page, http, port):
    print("no device at the start")
    linux = sys.platform.startswith("linux")
    ok = await page.wait(lambda s: s.get("engine") is not None, 10)
    check_true("the engine runs although its endpoints were missing at the start", ok)
    ok = await page.wait(lambda s: s.get("status") == "no input device open", 10)
    st = page.state or {}
    check_true("the status says no input device is open", ok, f"{st.get('level')}: {st.get('status')}")
    check_true("  its detail says how to choose one", "Refresh the device list" in st.get("status_detail", ""),
               st.get("status_detail", "")[:80])
    check_true("no input and no output stream in the state", st.get("input") is None and st.get("output") is None)
    devs = st.get("devices") or {}
    din, dout = pick(devs.get("inputs") or [], linux), pick(devs.get("outputs") or [], linux)
    check_true("the device list offers an input and an output", din is not None and dout is not None,
               f"{len(devs.get('inputs') or [])} inputs, {len(devs.get('outputs') or [])} outputs")
    if din is None or dout is None:
        return
    await page.send(type="views", scope=True, spectrum=True, spectrogram=False, persist=False, readout=True)
    await page.send(type="input", action="default" if linux else "raw", device=din["id"])  # the Device list's choice
    ok = await page.wait(lambda s: stream_state(s, "input") == "running", 15)
    check_true("choosing the input opens it ('running')", ok, f"{din.get('name')}: {page.state.get('input_message')}")
    have = False
    t0 = time.monotonic()
    while time.monotonic() - t0 < 10 and not have:
        async with http.get(f"http://127.0.0.1:{port}/api/trace/spectrum.csv") as r:
            have = r.status == 200
        await asyncio.sleep(0.3)
    check_true("  and results arrive (spectrum.csv answers)", have)
    await page.send(type="output", mode="shared", device=dout["id"])
    ok = await page.wait(lambda s: stream_state(s, "output") == "running", 15)
    check_true("choosing the output opens it ('running')", ok, f"{dout.get('name')}: {page.state.get('output_message')}")


async def session(args, which):
    async with ClientSession() as http:
        ws = None
        for _ in range(60):  # the gateway answers within a few seconds
            try:
                ws = await http.ws_connect(f"http://127.0.0.1:{args.port}/ws")
                break
            except Exception:  # noqa: BLE001 - not listening yet
                await asyncio.sleep(0.25)
        if ws is None:
            raise RuntimeError("the gateway did not answer")
        page = Page(ws)
        pump = asyncio.ensure_future(page.pump())
        try:
            if which == "input":
                await run_input(page, http, args.port, args.after)
            elif which == "none":
                await run_none(page, http, args.port)
            else:
                await run_output(page, http, args.port, args.after)
        finally:
            pump.cancel()
            await ws.close()


def one_run(args, which, logs):
    import os
    env = dict(os.environ) if which == "none" else dict(os.environ, SCM_TEST_DEVICE_LOSS=f"{which}:{args.after}")
    elog = open(logs / f"engine-{which}.log", "w")
    glog = open(logs / f"gateway-{which}.log", "w")
    # "none": endpoint indexes that name nothing, as an interface unplugged at the start
    extra = ["--capture-device", "99", "--render-device", "99"] if which == "none" else []
    eng = subprocess.Popen([str(engine_bin() / programs.ENGINE), "--capture-shared", "--render-shared"] + extra,
                           stdout=elog, stderr=subprocess.STDOUT, env=env)
    gw = None
    try:
        time.sleep(1.5)
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)], stdout=glog, stderr=subprocess.STDOUT)
        asyncio.run(session(args, which))
    except Exception as e:  # noqa: BLE001 - a run that stops early counts as a failed check
        FAILED.append(f"{which} run stopped: {e!r}")
        print(f"  FAIL {which} run stopped: {e!r}")
    finally:
        if gw is not None:
            gw.terminate()
            try:
                gw.wait(5)
            except subprocess.TimeoutExpired:
                gw.kill()
        try:
            e = Engine("device-loss-check")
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
        elog.close()
        text = (logs / f"engine-{which}.log").read_text(errors="replace")
        if which == "none":
            check_true("the engine says it runs without an input and an output, and how to choose them",
                       "the engine runs without an input" in text and "the engine runs without an output" in text)
        else:
            check_true(f"the engine says the {which} device was disconnected and that it keeps running",
                       f"the {which} device was disconnected" in text and "the engine keeps running" in text)
        check_true("the engine ran on until the check stopped it (no early 'stopped' before the shutdown)",
                   text.count("stopped\n") <= 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8790)
    ap.add_argument("--after", type=float, default=4.0, help="seconds after the start at which the stream is lost")
    args = ap.parse_args()
    try:  # only one engine can run on a computer: never start a second one or stop another program's
        probe = Engine("device-loss-probe")
        probe.connect()
        pid = probe.pid
        probe.close()
        print(f"an engine is already running (process {pid}); not started. Run this check when no engine runs.")
        sys.exit(2)
    except (EngineGone, FileNotFoundError, ValueError, OSError):
        pass
    print("gateway:", gateway_name())
    logs = Path(tempfile.mkdtemp(prefix="scm-device-loss-check-"))
    for which in ("input", "output", "none"):
        one_run(args, which, logs)
    print("logs in", logs)
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
