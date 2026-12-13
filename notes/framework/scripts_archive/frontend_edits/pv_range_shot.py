"""The Generator page's preview spectrum at its default range, rendered in the headless Microsoft Edge and plain file
server of knob_shots.py (no gateway, no engine): 100 Hz to half the rate and 0 to -150 dBFS, with a stand-in output
rate of 48 kHz and a stand-in spectrum frame (a -20 dBFS line at 1 kHz over a -140 dBFS floor), so that the axes and
the trace can be seen. Prints the lists' values and the page's errors in the calls.

Usage: python pv_range_shot.py <repository root> <out dir>"""
import asyncio
import sys
from pathlib import Path

sys.argv = [sys.argv[0], sys.argv[1], sys.argv[2]]
sys.path.insert(0, sys.argv[1] + "/notes/framework/scripts_archive/knob")
import knob_shots as ks  # noqa: E402

OUT = Path(sys.argv[2])

FRAME_JS = """(() => {
    const n = 4097, dx = 24000 / (n - 1), data = new Float32Array(2 * n);
    for (let i = 0; i < n; i++) {
        const f = i * dx, line = Math.abs(f - 1000) < 2 * dx ? -20 : -140;
        data[i] = line; data[n + i] = line - 6;
    }
    specFrame = {channels: 2, points: n, dx, data};
    requestPlots.now("freq");
    return [document.getElementById('pv-fmin').value, document.getElementById('pv-bottom').value,
            document.getElementById('pv-xaxis').value].join(' / ');
})()"""


async def run():
    async with ks.ClientSession() as http:
        await ks.prc.wait_for_page(http, f"http://127.0.0.1:{ks.PORT}/generator")
        cdp, ws, task = await ks.page(http, "/generator")
        said = await cdp.js("(() => { try { return " + FRAME_JS + "; } catch (e) { return 'error: ' + e; } })()")
        print(f"lowest frequency / bottom / axis: {said}")
        await asyncio.sleep(0.5)
        await ks.shot(cdp, OUT / "pv_spectrum_default.png", "pfreq", 4)
        task.cancel()
        await ws.close()


ks.run = run

if __name__ == "__main__":
    ks.main()
