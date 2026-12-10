"""Screenshots of the map of poles and zeros in the generator filter's editor (frontend/web/polezero.js, genfilter.js;
framework_plan.md, Section 32.6), served by the gateway without an engine, in a headless Microsoft Edge with a fresh
temporary profile. The editor is opened for tone 2 from the page's own GenFilter.open (no row is clicked, so that the
Generator page's layout does not matter), and a fourth-order Butterworth high-pass at 20 Hz, a notch at 50 Hz with
Q 30, a peaking section at 1 kHz with Q 2 and +6 dB and an eighth-order Butterworth low-pass at 20 kHz are added with
the editor's own controls. One screenshot for each plane of the map (log radius, 100 Hz, z-plane); prints the
markers drawn, the blocks' roots listed and the pages' JavaScript errors. Nothing is played.

Usage: python polezero_editor_shots.py <repository root> <out dir>"""
import asyncio
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(sys.argv[1])
sys.path.insert(0, str(REPO / "frontend" / "checks"))
import page_render_check as prc  # noqa: E402
from aiohttp import ClientSession  # noqa: E402

OUT = Path(sys.argv[2])
PORT, CDP = 8845, 9295

ADD = """(function (kinds) { const sel = document.getElementById('gf-kind');
  for (const k of kinds) { sel.value = k; document.getElementById('gf-add').click(); } return kinds.length; })"""
# A field of block n (from 1) set as if typed (an input event, or change for a list).
FIELD = """(function (n, label, value) { const row = document.querySelectorAll('#gf-blocks .gf-block')[n - 1];
  const lab = [...row.querySelectorAll('label')].find(l => l.textContent === label);
  const el = document.getElementById(lab.htmlFor); el.value = value;
  el.dispatchEvent(new Event(el.tagName === 'SELECT' ? 'change' : 'input')); return el.value; })"""
MODE = """(function (v) { const s = document.getElementById('gf-pz-mode'); s.value = v;
  s.dispatchEvent(new Event('change')); return v; })"""
STATE = """JSON.stringify({drawn: GenFilter.debug().pzDrawn, mode: GenFilter.debug().pzMode,
  list: document.getElementById('gf-pz-list').innerText})"""


async def shot_dialog(cdp, path):
    """The editor alone: its box from the page, as a clip of the screenshot."""
    import base64
    box = json.loads(await cdp.js("JSON.stringify(document.getElementById('gf-dialog').getBoundingClientRect())"))
    r = await cdp.call("Page.captureScreenshot", format="png",
                       clip={"x": box["x"], "y": box["y"], "width": box["width"], "height": box["height"], "scale": 1})
    Path(path).write_bytes(base64.b64decode(r["data"]))
    print(f"  screenshot {path}")


async def run():
    async with ClientSession() as http:
        await prc.wait_for_page(http, f"http://127.0.0.1:{PORT}/generator")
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
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1400, deviceScaleFactor=1, mobile=False)
        await cdp.call("Page.navigate", url=f"http://127.0.0.1:{PORT}/generator")
        await asyncio.sleep(2.5)
        await cdp.js("GenFilter.open('tone1', 'Tone 2', null); true")
        await asyncio.sleep(0.5)
        await cdp.js(f"{ADD}(['highpass', 'notch', 'peaking', 'lowpass'])")
        await cdp.js(f"{FIELD}(1, 'Order', '4')")
        await cdp.js(f"{FIELD}(2, 'Frequency (Hz)', '50')")
        await cdp.js(f"{FIELD}(2, 'Q', '30')")
        await cdp.js(f"{FIELD}(3, 'Q', '2')")
        await cdp.js(f"{FIELD}(4, 'Order', '8')")
        await cdp.js(f"{FIELD}(4, 'Corner, −3 dB (Hz)', '20000')")
        await asyncio.sleep(1.5)
        for mode, name in (("log", "1_log"), ("100", "2_100hz"), ("z", "3_z")):
            await cdp.js(f"{MODE}('{mode}')")
            await asyncio.sleep(0.4)
            await shot_dialog(cdp, OUT / f"polezero_{name}.png")
            print(f"  {mode}: {await cdp.js(STATE)}")
        print("  JavaScript errors:", cdp.errors or "none")
        task.cancel()
        await ws.close()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-"))
    glog = open(OUT / "gateway_polezero_shots.txt", "w")
    gw = subprocess.Popen([sys.executable, str(REPO / "frontend" / "gateway.py"), "--port", str(PORT)], stdout=glog,
                          stderr=subprocess.STDOUT)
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
        gw.terminate()
        gw.wait(5)
        glog.close()
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    main()
