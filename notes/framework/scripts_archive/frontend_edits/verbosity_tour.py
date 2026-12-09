"""Renders every page of the front end in a headless Microsoft Edge (fresh temporary profile) against the engine and the
gateway for a review of verbose text: each page with every folded box opened, a screenshot of its whole height, and a
list of the visible texts of at least --min characters as the live page shows them (each element's own text, outside
the information bubbles, options and hidden elements). The engine opens a shared output but nothing is played.
Refuses to start while another engine runs.

    python verbosity_tour.py <repository root> <folder for the screenshots> [--port 8778] [--cdp-port 9342] [--min 50]"""
import argparse
import asyncio
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession

ap = argparse.ArgumentParser()
ap.add_argument("root")
ap.add_argument("out")
ap.add_argument("--port", type=int, default=8778)
ap.add_argument("--cdp-port", type=int, default=9342)
ap.add_argument("--min", type=int, default=50)
args = ap.parse_args()
FRONTEND = Path(args.root) / "frontend"
sys.path.insert(0, str(FRONTEND))
sys.path.insert(0, str(FRONTEND / "checks"))
from page_render_check import EDGE, Cdp, engine_bin, wait_for_page  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402

PAGES = ["", "generator", "lockin", "fra", "impedance", "meters", "files", "filters", "calibration"]
OPEN_ALL = ("document.querySelectorAll('details').forEach(d => d.open = true);"
            "document.querySelectorAll('.panel.minimized, .plot.minimized').forEach(p => p.classList.remove('minimized'));"
            "true")
# Each visible element's own text (its direct text nodes), outside bubbles, options, scripts and hidden parts.
TEXTS = """(function(min){
  const out = [];
  for (const e of document.body.querySelectorAll('*')) {
    if (e.closest('.info-pop, option, script, style, svg')) continue;
    if (!e.getClientRects().length) continue;
    let t = '';
    for (const n of e.childNodes) if (n.nodeType === 3) t += n.data;
    t = t.replace(/\\s+/g, ' ').trim();
    if (t.length >= min) out.push([e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') +
                                   (typeof e.className === 'string' && e.className ? '.' + e.className.split(' ').join('.') : ''), t]);
  }
  return JSON.stringify(out);
})(%d)"""


async def tour(out):
    report = {}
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
        cdp = Cdp(ws)
        task = asyncio.create_task(cdp.pump())
        for m in ("Runtime.enable", "Log.enable", "Page.enable"):
            await cdp.call(m)
        await wait_for_page(http, f"http://127.0.0.1:{args.port}/")
        for p in PAGES:
            name = p or "main"
            await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1000, deviceScaleFactor=1,
                           mobile=False)
            await cdp.call("Page.navigate", url=f"http://127.0.0.1:{args.port}/{p}")
            await asyncio.sleep(4.0)
            await cdp.js(OPEN_ALL)
            await asyncio.sleep(1.0)
            h = await cdp.js("Math.max(document.documentElement.scrollHeight, "
                             "...[...document.querySelectorAll('main, aside, .plots')].map(e => e.scrollHeight))")
            await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=int(min(max(h, 1000), 4000)),
                           deviceScaleFactor=1, mobile=False)
            await asyncio.sleep(1.5)
            await cdp.shot(out / f"{name}.png")
            report[name] = json.loads(await cdp.js(TEXTS % args.min))
            print(f"== {name} (height {h})")
            for where, text in sorted(report[name], key=lambda r: -len(r[1])):
                print(f"  {len(text):4d} {where}: {text[:240]}")
        print("console errors:", cdp.errors or "none")
        task.cancel()
        await ws.close()
    (out / "texts.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")


def main():
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    try:
        Engine("tour-probe").connect().close()
        print("an engine is already running; not started")
        return 2
    except (EngineGone, FileNotFoundError, ValueError, OSError):
        pass
    bindir = engine_bin()
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    logs = Path(tempfile.mkdtemp(prefix="scm-tour-logs-"))
    eng = subprocess.Popen([str(bindir / "engine.exe"), "--capture-shared", "--render-shared"],
                           stdout=open(logs / "engine.txt", "w"), stderr=subprocess.STDOUT)
    gw = edge = None
    try:
        time.sleep(1.5)
        gw = subprocess.Popen([sys.executable, str(FRONTEND / "gateway.py"), "--port", str(args.port)],
                              stdout=open(logs / "gateway.txt", "w"), stderr=subprocess.STDOUT)
        edge = subprocess.Popen([str(EDGE), "--headless=new", "--disable-gpu", "--no-first-run",
                                 "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                                 f"--remote-debugging-port={args.cdp_port}", f"--user-data-dir={profile}",
                                 "--window-size=1600,1000", "about:blank"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        asyncio.run(tour(out))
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
            e = Engine("tour-stop").connect()
            print(f"engine: {e.command(L.CMD_SHUTDOWN)['reply']}")
            e.close()
            eng.wait(10)
        except Exception as ex:  # noqa: BLE001
            print(f"engine did not stop by command ({ex}); terminating it")
            eng.terminate()
        shutil.rmtree(profile, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
