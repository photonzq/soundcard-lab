"""Pictures of the main page's scope, spectrum and spectrogram on a running engine and gateway, to read their bars
(framework_plan.md, Section 170.7: the settings and what each plot shows). It starts an engine (both streams in shared
mode), a gateway on its own port serving this checkout's pages (frontend/checks/gateway_cmd.py), and a headless Edge;
optionally sets the spectrum's averaging and cross-spectrum over the REST routes, and the scope's persistence and
triggered average through the page's fields, so that those show in the bar; takes
each plot's picture as a right-click in its left margin would (ScmCapture.take) and writes the PNGs to --out, printing
each bar's lines. Whatever the input hears serves as the signal.

    python info_bar_live_probe.py <repository root> --out FOLDER [--port 8862] [--cdp-port 9322] [--extras]
"""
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

ap = argparse.ArgumentParser()
ap.add_argument("root")
ap.add_argument("--out", required=True)
ap.add_argument("--port", type=int, default=8862)
ap.add_argument("--cdp-port", type=int, default=9322)
ap.add_argument("--extras", action="store_true",
                help="the spectrum's linear averaging of 16 frames and cross-spectrum, the scope's persistence and average")
args = ap.parse_args()
ROOT = Path(args.root).resolve()
sys.path.insert(0, str(ROOT / "frontend" / "checks"))
sys.path.insert(0, str(ROOT / "frontend"))
import page_render_check as prc  # noqa: E402
from scm_client import programs  # noqa: E402
from gateway_cmd import gateway_command  # noqa: E402

PLOTS = [("scope", "scopePlot"), ("spectrum", "specPlot"), ("spectrogram", "sgramPlot")]
TAKE = """(async () => {{ const P = {plot}; P.canvas.scrollIntoView({{block: 'center'}});
  const p = await ScmCapture.take(P.canvas, P.m.l / 2, P.m.t + P.ph / 2);
  return {{url: p.url, lines: p.lines, name: p.name}}; }})()"""


async def run(out):
    base = f"http://127.0.0.1:{args.port}"
    async with ClientSession() as http:
        t0 = time.monotonic()
        while True:
            try:
                targets = await (await http.get(f"http://127.0.0.1:{args.cdp_port}/json/list")).json()
                page = next(t for t in targets if t.get("type") == "page")
                break
            except Exception:
                if time.monotonic() - t0 > 20:
                    raise
                await asyncio.sleep(0.3)
        ws = await http.ws_connect(page["webSocketDebuggerUrl"], max_msg_size=64 * 1024 * 1024)
        cdp = prc.Cdp(ws)
        task = asyncio.create_task(cdp.pump())
        for m in ("Runtime.enable", "Page.enable"):
            await cdp.call(m)
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1400, height=1000, deviceScaleFactor=1, mobile=False)
        await prc.wait_for_page(http, base + "/")
        if args.extras:
            for msg in ({"type": "spectrum", "average": "linear", "length_by": "count", "count": 16},
                        {"type": "spectrum", "cross": "magnitude", "pair": [1, 0]}):
                async with http.post(f"{base}/api/v1/message", data=json.dumps(msg),
                                     headers={"Content-Type": "application/json"}) as r:
                    print(f"  {msg}: {r.status}")
        await cdp.call("Page.navigate", url=base + "/")
        t1 = time.monotonic()
        while not await cdp.js("typeof ScmCapture === 'object' && typeof state === 'object' && !!state && "
                               "!!state.input && !!scopeFrame && !!specFrame"):
            if time.monotonic() - t1 > 30:
                raise TimeoutError("no state and frames within 30 s")
            await asyncio.sleep(0.3)
        if args.extras:  # the scope's persistence and triggered average, through the page's own fields
            await cdp.js("(() => { for (const [id, v] of [['persist', 'records:32'], ['savg', 'linear:count']]) {"
                         " const e = document.getElementById(id); e.value = v; e.dispatchEvent(new Event('change')); }"
                         " return true; })()")
        await asyncio.sleep(4.0)  # a few seconds of spectrogram rows
        for name, plot in PLOTS:
            pic = await cdp.js(TAKE.format(plot=plot))
            path = out / f"live_{name}.png"
            path.write_bytes(base64.b64decode(pic["url"].split(",", 1)[1]))
            print(f"{name}: {pic['name']} -> {path}")
            for ln in pic["lines"]:
                print("    " + ln)
        print("exceptions:", cdp.errors[:3] if cdp.errors else "none")
        await ws.close()
        task.cancel()


def main():
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if programs.engines_running():
        print("an engine runs already: stop it first")
        return 2
    bindir = prc.engine_bin()
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    logs = Path(tempfile.mkdtemp(prefix="scm-infobar-logs-"))
    elog, glog = open(logs / "engine.txt", "w"), open(logs / "gateway.txt", "w")
    eng = subprocess.Popen([str(bindir / programs.ENGINE), "--capture-shared", "--render-shared"], stdout=elog,
                           stderr=subprocess.STDOUT)
    gw = edge = None
    try:
        t0 = time.monotonic()
        while True:
            try:
                prc.Engine("infobar-probe").connect().close()
                break
            except prc.EngineGone:
                if eng.poll() is not None or time.monotonic() - t0 > 10:
                    raise RuntimeError("the engine did not start")
                time.sleep(0.2)
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)], stdout=glog, stderr=subprocess.STDOUT)
        edge = subprocess.Popen([str(prc.EDGE), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                                 "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                                 f"--remote-debugging-port={args.cdp_port}", f"--user-data-dir={profile}",
                                 "--window-size=1400,1000", "about:blank"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        asyncio.run(run(out))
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
            e = prc.Engine("infobar-stop")
            e.connect()
            e.command(prc.L.CMD_SHUTDOWN)
            e.close()
            eng.wait(10)
        except Exception:
            eng.terminate()
        elog.close()
        glog.close()
        prc.stop_edge(profile)
        shutil.rmtree(profile, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
