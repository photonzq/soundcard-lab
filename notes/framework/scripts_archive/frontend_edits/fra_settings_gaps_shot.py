"""The FRA page's settings panel from the "Measure on the filtered input" line to the panel's end, in a headless Microsoft
Edge with a fresh profile, the pages served from disk by the file server of splitter_check.py (no gateway, no engine):
the top and height of each element there (the filtered line, the filtered note, the reference warning, the buttons,
the progress bar, the message line, the shared-output warning, the panel's bottom) printed, and a screenshot of that part
of the panel, magnified twice. With --filled, the reserved lines are given their longest texts first, so that one can
see them in full (the lines that have no room until they say something).
Usage: python fra_settings_gaps_shot.py <repository root> <output png> [--filled]"""
import asyncio
import json
import sys
from pathlib import Path

REPO, OUT = Path(sys.argv[1]), Path(sys.argv[2])
FILLED = "--filled" in sys.argv
sys.argv = [sys.argv[0], str(REPO), str(OUT.parent)]
sys.path.insert(0, str(REPO / "notes" / "framework" / "scripts_archive" / "splitter"))
sys.path.insert(0, str(REPO / "notes" / "framework" / "scripts_archive" / "knob"))
import knob_shots as ks  # noqa: E402
import splitter_check as sc  # noqa: E402

FILL = """
    const set = (id, t) => { const e = document.getElementById(id); if (e) { e.textContent = t; e.hidden = false; } };
    const show = id => { const e = document.getElementById(id); e.hidden = false; e.style.visibility = ''; };
    show('fra-filtered-note');
    set('fra-reference-warn', 'The reference input is the response input: choose another input as the reference.');
    set('fra-message', 'Measurement cancelled. The 31 points measured are kept. 3 points had insufficient signal.');
    show('fra-shared');
    set('fra-shared-text', 'Output 1 also plays the tone generator and Source 3: the response contains them.');
    return 0;
"""
MEASURE = """
    const ids = ['fra-filtered', 'fra-filtered-note', 'fra-reference-warn', 'fra-start', 'fra-progress', 'fra-message',
                 'fra-shared'];
    const out = {};
    for (const id of ids) {
        let e = document.getElementById(id);
        if (!e) { out[id] = null; continue; }
        if (id === 'fra-filtered') e = e.closest('p');
        if (id === 'fra-start') e = e.parentElement;
        const r = e.getBoundingClientRect();
        out[id] = {top: Math.round(r.top), height: Math.round(r.height), bottom: Math.round(r.bottom)};
    }
    const panel = document.getElementById('fra-progress').closest('section').getBoundingClientRect();
    out.panel_bottom = Math.round(panel.bottom);
    out.export_button = !!document.getElementById('fra-export');
    return out;
"""


async def run():
    async with ks.ClientSession() as http:
        await ks.prc.wait_for_page(http, f"http://127.0.0.1:{ks.PORT}/fra")
        cdp, ws, task = await ks.page(http, "/fra")
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1100, deviceScaleFactor=2, mobile=False)
        await asyncio.sleep(1.0)
        if FILLED:
            await sc.js(cdp, FILL)
            await asyncio.sleep(0.3)
        boxes = await sc.js(cdp, MEASURE)
        for k, v in boxes.items():
            print(f"  {k}: {json.dumps(v)}")
        top = boxes["fra-filtered"]["top"] - 6
        bottom = boxes["panel_bottom"] + 4
        left = await sc.js(cdp, "const r = document.getElementById('fra-progress').closest('section')"
                                ".getBoundingClientRect(); return [r.left, r.width];")
        r = await cdp.call("Page.captureScreenshot", format="png",
                           clip={"x": left[0] - 4, "y": top, "width": left[1] + 8, "height": bottom - top, "scale": 1})
        import base64
        OUT.write_bytes(base64.b64decode(r["data"]))
        print(f"  screenshot {OUT}")
        task.cancel()
        await ws.close()


if __name__ == "__main__":
    ks.static_server = sc.static_server
    ks.run = run
    ks.main()
