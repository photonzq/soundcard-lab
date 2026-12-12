"""Screenshots of the Lock-in page's readout and statistics tables in their fixed layout (interfaces.md, Section 9.4), in
the headless Microsoft Edge and plain file server of knob_shots.py (no gateway, no engine): the tables filled through
showReadouts and showStats with demodulator 1 as a laptop's microphone gave it (R 2.6180e-02, X -2.2418e-01) and
demodulator 2 with values too long for their columns (a reference of 192000.12345 Hz, an ENBW of 12345.6789 Hz, R far
below full scale). Prints each value cell's text, its column's width and whether its content overflows, and the
page's JavaScript errors (the refused WebSocket connection is expected).

Usage: python lockin_table_shots.py <repository root> <out dir>"""
import asyncio
import json
import sys
from pathlib import Path

sys.argv = [sys.argv[0], sys.argv[1], sys.argv[2]]
sys.path.insert(0, sys.argv[1] + "/notes/framework/scripts_archive/knob")
import knob_shots as ks  # noqa: E402

OUT = Path(sys.argv[2])


def demod(on, r=0.0, x=0.0, y=0.0, phase=0.0, ref=0.0, enbw=0.0):
    return {"enabled": on, "r": r, "x": x, "y": y, "phase": phase, "ref_hz": ref, "enbw": enbw, "rate": 100.0,
            "settled": True, "overload": False, "ref_missing": False, "mean_x": x, "mean_y": y, "std_x": abs(x) / 50,
            "std_y": abs(y) / 50, "n": 100}


SNAP = {"demods": [demod(True, 0.02618, -0.22418, 0.023522, 2.5988, 1020.0, 0.781),
                   demod(True, 1.2345e-9, -9.8765e-10, -7.4074e-10, -2.4981, 192000.12345, 12345.6789)] +
                  [demod(False) for _ in range(6)], "plls": [], "calibration": None}


async def run():
    async with ks.ClientSession() as http:
        await ks.prc.wait_for_page(http, f"http://127.0.0.1:{ks.PORT}/lockin")
        cdp, ws, task = await ks.page(http, "/lockin")
        await cdp.call("Emulation.setDeviceMetricsOverride", width=2000, height=1300, deviceScaleFactor=1, mobile=False)
        await asyncio.sleep(0.5)
        r = await cdp.js(f"try {{ const m = {json.dumps(SNAP)}; staleSince = null; showReadouts(m); showStats(m); 'ok' }} "
                         "catch (e) { String(e) + ' ' + e.stack }")
        print("fill:", r[:300])
        print(await cdp.js(
            "JSON.stringify([...document.querySelectorAll('#li-read tr, #li-stats tr')].map(tr => [...tr.children]"
            ".filter(td => td.classList.contains('num')).map(td => [td.textContent, Math.round(td.getBoundingClientRect()"
            ".width), td.scrollWidth > td.clientWidth + 0.5])))"))
        # the Input, reference cells as the page writes them for an oscillator, and one too long for its column
        await cdp.js("const rs = document.querySelectorAll('#li-read tr'); rs[0].children[9].textContent = 'in 1, "
                     "oscillator 1020.000 Hz'; rs[1].children[9].textContent = 'in 1 - in 2, generator tone 2, "
                     "harmonic 3, phase offset 45.00 deg'; rs[1].children[9].title = rs[1].children[9].textContent; 0")
        print(await cdp.js("JSON.stringify({panel: Math.round(document.getElementById('li-read').closest('.panel')"
                           ".getBoundingClientRect().width), read: Math.round(document.getElementById('li-read')"
                           ".closest('table').getBoundingClientRect().width), stats: Math.round(document.getElementById"
                           "('li-stats').closest('table').getBoundingClientRect().width)})"))
        await cdp.js("document.getElementById('li-read').closest('.panel').id = 'li-demod-panel'; 0")
        await ks.shot(cdp, OUT / "lockin_panel.png", "li-demod-panel", 2)
        for tid in ("li-read", "li-stats"):
            await cdp.js(f"document.getElementById('{tid}').closest('table').id = '{tid}-table'; 0")
            await ks.shot(cdp, OUT / f"lockin_{tid}.png", f"{tid}-table", 4)
        print("errors:", [e for e in cdp.errors if "WebSocket" not in str(e)][:5])
        task.cancel()
        await ws.close()


if __name__ == "__main__":
    ks.run = run
    ks.main()
