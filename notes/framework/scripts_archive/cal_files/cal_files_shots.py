"""The Files page's Calibrations and Impedance fixture sets tables rendered (plan Section 97), in the headless Microsoft
Edge of knob_shots.py against a plain file server that answers the page's lists with stand-ins (no gateway, no engine):
one recording, one snapshot, one preset, two calibration files (one in force, its note long), one fixture set and one
file of the user's. It reports whether each table of the data folder fits its panel at 1600 px and at 1280 px and
whether any row is taller than one line, writes a screenshot of the Data folder panel at each width, and writes the
plan's figure (figures/framework_calfiles_page.png: the panel at 1600 px, at twice the pixels). Prints the page's
JavaScript errors (the refused WebSocket connection is expected). The values are stand-ins, not a measurement.

Usage: python cal_files_shots.py <repository root> <out dir>"""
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
T = 1797588000.0  # the stand-in files' times: 2026-12-18 10:00 UTC

LISTING = {"dir": "D:\\measurements", "hdf5": False,
           "snapshots": [{"name": "snap-1", "files": [{"file": "scope.csv", "bytes": 2000000}]}],
           "recordings": [{"name": "rec-1", "running": False, "bytes": 2000000, "streams": [
               {"stream": "input", "phase": "ended", "seconds": 12.5, "sample_rate": 48000, "channels": 2,
                "ended": "complete", "frames_missed": 0, "sidecar": "rec-1_input.json", "wav": True}]}]}
PRESETS = {"items": [{"file": "presets/bench.json", "name": "bench", "note": "E2x2 loopback",
                      "saved_utc": "2026-12-18T10:00:00Z", "source": "preset", "bytes": 3200}]}
DATA = {"folder": "D:\\measurements", "items": [{"file": "files/speech.wav", "bytes": 1900000, "mtime": T}]}
CALS = {"calibrations": [
    {"file": "E2x2 line.json", "name": "E2x2 line", "note": "line inputs at gain 12 o'clock, outputs at 0 dB",
     "created": "2026-12-10 09:00:00", "instruments": "DMM", "bytes": 48200, "mtime": T, "in_force": True},
    {"file": "mic UMM-6.json", "name": "mic UMM-6", "note": "measurement microphone in the calibrator at 94 dB SPL, "
     "its correction file applied, the equaliser within 0.1 dB from 20 Hz to 20 kHz",
     "created": "2026-12-12 14:30:00", "instruments": "calibrator", "bytes": 131000, "mtime": T - 86400,
     "in_force": False}],
    "fixture_sets": [{"file": "fixture 10 ohm.json", "name": "fixture 10 ohm", "comment": "10 ohm reference",
                      "saved_at": T - 3600, "steps": ["thru", "open", "short", "load"], "bytes": 96000,
                      "mtime": T - 3600}]}

FITS_JS = """JSON.stringify(['rec-files', 'snap-files', 'pre-files', 'cal-files', 'set-files', 'data-files'].map(id => {
    const t = document.getElementById(id), box = document.getElementById('files-tables');
    const rows = [...t.querySelectorAll('tr')].slice(1).map(r => Math.round(r.getBoundingClientRect().height));
    return id + ': ' + Math.round(t.getBoundingClientRect().width) + ' px in ' + box.clientWidth + ' px, rows ' +
        rows.join('/') + ' px'; }))"""


async def run():
    async with ks.ClientSession() as http:
        await ks.prc.wait_for_page(http, f"http://127.0.0.1:{ks.PORT}/files")
        cdp, ws, task = await ks.page(http, "/files")
        errors = []

        async def js(code):
            r = await cdp.js("(() => { try { " + code + "; return 'ok'; } catch (e) { return 'error: ' + e; } })()")
            if r != "ok":
                errors.append(r)
            return r

        panel = "(() => { const s = document.getElementById('files-tables').closest('.panel'); " \
                "s.id = s.id || 'files-panel'; return s.id; })()"
        for width, scale in ((1600, 1), (1280, 1), (1600, 2)):
            await cdp.call("Emulation.setDeviceMetricsOverride", width=width, height=1300, deviceScaleFactor=scale,
                           mobile=False)
            await js("refresh()")
            await asyncio.sleep(1.0)
            if scale == 1:
                print(f"{width} px: {json.loads(await cdp.js(FITS_JS))}")
            pid = await cdp.js(panel)
            name = f"files_panel_{width}.png" if scale == 1 else "figure.png"
            await ks.shot(cdp, OUT / name, pid, 2)
            if scale == 2:
                # the panel cut below the last table, the rest of it being empty room
                from PIL import Image
                tall = json.loads(await cdp.js(
                    "JSON.stringify([document.getElementById('files-panel').getBoundingClientRect().top, "
                    "document.getElementById('data-files').getBoundingClientRect().bottom])"))
                im = Image.open(OUT / name)
                keep = min(im.size[1], round((tall[1] - tall[0] + 2 + 12) * scale))
                im.crop((0, 0, im.size[0], keep)).save(REPO / "notes" / "framework" / "figures" /
                                                       "framework_calfiles_page.png")
                print(f"  figure framework_calfiles_page.png: {im.size[0]} x {keep} px")
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1300, deviceScaleFactor=1, mobile=False)
        await js("document.getElementById('cal-files-about').showPopover()")
        await asyncio.sleep(0.3)
        await ks.shot(cdp, OUT / "cal_files_about.png")
        print(f"page errors in the calls: {errors or 'none'}")
        task.cancel()
        await ws.close()


def static_server():
    root = REPO / "frontend" / "web"
    app = web.Application()
    app.router.add_get("/files", lambda r: web.FileResponse(root / "files.html"))
    app.router.add_get("/theme.css", lambda r: web.Response(text="", content_type="text/css"))
    for route, body in (("/api/files", LISTING), ("/api/presets", PRESETS), ("/api/data/files", DATA),
                        ("/api/calibrations", CALS)):
        app.router.add_get(route, lambda r, b=body: web.json_response(b))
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
