"""The lowest and highest frequency lists rendered in the headless Microsoft Edge and plain file server of
knob_shots.py (no gateway, no engine, so the plots show their axes and no data): the main page's spectrum and
spectrogram from 100 Hz to 10 kHz on the logarithmic axis and from 1 kHz to 5 kHz on the linear one, and the Generator
page's preview spectrum from Auto to 10 kHz. Prints each choice as the page reads it and the page's errors in the calls.

Usage: python frange_shots.py <repository root> <out dir>"""
import asyncio
import sys
from pathlib import Path

sys.argv = [sys.argv[0], sys.argv[1], sys.argv[2]]
sys.path.insert(0, sys.argv[1] + "/notes/framework/scripts_archive/knob")
import knob_shots as ks  # noqa: E402

OUT = Path(sys.argv[2])


def choose(pairs, redraw):
    sets = "; ".join(f"document.getElementById('{k}').value = '{v}'" for k, v in pairs)
    reads = " + ' / ' + ".join(f"document.getElementById('{k}').value" for k, _ in pairs)
    return f"(() => {{ try {{ {sets}; {redraw}; return {reads}; }} catch (e) {{ return 'error: ' + e; }} }})()"


async def run():
    async with ks.ClientSession() as http:
        await ks.prc.wait_for_page(http, f"http://127.0.0.1:{ks.PORT}/")
        cdp, ws, task = await ks.page(http, "/")
        for name, pairs in (("log_100_10k", [("xaxis", "log"), ("f-lo", "100"), ("f-hi", "10000")]),
                            ("lin_1k_5k", [("xaxis", "lin"), ("f-lo", "1000"), ("f-hi", "5000")])):
            said = await cdp.js(choose(pairs, "requestDraw()"))
            print(f"main page {name}: {said}")
            await asyncio.sleep(0.6)
            await ks.shot(cdp, OUT / f"main_spectrum_{name}.png", "spectrum", 4)
            await ks.shot(cdp, OUT / f"main_spectrogram_{name}.png", "spectrogram", 4)
        task.cancel()
        await ws.close()
        cdp, ws, task = await ks.page(http, "/generator")
        said = await cdp.js(choose([("pv-fmin", "auto"), ("pv-fmax", "10000")], "requestPlots.now('freq')"))
        print(f"generator preview: {said}")
        await asyncio.sleep(0.6)
        await ks.shot(cdp, OUT / "generator_preview_auto_10k.png", "pfreq", 4)
        task.cancel()
        await ws.close()


ks.run = run

if __name__ == "__main__":
    ks.main()
