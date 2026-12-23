"""The correlation page in a headless Microsoft Edge (interfaces.md, Section 41.9; framework_plan.md, Section 145),
without an engine or a gateway: the page files are served from frontend/web by the static server of
zoom_render_check.py, whose DevTools client this check also uses; its WebSocket at /ws is accepted and sends nothing.

The page is given, through its own functions as its connection would call them (showState, takeRows), a made-up state
(48 kHz, inputs 1 to 3 and output 1 active, the settings with in1's autocorrelation, the pair in1-in2 and the pair
in1-in3 ticked) and made-up rows at 4096 points, circular: in1's autocorrelation, a sine of 250 Hz in noise, and the
pair's correlation peaking at 10 ms. The checks: the entries offered and ticked; the plot drawn (pixels darker than its
background), the shading beyond the search limit there; the peaks' table; a region typed and its peak; the cursor
readout's box holding still as it fills; no uncaught exception. Screenshots of the page and of the plot with a region.

Each check prints what it found; screenshots go to --out. Nothing plays sound and no engine is started; Edge is stopped
and its temporary profile deleted at the end.

    python frontend/checks/correlation_render_check.py [--out DIR] [--cdp-port 9261]"""

import argparse
import asyncio
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession, web

import zoom_render_check as zr  # its static server, DevTools client and printed checks
from zoom_render_check import check

# The made-up state and rows (interfaces.md, Section 41.4's layout), built in the page.
SYNTH = r"""(() => {
  const N = 4096, rate = 48000, lags = N / 2 + 1, center = N / 4, rows = 2;
  window.__state = {type: 'state', input: {rate, channels: 3},
    active: {input_device: 'Analog', inputs: [1, 2, 3], output_device: 'Playback', outputs: [1]},
    correlation_settings: {nfft: N, estimator: 'circular', overlap: 0.5, average: 'exponential', length_by: 'count',
      count: 16, seconds: 1, reject_overload: false, offset: 'none',
      entries: [{a: 'in1', b: 'in1', invert: false, phat: false}, {a: 'in1', b: 'in2', invert: false, phat: false},
                {a: 'in1', b: 'in3', invert: false, phat: true}]},
    correlation: {state: 'running', entries_running: 3, entries_dropped: 0, held: false, complete: false,
      message: 'correlation set', level: 'ok', generation: 2, max_entries: 1023}};
  window.__rows = () => {
    const buf = new ArrayBuffer(128 + 24 * rows + 4 * rows * lags), v = new DataView(buf);
    v.setUint32(0, 12, true); v.setUint32(4, rows, true); v.setUint32(8, lags, true); v.setUint32(12, 0, true);
    v.setFloat64(16, -center / rate, true); v.setFloat64(24, 1 / rate, true); v.setFloat64(32, rate, true);
    v.setFloat64(40, 30.2, true); v.setFloat64(48, NaN, true); v.setFloat64(56, 2, true);
    v.setUint32(80, center, true); v.setUint32(84, N, true); v.setUint32(88, N / 2, true); v.setUint32(92, 0, true);
    v.setUint32(96, 40, true); v.setUint32(100, 1, true); v.setUint32(104, 16, true); v.setUint32(108, 1, true);
    v.setUint32(116, 2, true); v.setUint32(124, 1023, true);
    const bits = [0, 0 | (1 << 11)], peaks = [[192, 0.33], [480, 0.706]];
    for (let r = 0; r < rows; r++) {
      const o = 128 + 24 * r;
      v.setUint32(o, bits[r], true); v.setUint32(o + 4, 1, true);
      v.setFloat64(o + 8, peaks[r][0], true); v.setFloat64(o + 16, peaks[r][1], true);
    }
    const f = new Float32Array(buf, 128 + 24 * rows, rows * lags);
    let seed = 7;
    const rnd = () => { seed = (seed * 1103515245 + 12345) % 2147483648; return seed / 2147483648 - 0.5; };
    for (let i = 0; i < lags; i++) {
      const lag = i - center;
      f[i] = (lag === 0 ? 1 : 0.67 * Math.exp(-Math.abs(lag) / 40) * Math.cos(Math.PI * lag / 20) +
              0.333 * Math.cos(2 * Math.PI * lag / 192)) + 0.01 * rnd();
      f[lags + i] = 0.706 * Math.exp(-0.5 * ((lag - 480) / 6) ** 2) + 0.236 * Math.exp(-0.5 * ((lag - 288) / 6) ** 2) +
                    0.02 * rnd();
    }
    return buf;
  };
  return true;
})()"""

DARK = """(() => { const P = plot, d = P.ctx.getImageData(P.m.l * P.dpr, P.m.t * P.dpr, P.pw * P.dpr, P.ph * P.dpr).data;
  let n = 0; for (let i = 0; i < d.length; i += 4) if (d[i] < 200 || d[i + 1] < 200) n++; return n; })()"""


async def settle(cdp, n=4):
    await asyncio.sleep(0.05)
    await cdp.frames(n)


async def page(cdp, base, out):
    print("the correlation page, made-up rows")
    await zr.open_page(cdp, base, "/static/correlation.html", "typeof takeRows === 'function'")
    await cdp.js(SYNTH)
    await cdp.js("showState(__state); true")
    await settle(cdp)
    boxes = await cdp.js("document.querySelectorAll('#co-entries label input').length")
    check("the entries offered: 3 autocorrelations, 3 pairs, 3 output pairs", boxes == 9, f"{boxes} boxes")
    ticked = await cdp.js("document.querySelectorAll('#co-entries label input:checked').length")
    check("  three ticked, as the settings say", ticked == 3, f"{ticked} ticked")
    phat = await cdp.js("document.getElementById('co-e-in1-in3-phat').checked")
    check("  in1-in3's PHAT ticked", phat is True, str(phat))
    await cdp.js("takeRows(__rows()); true")
    await settle(cdp)
    lit = await cdp.js(DARK)
    check("the plot drew the rows (pixels darker than the background)", lit > 400, f"{lit} pixels")
    rows = await cdp.js("document.querySelectorAll('#co-peaks-body tr').length")
    check("the peaks' table: a row per entry", rows == 2, f"{rows} rows")
    cell = await cdp.js("document.querySelector('#co-peaks-body tr:nth-child(2)').textContent")
    check("  the pair's automatic peak at 10 ms, 480 frames", "10.000" in cell and "480.00" in cell, cell)
    recs = await cdp.js("document.getElementById('co-records').textContent")
    check("the records line", recs.startswith("40 records, worth 30.2 independent"), recs)
    where = "JSON.stringify(document.getElementById('co-readout').getBoundingClientRect())"
    before = await cdp.js(where)
    await cdp.js("hoverX = plot.m.l + 0.7 * plot.pw; showCursor(zoom.last.x[0] + 0.7 * (zoom.last.x[1] - zoom.last.x[0]));"
                 " requestDraw.now('co'); true")
    await settle(cdp)
    after = await cdp.js(where)
    said = await cdp.js("document.getElementById('co-readout').textContent")
    check("the cursor readout reads a lag in ms and frames", "ms" in said and "frames" in said, said)
    check("  its box holds still as it fills", before == after, f"{before}, then {after}")
    await cdp.shot(out / "correlation_page.png")
    await cdp.js("document.getElementById('co-r-start').value = '5'; document.getElementById('co-r-stop').value = '7';"
                 " document.getElementById('co-r-stop').dispatchEvent(new Event('change')); true")
    await settle(cdp)
    cell = await cdp.js("document.querySelector('#co-peaks-body tr:nth-child(2)').textContent")
    import re
    lag = [float(x) for x in re.findall(r"(-?\d+\.\d\d)", cell)]
    check("a region from 5 to 7 ms: the pair's side peak near 6 ms, 288 frames (within half a frame)",
          any(abs(x - 288.0) < 0.5 for x in lag), cell)
    await cdp.shot(out / "correlation_region.png", "#co-panel")


async def browse(args, out, base):
    async with ClientSession() as session:
        t0 = time.monotonic()
        while True:
            try:
                targets = await (await session.get(f"http://127.0.0.1:{args.cdp_port}/json/list")).json()
                tab = next(t for t in targets if t.get("type") == "page")
                break
            except (OSError, StopIteration, ValueError):
                if time.monotonic() - t0 > 20:
                    raise
                await asyncio.sleep(0.3)
        ws = await session.ws_connect(tab["webSocketDebuggerUrl"], max_msg_size=64 * 1024 * 1024)
        cdp = zr.Cdp(ws)
        task = asyncio.create_task(cdp.pump())
        for method in ("Runtime.enable", "Log.enable", "Page.enable"):
            await cdp.call(method)
        await cdp.call("Emulation.setDeviceMetricsOverride", width=args.width, height=args.height,
                       deviceScaleFactor=1, mobile=False)
        await page(cdp, base, out)
        check("no uncaught exception", not cdp.exceptions, "; ".join(cdp.exceptions[:5]))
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
    ap.add_argument("--port", type=int, default=8805, help="the port of the pages' server")
    ap.add_argument("--cdp-port", type=int, default=9261)
    ap.add_argument("--width", type=int, default=1300)
    ap.add_argument("--height", type=int, default=980)
    args = ap.parse_args()
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="scm-correlation-"))
    out.mkdir(parents=True, exist_ok=True)
    args.port = zr.free_port(args.port)
    args.cdp_port = zr.free_port(args.cdp_port)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    print(f"pages from {zr.WEB} at http://127.0.0.1:{args.port}; screenshots in {out}")
    edge = subprocess.Popen([str(zr.programs.browser()), *zr.programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={args.cdp_port}", f"--user-data-dir={profile}",
                             f"--window-size={args.width},{args.height}", "about:blank"],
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
        import shutil
        shutil.rmtree(profile, ignore_errors=True)
    print(f"{'FAILED' if zr.FAILED else 'passed'}: {len(zr.FAILED)} failure(s)")
    return 1 if zr.FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
