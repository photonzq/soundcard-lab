"""Screenshots of the FRA page's SNR panel (framework_plan.md, Section 45) and its information bubble, from the pages
served statically (no engine, no gateway), in a headless Microsoft Edge with a fresh temporary profile. The page is
given a made-up stepped result of 20 points, 100 Hz to 10 kHz, with an SNR row, through its own showResult;
the SNR panel is also shown folded with its minimize button.
Usage: python fra_snr_shots.py <repository root> <out dir>"""
import asyncio
import math
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession, web

REPO = Path(sys.argv[1])
OUT = Path(sys.argv[2])
sys.path.insert(0, str(REPO / "frontend" / "checks"))
import page_render_check as prc  # noqa: E402

WEB = REPO / "frontend" / "web"
PORT, CDP = 8853, 9303


def app():
    a = web.Application()

    async def page(_):
        return web.FileResponse(WEB / "fra.html")

    async def static(request):
        path = (WEB / request.match_info["name"]).resolve()
        if WEB.resolve() not in path.parents or not path.is_file():
            raise web.HTTPNotFound()
        return web.FileResponse(path)

    a.router.add_get("/fra", page)
    a.router.add_get("/static/{name:.+}", static)
    return a


def result():
    freqs = [100 * 100 ** (k / 19) for k in range(20)]
    gain = [-0.2 - 3 * (f / 8000) ** 4 / (1 + (f / 8000) ** 4) for f in freqs]
    # hum and the room at the low end, a falling response at the top
    snr = [round(58 - 18 * math.exp(-(math.log10(f) - 2) * 3) - 10 * (f / 10000) ** 2, 2) for f in freqs]
    rows = [freqs, gain, [0.0] * 20, [None] * 20, [None] * 20, [None] * 20, [None] * 20, [None] * 20, [None] * 20,
            [None] * 20, snr]
    return {"type": "fra_result", "run": 3, "method": "stepped", "output": 0, "response": 0, "reference": -1,
            "normalized": False, "level_dbfs": -24, "settle_ms": 70, "dwell_ms": 240, "sample_rate": 48000,
            "rows": rows}


async def run():
    runner = web.AppRunner(app())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", PORT).start()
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
        await cdp.call("Page.enable")
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1500, height=1100, deviceScaleFactor=2, mobile=False)
        await cdp.call("Page.navigate", url=f"http://127.0.0.1:{PORT}/fra")
        await asyncio.sleep(2.5)
        import json
        print("page errors before:", await cdp.js("window.__errs || null"))
        await cdp.js(f"showResult({json.dumps(result())}); true")
        await asyncio.sleep(0.8)
        shown = await cdp.js("!document.getElementById('fra-snr-panel').hidden")
        print("SNR panel shown:", shown)
        await cdp.shot(OUT / "fra_snr_page.png")
        # the Distortion and Coherence panels hidden for this result; the SNR panel folded with its minimize button
        await cdp.js("document.getElementById('fra-snr-min').click(); true")
        await asyncio.sleep(0.4)
        print("SNR panel folded:", await cdp.js("document.getElementById('fra-snr-panel').classList.contains('minimized')"))
        await cdp.shot(OUT / "fra_snr_folded.png")
        await cdp.js("document.getElementById('fra-snr-min').click(); true")
        await asyncio.sleep(0.4)
        await cdp.js("document.getElementById('fra-snr-help-i').click(); true")
        await asyncio.sleep(0.6)
        box = await cdp.js("(function(){const p=document.getElementById('fra-snr-help'); const r=p.getBoundingClientRect();"
                           " return [r.left, r.top, r.width, r.height, p.scrollHeight, p.clientHeight];})()")
        print("bubble box (left, top, width, height, scrollHeight, clientHeight):", box)
        await cdp.shot(OUT / "fra_snr_bubble.png")
        # the bubble scrolled to its end, to read the last methods
        await cdp.js("const p=document.getElementById('fra-snr-help'); p.scrollTop=p.scrollHeight; true")
        await asyncio.sleep(0.3)
        await cdp.shot(OUT / "fra_snr_bubble_end.png")
        task.cancel()
        await ws.close()
    await runner.cleanup()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-"))
    edge = subprocess.Popen([str(prc.EDGE), "--headless=new", "--disable-gpu", "--no-first-run",
                             "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={CDP}", f"--user-data-dir={profile}", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(run())
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    main()
