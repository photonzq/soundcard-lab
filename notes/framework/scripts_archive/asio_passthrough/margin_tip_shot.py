"""A screenshot of the Generator page's Margin tip (d-pmargin-help) after the user's case C of framework_plan.md, Section
160.3, which says that on an ASIO driver the margin is left out of the offset. The tip sits in the pass-through's
part of the source dialog (the details d-pass), which is closed and hidden for other kinds of source when the page
loads, so the script opens that dialog (show(), as the page does) and that part, un-hiding its parents, before it shows
the tip, places it at the top left and frees it of its height limit. The pages are served statically
by zoom_render_check.py's server, with no gateway and no engine, to a headless Microsoft Edge with a fresh temporary
profile. Prints the tip's size and the number of its equations and saves it as margin_tip.png.

Usage: python margin_tip_shot.py <repository root> <out dir>
"""
import asyncio
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(sys.argv[1])
OUT = Path(sys.argv[2])
sys.path.insert(0, str(REPO / "frontend"))
sys.path.insert(0, str(REPO / "frontend" / "checks"))
import zoom_render_check as zr  # noqa: E402
from aiohttp import ClientSession, web  # noqa: E402
from scm_client import programs  # noqa: E402

SHOW = """(() => { const f = document.getElementById('d-pmargin'), d = f.closest('dialog');
  if (d && !d.open) d.show();
  for (let e = f; e; e = e.parentElement) { if (e.hidden) e.hidden = false; if (e.tagName === 'DETAILS') e.open = true; }
  const p = document.getElementById('d-pmargin-help');
  p.showPopover(); p.style.position = 'fixed'; p.style.left = '8px'; p.style.top = '8px'; p.style.margin = '0';
  p.style.maxHeight = 'none';
  const r = p.getBoundingClientRect();
  return JSON.stringify({dialog: d ? d.id : null, w: r.width, h: r.height, maths: p.querySelectorAll('math').length}); })()"""


async def browse(port, cdp_port):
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
        for domain in ("Runtime", "Log", "Page"):
            await cdp.call(f"{domain}.enable")
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1440, height=1400, deviceScaleFactor=1, mobile=False)
        await cdp.call("Page.navigate", url=f"http://127.0.0.1:{port}/generator")
        t0 = time.monotonic()
        while not await cdp.js("!!document.getElementById('d-pmargin-help')"):
            if time.monotonic() - t0 > 20:
                raise TimeoutError("the Generator page did not load")
            await asyncio.sleep(0.2)
        await asyncio.sleep(1.0)
        print("  tip:", await cdp.js(SHOW))
        await asyncio.sleep(0.5)
        await cdp.shot(OUT / "margin_tip.png", "#d-pmargin-help")
        print("  exceptions:", cdp.exceptions or "none")
        task.cancel()
        await ws.close()


async def run(port, cdp_port):
    runner = web.AppRunner(zr.pages_app())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    try:
        await browse(port, cdp_port)
    finally:
        await runner.cleanup()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    port, cdp_port = zr.free_port(8795), zr.free_port(9251)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    edge = subprocess.Popen([str(programs.browser()), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}",
                             "--window-size=1440,1400", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(run(port, cdp_port))
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    main()
