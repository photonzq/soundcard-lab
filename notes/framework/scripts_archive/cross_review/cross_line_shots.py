"""The main page's Cross-spectrum box and the Averaging and Cross-spectrum information after the review of the
cross-spectrum (framework_plan.md, Section 101), in the headless Microsoft Edge and plain file server of knob_shots.py
(no gateway, no engine). The box is opened with its spectrum form shown, as with Real part chosen; its line under the
lists gets the text the page writes for 100 frames of HFT144D at 96.875 % overlap, worth 17.7 independent ones, and for
100 frames without overlap; for each it reports whether the text overflows the line's two reserved lines. Then each
information bubble is opened, and scrolled to where it speaks of independent frames (and, for the Cross-spectrum's,
to the correlation forms' Hann frames). Writes screenshots and prints the page's JavaScript errors (the refused
WebSocket is expected).

Usage: python cross_line_shots.py <repository root> <out dir>"""
import asyncio
import sys
from pathlib import Path

sys.argv = [sys.argv[0], sys.argv[1], sys.argv[2]]
sys.path.insert(0, sys.argv[1] + "/notes/framework/scripts_archive/knob")
import knob_shots as ks  # noqa: E402

OUT = Path(sys.argv[2])

OPEN_BOX = """(() => {
    const box = document.getElementById('cross-box');
    box.open = true;
    box.querySelectorAll('[data-crosson]').forEach(e => { e.hidden = false; });
    box.querySelectorAll('[data-crossform="corr"]').forEach(e => { e.hidden = true; });
    box.querySelectorAll('[data-crossform="spec"]').forEach(e => { e.hidden = false; });
    box.id = box.id || 'cross-box';
    return 'ok'; })()"""

# the wordings measured: the line before the review, and candidates
WORDINGS = {
    "before": "`Noise the two channels do not share: about ${fnum(db, 2, 1, false)} dB below one channel's own floor ` + "
              "`after ${fnum(m, 6, 0, false)} FFT frames.`",
    "worth_own": "`Noise the two channels do not share: about ${fnum(db, 2, 1, false)} dB below one channel's own floor; ` + "
                 "`worth ${fnum(m, 6, 1, false)} independent frames.`",
    "worth": "`Noise the two channels do not share: about ${fnum(db, 2, 1, false)} dB below one channel's floor, ` + "
             "`worth ${fnum(m, 6, 1, false)} independent frames.`",
}
LINE = """((db, m) => {
    const el = document.getElementById('cross-info');
    showIn(el, %s);
    el.scrollIntoView({block: 'center'});
    return el.scrollHeight + ' px of text in ' + el.clientHeight + ' px; ' + el.textContent; })(%s, %s)"""


async def run():
    async with ks.ClientSession() as http:
        await ks.prc.wait_for_page(http, f"http://127.0.0.1:{ks.PORT}/")
        cdp, ws, task = await ks.page(http, "/")
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1100, deviceScaleFactor=1, mobile=False)
        print("open:", await cdp.js(OPEN_BOX))
        for wording, text in WORDINGS.items():
            for name, db, m in (("overlap", 6.24, 17.68), ("no_overlap", 10.0, 100.0)):
                print(f"{wording}, {name}: {await cdp.js(LINE % (text, db, m))}")
                await asyncio.sleep(0.3)
                await ks.shot(cdp, OUT / f"cross_box_{wording}_{name}.png", "cross-box", 4)
        for pop in ("avg-help", "cross-help"):
            await cdp.js(f"(() => {{ const p = document.getElementById('{pop}'); p.showPopover(); p.style.left = '40px'; "
                         "p.style.top = '40px'; return 'ok'; })()")
            await asyncio.sleep(0.4)
            await ks.shot(cdp, OUT / f"{pop}.png")
            # scrolled to the overlap's part: the first text that names it
            await cdp.js(f"(() => {{ const p = document.getElementById('{pop}'); const t = p.textContent; "
                         "const i = t.indexOf('independent frames'); p.scrollTop = Math.max(0, p.scrollHeight * i / "
                         "t.length - 60); return i; })()")
            await asyncio.sleep(0.3)
            await ks.shot(cdp, OUT / f"{pop}_overlap.png")
            if pop == "cross-help":  # and to the correlation forms' Hann frames and the phase transform
                await cdp.js(f"(() => {{ const p = document.getElementById('{pop}'); const t = p.textContent; "
                             "const i = t.indexOf('frames of their own'); p.scrollTop = Math.max(0, p.scrollHeight * i / "
                             "t.length - 60); return i; })()")
                await asyncio.sleep(0.3)
                await ks.shot(cdp, OUT / f"{pop}_correlation.png")
            await cdp.js(f"document.getElementById('{pop}').hidePopover()")
        task.cancel()
        await ws.close()


ks.run = run

if __name__ == "__main__":
    ks.main()
