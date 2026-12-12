"""Screenshots of the FFT length and window dialog (frontend/web/fftdialog.js) on the main page (spectrum and
spectrogram) and the Generator page (output preview), in a headless Microsoft Edge with a fresh temporary profile. The
pages are served either by the compiled gateway (which attaches to any engine that runs, so only when no other program
runs live tests) or, with "static" in place of the gateway, by a plain file server in this script, with no WebSocket
and so no contact with any engine. Without an engine there is no stream, so the dialog's targets are given
a rate of 48 kHz through their own rate() for the pictures; the buttons and lines are then shown again. Prints each
dialog's basis line and the pages' JavaScript errors. Nothing is played.
Usage: python fft_dialog_shots.py <repository root> <gateway executable | static> <out dir>"""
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
GATEWAY = Path(sys.argv[2])
OUT = Path(sys.argv[3])
sys.path.insert(0, str(REPO / "frontend" / "checks"))
import page_render_check as prc  # noqa: E402
from aiohttp import ClientSession, web  # noqa: E402

PORT, CDP = 8846, 9296


async def shot(cdp, path, element=None):
    """The viewport, or one element's box as a clip of it."""
    params = {"format": "png"}
    if element:
        box = json.loads(await cdp.js(f"JSON.stringify(document.getElementById('{element}').getBoundingClientRect())"))
        params["clip"] = {"x": box["x"], "y": box["y"], "width": box["width"], "height": box["height"], "scale": 1}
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
    for domain in ("Page", "Runtime", "Log"):
        await cdp.call(f"{domain}.enable")
    await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1100, deviceScaleFactor=1, mobile=False)
    await cdp.call("Page.navigate", url=f"http://127.0.0.1:{PORT}{path}")
    await asyncio.sleep(2.5)
    return cdp, ws, task


async def run():
    async with ClientSession() as http:
        await prc.wait_for_page(http, f"http://127.0.0.1:{PORT}/")
        # the main page: the spectrum's dialog, then the spectrogram's
        cdp, ws, task = await page(http, "/")
        await cdp.js("for (const t of Object.values(FFT_TARGETS)) t.rate = () => 48000; "
                     "document.getElementById('fold-spectrum').open = true; "
                     "document.getElementById('fold-spectrogram').open = true; showFftPicks(); true")
        await cdp.js("FftDialog.open(FFT_TARGETS.spectrum, document.getElementById('nfft-pick')); true")
        await asyncio.sleep(0.5)
        print("  spectrum:", await cdp.js("document.getElementById('fft-basis').textContent"))
        print("  spectrum line:", await cdp.js("document.getElementById('spec-res').textContent"))
        await shot(cdp, OUT / "fft_1_main_page.png")
        await shot(cdp, OUT / "fft_2_spectrum_dialog.png", "fft-dialog")
        await cdp.js("FftDialog.open(FFT_TARGETS.spectrogram, document.getElementById('sg-nfft-pick')); true")
        await asyncio.sleep(0.5)
        print("  spectrogram:", await cdp.js("document.getElementById('fft-basis').textContent"))
        await shot(cdp, OUT / "fft_3_spectrogram_dialog.png", "fft-dialog")
        print("  main page JavaScript errors:", cdp.errors or "none")
        task.cancel()
        await ws.close()
        # the Generator page: the preview's dialog
        cdp, ws, task = await page(http, "/generator")
        await cdp.js("PV_FFT.rate = () => 48000; document.getElementById('pv-box').open = true; showPvFft(); "
                     "FftDialog.open(PV_FFT, document.getElementById('pv-nfft-pick')); true")
        await asyncio.sleep(0.5)
        print("  preview:", await cdp.js("document.getElementById('fft-basis').textContent"))
        await shot(cdp, OUT / "fft_4_generator_page.png")
        await shot(cdp, OUT / "fft_5_preview_dialog.png", "fft-dialog")
        print("  generator page JavaScript errors:", cdp.errors or "none")
        task.cancel()
        await ws.close()


def static_server():
    """The pages and their files as the gateway serves them (/, /generator, /static/..., /theme.css), nothing else."""
    root = REPO / "frontend" / "web"
    app = web.Application()
    app.router.add_get("/", lambda r: web.FileResponse(root / "index.html"))
    app.router.add_get("/generator", lambda r: web.FileResponse(root / "generator.html"))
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
    glog = open(OUT / "gateway_fft_shots.txt", "w")
    gw = None if str(GATEWAY) == "static" else subprocess.Popen(
        [str(GATEWAY), "--port", str(PORT), "--web", str(REPO / "frontend" / "web")], stdout=glog,
        stderr=subprocess.STDOUT)
    edge = subprocess.Popen([str(prc.EDGE), "--headless=new", "--disable-gpu", "--no-first-run",
                             "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={CDP}", f"--user-data-dir={profile}", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(run() if gw else run_static())
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        prc.stop_edge(profile)  # the launcher hands over to a browser process of its own
        if gw:
            gw.terminate()
            try:
                gw.wait(5)
            except subprocess.TimeoutExpired:
                gw.kill()
        glog.close()
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    main()
