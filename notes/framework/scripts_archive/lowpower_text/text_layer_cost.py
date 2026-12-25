"""What a text layer at full resolution would cost with low-power drawing (framework_plan.md, Section 151): a synthetic
streaming plot in a headless Edge drawing and compositing on the processor (--disable-gpu, the software path, the worst
case; on a graphics processor the compositing is the graphics processor's), at a device pixel ratio of 2, measured by
the processor time of all of Edge's processes (psutil) over a window, so that the compositor's work counts as well as
the page's main thread. The plot is a canvas of 1300 by 800 CSS pixels redrawn 30 times a second: the backdrop and the
plot area filled, 10 by 8 grid lines, a trace of 1300 points that moves, and the axes' 18 tick labels and 2 units,
as plot.js draws a plot that does not keep its axes. The cases:

  full         the canvas at 2 pixels per CSS pixel, the text in it (no low-power drawing)
  low          the canvas at 1 pixel per CSS pixel, the text in it (low-power drawing as it is)
  layer        the canvas at 1, without the text, and a second canvas over it at 2 holding the text, drawn once
  layer-read   as layer, with a readout of 12 characters in the plot area redrawn on the text layer every frame
               (its old box cleared, the new text drawn)
  strips       the canvas at 1, the text in two canvases at 2 over the left and lower margins only, drawn once
  strips-read  as strips, with the readout on the low-resolution canvas (inside the plot area)

Each case: a 3 s warm-up, then --seconds of measurement; the frames drawn are counted. Prints a table: processor time in
percent of one core for the renderers, the GPU process (where Edge composites with --disable-gpu) and all of Edge, and
the page's frames a second. Edge is started with a profile of its own in a temporary folder, deleted after.

    python text_layer_cost.py [--seconds 10] [--rounds 2]
"""
import argparse
import asyncio
import json
import shutil
import socket
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import psutil
from aiohttp import ClientSession, web

CHECKS = Path(__file__).resolve().parents[4] / "frontend" / "checks"
sys.path.insert(0, str(CHECKS))
import zoom_render_check as zr  # noqa: E402  (its DevTools client, Edge's path and flags)

PAGE = """<!DOCTYPE html><html><head><meta charset="utf-8"><style>
body { margin: 0; background: #f3f3f3; font: 12px "Segoe UI", sans-serif; }
#box { position: relative; width: 1300px; height: 800px; margin: 20px; }
canvas { position: absolute; left: 0; top: 0; }
#text { pointer-events: none; }
#sl { left: 0; top: 0; width: 60px; height: 800px; pointer-events: none; }
#sb { left: 0; top: 760px; width: 1300px; height: 40px; pointer-events: none; }
</style></head><body><div id="box"><canvas id="plot" style="width:1300px;height:800px"></canvas>
<canvas id="text" style="width:1300px;height:800px"></canvas><canvas id="sl"></canvas><canvas id="sb"></canvas></div>
<script>
const W = 1300, H = 800, M = {l: 60, r: 14, t: 18, b: 40}, PW = W - M.l - M.r, PH = H - M.t - M.b;
const FONT = '12px "Segoe UI", sans-serif';
const cv = document.getElementById("plot"), tv = document.getElementById("text");
const sl = document.getElementById("sl"), sb = document.getElementById("sb");
let mode = "none", frames = 0, t0 = 0, last = 0, readBox = null;
function size(c, w, h, r) { c.width = Math.round(w * r); c.height = Math.round(h * r); const x = c.getContext("2d");
  x.setTransform(r, 0, 0, r, 0, 0); return x; }
function labels() {  // the axes' tick labels and units: [text, x, y, align, baseline]
  const out = [];
  for (let i = 0; i <= 9; i++)
    out.push([String(20 * Math.pow(10, i / 3)).slice(0, 5), M.l + PW * i / 9, M.t + PH + 6, "center", "top"]);
  for (let i = 0; i <= 7; i++) out.push([String(-20 * i), M.l - 6, M.t + PH * i / 7, "right", "middle"]);
  out.push(["dBFS", M.l, M.t - 5, "left", "bottom"], ["Hz", M.l + PW, M.t + PH + 22, "right", "top"]);
  return out;
}
function text(x, list, dx = 0, dy = 0) {
  x.font = FONT; x.fillStyle = "#555";
  for (const [s, a, b, al, bl] of list) { x.textAlign = al; x.textBaseline = bl; x.fillText(s, a - dx, b - dy); }
}
function setup(m) {
  mode = m; frames = 0; t0 = performance.now(); readBox = null;
  const full = m === "full", r = full ? 2 : 1;
  window.cx = size(cv, W, H, r);
  tv.style.display = m.startsWith("layer") ? "" : "none";
  sl.style.display = sb.style.display = m.startsWith("strips") ? "" : "none";
  if (m.startsWith("layer")) { window.tx = size(tv, W, H, 2); text(tx, labels()); }
  if (m.startsWith("strips")) {
    sl.style.width = M.l + "px"; sl.style.height = H + "px";
    sb.style.width = W + "px"; sb.style.height = M.b + "px";
    const L = labels(), lx = size(sl, M.l, H, 2), bx = size(sb, W, M.b, 2);
    text(lx, L.filter(o => o[3] === "right" || o[3] === "left"));
    text(bx, L.filter(o => o[3] !== "right" && o[3] !== "left" || o[0] === "Hz"), 0, H - M.b);
  }
}
function draw(t) {
  const x = cx;
  x.fillStyle = "#f3f3f3"; x.fillRect(0, 0, W, H);
  x.fillStyle = "#ffffff"; x.fillRect(M.l, M.t, PW, PH);
  x.strokeStyle = "#ddd"; x.lineWidth = 1; x.beginPath();
  for (let i = 0; i <= 9; i++) {
    const a = Math.round(M.l + PW * i / 9) + 0.5; x.moveTo(a, M.t); x.lineTo(a, M.t + PH);
  }
  for (let i = 0; i <= 7; i++) {
    const b = Math.round(M.t + PH * i / 7) + 0.5; x.moveTo(M.l, b); x.lineTo(M.l + PW, b);
  }
  x.stroke();
  x.strokeStyle = "#0078d4"; x.lineWidth = 1.5; x.beginPath();
  for (let i = 0; i < 1300; i++) {
    const y = M.t + PH * (0.5 + 0.3 * Math.sin(i / 40 + t / 300) + 0.05 * Math.sin(i * 1.7 + t / 50));
    const a = M.l + PW * i / 1299; if (i) x.lineTo(a, y); else x.moveTo(a, y);
  }
  x.stroke();
  x.strokeStyle = "#888"; x.strokeRect(M.l + 0.5, M.t + 0.5, PW - 1, PH - 1);
  if (mode === "full" || mode === "low") text(x, labels());
  const read = "f 1234.5 Hz " + (frames % 10);
  if (mode === "layer-read") {
    tx.font = FONT;
    if (readBox) tx.clearRect(readBox[0] - 1, readBox[1] - 1, readBox[2] + 2, readBox[3] + 2);
    const w = tx.measureText(read).width;
    readBox = [M.l + 8, M.t + 6, w, 16];
    tx.fillStyle = "#333"; tx.textAlign = "left"; tx.textBaseline = "top"; tx.fillText(read, M.l + 8, M.t + 6);
  } else if (mode === "strips-read" || mode === "low" || mode === "full") {
    x.font = FONT; x.fillStyle = "#333"; x.textAlign = "left"; x.textBaseline = "top";
    x.fillText(read, M.l + 8, M.t + 6);
  }
  frames++;
}
function loop(t) { if (t - last >= 1000 / 30 - 2) { last = t; draw(t); } requestAnimationFrame(loop); }
requestAnimationFrame(loop);
setup("full");
</script></body></html>"""

CASES = ["full", "low", "layer", "layer-read", "strips", "strips-read"]


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def edge_cpu(root):
    """Processor seconds of Edge's processes by kind: renderer, gpu-process, other."""
    out = {"renderer": 0.0, "gpu": 0.0, "other": 0.0}
    procs = [root] + root.children(recursive=True)
    for p in procs:
        try:
            t = p.cpu_times()
            cmd = " ".join(p.cmdline())
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
        kind = "renderer" if "--type=renderer" in cmd else "gpu" if "--type=gpu-process" in cmd else "other"
        out[kind] += t.user + t.system
    return out


async def measure(cdp, root, seconds, rounds):
    rows = {}
    for case in CASES:
        runs = []
        for _ in range(rounds):
            await cdp.js(f"setup({json.dumps(case)}), true")
            await asyncio.sleep(3)
            f0 = await cdp.js("frames")
            c0, w0 = edge_cpu(root), time.monotonic()
            await asyncio.sleep(seconds)
            c1, w1 = edge_cpu(root), time.monotonic()
            f1 = await cdp.js("frames")
            dt = w1 - w0
            runs.append({k: 100 * (c1[k] - c0[k]) / dt for k in c0} | {"fps": (f1 - f0) / dt})
        rows[case] = {k: statistics.median(r[k] for r in runs) for k in runs[0]}
        r = rows[case]
        print(f"{case:12s} renderers {r['renderer']:6.1f} %  GPU process {r['gpu']:6.1f} %  other {r['other']:5.1f} %  "
              f"all {r['renderer'] + r['gpu'] + r['other']:6.1f} %  frames {r['fps']:5.1f} /s")
    return rows


async def run(args):
    port, cdp_port = free_port(), free_port()
    app = web.Application()
    app.router.add_get("/", lambda req: web.Response(text=PAGE, content_type="text/html"))
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    edge = subprocess.Popen([str(zr.programs.browser()), *zr.programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}",
                             "--window-size=1400,900", "about:blank"],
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
            ws = await session.ws_connect(page["webSocketDebuggerUrl"], max_msg_size=16 * 1024 * 1024)
            cdp = zr.Cdp(ws)
            task = asyncio.create_task(cdp.pump())
            for method in ("Runtime.enable", "Page.enable"):
                await cdp.call(method)
            await cdp.call("Emulation.setDeviceMetricsOverride", width=1400, height=900, deviceScaleFactor=2,
                           mobile=False)
            await cdp.call("Page.navigate", url=f"http://127.0.0.1:{port}/")
            await asyncio.sleep(2)
            rows = await measure(cdp, psutil.Process(edge.pid), args.seconds, args.rounds)
            if args.json:
                Path(args.json).write_text(json.dumps(rows, indent=1))
            task.cancel()
            await ws.close()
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
    ap.add_argument("--rounds", type=int, default=2)
    ap.add_argument("--json", default="")
    asyncio.run(run(ap.parse_args()))


if __name__ == "__main__":
    main()
