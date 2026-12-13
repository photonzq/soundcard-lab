"""The Lock-in page's phase knob rendered in the headless Microsoft Edge and plain file server of knob_shots.py (no
gateway, no engine): the demodulator's phase field with its knob button, the dialog opened on it at 1 degree after one
step, and the dialog after the 100-degree digit has gone round past 180 degrees; then the fast demodulator's phase knob.
Writes screenshots of the page and the dialog and prints the field's values and the page's script errors.

Usage: python phase_knob_shot.py <repository root> <out dir>"""
import asyncio
import sys
from pathlib import Path

sys.argv = [sys.argv[0], sys.argv[1], sys.argv[2]]
sys.path.insert(0, sys.argv[1] + "/notes/framework/scripts_archive/knob")
import knob_shots as ks  # noqa: E402

OUT = Path(sys.argv[2])


async def run():
    async with ks.ClientSession() as http:
        await ks.prc.wait_for_page(http, f"http://127.0.0.1:{ks.PORT}/lockin")
        cdp, ws, task = await ks.page(http, "/lockin")
        await cdp.js("Knob.open(KNOB_LI.phase, document.getElementById('li-phase-knob')); "
                     "document.getElementById('knob-plus').click(); true")
        await asyncio.sleep(0.4)
        print("after one step:", await cdp.js("document.getElementById('li-phase').value"))
        await ks.shot(cdp, OUT / "phase_knob_page.png")
        await ks.shot(cdp, OUT / "phase_knob_dialog.png", "knob-dialog", 4)
        await cdp.js("Knob.choose(2); Knob.step(1); Knob.step(1); true")
        await asyncio.sleep(0.4)
        print("the 100-degree digit up twice:", await cdp.js("document.getElementById('li-phase').value"))
        await ks.shot(cdp, OUT / "phase_knob_wrapped.png", "knob-dialog", 4)
        await cdp.js("Knob.open(KNOB_LI.fastPhase, document.getElementById('li-f-phase-knob')); true")
        await asyncio.sleep(0.4)
        await ks.shot(cdp, OUT / "phase_knob_fast.png")
        print("lock-in page JavaScript errors:", cdp.errors or "none")
        task.cancel()
        await ws.close()


ks.run = run

if __name__ == "__main__":
    ks.main()
