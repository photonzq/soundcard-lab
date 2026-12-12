"""Screenshots of the clipping displays against a stand-in gateway (no engine, nothing played), in a headless
Microsoft Edge with a fresh profile: the Generator page's sum strip while the output's clipped samples rise (the
limiter's symbol in the error colour, no count) and the main page's input panel with levels and 7 clipped samples on
their own line with the × (interfaces.md, Sections 8 and 25.5). The stand-in serves the real pages and sends the state
of generator_render_check.py, with the counts changed between two states. Prints the console's errors and the sizes and
places of the new elements, and saves the screenshots and crops of them. Arguments: the repository root, the folder
for the pictures.

    python clip_shots.py <repository root> <out dir>"""
import asyncio
import copy
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession, web

ROOT = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve()
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT / "frontend"))
sys.path.insert(0, str(ROOT / "frontend" / "checks"))
import generator_render_check as grc  # noqa: E402
from page_render_check import EDGE, Cdp, free_port, stop_edge  # noqa: E402
from scm_client import programs  # noqa: E402
from scm_client.accent import read_accent  # noqa: E402

WEB = ROOT / "frontend" / "web"
PORT, CDP = free_port(8891), free_port(9391)
OPEN = set()  # the WebSockets open to the pages


def states():
    base = json.loads(grc.state_message())
    base["input"]["levels"] = [{"peak": 1.0, "rms": 0.45}, {"peak": 0.31, "rms": 0.12}]
    # the main page's own fields, as frontend/checks/page_logic_check.js gives them
    base["scope"] = {"span": 0.01, "mode": "auto", "level": 0, "channel": 0, "slope": "rising", "position": 0.1,
                     "holdoff": 0, "pixels": 1200, "type": "edge", "hysteresis": 0, "low": -0.5, "high": 0.5,
                     "window_when": "exit", "pulse_negative": False, "pulse_condition": "shorter", "width_min": 0.001,
                     "width_max": 0.002, "gen_tone": 0, "gen_phase_deg": 0, "delta": 0, "run_state": "running"}
    base["spectrum"] = {"nfft": 8192, "window": "flattop", "overlap": 0.5, "average": "linear", "length_by": "unbounded",
                        "count": 100, "seconds": 1, "cross": "off", "pair": [0, 1], "bin_hz": 5.859375, "target": 0,
                        "hold": False, "complete": False}
    base["spectrogram"] = {"nfft": 2048, "window": "hann", "overlap": 0.75, "channel": 0, "bin_hz": 23.4375,
                           "bins": 1025, "row_interval_s": 512 / 48000, "rows_averaged": 1}
    base["measure"] = {"f_lo": 20, "f_hi": 20000, "harmonics": 9}
    first, second = copy.deepcopy(base), copy.deepcopy(base)
    first["output"]["counters"]["clipped_samples"] = 0
    second["output"]["counters"]["clipped_samples"] = 12
    for s in (first, second):
        s["input"]["counters"]["clipped_samples"] = 7
    return json.dumps(first), json.dumps(second)


def make_app():
    accent = read_accent()
    first, second = states()

    async def page(name):
        async def h(request):
            return web.FileResponse(WEB / name)
        return h

    async def theme(request):
        css = (":root {\n" f"    --accent: {accent['Accent']};\n" f"    --accent-dark1: {accent['AccentDark1']};\n"
               f"    --accent-dark2: {accent['AccentDark2']};\n" "}\n")
        return web.Response(text=css, content_type="text/css")

    async def ws_handler(request):
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        OPEN.add(ws)
        await ws.send_str(first)
        await asyncio.sleep(0.4)
        await ws.send_str(second)
        async for _ in ws:
            pass
        OPEN.discard(ws)
        return ws

    return page, theme, ws_handler


async def build_app():
    page, theme, ws_handler = make_app()
    app = web.Application()
    app.router.add_get("/", await page("index.html"))
    app.router.add_get("/generator", await page("generator.html"))
    app.router.add_get("/theme.css", theme)
    app.router.add_get("/favicon.ico", lambda request: web.Response(status=204))
    app.router.add_get("/ws", ws_handler)
    app.router.add_static("/static/", WEB)
    return app


GEN = """(function () {
  const s = document.querySelector('#diagram .sum-block'), l = s.querySelector('.lim-sign');
  const r = s.getBoundingClientRect(), q = l.getBoundingClientRect();
  return {cls: l.getAttribute('class'), color: getComputedStyle(l).color, title: s.title, text: s.innerText,
          strip: [r.left, r.top, r.width, r.height], lim: [q.left, q.top, q.width, q.height]};
})()"""

MAIN = """(function () {
  const p = document.getElementById('input-clips'), b = document.getElementById('input-clips-clear');
  const t = document.getElementById('input-clips-text'), lv = document.getElementById('input-levels');
  const r = p.getBoundingClientRect(), q = b.getBoundingClientRect(), v = lv.getBoundingClientRect();
  const panel = p.closest('.panel').getBoundingClientRect();
  return {text: t.textContent, cls: t.className, color: getComputedStyle(t).color, disabled: b.disabled,
          line: [r.left, r.top, r.width, r.height], button: [q.left, q.top, q.width, q.height],
          levelsBottom: v.bottom, panelRight: panel.right, levels: lv.innerText.slice(0, 120)};
})()"""


async def shoot(http, cdp, path, js, name, crop):
    await cdp.call("Page.navigate", url=f"http://127.0.0.1:{PORT}{path}")
    await asyncio.sleep(2.5)
    info = await cdp.js(js)
    print(name, json.dumps(info))
    await cdp.shot(OUT / f"{name}.png")
    from PIL import Image
    im = Image.open(OUT / f"{name}.png")
    x0, y0, x1, y1 = crop(info)
    im.crop((x0, y0, x1, y1)).resize(((x1 - x0) * 3, (y1 - y0) * 3), Image.NEAREST).save(OUT / f"{name}_zoom.png")


async def run():
    async with ClientSession() as http:
        t0 = time.monotonic()
        while True:
            try:
                targets = await (await http.get(f"http://127.0.0.1:{CDP}/json/list")).json()
                target = next(t for t in targets if t.get("type") == "page")
                break
            except (OSError, StopIteration, ValueError):
                if time.monotonic() - t0 > 20:
                    raise
                await asyncio.sleep(0.3)
        ws = await http.ws_connect(target["webSocketDebuggerUrl"], max_msg_size=64 * 1024 * 1024)
        cdp = Cdp(ws)
        task = asyncio.create_task(cdp.pump())
        for dom in ("Runtime", "Log", "Page"):
            await cdp.call(f"{dom}.enable")
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1000, deviceScaleFactor=1, mobile=False)
        await shoot(http, cdp, "/generator", GEN, "generator_sum_clipping",
                    lambda i: (int(i["strip"][0]) - 40, int(i["strip"][1]) - 30, int(i["strip"][0] + i["strip"][2]) + 40,
                               int(i["strip"][1] + i["strip"][3]) + 20))
        await shoot(http, cdp, "/", MAIN, "main_input_clips",
                    lambda i: (int(i["line"][0]) - 10, int(i["levelsBottom"]) - 90, int(i["panelRight"]) + 4,
                               int(i["line"][1] + i["line"][3]) + 12))
        print("console errors:", cdp.errors[:5] if cdp.errors else "none")
        task.cancel()
        await ws.close()


async def main():
    runner = web.AppRunner(await build_app())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", PORT).start()
    try:
        await run()
    finally:
        for ws in list(OPEN):  # the pages' connections end first, so that the server stops at once
            await ws.close()
        await runner.cleanup()


if __name__ == "__main__":
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    edge = subprocess.Popen([str(EDGE), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu", "--no-first-run",
                             "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={CDP}", f"--user-data-dir={profile}", "--window-size=1600,1000",
                             "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(main())
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        time.sleep(0.5)
        stop_edge(profile)
        shutil.rmtree(profile, ignore_errors=True)
