"""Renders the Record panel alone in a headless Edge (fresh profile) against a stand-in gateway that sends one state
with running and finished recordings; saves a screenshot with the settings box open. No engine, nothing recorded.

    python render_record_panel.py <repository root> <output png>"""
import asyncio
import base64
import json
import subprocess
import sys
import tempfile
import shutil
from pathlib import Path

from aiohttp import ClientSession, web

ROOT = Path(sys.argv[1])
OUT = Path(sys.argv[2])
WEB = ROOT / "frontend" / "web"
sys.path.insert(0, str(ROOT / "frontend" / "checks"))
sys.path.insert(0, str(ROOT / "frontend"))
from page_render_check import EDGE, Cdp  # noqa: E402
from scm_client.accent import read_accent  # noqa: E402

PAGE = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><link rel="stylesheet" href="/theme.css">
<link rel="stylesheet" href="/static/style.css"></head><body><main><aside style="width: 320px">
<div class="panel" id="rec-panel"></div></aside></main><script src="/static/record.js"></script></body></html>"""
STATE = {"type": "state", "record": {
    "settings": {"streams": "input,output", "seconds": None, "pre": 2.0, "dir": "C:\\Users\\me\\soundcard-recordings"},
    "running": [{"pid": 4242, "name": "rec-20261208-101500", "dir": "", "alive": True, "streams": [
        {"file": "rec-20261208-101500_input", "frames": 1468800, "seconds": 30.6, "frames_missed": 0, "queue_seconds": 0.03,
         "ended": None, "error": None},
        {"file": "rec-20261208-101500_output", "frames": 1468800, "seconds": 30.6, "frames_missed": 0,
         "queue_seconds": 0.0, "ended": None, "error": None}]},
        {"pid": 99, "name": "rec-20261207-221000", "dir": "", "alive": False, "streams": []}],
    "starting": [],
    "finished": [{"file": "take-1_input.json", "name": "take-1", "stream": "input", "device": "Microphone",
                  "started_utc": "", "sample_rate": 48000, "channels": 2, "frames": 480000, "seconds": 10.0,
                  "frames_missed": 0, "ended": "complete", "error": None, "exported": None, "exporting": False},
                 {"file": "take-0_input.json", "name": "take-0", "stream": "input", "device": "Microphone",
                  "started_utc": "", "sample_rate": 48000, "channels": 2, "frames": 240000, "seconds": 5.0,
                  "frames_missed": 12, "ended": "stopped", "error": None, "exported": "take-0_input.wav",
                  "exporting": False}],
    "message": "Recording rec-20261208-101500 (process 4242) to C:\\Users\\me\\soundcard-recordings.", "level": "ok",
    "default_dir": ""}}


async def main():
    accent = read_accent()

    async def page(request):
        return web.Response(text=PAGE, content_type="text/html")

    async def theme(request):
        return web.Response(text=f":root {{ --accent: {accent['Accent']}; --accent-dark1: {accent['AccentDark1']}; "
                                 f"--accent-dark2: {accent['AccentDark2']}; }}", content_type="text/css")

    async def ws_handler(request):
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        await ws.send_str(json.dumps(STATE))
        async for _ in ws:
            pass
        return ws

    app = web.Application()
    app.router.add_get("/", page)
    app.router.add_get("/theme.css", theme)
    app.router.add_get("/favicon.ico", lambda r: web.Response(status=204))
    app.router.add_get("/ws", ws_handler)
    app.router.add_static("/static/", WEB)
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", 28769).start()
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    edge = subprocess.Popen([str(EDGE), "--headless=new", "--disable-gpu", "--no-first-run", "--disable-extensions",
                             "--mute-audio", "--remote-debugging-port=29335", f"--user-data-dir={profile}",
                             "--window-size=400,900", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        async with ClientSession() as http:
            for _ in range(60):
                try:
                    targets = await (await http.get("http://127.0.0.1:29335/json/list")).json()
                    target = next(t for t in targets if t.get("type") == "page")
                    break
                except (OSError, StopIteration, ValueError):
                    await asyncio.sleep(0.3)
            ws = await http.ws_connect(target["webSocketDebuggerUrl"], max_msg_size=64 * 1024 * 1024)
            cdp = Cdp(ws)
            task = asyncio.create_task(cdp.pump())
            await cdp.call("Runtime.enable")
            await cdp.call("Page.enable")
            await cdp.call("Emulation.setDeviceMetricsOverride", width=400, height=900, deviceScaleFactor=1, mobile=False)
            await cdp.call("Page.navigate", url="http://127.0.0.1:28769/")
            await asyncio.sleep(1.5)
            await cdp.js("document.getElementById('rec-box').open = true; document.getElementById('rec-done-box').open = true;")
            await asyncio.sleep(0.3)
            r = await cdp.call("Page.captureScreenshot", format="png")
            OUT.write_bytes(base64.b64decode(r["data"]))
            print("errors:", cdp.errors or "none")
            task.cancel()
            await ws.close()
    finally:
        edge.terminate()
        edge.wait(10)
        shutil.rmtree(profile, ignore_errors=True)
        await runner.cleanup()


asyncio.run(main())
