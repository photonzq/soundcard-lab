"""Why grid_lines_render_check.py finds the X-Y window's trace lighter on Linux at one device pixel per CSS pixel
(weight 0.79 device px where it asks 0.8; 1.01 on Windows): the column of device pixels the check measures, printed
for the axis drawn alone and for the trace along Y = 0 over it, with the background's, the axis's and the trace's
colours, the trace's raw row and the axis's snapped row. Uses the check's own page server, browser and centroid.
Nothing plays sound; no engine or gateway. Run from frontend/checks:

    python <this file> [--scale 1]"""
import argparse
import asyncio
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from aiohttp import ClientSession, web  # noqa: E402

import grid_lines_render_check as glc  # noqa: E402
import zoom_render_check as zr  # noqa: E402

COLUMN = """((P, fx, y) => {
  const d = P.dpr, x = Math.floor((P.m.l + fx * P.pw) * d), y0 = Math.floor((y - 4) * d), y1 = Math.ceil((y + 4) * d);
  const img = P.ctx.getImageData(x, y0, 1, y1 - y0).data, rows = [];
  for (let k = 0; k < y1 - y0; k++) rows.push([y0 + k, img[4 * k], img[4 * k + 1], img[4 * k + 2], img[4 * k + 3]]);
  return {x, rows};
})"""


async def main_async(args):
    runner = web.AppRunner(zr.pages_app())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", args.port).start()
    base = f"http://127.0.0.1:{args.port}"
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
        for method in ("Runtime.enable", "Page.enable"):
            await cdp.call(method)
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1400, height=900, deviceScaleFactor=args.scale,
                       mobile=False)
        await zr.open_page(cdp, base, "/static/xy.html", "typeof plot === 'object' && typeof takeTrace === 'function'")
        await cdp.js("(() => { $('xy-range').value = 'hand'; $('xy-range').dispatchEvent(new Event('change'));"
                     " for (const [id, v] of [['xy-xlo', -1], ['xy-xhi', 1], ['xy-ylo', -1], ['xy-yhi', 1]]) {"
                     " $(id).value = String(v); $(id).dispatchEvent(new Event('change')); } return true; })()")
        feed = ("(yy => { const n = 801, data = new Float32Array(2 * n);"
                " for (let k = 0; k < n; k++) { data[k] = -0.5 + k / (n - 1); data[n + k] = yy; }"
                " window.postMessage({type: 'scm-xy-trace', channels: 2, points: n, minmax: false, x0: 0,"
                " dx: 1 / 48000, rate: 48000, data, factors: [1, 1], units: ['FS', 'FS'], stopped: false,"
                " held: false, gradeMessage: ''}, location.origin); return true; })")
        y_axis = "(plot.m.t + (drawn.y[1] - 0) / (drawn.y[1] - drawn.y[0]) * plot.ph)"
        f_col = "((0.25 - drawn.x[0]) / (drawn.x[1] - drawn.x[0]))"
        colour = "cssVar(TRACES[(parseInt($('xy-y').value, 10) || 0) % TRACES.length])"
        await cdp.js(f"{feed}(0.5)")
        await glc.settle(cdp, 8)
        info = await cdp.js(f"({{dpr: plot.dpr, mt: plot.m.t, ph: plot.ph, ml: plot.m.l, pw: plot.pw,"
                            f" yRaw: {y_axis}, ySnapped: lineAt({y_axis}, plot.dpr), plotCss: cssVar('--plot'),"
                            f" zeroCss: cssVar('--zero'), gridCss: cssVar('--grid'), traceCss: {colour},"
                            f" scheme: matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light',"
                            f" canvasW: plot.canvas.width, canvasH: plot.canvas.height}})")
        print("geometry and colours:", json.dumps(info))
        alone = await cdp.js(f"{COLUMN}(plot, {f_col}, {y_axis})")
        line = await cdp.js(f"{glc.CENTROID}(plot, {f_col}, {y_axis}, cssVar('--zero'))")
        await cdp.js(f"{feed}(0)")
        await glc.settle(cdp, 8)
        over = await cdp.js(f"{COLUMN}(plot, {f_col}, {y_axis})")
        trace = await cdp.js(f"{glc.CENTROID}(plot, {f_col}, {y_axis}, {colour})")
        print(f"column x = {alone['x']} device px; the axis alone: weight {line['weight']:.3f}, centroid {line['c']:.3f};"
              f" the trace over it: weight {trace['weight']:.3f}, centroid {trace['c']:.3f}")
        print(" row   axis alone (RGBA)       trace over it (RGBA)")
        for a, b in zip(alone["rows"], over["rows"]):
            print(f"{a[0]:5d}   {a[1:]!s:22}  {b[1:]!s}")
        task.cancel()
        await ws.close()
    await runner.cleanup()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scale", type=float, default=1)
    args = ap.parse_args()
    args.port = zr.free_port(8813)
    args.cdp_port = zr.free_port(9269)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    browser = subprocess.Popen([str(zr.programs.browser()), *zr.programs.BROWSER_FLAGS, "--headless=new",
                                "--disable-gpu", "--no-first-run", "--no-default-browser-check", "--disable-extensions",
                                "--mute-audio", f"--remote-debugging-port={args.cdp_port}",
                                f"--user-data-dir={profile}", "--window-size=1400,900", "about:blank"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(main_async(args))
    finally:
        browser.terminate()
        try:
            browser.wait(10)
        except subprocess.TimeoutExpired:
            browser.kill()
        time.sleep(0.5)
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    main()
