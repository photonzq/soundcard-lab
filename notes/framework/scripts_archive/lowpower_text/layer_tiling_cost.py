"""What a plot costs when its static parts (backdrop, tick labels, units) are canvases of their own at the screen's full
resolution beside a canvas for the plot area alone at low-power drawing's resolution, so that no canvas overlaps
another and the compositor has nothing to blend (framework_plan.md, Section 153), set beside the program's plots as
they are and beside the other layered designs of Section 151. A synthetic streaming plot in a headless Edge at a device
pixel ratio of 2, measured by the processor time of all of Edge's processes (psutil) over a window, so that the
compositor's work counts as well as the page's main thread; the plot of 1300 by 800 CSS pixels (margins 60, 14, 18 and
40; plot area 1226 by 742) redrawn 30 times a second with a trace of 1300 points that moves, a grid of 10 by 8 lines,
the frame, 18 tick labels and 2 units. Every canvas that covers its area whole is opaque ({alpha: false}), as plot.js
makes its canvases. The cases:

  keep-full    one canvas at 2 pixels per CSS pixel; the margins and their text painted once, the plot area with its
               grid, trace and frame painted again at every frame, as a plot made with keepAxes draws today
  keep-low     the same at 1 pixel per CSS pixel: low-power drawing today
  tile-low     no overlap: the plot area a canvas of its own at 1 (its grid, trace and frame), the four margins canvases
               of their own at 2 around it, painted once with the text
  tile-full    the same tiling with the plot area's canvas at 2 too: what the tiling itself costs
  under-low    a canvas of the whole plot at 2 with the backdrop, grid, frame and text, painted once, under a clear
               canvas over the plot area at 1, cleared and given the trace at every frame: the plot area blended
  strips-low   keep-low, with canvases at 2 holding the text over the left and lower margins (Section 151's design)

Each case: a 3 s warm-up, then --seconds of measurement, --rounds times; the medians. Run once with the processor
compositing (--disable-gpu) and once with the graphics processor allowed; the feature status Edge reports for its
compositing is printed with each, so that a run that fell back to the processor is seen as one. Prints a table:
processor time in percent of one core for the renderers, the GPU process and all of Edge, and the page's frames a
second. Edge is started with a profile of its own in a temporary folder, deleted after.

    python layer_tiling_cost.py [--seconds 10] [--rounds 3] [--json FILE]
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
canvas { position: absolute; display: block; }
</style></head><body><div id="box"></div>
<script>
const W = 1300, H = 800, M = {l: 60, r: 14, t: 18, b: 40}, PW = W - M.l - M.r, PH = H - M.t - M.b;
const FONT = '12px "Segoe UI", sans-serif', BACK = "#f3f3f3";
const box = document.getElementById("box");
let mode = "", frames = 0, last = 0, plot = null, plotAt = [0, 0];

// a canvas over [x, y, w, h] of the plot (CSS px) at r device pixels per CSS pixel; opaque unless clear
function make(x, y, w, h, r, clear) {
  const c = document.createElement("canvas");
  c.style.left = x + "px"; c.style.top = y + "px"; c.style.width = w + "px"; c.style.height = h + "px";
  c.width = Math.round(w * r); c.height = Math.round(h * r);
  box.appendChild(c);
  const g = c.getContext("2d", {alpha: !!clear});
  g.setTransform(r, 0, 0, r, -x * r, -y * r);  // drawn in the plot's own coordinates
  return g;
}
function labels() {  // the axes' tick labels and units: [text, x, y, align, baseline]
  const out = [];
  for (let i = 0; i <= 9; i++)
    out.push([String(20 * Math.pow(10, i / 3)).slice(0, 5), M.l + PW * i / 9, M.t + PH + 6, "center", "top"]);
  for (let i = 0; i <= 7; i++) out.push([String(-20 * i), M.l - 6, M.t + PH * i / 7, "right", "middle"]);
  out.push(["dBFS", M.l, M.t - 5, "left", "bottom"], ["Hz", M.l + PW, M.t + PH + 22, "right", "top"]);
  return out;
}
function margins(g) {  // the backdrop and the text, once
  g.fillStyle = BACK; g.fillRect(0, 0, W, H);
  g.font = FONT; g.fillStyle = "#555";
  for (const [s, a, b, al, bl] of labels()) { g.textAlign = al; g.textBaseline = bl; g.fillText(s, a, b); }
}
function grid(g) {
  g.strokeStyle = "#ddd"; g.lineWidth = 1; g.beginPath();
  for (let i = 0; i <= 9; i++) { const a = Math.round(M.l + PW * i / 9) + 0.5; g.moveTo(a, M.t); g.lineTo(a, M.t + PH); }
  for (let i = 0; i <= 7; i++) { const b = Math.round(M.t + PH * i / 7) + 0.5; g.moveTo(M.l, b); g.lineTo(M.l + PW, b); }
  g.stroke();
}
function frameRect(g) { g.strokeStyle = "#888"; g.lineWidth = 1; g.strokeRect(M.l + 0.5, M.t + 0.5, PW - 1, PH - 1); }
function trace(g, t) {
  g.strokeStyle = "#0078d4"; g.lineWidth = 1.5; g.beginPath();
  for (let i = 0; i < 1300; i++) {
    const y = M.t + PH * (0.5 + 0.3 * Math.sin(i / 40 + t / 300) + 0.05 * Math.sin(i * 1.7 + t / 50));
    const a = M.l + PW * i / 1299; if (i) g.lineTo(a, y); else g.moveTo(a, y);
  }
  g.stroke();
}
function setup(m) {
  mode = m; frames = 0; box.replaceChildren();
  if (m === "keep-full" || m === "keep-low" || m === "strips-low") {
    plot = make(0, 0, W, H, m === "keep-full" ? 2 : 1, false);
    margins(plot);
    if (m === "strips-low") {
      // the text again at 2 over the left and lower margins, as Section 151's strips
      const left = make(0, 0, M.l, H, 2, false), low = make(M.l, M.t + PH, W - M.l, M.b, 2, false);
      margins(left); margins(low);
    }
  } else if (m === "tile-low" || m === "tile-full") {
    for (const [x, y, w, h] of [[0, 0, W, M.t], [0, M.t + PH, W, M.b], [0, M.t, M.l, PH], [M.l + PW, M.t, M.r, PH]])
      margins(make(x, y, w, h, 2, false));
    plot = make(M.l, M.t, PW, PH, m === "tile-full" ? 2 : 1, false);
  } else if (m === "under-low") {
    const back = make(0, 0, W, H, 2, false);
    margins(back);
    back.fillStyle = "#ffffff"; back.fillRect(M.l, M.t, PW, PH);
    grid(back); frameRect(back);
    plot = make(M.l, M.t, PW, PH, 1, true);
  }
}
function draw(t) {
  const g = plot;
  if (mode === "under-low") {
    g.clearRect(M.l, M.t, PW, PH);
    trace(g, t);
  } else {
    if (mode.startsWith("keep") || mode === "strips-low") {  // keepAxes: the band around the plot area
      g.fillStyle = BACK; g.fillRect(M.l - 1, M.t - 1, PW + 2, PH + 2);
    }
    g.fillStyle = "#ffffff"; g.fillRect(M.l, M.t, PW, PH);
    grid(g); trace(g, t); frameRect(g);
  }
  frames++;
}
function loop(t) { if (t - last >= 1000 / 30 - 2) { last = t; draw(t); } requestAnimationFrame(loop); }
requestAnimationFrame(loop);
setup("keep-full");
</script></body></html>"""

CASES = ["keep-full", "keep-low", "tile-low", "tile-full", "under-low", "strips-low"]


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def edge_cpu(root):
    """Processor seconds of Edge's processes by kind: renderer, gpu-process, other."""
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


async def measure(cdp, root, seconds, rounds, tag):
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
        print(f"{tag:9s} {case:10s} renderers {r['renderer']:6.1f} %  GPU process {r['gpu']:6.1f} %  "
              f"other {r['other']:5.1f} %  all {r['renderer'] + r['gpu'] + r['other']:6.1f} %  "
              f"frames {r['fps']:5.1f} /s", flush=True)
    return rows


async def one_run(gpu, seconds, rounds):
    port, cdp_port = free_port(), free_port()
    app = web.Application()
    app.router.add_get("/", lambda req: web.Response(text=PAGE, content_type="text/html"))
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    flags = [] if gpu else ["--disable-gpu"]
    edge = subprocess.Popen([str(zr.programs.browser()), *zr.programs.BROWSER_FLAGS, "--headless=new", *flags,
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}",
                             "--window-size=1400,900", "about:blank"],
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
            ws = await session.ws_connect(page["webSocketDebuggerUrl"], max_msg_size=16 * 1024 * 1024)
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
                status = {k: fs.get(k) for k in ("gpu_compositing", "2d_canvas", "rasterization") if k in fs}
                dev = [f"{d.get('vendorString', '')} {d.get('deviceString', '')}".strip()
                       for d in info.get("gpu", {}).get("devices", [])]
            except Exception as e:  # noqa: BLE001  (reported, not needed for the measurement)
                status, dev = {"error": str(e)}, []
            print(f"{tag}: Edge's feature status {status}; devices {dev}", flush=True)
            await cdp.call("Emulation.setDeviceMetricsOverride", width=1400, height=900, deviceScaleFactor=2,
                           mobile=False)
            await cdp.call("Page.navigate", url=f"http://127.0.0.1:{port}/")
            await asyncio.sleep(2)
            rows = await measure(cdp, psutil.Process(edge.pid), seconds, rounds, tag)
            task.cancel()
            await ws.close()
            return {"status": status, "devices": dev, "rows": rows}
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
    ap.add_argument("--json", default="")
    args = ap.parse_args()
    out = {}
    for gpu in (False, True):
        out["gpu" if gpu else "processor"] = asyncio.run(one_run(gpu, args.seconds, args.rounds))
    if args.json:
        Path(args.json).write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
