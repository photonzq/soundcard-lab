"""The screenshots and an exported picture of the manual's Chapter 8 (the Lock-in page), taken live from the computer's
own input in a headless Microsoft Edge with a fresh temporary profile, in the light theme (choices M6c and M12a).

It starts an engine and a gateway of their own instance of the program (--instance, 7 by default, so that the gateway
serves this engine alone and no other session's gateway finds it), with both streams in shared mode, so that other
programs keep the devices, and the gateway on 127.0.0.1 alone, on a free port, without mDNS, as ch05_screenshots.py
does. Then:
- the main page plays tone 1 at the frequency and peak level given (1000 Hz at -30 dBFS by default) through the
  computer's own speaker;
- the Lock-in page measures the output-to-input offset with Measure in its folded box (a noise burst of 0.5 s at
  -20 dBFS on all outputs, the defaults, correlated with input 1), again up to three times in all while the room leaves
  the peak below twice the next;
- it sets demodulator 1 on input 1 and demodulator 2 on input 2 (on input 1 at the second harmonic when there is one
  input), both on generator tone 1 with four poles of 0.1 s, and demodulator 3 on input 1 at the second harmonic with
  Ratio to 1; the strip chart and the X-Y plot draw demodulators 1 and 2, over a Time span of 10 s;
- Auto phase on demodulator 1, and then --run seconds for the plots to fill;
and saves:
- ch08_page.png, the page;
- ch08_demods.png, the Demodulators panel with its readout table;
- ch08_strip.png, the strip chart with its statistics;
- ch08_export_strip.png, the strip chart's picture as a right-click exports it (capture.js, ScmCapture.take);
- ch08_demod_panel.png, the side bar's Demodulator panel with demodulator 1 chosen;
- ch08_offset.png, the Output-to-input offset box unfolded after the measurement.
At the end it stops the output (POST /stop, as the header's Stop output does), Edge, the gateway and the engine (the
SHUTDOWN command), and prints the page's JavaScript errors, the offset's lines, the replies and the tables' text.

Usage: python ch08_screenshots.py <repository root> <release folder (bin/, web/)> <out folder>
       [--instance 7] [--freq 1000] [--level -30] [--width 1600] [--height 1000] [--scale 2] [--run 14]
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
ap.add_argument("--run", type=float, default=14.0, help="seconds after Auto phase before the pictures, so that the "
                "strip chart's 10 s and the X-Y plot's persistence of 10 s hold only outputs after it")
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
BY_ID = "document.getElementById"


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


async def until(cdp, expr, timeout, what):
    t0 = time.monotonic()
    while not await cdp.js(expr):
        if time.monotonic() - t0 > timeout:
            raise TimeoutError(what)
        await asyncio.sleep(0.3)


async def text(cdp, element_id):
    return await cdp.js(f"({BY_ID}('{element_id}').innerText || '').replace(/[ \\t]+/g, ' ').trim()")


async def shot(cdp, name, element=None):
    """The viewport, or the box of the element that the JavaScript expression `element` gives, as a PNG in OUT."""
    params = {"format": "png"}
    if element:
        box = json.loads(await cdp.js(
            f"(() => {{ const r = ({element}).getBoundingClientRect(); "
            f"return JSON.stringify({{x: r.x + scrollX, y: r.y + scrollY, w: r.width, h: r.height}}); }})()"))
        params["clip"] = {"x": box["x"], "y": box["y"], "width": box["w"], "height": box["h"], "scale": 1}
        params["captureBeyondViewport"] = True
    r = await cdp.call("Page.captureScreenshot", **params)
    (OUT / name).write_bytes(base64.b64decode(r["data"]))
    print(f"  saved {name}")


async def export(cdp, canvas, name):
    """The picture that a right-click on the plot `canvas` exports; the Lock-in page's plots have no cursor."""
    pic = json.loads(await cdp.js(
        f"ScmCapture.take({BY_ID}('{canvas}'), 2, 2).then(p => "
        f"JSON.stringify({{url: p.url, lines: p.lines, name: p.name}}))"))
    (OUT / name).write_bytes(base64.b64decode(pic["url"].split(",", 1)[1]))
    print(f"  saved {name} (the page would name it {pic['name']}); its bar:")
    for line in pic["lines"]:
        print(f"    {line}")


async def set_demod(cdp, j, channel, harmonic, ratio):
    """Demodulator j + 1 on input `channel`, generator tone 1, harmonic `harmonic`, four poles of 0.1 s, ratio to
    demodulator ratio + 1 (-1: none), then Set demodulator."""
    await cdp.js(f"{SET}('li-demod', '{j}')")
    await asyncio.sleep(0.4)
    for field, value in (("li-input", "single"), ("li-a", str(channel)), ("li-ref", "generator"), ("li-refn", "1"),
                         ("li-harm", str(harmonic)), ("li-phase", "0"), ("li-poles", "4"), ("li-tau", "0.1"),
                         ("li-ratio", str(ratio))):
        await cdp.js(f"{SET}('{field}', '{value}')")
    await cdp.js(f"{BY_ID}('li-set').click()")
    await asyncio.sleep(1.0)
    print(f"  demodulator {j + 1} set; reply: {await text(cdp, 'li-msg') or '(none)'}")


async def measure_offset(cdp):
    await cdp.js(f"{BY_ID}('li-d-box').open = true; true")
    await cdp.js(f"{SET}('li-d-in', '1')")
    for attempt in range(1, 4):
        await cdp.js(f"{BY_ID}('li-d-measure').click()")
        await asyncio.sleep(1.0)
        t0 = time.monotonic()
        while time.monotonic() - t0 < 15:
            stat, msg = await text(cdp, "li-d-stat"), await text(cdp, "li-d-msg")
            if stat.startswith("measured") or "not accepted" in msg or "refused" in msg:
                break
            await asyncio.sleep(0.4)
        print(f"  Measure {attempt}: {stat or '(no status)'} | {msg or '(no message)'}")
        if stat.startswith("measured"):
            return True
        await asyncio.sleep(1.0)
    return False


async def run(gw_port, cdp_port):
    async with ClientSession() as http:
        await prc.wait_for_page(http, f"http://127.0.0.1:{gw_port}/")
        cdp, ws, task = await connect(http, cdp_port)
        await metrics(cdp, ARGS.height)
        await cdp.call("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": "light"}])
        # the main page plays tone 1
        await cdp.call("Page.navigate", url=f"http://127.0.0.1:{gw_port}/")
        await until(cdp, "!!(typeof state !== 'undefined' && state && specFrame)", 30, "no main page state")
        await cdp.js(f"{SET}('freq', '{ARGS.freq:g}')")
        await cdp.js(f"{SET}('level', '{ARGS.level:g}')")
        await cdp.js(f"{BY_ID}('tone-toggle').click()")
        await asyncio.sleep(1.5)
        print("  tone on:", await text(cdp, "tone-state"))
        try:
            await cdp.call("Page.navigate", url=f"http://127.0.0.1:{gw_port}/lockin")
            await until(cdp, "!!(typeof lastState !== 'undefined' && lastState && typeof cfg !== 'undefined' && cfg)",
                        30, "no Lock-in page state")
            await asyncio.sleep(1.0)
            inputs = json.loads(await cdp.js(
                f"JSON.stringify(Array.from({BY_ID}('li-a').options).map(o => o.value))"))
            print("  inputs offered:", inputs)
            if not await measure_offset(cdp):
                print("  the offset was not measured: the generator references will read 'offset not set'")
            print("  offset:", await text(cdp, "li-d-sum"), "|", await text(cdp, "li-d-loop"))
            await cdp.js(f"{SET}('li-span', '10')")
            await set_demod(cdp, 0, 1, 1, -1)
            if "2" in inputs:
                await set_demod(cdp, 1, 2, 1, -1)
            else:
                await set_demod(cdp, 1, 1, 2, -1)
            await set_demod(cdp, 2, 1, 2, 0)
            await cdp.js(f"(() => {{ const b = {BY_ID}('li-show-d3'); if (b.checked) b.click(); return b.checked; }})()")
            await asyncio.sleep(2.0)
            await cdp.js(f"{SET}('li-demod', '0')")
            await asyncio.sleep(0.4)
            before = await cdp.js(f"{BY_ID}('li-phase').value")
            await cdp.js(f"{BY_ID}('li-auto').click()")
            await asyncio.sleep(3.0)
            after = await cdp.js(f"{BY_ID}('li-phase').value")
            reply = await text(cdp, "li-msg")
            print(f"  Auto phase on demodulator 1: phase offset {before} -> {after}; reply: {reply or '(none)'}")
            await asyncio.sleep(ARGS.run)
            print("  heading:", await text(cdp, "li-info"))
            print("  readout table:\n   ", (await text(cdp, "li-read")).replace("\n", "\n    "))
            print("  statistics:\n   ", (await text(cdp, "li-stats")).replace("\n", "\n    "))
            await shot(cdp, "ch08_page.png")
            await shot(cdp, "ch08_demods.png", f"{BY_ID}('li-read').closest('.panel')")
            await shot(cdp, "ch08_strip.png", f"{BY_ID}('li-strip').closest('.panel')")
            await export(cdp, "li-strip", "ch08_export_strip.png")
            await metrics(cdp, 2400)  # tall enough that the side bar shows each panel whole
            await asyncio.sleep(1.5)
            await shot(cdp, "ch08_demod_panel.png", f"{BY_ID}('li-demod').closest('.panel')")
            await shot(cdp, "ch08_offset.png", f"{BY_ID}('li-d-box').closest('.panel')")
            print("  As set:", await text(cdp, "li-filter-info"))
        finally:
            r = await cdp.js("fetch('/stop', {method: 'POST', headers: {'Content-Type': 'application/json'}, "
                             "body: '{}'}).then(r => r.json()).then(j => j.message)")
            print("  output stopped:", r)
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
