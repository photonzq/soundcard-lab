"""The Calibration page's file panel with the No calibration button (plan Section 29.10), rendered in the headless
Microsoft Edge and plain file server of knob/knob_shots.py (no gateway, no engine), on ports of its own chosen at
random: the page is given a stand-in state with two saved calibrations, and the panel is measured and shot at window
widths of 1600 and 1100 px. It prints each button's box in the row of the list, Load, Delete and No calibration,
whether the row took a second line, the list's width, and the page's JavaScript errors in the calls (the refused
WebSocket connection is expected).

Usage: python cal_file_panel_shots.py <repository root> <out dir>"""
import asyncio
import json
import random
import sys
from pathlib import Path

sys.argv = [sys.argv[0], sys.argv[1], sys.argv[2]]
sys.path.insert(0, sys.argv[1] + "/notes/framework/scripts_archive/knob")
import knob_shots as ks  # noqa: E402
from aiohttp import web  # noqa: E402

REPO = Path(sys.argv[1])
OUT = Path(sys.argv[2])
ks.PORT = random.randint(20000, 29999)
ks.CDP = random.randint(30000, 39999)  # knob_shots.main moves it on to a free port from here

STATE = {
    "type": "state", "level": "ok", "status": "running",
    "input": {"channels": 2, "volume": {"known": True, "db": 0.0, "mute": False}},
    "output": {"channels": 2, "volume": {"known": True, "db": 0.0, "mute": False}},
    "calibration": {
        "name": "bench", "note": "", "f_cal_hz": 1000, "instruments": "", "files": ["bench", "bench state 2"],
        "unsaved": False, "outputs": [], "inputs": [],
        "compensation": {"on": False, "tolerance_db": 0.1, "loaded": []},
        "volume_ok": True, "volume_message": "", "message": "",
        "messages": {p: {"text": "", "level": "ok", "channel": None}
                     for p in ("file", "outputs", "inputs", "spl", "curves", "compensation")},
        "reading": None, "devices": {}},
}

ROW_JS = """JSON.stringify(['cal-files', 'cal-load', 'cal-delete', 'cal-clear'].map(id => {
    const r = document.getElementById(id).getBoundingClientRect();
    return [id, Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)]; }))"""


async def run():
    async with ks.ClientSession() as http:
        await ks.prc.wait_for_page(http, f"http://127.0.0.1:{ks.PORT}/calibration")
        cdp, ws, task = await ks.page(http, "/calibration")
        errors = []

        async def js(code):
            r = await cdp.js("(() => { try { " + code + "; return 'ok'; } catch (e) { return 'error: ' + e; } })()")
            if r != "ok":
                errors.append(r)
            return r

        pid = await cdp.js("(() => { const s = document.getElementById('cal-files').closest('section'); "
                           "s.id = s.id || 'cal-file-panel'; return s.id; })()")
        for width in (1600, 1100):
            await cdp.call("Emulation.setDeviceMetricsOverride", width=width, height=1000, deviceScaleFactor=1,
                           mobile=False)
            await js(f"state = {json.dumps(STATE)}; render()")
            await asyncio.sleep(0.6)
            row = json.loads(await cdp.js(ROW_JS))
            tops = []  # the lines of the row: tops more than 6 px apart (the list sits 2 px below the buttons)
            for y in sorted(r[2] for r in row):
                if not tops or y - tops[-1] > 6:
                    tops.append(y)
            print(f"window {width} px: " + "; ".join(f"{r[0]} x {r[1]} y {r[2]} {r[3]} x {r[4]}" for r in row))
            print(f"  the row {'takes one line' if len(tops) == 1 else 'wraps onto ' + str(len(tops)) + ' lines'}; "
                  f"list {row[0][3]} px wide; No calibration disabled: "
                  f"{await cdp.js('document.getElementById(' + chr(39) + 'cal-clear' + chr(39) + ').disabled')}")
            await ks.shot(cdp, OUT / f"cal_file_panel_{width}.png", pid, 4)
        print(f"page errors in the calls: {errors or 'none'}")
        task.cancel()
        await ws.close()


def static_server():
    root = REPO / "frontend" / "web"
    app = web.Application()
    app.router.add_get("/calibration", lambda r: web.FileResponse(root / "calibration.html"))
    app.router.add_get("/theme.css", lambda r: web.Response(text="", content_type="text/css"))
    app.router.add_static("/static/", root)
    return app


async def run_static():
    runner = web.AppRunner(static_server())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", ks.PORT).start()
    try:
        await run()
    finally:
        await runner.cleanup()


ks.static_server = static_server
ks.run = run
ks.run_static = run_static

if __name__ == "__main__":
    ks.main()
