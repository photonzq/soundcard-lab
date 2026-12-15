"""Where design B's picture differs from a full repaint in a real browser (plan Section 80.7): the steps of
frontend/checks/waterfall_render_check.py's first part (40 slices answered, a full repaint, one row added by the
shift), then the pixels of the shifted picture and of a full repaint compared, and the differing pixels listed with
their place, the slice whose band of rows holds them, and both pictures' values. Run from the repository root:

    python notes/framework/scripts_archive/waterfall_diff_pixels.py"""
import asyncio
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "frontend" / "checks"))
sys.path.insert(0, str(ROOT / "frontend"))
from aiohttp import ClientSession, web  # noqa: E402

import zoom_render_check as zr  # noqa: E402
import waterfall_render_check as wr  # noqa: E402

LIST = """(() => { const a = window.__before, b = pic.cx.getImageData(0, 0, pic.cv.width, pic.cv.height).data;
  const W = pic.cv.width, g = geometry(plot), out = [];
  const hist = {};
  for (let i = 0; i < a.length; i += 4) {
    let d = 0;
    for (let c = 0; c < 4; c++) d = Math.max(d, Math.abs(a[i + c] - b[i + c]));
    if (d <= 8) continue;
    const p = i / 4, x = p % W, y = Math.floor(p / W);
    const k = Math.round((y - g.y0) / g.dy);  // the slice whose baseline is nearest below or at this row
    const key = `x ${Math.floor(x / 50) * 50}, y ${Math.floor(y / 50) * 50}`;
    hist[key] = (hist[key] || 0) + 1;
    if (out.length < 25) out.push({x, y, d, shifted: Array.from(a.slice(i, i + 4)), repaint: Array.from(b.slice(i, i + 4))});
  }
  return {g: {W: g.W, H: g.H, dx: g.dx, dy: g.dy, y0: g.y0, hs: g.hs, Mw: g.Mw}, hist, out}; })()"""


async def main_async(port, cdp_port):
    runner = web.AppRunner(zr.pages_app())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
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
            for method in ("Runtime.enable", "Page.enable"):
                await cdp.call(method)
            await cdp.call("Emulation.setDeviceMetricsOverride", width=1400, height=900, deviceScaleFactor=1,
                           mobile=False)
            base = f"http://127.0.0.1:{port}"
            await zr.open_page(cdp, base, "/static/waterfall.html", "typeof slices !== 'undefined'")
            await cdp.js(wr.SYNTH)
            await cdp.js("__rows(40, true)")
            await wr.settle(cdp)
            await cdp.js("repaintDue = true; requestDraw.now('wf'); true")
            await cdp.js("__rows(1)")
            await wr.settle(cdp)
            await cdp.js(wr.PIXELS + ", window.__before = window.__px, true")
            await cdp.js("repaintDue = true; requestDraw.now('wf'); true")
            r = await cdp.js(LIST)
            print("geometry", r["g"])
            print("differing pixels per 50 x 50 block:", r["hist"])
            for p in r["out"]:
                print(p)
            task.cancel()
            await ws.close()
    finally:
        await runner.cleanup()


def main():
    port, cdp_port = zr.free_port(8795), zr.free_port(9251)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    edge = subprocess.Popen([str(zr.programs.browser()), *zr.programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}",
                             "--window-size=1400,900", "about:blank"], stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
    try:
        asyncio.run(main_async(port, cdp_port))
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
