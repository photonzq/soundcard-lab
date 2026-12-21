"""A picture of the Lock-in page's PLL information bubble, open, for a look by eye after its rewrite
(lockin_pll_bubble.py), with its size and whether it scrolls; and the same for the bubble as HEAD has it, for the
comparison. No engine and no gateway: the pages served as plain files by zoom_render_check.py's server, a headless
Edge, free ports. Run from frontend/checks:

    python <this file> <output folder>"""
import asyncio
import base64
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from aiohttp import ClientSession, web  # noqa: E402

import zoom_render_check as zr  # noqa: E402


async def run(port, cdp_port, out):
    runner = web.AppRunner(zr.pages_app())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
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
        cdp = zr.Cdp(ws)
        task = asyncio.create_task(cdp.pump())
        for method in ("Runtime.enable", "Page.enable"):
            await cdp.call(method)
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1400, height=900, deviceScaleFactor=1, mobile=False)
        await zr.open_page(cdp, f"http://127.0.0.1:{port}", "/static/lockin.html",
                           "!!document.getElementById('li-pll-help-i') && document.getElementById('li-pll-help-i')"
                           ".hasAttribute('aria-describedby')")  # header.js has attached its handlers
        await cdp.js("(() => { const b = document.getElementById('li-pll-help-i'); b.scrollIntoView({block: 'center'});"
                     " b.click(); return true; })()")
        await asyncio.sleep(0.5)
        g = await cdp.js("(() => { const p = document.getElementById('li-pll-help'); const r = p.getBoundingClientRect();"
                         " return {x: r.left + scrollX, y: r.top + scrollY, width: r.width, height: r.height,"
                         " open: p.matches(':popover-open'), scroll: p.scrollHeight > p.clientHeight + 1,"
                         " scrollHeight: p.scrollHeight, clientHeight: p.clientHeight}; })()")
        print("the bubble:", json.dumps(g))
        r = await cdp.call("Page.captureScreenshot", format="png",
                           clip={"x": g["x"] - 4, "y": g["y"] - 4, "width": g["width"] + 8, "height": g["height"] + 8,
                                 "scale": 2})
        (out / "lockin_pll_bubble.png").write_bytes(base64.b64decode(r["data"]))
        print("picture:", out / "lockin_pll_bubble.png")
        task.cancel()
        await ws.close()
    await runner.cleanup()


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    port, cdp_port = zr.free_port(8823), zr.free_port(9279)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    edge = subprocess.Popen([str(zr.programs.browser()), *zr.programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}",
                             "--window-size=1400,900", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(run(port, cdp_port, out))
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        time.sleep(0.5)
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    main()
