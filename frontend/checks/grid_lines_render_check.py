"""Lines at values against traces at those values, measured in the canvases' own pixels, in a headless Microsoft Edge
without an engine or a gateway (interfaces.md, Section 9.2; the static server and DevTools client of
zoom_render_check.py). The pages draw each such line through lineAt (plot.js), at most half a device pixel from its
value; they used to round to whole CSS pixels and add a half, up to a whole CSS pixel below or right of the value.

Three plots: the main page's scope, a trace at 0 FS against the zero line; the main page's spectrum, a level at
-60 dBFS against that grid line; and the X-Y window (its ranges by hand, +-1), a trace along Y = 0 against the X
axis. For each display scale (1, 1.5 and 2 device pixels to a CSS pixel) the check finds, on a column of device pixels
that no other line crosses, the centroid of the line (drawn alone, the trace moved away) and of the trace (each pixel
weighted by how far its colour has gone from the plot's background towards the line's or the trace's colour); the
two must agree within 0.6 device pixels (half a pixel, and a tenth for the measurement). Zoomed screenshots go to --out.

Nothing plays sound and no engine is started; Edge is stopped and its temporary profile deleted at the end.

    python frontend/checks/grid_lines_render_check.py [--out DIR] [--cdp-port 9259]"""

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

# The centroid, in device pixels, of the pixels of colour `colour` on column `fx` (a fraction of the plot area's width)
# within 6 CSS px of the row `y` (CSS px of the canvas), each pixel weighted by how far it has gone from the plot's
# background towards the colour, its step along that way over the colour's own (the colour as it shows over the
# background: the grid's and the zero line's are translucent black, so that two of them drawn on one another go past
# it, a weight above 1); and whether the pixels 9 CSS px above and below on that column are background, so that no
# other line crosses it there.
CENTROID = """((P, fx, y, colour) => {
  const onPlot = c => { const k = document.createElement('canvas'); k.width = k.height = 1;
                        const g = k.getContext('2d'); g.fillStyle = cssVar('--plot'); g.fillRect(0, 0, 1, 1);
                        g.fillStyle = c; g.fillRect(0, 0, 1, 1);
                        return [...g.getImageData(0, 0, 1, 1).data.slice(0, 3)]; };
  const bg = onPlot(cssVar('--plot')), col = onPlot(colour), d = P.dpr;
  const x = Math.floor((P.m.l + fx * P.pw) * d), y0 = Math.floor((y - 6) * d), y1 = Math.ceil((y + 6) * d);
  const img = P.ctx.getImageData(x, y0, 1, y1 - y0).data;
  const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
  const way = [col[0] - bg[0], col[1] - bg[1], col[2] - bg[2]], len2 = way[0] ** 2 + way[1] ** 2 + way[2] ** 2;
  let s = 0, sw = 0;
  for (let k = 0; k < y1 - y0; k++) {
    const p = [img[4 * k] - bg[0], img[4 * k + 1] - bg[1], img[4 * k + 2] - bg[2]];
    const w = Math.max(0, (p[0] * way[0] + p[1] * way[1] + p[2] * way[2]) / len2);
    s += w * (y0 + k + 0.5); sw += w;
  }
  const at = yy => [...P.ctx.getImageData(x, Math.floor(yy * d), 1, 1).data.slice(0, 3)];
  const clear = dist(at(y - 9), bg) < 8 && dist(at(y + 9), bg) < 8;
  return {c: sw > 0 ? s / sw : NaN, weight: sw, clear, dpr: d};
})"""


async def settle(cdp, n=6):
    await cdp.frames(n)
    await asyncio.sleep(0.2)
    await cdp.frames(2)


async def column(cdp, plot, y_expr, colour, fractions):
    """The first fraction of the plot area's width whose column no other line crosses near the row."""
    for fx in fractions:
        m = await cdp.js(f"{CENTROID}({plot}, {fx}, {y_expr}, {colour})")
        if m["clear"]:
            return fx
    return fractions[0]


async def shot(cdp, out, name, plot, y_expr):
    g = await cdp.js(f"(() => {{ const P = {plot}; P.canvas.scrollIntoView({{block: 'center'}});"
                     " const r = P.canvas.getBoundingClientRect();"
                     f" return {{x: r.left + scrollX + P.m.l + P.pw * 0.4, y: r.top + scrollY + {y_expr} - 12}}; }})()")
    r = await cdp.call("Page.captureScreenshot", format="png",
                       clip={"x": g["x"], "y": g["y"], "width": 80, "height": 24, "scale": 4})
    (out / f"{name}.png").write_bytes(base64.b64decode(r["data"]))


async def scope(cdp, base, out, tag):
    await zr.open_page(cdp, base, "/", "typeof scopePlot === 'object' && typeof KIND_SCOPE !== 'undefined'")
    feed = ("(v => { const span = parseFloat($('span').value), n = 2000, x0 = -parseFloat($('tpos').value) * span;"
            " scopeFrame = {kind: KIND_SCOPE, channels: 1, points: n, flags: 0, x0, dx: span / n,"
            " data: new Float32Array(n).fill(v)}; requestDraw(); return true; })")
    zero = "(scopePlot.m.t + scopePlot.ph / 2)"  # 0 FS in the middle of the default range, +-1 FS
    await cdp.js(f"{feed}(0.5)")  # the trace away: the zero line alone
    await settle(cdp)
    fx = await column(cdp, "scopePlot", zero, "cssVar('--zero')", [0.6, 0.63, 0.67, 0.71, 0.55])
    line = await cdp.js(f"{CENTROID}(scopePlot, {fx}, {zero}, cssVar('--zero'))")
    await cdp.js(f"{feed}(0)")  # the trace at 0 FS
    await settle(cdp)
    trace = await cdp.js(f"{CENTROID}(scopePlot, {fx}, {zero}, cssVar(TRACES[0]))")
    check_close(f"{tag}: scope, a trace at 0 FS on the zero line (centroid of the trace - the line's, device px)",
                trace["c"] - line["c"], 0, 0.6)
    await shot(cdp, out, f"scope_{tag.replace(' ', '_')}", "scopePlot", zero)


async def spectrum(cdp, base, out, tag):
    await zr.open_page(cdp, base, "/", "typeof specPlot === 'object' && typeof KIND_SPECTRUM !== 'undefined'")
    feed = ("(v => { const m = 4097, df = 24000 / (m - 1);"
            " specFrame = {kind: KIND_SPECTRUM, channels: 1, points: m, flags: 0, x0: 0, dx: df,"
            " data: new Float32Array(m).fill(v)}; requestDraw(); return true; })")
    # -60 dBFS on the default scale, Top 0 and Bottom -160
    at60 = "(specPlot.m.t + 60 / 160 * specPlot.ph)"
    await cdp.js(f"{feed}(-100)")  # the trace away: the -60 dBFS grid line alone
    await settle(cdp)
    fx = await column(cdp, "specPlot", at60, "cssVar('--grid')", [0.33, 0.37, 0.41, 0.45, 0.53, 0.57, 0.61, 0.65])
    line = await cdp.js(f"{CENTROID}(specPlot, {fx}, {at60}, cssVar('--grid'))")
    await cdp.js(f"{feed}(-60)")
    await settle(cdp)
    trace = await cdp.js(f"{CENTROID}(specPlot, {fx}, {at60}, cssVar(TRACES[0]))")
    check_close(f"{tag}: spectrum, a level of -60 dBFS on its grid line (centroid of the trace - the line's, "
                "device px)",
                trace["c"] - line["c"], 0, 0.6)
    await shot(cdp, out, f"spectrum_{tag.replace(' ', '_')}", "specPlot", at60)


async def xy(cdp, base, out, tag):
    await zr.open_page(cdp, base, "/static/xy.html", "typeof plot === 'object' && typeof takeTrace === 'function'")
    # the ranges by hand, +-1 on both axes, so that the two traces below are drawn on the same axes
    await cdp.js("(() => { $('xy-range').value = 'hand'; $('xy-range').dispatchEvent(new Event('change'));"
                 " for (const [id, v] of [['xy-xlo', -1], ['xy-xhi', 1], ['xy-ylo', -1], ['xy-yhi', 1]]) {"
                 " $(id).value = String(v); $(id).dispatchEvent(new Event('change')); } return true; })()")
    feed = ("(yy => { const n = 801, data = new Float32Array(2 * n);"
            " for (let k = 0; k < n; k++) { data[k] = -0.5 + k / (n - 1); data[n + k] = yy; }"
            " window.postMessage({type: 'scm-xy-trace', channels: 2, points: n, minmax: false, x0: 0,"
            " dx: 1 / 48000, rate: 48000, data, factors: [1, 1], units: ['FS', 'FS'], stopped: false,"
            " held: false, gradeMessage: ''}, location.origin); return true; })")
    y_axis = "(plot.m.t + (drawn.y[1] - 0) / (drawn.y[1] - drawn.y[0]) * plot.ph)"
    f_col = "((0.25 - drawn.x[0]) / (drawn.x[1] - drawn.x[0]))"  # on the trace, clear of the Y axis
    await cdp.js(f"{feed}(0.5)")  # the trace away from the X axis: the axis alone on that column
    await settle(cdp, 8)
    if not await cdp.js("!!drawn"):
        zr.check(f"{tag}: X-Y window drew the trace", False, "nothing drawn")
        return
    line = await cdp.js(f"{CENTROID}(plot, {f_col}, {y_axis}, cssVar('--zero'))")
    await cdp.js(f"{feed}(0)")  # the trace along Y = 0
    await settle(cdp, 8)
    # the trace in the Y input's colour, as the window draws it
    colour = "cssVar(TRACES[(parseInt($('xy-y').value, 10) || 0) % TRACES.length])"
    trace = await cdp.js(f"{CENTROID}(plot, {f_col}, {y_axis}, {colour})")
    zr.check(f"{tag}: X-Y window, the axis found alone, a line's weight (at least 0.8 device px)",
             line["weight"] >= 0.8 * line["dpr"], f"{line['weight']:.2f}")
    # The trace counts as found from half a device pixel per CSS pixel. At one device pixel per CSS pixel the browser
    # covers the 1 CSS px polyline of 800 short segments less than fully: 0.72 of the one row it lies on where the plot
    # puts Y = 0 on a row's centre (Linux, the plot 769 px tall) and 0.87 over the two rows it straddles (Windows, 768
    # px), so that a weight of 0.8 lay inside what a drawn trace gives (0.79 on Linux; xy_trace_weight_diag.py in
    # notes/framework/scripts_archive/linux_port). A column without the trace weighs 0; the centroid below checks where
    # the trace is.
    zr.check(f"{tag}: X-Y window, the trace found (weight at least 0.5 device px)",
             trace["weight"] >= 0.5 * trace["dpr"], f"{trace['weight']:.2f}")
    check_close(f"{tag}: X-Y window, a trace along Y = 0 on the X axis (centroid of the trace - the axis's, device px)",
                trace["c"] - line["c"], 0, 0.6)
    await shot(cdp, out, f"xy_{tag.replace(' ', '_')}", "plot", y_axis)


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
        print("Lines at values against traces at those values")
        for scale in (1, 1.5, 2):
            await cdp.call("Emulation.setDeviceMetricsOverride", width=1400, height=900, deviceScaleFactor=scale,
                           mobile=False)
            tag = f"at {scale}"
            await scope(cdp, base, out, tag)
            await spectrum(cdp, base, out, tag)
            await xy(cdp, base, out, tag)
        zr.check("no uncaught exception in the pages", not cdp.exceptions, "; ".join(cdp.exceptions[:5]))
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
    ap.add_argument("--port", type=int, default=8803, help="the port of the pages' server")
    ap.add_argument("--cdp-port", type=int, default=9259)
    args = ap.parse_args()
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="scm-grid-lines-"))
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
