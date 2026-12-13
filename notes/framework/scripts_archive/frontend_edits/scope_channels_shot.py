"""The main page's scope channel tickboxes and mini legend rendered in the headless Microsoft Edge and plain file server
of knob_shots.py (no gateway, no engine): a stand-in trace of two channels (a 1 kHz sine of 0.3 FS on channel 1 and
0.8 FS at 2 kHz on channel 2), the Display panel's tickboxes beside Scope, then channel 2 unticked by a click. Writes
screenshots of the scope and of the Display panel and prints the tickboxes' states and the page's errors in the calls.

Usage: python scope_channels_shot.py <repository root> <out dir>"""
import asyncio
import sys
from pathlib import Path

sys.argv = [sys.argv[0], sys.argv[1], sys.argv[2]]
sys.path.insert(0, sys.argv[1] + "/notes/framework/scripts_archive/knob")
import knob_shots as ks  # noqa: E402

OUT = Path(sys.argv[2])

SETUP = """(() => { try {
    const n = 480, data = new Float32Array(2 * n);
    for (let i = 0; i < n; i++) {
        data[i] = 0.3 * Math.sin(2 * Math.PI * 1000 * i / 48000);
        data[n + i] = 0.8 * Math.sin(2 * Math.PI * 2000 * i / 48000);
    }
    scopeFrame = {kind: 1, channels: 2, points: n, flags: 0, x0: -0.005, dx: 1 / 48000, data};
    scopeChannelBoxes(2);
    requestDraw();
    return 'ok';
} catch (e) { return 'error: ' + e; } })()"""
STATES = "[0, 1].map(c => document.getElementById('scope-ch-' + c).checked).join(' / ')"


async def run():
    async with ks.ClientSession() as http:
        await ks.prc.wait_for_page(http, f"http://127.0.0.1:{ks.PORT}/")
        cdp, ws, task = await ks.page(http, "/")
        print(f"set-up: {await cdp.js(SETUP)}; ticked: {await cdp.js(STATES)}")
        await asyncio.sleep(0.6)
        await ks.shot(cdp, OUT / "scope_both.png", "scope-panel", 2)
        await ks.shot(cdp, OUT / "display_panel.png", "fold-display", 2)
        await cdp.js("document.getElementById('scope-ch-1').click(); 0")
        await asyncio.sleep(0.6)
        print(f"after unticking channel 2: {await cdp.js(STATES)}")
        await ks.shot(cdp, OUT / "scope_ch1_only.png", "scope-panel", 2)
        await cdp.js("document.getElementById('scope-ch-1').click(); 0")  # back as it was
        task.cancel()
        await ws.close()


ks.run = run

if __name__ == "__main__":
    ks.main()
