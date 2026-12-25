"""The 3D waterfall window's drawing taken apart in a headless Edge drawing on the processor (--disable-gpu), as the
render check runs it (frontend/checks/waterfall_render_check.py, whose made-up rows and browser setup it uses), for
plan Section 150.6: the shift as it was (the spare canvas cleared, the picture copied with source-over) and as built
(one copy with the operation copy and the uncovered bands cleared, Wf3d.shift) for one and three steps; a slice drawn
behind what is there (destination-over, as a new slice is) and over it (source-over, as a repaint draws it); a frame
without a repaint; the window's own addSlice and addSlices of three; and the flush alone. Each item is drawn 200 times
(a frame 50 times), each followed by getImageData of one pixel of the canvas drawn, which makes the browser draw what
was recorded; three rounds, the median of the three means printed in ms, with the picture's size. The stack is filled
first with 150 rows, so that the slices past its front are there too.

    python wf_shift_bench.py [--width 1400] [--height 900] [--rounds 3]

Run from anywhere; it imports the render check from frontend/checks of this repository.
"""
import argparse
import asyncio
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession, web

CHECKS = Path(__file__).resolve().parents[4] / "frontend" / "checks"
sys.path.insert(0, str(CHECKS))
import waterfall_render_check as wr  # noqa: E402  (its SYNTH rows)
import zoom_render_check as zr  # noqa: E402  (its static server, DevTools client, Edge's path and flags)

BENCH = """(() => {
  const g = geometry(plot), C = columns(g), sc = scale(), L = look();
  const flush = c => c.cx.getImageData(0, 0, 1, 1);
  const time = (n, fn) => {
    const t = performance.now();
    for (let k = 0; k < n; k++) fn();
    return (performance.now() - t) / n;
  };
  const s0 = slices[0];
  const out = {PW: g.PW, PH: g.PH, W: g.W, H: g.H, Mw: g.Mw, n: g.n, held: slices.length};
  out.flush = time(200, () => flush(spare));
  out.oldShift = time(200, () => { const s = spare.cx; s.globalCompositeOperation = "source-over";
    s.clearRect(0, 0, g.PW, g.PH); s.drawImage(pic.cv, -g.dx, g.dy); flush(spare); });
  out.shift1 = time(200, () => { Wf3d.shift(spare, pic, g, 1); flush(spare); });
  out.shift3 = time(200, () => { Wf3d.shift(spare, pic, g, 3); flush(spare); });
  out.behind = time(200, () => { Wf3d.drawBehind(spare.cx, slices, g, C, sc, L, 1); flush(spare); });
  const h = Wf3d.buffer(g.Mw);
  out.over = time(200, () => { spare.cx.globalCompositeOperation = "source-over";
    Wf3d.drawSlice(spare.cx, g, 0, Wf3d.heights(s0, C, sc, h), Wf3d.styles(spare.cx, L, g.y0, g.hs, s0.brk), false);
    flush(spare); });
  requestDraw.now('wf'); plot.ctx.getImageData(0, 0, 1, 1);
  out.frame = time(50, () => { requestDraw.now('wf'); plot.ctx.getImageData(0, 0, 1, 1); });
  out.add1 = time(200, () => { addSlice({data: s0.data, brk: false}); flush(pic); });
  out.add3 = time(200, () => { addSlices([0, 1, 2].map(() => ({data: s0.data, brk: false}))); flush(pic); });
  return out;
})()"""

ITEMS = [("flush", "the flush alone (getImageData of one pixel)"),
         ("oldShift", "the shift as it was: clear, then copy with source-over"),
         ("shift1", "the shift as built, one step: copy with copy, bands cleared"),
         ("shift3", "the shift as built, three steps"),
         ("behind", "one slice drawn behind (destination-over), as a new slice"),
         ("over", "one slice drawn over (source-over), as in a repaint"),
         ("frame", "a frame without a repaint"),
         ("add1", "addSlice: one slice, its shift and its drawing"),
         ("add3", "addSlices: three slices of one message, one shift")]


async def bench(cdp, base, rounds):
    await zr.open_page(cdp, base, "/static/waterfall.html",
                       "typeof slices !== 'undefined' && typeof plot !== 'undefined'")
    await cdp.js(wr.SYNTH)
    await cdp.js("__rows(40, true)")
    await wr.settle(cdp)
    for _ in range(110):
        await cdp.js("__rows(1)")
    await wr.settle(cdp)
    runs = []
    for r in range(rounds):
        await cdp.js("repaintDue = true; requestDraw.now('wf'); true")
        runs.append(await cdp.js(BENCH))
    first = runs[0]
    print(f"picture {first['PW']} x {first['PH']} px (plot area {first['W']} x {first['H']}), {first['Mw']} columns a "
          f"slice, N = {first['n']}, {first['held']} slices held; {rounds} rounds")
    for key, label in ITEMS:
        vals = [x[key] for x in runs]
        print(f"  {label}: median {statistics.median(vals):.3f} ms (rounds {', '.join(f'{v:.3f}' for v in vals)})")


async def browse(args, base):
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
        await cdp.call("Emulation.setDeviceMetricsOverride", width=args.width, height=args.height,
                       deviceScaleFactor=1, mobile=False)
        await bench(cdp, base, args.rounds)
        task.cancel()
        await ws.close()


async def run(args, base):
    runner = web.AppRunner(zr.pages_app())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", args.port).start()
    try:
        await browse(args, base)
    finally:
        await runner.cleanup()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8797)
    ap.add_argument("--cdp-port", type=int, default=9257)
    ap.add_argument("--width", type=int, default=1400)
    ap.add_argument("--height", type=int, default=900)
    ap.add_argument("--rounds", type=int, default=3)
    args = ap.parse_args()
    args.port = zr.free_port(args.port)
    args.cdp_port = zr.free_port(args.cdp_port)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    edge = subprocess.Popen([str(zr.programs.browser()), *zr.programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={args.cdp_port}", f"--user-data-dir={profile}",
                             f"--window-size={args.width},{args.height}", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(run(args, f"http://127.0.0.1:{args.port}"))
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
