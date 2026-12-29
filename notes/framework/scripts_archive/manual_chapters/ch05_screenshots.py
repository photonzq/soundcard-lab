"""The screenshots and exported pictures of the manual's Chapter 5 (the main page), taken live from the computer's own
input in a headless Microsoft Edge with a fresh temporary profile, in the light theme (choices M6c and M12a).

It starts an engine and a gateway of their own instance of the program (--instance, 7 by default, so that the gateway
serves this engine alone and no other session's gateway finds it), with both streams in shared mode, so that other
programs keep the devices, and the gateway on 127.0.0.1 alone, on a free port, without mDNS. The page then gets:
- the vertical range Auto and an average of 16 FFT frames (Linear, FFT frames);
- the tone generator at the frequency and peak level given (1000 Hz at -30 dBFS by default), locked to a spectrum bin
  and played only while the pictures that need it are taken, after --settle seconds of input alone;
- the input's clipped-sample count cleared just before the pictures, since a loud sound in the room can clip the
  microphone (the run prints what clipped since);
and these pictures are saved:
- ch05_page.png, the page as it opens with the tone playing;
- ch05_scope.png, ch05_spectrum.png and ch05_spectrogram.png, the three plot panels;
- ch05_measurements.png and ch05_tone.png, the Measurements and tone panels unfolded;
- ch05_export_spectrum.png, ch05_export_scope.png and ch05_export_spectrogram.png, the pictures that a right-click on
  a plot exports (capture.js, ScmCapture.take, which returns the PNG with its text), the scope's with the cursor.
At the end it stops the tone, Edge, the gateway and the engine (the SHUTDOWN command), and prints the page's
JavaScript errors and the measurement tables' text.

Usage: python ch05_screenshots.py <repository root> <release folder (bin/, web/)> <out folder>
       [--instance 7] [--freq 1000] [--level -30] [--width 1600] [--height 1000] [--scale 2] [--settle 7]
"""
import argparse
import asyncio
import base64
import json
import random
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("repo")
ap.add_argument("release")
ap.add_argument("out")
ap.add_argument("--instance", type=int, default=7)
ap.add_argument("--freq", type=float, default=1000.0)
ap.add_argument("--level", type=float, default=-30.0)
ap.add_argument("--width", type=int, default=1600)
ap.add_argument("--height", type=int, default=1000)
ap.add_argument("--scale", type=float, default=2.0)
ap.add_argument("--settle", type=float, default=7.0, help="seconds of input before the tone, so that the spectrogram's "
                "10 s of history are full when the pictures are taken: the room first, then the tone")
ARGS = ap.parse_args()
REPO, RELEASE, OUT = Path(ARGS.repo), Path(ARGS.release), Path(ARGS.out)
sys.path.insert(0, str(REPO / "frontend" / "checks"))
sys.path.insert(0, str(REPO / "frontend"))
import page_render_check as prc  # noqa: E402
from aiohttp import ClientSession  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client import programs  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402

SET = prc.SET  # sets a control's value and sends its change event


async def connect(http, cdp_port):
    t0 = time.monotonic()
    while True:
        try:
            targets = await (await http.get(f"http://127.0.0.1:{cdp_port}/json/list")).json()
            tgt = next(t for t in targets if t.get("type") == "page")
            break
        except Exception:
            if time.monotonic() - t0 > 20:
                raise
            await asyncio.sleep(0.3)
    ws = await http.ws_connect(tgt["webSocketDebuggerUrl"], max_msg_size=0)
    cdp = prc.Cdp(ws)
    task = asyncio.create_task(cdp.pump())
    for domain in ("Page", "Runtime", "Log", "Network"):
        await cdp.call(f"{domain}.enable")
    return cdp, ws, task


async def metrics(cdp, height):
    await cdp.call("Emulation.setDeviceMetricsOverride", width=ARGS.width, height=height,
                   deviceScaleFactor=ARGS.scale, mobile=False)


async def shot(cdp, name, element=None):
    """The viewport, or one element's box, as a PNG in OUT."""
    params = {"format": "png"}
    if element:
        box = json.loads(await cdp.js(
            f"(() => {{ const r = document.getElementById('{element}').getBoundingClientRect(); "
            f"return JSON.stringify({{x: r.x + scrollX, y: r.y + scrollY, w: r.width, h: r.height}}); }})()"))
        params["clip"] = {"x": box["x"], "y": box["y"], "width": box["w"], "height": box["h"], "scale": 1}
        params["captureBeyondViewport"] = True
    r = await cdp.call("Page.captureScreenshot", **params)
    (OUT / name).write_bytes(base64.b64decode(r["data"]))
    print(f"  saved {name}")


async def export(cdp, canvas, name, cursor):
    """The picture that a right-click on the plot `canvas` exports: with the cursor at the plot area's centre, after a
    pointer move there, or without it (a right-click in the top-left margin)."""
    where = "[2, 2]"
    if cursor:
        c = json.loads(await cdp.js(
            f"(() => {{ const cv = document.getElementById('{canvas}'); const P = ScmCapture.plots().find(p => "
            f"p.canvas === cv); const r = cv.getBoundingClientRect(); const x = P.m.l + P.pw / 2, y = P.m.t + "
            f"P.ph / 2; return JSON.stringify({{x, y, vx: r.x + x, vy: r.y + y}}); }})()"))
        await cdp.call("Input.dispatchMouseEvent", type="mouseMoved", x=c["vx"], y=c["vy"])
        await asyncio.sleep(0.6)
        where = f"[{c['x']}, {c['y']}]"
    pic = json.loads(await cdp.js(
        f"ScmCapture.take(document.getElementById('{canvas}'), ...{where}).then(p => "
        f"JSON.stringify({{url: p.url, lines: p.lines, name: p.name}}))"))
    (OUT / name).write_bytes(base64.b64decode(pic["url"].split(",", 1)[1]))
    print(f"  saved {name} (the page would name it {pic['name']}); its bar:")
    for line in pic["lines"]:
        print(f"    {line}")


async def run(gw_port, cdp_port):
    async with ClientSession() as http:
        await prc.wait_for_page(http, f"http://127.0.0.1:{gw_port}/")
        cdp, ws, task = await connect(http, cdp_port)
        await metrics(cdp, ARGS.height)
        await cdp.call("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": "light"}])
        await cdp.call("Page.navigate", url=f"http://127.0.0.1:{gw_port}/")
        t0 = time.monotonic()
        while not await cdp.js("!!(typeof state !== 'undefined' && state && specFrame && scopeFrame)"):
            if time.monotonic() - t0 > 30:
                raise TimeoutError("no state or frames from the gateway")
            await asyncio.sleep(0.3)
        await cdp.js(f"{SET}('vrange', 'auto')")
        await cdp.js(f"{SET}('avg', 'linear:count')")
        await cdp.js(f"{SET}('avg-count', '16')")
        await cdp.js(f"{SET}('freq', '{ARGS.freq:g}')")
        await cdp.js(f"{SET}('level', '{ARGS.level:g}')")
        await cdp.js("(() => { const b = document.getElementById('tone-lock-bin'); if (!b.checked) b.click(); "
                     "return b.checked; })()")
        await asyncio.sleep(ARGS.settle)
        print("  tone on")
        await cdp.js("document.getElementById('tone-toggle').click()")
        await asyncio.sleep(1.5)
        await cdp.js("document.getElementById('avg-restart').click()")
        await asyncio.sleep(2.5)
        # a loud sound in the room can clip the microphone: the counts start again before the pictures, as the
        # Input panel's Clear does, and the clipping since is printed
        await cdp.js("(() => { const b = document.getElementById('input-clips-clear'); if (!b.disabled) b.click(); "
                     "return true; })()")
        await asyncio.sleep(1.0)
        print("  tone state:", await cdp.js("document.getElementById('tone-state').textContent"))
        print("  input clipping since the clear:", await cdp.js(
            "document.getElementById('input-clips-clear').parentElement.textContent.replace(/\\s+/g, ' ').trim()"))
        await shot(cdp, "ch05_page.png")
        for panel in ("scope", "spectrum", "spectrogram"):
            await shot(cdp, f"ch05_{panel}.png", f"{panel}-panel")
        await export(cdp, "spectrum", "ch05_export_spectrum.png", cursor=False)
        await export(cdp, "scope", "ch05_export_scope.png", cursor=True)
        await export(cdp, "spectrogram", "ch05_export_spectrogram.png", cursor=False)
        await metrics(cdp, 2400)  # tall enough that the side column shows each unfolded panel whole
        await cdp.js("document.getElementById('fold-measure').open = true; "
                     "document.getElementById('fold-measure').scrollIntoView(); true")
        await asyncio.sleep(1.5)
        await shot(cdp, "ch05_measurements.png", "fold-measure")
        print("  measurements:", await cdp.js("document.getElementById('fold-measure').innerText"))
        await cdp.js("document.getElementById('fold-tone').open = true; "
                     "document.getElementById('fold-tone').scrollIntoView(); true")
        await asyncio.sleep(0.8)
        await shot(cdp, "ch05_tone.png", "fold-tone")
        await cdp.js("document.getElementById('tone-toggle').click()")
        print("  tone off")
        await asyncio.sleep(0.8)
        print("  JavaScript errors:", cdp.errors or "none")
        task.cancel()
        await ws.close()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    bindir = RELEASE / "bin"
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-"))
    logs = Path(tempfile.mkdtemp(prefix="scm-shots-logs-"))
    elog, glog = open(logs / "engine.txt", "w"), open(logs / "gateway.txt", "w")
    inst = str(ARGS.instance)
    eng = subprocess.Popen([str(bindir / "engine.exe"), "--instance", inst, "--capture-shared", "--render-shared"],
                           stdout=elog, stderr=subprocess.STDOUT)
    gw = edge = None
    try:
        t0 = time.monotonic()
        while True:
            try:
                Engine("manual-shots-probe", instance=ARGS.instance).connect().close()
                break
            except EngineGone:
                if eng.poll() is not None or time.monotonic() - t0 > 15:
                    raise RuntimeError("the engine did not start")
                time.sleep(0.2)
        gw_port = prc.free_port(random.randint(20000, 40000))
        gw = subprocess.Popen([str(bindir / "gateway.exe"), "--instance", inst, "--local-only", "--port", str(gw_port),
                               "--port-tries", "1", "--no-mdns"], stdout=glog, stderr=subprocess.STDOUT)
        cdp_port = prc.free_port(random.randint(40001, 60000))
        edge = subprocess.Popen([str(prc.EDGE), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                                 "--no-first-run", "--no-default-browser-check", "--disable-extensions",
                                 "--mute-audio", f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}",
                                 f"--window-size={ARGS.width},{ARGS.height}", "about:blank"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(f"  engine and gateway of instance {inst}; gateway on 127.0.0.1:{gw_port}")
        asyncio.run(run(gw_port, cdp_port))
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
            e = Engine("manual-shots-stop", instance=ARGS.instance).connect()
            e.command(L.CMD_SHUTDOWN)
            e.close()
            eng.wait(10)
        except Exception:
            eng.terminate()
        elog.close()
        glog.close()
        time.sleep(0.5)
        prc.stop_edge(profile)
        shutil.rmtree(profile, ignore_errors=True)
        print(f"  engine exit {eng.poll()}, gateway exit {gw.poll() if gw else None}; logs in {logs}")


if __name__ == "__main__":
    main()
