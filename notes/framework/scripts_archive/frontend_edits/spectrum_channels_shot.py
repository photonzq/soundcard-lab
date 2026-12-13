"""The main page's spectrum channel tickboxes and mini legend rendered in the headless Microsoft Edge and plain file
server of knob_shots.py (no gateway, no engine): a stand-in spectrum of two channels and the cross-spectrum (channel 1
a peak of -10 dBFS at 1 kHz on a floor of -100 dBFS, channel 2 a peak of -3 dBFS at 2 kHz on -110 dBFS, the cross row at
-125 dBFS), the Display panel's tickboxes beside Scope and Spectrum, then channel 2 unticked beside Spectrum by a click.
Writes screenshots of the spectrum and of the Display panel and prints the tickboxes' states and the set-up's errors.

Usage: python spectrum_channels_shot.py <repository root> <out dir>"""
import asyncio
import sys
from pathlib import Path

sys.argv = [sys.argv[0], sys.argv[1], sys.argv[2]]
sys.path.insert(0, sys.argv[1] + "/notes/framework/scripts_archive/knob")
import knob_shots as ks  # noqa: E402

OUT = Path(sys.argv[2])

SETUP = """(() => { try {
    const n = 4097, df = 48000 / 8192, data = new Float32Array(3 * n);
    const peak = (f, f0, top, floor) => Math.max(floor, top - 40 * Math.abs(Math.log2(Math.max(f, 1) / f0)) * 8);
    for (let i = 0; i < n; i++) {
        const f = i * df;
        data[i] = peak(f, 1000, -10, -100 + 2 * Math.sin(i));
        data[n + i] = peak(f, 2000, -3, -110 + 2 * Math.cos(i));
        data[2 * n + i] = -125 + Math.sin(3 * i);
    }
    specFrame = {kind: 2, channels: 3, points: n, flags: 2, x0: 0, dx: df, data};
    scopeChannelBoxes(2);
    specTicks.build(2);
    requestDraw();
    return 'ok';
} catch (e) { return 'error: ' + e; } })()"""
STATES = "[0, 1].map(c => document.getElementById('spec-ch-' + c).checked).join(' / ')"


async def run():
    async with ks.ClientSession() as http:
        await ks.prc.wait_for_page(http, f"http://127.0.0.1:{ks.PORT}/")
        cdp, ws, task = await ks.page(http, "/")
        print(f"set-up: {await cdp.js(SETUP)}; ticked: {await cdp.js(STATES)}")
        await asyncio.sleep(0.6)
        await ks.shot(cdp, OUT / "spectrum_both.png", "spectrum-panel", 2)
        await ks.shot(cdp, OUT / "display_panel.png", "fold-display", 2)
        await cdp.js("document.getElementById('spec-ch-1').click(); 0")
        await asyncio.sleep(0.6)
        print(f"after unticking channel 2: {await cdp.js(STATES)}")
        await ks.shot(cdp, OUT / "spectrum_ch1_only.png", "spectrum-panel", 2)
        await cdp.js("document.getElementById('spec-ch-1').click(); 0")  # back as it was
        task.cancel()
        await ws.close()


ks.run = run

if __name__ == "__main__":
    ks.main()
