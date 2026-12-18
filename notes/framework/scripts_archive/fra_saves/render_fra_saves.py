"""A look at the FRA page's Measurements panel with Save harm. and Save room shown (fra_saves_together.py), without
an engine or a gateway: the pages served by zoom_render_check's stand-in, a headless Edge with a fresh temporary
profile on free ports, driven over the DevTools protocol. The two buttons are shown by the script (a run's harmonics
and room parameters would show them) and the panel saved as fra_saves_panel.png, then with them hidden as
fra_saves_panel_hidden.png, in the folder given. Edge is stopped by its profile.

    python render_fra_saves.py <repository root> [<output folder>]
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


async def main():
    port, cdp_port = zr.free_port(8801), zr.free_port(9261)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    runner = web.AppRunner(zr.pages_app())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    edge = subprocess.Popen([str(zr.programs.browser()), *zr.programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}",
                             "--window-size=1600,1000", "about:blank"],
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
            await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1000, deviceScaleFactor=1,
                           mobile=False)
            await cdp.call("Page.navigate", url=f"http://127.0.0.1:{port}/fra")
            await asyncio.sleep(2.5)
            await cdp.js("(() => { const p = document.getElementById('fra-hist-save').closest('.panel'); p.id = p.id || "
                         "'fra-hist-panel-shot'; document.getElementById('fra-dist-csv').hidden = false; "
                         "document.getElementById('fra-room-csv').hidden = false; return p.id; })()")
            await cdp.frames(3)
            pid = await cdp.js("document.getElementById('fra-hist-save').closest('.panel').id")
            await cdp.shot(out / "fra_saves_panel.png", f"#{pid}")
            await cdp.js("document.getElementById('fra-dist-csv').hidden = true; "
                         "document.getElementById('fra-room-csv').hidden = true")
            await cdp.frames(3)
            await cdp.shot(out / "fra_saves_panel_hidden.png", f"#{pid}")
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
