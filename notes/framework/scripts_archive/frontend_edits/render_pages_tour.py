"""Renders every page of the front end in a headless Microsoft Edge (fresh temporary profile) against the engine and the
gateway, for a usability review by eye: each page at two window sizes, first as it opens and then with every folded box
opened, and the browser's console errors listed. The engine opens no output stream (--no-render), so nothing is played.
Refuses to start while another engine runs.

    python render_pages_tour.py <repository root> <folder for the screenshots> [--port 8777] [--cdp-port 9341]"""
import argparse
import asyncio
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession

ap = argparse.ArgumentParser()
ap.add_argument("root")
ap.add_argument("out")
ap.add_argument("--port", type=int, default=8777)
ap.add_argument("--cdp-port", type=int, default=9341)
args = ap.parse_args()
FRONTEND = Path(args.root) / "frontend"
sys.path.insert(0, str(FRONTEND))
sys.path.insert(0, str(FRONTEND / "checks"))
from page_render_check import EDGE, Cdp, engine_bin, wait_for_page  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402

PAGES = ["", "generator", "lockin", "fra", "meters", "files"]
SIZES = [(1600, 1000), (1280, 720)]
OPEN_ALL = "document.querySelectorAll('details').forEach(d => d.open = true); true"


async def tour(out):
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
        cdp = Cdp(ws)
        task = asyncio.create_task(cdp.pump())
        for m in ("Runtime.enable", "Log.enable", "Page.enable"):
            await cdp.call(m)
        await wait_for_page(http, f"http://127.0.0.1:{args.port}/")
        for w, h in SIZES:
            await cdp.call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=False)
            for p in PAGES:
                name = p or "main"
                await cdp.call("Page.navigate", url=f"http://127.0.0.1:{args.port}/{p}")
                await asyncio.sleep(4.0)
                await cdp.shot(out / f"{name}_{w}x{h}.png")
                await cdp.js(OPEN_ALL)
                await asyncio.sleep(1.0)
                await cdp.shot(out / f"{name}_{w}x{h}_open.png")
                full = await cdp.js("JSON.stringify([document.documentElement.scrollWidth, "
                                    "document.documentElement.scrollHeight])")
                print(f"  {name} at {w}x{h}: document size {full}")
                if not p and w == SIZES[0][0]:  # the scope with its trigger level above the visible range
                    await cdp.js("(function(){ const set = (id, v) => { const e = document.getElementById(id); "
                                 "e.value = v; e.dispatchEvent(new Event('change')); }; set('tmode', 'normal'); "
                                 "set('vrange', '0.01'); set('tlevel', '0.500'); return true; })()")
                    await asyncio.sleep(2.0)
                    await cdp.shot(out / f"{name}_{w}x{h}_trigger_above.png")
                    marks = await cdp.js("JSON.stringify(scopeLevelMarks())")
                    print(f"  trigger marks with the level above the range: {marks}")
                    await cdp.js("(function(){ const set = (id, v) => { const e = document.getElementById(id); "
                                 "e.value = v; e.dispatchEvent(new Event('change')); }; set('tlevel', '0.000'); "
                                 "set('vrange', '1'); set('tmode', 'auto'); return true; })()")
        print("console errors:", cdp.errors or "none")
        task.cancel()
        await ws.close()


def main():
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    try:
        Engine("tour-probe").connect().close()
        print("an engine is already running; not started")
        return 2
    except (EngineGone, FileNotFoundError, ValueError, OSError):
        pass
    bindir = engine_bin()
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    logs = Path(tempfile.mkdtemp(prefix="scm-tour-logs-"))
    eng = subprocess.Popen([str(bindir / "engine.exe"), "--capture-shared", "--no-render"],
                           stdout=open(logs / "engine.txt", "w"), stderr=subprocess.STDOUT)
    gw = edge = None
    try:
        time.sleep(1.5)
        gw = subprocess.Popen([sys.executable, str(FRONTEND / "gateway.py"), "--port", str(args.port)],
                              stdout=open(logs / "gateway.txt", "w"), stderr=subprocess.STDOUT)
        edge = subprocess.Popen([str(EDGE), "--headless=new", "--disable-gpu", "--no-first-run",
                                 "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                                 f"--remote-debugging-port={args.cdp_port}", f"--user-data-dir={profile}",
                                 "--window-size=1600,1000", "about:blank"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        asyncio.run(tour(out))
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
            e = Engine("tour-stop")
            e.connect()
            if e.pid == eng.pid:
                e.command(L.CMD_SHUTDOWN)
            e.close()
            eng.wait(10)
        except Exception:
            if eng.poll() is None:
                eng.kill()
        time.sleep(0.5)
        shutil.rmtree(profile, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
