"""The main page's spectrogram measured with its own code (frontend/web/app.js) in a headless Edge, for plan Section
156.6: drawing and compositing on the processor (--disable-gpu) and with the graphics processor allowed. No engine or
gateway: the main page is served statically as the render checks serve it (frontend/checks/zoom_render_check.py,
pages_app) and made-up spectrogram messages, in the gateway's format as sgAddRows reads it (a header of 56 bytes:
bins at 8, dx at 24, rows at 32, channel at 36, the row interval at 40; a flag byte a row, padding to 4, the levels as
32-bit floats), are handed to sgAddRows as the page's WebSocket handler hands them (app.js, the KIND_SPECTROGRAM
branch: sgAddRows, forwardWaterfall, requestDraw("spectrogram")). The spectrogram's defaults: 2048 points at 48 kHz,
1025 bins, a row every 512 samples (10.67 ms, 93.75 rows a second), 10 s of history.

For each window (1400 by 900 CSS pixels at a pixel ratio of 1 and of 2, 2560 by 1350 at 1):

1. The stream. A fresh page, its history filled (938 rows), then a timer hands it 30 messages a second of 3 or 4 rows
   (93.75 rows a second) as the gateway does at the defaults; 3 s to settle, then the processor time of Edge's
   processes by kind (renderers, the GPU process, the others; psutil, as scripts_archive/lowpower_text/
   layer_tiling_cost.py) over --seconds, --rounds times, with the spectrogram's draws counted; and the same page with
   no messages, the idle baseline.
2. The parts, on a second fresh page with its history filled: the rows (200 messages of 3 rows through sgAddRows, the
   time a row), the repaint of every kept row (sgPrepare after its key is cleared, as a change of the colour scale
   does), a whole draw (drawSpectrogram) and the copy alone (drawSpectrogram's own lines for the picture's copy, run on
   the plot's context), each draw and copy followed by getImageData of one pixel so that the processor's drawing is
   done inside the time (Table 357's method); a copy of the plot area's size without scaling, for comparison. With the
   graphics processor the read-back would time the read-back and can move the canvas to the processor, so there the
   draw and the copy are timed without it (the script's own time only).
3. Rows into pixel rows. The history filled with a floor at -150 dBFS, then one row at 0 dBFS (the top of the colour
   scale), then one floor row at a time, 3 x 938 / h times for a plot area h device pixels high; after each, a draw and
   one pixel column of the plot area read back: the share of draws in which the event's colour shows.
4. WebGL2's MAX_TEXTURE_SIZE, with failIfMajorPerformanceCaveat and without.

    python sgram_draw_bench.py [--seconds 10] [--rounds 3] [--json FILE]

Run from anywhere; it imports the render check from frontend/checks of this repository. The results go to --json
(default: ../../research_records/waterfall_webgl/local/sgram_draw_bench.json, ignored).
"""
import argparse
import asyncio
import json
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import psutil
from aiohttp import ClientSession, web

HERE = Path(__file__).resolve().parent
CHECKS = HERE.parents[3] / "frontend" / "checks"
sys.path.insert(0, str(CHECKS))
import zoom_render_check as zr  # noqa: E402  (its static server, DevTools client, Edge's path and flags)

CASES = [("1400x900@1", 1400, 900, 1), ("1400x900@2", 1400, 900, 2), ("2560x1350@1", 2560, 1350, 1)]
READY = "typeof sgramPlot === 'object' && typeof sgAddRows === 'function' && typeof KIND_SPECTROGRAM !== 'undefined'"

# Made-up messages in the gateway's format (sgAddRows reads bins at 8, dx at 24, rows at 32, channel at 36, the row
# interval at 40, the flags from 56, the levels after them padded to 4 bytes). The levels: a floor near -120 dBFS
# that moves with the row, and a few tones.
SETUP = """(() => {
  const BINS = 1025, DX = 48000 / 2048, RI = 512 / 48000;
  window.__mk = (nrows, level) => {
    const pad = (4 - nrows % 4) % 4, buf = new ArrayBuffer(56 + nrows + pad + 4 * nrows * BINS), dv = new DataView(buf);
    dv.setUint32(0, KIND_SPECTROGRAM, true); dv.setUint32(4, 1, true); dv.setUint32(8, BINS, true);
    dv.setFloat64(24, DX, true); dv.setUint32(32, nrows, true); dv.setUint32(36, 0, true); dv.setFloat64(40, RI, true);
    const data = new Float32Array(buf, 56 + nrows + pad, nrows * BINS);
    for (let j = 0; j < nrows; j++) for (let i = 0; i < BINS; i++) data[j * BINS + i] = level(j, i);
    return buf;
  };
  let t = 0;
  window.__level = (j, i) => {
    const r = t + j;
    let v = -120 + 6 * Math.sin(i / 37 + r / 9) + 4 * Math.sin(i * 0.61 + r * 1.7);
    if (i === 85 || i === 86) v = -20;
    if (Math.abs(i - 300 - 40 * Math.sin(r / 50)) < 1.5) v = -45;
    if (i === 700) v = -60 + 20 * Math.sin(r / 13);
    return v;
  };
  window.__pool = [];
  for (let k = 0; k < 64; k++) { window.__pool.push(__mk(k % 2 ? 4 : 3, __level)); t += 4; }
  // the WebSocket handler's spectrogram branch, as app.js runs it
  window.__hand = buf => { sgAddRows(buf); forwardWaterfall(buf); requestDraw("spectrogram"); };
  window.__fill = () => { for (let k = 0; k < 330; k++) __hand(__pool[k % 64]); };
  window.__draws = 0;
  const draw0 = drawSpectrogram;
  drawSpectrogram = () => { window.__draws++; return draw0(); };
  return {visible: sgramPlot.visible, bins: BINS};
})()"""

STREAM_ON = """(() => {
  let acc = 0, next = 0;
  window.__feed = setInterval(() => {
    acc += 3.125;
    const n = Math.floor(acc);
    acc -= n;
    // a pooled message of n rows (the pool alternates 3 and 4)
    let k = next; while (new DataView(__pool[k]).getUint32(32, true) !== n) k = (k + 1) % 64;
    next = (k + 1) % 64;
    __hand(__pool[k]);
  }, 1000 / 30);
  return true;
})()"""

GEOMETRY = """(() => { const P = sgramPlot;
  return {pw: P.pw, ph: P.ph, ml: P.m.l, mt: P.m.t, dpr: P.dpr, F: sg.F, cap: sg.cap, count: sg.count,
          canvas: [P.canvas.width, P.canvas.height], tiles: !!P.tiles}; })()"""

# The parts. COPY is drawSpectrogram's own copy of the picture (app.js, drawSpectrogram: the clip, image smoothing
# off, the transform for the waterfall orientation and the two blits), run on the plot's context.
PARTS = """(async () => {
  const P = sgramPlot, c = P.ctx, flushOn = %(flush)s;
  const flush = () => { if (flushOn) c.getImageData(0, 0, 1, 1); };
  const med = a => { const s = a.slice().sort((x, y) => x - y); return s[s.length >> 1]; };
  const frame = () => new Promise(r => requestAnimationFrame(() => r()));
  const out = {};
  // rows: 200 messages of 3 rows, prebuilt
  const msgs = []; for (let k = 0; k < 200; k++) msgs.push(__mk(3, __level));
  await frame();
  let t0 = performance.now();
  for (const m of msgs) sgAddRows(m);
  out.row_us = 1000 * (performance.now() - t0) / 600;
  // the repaint of every kept row, as a change of the colour scale makes it
  const rep = [];
  for (let k = 0; k < 7; k++) { await frame(); sg.key = ""; t0 = performance.now(); sgPrepare(); rep.push(performance.now() - t0); }
  out.repaint_ms = med(rep); out.repaint_all = rep;
  // a whole draw
  const dr = [];
  for (let k = 0; k < 30; k++) { await frame(); t0 = performance.now(); drawSpectrogram(); flush(); dr.push(performance.now() - t0); }
  out.draw_ms = med(dr);
  // the copy alone, drawSpectrogram's lines
  const copy = () => {
    c.save();
    c.beginPath(); c.rect(P.m.l, P.m.t, P.pw, P.ph); c.clip();
    c.imageSmoothingEnabled = false;
    c.transform(P.pw / sg.F, 0, 0, -P.ph / sg.cap, P.m.l, P.m.t + P.ph);
    const blit = (s0, n, y0) => { if (n > 0) c.drawImage(sg.img, 0, s0, sg.F, n, 0, y0, sg.F, n); };
    if (sg.count < sg.cap) blit(0, sg.count, sg.cap - sg.count);
    else { blit(sg.head, sg.cap - sg.head, 0); blit(0, sg.head, sg.cap - sg.head); }
    c.restore();
  };
  const cp = [];
  for (let k = 0; k < 30; k++) { await frame(); t0 = performance.now(); copy(); flush(); cp.push(performance.now() - t0); }
  out.copy_ms = med(cp);
  // a copy of the plot area's size without scaling, from a canvas of that size
  const same = document.createElement("canvas");
  same.width = Math.round(P.pw * P.dpr); same.height = Math.round(P.ph * P.dpr);
  same.getContext("2d").drawImage(sg.img, 0, 0, sg.F, Math.min(sg.cap, same.height), 0, 0, same.width, Math.min(sg.cap, same.height));
  const sm = [];
  for (let k = 0; k < 30; k++) {
    await frame(); t0 = performance.now();
    c.save(); c.setTransform(1, 0, 0, 1, 0, 0); c.drawImage(same, Math.round(P.m.l * P.dpr), Math.round(P.m.t * P.dpr)); c.restore();
    flush(); sm.push(performance.now() - t0);
  }
  out.same_ms = med(sm);
  out.flush = flushOn;
  drawSpectrogram();
  return out;
})()"""

# Rows into pixel rows: one event row among floor rows, then one floor row at a time; after each, a draw and the
# plot area's middle pixel column read back. The event's colour is the colour map's top (the LUT's last entry).
SKIP = """(async () => {
  const P = sgramPlot, c = P.ctx, BINS = 1025;
  const floor = __mk(1, () => -150), event = __mk(1, () => 0);
  for (let k = 0; k < sg.cap + 10; k++) sgAddRows(floor);
  drawSpectrogram();
  const top = [sg.lut[4 * 255], sg.lut[4 * 255 + 1], sg.lut[4 * 255 + 2]];
  const x = Math.round((P.m.l + P.pw / 2) * P.dpr), y0 = Math.ceil(P.m.t * P.dpr), h = Math.floor(P.ph * P.dpr);
  sgAddRows(event);
  const steps = Math.ceil(3 * sg.cap / h) + 3, seen = [];
  for (let k = 0; k < steps; k++) {
    drawSpectrogram();
    const d = c.getImageData(x, y0, 1, h).data;
    let hit = 0;
    for (let i = 0; i < h; i++)
      if (Math.abs(d[4 * i] - top[0]) <= 8 && Math.abs(d[4 * i + 1] - top[1]) <= 8 && Math.abs(d[4 * i + 2] - top[2]) <= 8) hit++;
    seen.push(hit);
    sgAddRows(floor);
  }
  const shown = seen.filter(v => v > 0).length;
  return {h, cap: sg.cap, steps, shown, share: shown / steps, expected: Math.min(1, h / sg.cap), seen};
})()"""

GL = """(() => { const r = {};
  for (const caveat of [true, false]) {
    const gl = document.createElement("canvas").getContext("webgl2", {failIfMajorPerformanceCaveat: caveat});
    r[caveat ? "with_caveat" : "without_caveat"] = gl ? {max_texture_size: gl.getParameter(gl.MAX_TEXTURE_SIZE),
      renderer: (() => { const e = gl.getExtension("WEBGL_debug_renderer_info");
                         return e ? gl.getParameter(e.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER); })()} : null;
  }
  return r; })()"""


def edge_cpu(root):
    """Processor seconds of Edge's processes by kind: renderer, gpu-process, other (as layer_tiling_cost.py)."""
    out = {"renderer": 0.0, "gpu": 0.0, "other": 0.0}
    for p in [root] + root.children(recursive=True):
        try:
            t = p.cpu_times()
            cmd = " ".join(p.cmdline())
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
        kind = "renderer" if "--type=renderer" in cmd else "gpu" if "--type=gpu-process" in cmd else "other"
        out[kind] += t.user + t.system
    return out


async def fresh(cdp, base):
    await zr.open_page(cdp, base, "/", READY)
    info = await cdp.js(SETUP)
    await cdp.js("__fill(), true")
    await cdp.frames(5)
    return info


async def cpu_window(cdp, root, seconds, rounds):
    runs = []
    for _ in range(rounds):
        await asyncio.sleep(3)
        d0 = await cdp.js("window.__draws")
        c0, t0 = edge_cpu(root), time.monotonic()
        await asyncio.sleep(seconds)
        c1, t1 = edge_cpu(root), time.monotonic()
        d1 = await cdp.js("window.__draws")
        dt = t1 - t0
        runs.append({k: 100 * (c1[k] - c0[k]) / dt for k in c0} | {"draws": (d1 - d0) / dt})
    r = {k: statistics.median(x[k] for x in runs) for k in runs[0]}
    r["all"] = r["renderer"] + r["gpu"] + r["other"]
    return r, runs


async def one_case(cdp, base, root, case, seconds, rounds, gpu, tag):
    name, w, h, dpr = case
    await cdp.call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=dpr, mobile=False)
    info = await fresh(cdp, base)
    geo = await cdp.js(GEOMETRY)
    idle, idle_runs = await cpu_window(cdp, root, seconds, rounds)
    await cdp.js(STREAM_ON)
    feed, feed_runs = await cpu_window(cdp, root, seconds, rounds)
    await cdp.js("clearInterval(window.__feed), true")
    print(f"{tag:9s} {name:12s} plot area {geo['pw']:.0f}x{geo['ph']:.0f} CSS px at {geo['dpr']}, picture "
          f"{geo['F']}x{geo['cap']} ({geo['count']} rows), visible {info['visible']}, tiles {geo['tiles']}", flush=True)
    for label, r in (("idle", idle), ("stream", feed)):
        print(f"    {label:6s}: renderers {r['renderer']:5.1f} %  GPU process {r['gpu']:5.1f} %  other "
              f"{r['other']:5.1f} %  all {r['all']:5.1f} %  draws {r['draws']:5.1f}/s", flush=True)
    await fresh(cdp, base)
    parts = await cdp.js(PARTS % {"flush": "false" if gpu else "true"})
    mpx = geo["pw"] * geo["ph"] * geo["dpr"] ** 2 / 1e6
    print(f"    parts : a row {parts['row_us']:.1f} us, repaint of {geo['cap']} rows {parts['repaint_ms']:.1f} ms, "
          f"draw {parts['draw_ms']:.2f} ms, copy {parts['copy_ms']:.2f} ms, unscaled copy {parts['same_ms']:.2f} ms "
          f"({mpx:.3f} Mpx; copy {parts['copy_ms'] / mpx:.2f} ms/Mpx, unscaled {parts['same_ms'] / mpx:.2f} ms/Mpx; "
          f"read-back {'on' if parts['flush'] else 'off'})", flush=True)
    skip = await cdp.js(SKIP)
    print(f"    rows into pixel rows: h {skip['h']}, kept {skip['cap']}: the event shown in {skip['shown']} of "
          f"{skip['steps']} draws ({skip['share']:.2f}; h/cap {skip['expected']:.2f})", flush=True)
    return {"case": name, "geometry": geo, "idle": idle, "idle_rounds": idle_runs, "stream": feed,
            "stream_rounds": feed_runs, "parts": parts, "megapixels": mpx, "skip": skip}


async def one_run(gpu, seconds, rounds):
    port, cdp_port = zr.free_port(8823), zr.free_port(9283)
    runner = web.AppRunner(zr.pages_app())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    base = f"http://127.0.0.1:{port}"
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    flags = [] if gpu else ["--disable-gpu"]
    edge = subprocess.Popen([str(zr.programs.browser()), *zr.programs.BROWSER_FLAGS, "--headless=new", *flags,
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}",
                             "--window-size=2560,1350", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    tag = "gpu" if gpu else "processor"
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
            try:  # SystemInfo answers on the browser's own target only
                ver = await (await session.get(f"http://127.0.0.1:{cdp_port}/json/version")).json()
                bws = await session.ws_connect(ver["webSocketDebuggerUrl"], max_msg_size=16 * 1024 * 1024)
                bcdp = zr.Cdp(bws)
                btask = asyncio.create_task(bcdp.pump())
                info = await bcdp.call("SystemInfo.getInfo")
                btask.cancel()
                await bws.close()
                fs = info.get("gpu", {}).get("featureStatus", {})
                status = {k: fs.get(k) for k in ("gpu_compositing", "2d_canvas", "rasterization", "webgl2") if k in fs}
            except Exception as e:  # noqa: BLE001  (reported, not needed for the measurement)
                status = {"error": str(e)}
            await zr.open_page(cdp, base, "/", READY)
            gl = await cdp.js(GL)
            print(f"{tag}: Edge's feature status {status}; WebGL2 {gl}", flush=True)
            out = [await one_case(cdp, base, psutil.Process(edge.pid), c, seconds, rounds, gpu, tag) for c in CASES]
            if cdp.exceptions:
                print("exceptions in the page:", cdp.exceptions[:3])
            task.cancel()
            await ws.close()
            return {"status": status, "webgl2": gl, "cases": out, "exceptions": cdp.exceptions[:5]}
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        time.sleep(0.5)
        shutil.rmtree(profile, ignore_errors=True)
        await runner.cleanup()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=10)
    ap.add_argument("--rounds", type=int, default=3)
    ap.add_argument("--json", default=str(HERE.parents[1] / "research_records" / "waterfall_webgl" / "local" /
                                          "sgram_draw_bench.json"))
    args = ap.parse_args()
    out = {}
    for gpu in (False, True):
        out["gpu" if gpu else "processor"] = asyncio.run(one_run(gpu, args.seconds, args.rounds))
    Path(args.json).parent.mkdir(parents=True, exist_ok=True)
    Path(args.json).write_text(json.dumps(out, indent=1))
    print("wrote", args.json)


if __name__ == "__main__":
    main()
