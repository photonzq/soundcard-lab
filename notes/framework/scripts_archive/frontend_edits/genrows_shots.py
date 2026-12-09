r"""Screenshots of the Generator page's rows and filter boxes (interfaces.md, Section 25.5) and of the FRA page, in a
headless Microsoft Edge with a fresh temporary profile, against the real gateway code in this process with a stand-in
for the engine: an output stream of two channels at 48 kHz is reported, and every command is answered as accepted, so
that rows play (wires in the accent colour) and filters load, while nothing is played and no engine runs. Steps: the
default page (one row); Add a sine (Tone 2) and start it; Add, change it to white noise (moved to Source 1), start
it and give it a filter in the editor; Add, change it to a square wave (Source 2) and start it; the editor opened from
the noise's filter box; the FRA page. Prints the JavaScript errors the pages raised and the commands sent.
Usage: python genrows_shots.py <repository root> <out dir>"""
import asyncio
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(sys.argv[1])
sys.path.insert(0, str(REPO / "frontend"))
sys.path.insert(0, str(REPO / "frontend" / "checks"))
import gateway  # noqa: E402
import page_render_check as prc  # noqa: E402
from aiohttp import ClientSession, web  # noqa: E402
from scm_client import layout as L  # noqa: E402

OUT = Path(sys.argv[2])
PORT, CDP = 8845, 9295


class Rec(dict):
    """A stream record of the engine's state as the gateway reads it: the fields given, 0 for every other."""

    def __missing__(self, key):
        return 0


OUTPUT = Rec(direction=1, in_use=1, device_name=b"Speakers (stand-in)\0", device_id=b"stand-in\0",
             stream_mapping=b"scm-out-stand-in\0", generation=1, stream_state=2, sample_rate=48000, channels=2,
             device_format=5, buffer_frames=480, measured_rate_hz=48000.0, session=1)


class StandInEngine:
    pid, heartbeat_ms = 0, 100

    def close(self):
        pass


def stand_in_gateway():
    gw = gateway.Gateway(30.0)
    gw.engine = StandInEngine()
    gw.state = Rec(stream_count=0)
    gw._input_slot = lambda: (None, None)
    gw._output_slot = lambda: (1, OUTPUT)
    gw._check_output = lambda: None  # no output ring to read: the preview stays empty
    sent = []

    async def cmd(code, target=0, args=(), iargs=(), text=""):
        sent.append(code)
        return {"status": L.CS_DONE, "result_code": 0, "results": [0.0, 0.1, 0.0, 0.0], "reply": "ok"}
    gw._cmd = cmd
    gw._set_status("stand-in engine (nothing plays)", "ok")

    async def pump():  # the state to the pages when it changes, and the filters loaded for the output
        while True:
            gw._check_genfilters()
            if gw.sockets and gw.state_dirty:
                gw.state_dirty = False
                await gw._broadcast(gw._state_message())
            await asyncio.sleep(0.1)
    gw.pump = pump
    return gw, sent


ADD = """(function (kinds) { const sel = document.getElementById('gf-kind');
  for (const k of kinds) { sel.value = k; document.getElementById('gf-add').click(); } return kinds.length; })"""
SET = """(function (id, value) { const el = document.getElementById(id); el.value = value;
  el.dispatchEvent(new Event('change')); return el.value; })"""
CLICK = "(function (id) { document.getElementById(id).click(); return true; })"


async def browse():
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
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1000, deviceScaleFactor=1, mobile=False)
        await cdp.call("Page.navigate", url=f"http://127.0.0.1:{PORT}/generator")
        await asyncio.sleep(2.5)
        await cdp.shot(OUT / "genrows_1_default.png")
        # a sine: Add gives Tone 2, whose settings open
        await cdp.js(f"{CLICK}('row-add')")
        await asyncio.sleep(0.8)
        await cdp.js(f"{CLICK}('t-start')")
        await asyncio.sleep(0.5)
        # a white noise with a filter: Add gives Tone 3, its Kind moves it to Source 1
        await cdp.js(f"{CLICK}('row-add')")
        await asyncio.sleep(0.8)
        await cdp.js(f"{SET}('t-kind', 'white')")
        await asyncio.sleep(0.8)
        await cdp.js(f"{CLICK}('d-start')")
        await asyncio.sleep(0.5)
        await cdp.js("document.querySelectorAll('#diagram .filter-box')[2].click(); true")
        await asyncio.sleep(0.5)
        await cdp.js(f"{ADD}(['highpass', 'peaking'])")
        await asyncio.sleep(1.0)
        await cdp.js(f"{CLICK}('gf-apply')")
        await asyncio.sleep(0.8)
        await cdp.js(f"{CLICK}('gf-close')")
        # a square wave: Add gives Tone 3 again, its Kind moves it to Source 2
        await cdp.js(f"{CLICK}('row-add')")
        await asyncio.sleep(0.8)
        await cdp.js(f"{SET}('t-kind', 'wave')")
        await asyncio.sleep(0.8)
        await cdp.js(f"{CLICK}('d-start')")
        await asyncio.sleep(0.5)
        await cdp.js(f"{CLICK}('d-close')")
        await asyncio.sleep(0.5)
        await cdp.shot(OUT / "genrows_2_rows.png")
        print("  rows:", await cdp.js("[...document.querySelectorAll('#diagram .block-name')].map(e => e.textContent.trim())"))
        print("  boxes:", await cdp.js("[...document.querySelectorAll('#diagram .filter-box')].map(e => e.innerText)"))
        await cdp.js("document.querySelectorAll('#diagram .filter-box')[2].click(); true")
        await asyncio.sleep(1.5)
        await cdp.shot(OUT / "genrows_3_editor_from_box.png")
        print("  editor (left, top, focus, a bubble open):", await cdp.js(
            "(function(){const d=document.getElementById('gf-dialog').getBoundingClientRect();"
            "return [d.left, d.top, document.activeElement.id, !!document.querySelector('.info-pop:popover-open')];})()"))
        await cdp.call("Page.navigate", url=f"http://127.0.0.1:{PORT}/fra")
        await asyncio.sleep(2.5)
        await cdp.shot(OUT / "genrows_4_fra.png")
        print("  errors:", cdp.errors or "none")
        task.cancel()
        await ws.close()


async def main_async():
    gw, sent = stand_in_gateway()
    runner = web.AppRunner(gateway.make_app(gw))
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", PORT)
    await site.start()
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-"))
    edge = subprocess.Popen([str(prc.EDGE), "--headless=new", "--disable-gpu", "--no-first-run",
                             "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={CDP}", f"--user-data-dir={profile}", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        await browse()
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        await runner.cleanup()
        shutil.rmtree(profile, ignore_errors=True)
    print("  commands sent to the stand-in:", sent)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    asyncio.run(main_async())
