"""The main page's spectrogram drawn by WebGL2 (sgramgl.js) against its 2D drawing, measured as Section 156.6 measured
the 2D drawing alone (scripts_archive/waterfall_webgl/sgram_draw_bench.py, whose method this repeats), for plan Section
156.9: a headless Edge with the graphics processor allowed, the main page served without an engine or a gateway, fed
made-up messages in the gateway's format through its own handling (sgAddRows, forwardWaterfall, requestDraw) at the
spectrogram's defaults (2048 points at 48 kHz, 93.75 rows a second in 30 messages, 10 s of history), the display
setting gl set to "2d" or "webgl" (display.js).

For each window (1400 by 900 CSS pixels at pixel ratios of 1 and 2, 2560 by 1350 at 1) and each drawing:
1. the stream: the processor time of Edge's processes by kind (renderers, the GPU process, the others; psutil) over
   --seconds, --rounds times, after 3 s, with the draws counted; and the page idle;
2. the parts on a fresh page: a row (200 messages of 3 rows through sgAddRows; with WebGL the reduction and the
   texture's upload), the draw after a change of the colour map (2D: every kept row coloured again; WebGL: the colour
   map's 256 colours), and a draw (the script's own time; the pixels are the GPU process's).

    python sgram_gl_bench.py [--seconds 10] [--rounds 3] [--json FILE]

Run from anywhere; it imports the render check's helpers from frontend/checks of this repository.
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
import zoom_render_check as zr  # noqa: E402

CASES = [("1400x900@1", 1400, 900, 1), ("1400x900@2", 1400, 900, 2), ("2560x1350@1", 2560, 1350, 1)]
READY = "typeof sgramPlot === 'object' && typeof sgAddRows === 'function' && typeof KIND_SPECTROGRAM !== 'undefined'"
FRAMES = "new Promise(r => { let k = 3; const f = () => (--k ? requestAnimationFrame(f) : r()); requestAnimationFrame(f); })"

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
  window.__hand = buf => { sgAddRows(buf); forwardWaterfall(buf); requestDraw("spectrogram"); };
  window.__fill = () => { for (let k = 0; k < 330; k++) __hand(__pool[k % 64]); };
  window.__draws = 0;
  const draw0 = drawSpectrogram;
  drawSpectrogram = () => { window.__draws++; return draw0(); };
  return true;
})()"""

STREAM_ON = """(() => {
  let acc = 0, next = 0;
  window.__feed = setInterval(() => {
    acc += 3.125;
    const n = Math.floor(acc);
    acc -= n;
    let k = next; while (new DataView(__pool[k]).getUint32(32, true) !== n) k = (k + 1) % 64;
    next = (k + 1) % 64;
    __hand(__pool[k]);
  }, 1000 / 30);
  return true;
})()"""

PARTS = """(async () => {
  const med = a => { const s = a.slice().sort((x, y) => x - y); return s[s.length >> 1]; };
  const frame = () => new Promise(r => requestAnimationFrame(() => r()));
  const out = {};
  const msgs = []; for (let k = 0; k < 200; k++) msgs.push(__mk(3, __level));
  await frame();
  let t0 = performance.now();
  for (const m of msgs) sgAddRows(m);
  out.row_us = 1000 * (performance.now() - t0) / 600;
  const cm = [];
  for (const name of ["magma", "viridis", "inferno", "viridis", "plasma", "viridis", "magma"]) {
    await frame();
    $("sg-cmap").value = name;
    t0 = performance.now(); drawSpectrogram(); cm.push(performance.now() - t0);
  }
  out.cmap_ms = med(cm);
  const dr = [];
  for (let k = 0; k < 30; k++) { await frame(); t0 = performance.now(); drawSpectrogram(); dr.push(performance.now() - t0); }
  out.draw_ms = med(dr);
  out.gl = !!sgramPlot.glArea;
  return out;
})()"""


def edge_cpu(root):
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


async def fresh(cdp, base, choice):
    await zr.open_page(cdp, base, "/", READY)
    await cdp.js(f"ScmDisplay.set({{gl: '{choice}'}}), true")
    await cdp.js(SETUP)
    await cdp.js("__fill(), true")
    await cdp.js(FRAMES)
    return await cdp.js("!!sgramPlot.glArea")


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


async def one_case(cdp, base, root, case, choice, seconds, rounds):
    name, w, h, dpr = case
    await cdp.call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=dpr, mobile=False)
    gl = await fresh(cdp, base, choice)
    idle, idle_runs = await cpu_window(cdp, root, seconds, rounds)
    await cdp.js(STREAM_ON)
    feed, feed_runs = await cpu_window(cdp, root, seconds, rounds)
    await cdp.js("clearInterval(window.__feed), true")
    await fresh(cdp, base, choice)
    parts = await cdp.js(PARTS)
    print(f"{choice:5s} {name:12s} webgl {gl}: stream renderers {feed['renderer']:5.1f} %  GPU process "
          f"{feed['gpu']:5.1f} %  all {feed['all']:5.1f} % (rounds {', '.join(f'{x['renderer'] + x['gpu'] + x['other']:.1f}' for x in feed_runs)}; "
          f"idle {idle['all']:.1f} %)  draws {feed['draws']:.1f}/s;  a row {parts['row_us']:.1f} us, draw after "
          f"a colour map change {parts['cmap_ms']:.2f} ms, a draw {parts['draw_ms']:.2f} ms", flush=True)
    return {"case": name, "choice": choice, "webgl": gl, "idle": idle, "idle_rounds": idle_runs, "stream": feed,
            "stream_rounds": feed_runs, "parts": parts}


async def run(seconds, rounds):
    port, cdp_port = zr.free_port(8857), zr.free_port(9317)
    runner = web.AppRunner(zr.pages_app())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    base = f"http://127.0.0.1:{port}"
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    edge = subprocess.Popen([str(zr.programs.browser()), *zr.programs.BROWSER_FLAGS, "--headless=new",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}",
                             "--window-size=2560,1350", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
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
            root = psutil.Process(edge.pid)
            out = [await one_case(cdp, base, root, c, choice, seconds, rounds)
                   for c in CASES for choice in ("2d", "webgl")]
            if cdp.exceptions:
                print("exceptions in the page:", cdp.exceptions[:3])
            task.cancel()
            await ws.close()
            return out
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
    ap.add_argument("--json", default=str(HERE.parents[1] / "research_records" / "webgl2d_prototype" / "local" /
                                          "sgram_gl_bench.json"))
    args = ap.parse_args()
    out = asyncio.run(run(args.seconds, args.rounds))
    Path(args.json).parent.mkdir(parents=True, exist_ok=True)
    Path(args.json).write_text(json.dumps(out, indent=1))
    print("wrote", args.json)


if __name__ == "__main__":
    main()
