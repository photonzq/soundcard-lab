"""Screenshots of the Record panel's recording on a trigger (recording.md, Section 7.10; interfaces.md, Section 15.6) on
the Files page, in a headless Microsoft Edge with a fresh temporary profile. The pages are served by a plain file server
in this script; a stand-in WebSocket, put into the page before its scripts run, hands the panel a state message with
the panel's own trigger, one event's least size and an armed recorder: waiting for a trigger, then during its third
event with the bar at 0.3. No gateway and no engine are used. Prints the panel's texts and the page's JavaScript
errors.

Usage: python record_trigger_shots.py <repository root> <out dir>"""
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

PORT, CDP = 8849, 9299

# Every WebSocket the page opens is a stand-in that never connects; the state goes to each through its onmessage.
FAKE_SOCKET = """
window.__sockets = [];
class FakeSocket {
    constructor(url) { this.url = url; this.readyState = 1; window.__sockets.push(this);
                       setTimeout(() => this.onopen && this.onopen(), 0); }
    send() {}
    close() {}
}
FakeSocket.OPEN = 1;
window.WebSocket = FakeSocket;
"""

TRIGGER = {"type": "edge", "channel": 1, "slope": "falling", "level": 0.25, "hysteresis": 0.01, "low": -0.5, "high": 0.5,
           "window_when": "exit", "pulse_condition": "shorter", "pulse_negative": False, "width_min": 0.001,
           "width_max": 0.002, "gen_tone": 0, "gen_phase_deg": 0}


def state(trigger_row):
    rec = {"settings": {"streams": "input,output", "seconds": None, "pre": 2, "post": 10, "dir": "C:\\data",
                        "export": "none", "limit_gb": None, "trigger": TRIGGER, "trigger_own": True},
           "default_dir": "C:\\data", "pre_max_s": 10.6, "hdf5": True, "message": "", "level": "ok",
           "export_message": "", "export_level": "ok", "starting": [], "finished": [], "exports": {},
           "estimate": {"bytes_per_s": 774400, "event_bytes": 774400 * 12, "streams": {}, "free_bytes": 1.2e11,
                        "free_seconds": 1.2e11 / 774400, "seconds": None, "bytes": None, "limit_seconds": None,
                        "file_limit_bytes": None, "file_system": "NTFS"},
           "running": [{"pid": 4242, "name": "hits", "alive": True,
                        "streams": [{"file": "hits-20261217-142305-3_input", "frames_missed": 0, "seconds": 4.2}]
                        if trigger_row.get("event") else [],
                        "trigger": trigger_row}]}
    return {"type": "state", "record": rec}


WAITING = {"mode": "repeat", "state": "armed", "armed": True, "trigger_on": True, "events": 2, "event": None,
           "bursts": None, "event_seconds": None, "progress": None, "post_seconds": 10, "pre_seconds": 2,
           "finished": [], "ended": None}
EVENT = dict(WAITING, state="recording", event=3, bursts=2, event_seconds=4.2, progress=0.3)


async def shot(cdp, path, element):
    box = json.loads(await cdp.js(f"JSON.stringify(document.getElementById('{element}').getBoundingClientRect())"))
    r = await cdp.call("Page.captureScreenshot", format="png",
                       clip={"x": box["x"], "y": box["y"], "width": box["width"], "height": box["height"], "scale": 1})
    Path(path).write_bytes(base64.b64decode(r["data"]))
    print(f"  screenshot {path}")


async def deliver(cdp, msg):
    await cdp.js("window.__sockets.forEach(s => { try { s.onmessage && s.onmessage({data: " +
                 json.dumps(json.dumps(msg)) + "}); } catch (e) { console.log('socket ' + e); } }); 1")
    await asyncio.sleep(0.4)


async def run():
    async with ClientSession() as http:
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
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1300, deviceScaleFactor=1, mobile=False)
        await cdp.call("Page.addScriptToEvaluateOnNewDocument", source=FAKE_SOCKET)
        await cdp.call("Page.navigate", url=f"http://127.0.0.1:{PORT}/files")
        await asyncio.sleep(2.5)
        await cdp.js("document.getElementById('rec-box').open = false; "
                     "document.getElementById('rec-trig-box').open = true; 1")
        await deliver(cdp, state(WAITING))
        await shot(cdp, OUT / "record_trigger_waiting.png", "rec-panel")
        print("  running:", await cdp.js("document.getElementById('rec-running').innerText"))
        print("  summary:", await cdp.js("document.getElementById('rec-trig-sum').innerText"))
        await deliver(cdp, state(EVENT))
        await shot(cdp, OUT / "record_trigger_event.png", "rec-panel")
        print("  running:", await cdp.js("document.getElementById('rec-running').innerText"))
        print("  bar value:", await cdp.js("document.querySelector('#rec-running progress').value"))
        for e in cdp.errors if hasattr(cdp, "errors") else []:
            print("  page error:", e)
        task.cancel()
        await ws.close()


def static_server():
    root = REPO / "frontend" / "web"
    app = web.Application()
    app.router.add_get("/files", lambda r: web.FileResponse(root / "files.html"))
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
    CDP = prc.free_port(CDP)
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
        prc.stop_edge(profile)
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    main()
