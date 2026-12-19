"""A look at a cursor readout that does not fit one line (units_and_readouts.py), without an engine or a gateway: the
main page served by zoom_render_check's stand-in, a headless Edge with a fresh temporary profile on free ports, driven
over the DevTools protocol. The script gives the scope a synthetic frame of eight channels and puts the pointer on
its plot (hover), so that the page writes its own readout of eight channels, lets the page draw again, and saves the plots' column as
readout_wrap.png; then takes the pointer away and saves readout_cleared.png, in the folder given. Edge is stopped by
its profile.

    python render_readout_wrap.py <repository root> [<output folder>]
"""
import asyncio
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession, web

root = Path(sys.argv[1]).resolve()
out = Path(sys.argv[2] if len(sys.argv) > 2 else ".").resolve()
sys.path.insert(0, str(root / "frontend"))
sys.path.insert(0, str(root / "frontend" / "checks"))
import zoom_render_check as zr  # noqa: E402
from page_render_check import stop_edge  # noqa: E402

WRITE = """(() => {
  // a synthetic frame of eight channels, as the engine's scope sends one, and the pointer on the plot, as a user's
  const n = 1000, ch = 8, data = new Float32Array(ch * n);
  for (let c = 0; c < ch; c++) for (let i = 0; i < n; i++) data[c * n + i] = 0.1 * (c - 3.5) + 0.05 * Math.sin(i / 40 + c);
  scopeFrame = {kind: KIND_SCOPE, channels: ch, points: n, data, x0: 0, dx: 1e-5, flags: 0};
  const P = scopePlot;
  hover = {plot: 'scope', x: P.m.l + P.pw / 2, y: P.m.t + P.ph / 2};
  requestDraw('scope');
  return P.m.t;
})()"""


async def main():
    port, cdp_port = zr.free_port(8803), zr.free_port(9263)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    runner = web.AppRunner(zr.pages_app())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    edge = subprocess.Popen([str(zr.programs.browser()), *zr.programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}",
                             "--window-size=900,900", "about:blank"],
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
            cdp = zr.Cdp(ws)
            task = asyncio.create_task(cdp.pump())
            for method in ("Runtime.enable", "Log.enable", "Page.enable"):
                await cdp.call(method)
            await cdp.call("Emulation.setDeviceMetricsOverride", width=900, height=900, deviceScaleFactor=1,
                           mobile=False)
            await cdp.call("Page.navigate", url=f"http://127.0.0.1:{port}/")
            await asyncio.sleep(2.5)
            print("top margin before:", await cdp.js("scopePlot.m.t"), "plot area height:", await cdp.js("scopePlot.ph"))
            print("top margin with the readout:", await cdp.js(WRITE))
            await cdp.frames(4)
            await cdp.js("hover = null; requestDraw('scope')")
            await cdp.frames(4)
            print("plot area height after the frame, no readout:", await cdp.js("scopePlot.ph"))
            await cdp.js(WRITE)
            await cdp.frames(4)
            await cdp.js("requestDraw('scope')")  # the next draw, as the next pointer move would give
            await cdp.frames(4)
            print("plot area height with the readout:", await cdp.js("scopePlot.ph"),
                  "panel min-height:", await cdp.js("document.getElementById('scope-panel').style.minHeight"))
            print("top margin with the readout drawn:", await cdp.js("scopePlot.m.t"),
                  "readout:", await cdp.js("document.getElementById('scope-cursor').textContent.slice(0, 60)"))
            await cdp.shot(out / "readout_wrap.png", ".plots")
            await cdp.js("hover = null; requestDraw('scope')")  # the pointer leaves
            await cdp.frames(4)
            print("top margin cleared:", await cdp.js("scopePlot.m.t"))
            await cdp.shot(out / "readout_cleared.png", ".plots")
            print("uncaught exceptions:", cdp.exceptions or "none")
            task.cancel()
            await ws.close()
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        time.sleep(0.5)
        stop_edge(profile)
        shutil.rmtree(profile, ignore_errors=True)
        await runner.cleanup()


asyncio.run(main())
