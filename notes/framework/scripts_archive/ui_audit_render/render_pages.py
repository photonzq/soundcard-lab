"""Screenshots of every page for a usability review by eye (ui_audit.md, "The rendered pass"): the engine (both streams
in shared mode, nothing played) and the gateway built from this checkout, the pages in a headless Microsoft Edge with
a fresh temporary profile. Each page is shot at two window sizes, 1536 x 864 (a 1920 x 1080 screen at 125 %) and
1100 x 760, first as it opens, then with every folded box (details) open, the whole page down to its end.

    python render_pages.py --engine <engine.exe> --gateway <gateway.exe> --out <folder> [--port 8790]

It refuses to start when an engine already runs (only one engine may run on a computer), and stops only the engine and
gateway it started (the engine with the SHUTDOWN command)."""
import argparse
import asyncio
import base64
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO / "frontend" / "checks"))
sys.path.insert(0, str(REPO / "frontend"))
import page_render_check as prc  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402

PAGES = ["/", "/generator", "/lockin", "/fra", "/sweeps", "/impedance", "/meters", "/files", "/filters", "/calibration"]
SIZES = [(1536, 864), (1100, 760)]
CDP = 9311
# Measurements printed with each page's shots: the gaps between an information icon and what follows it (REN-7), and
# whether the Sweeps page's Run bar covers a field of the settings column above it (REN-13).
GAP = """(function (a, sel) { const x = document.getElementById(a); if (!x) return null;
  let n = x.nextElementSibling; while (n && (n.offsetParent === null || n.classList.contains('info-pop'))) n = n.nextElementSibling;
  if (sel) n = x.parentElement.querySelector(sel); if (!n) return null;
  return Math.round(n.getBoundingClientRect().left - x.getBoundingClientRect().right); })"""
COVER = """(() => { const bar = document.getElementById('sw-start').parentElement, b = bar.getBoundingClientRect();
  const bg = getComputedStyle(bar).backgroundColor; let hidden = 0;
  for (const f of bar.parentElement.querySelectorAll('input, select')) { const r = f.getBoundingClientRect();
    if (r.height && r.bottom > b.top + 1 && r.top < b.bottom - 1) { const e = document.elementFromPoint(r.left + 4, (Math.max(r.top, b.top) + Math.min(r.bottom, b.bottom)) / 2);
      if (e === f) hidden++; } }
  return {bar_top: Math.round(b.top), background: bg, fields_showing_through_the_bar: hidden}; })()"""
PROBES = {"/generator": {"gap after Output in time's icon (px)": GAP + "('pv-about-i', '.scales')"},
          "/lockin": {"gap after Strip chart's icon (px)": GAP + "('li-stats-help-i', null)"},
          "/sweeps": {"the Run bar": COVER}}


def engine_pid():
    try:
        e = Engine("ui-audit-probe").connect()
        pid = e.pid
        e.close()
        return pid
    except (EngineGone, FileNotFoundError, ValueError, OSError):
        return None


async def shoot(cdp, path, full):
    params = {"format": "png"}
    if full:
        size = await cdp.js("[document.documentElement.scrollWidth, document.documentElement.scrollHeight]")
        params.update(captureBeyondViewport=True, clip={"x": 0, "y": 0, "width": size[0], "height": size[1], "scale": 1})
    r = await cdp.call("Page.captureScreenshot", **params)
    Path(path).write_bytes(base64.b64decode(r["data"]))


async def connect(http):
    """A new tab of the headless Edge and its DevTools connection."""
    t0 = time.monotonic()
    while True:
        try:
            async with http.put(f"http://127.0.0.1:{CDP}/json/new?about:blank") as r:
                tgt = await r.json()
            break
        except Exception:
            if time.monotonic() - t0 > 20:
                raise
            await asyncio.sleep(0.3)
    ws = await http.ws_connect(tgt["webSocketDebuggerUrl"], max_msg_size=0)
    cdp = prc.Cdp(ws)
    task = asyncio.create_task(cdp.pump())
    await cdp.call("Page.enable")
    await cdp.call("Runtime.enable")
    return cdp, ws, task, tgt["id"]


async def run(args):
    """Each page in a tab of its own, so that a tab that fails does not stop the others."""
    out = Path(args.out)
    async with ClientSession() as http:
        await prc.wait_for_page(http, f"http://127.0.0.1:{args.port}/")
        for w, h in SIZES:
            for page in PAGES:
                name = "main" if page == "/" else page.strip("/")
                cdp = ws = task = tid = None
                try:
                    cdp, ws, task, tid = await connect(http)
                    await cdp.call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1,
                                   mobile=False)
                    await cdp.call("Page.navigate", url=f"http://127.0.0.1:{args.port}{page}")
                    await asyncio.sleep(3.0)  # the state, the first traces
                    await shoot(cdp, out / f"{name}_{w}.png", False)
                    opened = await cdp.js("(() => { const d = [...document.querySelectorAll('details')];"
                                          " d.forEach(x => x.open = true); return d.length; })()")
                    await asyncio.sleep(0.8)
                    if opened:
                        await shoot(cdp, out / f"{name}_{w}_open.png", True)
                    for label, expr in PROBES.get(page, {}).items():
                        print(f"  {name} at {w}: {label}: {await cdp.js(expr)}")
                    scroll = await cdp.js("document.documentElement.scrollHeight - innerHeight")
                    print(f"{name} at {w} x {h}: {opened} folded boxes, page longer than the window by {scroll} px; "
                          f"errors {cdp.errors or 'none'}")
                except Exception as e:
                    print(f"{name} at {w} x {h}: FAILED to render ({type(e).__name__}: {e})")
                finally:
                    if task:
                        task.cancel()
                    if ws is not None:
                        await ws.close()
                    if tid:
                        try:
                            async with http.get(f"http://127.0.0.1:{CDP}/json/close/{tid}"):
                                pass
                        except Exception:
                            pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True)
    ap.add_argument("--gateway", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--port", type=int, default=8790)
    args = ap.parse_args()
    if engine_pid() is not None:
        print("an engine already runs; not started")
        return 2
    Path(args.out).mkdir(parents=True, exist_ok=True)
    logs = Path(tempfile.mkdtemp(prefix="scm-ui-audit-"))
    elog, glog = open(logs / "engine.txt", "w"), open(logs / "gateway.txt", "w")
    eng = subprocess.Popen([args.engine, "--capture-shared", "--render-shared"], stdout=elog, stderr=subprocess.STDOUT)
    gw = edge = None
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-"))
    try:
        t0 = time.monotonic()
        while engine_pid() != eng.pid:
            if eng.poll() is not None or time.monotonic() - t0 > 10:
                raise RuntimeError(f"the engine did not start; see {logs / 'engine.txt'}")
            time.sleep(0.2)
        time.sleep(1.0)
        gw = subprocess.Popen([args.gateway, "--local-only", "--web", str(REPO / "frontend" / "web"), "--port",
                               str(args.port)], stdout=glog, stderr=subprocess.STDOUT)
        edge = subprocess.Popen([str(prc.EDGE), "--headless=new", "--disable-gpu", "--no-first-run",
                                 "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                                 f"--remote-debugging-port={CDP}", f"--user-data-dir={profile}", "about:blank"],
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
            try:
                gw.wait(5)
            except subprocess.TimeoutExpired:
                gw.kill()
        try:
            e = Engine("ui-audit-stop").connect()
            if e.pid == eng.pid:
                print("engine:", e.command(L.CMD_SHUTDOWN)["reply"])
            e.close()
            eng.wait(10)
        except Exception as ex:
            print(f"engine did not stop by command ({ex}); terminating it")
            eng.terminate()
        elog.close()
        glog.close()
        shutil.rmtree(profile, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
