"""Debugging aid for measure_table_shots.py: the first rows' HTML and the boxes of the first value cells.
Usage: python measure_table_debug.py <repository root> <out dir>"""
import asyncio, json, sys
sys.argv = [sys.argv[0], sys.argv[1], sys.argv[2]]
sys.path.insert(0, sys.argv[1] + "/notes/framework/scripts_archive/knob")
import knob_shots as ks
sys.path.insert(0, sys.argv[0].rsplit("/", 1)[0] if "/" in sys.argv[0] else ".")
from measure_table_shots import readout
async def run():
    async with ks.ClientSession() as http:
        await ks.prc.wait_for_page(http, f"http://127.0.0.1:{ks.PORT}/")
        cdp, ws, task = await ks.page(http, "/")
        await cdp.js("document.getElementById('fold-measure').open = true; 0")
        print(await cdp.js(f"try {{ showMeasurements({json.dumps(readout(2))}); 'ok' }} catch (e) {{ String(e) }}"))
        print(await cdp.js("document.getElementById('m-wave').innerHTML.slice(0, 700)"))
        print(await cdp.js("JSON.stringify([...document.querySelectorAll('#m-wave td.num, #m-wave th')].slice(0,4).map(e => { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e); return [e.textContent, Math.round(r.x), Math.round(r.width), cs.color, cs.visibility, cs.display]; }))"))
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=3200, deviceScaleFactor=1, mobile=False)
        await asyncio.sleep(0.5)
        print(await cdp.js("JSON.stringify([...document.querySelectorAll('#m-wave td.num')].slice(0,3).map(td => { const s = td.querySelector('.mt-n'); const r = s.getBoundingClientRect(); const top = document.elementFromPoint(r.x + r.width - 3, r.y + r.height / 2); return [s.textContent, Math.round(r.x), Math.round(r.y), Math.round(r.width), top ? top.tagName + '.' + top.className + ' ' + (top.textContent || '').slice(0, 20) : null, getComputedStyle(s).color, getComputedStyle(s).opacity, getComputedStyle(td).backgroundColor]; }))"))
        print(await cdp.js("JSON.stringify((() => { const t = document.getElementById('m-wave'); const r = t.getBoundingClientRect(); const cs = getComputedStyle(t); return [Math.round(r.x), Math.round(r.width), cs.tableLayout, cs.width, t.style.width]; })())"))
        task.cancel(); await ws.close()
ks.run = run
ks.main()
