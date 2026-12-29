"""Auto phase's reply lines on the Lock-in page, tried live (plan Sections 58.1 and 58.2): an engine and a gateway of
their own instance of the program (--instance, 7 by default), both streams in shared mode, the gateway on 127.0.0.1
alone on a free port without mDNS, and the page in a headless Microsoft Edge with a fresh profile. Nothing is played:
the demodulator reads the computer's own input, whatever it holds, since only the lines are looked at.

1. Demodulator 1 is set on input 1 with a fixed oscillator at 1000 Hz and four poles of --tau seconds (0.5 by
   default), and Auto phase is pressed at once, so that it waits about 20.05 tau, the settling and 10 tau of outputs.
   The reply line under the Demodulator panel (#li-msg), its colour class and the Phase offset field are read every
   half second until the line clears, and printed when they change.
2. Demodulator 1 is switched off and Auto phase is pressed again: the line and its class, and the offset that the
   gateway stores for the demodulator (the page's cfg.demods[0].phase_deg) before and after, are printed.
At the end Edge, the gateway and the engine (the SHUTDOWN command) are stopped, and the page's JavaScript errors are
printed.

Usage: python autophase_live_check.py <repository root> <release folder (bin/)> [--instance 7] [--tau 0.5]
"""
import argparse
import asyncio
import json
import random
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("repo")
ap.add_argument("release")
ap.add_argument("--instance", type=int, default=7)
ap.add_argument("--tau", type=float, default=0.5)
ARGS = ap.parse_args()
REPO, RELEASE = Path(ARGS.repo), Path(ARGS.release)
sys.path.insert(0, str(REPO / "frontend" / "checks"))
sys.path.insert(0, str(REPO / "frontend"))
import page_render_check as prc  # noqa: E402
from aiohttp import ClientSession  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client import programs  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402

SET = prc.SET
BY_ID = "document.getElementById"


async def connect(http, cdp_port):
    t0 = time.monotonic()
    while True:
        try:
            targets = await (await http.get(f"http://127.0.0.1:{cdp_port}/json/list")).json()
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
    return cdp, ws, task


async def line(cdp):
    return json.loads(await cdp.js(
        f"JSON.stringify({{text: {BY_ID}('li-msg').textContent, cls: {BY_ID}('li-msg').className, "
        f"phase: {BY_ID}('li-phase').value, stored: cfg && cfg.demods[0].phase_deg, on: cfg && cfg.demods[0].on}})"))


async def run(gw_port, cdp_port):
    async with ClientSession() as http:
        await prc.wait_for_page(http, f"http://127.0.0.1:{gw_port}/lockin")
        cdp, ws, task = await connect(http, cdp_port)
        await cdp.call("Page.navigate", url=f"http://127.0.0.1:{gw_port}/lockin")
        t0 = time.monotonic()
        while not await cdp.js("!!(typeof lastState !== 'undefined' && lastState && typeof cfg !== 'undefined' && "
                               "cfg)"):
            if time.monotonic() - t0 > 30:
                raise TimeoutError("no Lock-in page state")
            await asyncio.sleep(0.3)
        await asyncio.sleep(1.0)
        await cdp.js(f"{SET}('li-demod', '0')")
        await asyncio.sleep(0.4)
        for field, value in (("li-input", "single"), ("li-a", "1"), ("li-ref", "oscillator"), ("li-freq", "1000"),
                             ("li-harm", "1"), ("li-phase", "0"), ("li-poles", "4"), ("li-tau", f"{ARGS.tau:g}"),
                             ("li-ratio", "-1")):
            await cdp.js(f"{SET}('{field}', '{value}')")
        await cdp.js(f"{BY_ID}('li-set').click()")
        await asyncio.sleep(0.3)
        await cdp.js(f"{BY_ID}('li-auto').click()")
        t_ask = time.monotonic()
        print(f"  1. demodulator 1 set, four poles of {ARGS.tau:g} s; Auto phase pressed at once")
        last, seen_wait, cleared = None, False, False
        while time.monotonic() - t_ask < 25 * ARGS.tau + 10:
            s = await line(cdp)
            now = (s["text"], s["cls"], s["phase"])
            if now != last:
                print(f"     t = {time.monotonic() - t_ask:5.1f} s: line \"{s['text']}\" | class \"{s['cls']}\" | "
                      f"Phase offset field {s['phase']}")
                last = now
            seen_wait = seen_wait or "Auto phase averaging" in s["text"]
            if seen_wait and s["text"] == "":
                cleared = True
                break
            await asyncio.sleep(0.5)
        print(f"     waiting line seen: {seen_wait}; cleared when it applied: {cleared}")
        await asyncio.sleep(1.0)
        await cdp.js(f"{BY_ID}('li-off').click()")
        await asyncio.sleep(1.5)
        before = await line(cdp)
        await cdp.js(f"{BY_ID}('li-auto').click()")
        await asyncio.sleep(1.5)
        after = await line(cdp)
        print(f"  2. demodulator 1 off (on: {before['on']}), stored offset {before['stored']}; Auto phase pressed")
        print(f"     line \"{after['text']}\" | class \"{after['cls']}\" | stored offset {after['stored']} | Phase "
              f"offset field {after['phase']}")
        print("  JavaScript errors:", cdp.errors or "none")
        task.cancel()
        await ws.close()


def main():
    bindir = RELEASE / "bin"
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-"))
    logs = Path(tempfile.mkdtemp(prefix="scm-autophase-logs-"))
    elog, glog = open(logs / "engine.txt", "w"), open(logs / "gateway.txt", "w")
    inst = str(ARGS.instance)
    eng = subprocess.Popen([str(bindir / "engine.exe"), "--instance", inst, "--capture-shared", "--render-shared"],
                           stdout=elog, stderr=subprocess.STDOUT)
    gw = edge = None
    try:
        t0 = time.monotonic()
        while True:
            try:
                Engine("autophase-live-probe", instance=ARGS.instance).connect().close()
                break
            except EngineGone:
                if eng.poll() is not None or time.monotonic() - t0 > 15:
                    raise RuntimeError("the engine did not start")
                time.sleep(0.2)
        gw_port = prc.free_port(random.randint(20000, 40000))
        gw = subprocess.Popen([str(bindir / "gateway.exe"), "--instance", inst, "--local-only", "--port", str(gw_port),
                               "--port-tries", "1", "--no-mdns"], stdout=glog, stderr=subprocess.STDOUT)
        cdp_port = prc.free_port(random.randint(40001, 60000))
        edge = subprocess.Popen([str(prc.EDGE), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                                 "--no-first-run", "--no-default-browser-check", "--disable-extensions",
                                 "--mute-audio", f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}",
                                 "--window-size=1600,1000", "about:blank"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(f"  engine and gateway of instance {inst}; gateway on 127.0.0.1:{gw_port}")
        asyncio.run(run(gw_port, cdp_port))
    finally:
        if edge is not None:
            edge.terminate()
            try:
                edge.wait(10)
            except subprocess.TimeoutExpired:
                edge.kill()
        if gw is not None:
            gw.terminate()
            try:
                gw.wait(5)
            except subprocess.TimeoutExpired:
                gw.kill()
        try:
            e = Engine("autophase-live-stop", instance=ARGS.instance).connect()
            e.command(L.CMD_SHUTDOWN)
            e.close()
            eng.wait(10)
        except Exception:
            eng.terminate()
        elog.close()
        glog.close()
        time.sleep(0.5)
        prc.stop_edge(profile)
        shutil.rmtree(profile, ignore_errors=True)
        print(f"  engine exit {eng.poll()}, gateway exit {gw.poll() if gw else None}; logs in {logs}")


if __name__ == "__main__":
    main()
