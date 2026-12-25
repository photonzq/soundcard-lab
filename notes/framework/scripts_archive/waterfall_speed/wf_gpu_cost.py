"""The 3D waterfall window's processor time in a headless Edge with its drawing and compositing on the processor
(--disable-gpu) and with the graphics processor allowed, for plan Section 150.8, by the method of Section 153.1
(scripts_archive/lowpower_text/layer_tiling_cost.py): the processor time of Edge's processes by kind (renderers, the
GPU process, the others; psutil) over a window while the page draws a stream, and the frames it draws.

The window alone (waterfall.html, served from frontend/web as the render check serves it) is filled with the render
check's made-up rows (frontend/checks/waterfall_render_check.py, SYNTH: 2049 bins, a 4096-point FFT at 48 kHz), 40 as
the answer to its request and 110 more, so that the stack and the slices past its front are there; 96 rows are then
kept in the page, and a timer posts them as the main page does at the spectrogram's defaults: 30 messages a second,
93.75 rows a second (3.125 a message on average, 3 or 4), each message's rows copied into a new array and handed over
(transferred). The window's draws and its slices added are counted by wrapping draw and addSlices in the page. For each
case: 3 s to settle, then the processor time over --seconds (10), --rounds (3) times, the medians printed in % of one
core with the frames and the slices a second. Cases: windows of 1400 by 900 CSS pixels at a pixel ratio of 1 and of 2,
and 2560 by 1350 at 1. Edge's feature status is read from SystemInfo.getInfo on the browser's own target.

    python wf_gpu_cost.py [--seconds 10] [--rounds 3] [--json FILE]

Run from anywhere; it imports the render check from frontend/checks of this repository.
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
import waterfall_render_check as wr  # noqa: E402  (its SYNTH rows)
import zoom_render_check as zr  # noqa: E402  (its static server, DevTools client, Edge's path and flags)

CASES = [("1400x900@1", 1400, 900, 1), ("1400x900@2", 1400, 900, 2), ("2560x1350@1", 2560, 1350, 1)]

FEED = """(() => {
  // the made-up rows of the render check, 96 of them, taken as they are posted and kept
  const pool = [], post = window.postMessage;
  window.postMessage = m => { pool.push(m); };
  for (let k = 0; k < 96; k++) __rows(1);
  window.postMessage = post;
  const bins = pool[0].bins;
  // the window's draws and slices counted
  window.__frames = 0; window.__slices = 0;
  const draw0 = draw, add0 = addSlices;
  draw = () => { window.__frames++; return draw0(); };
  addSlices = list => { window.__slices += list.length; return add0(list); };
  // 30 messages a second, 93.75 rows a second: 3 or 4 rows a message, copied and handed over as the main page does
  let acc = 0, next = 0;
  window.__feed = setInterval(() => {
    acc += 3.125;
    const n = Math.floor(acc);
    acc -= n;
    const data = new Float32Array(n * bins), flags = new Uint8Array(n);
    for (let j = 0; j < n; j++) data.set(pool[(next + j) % pool.length].data, j * bins);
    next = (next + n) % pool.length;
    const m = Object.assign({}, pool[0], {rows: n, flags, data});
    window.postMessage(m, location.origin, [data.buffer, flags.buffer]);
  }, 1000 / 30);
  return bins;
})()"""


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


async def one_case(cdp, base, root, case, seconds, rounds, tag):
    name, w, h, dpr = case
    await cdp.call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=dpr, mobile=False)
    await zr.open_page(cdp, base, "/static/waterfall.html",
                       "typeof slices !== 'undefined' && typeof plot !== 'undefined'")
    await cdp.js(wr.SYNTH)
    await cdp.js("__rows(40, true)")
    await wr.settle(cdp)
    for _ in range(110):
        await cdp.js("__rows(1)")
    await wr.settle(cdp)
    bins = await cdp.js(FEED)
    geo = await cdp.js("(() => { const g = geometry(plot); return {PW: g.PW, PH: g.PH, W: g.W, H: g.H,"
                       " canvas: [plot.canvas.width, plot.canvas.height]}; })()")
    runs = []
    for _ in range(rounds):
        await asyncio.sleep(3)
        f0, s0 = await cdp.js("[window.__frames, window.__slices]")
        c0, t0 = edge_cpu(root), time.monotonic()
        await asyncio.sleep(seconds)
        c1, t1 = edge_cpu(root), time.monotonic()
        f1, s1 = await cdp.js("[window.__frames, window.__slices]")
        dt = t1 - t0
        runs.append({k: 100 * (c1[k] - c0[k]) / dt for k in c0} | {"fps": (f1 - f0) / dt, "sps": (s1 - s0) / dt})
    await cdp.js("clearInterval(window.__feed), true")
    r = {k: statistics.median(x[k] for x in runs) for k in runs[0]}
    r["all"] = r["renderer"] + r["gpu"] + r["other"]
    print(f"{tag:9s} {name:12s} picture {geo['PW']}x{geo['PH']} canvas {geo['canvas']} ({bins} bins): renderers "
          f"{r['renderer']:5.1f} %  GPU process {r['gpu']:5.1f} %  other {r['other']:5.1f} %  all {r['all']:5.1f} %  "
          f"frames {r['fps']:5.1f}/s  slices {r['sps']:5.1f}/s  (rounds: "
          f"{', '.join(f'{x['renderer'] + x['gpu'] + x['other']:.1f}' for x in runs)})", flush=True)
    return {"case": name, "geometry": geo, "median": r, "rounds": runs}


async def one_run(gpu, seconds, rounds):
    port, cdp_port = zr.free_port(8799), zr.free_port(9259)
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
                dev = [f"{d.get('vendorString', '')} {d.get('deviceString', '')}".strip()
                       for d in info.get("gpu", {}).get("devices", [])]
            except Exception as e:  # noqa: BLE001  (reported, not needed for the measurement)
                status, dev = {"error": str(e)}, []
            print(f"{tag}: Edge's feature status {status}; devices {dev}", flush=True)
            out = [await one_case(cdp, base, psutil.Process(edge.pid), c, seconds, rounds, tag) for c in CASES]
            if cdp.exceptions:
                print("exceptions in the page:", cdp.exceptions[:3])
            task.cancel()
            await ws.close()
            return {"status": status, "devices": dev, "cases": out}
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
    ap.add_argument("--json", default=str(HERE.parents[1] / "research_records" / "waterfall_speed" / "local" /
                                          "wf_gpu_cost.json"))
    args = ap.parse_args()
    out = {}
    for gpu in (False, True):
        out["gpu" if gpu else "processor"] = asyncio.run(one_run(gpu, args.seconds, args.rounds))
    Path(args.json).parent.mkdir(parents=True, exist_ok=True)
    Path(args.json).write_text(json.dumps(out, indent=1))
    print("wrote", args.json)


if __name__ == "__main__":
    main()
