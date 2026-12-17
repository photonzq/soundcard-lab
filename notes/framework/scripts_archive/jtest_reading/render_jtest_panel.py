"""A look at the Measurements panel with the J-test reading on (interfaces.md, Section 18.1), without an engine or a
gateway: the pages served by zoom_render_check's stand-in (its WebSocket accepts and sends nothing), a headless Edge
with a fresh temporary profile on free ports, driven over the DevTools protocol. The script opens the panel and its
settings, chooses the 24-bit pattern in the J-test list (its change event shows Floor margin and Set for the J-test),
lets the page write the message for a state without a J-test source (jtestMessage), and saves the panel as
jtest_panel.png, then the same with the message for a source that plays the pattern on a shared output as
jtest_panel_source.png, in the folder given. Uncaught exceptions are printed. Edge is stopped by its profile.

    python render_jtest_panel.py <repository root> [<output folder>]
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

OPEN = """(() => {
  document.getElementById('fold-measure').open = true;
  document.getElementById('m-settings').open = true;
  const s = document.getElementById('m-jtest'); s.value = '24'; s.dispatchEvent(new Event('change'));
  jtestMessage({measure: {jtest: 24}, sources: []});
  return [document.getElementById('m-jmargin').hidden, document.getElementById('m-jset').hidden,
          document.getElementById('m-jtest-msg').textContent];
})()"""
SOURCE = """(() => {
  jtestMessage({measure: {jtest: 24}, output: {share_mode: 'shared', format: 'float32'},
                sources: [{kind: 'table', table_source: 'preset', table_name: 'jtest24', on: true, playing: true}]});
  return document.getElementById('m-jtest-msg').textContent;
})()"""


async def main():
    port, cdp_port = zr.free_port(8795), zr.free_port(9255)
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
            await cdp.call("Page.navigate", url=f"http://127.0.0.1:{port}/")
            await asyncio.sleep(2.0)
            print("fields hidden (margin, button) and the message:", await cdp.js(OPEN))
            await cdp.frames()
            await cdp.shot(out / "jtest_panel.png", "#fold-measure")
            print("message with a source:", await cdp.js(SOURCE))
            await cdp.frames()
            await cdp.shot(out / "jtest_panel_source.png", "#fold-measure")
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
