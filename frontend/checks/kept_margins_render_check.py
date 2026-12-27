"""The plots that keep their axes (interfaces.md, Section 9.9; framework_plan.md, Section 152) drawn again and again
with their axes unchanged, in a headless Microsoft Edge without an engine or a gateway (the static server and
DevTools client of zoom_render_check.py): the main page's scope and spectrum and the X-Y window.

Under keepAxes a frame paints only a band around the plot area again and leaves the margins as painted until what they
hold changes. Whatever a frame draws must lie inside that band, or its strokes pile up outside it, frame after frame:
the grid's and the frame's colours are translucent black, so that a pixel stroked again darkens each time. The grid
lines at the plot area's top and left edges, drawn by lineAt on the device pixels nearest their values, reach up to
half a line beyond the edge, and at 1.25, 1.5 and 2 device pixels to a CSS pixel that half lay outside a band that
started at the edge itself: a dark line grew above the plot area and left of it until a change of scale painted the
margins again.

For each display scale (1, 1.25, 1.5 and 2 device pixels to a CSS pixel) and plot, the check draws the plot once with
its margins painted afresh, measures the sliver of device pixels within one CSS pixel above the plot area's top edge
and left of its left edge (the darkest row or column, as the mean distance of its pixels from the backdrop's colour,
over the middle half of the edge), draws it 150 times more with the same axes, and measures again: the two must agree
within 2 (of the 0 to 441 that an RGB distance spans). Zoomed screenshots of the top left corner at 2 device pixels to a
CSS pixel go to --out, after the 150 draws.

Nothing plays sound and no engine is started; Edge is stopped and its temporary profile deleted at the end.

    python frontend/checks/kept_margins_render_check.py [--out DIR] [--port 8817] [--cdp-port 9277]"""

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

DRAWS = 150

# The darkness of the sliver outside one edge of the plot area: on the device pixels from one CSS pixel outside the
# edge to the edge's own pixel, the row (top) or column (left) whose pixels lie farthest from the backdrop's colour on
# average, over the middle half of the edge.
SLIVER = """((P, edge) => {
  const k = document.createElement('canvas'); k.width = k.height = 1;
  const g = k.getContext('2d'); g.fillStyle = P.backdrop; g.fillRect(0, 0, 1, 1);
  const bg = [...g.getImageData(0, 0, 1, 1).data.slice(0, 3)], d = P.dpr;
  const dist = (p, i) => Math.hypot(p[i] - bg[0], p[i + 1] - bg[1], p[i + 2] - bg[2]);
  let worst = 0;
  if (edge === 'top') {
    const x0 = Math.floor((P.m.l + 0.25 * P.pw) * d), x1 = Math.floor((P.m.l + 0.75 * P.pw) * d);
    for (let y = Math.floor((P.m.t - 1) * d); y < Math.ceil(P.m.t * d); y++) {
      const p = P.ctx.getImageData(x0, y, x1 - x0, 1).data;
      let s = 0; for (let i = 0; i < p.length; i += 4) s += dist(p, i);
      worst = Math.max(worst, s / (x1 - x0));
    }
  } else {
    const y0 = Math.floor((P.m.t + 0.25 * P.ph) * d), y1 = Math.floor((P.m.t + 0.75 * P.ph) * d);
    for (let x = Math.floor((P.m.l - 1) * d); x < Math.ceil(P.m.l * d); x++) {
      const p = P.ctx.getImageData(x, y0, 1, y1 - y0).data;
      let s = 0; for (let i = 0; i < p.length; i += 4) s += dist(p, i);
      worst = Math.max(worst, s / (y1 - y0));
    }
  }
  return worst;
})"""


async def settle(cdp, n=6):
    await cdp.frames(n)
    await asyncio.sleep(0.2)
    await cdp.frames(2)


async def corner(cdp, out, name, plot):
    g = await cdp.js(f"(() => {{ const P = {plot}; P.canvas.scrollIntoView({{block: 'center'}});"
                     " const r = P.canvas.getBoundingClientRect();"
                     " return {x: r.left + scrollX + P.m.l - 8, y: r.top + scrollY + P.m.t - 8}; })()")
    r = await cdp.call("Page.captureScreenshot", format="png",
                       clip={"x": g["x"], "y": g["y"], "width": 32, "height": 24, "scale": 6})
    (out / f"{name}.png").write_bytes(base64.b64decode(r["data"]))


async def measure(cdp, out, tag, plot, draw, word, shoot):
    """The plot drawn once with its margins afresh, then DRAWS times with the same axes."""
    await cdp.js(f"(() => {{ {plot}.marginSig = null; {draw}; return true; }})()")
    fresh = {e: await cdp.js(f"{SLIVER}({plot}, '{e}')") for e in ("top", "left")}
    await cdp.js(f"(() => {{ for (let i = 0; i < {DRAWS}; i++) {draw}; return true; }})()")
    again = {e: await cdp.js(f"{SLIVER}({plot}, '{e}')") for e in ("top", "left")}
    for e in ("top", "left"):
        check_close(f"{tag}: {word}, outside the plot area's {e} edge after {DRAWS} draws with the same axes "
                    f"(darkness then {again[e]:.1f}, after one draw {fresh[e]:.1f}; their difference)",
                    again[e] - fresh[e], 0, 2.0)
    if shoot:
        await corner(cdp, out, f"{word}_corner_{tag.replace(' ', '_')}", plot)


async def scope(cdp, base, out, tag, shoot):
    await zr.open_page(cdp, base, "/", "typeof scopePlot === 'object' && typeof KIND_SCOPE !== 'undefined'")
    await cdp.js("(() => { const span = parseFloat($('span').value), n = 2000, x0 = -parseFloat($('tpos').value) * span;"
                 " const data = new Float32Array(n); for (let i = 0; i < n; i++) data[i] = 0.5 * Math.sin(i / 40);"
                 " scopeFrame = {kind: KIND_SCOPE, channels: 1, points: n, flags: 0, x0, dx: span / n, data};"
                 " requestDraw(); return true; })()")
    await settle(cdp)
    await measure(cdp, out, tag, "scopePlot", "drawScope()", "scope", shoot)


async def spectrum(cdp, base, out, tag, shoot):
    await zr.open_page(cdp, base, "/", "typeof specPlot === 'object' && typeof KIND_SPECTRUM !== 'undefined'")
    await cdp.js("(() => { const m = 4097, df = 24000 / (m - 1), data = new Float32Array(m);"
                 " for (let i = 0; i < m; i++) data[i] = -100 + 10 * Math.sin(i / 50);"
                 " specFrame = {kind: KIND_SPECTRUM, channels: 1, points: m, flags: 0, x0: 0, dx: df, data};"
                 " requestDraw(); return true; })()")
    await settle(cdp)
    await measure(cdp, out, tag, "specPlot", "drawSpectrum()", "spectrum", shoot)


async def xy(cdp, base, out, tag, shoot):
    await zr.open_page(cdp, base, "/static/xy.html", "typeof plot === 'object' && typeof takeTrace === 'function'")
    await cdp.js("(() => { $('xy-range').value = 'hand'; $('xy-range').dispatchEvent(new Event('change'));"
                 " for (const [id, v] of [['xy-xlo', -1], ['xy-xhi', 1], ['xy-ylo', -1], ['xy-yhi', 1]]) {"
                 " $(id).value = String(v); $(id).dispatchEvent(new Event('change')); }"
                 " const n = 801, data = new Float32Array(2 * n);"
                 " for (let k = 0; k < n; k++) { data[k] = Math.sin(k / 60); data[n + k] = Math.cos(k / 45); }"
                 " window.postMessage({type: 'scm-xy-trace', channels: 2, points: n, minmax: false, x0: 0,"
                 " dx: 1 / 48000, rate: 48000, data, factors: [1, 1], units: ['FS', 'FS'], stopped: false,"
                 " held: false, gradeMessage: ''}, location.origin); return true; })()")
    await settle(cdp, 8)
    if not await cdp.js("!!drawn"):
        zr.check(f"{tag}: X-Y window drew the trace", False, "nothing drawn")
        return
    await measure(cdp, out, tag, "plot", "draw()", "xy", shoot)
    reused = await cdp.js("""(() => {
        const old = converted, stats = old.stats;
        draw();
        if (!stats || converted !== old || converted.stats !== stats) return false;
        // Same length, new samples. Keep the storage but recompute both statistics.
        const n = trace.points, data = new Float32Array(n * 2);
        for (let i = 0; i < n; ++i) { data[i] = i; data[n + i] = -i; }
        takeTrace({...trace, data});
        draw();
        return converted !== old && converted.xv === old.xv && converted.stats !== stats &&
               Math.abs(converted.stats.r + 1) < 1e-12;
    })()""")
    zr.check(f"{tag}: X-Y redraw reuses statistics and new samples replace them", reused, str(reused))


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
        print("The plots that keep their axes, drawn again and again with the same axes")
        for scale in (1, 1.25, 1.5, 2):
            await cdp.call("Emulation.setDeviceMetricsOverride", width=1400, height=900, deviceScaleFactor=scale,
                           mobile=False)
            tag = f"at {scale}"
            await scope(cdp, base, out, tag, scale == 2)
            await spectrum(cdp, base, out, tag, scale == 2)
            await xy(cdp, base, out, tag, scale == 2)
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
    ap.add_argument("--port", type=int, default=8817, help="the port of the pages' server")
    ap.add_argument("--cdp-port", type=int, default=9277)
    args = ap.parse_args()
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="scm-kept-margins-"))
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
