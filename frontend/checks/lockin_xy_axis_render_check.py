"""The lock-in page's X-Y plot in a headless Microsoft Edge: a point with Y = 0 (a phase of 0) on the X axis and a
point with X = 0 (a phase of 90 degrees) on the Y axis, measured in the canvas's own pixels, without an engine or a
gateway (interfaces.md, Section 16; the static server and DevTools client of zoom_render_check.py).

Demodulator 1 is held at X = 0.1 FS, Y = 0 and demodulator 2 at X = 0, Y = 0.05 FS, as frames handed to the page's own
addFrames. For each display scale (1, 1.5 and 2 device pixels to a CSS pixel) and two window sizes the check finds,
from the canvas's pixels, the vertical centroid of the X axis line, away from the points, and that of the newest
point of demodulator 1, then the horizontal centroids of the Y axis line and of the newest point of demodulator 2;
each pair must agree within a fifth of a device pixel. Before the fix the axes were drawn up to a CSS pixel below and
right of the values, and the points showed above the X axis and left of the Y axis. Zoomed screenshots of the plot's
middle go to --out.

Nothing plays sound and no engine is started; Edge is stopped and its temporary profile deleted at the end.

    python frontend/checks/lockin_xy_axis_render_check.py [--out DIR] [--cdp-port 9253]"""

import argparse
import asyncio
import base64
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession, web

import zoom_render_check as zr  # its static server, DevTools client and printed checks
from zoom_render_check import check_close

# Two demodulators on, 600 frames at 50 a second: demodulator 1 at X = 0.1, Y = 0; demodulator 2 at X = 0, Y = 0.05.
FEED = """(() => {
  snap = {demods: Array.from({length: LI_DEMODS}, (_, j) => ({enabled: j < 2, r: j ? 0.05 : 0.1,
                                                           phase: j ? Math.PI / 2 : 0, x: 0, y: 0}))};
  const ch = 2 * LI_DEMODS, n = 600, buf = new ArrayBuffer(32 + 4 * ch * n), dv = new DataView(buf);
  dv.setUint32(0, KIND_LOCKIN, true); dv.setUint32(4, ch, true); dv.setUint32(8, n, true);
  dv.setFloat64(16, 0, true); dv.setFloat64(24, 0.02, true);
  const v = new Float32Array(buf, 32, ch * n);  // channel-major: X and Y of each demodulator, n frames each
  for (let k = 0; k < n; k++) { v[k] = 0.1; v[n + k] = 0; v[2 * n + k] = 0; v[3 * n + k] = 0.05; }
  addFrames(buf);
  requestDraw();
  return chart.n;
})()"""

# The centroids, in device pixels of the X-Y canvas, of each axis line (on a line across it, an eighth of the side in
# from the square's edge, clear of the points and of the grid's other lines) and of each newest point (on the line
# through its centre): each pixel weighted by how far its colour has gone from the plot's background towards the
# line's or the point's colour.
MEASURE = """(() => {
  const P = polar, d = P.dpr, cv = P.canvas, W = cv.width, H = cv.height;
  const img = P.ctx.getImageData(0, 0, W, H).data;
  const rgbOf = colour => { const k = document.createElement('canvas'); k.width = k.height = 1;
                            const g = k.getContext('2d'); g.fillStyle = colour; g.fillRect(0, 0, 1, 1);
                            return [...g.getImageData(0, 0, 1, 1).data.slice(0, 3)]; };
  const px = (x, y) => [img[4 * (y * W + x)], img[4 * (y * W + x) + 1], img[4 * (y * W + x) + 2]];
  const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
  const bg = rgbOf(cssVar('--plot')), frame = rgbOf(cssVar('--frame'));
  const dot1 = rgbOf(demodColour(0)), dot2 = rgbOf(demodColour(1));
  const weight = (p, to) => Math.max(0, Math.min(1, 1 - dist(p, to) / dist(bg, to)));
  // the square's outer pixels' centres (CSS px) as the plot set them for its zoom, and the range at home
  const l = polarSquare.m.l, t = polarSquare.m.t, n = polarSquare.pw, r = polarAuto.ymax;
  const X = x => l + (x + r) / (2 * r) * n, Y = y => t + (r - y) / (2 * r) * n;
  const centroid = (fixed, from, to, at, colour, along) => {  // along 'y': rows at column fixed; 'x': columns at row
    let s = 0, sw = 0;
    for (let k = from; k <= to; k++) {
      const w = weight(along === 'y' ? at(fixed, k) : at(k, fixed), colour);
      s += w * (k + 0.5); sw += w;
    }
    return sw > 0 ? s / sw : NaN;
  };
  const win = Math.ceil(5 * d);
  const yAxisRow = Math.round(Y(0) * d), xAxisCol = Math.round(X(0) * d);
  const xAxisAt = Math.floor((l + n / 8) * d), yAxisAt = Math.floor((t + n / 8) * d);
  const p1 = [Math.floor(X(0.1) * d), yAxisRow], p2 = [xAxisCol, Math.floor(Y(0.05) * d)];
  return {dpr: d, canvas: [cv.clientWidth, cv.clientHeight], square: [l - 0.5, t - 0.5, n + 1],
          xAxis: centroid(xAxisAt, yAxisRow - win, yAxisRow + win, px, frame, 'y'),
          point1: centroid(p1[0], p1[1] - win, p1[1] + win, px, dot1, 'y'),
          yAxis: centroid(yAxisAt, xAxisCol - win, xAxisCol + win, px, frame, 'x'),
          point2: centroid(p2[1], p2[0] - win, p2[0] + win, px, dot2, 'x'),
          centre: [X(0), Y(0)]};
})()"""


async def one(cdp, base, out, width, height, scale):
    tag = f"{width} x {height} at {scale}"
    await cdp.call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=scale,
                   mobile=False)
    await zr.open_page(cdp, base, "/lockin", "typeof addFrames === 'function' && typeof polarSquare === 'object'")
    n = await cdp.js(FEED)
    await cdp.frames(6)
    m = await cdp.js(MEASURE)
    print(f"  {tag}: {n} frames; canvas {m['canvas'][0]} x {m['canvas'][1]} CSS px, square at {m['square'][0]}, "
          f"{m['square'][1]}, side {m['square'][2]}; device pixel ratio {m['dpr']}")
    check_close(f"{tag}: the point at Y = 0 on the X axis (its centroid - the axis line's, device px)",
                m["point1"] - m["xAxis"], 0, 0.2)
    check_close(f"{tag}: the point at X = 0 on the Y axis (its centroid - the axis line's, device px)",
                m["point2"] - m["yAxis"], 0, 0.2)
    cx, cy = m["centre"]
    box = await cdp.js("(() => { polar.canvas.scrollIntoView({block: 'center'});"
                       " const r = polar.canvas.getBoundingClientRect();"
                       " return {x: r.left + scrollX, y: r.top + scrollY}; })()")
    clip = {"x": box["x"] + cx - 30, "y": box["y"] + cy - 30, "width": 90, "height": 60, "scale": 4}
    shot = await cdp.call("Page.captureScreenshot", format="png", clip=clip)
    (out / f"xy_axes_{width}x{height}_{scale}.png").write_bytes(base64.b64decode(shot["data"]))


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
        print("Lock-in page: the X-Y plot's points on its axes")
        for width, height in ((1400, 900), (1287, 811)):
            for scale in (1, 1.5, 2):
                await one(cdp, base, out, width, height, scale)
        zr.check("no uncaught exception in the page", not cdp.exceptions, "; ".join(cdp.exceptions[:5]))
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
    ap.add_argument("--port", type=int, default=8797, help="the port of the pages' server")
    ap.add_argument("--cdp-port", type=int, default=9253)
    args = ap.parse_args()
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="scm-xy-axes-"))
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
