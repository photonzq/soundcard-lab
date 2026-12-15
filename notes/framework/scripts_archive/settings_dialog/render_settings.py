"""Pictures of the header's Settings dialog (frontend/web/settings.js; framework_plan.md, Section 78) and of the panels
it took the controls from, for a look by eye. No engine and no gateway run: the pages are served as plain files (the
gateway's /static/ paths mapped onto frontend/web), a headless Edge with a temporary profile loads them, and a stand-in
state is handed to the dialog as the header would hand the gateway's (ScmSettings.state). The pages find no gateway, so
the header says so; the dialog's lost() is replaced by nothing, so that the retries do not switch its lists off.

Pictures: the dialog on the main page with a Windows state (an exclusive input at 96 kHz on a USB interface, the
output shared), the same with a Linux state (cards and PipeWire's default), the dialog on the Lock-in page, and the main
page's side column with the Input, Output and Engine panels open.

    python render_settings.py <repository root> <output folder> [--width 1536 --height 864]
"""
import argparse
import asyncio
import base64
import functools
import http.server
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import aiohttp


def serve(web, port):
    """A plain file server for the pages: / and /<page> give <page>.html, /static/<file> gives the file."""
    class Handler(http.server.SimpleHTTPRequestHandler):
        def translate_path(self, p):
            p = p.split("?")[0]
            if p.startswith("/static/"):
                return str(web / p[len("/static/"):])
            name = p.strip("/") or "index"
            return str(web / f"{name}.html")

        def log_message(self, *a):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), functools.partial(Handler, directory=str(web)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def state(linux):
    """A state message with the fields the dialog reads."""
    if linux:
        card = {"id": "hw:CARD=E2x2,DEV=0", "name": "Topping E2x2, USB Audio", "default": False, "rate": 0,
                "exclusive": True, "rates": [44100, 48000, 88200, 96000, 176400, 192000]}
        pw = {"id": "default", "name": "Default (PipeWire)", "default": True, "rate": 48000, "exclusive": False}
        inp = {"device": card["name"], "device_id": card["id"], "share_mode": "exclusive", "rate": 96000,
               "channels": 2, "format": "int32", "state": "running"}
        out = {"device": pw["name"], "device_id": "default", "share_mode": "shared", "rate": 48000, "channels": 2,
               "format": "float32", "state": "running"}
        return {"type": "state", "platform": "linux", "input": inp, "output": out, "tone": {"on": False},
                "sources": [], "tones": [],
                "devices": {"refreshes": 1, "inputs": [dict(pw, in_use=False), dict(card, in_use=True)],
                            "outputs": [dict(pw, in_use=True), dict(card, in_use=False)]}}
    usb = {"id": "{0.0.1.00000000}.{usb}", "name": "Analog 1/2 (Focusrite USB Audio)", "default": True,
           "rate": 48000, "exclusive": True, "rates": [44100, 48000, 88200, 96000, 176400, 192000]}
    mic = {"id": "{0.0.1.00000000}.{mic}", "name": "Microphone Array (Realtek(R) Audio)", "default": False,
           "rate": 48000, "exclusive": True, "rates": [44100, 48000]}
    spk = {"id": "{0.0.0.00000000}.{spk}", "name": "Speakers (Realtek(R) Audio)", "default": True, "rate": 48000,
           "exclusive": True, "rates": [44100, 48000, 96000]}
    inp = {"device": usb["name"], "device_id": usb["id"], "share_mode": "exclusive", "rate": 96000, "channels": 2,
           "format": "int32", "state": "running", "processing": None}
    out = {"device": spk["name"], "device_id": spk["id"], "share_mode": "shared", "rate": 48000, "channels": 2,
           "format": "float32", "state": "running"}
    return {"type": "state", "platform": "windows", "input": inp, "output": out, "tone": {"on": False},
            "sources": [], "tones": [],
            "devices": {"refreshes": 1, "inputs": [dict(usb, in_use=True), dict(mic, in_use=False)],
                        "outputs": [dict(spk, in_use=True), dict(usb, name="Playback 1/2 (Focusrite USB Audio)",
                                                                 default=False, in_use=False)]}}


class Cdp:
    def __init__(self, ws):
        self.ws, self.next, self.pending, self.errors = ws, 0, {}, []

    async def pump(self):
        async for msg in self.ws:
            m = json.loads(msg.data)
            if "id" in m and m["id"] in self.pending:
                self.pending.pop(m["id"]).set_result(m)
            elif m.get("method") == "Runtime.exceptionThrown":
                self.errors.append(m["params"]["exceptionDetails"].get("exception", {}).get("description", "?"))

    async def call(self, method, **params):
        self.next += 1
        fut = asyncio.get_running_loop().create_future()
        self.pending[self.next] = fut
        await self.ws.send_str(json.dumps({"id": self.next, "method": method, "params": params}))
        r = await asyncio.wait_for(fut, 30)
        if "error" in r:
            raise RuntimeError(f"{method}: {r['error']}")
        return r.get("result", {})

    async def js(self, expr):
        r = await self.call("Runtime.evaluate", expression=expr, returnByValue=True, awaitPromise=True)
        if "exceptionDetails" in r:
            raise RuntimeError(f"{expr[:60]}: {r['exceptionDetails']}")
        return r["result"].get("value")

    async def shot(self, path, clip=None):
        params = {"format": "png"}
        if clip:
            params["clip"] = dict(clip, scale=1)
        r = await self.call("Page.captureScreenshot", **params)
        Path(path).write_bytes(base64.b64decode(r["data"]))
        print("  picture", path)


async def run(port, cdp_port, out):
    async with aiohttp.ClientSession() as http:
        for _ in range(100):
            try:
                async with http.get(f"http://127.0.0.1:{cdp_port}/json") as r:
                    target = next(t for t in await r.json() if t["type"] == "page")
                    break
            except (OSError, aiohttp.ClientError, StopIteration):
                await asyncio.sleep(0.2)
        async with http.ws_connect(target["webSocketDebuggerUrl"], max_msg_size=0) as ws:
            cdp = Cdp(ws)
            pump = asyncio.create_task(cdp.pump())
            await cdp.call("Runtime.enable")
            await cdp.call("Page.enable")

            async def page(path, st, name, panels=False):
                await cdp.call("Page.navigate", url=f"http://127.0.0.1:{port}{path}")
                await asyncio.sleep(2.0)
                await cdp.js("ScmSettings.lost = () => {}")
                await cdp.js(f"ScmSettings.state({json.dumps(st)})")
                if panels:  # the side column with the three panels open
                    await cdp.js("for (const id of ['proc-fold', 'out-fold', 'fold-engine']) "
                                 "document.getElementById(id).open = true; "
                                 "document.getElementById('in-panel').scrollIntoView()")
                    await asyncio.sleep(0.5)
                    r = await cdp.js("(() => { const a = document.querySelector('aside').getBoundingClientRect();"
                                     " return {x: a.left, y: 0, width: a.width, height: innerHeight}; })()")
                    await cdp.shot(out / f"{name}.png", r)
                    return
                await cdp.js("document.getElementById('hdr-settings-open').click()")
                await asyncio.sleep(0.5)
                r = await cdp.js("(() => { const d = document.getElementById('hdr-settings').getBoundingClientRect();"
                                 " return {x: Math.max(0, d.left - 40), y: 0, width: d.width + 48,"
                                 " height: d.bottom + 8}; })()")
                await cdp.shot(out / f"{name}.png", r)
                await cdp.shot(out / f"{name}_whole.png")

            await page("/", state(False), "settings_main_windows")
            await page("/", state(True), "settings_main_linux")
            await page("/lockin", state(False), "settings_lockin_windows")
            await page("/", state(False), "main_side_panels", panels=True)
            pump.cancel()
            if cdp.errors:
                print("page errors:")
                for e in cdp.errors:
                    print("  ", e)
            else:
                print("no page errors")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("repo")
    ap.add_argument("out")
    ap.add_argument("--width", type=int, default=1536)
    ap.add_argument("--height", type=int, default=864)
    a = ap.parse_args()
    root = Path(a.repo).resolve()
    sys.path.insert(0, str(root / "frontend"))
    from scm_client import programs
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    port, cdp_port = 8950, 9350
    srv = serve(root / "frontend" / "web", port)
    profile = Path(tempfile.mkdtemp(prefix="scm-settings-render-"))
    edge = subprocess.Popen([str(programs.browser()), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}",
                             f"--window-size={a.width},{a.height}", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(run(port, cdp_port, out))
    finally:
        edge.terminate()
        time.sleep(1)
        import psutil
        for p in psutil.process_iter(["name", "cmdline"]):
            try:
                if str(profile).lower() in " ".join(p.info["cmdline"] or []).lower():
                    p.kill()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        srv.shutdown()
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    main()
