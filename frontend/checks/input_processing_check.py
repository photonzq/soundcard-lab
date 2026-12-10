"""Live check of Windows' processing of a shared-mode input (notes/framework/interfaces.md, Section 17): starts the
engine with the input in shared mode and Windows' processing allowed, starts the gateway, and acts as the page over the
WebSocket. It reads what the gateway reports about the input's processing, asks for the raw input and checks that no
effect is listed then, asks for Windows' processing back, and checks that a request to switch the system-wide
enhancements off without the user's consent is refused. Nothing is played; no Windows setting is changed by default.

With --exclusive it also reopens the input in exclusive mode (or checks that the engine falls back to the previous mode
if the device refuses) and then returns to the shared raw input.

With --output the engine also opens a shared output (it plays nothing), and the check reopens it by its endpoint
identifier (Section 17.6). Exclusive output is not tried: it would take the device from other programs for a moment.

The device list (Section 17.6) is checked in every run: the endpoints in use are marked, the input is reopened by its
endpoint identifier, and a refresh of the list is seen.

With --sysfx it also switches off Windows' audio enhancements for the input device (a Windows setting that applies to
every program using the device), with consent given by this check. It checks that the setting is put back: either at
once, by the engine, when the reopened stream still lists an effect, or by the restore request. It checks the setting's
state afterwards in the stream status and that the engine's journal no longer holds the device. Use it only with the
consent of the computer's user.

    python frontend/checks/input_processing_check.py [--port 8768] [--capture-device N] [--exclusive] [--output]
                                                     [--sysfx]"""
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
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402
from gateway_cmd import gateway_command  # noqa: E402

FAILED = []


def check_true(name, ok, detail=""):
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}" + (f": {detail}" if detail else ""))


def engine_bin():
    env = os.environ.get("SCM_ENGINE_BIN")
    if env:
        return Path(env)
    root = Path(os.environ.get("LOCALAPPDATA", "")) / "soundcard-engine-build"
    for name in ("msvc-release", "msvc-debug", "msvc-asan"):
        if (root / name / "engine.exe").is_file():
            return root / name
    raise FileNotFoundError("engine.exe not found; set SCM_ENGINE_BIN to the build directory")


class Page:
    """The page's side of the WebSocket: keeps the newest state message."""

    def __init__(self, ws):
        self.ws = ws
        self.state = None
        self.states = 0
        self.frames = 0  # binary messages (traces)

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
                pass  # the input is being reopened: no stream for a moment
            if time.monotonic() - t0 > timeout:
                print(f"  (timed out after {timeout} s waiting for {what})")
                return False
            await asyncio.sleep(0.05)

    async def request(self, action, what, cond, timeout=15.0, **extra):
        """Send an input request, wait for the gateway to report the engine's reply and then for `cond`."""
        n0 = self.states
        before = self.state["input_message"] if self.state else ""
        await self.send(type="input", action=action, **extra)
        await self.wait(lambda: self.states > n0 + 2, 5, "state after the request")
        ok = await self.wait(cond, timeout, what)
        reply = self.state.get("input_message", "")
        return ok, reply

    def proc(self):
        return self.state["input"]["processing"]

    async def live_again(self, what):
        """After a reopen: the engine computes the traces again for the new input (a new results mapping, which the
        gateway follows) and the gateway sends them."""
        ok = await self.wait(lambda: self.state["engine_live"] is True, 10, "engine_live")
        n0 = self.frames
        ok2 = await self.wait(lambda: self.frames >= n0 + 3, 10, "traces")
        check_true(f"{what}: the engine's results followed (engine_live, traces)", ok and ok2,
                   f"engine_live {self.state.get('engine_live')}, {self.frames - n0} traces")


def describe(page):
    s = page.state["input"]
    if s is None:
        return "no input"
    p = s["processing"]
    return (f"{s['share_mode']}, mode {p['mode']}, raw supported {p['raw_supported']}, raw active {p['raw_active']}, "
            f"effects listed {p['effects_known']}, on {p['effects_on']}, fixed {p['effects_fixed']}, "
            f"switched off by the stream {p['switched_off']}, enhancements setting {p['sysfx']}, "
            f"changed by the engine {p['sysfx_changed']}")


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
        print("shared input with Windows' processing")
        ok = await page.wait(lambda: page.state["input"]["processing"]["effects_known"] is not None, 15, "input")
        check_true("the gateway reports the input's processing", ok)
        if not ok:
            return
        await asyncio.sleep(1.5)  # one refresh of the effects list
        print(f"  state: {describe(page)}")
        p = page.proc()
        check_true("the input is shared and in default mode", page.state["input"]["share_mode"] == "shared"
                   and p["mode"] == "default" and not p["raw_active"])
        effects_at_start = list(p["effects_on"])

        print("raw input")
        if p["raw_supported"]:
            ok, reply = await page.request("raw", "raw input", lambda: page.proc()["raw_active"])
            print(f"  reply: {reply}; state: {describe(page)}")
            check_true("the raw input is active", ok)
            await page.live_again("raw input")
            await asyncio.sleep(1.5)
            check_true("no effect is listed on the raw input", page.proc()["effects_on"] == [],
                       f"listed {page.proc()['effects_on']}")
            print("Windows' processing back")
            ok, reply = await page.request("default", "default input",
                                           lambda: page.proc()["mode"] == "default" and not page.proc()["raw_active"])
            print(f"  reply: {reply}; state: {describe(page)}")
            check_true("Windows' processing is back", ok)
        else:
            ok, reply = await page.request("raw", "a reply", lambda: page.state["input_message"] != "")
            print(f"  the device offers no raw input; reply: {reply}")

        print("system switch without consent")
        ok, reply = await page.request("sysfx_off", "a refusal", lambda: "consent" in page.state["input_message"],
                                       timeout=5)
        check_true("the gateway refuses without consent", ok, reply)
        check_true("the setting is unchanged", not page.proc()["sysfx_changed"])

        if args.exclusive:
            print("exclusive mode")
            ok, reply = await page.request("exclusive", "exclusive or a refusal",
                                           lambda: page.state["input"]["share_mode"] == "exclusive"
                                           or "previous" in page.state["input_message"]
                                           or "fail" in page.state["input_message"])
            print(f"  reply: {reply}; state: {describe(page)}")
            check_true("the input is exclusive, or the engine kept the shared input", ok
                       and page.state["input"] is not None)
            print("back to the shared raw input")
            ok, reply = await page.request("raw", "shared input", lambda: page.state["input"]["share_mode"] == "shared")
            print(f"  reply: {reply}; state: {describe(page)}")
            check_true("the input is shared again", ok)
            await page.live_again("shared input after exclusive")
            await page.request("default", "default input", lambda: page.proc()["mode"] == "default")

        if args.sysfx:
            print("system switch with consent (changes a Windows setting for the device)")
            before = page.proc()["sysfx"]
            ok, reply = await page.request("sysfx_off", "a reply", lambda: page.state["input_message"] != ""
                                           and "consent" not in page.state["input_message"], consent=True)
            await asyncio.sleep(1.5)
            print(f"  reply: {reply}; state: {describe(page)}")
            if page.proc()["sysfx_changed"]:
                check_true("the enhancements are off", page.proc()["sysfx"] == "off")
                ok, reply = await page.request("sysfx_restore", "restored", lambda: not page.proc()["sysfx_changed"])
                print(f"  reply: {reply}; state: {describe(page)}")
                check_true("the restore request put the setting back", ok)
            else:
                check_true("the engine undid the switch at once (the effect stayed)", "undone" in reply, reply)
            check_true("the setting is as before", page.proc()["sysfx"] == before,
                       f"before {before}, now {page.proc()['sysfx']}")
            journal = Path(os.environ.get("LOCALAPPDATA", "")) / "soundcard-engine" / "sysfx_journal.txt"
            text = journal.read_text(encoding="utf-8") if journal.is_file() else ""
            check_true("the engine's journal holds no device", text.strip() == "", f"journal {journal}")

        print("devices")
        dv = page.state["devices"]
        inp = page.state["input"]
        used = [d for d in dv["inputs"] if d["in_use"]]
        check_true("the device list marks the input in use", len(used) == 1 and used[0]["id"] == inp["device_id"],
                   f"{len(dv['inputs'])} inputs, {len(dv['outputs'])} outputs; in use {[d['name'] for d in used]}")
        ok, reply = await page.request("raw", "input reopened by identifier",
                                       lambda: page.state["input_message"] == "input shared, raw"
                                       and page.state["input"]["device_id"] == used[0]["id"], device=used[0]["id"])
        check_true("the input reopens on the endpoint named by its identifier", ok, reply)
        await page.live_again("input chosen by identifier")
        n0 = dv["refreshes"]
        await page.send(type="devices", action="refresh")
        ok = await page.wait(lambda: page.state["devices"]["refreshes"] > n0, 15, "refresh")
        check_true("a refresh of the device list is seen", ok, f"refreshes {page.state['devices']['refreshes']}")
        if args.output:
            print("output")
            outs = [d for d in page.state["devices"]["outputs"] if d["in_use"]]
            check_true("the device list marks the output in use", len(outs) == 1 and page.state["output"] is not None
                       and outs[0]["id"] == page.state["output"]["device_id"])
            if outs:
                await page.send(type="output", mode="shared", device=outs[0]["id"])
                ok = await page.wait(lambda: page.state["output_message"] == "output shared"
                                     and page.state["output"] is not None
                                     and page.state["output"]["state"] == "running", 15, "output reopened")
                check_true("the output reopens on the endpoint named by its identifier", ok,
                           f"reply {page.state['output_message']}, output {page.state['output'] and page.state['output']['state']}")

        print(f"effects listed at the start: {effects_at_start or 'none'}")
        await ws.close()
        task.cancel()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--port", type=int, default=8768)
    ap.add_argument("--capture-device", type=int, default=None, help="capture endpoint index from device_lister")
    ap.add_argument("--exclusive", action="store_true", help="also reopen the input in exclusive mode")
    ap.add_argument("--output", action="store_true", help="also open a shared output and reopen it by identifier")
    ap.add_argument("--sysfx", action="store_true", help="also switch Windows' enhancements off and back (consent)")
    args = ap.parse_args()
    bindir = engine_bin()
    logdir = Path(tempfile.mkdtemp(prefix="scm-proc-"))
    print(f"engine {bindir / 'engine.exe'}; logs in {logdir}")
    elog = open(logdir / "engine.txt", "w")
    glog = open(logdir / "gateway.txt", "w")
    eargs = ["--capture-shared", "--processing", "default"] + (["--render-shared"] if args.output else ["--no-render"])
    if args.capture_device is not None:
        eargs += ["--capture-device", str(args.capture_device)]
    eng = subprocess.Popen([str(bindir / "engine.exe")] + eargs, stdout=elog, stderr=subprocess.STDOUT)
    gw = None
    try:
        t0 = time.monotonic()
        while True:  # the engine is up once its directory names it
            pid = None
            try:
                probe = Engine("proc-probe").connect()
                pid = probe.pid
                probe.close()
            except EngineGone:
                pass
            if pid == eng.pid:
                break
            if eng.poll() is not None or time.monotonic() - t0 > 10:
                other = f" (the directory names another engine, process {pid})" if pid else ""
                raise RuntimeError(f"the engine did not start{other}; see {logdir / 'engine.txt'}")
            time.sleep(0.2)
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)], stdout=glog,
                              stderr=subprocess.STDOUT)
        asyncio.run(run(args))
    finally:
        if gw is not None:
            gw.terminate()
            gw.wait(5)
        try:
            e = Engine("proc-stop").connect()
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
