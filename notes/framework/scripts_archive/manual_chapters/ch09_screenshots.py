"""The screenshots and an exported picture of the manual's Chapter 9 (the FRA page), taken live through the computer's
own speaker and microphone in a headless Microsoft Edge with a fresh temporary profile, in the light theme (choices
M6c and M12a).

It starts an engine and a gateway of their own instance of the program (--instance, 7 by default, so that the gateway
serves this engine alone and no other session's gateway finds it), with both streams in shared mode, so that other
programs keep the devices, and the gateway on 127.0.0.1 alone, on a free port, without mDNS, as ch08_screenshots.py
does. The browser's profile is new, so that the measurements list starts empty. Then, on the FRA page with its
defaults (output 1, input 1, 100 Hz to 10 kHz, -24 dBFS):
- a stepped sine of 20 points with one input, Normalize at 1 kHz ticked, its first run aligning itself;
- an impulse run with the logarithmic sweep of 2 s and its default gate;
and saves:
- ch09_impulse.png, the Impulse response panel with the gate, the impulse measurement picked;
- ch09_gate.png, the Impulse gate panel of the side column;
- ch09_page.png, the page with both measurements shown, the stepped one picked last;
- ch09_setup.png, the Measurement setup panel (the impulse method chosen, as the second run left it);
- ch09_list.png, the Measurements panel with its two rows;
- ch09_export_magnitude.png, the Magnitude plot's picture as a right-click exports it (ScmCapture.take);
- ch09_fit.png, the Curve fit dialog after Fit with its defaults on the stepped measurement.
At the end it stops the output (POST /stop, as the header's Stop output does), Edge, the gateway and the engine (the
SHUTDOWN command), and prints the page's JavaScript errors, the lines and the texts it read.

Usage: python ch09_screenshots.py <repository root> <release folder (bin/, web/)> <out folder>
       [--instance 7] [--width 1600] [--height 1000] [--scale 2]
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
ap.add_argument("--width", type=int, default=1600)
ap.add_argument("--height", type=int, default=1000)
ap.add_argument("--scale", type=float, default=2.0)
ARGS = ap.parse_args()
REPO, RELEASE, OUT = Path(ARGS.repo), Path(ARGS.release), Path(ARGS.out)
sys.path.insert(0, str(REPO / "frontend" / "checks"))
sys.path.insert(0, str(REPO / "frontend"))
import page_render_check as prc  # noqa: E402
from aiohttp import ClientSession  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client import programs  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402

# Sets a control's value and sends a change event that bubbles: the FRA page sends its settings to the gateway from
# the form's change listener (fra.js, sendSettings), and a field whose change the gateway never received is set back to
# the gateway's value at its next state message (ScmFollow). page_render_check.py's SET sends a change event that does
# not bubble, which the Lock-in page's own listeners take but the FRA page's form does not.
SET = """(function (id, value) { const el = document.getElementById(id); el.value = value;
  el.dispatchEvent(new Event('change', {bubbles: true})); return el.value; })"""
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
    return await cdp.js(f"(({BY_ID}('{element_id}') || {{}}).innerText || '').replace(/[ \\t]+/g, ' ').trim()")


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
    """The picture that a right-click on the plot `canvas` exports."""
    pic = json.loads(await cdp.js(
        f"ScmCapture.take({BY_ID}('{canvas}'), 2, 2).then(p => "
        f"JSON.stringify({{url: p.url, lines: p.lines, name: p.name}}))"))
    (OUT / name).write_bytes(base64.b64decode(pic["url"].split(",", 1)[1]))
    print(f"  saved {name} (the page would name it {pic['name']}); its bar:")
    for line in pic["lines"]:
        print(f"    {line}")


async def run_and_wait(cdp, timeout):
    """Run, then wait until the page's status reports this run complete, failed or cancelled."""
    meth = await cdp.js(f"{BY_ID}('fra-method').value")
    stim = await cdp.js(f"{BY_ID}('fra-excitation').value")
    print(f"  Run with the method {meth!r}, the stimulus {stim!r}")
    r0 = await cdp.js("status.run")
    await cdp.js(f"{BY_ID}('fra-start').click()")
    t0 = time.monotonic()
    while True:
        st = json.loads(await cdp.js("JSON.stringify(status)"))
        if st.get("run", 0) > r0 and st.get("phase") in ("complete", "failed", "cancelled"):
            break
        if time.monotonic() - t0 > timeout:
            raise TimeoutError(f"run did not end: {st}")
        await asyncio.sleep(0.5)
    await asyncio.sleep(2.0)  # the result, the history entry and the gateway's analyses arrive after the status
    print(f"  run {st.get('run')}: {st.get('phase')}; message: {await text(cdp, 'fra-message') or '(none)'}")
    print(f"  result: {await text(cdp, 'fra-result-info')}")
    return st


async def run(gw_port, cdp_port):
    async with ClientSession() as http:
        await prc.wait_for_page(http, f"http://127.0.0.1:{gw_port}/")
        cdp, ws, task = await connect(http, cdp_port)
        await metrics(cdp, ARGS.height)
        await cdp.call("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": "light"}])
        await cdp.call("Page.navigate", url=f"http://127.0.0.1:{gw_port}/fra")
        await until(cdp, "typeof status !== 'undefined' && typeof FraHistory !== 'undefined'", 30, "no FRA page")
        await until(cdp, f"(({BY_ID}('fra-devices') || {{}}).innerText || '').includes('Hz')", 30, "no streams line")
        await asyncio.sleep(1.0)
        print("  streams:", await text(cdp, "fra-devices"))
        try:
            # the stepped sine with the page's defaults and Normalize at 1 kHz ticked
            await cdp.js(f"{SET}('fra-method', 'stepped')")
            await cdp.js(f"{SET}('fra-mode', 'single')")
            await cdp.js(f"(() => {{ const b = {BY_ID}('fra-normalize'); if (!b.checked) b.click(); "
                         f"return b.checked; }})()")
            await asyncio.sleep(0.5)
            await run_and_wait(cdp, 90)
            print("  delay kept:", await text(cdp, "fra-align-text"))
            # the impulse method with the logarithmic sweep and the default gate
            await cdp.js(f"{SET}('fra-method', 'impulse')")
            await cdp.js(f"{SET}('fra-excitation', '0')")
            await asyncio.sleep(1.5)  # the gateway's echo of the settings, which the field then keeps
            await run_and_wait(cdp, 90)
            await asyncio.sleep(1.5)
            print("  impulse:", await text(cdp, "fra-impulse-info"))
            print("  gate:", await text(cdp, "fra-gate-message"))
            await shot(cdp, "ch09_impulse.png", f"{BY_ID}('fra-impulse-panel')")
            await metrics(cdp, 2400)  # tall enough that the side column shows each panel whole
            await asyncio.sleep(1.5)
            await shot(cdp, "ch09_gate.png", f"{BY_ID}('fra-gate-panel')")
            await metrics(cdp, ARGS.height)
            await asyncio.sleep(1.0)
            # both measurements shown, the stepped one picked last
            rows = json.loads(await cdp.js(
                "JSON.stringify(Array.from(document.querySelectorAll('.fra-hist-row')).map(b => "
                "({id: b.dataset.id, text: b.innerText.replace(/\\s+/g, ' ').trim(), "
                "shown: b.getAttribute('aria-pressed')})))"))
            print("  list:", rows)
            if len(rows) >= 2:
                await cdp.js(f"document.querySelectorAll('.fra-hist-row')[{len(rows) - 1}].click()")
                await asyncio.sleep(2.0)
            print("  result:", await text(cdp, "fra-result-info"))
            print("  magnitude:", await text(cdp, "fra-magnitude-cursor") or "(no cursor line)")
            await shot(cdp, "ch09_page.png")
            await export(cdp, "fra-magnitude", "ch09_export_magnitude.png")
            await metrics(cdp, 2400)
            await asyncio.sleep(1.5)
            await shot(cdp, "ch09_setup.png", f"{BY_ID}('fra-form').closest('.panel')")
            await shot(cdp, "ch09_list.png", f"{BY_ID}('fra-history-panel')")
            # the curve fit of the stepped measurement with the dialog's defaults
            await cdp.js(f"{BY_ID}('fra-hist-fit').click()")
            await until(cdp, f"!!{BY_ID}('fra-fit-dialog') && {BY_ID}('fra-fit-dialog').open", 10, "no fit dialog")
            await asyncio.sleep(1.0)
            print("  fit of:", await text(cdp, "fra-fit-of"))
            await cdp.js(f"{BY_ID}('fra-fit-go').click()")
            t0 = time.monotonic()
            while time.monotonic() - t0 < 120:
                st = await text(cdp, "fra-fit-status")
                if st.startswith("Good fit") or st.startswith("No good fit") or "refused" in st or "failed" in st:
                    break
                await asyncio.sleep(0.5)
            await asyncio.sleep(1.5)
            print("  fit:", await text(cdp, "fra-fit-status"))
            print("  table:\n   ", (await text(cdp, "fra-fit-table")).replace("\n", "\n    "))
            await shot(cdp, "ch09_fit.png", f"{BY_ID}('fra-fit-dialog')")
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
