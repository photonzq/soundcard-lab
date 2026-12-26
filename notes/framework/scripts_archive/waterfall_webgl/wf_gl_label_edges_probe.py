"""The perspective view's labels over the slices, for the pages in a folder given (framework_plan.md, Section 156.14):
the window served from that folder in a headless Edge, fed the render check's rows, drawn in perspective from 30, -160
and 95 degrees, and for the frequencies' and the times' labels the largest share of a label's box over the slices'
colours, as frontend/checks/wf_gl_render_check.py measures it. Run on a copy of the pages with the scales on fixed
edges (the commit before Section 156.14's change, `git archive <commit> frontend/web`) and on the pages as they are,
it shows what the render check's test of the labels tells apart.

    python wf_gl_label_edges_probe.py WEB_DIR

WEB_DIR: a folder holding the pages (frontend/web or a copy of it). Nothing plays sound and no engine is started.
"""
import asyncio
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO / "frontend" / "checks"))
import wf_gl_render_check as c  # noqa: E402
from aiohttp import ClientSession, web  # noqa: E402


async def main(pages):
    c.zr.WEB = pages  # the static server's folder
    port, cdp_port = c.random_port(), c.random_port()
    runner = web.AppRunner(c.zr.pages_app())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    base = f"http://127.0.0.1:{port}"
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    edge = subprocess.Popen([str(c.zr.programs.browser()), *c.zr.programs.BROWSER_FLAGS, "--headless=new",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}",
                             "--window-size=1400,900", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        async with ClientSession() as session:
            t0 = time.monotonic()
            while True:
                try:
                    targets = await (await session.get(f"http://127.0.0.1:{cdp_port}/json/list")).json()
                    page = next(t for t in targets if t.get("type") == "page")
                    break
                except (OSError, StopIteration, ValueError):
                    if time.monotonic() - t0 > 20:
                        raise
                    await asyncio.sleep(0.3)
            ws = await session.ws_connect(page["webSocketDebuggerUrl"], max_msg_size=64 * 1024 * 1024)
            cdp = c.zr.Cdp(ws)
            task = asyncio.create_task(cdp.pump())
            for method in ("Runtime.enable", "Page.enable"):
                await cdp.call(method)
            await cdp.call("Emulation.setDeviceMetricsOverride", width=1400, height=900, deviceScaleFactor=1,
                           mobile=False)
            await c.zr.open_page(cdp, base, "/static/waterfall.html", c.READY)
            await cdp.js(c.wr.SYNTH)
            await cdp.js("__rows(40, true)")
            await c.settle(cdp)
            await cdp.js("__rows(3)")
            await c.settle(cdp)
            await c.set_view(cdp, "perspective")
            g = await cdp.js(c.GEOMETRY)
            for az in (30, -160, 95):
                await cdp.js(f"camera = clampCamera({{az: {az}, el: 25, zoom: 1}}), true")
                await c.fresh(cdp)
                over = await c.labels_over_stack(cdp, g)
                print(f"{az} degrees: " + "; ".join(f"{k}: {n} labels, at most {100 * w:.1f} % of a box over the "
                                                    f"slices ({t})" for k, (w, t, n) in over.items()))
            task.cancel()
            await ws.close()
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        time.sleep(0.5)
        shutil.rmtree(profile, ignore_errors=True)
        await runner.cleanup()


if __name__ == "__main__":
    asyncio.run(main(Path(sys.argv[1]).resolve()))
