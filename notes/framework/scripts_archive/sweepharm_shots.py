"""Screenshots of the FRA page with a synchronised sweep's harmonics (framework_plan.md, Section 46), live, in a
headless Microsoft Edge with a fresh temporary profile. It starts the engine (both streams shared), the gateway named by
SCM_GATEWAY_BIN (else the preset build) serving this checkout's pages, and Edge; opens /fra, chooses the impulse method
with the synchronised sweep, sets the level, and presses Run as a user would; once the harmonics are drawn it saves the
Distortion plot, the impulse plot over the whole record (with the harmonics' marks) and the window, and prints the
page's errors.

    python sweepharm_shots.py --out DIR [--repo ROOT] [--port 8783] [--dbfs -16] [--seconds 2]"""
import argparse
import asyncio
import base64
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession

REPO = Path(sys.argv[sys.argv.index("--repo") + 1]) if "--repo" in sys.argv else Path.cwd()
sys.path.insert(0, str(REPO / "frontend" / "checks"))
sys.path.insert(0, str(REPO / "frontend"))
import page_render_check as PR  # noqa: E402
from gateway_cmd import gateway_command  # noqa: E402
from scm_client import programs  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402

SET = PR.SET


async def clip_shot(cdp, selector, path):
    r = await cdp.js(f"""(() => {{ const e = document.querySelector('{selector}'); e.scrollIntoView();
      const b = e.getBoundingClientRect();
      return {{x: b.left + scrollX, y: b.top + scrollY, w: b.width, h: b.height}}; }})()""")
    shot = await cdp.call("Page.captureScreenshot", format="png", captureBeyondViewport=True,
                          clip={"x": r["x"], "y": r["y"], "width": r["w"], "height": r["h"], "scale": 1})
    Path(path).write_bytes(base64.b64decode(shot["data"]))
    print(f"  screenshot {path} ({r['w']:.0f} x {r['h']:.0f})")


async def run(args):
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    async with ClientSession() as http:
        t0 = time.monotonic()
        while True:
            try:
                targets = await (await http.get(f"http://127.0.0.1:{args.cdp_port}/json/list")).json()
                page = next(t for t in targets if t.get("type") == "page")
                break
            except (OSError, StopIteration, ValueError):
                if time.monotonic() - t0 > 20:
                    raise
                await asyncio.sleep(0.3)
        ws = await http.ws_connect(page["webSocketDebuggerUrl"], max_msg_size=64 * 1024 * 1024)
        cdp = PR.Cdp(ws)
        task = asyncio.create_task(cdp.pump())
        await cdp.call("Runtime.enable")
        await cdp.call("Page.enable")
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1600, deviceScaleFactor=1, mobile=False)
        url = f"http://127.0.0.1:{args.port}/fra"
        await PR.wait_for_page(http, url)
        await cdp.call("Page.navigate", url=url)
        t0 = time.monotonic()
        while not await cdp.js("typeof socket !== 'undefined' && socket && socket.readyState === 1 && "
                               "!document.getElementById('fra-start').disabled"):
            if time.monotonic() - t0 > 30:
                raise TimeoutError("the FRA page did not get ready")
            await asyncio.sleep(0.3)
        await cdp.js(f"{SET}('fra-method', 'impulse')")
        await cdp.js(f"{SET}('fra-excitation', '0')")
        await cdp.js(f"{SET}('fra-level', '{args.dbfs:g}')")
        await cdp.js(f"{SET}('fra-sweep', '{args.seconds:g}')")
        await asyncio.sleep(0.5)
        await cdp.js("document.getElementById('fra-start').click()")
        t0 = time.monotonic()
        while not await cdp.js("!document.getElementById('fra-distortion-panel').hidden && "
                               "typeof harmonicsShown === 'function' && harmonicsShown() !== null"):
            if time.monotonic() - t0 > 60:
                raise TimeoutError("no harmonics drawn")
            await asyncio.sleep(0.5)
        await asyncio.sleep(1.5)
        await cdp.js("document.getElementById('fra-distortion').dispatchEvent(new PointerEvent('pointermove', "
                     "{clientX: document.getElementById('fra-distortion').getBoundingClientRect().left + 300, "
                     "clientY: document.getElementById('fra-distortion').getBoundingClientRect().top + 100}))")
        await asyncio.sleep(0.3)
        await clip_shot(cdp, "#fra-distortion-panel", out / "a_distortion.png")
        if not await cdp.js("fullImpulse"):
            await cdp.js("document.getElementById('fra-zoom').click()")
        await asyncio.sleep(0.5)
        await clip_shot(cdp, "#fra-impulse-panel", out / "b_impulse_full.png")
        shot = await cdp.call("Page.captureScreenshot", format="png")
        (out / "c_window.png").write_bytes(base64.b64decode(shot["data"]))
        print(f"  screenshot {out / 'c_window.png'} (the window)")
        print("  readout:", await cdp.js("document.getElementById('fra-distortion-cursor').textContent"))
        print("  message line:", repr(await cdp.js("document.getElementById('fra-dist-note').textContent")))
        print("  page errors:", cdp.errors if cdp.errors else "none")
        task.cancel()
        await ws.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--repo", default=None)
    ap.add_argument("--port", type=int, default=8783)
    ap.add_argument("--cdp-port", type=int, default=9383)
    ap.add_argument("--dbfs", type=float, default=-16.0)
    ap.add_argument("--seconds", type=float, default=2.0)
    args = ap.parse_args()
    try:
        Engine("sweepharm-shots-probe").connect().close()
        print("an engine is already running; not started")
        return 2
    except (EngineGone, FileNotFoundError, ValueError, OSError):
        pass
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    logs = Path(tempfile.mkdtemp(prefix="scm-sweepharm-shots-"))
    elog, glog = open(logs / "engine.txt", "w"), open(logs / "gateway.txt", "w")
    eng = subprocess.Popen([str(PR.engine_bin() / programs.ENGINE), "--capture-shared", "--render-shared"],
                           stdout=elog, stderr=subprocess.STDOUT)
    gw = edge = None
    try:
        time.sleep(1.5)
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)], stdout=glog, stderr=subprocess.STDOUT)
        args.cdp_port = PR.free_port(args.cdp_port)
        edge = subprocess.Popen([str(PR.EDGE), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu", "--no-first-run",
                                 "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                                 f"--remote-debugging-port={args.cdp_port}", f"--user-data-dir={profile}",
                                 "--window-size=1600,1600", "about:blank"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        asyncio.run(run(args))
    finally:
        if edge is not None:
            edge.terminate()
            try:
                edge.wait(10)
            except subprocess.TimeoutExpired:
                edge.kill()
        if gw is not None:
            gw.terminate()
            gw.wait(5)
        try:
            e = Engine("sweepharm-shots-stop").connect()
            if e.pid == eng.pid:
                e.command(L.CMD_SHUTDOWN)
            e.close()
            eng.wait(10)
        except Exception:  # noqa: BLE001
            eng.terminate()
        elog.close()
        glog.close()
        time.sleep(0.5)
        PR.stop_edge(profile)
        shutil.rmtree(profile, ignore_errors=True)
        print(f"logs in {logs}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
