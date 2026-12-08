"""Renders the Files page in a headless Edge (fresh profile) against the gateway's real file routes, with a gateway
object whose loop is not started (no engine), a temporary data folder holding a stand-in recording, and two
snapshots of a synthetic sine; saves a screenshot. Nothing is recorded or played.

    python render_files_page.py <repository root> <output png>"""
import asyncio
import base64
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from aiohttp import ClientSession, WSMsgType, web

ROOT = Path(sys.argv[1])
OUT = Path(sys.argv[2])
FRONTEND = ROOT / "frontend"
sys.path.insert(0, str(FRONTEND / "checks"))
sys.path.insert(0, str(FRONTEND))
import gateway  # noqa: E402
from files_check import fake_recording  # noqa: E402
from page_render_check import EDGE, Cdp  # noqa: E402
from scm_client.processing import Scope, Spectrum  # noqa: E402

RATE = 48000


async def main():
    tmp = Path(tempfile.mkdtemp(prefix="scm-files-render-"))
    gw = gateway.Gateway(30.0)
    gw.recordings.cfg["dir"] = str(tmp)
    t = np.arange(RATE) / RATE
    x = np.stack([0.5 * np.sin(2 * np.pi * 1000 * t), 0.1 * np.sin(2 * np.pi * 3000 * t)], axis=1).astype(np.float32)
    gw.scope = Scope(RATE, 2)
    gw.scope.feed(0, x, [(0, len(x), True)])
    gw.scope.trace(1000)
    gw.spectrum = Spectrum(RATE, 2)
    gw.spectrum.feed(0, x, [(0, len(x), True)])
    fake_recording(tmp, "rec-20261208-101500", frames=480000)
    await gw.files.handle({"action": "snapshot"})
    await gw.files.handle({"action": "options", "autosave": False})
    await gw.files.handle({"action": "snapshot"})

    async def ws_handler(request):
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        await ws.send_str(gw._state_message())
        async for msg in ws:
            if msg.type == WSMsgType.TEXT:
                m = json.loads(msg.data)
                if m.get("type") == "files":
                    await gw.files.handle(m)
                    await ws.send_str(gw._state_message())
        return ws

    async def theme(request):
        a = gw.accent
        return web.Response(text=f":root {{ --accent: {a['Accent']}; --accent-dark1: {a['AccentDark1']}; "
                                 f"--accent-dark2: {a['AccentDark2']}; }}", content_type="text/css")

    app = web.Application()
    gw.files.add_routes(app, FRONTEND / "web")
    app.router.add_get("/theme.css", theme)
    app.router.add_get("/favicon.ico", lambda r: web.Response(status=204))
    app.router.add_get("/ws", ws_handler)
    app.router.add_static("/static/", FRONTEND / "web")
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", 28770).start()
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    edge = subprocess.Popen([str(EDGE), "--headless=new", "--disable-gpu", "--no-first-run", "--disable-extensions",
                             "--mute-audio", "--remote-debugging-port=29336", f"--user-data-dir={profile}",
                             "--window-size=1400,900", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        async with ClientSession() as http:
            for _ in range(60):
                try:
                    targets = await (await http.get("http://127.0.0.1:29336/json/list")).json()
                    target = next(t for t in targets if t.get("type") == "page")
                    break
                except (OSError, StopIteration, ValueError):
                    await asyncio.sleep(0.3)
            ws = await http.ws_connect(target["webSocketDebuggerUrl"], max_msg_size=64 * 1024 * 1024)
            cdp = Cdp(ws)
            task = asyncio.create_task(cdp.pump())
            await cdp.call("Runtime.enable")
            await cdp.call("Log.enable")
            await cdp.call("Page.enable")
            await cdp.call("Emulation.setDeviceMetricsOverride", width=1400, height=900, deviceScaleFactor=1, mobile=False)
            await cdp.call("Page.navigate", url="http://127.0.0.1:28770/files")
            await asyncio.sleep(2.0)
            await cdp.js("document.getElementById('rec-box').open = true; document.getElementById('snap-opts').open = true;")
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
        shutil.rmtree(tmp, ignore_errors=True)


asyncio.run(main())
