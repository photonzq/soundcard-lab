"""Opens the FRA page with the stand-in of frontend/checks/fit_band_render_check.py in a headless Edge, opens Fit... and
prints the dialog's place, whether the magnitude plot's Zoom is on after a click on its button, and the view after a
rectangle. Written when the check's rectangle did not take: the open dialog covers the plot's Zoom button.

    python notes/framework/scripts_archive/fit_band/debug_fit_band_zoom.py <repository root>"""
import asyncio
import json
import random
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(sys.argv[1])
sys.path.insert(0, str(REPO / "frontend"))
sys.path.insert(0, str(REPO / "frontend" / "checks"))
import fit_band_render_check as R  # noqa: E402
from aiohttp import ClientSession, web  # noqa: E402


async def go(port, cdp_port):
    runner = web.AppRunner(R.make_app([]))
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    try:
        async with ClientSession() as http:
            t0 = time.monotonic()
            while True:
                try:
                    targets = await (await http.get(f"http://127.0.0.1:{cdp_port}/json/list")).json()
                    target = next(t for t in targets if t.get("type") == "page")
                    break
                except (OSError, StopIteration, ValueError):
                    if time.monotonic() - t0 > 20:
                        raise
                    await asyncio.sleep(0.3)
            ws = await http.ws_connect(target["webSocketDebuggerUrl"], max_msg_size=64 * 1024 * 1024)
            cdp = R.Cdp(ws)
            task = asyncio.create_task(cdp.pump())
            for domain in ("Runtime", "Log", "Page"):
                await cdp.call(f"{domain}.enable")
            await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1000, deviceScaleFactor=1,
                           mobile=False)
            await R.open_page(cdp, f"http://127.0.0.1:{port}", "/fra",
                              "document.readyState === 'complete' && typeof fitUi === 'object' && !!result")
            await cdp.frames()
            await R.click_id(cdp, "fra-hist-fit")
            dlg = await cdp.js("JSON.stringify(document.getElementById('fra-fit-dialog').getBoundingClientRect())")
            print("dialog", dlg)
            await R.click_id(cdp, "fra-magnitude-zoom")
            print("zoom active", await cdp.js("plots.find(i => i.id === 'magnitude').plot.zoom.active"))
            g = await cdp.js(R.GEOM_JS)
            print("geom", json.dumps(g))
            x0, x1 = g["left"] + g["ml"] + R.xpos(g, 200.0), g["left"] + g["ml"] + R.xpos(g, 450.0)
            y0, y1 = g["top"] + g["mt"] + 0.05 * g["ph"], g["top"] + g["mt"] + 0.8 * g["ph"]
            print("drag", x0, y0, x1, y1)
            el = await cdp.js(f"(() => {{ const e = document.elementFromPoint({x0}, {y0}); "
                              "return e ? e.id || e.tagName : null; })()")
            print("element at the start", el)
            await cdp.drag(x0, y0, x1, y1)
            await cdp.frames()
            print("view", await cdp.js("JSON.stringify(responseZoom.x)"), "exceptions", cdp.exceptions[:3])
            task.cancel()
            await ws.close()
    finally:
        await runner.cleanup()


port = R.free_port(random.randint(20000, 29999))
cdp_port = R.free_port(random.randint(30000, 39999))
profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
edge = subprocess.Popen([str(R.EDGE), *R.programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu", "--no-first-run",
                         "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                         f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}", "--window-size=1600,1000",
                         "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    asyncio.run(go(port, cdp_port))
finally:
    edge.terminate()
    try:
        edge.wait(10)
    except subprocess.TimeoutExpired:
        edge.kill()
    time.sleep(0.5)
    R.stop_edge(profile)
    shutil.rmtree(profile, ignore_errors=True)
