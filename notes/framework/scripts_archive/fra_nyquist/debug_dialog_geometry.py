"""The Nyquist pop-up's places on the FRA page in a headless Edge, with the stand-in of
frontend/checks/nyquist_popup_render_check.py: the window, the button, the dialog, its canvas, its readout and the
close glyph, printed as JSON. Written when a screenshot seemed to cut the dialog's foot off; it showed that
header.js had moved Close into the title bar and that the dialog ended under its readout, 8 px inside the window.

    python notes/framework/scripts_archive/fra_nyquist/debug_dialog_geometry.py <repository root>"""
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
import nyquist_popup_render_check as N  # noqa: E402
from aiohttp import ClientSession, web  # noqa: E402

GEOM = """(() => { const d = document.getElementById('fra-nyq-dialog'), b = document.getElementById('fra-nyquist-open');
  const R = e => { const r = e.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)]; };
  return {inner: [innerWidth, innerHeight], scrollY, button: R(b), dialog: R(d), scrollH: d.scrollHeight, clientH: d.clientHeight,
          canvas: R(document.getElementById('fra-nyq-plot')), readout: R(document.getElementById('fra-nyq-readout')),
          close: R(document.getElementById('fra-nyq-close')), styleTop: d.style.top}; })()"""


async def go(port, cdp_port):
    feed = []
    runner = web.AppRunner(N.make_app(feed))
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
            cdp = N.Cdp(ws)
            task = asyncio.create_task(cdp.pump())
            for domain in ("Runtime", "Log", "Page"):
                await cdp.call(f"{domain}.enable")
            await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1000, deviceScaleFactor=1, mobile=False)
            feed[:] = [N.STATE, N.RESULT_A, N.RESULT_B]
            await N.open_page(cdp, f"http://127.0.0.1:{port}", "/fra",
                              "document.readyState === 'complete' && typeof nyquistUi === 'object' && !!result")
            await N.click_element(cdp, "fra-nyquist-open")
            await cdp.frames()
            print(json.dumps(await cdp.js(GEOM)))
            task.cancel()
            await ws.close()
    finally:
        await runner.cleanup()


def main():
    port = N.free_port(random.randint(20000, 29999))
    cdp_port = N.free_port(random.randint(30000, 39999))
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    edge = subprocess.Popen([str(N.EDGE), *N.programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu", "--no-first-run",
                             "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}",
                             "--window-size=1600,1000", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(go(port, cdp_port))
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        time.sleep(0.5)
        N.stop_edge(profile)
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    main()
