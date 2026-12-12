"""Screenshots and drawing times of the Meters page's histogram panel (framework plan, Section 41), live, in a headless
Microsoft Edge with a fresh temporary profile. It starts the engine (both streams in shared mode), the gateway named
by SCM_GATEWAY_BIN (else the preset build) serving this checkout's pages, and Edge; opens /meters with the panel open,
plays tone 0 through a WebSocket of its own, and saves the panel in each display:

  a. counts, linear, full scale, normal curve, all channels, until cleared;
  b. after Fit;
  c. probability density, logarithmic;
  d. cumulative distribution;
  e. channel 1 only, the last second, 1024 bins;
  f. held;
  g. the information popover;
  h. the panel at a narrow window (1100 px).

It also times the page's handling of each histogram message (reading it in globalThis.ScmHistogram.frame, then
drawing the plot and filling the table in the animation frame it schedules) over --seconds at 256 and at 4096 bins,
and prints the page's errors.

    python histogram_shots.py --out DIR [--port 8772] [--seconds 6] [--dbfs -16] [--freq 1000]

Run it from the repository root, or give the root with --repo."""
import argparse
import asyncio
import base64
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession

REPO = Path(sys.argv[sys.argv.index("--repo") + 1]) if "--repo" in sys.argv else Path.cwd()
sys.path.insert(0, str(REPO / "frontend" / "checks"))
sys.path.insert(0, str(REPO / "frontend"))
import page_render_check as PR  # noqa: E402
from gateway_cmd import gateway_command  # noqa: E402
from scm_client import programs  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402

SET = PR.SET
# The message's reading (ScmHistogram.frame) and the drawing it schedules (the animation-frame callback of histogram.js
# that calls draw, showStats and showInfo, told from the page's other callbacks by its source), timed together.
TIMING = """(() => { if (globalThis.__histTime) return true;
  const T = globalThis.__histTime = {ms: 0, n: 0, worst: 0, draws: 0};
  const H = globalThis.ScmHistogram, f = H.frame;
  H.frame = function (...a) { const t = performance.now(); try { return f.apply(this, a); }
    finally { const d = performance.now() - t; T.ms += d; T.n++; T.worst = Math.max(T.worst, d); } };
  const raf = globalThis.requestAnimationFrame.bind(globalThis);
  globalThis.requestAnimationFrame = cb => raf(ts => {
    if (!String(cb).includes("showStats")) return cb(ts);
    const t = performance.now(); try { return cb(ts); }
    finally { const d = performance.now() - t; T.ms += d; T.draws++; T.worst = Math.max(T.worst, d); } });
  return true; })()"""


async def clip_shot(cdp, selector, path):
    r = await cdp.js(f"""(() => {{ const e = document.querySelector('{selector}'); e.scrollIntoView();
      const b = e.getBoundingClientRect();
      return {{x: b.left + scrollX, y: b.top + scrollY, w: b.width, h: b.height}}; }})()""")
    shot = await cdp.call("Page.captureScreenshot", format="png", captureBeyondViewport=True,
                          clip={"x": r["x"], "y": r["y"], "width": r["w"], "height": r["h"], "scale": 1})
    Path(path).write_bytes(base64.b64decode(shot["result"]["data"] if "result" in shot else shot["data"]))
    print(f"  screenshot {path} ({r['w']:.0f} x {r['h']:.0f})")


async def timing(cdp, seconds):
    """Milliseconds of the page's main thread per message (reading and drawing), messages and drawings per second,
    and the longest single piece (ms)."""
    await cdp.js("__histTime.ms = 0; __histTime.n = 0; __histTime.worst = 0; __histTime.draws = 0")
    await asyncio.sleep(seconds)
    t = await cdp.js("({...__histTime})")
    return t["ms"] / max(t["n"], 1), t["n"] / seconds, t["draws"] / seconds, t["worst"]


async def run(args):
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    async with ClientSession() as http:
        t0 = time.monotonic()
        while True:
            try:
                targets = await (await http.get(f"http://127.0.0.1:{args.cdp_port}/json/list")).json()
                page = next(t for t in targets if t.get("type") == "page")
                break
            except (OSError, StopIteration, ValueError):
                if time.monotonic() - t0 > 20:
                    raise
                await asyncio.sleep(0.3)
        ws = await http.ws_connect(page["webSocketDebuggerUrl"], max_msg_size=64 * 1024 * 1024)
        cdp = PR.Cdp(ws)
        task = asyncio.create_task(cdp.pump())
        await cdp.call("Runtime.enable")
        await cdp.call("Page.enable")
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1400, deviceScaleFactor=1,
                       mobile=False)
        url = f"http://127.0.0.1:{args.port}/meters"
        await PR.wait_for_page(http, url)
        await cdp.call("Page.navigate", url=url)
        t0 = time.monotonic()
        while not await cdp.js("typeof ScmHistogram !== 'undefined' && typeof ws !== 'undefined' && ws.readyState === 1"):
            if time.monotonic() - t0 > 20:
                raise TimeoutError("the Meters page did not connect")
            await asyncio.sleep(0.2)
        gws = await http.ws_connect(f"http://127.0.0.1:{args.port}/ws")
        await gws.send_str(json.dumps({"type": "tone", "on": True, "freq_hz": args.freq, "dbfs": args.dbfs,
                                       "channels": 0, "lock_fft_bin": False}))
        await cdp.js("document.getElementById('mt-hist-box').open = true")
        await asyncio.sleep(3.0)
        await cdp.js(TIMING)
        sel = "section.panel.histogram"
        await clip_shot(cdp, sel, out / "a_counts_full_scale.png")
        print("  page, 256 bins: %.2f ms a message, %.1f messages/s, %.1f drawings/s, worst %.2f ms"
              % await timing(cdp, args.seconds))
        await cdp.js("document.getElementById('mt-hist-fit').click()")
        await asyncio.sleep(2.5)
        await clip_shot(cdp, sel, out / "b_fit.png")
        print("  span after Fit:", await cdp.js("document.getElementById('mt-hist-span').value"))
        await cdp.js(f"{SET}('mt-hist-show', 'density')")
        await cdp.js(f"{SET}('mt-hist-scale', 'log')")
        await asyncio.sleep(1.0)
        await clip_shot(cdp, sel, out / "c_density_log.png")
        await cdp.js(f"{SET}('mt-hist-show', 'cdf')")
        await cdp.js(f"{SET}('mt-hist-scale', 'lin')")
        await asyncio.sleep(1.0)
        await clip_shot(cdp, sel, out / "d_cumulative.png")
        await cdp.js(f"{SET}('mt-hist-show', 'counts')")
        await cdp.js(f"{SET}('mt-hist-ch', '0')")
        await cdp.js(f"{SET}('mt-hist-window', '1')")
        await cdp.js(f"{SET}('mt-hist-bins', '1024')")
        await asyncio.sleep(2.0)
        await clip_shot(cdp, sel, out / "e_channel1_last_second_1024.png")
        await cdp.js("document.getElementById('mt-hist-hold').click()")
        await asyncio.sleep(1.0)
        await clip_shot(cdp, sel, out / "f_held.png")
        await cdp.js("document.getElementById('mt-hist-hold').click()")
        await cdp.js("document.getElementById('mt-hist-help-i').click()")
        await asyncio.sleep(0.4)
        await cdp.call("Page.captureScreenshot", format="png")  # settle the popover
        shot = await cdp.call("Page.captureScreenshot", format="png", captureBeyondViewport=False)
        (out / "g_info.png").write_bytes(base64.b64decode(shot.get("result", shot)["data"]))
        print(f"  screenshot {out / 'g_info.png'} (the window)")
        await cdp.js("document.getElementById('mt-hist-help-i').click()")
        await cdp.js(f"{SET}('mt-hist-ch', 'all')")
        await cdp.js(f"{SET}('mt-hist-window', '0')")
        await cdp.js(f"{SET}('mt-hist-bins', '4096')")
        await asyncio.sleep(2.0)
        print("  page, 4096 bins: %.2f ms a message, %.1f messages/s, %.1f drawings/s, worst %.2f ms"
              % await timing(cdp, args.seconds))
        await cdp.js(f"{SET}('mt-hist-bins', '256')")
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1100, height=1400, deviceScaleFactor=1,
                       mobile=False)
        await asyncio.sleep(1.5)
        await clip_shot(cdp, sel, out / "h_narrow_1100.png")
        stats = await cdp.js("document.getElementById('mt-hist-stats').innerText")
        print("  the table:\n    " + stats.replace("\n", "\n    "))
        await gws.send_str(json.dumps({"type": "tone", "on": False}))
        await asyncio.sleep(0.3)
        await gws.close()
        print("  page errors:", cdp.errors if cdp.errors else "none")
        task.cancel()
        await ws.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--repo", default=None, help="the repository's root (default: the current folder)")
    ap.add_argument("--port", type=int, default=8772)
    ap.add_argument("--cdp-port", type=int, default=9381)
    ap.add_argument("--seconds", type=float, default=6.0)
    ap.add_argument("--dbfs", type=float, default=-16.0)
    ap.add_argument("--freq", type=float, default=1000.0)
    args = ap.parse_args()
    try:
        Engine("histogram-shots-probe").connect().close()
        print("an engine is already running; not started")
        return 2
    except (EngineGone, FileNotFoundError, ValueError, OSError):
        pass
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    logs = Path(tempfile.mkdtemp(prefix="scm-histogram-shots-"))
    elog, glog = open(logs / "engine.txt", "w"), open(logs / "gateway.txt", "w")
    eng = subprocess.Popen([str(PR.engine_bin() / programs.ENGINE), "--capture-shared", "--render-shared"],
                           stdout=elog, stderr=subprocess.STDOUT)
    gw = edge = None
    try:
        time.sleep(1.5)
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)], stdout=glog, stderr=subprocess.STDOUT)
        args.cdp_port = PR.free_port(args.cdp_port)
        edge = subprocess.Popen([str(PR.EDGE), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu", "--no-first-run",
                                 "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                                 f"--remote-debugging-port={args.cdp_port}", f"--user-data-dir={profile}",
                                 "--window-size=1600,1400", "about:blank"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        asyncio.run(run(args))
    finally:
        if edge is not None:
            edge.terminate()
            try:
                edge.wait(10)
            except subprocess.TimeoutExpired:
                edge.kill()
        if gw is not None:
            gw.terminate()
            gw.wait(5)
        try:
            e = Engine("histogram-shots-stop").connect()
            if e.pid == eng.pid:
                e.command(L.CMD_SHUTDOWN)
            e.close()
            eng.wait(10)
        except Exception:  # noqa: BLE001
            eng.terminate()
        elog.close()
        glog.close()
        time.sleep(0.5)
        PR.stop_edge(profile)
        shutil.rmtree(profile, ignore_errors=True)
        print(f"logs in {logs}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
