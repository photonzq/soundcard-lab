"""Screenshots of the main page's measurements tables in their fixed layout (interfaces.md, Section 9.4), in the headless
Microsoft Edge and plain file server of knob_shots.py (no gateway, no engine): the Measurements panel opened, then
filled through showMeasurements with (1) two channels of ordinary values, as a laptop's microphone gives them, (2) the
same two channels with values far too long for their columns, (3) eight channels, more than the panel holds, scrolled
sideways, and (4) two channels with intermodulation rows. Prints for each the tables' column widths and the panel's and
the tables' widths, and the page's JavaScript errors (the refused WebSocket connection is expected).

Usage: python measure_table_shots.py <repository root> <out dir>"""
import asyncio
import json
import sys
from pathlib import Path

sys.argv = [sys.argv[0], sys.argv[1], sys.argv[2]]
sys.path.insert(0, sys.argv[1] + "/notes/framework/scripts_archive/knob")
import knob_shots as ks  # noqa: E402

OUT = Path(sys.argv[2])


def readout(n, k=1.0, f=275.68, intermod=False):
    wave = {"mean": -0.02731 * k, "rms": 0.04591 * k, "ac_rms": 0.0369 * k, "max": 0.0384 * k, "min": -0.1022 * k,
            "pp": 0.1406 * k, "crest": 2.226 * k, "rms_dbfs": -23.75 * k, "freq_hz": f}
    spec = {"f1_hz": 144.691 * (f / 275.68), "level_dbfs": -25.92 * k, "harmonics": [{"n": 2, "dbc": -21.4}],
            "thd_pct": 10.2415 * k, "thd_db": -19.8, "thdn_pct": 65.706 * k, "thdn_db": -3.6, "sinad_db": 3.6,
            "snr_db": 5.7, "enob": 4.62, "noise_dbfs": -31.6 * k, "noise_density_db": -129.3 * k,
            "noise_a_dbfs": -33.0 * k, "snr_a_db": 7.1, "band_hz": [20.5, 19999.5]}
    if intermod:
        spec["intermod"] = {"method": "difference", "f_low_hz": 19000, "f_high_hz": 20000, "imd_pct": 0.0123,
                            "imd_db": -78.2, "d2_pct": 0.0101, "d3_pct": 0.0070, "products": []}
    return {"source": "engine", "measurements": {"waveform": [wave] * n, "spectrum": [spec] * n}}


async def measure(cdp, name, data, scroll=0):
    await cdp.js(f"showMeasurements({json.dumps(data)}); 0")
    if scroll:
        await cdp.js(f"document.querySelector('.mt-scroll').scrollLeft = {scroll}; 0")
    await asyncio.sleep(0.3)
    info = json.loads(await cdp.js(
        "JSON.stringify({panel: document.getElementById('fold-measure').getBoundingClientRect().width,"
        " box: document.querySelector('.mt-scroll').getBoundingClientRect().width,"
        " wave: document.getElementById('m-wave').getBoundingClientRect().width,"
        " spec: document.getElementById('m-spec').getBoundingClientRect().width,"
        " cols: [...document.querySelectorAll('#m-wave col')].map(c => Math.round(c.getBoundingClientRect().width)),"
        " specCols: [...document.querySelectorAll('#m-spec col')].map(c => Math.round(c.getBoundingClientRect().width)),"
        " overflow: [...document.querySelectorAll('.mtable td.num')].filter(td => td.scrollWidth > td.clientWidth + 0.5).length})"))
    print(f"{name}: panel {info['panel']:.0f} px, scroll box {info['box']:.0f} px, tables {info['wave']:.0f} and "
          f"{info['spec']:.0f} px, columns {info['cols']} and {info['specCols']} px, cells overflowing {info['overflow']}")
    await ks.shot(cdp, OUT / f"measure_{name}.png", "fold-measure", 4)


async def run():
    async with ks.ClientSession() as http:
        await ks.prc.wait_for_page(http, f"http://127.0.0.1:{ks.PORT}/")
        cdp, ws, task = await ks.page(http, "/")
        # a window tall enough for the whole panel, which lies below the others in the side column
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=3200, deviceScaleFactor=1, mobile=False)
        await cdp.js("document.getElementById('fold-measure').open = true; window.scrollTo(0, 0); 0")
        await asyncio.sleep(0.5)
        await measure(cdp, "two_channels", readout(2))
        await measure(cdp, "two_channels_long_values", readout(2, k=1e6, f=123456789.123))
        await measure(cdp, "eight_channels", readout(8))
        await measure(cdp, "eight_channels_scrolled", readout(8), scroll=400)
        await measure(cdp, "intermodulation", readout(2, intermod=True))
        print("errors:", [e for e in cdp.errors if "WebSocket" not in str(e)][:5])
        task.cancel()
        await ws.close()

if __name__ == "__main__":
    ks.run = run
    ks.main()
