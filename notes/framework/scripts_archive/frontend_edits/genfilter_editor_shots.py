"""Screenshots of the generator filter's editor (frontend/web/genfilter.js; interfaces.md, Section 25.5), served by the
gateway without an engine, in a headless Microsoft Edge with a fresh temporary profile: the Generator page with source
3's dialog and its editor holding a block of each main kind, a third-octave graphic equaliser on tone 2, an information
bubble pinned, and the FRA page's excitation filter. Prints the JavaScript errors the pages raised.
Usage: python genfilter_editor_shots.py <repository root> <out dir>"""
import asyncio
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
PORT, CDP = 8843, 9293

# Blocks added through the editor's own controls, as a user would: the kind chosen in the list, then Add.
ADD = """(function (kinds) { const sel = document.getElementById('gf-kind');
  for (const k of kinds) { sel.value = k; document.getElementById('gf-add').click(); } return kinds.length; })"""
# A field of the last block row set as if typed (an input event).
TYPE = """(function (label, value) { const rows = document.querySelectorAll('#gf-blocks .gf-block');
  const row = rows[rows.length - 1]; const lab = [...row.querySelectorAll('label')].find(l => l.textContent === label);
  const el = document.getElementById(lab.htmlFor); el.value = value;
  el.dispatchEvent(new Event(el.tagName === 'SELECT' ? 'change' : 'input')); return el.value; })"""
GAINS = """(function (values) { const rows = document.querySelectorAll('#gf-blocks .gf-block');
  const inputs = rows[rows.length - 1].querySelectorAll('.gf-bands input');
  values.forEach((v, k) => { inputs[k].value = v; inputs[k].dispatchEvent(new Event('input')); }); return inputs.length; })"""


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
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1000, deviceScaleFactor=1, mobile=False)

        await cdp.call("Page.navigate", url=f"http://127.0.0.1:{PORT}/generator")
        await asyncio.sleep(2.5)
        # source 3's Settings, then its filter's Edit
        await cdp.js("document.querySelectorAll('#diagram .block-head button')[3].click(); true")
        await asyncio.sleep(0.5)
        await cdp.js("document.getElementById('d-filter-edit').click(); true")
        await asyncio.sleep(0.5)
        await cdp.js(f"{ADD}(['highpass', 'peaking', 'notch', 'lowpass', 'response'])")
        await cdp.js(f"{TYPE}('Points (Hz dB, …)', '100 0, 1000 -3, 10000 -12')")
        await cdp.js(f"{TYPE}('Taps', '1023')")
        await asyncio.sleep(1.5)
        await cdp.shot(OUT / "genfilter_1_source3_editor.png")
        await cdp.js("document.getElementById('gf-dialog').scrollTop = 1e6; true")
        await asyncio.sleep(0.5)
        await cdp.shot(OUT / "genfilter_2_source3_editor_scrolled.png")
        print("  editor (left, top, width, height, design line, problems, focus, a bubble open):", await cdp.js(
            "(function(){const d=document.getElementById('gf-dialog').getBoundingClientRect();"
            "return [d.left, d.top, d.width, d.height, document.getElementById('gf-design').textContent,"
            " document.getElementById('gf-problems').textContent, document.activeElement.id,"
            " !!document.querySelector('.info-pop:popover-open')];})()"))
        # tone 2: a third-octave graphic equaliser, an information bubble pinned
        await cdp.js("document.getElementById('gf-close').click(); "
                     "document.querySelectorAll('#diagram .block-head button')[9].click(); true")
        await asyncio.sleep(0.5)
        await cdp.js("document.getElementById('t-filter-edit').click(); true")
        await asyncio.sleep(0.3)
        await cdp.js(f"{ADD}(['graphic'])")
        await cdp.js(f"{TYPE}('Bands', '3')")
        await cdp.js(f"{GAINS}([0, 0, 0, 0, 0, 0, 0, 0, 3, 6, 6, 3, 0, 0, 0, 0, 0, 0, -6, -12, -12, -6, 0, 0, 0, 0, 0, 0, 0, 0, 0])")
        await asyncio.sleep(1.5)
        await cdp.shot(OUT / "genfilter_3_tone2_graphic.png")
        await cdp.js("document.getElementById('gf-kinds-i').click(); true")
        await asyncio.sleep(0.5)
        await cdp.shot(OUT / "genfilter_4_kinds_bubble.png")
        await cdp.js("document.body.click(); document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape'})); true")
        # the FRA page
        await cdp.call("Page.navigate", url=f"http://127.0.0.1:{PORT}/fra")
        await asyncio.sleep(2.5)
        await cdp.shot(OUT / "genfilter_5_fra_line.png")
        await cdp.js("document.getElementById('fra-gf-edit').click(); true")
        await asyncio.sleep(0.3)
        await cdp.js(f"{ADD}(['lowshelf', 'highshelf'])")
        await asyncio.sleep(1.5)
        await cdp.shot(OUT / "genfilter_6_fra_editor.png")
        print("  errors:", cdp.errors or "none")
        task.cancel()
        await ws.close()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-"))
    glog = open(OUT / "gateway_genfilter_shots.txt", "w")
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
