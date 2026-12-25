"""Plots drawn in tiles under low-power drawing (framework_plan.md, Section 153; plot.js and lockin.js, split and
layoutTiles), in a headless Microsoft Edge without an engine or a gateway (the static server and DevTools client of
zoom_render_check.py).

With low-power drawing on a screen of more than one device pixel to a CSS pixel, a plot is drawn on five canvases laid
over its own: the plot area's at one device pixel to a CSS pixel, the four margins' at the screen's density, side by
side, and the plot's own canvas left in the layout for the pointer, not shown. For each display scale (1.25, 1.5 and 2)
the check turns low-power drawing on and, on the main page with a scope frame and a spectrum frame:

  - the scope, the spectrum and the spectrogram have their tiles; the margins' tiles hold the screen's density and the
    plot area's one device pixel to a CSS pixel (within the rounding of a size to whole pixels); the plot's own canvas
    is not shown (opacity 0);
  - the frame around the scope's plot area, which the margins' tiles hold, is whole along its left edge: on a screenshot,
    every row over the middle of the edge has the frame's column darker than the plot area beside it and the margin
    left of it, so that no seam between the tiles shows;
  - a pointer over the scope's plot area gives the cursor's readout, the plot's own canvas taking the pointer under the
    tiles;
  - low-power drawing turned off takes the tiles away and shows the plot's canvas again, and on again makes them.

Then every page loads with low-power drawing on at 2 device pixels to a CSS pixel with no uncaught exception, and the
lock-in page's strip chart has its tiles while its X-Y and polar plots have none. At 2, screenshots of the scope's top
left corner with low-power drawing on, with tiles and without them (the screen's density made 1 for the page, as low-
power drawing drew before), and of the whole main page go to --out.

Nothing plays sound and no engine is started; Edge is stopped and its temporary profile deleted at the end.

    python frontend/checks/plot_tiles_render_check.py [--out DIR] [--port 8835] [--cdp-port 9285]"""

import argparse
import asyncio
import base64
import io
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession, web

import zoom_render_check as zr  # its static server, DevTools client and printed checks
from zoom_render_check import check_close


def check(name, ok, detail=""):
    """zoom_render_check's check, its detail written as text."""
    zr.check(name, bool(ok), str(detail))

PAGES = ["/", "/generator", "/lockin", "/fra", "/sweeps", "/impedance", "/meters", "/files", "/filters",
         "/calibration", "/correlation", "/static/xy.html", "/static/waterfall.html", "/static/zoomspectrum.html"]

FEED = """(() => {
  const span = parseFloat($('span').value), n = 2000, x0 = -parseFloat($('tpos').value) * span;
  const data = new Float32Array(n); for (let i = 0; i < n; i++) data[i] = 0.5 * Math.sin(i / 40);
  scopeFrame = {kind: KIND_SCOPE, channels: 1, points: n, flags: 0, x0, dx: span / n, data};
  const m = 4097, df = 24000 / (m - 1), s = new Float32Array(m);
  for (let i = 0; i < m; i++) s[i] = -100 + 10 * Math.sin(i / 50);
  specFrame = {kind: KIND_SPECTRUM, channels: 1, points: m, flags: 0, x0: 0, dx: df, data: s};
  requestDraw(); return true; })()"""

TILES = """((P) => {
  if (!P.tiles) return {tiles: false, opacity: P.canvas.style.opacity};
  const r = t => { const c = P.tiles[t].cv, w = parseFloat(c.style.width), h = parseFloat(c.style.height);
                   return {x: w > 0 ? c.width / w : 0, y: h > 0 ? c.height / h : 0}; };
  return {tiles: true, opacity: P.canvas.style.opacity, plot: r('plot'), top: r('top'), bottom: r('bottom'),
          left: r('left'), right: r('right')};
})"""


def png_pixels(data):
    from PIL import Image  # noqa: PLC0415
    im = Image.open(io.BytesIO(data)).convert("RGB")
    return im, im.load()


async def settle(cdp, n=6):
    await cdp.frames(n)
    await asyncio.sleep(0.2)
    await cdp.frames(2)


async def low_power(cdp, on):
    await cdp.js(f"(() => {{ ScmDisplay.set({{lowPower: {'true' if on else 'false'}}}); return true; }})()")
    await settle(cdp)


async def main_page(cdp, base, out, scale):
    tag = f"at {scale}"
    await zr.open_page(cdp, base, "/", "typeof scopePlot === 'object' && typeof KIND_SCOPE !== 'undefined'")
    await low_power(cdp, True)
    await cdp.js(FEED)
    await settle(cdp)
    for name in ("scopePlot", "specPlot", "sgramPlot"):
        t = await cdp.js(f"{TILES}({name})")
        check(f"{tag}: {name} drawn in tiles, its own canvas not shown", t["tiles"] and t["opacity"] == "0",
              f"tiles {t['tiles']}, opacity {t['opacity']!r}")
        if not t["tiles"]:
            continue
        for side in ("top", "bottom", "left", "right"):
            check_close(f"{tag}: {name}, the {side} margin's tile at the screen's density (device px a CSS px)",
                        t[side]["x"], scale, 0.05 * scale)
        check_close(f"{tag}: {name}, the plot area's tile at one device pixel a CSS pixel", t["plot"]["x"], 1, 0.05)
    # the frame's left edge on a screenshot of the scope (device pixels)
    g = await cdp.js("(() => { const P = scopePlot; P.canvas.scrollIntoView({block: 'center'});"
                     " const r = P.canvas.getBoundingClientRect();"
                     " return {x: r.left + scrollX, y: r.top + scrollY, w: r.width, h: r.height, l: P.m.l, t: P.m.t,"
                     " ph: P.ph}; })()")
    await settle(cdp, 2)
    shot = await cdp.call("Page.captureScreenshot", format="png",
                          clip={"x": g["x"], "y": g["y"], "width": g["w"], "height": g["h"], "scale": 1})
    im, px = png_pixels(base64.b64decode(shot["data"]))
    k = im.width / g["w"]  # device pixels a CSS pixel in the shot
    col = int(g["l"] * k)  # the frame's first device column
    lum = lambda p: sum(p) / 3  # noqa: E731
    rows = range(int((g["t"] + 0.25 * g["ph"]) * k), int((g["t"] + 0.75 * g["ph"]) * k))
    broken = 0
    for y in rows:
        frame = min(lum(px[col, y]), lum(px[min(im.width - 1, col + 1), y]))
        # the lightest pixel a few CSS pixels inside and outside, clear of a trace or a label crossing there
        inside = max(lum(px[min(im.width - 1, x), y]) for x in range(col + int(3 * k), col + int(8 * k)))
        outside = max(lum(px[max(0, x), y]) for x in range(col - int(5 * k), col - int(1 * k)))
        if not (frame < inside - 3 and frame < outside - 3):
            broken += 1
    check(f"{tag}: the scope's frame whole along its left edge (rows where it does not show, of {len(rows)})",
          broken == 0, broken)
    # the pointer over the plot area: the readout
    await cdp.call("Input.dispatchMouseEvent", type="mouseMoved", x=g["x"] - (await cdp.js("scrollX")) + g["l"] + 200,
                   y=g["y"] - (await cdp.js("scrollY")) + g["t"] + 100)
    await settle(cdp, 4)
    readout = await cdp.js("$('scope-cursor') ? $('scope-cursor').textContent : ''")
    check(f"{tag}: a pointer over the scope's plot area gives the readout under the tiles", bool(readout.strip()),
          repr(readout[:40]))
    if scale == 2:
        await corner(cdp, out, "scope_corner_tiles")
        shot = await cdp.call("Page.captureScreenshot", format="png")
        (out / "main_page_tiles.png").write_bytes(base64.b64decode(shot["data"]))
        # low-power drawing as it drew before: the screen's density made 1 for this page, so that no tiles are made
        await cdp.js("(() => { ScmDisplay.screenRatio = () => 1; for (const P of [scopePlot, specPlot, sgramPlot])"
                     " { P.resize(); } requestDraw(); return true; })()")
        await settle(cdp)
        await corner(cdp, out, "scope_corner_no_tiles")
        await cdp.js("(() => { delete ScmDisplay.screenRatio; return true; })()")
        await zr.open_page(cdp, base, "/", "typeof scopePlot === 'object' && typeof KIND_SCOPE !== 'undefined'")
        await cdp.js(FEED)
        await settle(cdp)
    await low_power(cdp, False)
    t = await cdp.js(f"{TILES}(scopePlot)")
    check(f"{tag}: low-power drawing off: no tiles, the plot's canvas shown", not t["tiles"] and t["opacity"] == "",
          f"tiles {t['tiles']}, opacity {t['opacity']!r}")
    await low_power(cdp, True)
    t = await cdp.js(f"{TILES}(scopePlot)")
    check(f"{tag}: low-power drawing on again: the tiles again", t["tiles"], t["tiles"])


async def corner(cdp, out, name):
    g = await cdp.js("(() => { const P = scopePlot; P.canvas.scrollIntoView({block: 'center'});"
                     " const r = P.canvas.getBoundingClientRect();"
                     " return {x: r.left + scrollX + P.m.l - 50, y: r.top + scrollY + P.m.t - 14}; })()")
    await settle(cdp, 2)
    r = await cdp.call("Page.captureScreenshot", format="png",
                       clip={"x": g["x"], "y": g["y"], "width": 120, "height": 60, "scale": 4})
    (out / f"{name}.png").write_bytes(base64.b64decode(r["data"]))


async def every_page(cdp, base):
    for path in PAGES:
        cdp.exceptions.clear()
        await cdp.call("Page.navigate", url=f"{base}{path}")
        await asyncio.sleep(1.5)
        await settle(cdp, 4)
        check(f"{path}: loads with low-power drawing on at 2, no uncaught exception", not cdp.exceptions,
              "; ".join(cdp.exceptions[:3]))
        if path == "/lockin":
            t = await cdp.js("({strip: !!strip.tiles, polar: !!polar.tiles, phasor: !!phasor.tiles})")
            check("/lockin: the strip chart in tiles, the X-Y and polar plots whole", t["strip"] and not t["polar"]
                  and not t["phasor"], t)


async def browse(args, out, base):
    async with ClientSession() as session:
        t0 = time.monotonic()
        while True:
            try:
                targets = await (await session.get(f"http://127.0.0.1:{args.cdp_port}/json/list")).json()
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
        print("Plots drawn in tiles under low-power drawing")
        for scale in (1.25, 1.5, 2):
            await cdp.call("Emulation.setDeviceMetricsOverride", width=1400, height=900, deviceScaleFactor=scale,
                           mobile=False)
            await main_page(cdp, base, out, scale)
        check("no uncaught exception on the main page", not cdp.exceptions, "; ".join(cdp.exceptions[:5]))
        await every_page(cdp, base)
        # low-power drawing off again for the browser profile (deleted anyway)
        await cdp.js("(() => { ScmDisplay.set({lowPower: false}); return true; })()")
        task.cancel()
        await ws.close()


async def run(args, out, base):
    loop = asyncio.get_running_loop()
    loop.set_exception_handler(lambda lp, ctx: None if isinstance(ctx.get("exception"), ConnectionResetError)
                               else lp.default_exception_handler(ctx))
    runner = web.AppRunner(zr.pages_app())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", args.port).start()
    try:
        await browse(args, out, base)
    finally:
        await runner.cleanup()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None, help="folder for the screenshots (default: a new temporary folder)")
    ap.add_argument("--port", type=int, default=8835, help="the port of the pages' server")
    ap.add_argument("--cdp-port", type=int, default=9285)
    args = ap.parse_args()
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="scm-plot-tiles-"))
    out.mkdir(parents=True, exist_ok=True)
    args.port = zr.free_port(args.port)
    args.cdp_port = zr.free_port(args.cdp_port)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    print(f"pages from {zr.WEB} at http://127.0.0.1:{args.port}; screenshots in {out}")
    edge = subprocess.Popen([str(zr.programs.browser()), *zr.programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={args.cdp_port}", f"--user-data-dir={profile}",
                             "--window-size=1400,900", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(run(args, out, f"http://127.0.0.1:{args.port}"))
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        time.sleep(0.5)
        try:
            import psutil
            key = str(profile).lower()
            for p in psutil.process_iter(["name", "cmdline"]):
                try:
                    if (p.info["name"] or "").lower() in zr.programs.BROWSER_PROCESSES and \
                            key in " ".join(p.info["cmdline"] or []).lower():
                        p.kill()
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
        except ImportError:
            pass
        shutil.rmtree(profile, ignore_errors=True)
    print("all checks passed" if not zr.FAILED else f"{len(zr.FAILED)} checks failed: {zr.FAILED}")
    return 1 if zr.FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
