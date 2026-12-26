"""Before and after the speedups of notes/framework/webgl_drawing_review.md (edit_webgl_review_speedups.py beside this
script), measured in a headless Edge with the graphics processor allowed and with the drawing on the processor
(--disable-gpu). No engine or gateway: the pages are served statically by frontend/checks/zoom_render_check.py's
server, from two copies of frontend/web: the working tree's (after) and the same with app.js and waterfall.js as HEAD
holds them (before). Edge runs with a fresh profile and its own ports.

The main page at 1400 by 900 CSS px and a pixel ratio of 1, its spectrogram at 60 s of history (4096 rows of 1025
bins: a 2048-point FFT at 48 kHz, a row every 512 samples) in linear Auto, filled with sgram_draw_bench.py's made-up
rows (scripts_archive/waterfall_webgl):
  1. a redraw with no new row, as a pointer move asks for one: drawSpectrogram, 30 times, the median;
  2. a new high between draws: a message whose peak lies 10 dB above the last one's, then an ordinary message, then the
     draw, 7 times, the median of the three together;
  3. the time axis alone: the scope's panel minimized, so that the spectrogram takes its height (in the waterfall
     orientation the time axis), the draw timed from the layout's change, 7 times, with the width checked unchanged
     (an inline height on the canvas does not do: the panel's flex layout sets the canvas's height, resize_probe.py);
  4. the control: the whole rebuild (sg.key and sg.glStale cleared, then the draw), 7 times, the median: what any
     change of the frequency axis costs, and what a new high cost before the change (and still costs in 2D, where the
     colours are painted into the image);
  5. the stream: 30 messages a second of 3 or 4 rows (93.75 rows a second) for --seconds, Edge's processor time by kind
     of process (psutil, as sgram_draw_bench.py, but each process with its own difference, so that one ending inside
     the window is left out instead of subtracted), with the draws counted.
  With the drawing on the processor each timed draw is followed by getImageData of one pixel, so that the drawing is
  done inside the time; with the graphics processor the script's own time alone (sgram_draw_bench.py's method).
The 3D waterfall window alone (frontend/checks/waterfall_render_check.py's made-up rows, 200 slices), left until its
stale mark has come:
  6. the frames it draws and Edge's processor time over --seconds.
Edge's "other" processes (the browser and its utilities) are given apart: their time does not follow the page and
swings with a fresh profile's housekeeping.

    python webgl_review_bench.py [--seconds 10] [--rounds 1] [--modes gpu,processor] [--json FILE]

--rounds takes before and after in turn that many times for each mode, so that a drift of the computer's speed falls on
both. Prints the results; the JSON goes to --json (default:
research_records/waterfall_webgl/local/webgl_review_bench.json, ignored).
"""
import argparse
import asyncio
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import psutil
from aiohttp import ClientSession, web

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(REPO / "frontend" / "checks"))
sys.path.insert(0, str(HERE.parent / "waterfall_webgl"))
import sgram_draw_bench as sdb  # noqa: E402  (its made-up rows, the stream, the processor time by kind)
import waterfall_render_check as wrc  # noqa: E402  (the waterfall window's made-up rows)
import zoom_render_check as zr  # noqa: E402  (the static server, the DevTools client, Edge)

CONFIG = """(() => {
  const set = (id, v) => { const e = $(id); e.value = v; e.dispatchEvent(new Event("change")); };
  set("sg-history", "60"); set("sg-laxis", "lin"); set("sg-top-lin", "auto");
  return {orient: $("sg-orient").value, laxis: $("sg-laxis").value, top: $("sg-top-lin").value};
})()"""

STATE = "({cap: sg.cap, count: sg.count, F: sg.F, gl: !!sgramPlot.glArea, lin: !!(sg.scale && sg.scale.lin), " \
        "auto: !!(sg.scale && sg.scale.auto)})"

MEASURE = """(async () => {
  const flushOn = __FLUSH__, P = sgramPlot;
  const flush = () => { if (flushOn) P.ctx.getImageData(0, 0, 1, 1); };
  const med = a => { const s = a.slice().sort((x, y) => x - y); return s[s.length >> 1]; };
  const frame = () => new Promise(r => requestAnimationFrame(() => r()));
  const out = {};
  const rd = [];
  for (let k = 0; k < 30; k++) {
    await frame();
    const t0 = performance.now();
    drawSpectrogram(); flush();
    rd.push(performance.now() - t0);
  }
  out.redraw_ms = med(rd);
  const hi = [];
  let top = -10;
  const peak = L => __mk(3, (j, i) => (i === 500 ? L : __level(j, i)));
  for (let k = 0; k < 7; k++, top += 10) {
    const a = peak(top), b = __pool[k % 64];
    await frame();
    const t0 = performance.now();
    sgAddRows(a); sgAddRows(b); drawSpectrogram(); flush();
    hi.push(performance.now() - t0);
  }
  out.newhigh_ms = med(hi);
  // the time axis alone: the scope's panel minimized (.panel.minimized { flex: none }, index.css), so that the
  // spectrogram takes the height freed, its time axis in the waterfall orientation; timed from the layout's change,
  // the panel restored untimed and the layout left to settle between. The plots' column keeps its scroll bar meanwhile,
  // so that the width, and with it the frequency axis, does not follow the content's height (overflow-y: auto in
  // style.css); the geometry is returned to show it.
  const plots = document.querySelector(".plots"), scope = $("scope-panel"), rs = [], geo = [];
  plots.style.overflowY = "scroll";
  for (let k = 0; k < 7; k++) {
    scope.classList.remove("minimized");
    for (let f = 0; f < 3; f++) await frame();
    P.resize(); drawSpectrogram(); flush();
    await frame();
    const A = P.inner();
    scope.classList.add("minimized");
    P.resize();
    const B = P.inner();
    const t0 = performance.now();
    drawSpectrogram(); flush();
    rs.push(performance.now() - t0);
    geo.push([A.w, A.h, B.w, B.h]);
  }
  scope.classList.remove("minimized");
  plots.style.overflowY = "";
  for (let f = 0; f < 3; f++) await frame();
  P.resize(); drawSpectrogram(); flush();
  out.resize_ms = med(rs); out.resize_geometry = geo;
  // the control: every kept row reduced and drawn again (sgPrepare's whole rebuild, as a change of the frequency
  // axis makes it), 7 times; the cost a new high had before and still has in 2D
  const rb = [];
  for (let k = 0; k < 7; k++) {
    await frame();
    const t0 = performance.now();
    sg.key = ""; sg.glStale = true; drawSpectrogram(); flush();
    rb.push(performance.now() - t0);
  }
  out.rebuild_ms = med(rb);
  out.redraws = rd; out.newhighs = hi; out.resizes = rs; out.rebuilds = rb;
  return out;
})()"""

FRAMES = """(() => { window.__frames = 0; const fr = plot.frame.bind(plot);
  plot.frame = (...a) => { window.__frames++; return fr(...a); };
  return {gl: !!plot.glArea, slices: slices.length}; })()"""


def make_webs(tmp):
    """The two copies of frontend/web: after (the working tree's) and before (app.js and waterfall.js from HEAD)."""
    after, before = tmp / "after", tmp / "before"
    shutil.copytree(REPO / "frontend" / "web", after)
    shutil.copytree(REPO / "frontend" / "web", before)
    for f in ("app.js", "waterfall.js"):
        blob = subprocess.run(["git", "--no-optional-locks", "show", f"HEAD:frontend/web/{f}"], cwd=REPO,
                              capture_output=True, check=True).stdout
        (before / f).write_bytes(blob)
    return {"before": before, "after": after}


def edge_cpu_by_pid(root):
    """Processor seconds of each of Edge's processes, with its kind as sgram_draw_bench.edge_cpu names it."""
    out = {}
    for p in [root] + root.children(recursive=True):
        try:
            t = p.cpu_times()
            cmd = " ".join(p.cmdline())
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
        kind = "renderer" if "--type=renderer" in cmd else "gpu" if "--type=gpu-process" in cmd else "other"
        out[p.pid] = (kind, t.user + t.system)
    return out


async def cpu_over(cdp, root, seconds, counter):
    """Edge's processor time over the window, in % of one core, by kind of process. Each process counts with its own
    difference; one started inside the window counts whole, and one that ended inside it (the page left before, its
    renderer closing) is left out rather than subtracted, as summing the kinds at the two ends would do."""
    await asyncio.sleep(2)
    d0 = await cdp.js(counter)
    psutil.cpu_percent(None)  # the whole machine's load from here (the first call sets the start)
    c0, t0 = edge_cpu_by_pid(root), time.monotonic()
    await asyncio.sleep(seconds)
    c1, t1 = edge_cpu_by_pid(root), time.monotonic()
    machine = psutil.cpu_percent(None)
    d1 = await cdp.js(counter)
    dt = t1 - t0
    r = {"renderer": 0.0, "gpu": 0.0, "other": 0.0}
    for pid, (kind, s1) in c1.items():
        r[kind] += 100 * (s1 - (c0[pid][1] if pid in c0 else 0.0)) / dt
    r["page"] = r["renderer"] + r["gpu"]
    r["machine"] = machine  # % of all the logical processors, every program included
    r["per_s"] = (d1 - d0) / dt
    return r


async def one_run(web_dir, gpu, seconds, tag):
    zr.WEB = web_dir  # pages_app reads the module's WEB when it is made and at each request
    port, cdp_port = zr.free_port(8851), zr.free_port(9311)
    runner = web.AppRunner(zr.pages_app())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    base = f"http://127.0.0.1:{port}"
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    flags = [] if gpu else ["--disable-gpu"]
    edge = subprocess.Popen([str(zr.programs.browser()), *zr.programs.BROWSER_FLAGS, "--headless=new", *flags,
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
            ws = await session.ws_connect(page["webSocketDebuggerUrl"], max_msg_size=64 * 1024 * 1024)
            cdp = zr.Cdp(ws)
            task = asyncio.create_task(cdp.pump())
            for method in ("Runtime.enable", "Page.enable"):
                await cdp.call(method)
            await cdp.call("Emulation.setDeviceMetricsOverride", width=1400, height=900, deviceScaleFactor=1,
                           mobile=False)
            root = psutil.Process(edge.pid)
            # the main page's spectrogram
            await zr.open_page(cdp, base, "/", sdb.READY)
            await cdp.js(sdb.SETUP)
            config = await cdp.js(CONFIG)
            for _ in range(4):  # 4 x 330 messages of 3 or 4 rows: the 4096 rows of 60 s filled
                await cdp.js("__fill(), true")
            await cdp.frames(5)
            state = await cdp.js(STATE)
            parts = await cdp.js(MEASURE.replace("__FLUSH__", "false" if gpu else "true"))
            await cdp.js(sdb.STREAM_ON)
            stream = await cpu_over(cdp, root, seconds, "window.__draws")
            await cdp.js("clearInterval(window.__feed), true")
            # the waterfall window, idle
            await zr.open_page(cdp, base, "/static/waterfall.html",
                               "typeof slices !== 'undefined' && typeof plot !== 'undefined'")
            await cdp.js(wrc.SYNTH)
            await cdp.js("__rows(200, true)")
            await cdp.frames(5)
            wf = await cdp.js(FRAMES)
            await asyncio.sleep(2.5)  # the stale mark comes 3 s after the last row
            idle = await cpu_over(cdp, root, seconds, "window.__frames")
            exceptions = cdp.exceptions[:3]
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
    print(f"{tag:6s} {'gpu' if gpu else 'processor':9s} spectrogram {state} {config}", flush=True)
    geo = parts["resize_geometry"]
    same_w = all(abs(g[0] - g[2]) < 1e-9 and g[3] > g[1] for g in geo)
    print(f"    redraw {parts['redraw_ms']:7.2f} ms, new high {parts['newhigh_ms']:7.2f} ms, time axis alone "
          f"{parts['resize_ms']:7.2f} ms (picture {geo[0][0]:.0f} by {geo[0][1]:.0f} to {geo[0][2]:.0f} by "
          f"{geo[0][3]:.0f} CSS px, the width kept and the height grown each time: {same_w}), whole rebuild "
          f"{parts['rebuild_ms']:7.2f} ms", flush=True)
    print(f"    stream: renderers {stream['renderer']:5.1f} %, GPU process {stream['gpu']:5.1f} %, the two "
          f"{stream['page']:5.1f} % (Edge's other processes {stream['other']:5.1f} %), {stream['per_s']:4.1f} draws/s;"
          f" machine {stream['machine']:4.1f} % of all processors", flush=True)
    print(f"    waterfall idle ({wf}): {idle['per_s']:4.2f} frames/s, renderers {idle['renderer']:5.2f} %, GPU "
          f"process {idle['gpu']:5.2f} % (others {idle['other']:5.1f} %); machine "
          f"{idle['machine']:4.1f} %; exceptions {exceptions}", flush=True)
    return {"state": state, "config": config, "parts": parts, "stream": stream, "waterfall": wf,
            "waterfall_idle": idle, "exceptions": exceptions}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=10)
    ap.add_argument("--rounds", type=int, default=1, help="before and after taken in turn this many times per mode")
    ap.add_argument("--modes", default="gpu,processor")
    ap.add_argument("--json", default=str(REPO / "notes" / "framework" / "research_records" / "waterfall_webgl" /
                                          "local" / "webgl_review_bench.json"))
    args = ap.parse_args()
    tmp = Path(tempfile.mkdtemp(prefix="scm-webgl-review-"))
    try:
        webs = make_webs(tmp)
        out = {}
        for mode in args.modes.split(","):
            for n in range(args.rounds):
                for tag in ("before", "after"):
                    out[f"{tag}_{mode}_{n}"] = asyncio.run(one_run(webs[tag], mode == "gpu", args.seconds, tag))
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(json.dumps(out, indent=1), encoding="utf-8")
        print("written", args.json)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
