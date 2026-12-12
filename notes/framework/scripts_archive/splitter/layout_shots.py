"""Screenshots of the tables the layout review changed (ui_audit.md, LAY-3, LAY-4, LAY-6, LAY-8, LAY-9), each filled
through its page's own function with an ordinary row and a row of values far too long for its columns, in a headless
Microsoft Edge with a fresh profile, the pages served from disk (no gateway, no engine): the Generator page's output
readout table, the Impedance page's spot readings, the Filters page's readouts, the Files page's recordings with a
long name, and the Meters page's harmonics table. Prints for each the table's width, its panel's, and the value cells
whose content overflows their box (cells that clip show their whole text on hover, Section 9.6).
Usage: python layout_shots.py <repository root> <out dir>"""
import asyncio
import json
import sys
from pathlib import Path

REPO = Path(sys.argv[1])
OUT = Path(sys.argv[2])
sys.argv = [sys.argv[0], str(REPO), str(OUT)]
sys.path.insert(0, str(REPO / "notes" / "framework" / "scripts_archive" / "splitter"))
sys.path.insert(0, str(REPO / "notes" / "framework" / "scripts_archive" / "knob"))
import knob_shots as ks  # noqa: E402
import splitter_check as sc  # noqa: E402

SPOT = {"abs": 1234.5678, "phase_deg": -12.345, "rs": 1200.1, "xs": -234.5, "cs": 6.789e-7, "ls": 1.2e-3, "rp": 1300.0,
        "cp": 5.6e-7, "lp": 2.2e-3, "q": 0.19542, "d": 5.1173}
HUGE = {"abs": 1.2345e16, "phase_deg": -179.12345, "rs": -1.2345e16, "xs": -9.8765e-17, "cs": 1.2e-18, "ls": 9.9e15,
        "rp": 1.0e16, "cp": 3.3e-19, "lp": 7.7e16, "q": 123456.789, "d": 0.000012345}
FILLS = [
    ("/generator", "pv-table", """outTable([{rms_dbfs: -12.34, peak: 0.5, crest: 1.414, mean: 0.001, freq_hz: 1000, tone_hz: 1000,
              tone_dbfs: -6.02},
             {rms_dbfs: -123456.789, peak: 123456.789, crest: 98765.4321, mean: -0.0000123, freq_hz: 123456789.12,
              tone_hz: 96000.123, tone_dbfs: -1234.5}], false);"""),
    ("/impedance", "imp-spot-table", f"""document.getElementById('imp-spot-panel').hidden = false;
        spotTable({{now: {json.dumps(SPOT)}, mean: {json.dumps(HUGE)}, spread_ohm: 1.2345e16}}, false);"""),
    ("/filters", "f-readouts", """view = {applied: {summary: "big", problems: [], plots: {enbw_hz: 123456.789, settle_s: 1234.5678,
              gain_at_corner_db: {highpass: -3.0103, lowpass: -1234.5678}, lowpass_overshoot_pct: 12345.678,
              lowpass_rise_s: 98.7654}},
            preview: {summary: "small", problems: [], plots: {enbw_hz: 19980.4567, settle_s: 0.0005,
              gain_at_corner_db: {highpass: -3.0103, lowpass: -3}, lowpass_overshoot_pct: 0.34, lowpass_rise_s: 1.8e-5}}};
        readouts();"""),
    ("/files", "rec-files", """showListing({dir: "D:/measurements", hdf5: true, snapshots: [], recordings: [
        {name: "rec-20261212-003512-a-very-long-recording-name-that-cannot-fit-its-column", running: false, bytes: 123456789,
         streams: [{stream: "input", phase: "ended", seconds: 12.34, sample_rate: 48000, channels: 2, ended: null,
                    frames_missed: 0, sidecar: "rec-a/input.json", wav: true, h5: false}]},
        {name: "rec-20261212-004001", running: false, bytes: 4567,
         streams: [{stream: "input", phase: "ended", seconds: 1.5, sample_rate: 48000, channels: 2, ended: null,
                    frames_missed: 0, sidecar: "rec-b/input.json", wav: true, h5: true}]}]});"""),
    ("/meters", "mt-harm-table", """lastMeters = {channels: [
          {harmonics: {reading: true, freq_hz: 1000, level_dbfs: -20.5, phase_deg: 12.5, thd_db: -60, thd_pct: 0.1,
                       hd_dbc: [-70, -61, null, -90]}},
          {harmonics: {reading: true, freq_hz: 123456.789, level_dbfs: -1234.567, phase_deg: -179.999, thd_db: -1234.56,
                       thd_pct: 123.4567, hd_dbc: [-1234.5, -61, null, -90]}}]};
        channels = 2; checkStale = () => {}; lastMetersAt = Date.now() + 60000; staleSince = null; document.getElementById('mt-harm-on').checked = true;
        if (!window.harmShown) { showHarmonics(); window.harmShown = true; showHarmonics = () => {}; }"""),
]

MEASURE = """
    const t = document.getElementById(ID);
    const d = t.closest('details'); if (d) d.open = true;
    t.scrollIntoView({block: 'center'});
    const panel = t.closest('.panel') || t.parentElement;
    const over = [...t.querySelectorAll('td.num')].filter(td => td.scrollWidth > td.clientWidth + 0.5)
        .map(td => td.textContent);
    return {table: Math.round(t.getBoundingClientRect().width), panel: Math.round(panel.getBoundingClientRect().width),
            over, cells: [...t.querySelectorAll('td.num')].slice(0, 40).map(td => td.textContent)};
"""


async def run():
    async with ks.ClientSession() as http:
        await ks.prc.wait_for_page(http, f"http://127.0.0.1:{ks.PORT}/")
        cdp, ws, task = await ks.page(http, "/")
        for path, tid, fill in FILLS:
            await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1200, deviceScaleFactor=1,
                           mobile=False)
            await cdp.call("Page.navigate", url=f"http://127.0.0.1:{ks.PORT}{path}")
            await asyncio.sleep(2.0)
            r = await cdp.js(f"try {{ {fill} 'ok' }} catch (e) {{ String(e) + ' | ' + (e.stack || '').slice(0, 200) }}")
            info = await sc.js(cdp, MEASURE.replace("ID", json.dumps(tid)))
            print(f"{path} #{tid}: fill {r}; table {info['table']} px in a panel of {info['panel']} px; "
                  f"cells overflowing: {info['over']}")
            print(f"    cells: {info['cells']}")
            await cdp.js(f"try {{ {fill} 0 }} catch (e) {{ 0 }}")  # again: a page's no-data timer may have run since
            await ks.shot(cdp, OUT / f"layout_{path.strip('/')}_{tid}.png", tid, 4)
        task.cancel()
        await ws.close()


if __name__ == "__main__":
    ks.static_server = sc.static_server
    ks.run = run
    ks.main()
