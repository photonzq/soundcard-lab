"""The zoom spectrum window in a headless Microsoft Edge (interfaces.md, Section 40.5; framework_plan.md, Section 99),
without an engine or a gateway: the page files are served from frontend/web by the static server of
zoom_render_check.py, whose DevTools client this check also uses; its WebSocket at /ws is accepted and sends nothing.

The window is given, through its own functions as its connection would call them (showState, takeTraces, takeRows), a
made-up state (48 kHz, demodulator 1 on a 1 kHz oscillator, the zoom running at m = 8 with 1600 lines) and made-up
results: a carrier at the centre at -6 dBFS with a phase-noise skirt, the mains' sidebands at +-50 Hz and +-100 Hz,
a spur that drifts across the rows, over a floor; the record in progress a quarter filled, its lines broader. Then 40
rows one at a time, the 3D view drawing each by design B; in the browser's own canvas the picture so drawn must be the
one that drawing every slice again gives, pixel for pixel but for the edges' rounding. Screenshots: the whole window, in
dBFS per line, in dBc, and with the absolute frequency axis. Before them the cursor readout is read at 60 % of the
plot's width, and its six slots of fixed width must leave its box and the scale controls where they were without a
reading (plan Section 140.2).

Each check prints what it found; screenshots go to --out. Nothing plays sound and no engine is started; Edge is stopped
and its temporary profile deleted at the end.

    python frontend/checks/zoomspectrum_render_check.py [--out DIR] [--cdp-port 9251]"""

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

# The made-up state and results (Section 40.4's layouts), built in the page.
SYNTH = r"""(() => {
  const L = 1601, N = 2048, m = 8, rate = 48000, fout = rate / 256, dx = fout / N, half = (L - 1) / 2, x0 = -half * dx;
  let seed = 11;
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  // a trace's lines: the carrier on the centre line (the window's main lobe over width lines), its skirt, sidebands,
  // a spur at spurHz, over a floor
  const traceOf = (width, floorShift, spurHz) => {
    const a = new Float32Array(L);
    for (let i = 0; i < L; i++) {
      const f = (i - half) * dx, af = Math.abs(f);
      let p = Math.pow(10, (-150 + floorShift) / 10) + Math.pow(10, (-62 - 20 * Math.log10(Math.max(af, 0.15) / 0.15)) / 10);
      for (const [fs, lv] of [[50, -86], [-50, -86], [100, -96], [-100, -96], [spurHz, -104]]) {
        const d = (f - fs) / dx;
        if (Math.abs(d) < width) p += Math.pow(10, lv / 10) * Math.pow(Math.cos(Math.PI * d / (2 * width)), 2);
      }
      const d0 = f / dx;
      if (Math.abs(d0) < width) p += Math.pow(10, -6 / 10) * Math.pow(Math.cos(Math.PI * d0 / (2 * width)), 2);
      a[i] = 10 * Math.log10(p) + 0.8 * (rnd() - 0.5);
    }
    return a;
  };
  window.__state = {type: "state", input: {rate}, tone: {on: true, freq_hz: 1000}, tones: [],
    lockin: {demods: Array.from({length: 8}, (_, j) => ({on: j === 0, input: "single", a: 0, b: 1, ref: "oscillator",
             ref_index: 0, freq_hz: 1000, harmonic: 1})), plls: [{on: false}, {on: false}]},
    zoom: {on: true, demod: 0, stages: m, points: N, window: "hft144d", count: 0, rate: 3, message: "zoom set", level: "ok"}};
  window.__traces = (records, n) => {
    const buf = new ArrayBuffer(136 + 8 * L), v = new DataView(buf);
    v.setUint32(0, 10, true); v.setUint32(4, 2, true); v.setUint32(8, L, true); v.setUint32(12, 0, true);
    v.setFloat64(16, x0, true); v.setFloat64(24, dx, true); v.setFloat64(32, 1000, true); v.setFloat64(40, rate, true);
    v.setFloat64(48, 4.5386048, true); v.setFloat64(56, 4.5386048 * fout / n, true); v.setFloat64(64, 1, true);
    v.setFloat64(72, 0, true); v.setFloat64(80, 0, true);
    v.setUint32(88, records, true); v.setUint32(92, 0, true); v.setUint32(96, n, true); v.setUint32(100, N, true);
    v.setUint32(104, 2, true); v.setUint32(108, 0, true); v.setUint32(112, m, true); v.setUint32(116, 7, true);
    v.setUint32(120, 4, true); v.setUint32(124, 0, true); v.setUint32(128, 1, true); v.setUint32(132, 1, true);
    new Float32Array(buf, 136, L).set(traceOf(4, 0, 30));
    new Float32Array(buf, 136 + 4 * L, L).set(traceOf(4 * N / n, 10 * Math.log10(N / n), 30));
    return buf;
  };
  window.__q = 0;
  window.__rows = k => {
    const buf = new ArrayBuffer(96 + 8 * k + 4 * k * L), v = new DataView(buf);
    v.setUint32(0, 11, true); v.setUint32(4, k, true); v.setUint32(8, L, true); v.setUint32(12, 0, true);
    v.setFloat64(16, x0, true); v.setFloat64(24, dx, true); v.setFloat64(32, 1000, true); v.setFloat64(40, rate, true);
    v.setFloat64(48, N / fout, true); v.setFloat64(56, 50000, true); v.setFloat64(64, 7000, true);
    v.setUint32(72, 1, true); v.setUint32(76, N, true); v.setUint32(80, m, true); v.setUint32(84, 1, true);
    v.setUint32(88, 1, true);
    const d = new Float32Array(buf, 96 + 8 * k, k * L);
    for (let j = 0; j < k; j++) {
      v.setFloat64(96 + 8 * j, window.__q, true);
      d.set(traceOf(4, 0, 30 - 1.2 * window.__q), j * L);
      window.__q++;
    }
    return buf;
  };
  return true;
})()"""

# The 3D view's picture as pixels, and their comparison with what the next repaint gives.
PIXELS = """(() => { const c = d3.pic.cv, x = c.getContext('2d'); return Array.from(x.getImageData(0, 0, c.width, c.height).data); })()"""


async def settle(cdp, n=4):
    await asyncio.sleep(0.05)
    await cdp.frames(n)


async def window(cdp, base, out):
    print("the zoom spectrum window, made-up results")
    await zr.open_page(cdp, base, "/static/zoomspectrum.html", "typeof takeTraces === 'function' && typeof d3 === 'object'")
    await cdp.js(SYNTH)
    await cdp.js("showState(__state); true")
    # the average Until Clear first: the frame's average is the solid trace (the window opens with the average Off,
    # whose solid trace is the newest row, checked after the rows below; plan Section 99.15)
    await cdp.js("document.getElementById('zs-records').value = 'clear'; true")
    await cdp.js("takeTraces(__traces(12, 512)); true")
    await settle(cdp)
    lit = await cdp.js("""(() => { const P = plot, d = P.ctx.getImageData(P.m.l * P.dpr, P.m.t * P.dpr, P.pw * P.dpr, P.ph * P.dpr).data;
      let n = 0; for (let i = 0; i < d.length; i += 4) if (d[i] < 200 || d[i + 1] < 200) n++; return n; })()""")
    check("the zoom's plot drew its traces, the average Until Clear (pixels darker than the background)", lit > 500,
          f"{lit} pixels")
    prog = await cdp.js("document.getElementById('zs-progress').value")
    check("the progress bar a quarter filled", abs(prog - 0.25) < 1e-9, f"value {prog}")
    # rows one at a time: the 3D view by design B
    for _ in range(40):
        await cdp.js("takeRows(__rows(1)); true")
        await cdp.frames(1)
    await settle(cdp)
    n = await cdp.js("rows.length")
    check("40 rows kept", n == 40, f"rows {n}")
    # the average Off, as the window opens, without the record in progress: the newest row alone as the solid trace
    await cdp.js("document.getElementById('zs-records').value = 'off'; document.getElementById('zs-live').checked = false; "
                 "requestDraw.now('zs'); true")
    await settle(cdp)
    lit = await cdp.js("""(() => { const P = plot, d = P.ctx.getImageData(P.m.l * P.dpr, P.m.t * P.dpr, P.pw * P.dpr, P.ph * P.dpr).data;
      let n = 0; for (let i = 0; i < d.length; i += 4) if (d[i] < 200 || d[i + 1] < 200) n++; return n; })()""")
    check("the average Off without the record in progress: the last record drawn alone (pixels darker than the "
          "background)", lit > 500, f"{lit} pixels")
    await cdp.js("document.getElementById('zs-live').checked = true; requestDraw.now('zs'); true")
    shifted = await cdp.js(PIXELS)
    await cdp.js("d3RepaintDue = true; requestDraw.now('d3'); true")
    await settle(cdp)
    full = await cdp.js(PIXELS)
    # pixels with any colour value off by more than 8 of 255: the anti-aliased edges of a slice drawn behind what is
    # there (destination-over) round differently from one drawn over it, most where many steep slices cross (the
    # carrier's spike); a slice drawn in the wrong place would differ along its whole length, some 1500 pixels here,
    # so at most 0.2 % of the picture's pixels may differ
    px = {i // 4 for i in range(min(len(shifted), len(full))) if abs(shifted[i] - full[i]) > 8}
    total = len(full) // 4
    check("the 3D view: slices added by design B give the picture a full repaint gives, but for the edges' rounding "
          "(pixels off by more than 8 of 255, at most 0.2 %)", len(shifted) == len(full) and len(px) <= 0.002 * total,
          f"{len(px)} of {total} pixels")
    # the cursor readout (plan Section 140.2): six slots of fixed width, so that its box and the scale controls
    # after it in the plot's heading hold still between no reading and a reading
    where = ("(() => { const r = document.getElementById('zs-readout').getBoundingClientRect(); "
             "const s = document.querySelector('#zs-panel .scales').getBoundingClientRect(); "
             "return `${r.width.toFixed(1)} px wide, the scales at ${s.left.toFixed(1)} px`; })()")
    before = await cdp.js(where)
    await cdp.js("hoverX = plot.m.l + 0.6 * plot.pw; requestDraw.now('zs'); true")
    await settle(cdp)
    after = await cdp.js(where)
    said = await cdp.js("document.getElementById('zs-readout').title")
    check("the cursor readout reads a frequency and a level (its title)", "Hz" in said and "dB" in said, said)
    check("  its box and the scale controls after it hold still", before == after, f"{before}, then {after}")
    await cdp.shot(out / "zoomspectrum_line.png")
    await cdp.js("document.getElementById('zs-level').value = 'dbc'; document.getElementById('zs-level').dispatchEvent(new Event('change')); true")
    await settle(cdp)
    await cdp.shot(out / "zoomspectrum_dbc.png", "#zs-panel")
    await cdp.js("document.getElementById('zs-level').value = 'line'; document.getElementById('zs-level').dispatchEvent(new Event('change'));"
                 "document.getElementById('zs-faxis').value = 'absolute'; document.getElementById('zs-faxis').dispatchEvent(new Event('change')); true")
    await settle(cdp)
    await cdp.shot(out / "zoomspectrum_absolute.png", "#zs-panel")
    labels = await cdp.js("xAxis(frame).ticks.map(t => t.label).join(' ')")
    check("the absolute axis's labels lie around 1000 Hz", "1000" in labels, labels)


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
        await cdp.call("Emulation.setDeviceMetricsOverride", width=args.width, height=args.height,
                       deviceScaleFactor=1, mobile=False)
        await window(cdp, base, out)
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
    ap.add_argument("--port", type=int, default=8795, help="the port of the pages' server")
    ap.add_argument("--cdp-port", type=int, default=9251)
    ap.add_argument("--width", type=int, default=1300)
    ap.add_argument("--height", type=int, default=980)
    args = ap.parse_args()
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="scm-zoomspectrum-"))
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
