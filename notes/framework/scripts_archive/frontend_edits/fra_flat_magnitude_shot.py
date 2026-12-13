"""The FRA page's magnitude plot with the range a flat interface needs, rendered in the headless Microsoft Edge of
knob_shots.py with the pages served as files (no gateway, no engine): a stand-in stepped-sine result of 31 points from
20 Hz to 20 kHz whose gain stays within +-0.03 dB (a slow tilt and a ripple), given to the page's showResult, then the
magnitude panel's screenshot. Prints the page's errors in the call.

Usage: python fra_flat_magnitude_shot.py <repository root> <out dir>"""
import asyncio
import json
import math
import sys
from pathlib import Path

sys.argv = [sys.argv[0], sys.argv[1], sys.argv[2]]
sys.path.insert(0, sys.argv[1] + "/notes/framework/scripts_archive/knob")
import knob_shots as ks  # noqa: E402
from aiohttp import web  # noqa: E402

REPO = Path(sys.argv[1])
OUT = Path(sys.argv[2])

F = [20 * 1000 ** (k / 30) for k in range(31)]
GAIN = [0.02 * math.log10(f / 1000) / 1.7 + 0.008 * math.sin(k) for k, f in enumerate(F)]
PHASE = [-0.5 * math.log10(f / 1000) for f in F]
RESULT = {"type": "fra_result", "run": 1, "method": "stepped", "output": 0, "response": 0, "reference": -1,
          "normalized": True, "level_dbfs": -20, "settle_ms": 70, "dwell_ms": 240, "sample_rate": 48000,
          "filtered": False, "rows": [F, GAIN, PHASE] + [[None] * len(F)] * 7}


async def run():
    async with ks.ClientSession() as http:
        await ks.prc.wait_for_page(http, f"http://127.0.0.1:{ks.PORT}/fra")
        cdp, ws, task = await ks.page(http, "/fra")
        said = await cdp.js(f"(() => {{ try {{ showResult({json.dumps(RESULT)}); return 'ok'; }} "
                            f"catch (e) {{ return 'error: ' + e; }} }})()")
        print(f"result given to the page: {said}; gain {min(GAIN):.4f} to {max(GAIN):.4f} dB")
        await asyncio.sleep(0.8)
        box = await cdp.js("(() => { const c = document.getElementById('fra-magnitude'); const s = c.closest('section') "
                           "|| c.parentElement; s.id = s.id || 'fra-mag-panel-shot'; return s.id; })()")
        await ks.shot(cdp, OUT / "fra_flat_magnitude.png", box, 2)
        task.cancel()
        await ws.close()


def static_server():
    root = REPO / "frontend" / "web"
    app = web.Application()
    app.router.add_get("/fra", lambda r: web.FileResponse(root / "fra.html"))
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
