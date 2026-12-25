"""The 3D waterfall's picture drawn at a fraction q of the screen's resolution, tried in a headless Edge drawing on the
processor without changing the window's code, for plan Section 150.7 (case G): the window's geometry is replaced in
the page by one with the pixel ratio times q (Wf3d.geometry, as waterfall.js's geometry calls it), so that the
picture, its steps and its lines are drawn on q times as many pixels each way and the frame's copy scales it back up
to the plot area, with the plot's image smoothing held on for q < 1 (the window sets it off for its exact copy). The
rows are the render check's (frontend/checks/waterfall_render_check.py, SYNTH). For each case: a screenshot of the
plot canvas with the made-up rows, then the time of addSlices of three slices (100 times) and of a frame (50 times),
each followed by getImageData of one pixel; three rounds, medians in ms. Cases: a window of 2560 by 1350 CSS pixels at
a pixel ratio of 1 with q = 1, 0.6126 (the picture held to one million pixels) and 0.5; a window of 1400 by 900 at a
pixel ratio of 2 with q = 1 and 0.5 (the picture in CSS pixels), and with the Display dialog's low-power drawing
(every canvas at one pixel per CSS pixel) and q = 1.

    python wf_resolution_bench.py [--out DIR] [--rounds 3]

Screenshots go to --out (default: ../../research_records/waterfall_speed/local/). Run from anywhere; it imports the
render check from frontend/checks of this repository.
"""
import argparse
import asyncio
import json
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession, web

HERE = Path(__file__).resolve().parent
CHECKS = HERE.parents[3] / "frontend" / "checks"
sys.path.insert(0, str(CHECKS))
import waterfall_render_check as wr  # noqa: E402  (its SYNTH rows)
import zoom_render_check as zr  # noqa: E402  (its static server, DevTools client, Edge's path and flags)

PATCH = """(() => {
  window.__q = 1;
  geometry = P => {
    const eta = (parseFloat($("wf-height").value) || 55) / 100, angle = parseFloat($("wf-angle").value) || 0;
    return Wf3d.geometry({pw: P.pw, ph: P.ph, dpr: P.dpr * window.__q}, zRange(), eta, angle, {l: P.m.l, b: P.m.b});
  };
  Object.defineProperty(plot.ctx, "imageSmoothingEnabled",
                        {get: () => window.__q !== 1, set: () => {}, configurable: true});
  const rep0 = repaint;
  repaint = (...a) => { window.__repaints = (window.__repaints || 0) + 1; return rep0(...a); };
  return true;
})()"""
SET_Q = "(() => { window.__q = %r; repaintDue = true; requestDraw.now('wf'); plot.ctx.getImageData(0, 0, 1, 1);" \
        " const g = geometry(plot); return {q: window.__q, dpr: plot.dpr, PW: g.PW, PH: g.PH, Mw: g.Mw, dy: g.dy," \
        " dx: g.dx, line: Math.max(1, Math.round(g.dpr)), canvas: [plot.canvas.width, plot.canvas.height]}; })()"
TIME = """(() => {
  window.__repaints = 0;
  const s0 = slices[0], flush = () => pic.cx.getImageData(0, 0, 1, 1);
  const time = (n, fn) => {
    const t = performance.now();
    for (let k = 0; k < n; k++) fn();
    return (performance.now() - t) / n;
  };
  requestDraw.now('wf');
  addSlices([{data: s0.data, brk: false}]);
  const shifted = !repaintDue;  // the picture took the slice by the shift, not left for a repaint
  const add3 = time(100, () => { addSlices([0, 1, 2].map(() => ({data: s0.data, brk: false}))); flush(); });
  const frame = time(50, () => { requestDraw.now('wf'); plot.ctx.getImageData(0, 0, 1, 1); });
  // the frame's copy of the picture alone, as draw() makes it, with the smoothing the case has and with it off
  const P = plot, c = P.ctx, g = geometry(P);
  const blit = () => time(50, () => {
    c.drawImage(pic.cv, P.m.l - g.L / g.dpr, P.m.t, g.PW / g.dpr, g.PH / g.dpr); c.getImageData(0, 0, 1, 1); });
  const copy = blit();
  const keep = Object.getOwnPropertyDescriptor(c, "imageSmoothingEnabled");
  Object.defineProperty(c, "imageSmoothingEnabled", {get: () => false, set: () => {}, configurable: true});
  const copyNearest = blit();
  Object.defineProperty(c, "imageSmoothingEnabled", keep);
  return {add3, frame, shifted, copy, copyNearest, repaints: window.__repaints || 0};
})()"""

CONFIGS = [("dpr1", 2560, 1350, 1, [1, 0.6126, 0.5], False),
           ("dpr2", 1400, 900, 2, [1, 0.5], False),
           ("dpr2-lowpower", 1400, 900, 2, [1], True)]


async def config(cdp, base, out, rounds, tag, w, h, dpr, qs, low):
    await cdp.call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=dpr, mobile=False)
    await zr.open_page(cdp, base, "/static/waterfall.html",
                       "typeof slices !== 'undefined' && typeof plot !== 'undefined'")
    await cdp.js(f"ScmDisplay.set({{lowPower: {'true' if low else 'false'}}}), true")
    await cdp.js(wr.SYNTH)
    await cdp.js("__rows(40, true)")
    await wr.settle(cdp)
    for _ in range(110):
        await cdp.js("__rows(1)")
    await wr.settle(cdp)
    await cdp.js(PATCH)
    geo = {}
    for q in qs:  # the screenshots first, with the made-up rows
        geo[q] = await cdp.js(SET_Q % q)
        await wr.settle(cdp)
        await cdp.shot(out / f"wf_res_{tag}_q{q:g}.png", "#wf")
    res = []
    for q in qs:
        await cdp.js(SET_Q % q)
        runs = [await cdp.js(TIME) for _ in range(rounds)]
        add3 = statistics.median(r["add3"] for r in runs)
        frame = statistics.median(r["frame"] for r in runs)
        g = geo[q]
        res.append(dict(g, tag=tag, add3=add3, frame=frame, rounds=runs))
        copy = statistics.median(r["copy"] for r in runs)
        near = statistics.median(r["copyNearest"] for r in runs)
        print(f"{tag} q = {q:g}: picture {g['PW']} x {g['PH']} = {g['PW'] * g['PH']} px, canvas {g['canvas']}, "
              f"{g['Mw']} columns, steps {g['dx']} x {g['dy']}, line {g['line']} px; addSlices of three "
              f"{add3:.3f} ms, a frame {frame:.3f} ms, its copy {copy:.3f} ms (nearest {near:.3f}); shifted "
              f"{[r['shifted'] for r in runs]}, repaints {[r['repaints'] for r in runs]} (rounds "
              f"{', '.join(f'{r['add3']:.2f}/{r['frame']:.2f}' for r in runs)})")
    await cdp.js("ScmDisplay.set({lowPower: false}), true")
    return res


async def browse(args, base, out):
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
        allres = []
        for c in CONFIGS:
            allres += await config(cdp, base, out, args.rounds, *c)
        (out / "wf_resolution_bench.json").write_text(json.dumps(allres, indent=1))
        if cdp.exceptions:
            print("exceptions in the page:", cdp.exceptions[:3])
        task.cancel()
        await ws.close()


async def run(args, base, out):
    runner = web.AppRunner(zr.pages_app())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", args.port).start()
    try:
        await browse(args, base, out)
    finally:
        await runner.cleanup()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE.parents[1] / "research_records" / "waterfall_speed" / "local"))
    ap.add_argument("--port", type=int, default=8798)
    ap.add_argument("--cdp-port", type=int, default=9258)
    ap.add_argument("--rounds", type=int, default=3)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    args.port = zr.free_port(args.port)
    args.cdp_port = zr.free_port(args.cdp_port)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    edge = subprocess.Popen([str(zr.programs.browser()), *zr.programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={args.cdp_port}", f"--user-data-dir={profile}",
                             "--window-size=2560,1350", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(run(args, f"http://127.0.0.1:{args.port}", out))
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        time.sleep(0.5)
        import shutil
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    main()
