"""Screenshots of the frequency and level knob (frontend/web/knob.js) on the main page (the tone generator's frequency
and level), the Generator page (the tone dialog's frequency and level) and the Lock-in page (the demodulator's
frequency, beside the fast demodulator's and the PLL's fields), in a headless Microsoft Edge with a fresh temporary
profile. The pages are served by a plain file server in this script, with no WebSocket and so no gateway and no
engine; the targets' largest value is set to 23999.999 Hz (a 48 kHz stream) for the pictures. Prints each dialog's
digits and note, and the pages' JavaScript errors (the refused WebSocket connection is expected).

Usage: python knob_shots.py <repository root> <out dir>"""
import asyncio
import base64
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(sys.argv[1])
OUT = Path(sys.argv[2])
sys.path.insert(0, str(REPO / "frontend" / "checks"))
import page_render_check as prc  # noqa: E402
from aiohttp import ClientSession, web  # noqa: E402

PORT, CDP = 8847, 9297


async def shot(cdp, path, element=None, pad=0):
    params = {"format": "png"}
    if element:
        box = json.loads(await cdp.js(f"JSON.stringify(document.getElementById('{element}').getBoundingClientRect())"))
        params["clip"] = {"x": max(0, box["x"] - pad), "y": max(0, box["y"] - pad), "width": box["width"] + 2 * pad,
                          "height": box["height"] + 2 * pad, "scale": 1}
    r = await cdp.call("Page.captureScreenshot", **params)
    Path(path).write_bytes(base64.b64decode(r["data"]))
    print(f"  screenshot {path}")


async def page(http, path):
    t0 = time.monotonic()
    while True:
        try:
            targets = await (await http.get(f"http://127.0.0.1:{CDP}/json/list")).json()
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
    await cdp.call("Network.setCacheDisabled", cacheDisabled=True)  # a fresh profile's disk cache failed reads at times
    await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1100, deviceScaleFactor=1, mobile=False)
    await cdp.call("Page.navigate", url=f"http://127.0.0.1:{PORT}{path}")
    await asyncio.sleep(2.5)
    return cdp, ws, task


async def said(cdp, what):
    d = await cdp.js("document.getElementById('knob-digits').textContent + ' ' + "
                     "document.getElementById('knob-unit').textContent + ' | ' + "
                     "document.getElementById('knob-step').textContent + ' | ' + "
                     "document.getElementById('knob-note').textContent")
    print(f"  {what}: {d}")


async def run():
    async with ClientSession() as http:
        await prc.wait_for_page(http, f"http://127.0.0.1:{PORT}/")
        cdp, ws, task = await page(http, "/")
        await cdp.js("document.getElementById('fold-tone').open = true; KNOB_TONE.max = () => 23999.999; "
                     "Knob.open(KNOB_TONE, document.getElementById('freq-knob')); true")
        await asyncio.sleep(0.4)
        await said(cdp, "main page, frequency")
        await shot(cdp, OUT / "knob_1_main_page.png")
        await shot(cdp, OUT / "knob_2_main_frequency.png", "knob-dialog", 4)
        await cdp.js("Knob.open(KNOB_TONE_LEVEL, document.getElementById('level-knob')); Knob.choose(-1); true")
        await asyncio.sleep(0.4)
        await said(cdp, "main page, level in dBFS")
        await shot(cdp, OUT / "knob_3a_main_level_db.png", "knob-dialog", 4)
        await cdp.js("const f = document.getElementById('knob-form'); f.value = '1'; "
                     "f.dispatchEvent(new Event('change')); true")
        await asyncio.sleep(0.4)
        await said(cdp, "main page, level")
        await shot(cdp, OUT / "knob_3_main_level.png", "knob-dialog", 4)
        print("  main page JavaScript errors:", cdp.errors or "none")
        task.cancel()
        await ws.close()

        cdp, ws, task = await page(http, "/generator")
        await cdp.js("document.getElementById('tone-dialog').show(); KNOB_TONE.max = () => 23999.999; "
                     "Knob.open(KNOB_TONE, document.getElementById('t-freq-knob')); true")
        await asyncio.sleep(0.4)
        await said(cdp, "generator, frequency")
        await shot(cdp, OUT / "knob_4_generator_page.png")
        await cdp.js("Knob.open(KNOB_LEVELS['t-level'], document.getElementById('t-level-knob')); true")
        await asyncio.sleep(0.4)
        await said(cdp, "generator, level")
        await shot(cdp, OUT / "knob_5_generator_level.png")
        print("  generator page JavaScript errors:", cdp.errors or "none")
        task.cancel()
        await ws.close()

        cdp, ws, task = await page(http, "/lockin")
        await cdp.js("for (const t of Object.values(KNOB_LI)) t.max = () => 23999.999; "
                     "Knob.open(KNOB_LI.demod, document.getElementById('li-freq-knob')); Knob.choose(-1); true")
        await asyncio.sleep(0.4)
        await said(cdp, "lock-in, demodulator")
        await shot(cdp, OUT / "knob_6_lockin_page.png")
        await shot(cdp, OUT / "knob_7_lockin_dialog.png", "knob-dialog", 4)
        print("  lock-in page JavaScript errors:", cdp.errors or "none")
        task.cancel()
        await ws.close()


def static_server():
    root = REPO / "frontend" / "web"
    app = web.Application()
    app.router.add_get("/", lambda r: web.FileResponse(root / "index.html"))
    app.router.add_get("/generator", lambda r: web.FileResponse(root / "generator.html"))
    app.router.add_get("/lockin", lambda r: web.FileResponse(root / "lockin.html"))
    app.router.add_get("/theme.css", lambda r: web.Response(text="", content_type="text/css"))
    app.router.add_static("/static/", root)
    return app


async def run_static():
    runner = web.AppRunner(static_server())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", PORT).start()
    try:
        await run()
    finally:
        await runner.cleanup()


def main():
    global CDP
    CDP = prc.free_port(CDP)  # never a browser left from an earlier run
    OUT.mkdir(parents=True, exist_ok=True)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-"))
    edge = subprocess.Popen([str(prc.EDGE), "--headless=new", "--disable-gpu", "--no-first-run",
                             "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={CDP}", f"--user-data-dir={profile}", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(run_static())
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        prc.stop_edge(profile)  # the launcher hands over to a browser process of its own
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    main()
