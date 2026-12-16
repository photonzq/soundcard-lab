"""Screenshots of the Meters page with the harmonic fit's readings as meters and a trend trace, in a headless Microsoft
Edge with a fresh profile, the pages served from disk by the file server of splitter_check.py (no gateway, no engine):
the page's connection stood in by an open stand-in so that its readings count as live, five fit panels (THD in % and
dB, the 2nd harmonic, the fundamental, its phase) and a 2nd-harmonic trace added through the page's own functions,
then one made-up meters message with a reading of the fit delivered through showMeters; a screenshot of the panels,
then of the Harmonics information text opened by its button. Prints what the panels show and whether the text holds
the new sentences.
Usage: python meters_fit_shot.py <repository root> <output folder>"""
import asyncio
import base64
import sys
from pathlib import Path

REPO, OUT = Path(sys.argv[1]), Path(sys.argv[2])
sys.argv = [sys.argv[0], str(REPO), str(OUT)]
sys.path.insert(0, str(REPO / "notes" / "framework" / "scripts_archive" / "splitter"))
sys.path.insert(0, str(REPO / "notes" / "framework" / "scripts_archive" / "knob"))
import knob_shots as ks  # noqa: E402
import splitter_check as sc  # noqa: E402

SETUP = """
ws = {readyState: 1, send() {}};
for (const p of [...panels]) { p.el.remove(); }
panels.length = 0;
addPanel({reading: 'thd_fit', ch: 0, unit: '%', digits: 4});
addPanel({reading: 'thd_fit', ch: 0, unit: 'dB', digits: 2});
addPanel({reading: 'h2_fit', ch: 0, unit: 'dBc', digits: 1});
addPanel({reading: 'fund_fit', ch: 0, unit: 'dBFS', digits: 2});
addPanel({reading: 'phase_fit', ch: 0, unit: '\\u00b0', digits: 2});
addTrace({reading: 'h2_fit', ch: 0, unit: 'dBc'});
const lv = {zf: -9, zs: -9, af: -9, as: -9, cf: -9, cs: -9, zeq: -9, aeq: -9, ceq: -9, zfmax: -9, afmax: -9, cfmax: -9};
showMeters({type: 'meters', first_index: 0, end_index: 4800, sample_rate: 48000, interval_s: 0.1,
  channels: [{rms: 0.3, mean: 0, ac_rms: 0.3, peak: 0.42, max: 0.42, min: -0.42, pkpk: 0.84, crest: 1.41,
              peak_hold: 0.42, max_hold: 0.42, min_hold: -0.42, leq_seconds: 1, interval_s: 0.1, levels: lv,
              valid: true, break: false, clipped: false,
              harmonics: {reading: true, on: true, freq_hz: 997.0, level_dbfs: -7.45, phase_deg: -31.25, thd_db: -96.3,
                          thd_pct: 0.00153, hd_dbc: [-97.1, -104.6, -110.2, -118.4], periods: 99}}]});
return panels.map(p => p.el.querySelector('.meter-title').textContent + ' = ' +
  p.el.querySelector('.meter-value').textContent.replace(/\\s+/g, ' ').trim());
"""


async def shot(cdp, path, element_id=None, pad=8):
    if element_id:
        r = await sc.js(cdp, f"const b = document.getElementById('{element_id}').getBoundingClientRect(); "
                             "return [b.left, b.top, b.width, b.height];")
        clip = {"x": max(0, r[0] - pad), "y": max(0, r[1] - pad), "width": r[2] + 2 * pad, "height": r[3] + 2 * pad,
                "scale": 1}
    else:
        clip = {"x": 0, "y": 0, "width": 1400, "height": 760, "scale": 1}
    res = await cdp.call("Page.captureScreenshot", format="png", clip=clip)
    path.write_bytes(base64.b64decode(res["data"]))
    print(f"  screenshot {path}")


async def run():
    OUT.mkdir(parents=True, exist_ok=True)
    async with ks.ClientSession() as http:
        await ks.prc.wait_for_page(http, f"http://127.0.0.1:{ks.PORT}/meters")
        cdp, ws, task = await ks.page(http, "/meters")
        await asyncio.sleep(0.5)
        shown = await sc.js(cdp, SETUP)
        for line in shown:
            print("  panel:", line)
        await asyncio.sleep(0.6)
        await shot(cdp, OUT / "meters_fit_panels.png")
        await sc.js(cdp, "document.getElementById('mt-harm-help-i').click(); return 0;")
        await asyncio.sleep(0.6)
        info = await sc.js(cdp, "const p = document.getElementById('mt-harm-help'); "
                                "return [p.matches(':popover-open'), p.textContent.includes('is a measurement of its own'), "
                                "p.getBoundingClientRect().height];")
        print(f"  Harmonics text open: {info[0]}; holds the new text: {info[1]}; {info[2]:.0f} px high")
        await shot(cdp, OUT / "meters_fit_tip.png", "mt-harm-help")
        task.cancel()
        await ws.close()


if __name__ == "__main__":
    ks.static_server = sc.static_server
    ks.run = run
    ks.main()
