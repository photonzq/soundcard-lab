"""The Calibration page's averaged reading and DMM fields in V pp rendered (plan Section 95), in the headless Microsoft
Edge and plain file server of knob_shots.py (no gateway, no engine): the page is given a stand-in state with two
outputs and two inputs and a reading of input 2; then a value is typed into an output's DMM (V rms) field and into an
input's Amplitude (V pp) field, each filling the other, and an averaged reading arrives. Before and after, it records
every element's box in the page and reports the elements that moved or changed size: none may. It measures whether the
Outputs and Inputs tables fit their panels at 1600 px and at 1280 px (the narrow layout under 1300 px), writes
screenshots of the two panels and of the side column's top, and writes the plan's figure
(figures/framework_cal_average_page.png: the two panels and the Input reading panel at twice the pixels). Prints
the page's JavaScript errors (the refused WebSocket connection is expected). The values are stand-ins, not a
measurement.

Usage: python cal_average_shots.py <repository root> <out dir>"""
import asyncio
import json
import sys
from pathlib import Path

sys.argv = [sys.argv[0], sys.argv[1], sys.argv[2]]
sys.path.insert(0, sys.argv[1] + "/notes/framework/scripts_archive/knob")
import knob_shots as ks  # noqa: E402
from aiohttp import web  # noqa: E402

REPO = Path(sys.argv[1])
OUT = Path(sys.argv[2])

READING = {"input": 1, "freq_hz": 1000.0, "level_dbfs": -12.5, "x_rms_fs": 0.1678, "f1_hz": 1000.0, "thdn_db": -90.0,
           "clipped": False, "averages": 1, "at": "12:00:00"}
STATE = {
    "type": "state", "level": "ok", "status": "running",
    "input": {"channels": 2, "volume": {"known": True, "db": 0.0, "mute": False}},
    "output": {"channels": 2, "volume": {"known": True, "db": 0.0, "mute": False}},
    "tone": {"on": True, "channels": 1, "applied_dbfs": -10},
    "calibration": {
        "name": "bench", "note": "", "f_cal_hz": 1000, "instruments": "DMM", "files": ["bench"], "unsaved": False,
        "outputs": [{"channel": 0, "k_v_per_fs": 1.5}],
        "inputs": [{"channel": 0, "k_v_per_fs": 2.0, "fs_spl_db": None, "curve": None}],
        "compensation": {"on": False, "tolerance_db": 0.1, "loaded": []},
        "volume_ok": True, "volume_message": "", "message": "",
        "messages": {p: {"text": "", "level": "ok", "channel": None}
                     for p in ("file", "outputs", "inputs", "spl", "curves", "compensation")},
        "reading": READING, "devices": {}},
}
AVERAGED = dict(READING, level_dbfs=-12.5013, x_rms_fs=0.167776, averages=10)
REPLY = "input 2: -12.501 dBFS at 1000.00 Hz, rms 0.167776 FS, the mean of 10 readings of 1 s"

BOXES_JS = """JSON.stringify([...document.querySelectorAll('main *')]
    .filter(e => e.getClientRects().length && !e.closest('.cal-thumb > *'))
    .map(e => { const r = e.getBoundingClientRect();
                return [e.id || e.tagName + ':' + (e.className || ''), Math.round(r.x * 2) / 2, Math.round(r.y * 2) / 2,
                        Math.round(r.width * 2) / 2, Math.round(r.height * 2) / 2]; }))"""
FITS_JS = """JSON.stringify(['cal-outputs', 'cal-inputs'].map(id => {
    const box = document.getElementById(id).closest('.cal-tables');
    return id + ': table ' + box.scrollWidth + ' px in ' + box.clientWidth + ' px'; }))"""
TYPE_JS = """(() => { const set = (id, v) => { const e = document.getElementById(id); e.value = v;
    e.dispatchEvent(new Event('input', {bubbles: true})); };
    set('cal-out-v-0', '0.5'); set('cal-in-vpp-1', '1');
    return [document.getElementById('cal-out-vpp-0').value, document.getElementById('cal-in-v-1').value].join(' | '); })()"""


def compose(parts, out):
    """The panels stacked, left-aligned, on white with a small gap: the plan's figure of the page."""
    from PIL import Image
    ims = [Image.open(p).convert("RGB") for p in parts]
    gap = 16
    w = max(i.width for i in ims)
    h = sum(i.height for i in ims) + gap * (len(ims) - 1)
    sheet = Image.new("RGB", (w, h), "white")
    y = 0
    for i in ims:
        sheet.paste(i, (0, y))
        y += i.height + gap
    sheet.save(out)
    print(f"  figure {out.name}: {w} x {h} px")


def moved(a, b):
    if len(a) != len(b):
        return [f"element count {len(a)} -> {len(b)}"]
    return [f"{x[0]}: {x[1:]} -> {y[1:]}" for x, y in zip(a, b) if x[1:] != y[1:]]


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

        for width in (1600, 1280):
            await cdp.call("Emulation.setDeviceMetricsOverride", width=width, height=1100, deviceScaleFactor=1,
                           mobile=False)
            await js(f"state = {json.dumps(STATE)}; render()")
            await asyncio.sleep(0.5)
            before = json.loads(await cdp.js(BOXES_JS))
            typed = await cdp.js(TYPE_JS)
            avg = dict(STATE, calibration=dict(STATE["calibration"], reading=AVERAGED, messages=dict(
                STATE["calibration"]["messages"], inputs={"text": REPLY, "level": "ok", "channel": 1})))
            await js(f"document.getElementById('cal-avg').value = '10'; state = {json.dumps(avg)}; render()")
            await asyncio.sleep(0.5)
            after = json.loads(await cdp.js(BOXES_JS))
            title = await cdp.js("document.getElementById('cal-in-read-1').title")
            print(f"{width} px: typed 0.5 V rms on output 1 and 1 V pp on input 2 -> {typed}")
            print(f"{width} px: reading's title: {title}")
            print(f"{width} px: elements that moved: {moved(before, after) or 'none'}")
            print(f"{width} px: {json.loads(await cdp.js(FITS_JS))}")
            for tid, name in (("cal-outputs", "outputs"), ("cal-inputs", "inputs")):
                pid = await cdp.js(f"(() => {{ const s = document.getElementById('{tid}').closest('section'); "
                                   f"s.id = s.id || 'cal-{name}-panel'; return s.id; }})()")
                await ks.shot(cdp, OUT / f"cal_{name}_{width}.png", pid, 4)
            aside = await cdp.js("(() => { const s = document.getElementById('cal-avg').closest('section'); "
                                 "s.id = s.id || 'cal-read-panel'; return s.id; })()")
            await ks.shot(cdp, OUT / f"cal_read_panel_{width}.png", aside, 4)
            await js("document.getElementById('cal-read-about').showPopover()")
            await asyncio.sleep(0.3)
            await ks.shot(cdp, OUT / f"cal_read_about_{width}.png")
            await js("document.getElementById('cal-read-about').hidePopover()")
        # The plan's figure: the Outputs and Inputs panels and the Input reading panel at 1600 px, rendered at twice
        # the pixels, after the values above were typed and the averaged reading arrived
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1100, deviceScaleFactor=2, mobile=False)
        await js(f"state = {json.dumps(avg)}; render()")
        await asyncio.sleep(0.5)
        parts = []
        for pid, name in (("cal-outputs-panel", "outputs"), ("cal-inputs-panel", "inputs"), ("cal-read-panel", "read")):
            parts.append(OUT / f"cal_fig_{name}.png")
            await ks.shot(cdp, parts[-1], pid, 4)
        compose(parts, REPO / "notes" / "framework" / "figures" / "framework_cal_average_page.png")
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
