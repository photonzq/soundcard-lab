"""The interactions of usability review Sections 5 to 9 (notes/framework/usability_review.md) in a headless Microsoft
Edge against the engine and the gateway (page_render_check.py's start-up, with its run() replaced). Run it with
--silent: the engine opens no output stream and nothing is played; the input still gives the main page its readouts.

On the main page: Hold names its state and the gateway follows; a value selected in a readout stays selected while
readouts arrive, and the readout's elements stay; a plot closed with its Close button and a view setting stay across a
reload; a new input mode asks first while the average holds frames, and a No sends nothing and puts the mode back; the
trigger level's step follows the vertical range. On the generator page: Escape on the page shuts the open dialog, and
the source level's label follows the kind. On the Lock-in page: Hold freezes the statistics and Resume lets them go on;
the controller's labels and bounds follow the actuator in degrees. On the Meters page: Reset Leq and holds asks first.
Every page is checked for JavaScript errors, and a screenshot is saved after each part.

    python frontend/checks/usability_interactions_check.py --silent [--port 8767] [--cdp-port 9333] [--out DIR]"""
import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import page_render_check as prc  # noqa: E402
from aiohttp import ClientSession  # noqa: E402

# window.confirm answered by the check: the questions are kept in window._asked, and window._answer is the reply
CONFIRM = "window._asked = []; window._answer = false; window.confirm = t => { window._asked.push(t); return window._answer; }; 1"


async def open_page(cdp, args, path, wait=3.0):
    await cdp.call("Page.navigate", url=f"http://127.0.0.1:{args.port}{path}")
    await asyncio.sleep(wait)
    await cdp.js(CONFIRM)


async def main_page(cdp, args, out):
    n_err = len(cdp.errors)
    await open_page(cdp, args, "/")
    js = cdp.js

    # Hold names its state, the gateway takes it, and the plots say so (usability review 6.8)
    first = await js("document.getElementById('run').textContent")
    prc.check("Hold reads 'Hold plots' while the plots run", first == "Hold plots", first)
    await js("document.getElementById('run').click()")
    await asyncio.sleep(1.5)
    held = json.loads(await js("JSON.stringify({text: document.getElementById('run').textContent, "
                               "running: state.running})"))
    prc.check("after Hold the button reads 'Resume plots' and the gateway's state says held",
              held["text"] == "Resume plots" and held["running"] is False, json.dumps(held))
    await cdp.shot(out / "main_1_held.png")
    await js("document.getElementById('run').click()")
    await asyncio.sleep(1.5)
    back = json.loads(await js("JSON.stringify({text: document.getElementById('run').textContent, "
                               "running: state.running})"))
    prc.check("Resume plots runs them again", back["text"] == "Hold plots" and back["running"] is not False,
              json.dumps(back))

    # A selected value stays selected while readouts arrive; the readout's elements stay (usability review 7)
    sel = await js("""(() => {
        const el = document.querySelector('#peaks .fw') || document.querySelector('#m-wave td.num');
        if (!el) return 'no readout';
        window._selEl = el; window._selText = el.textContent;
        const r = document.createRange(); r.selectNodeContents(el);
        getSelection().removeAllRanges(); getSelection().addRange(r);
        return el.textContent; })()""")
    prc.check("a readout value can be selected", sel != "no readout" and getattr(sel, "strip", lambda: "")() != "",
              str(sel))
    await asyncio.sleep(2.0)
    kept = json.loads(await js("JSON.stringify({still: document.contains(window._selEl), "
                               "selected: getSelection().toString(), text: window._selEl.textContent})"))
    prc.check("two seconds of readouts later the selection and its text are unchanged",
              kept["still"] and kept["selected"] == sel and kept["text"] == sel, json.dumps(kept))
    await js("getSelection().removeAllRanges(); window._peaksBefore = document.getElementById('peaks').textContent; "
             "window._firstP = document.querySelector('#peaks p'); 1")
    await asyncio.sleep(2.0)
    moved = json.loads(await js("JSON.stringify({same: !window._firstP || document.contains(window._firstP), "
                                "changed: document.getElementById('peaks').textContent !== window._peaksBefore})"))
    prc.check("without a selection the readout goes on, in the same elements (1 = same element)",
              moved["same"], json.dumps(moved))

    # The trigger level's step follows the vertical range (the owner's decision on review 9)
    steps = {}
    for rng in ("1", "0.01", "0.001"):
        await js(f"{prc.SET}('vrange', '{rng}')")
        await asyncio.sleep(0.6)
        steps[rng] = await js("document.getElementById('tlevel').step")
    prc.check("the trigger level's step on +-1, +-0.01 and +-0.001 FS is 0.001, 0.00001 and 0.000001",
              steps == {"1": "0.001", "0.01": "0.00001", "0.001": "0.000001"}, json.dumps(steps))
    await js(f"{prc.SET}('vrange', '1')")

    # A new input mode asks first while the average holds frames; a No sends nothing (usability review 5.3)
    await js(f"{prc.SET}('avg', 'linear:count')")
    await js(f"{prc.SET}('avg-count', '200')")
    await asyncio.sleep(3.0)
    before = json.loads(await js("JSON.stringify({mode: document.getElementById('in-mode').value, seg: lastSegments, "
                                 "msg: state.input_message})"))
    other = "default" if before["mode"] != "default" else "raw"
    await js(f"window._answer = false; {prc.SET}('in-mode', '{other}')")
    await asyncio.sleep(1.5)
    after = json.loads(await js("JSON.stringify({asked: window._asked, mode: document.getElementById('in-mode').value, "
                                "msg: state.input_message})"))
    prc.check("a new input mode during an average asks first, naming the FFT frames",
              len(after["asked"]) == 1 and "FFT frames" in after["asked"][0], json.dumps(after["asked"]))
    prc.check("a No leaves the input as it was (mode shown, no reopening)",
              after["mode"] == before["mode"] and after["msg"] == before["msg"], json.dumps([before, after]))
    await js(f"{prc.SET}('avg', 'none:unbounded')")
    await cdp.shot(out / "main_2_after_prompt.png")

    # Close remembered, and a view setting, across a reload (usability review 8)
    await js(f"{prc.SET}('xaxis', 'lin')")
    await js("document.querySelector('.caption[data-panel=\"scope\"] button[data-act=\"close\"]').click()")
    await asyncio.sleep(1.0)
    await open_page(cdp, args, "/")
    kept = json.loads(await js("JSON.stringify({scope: document.getElementById('show-scope').checked, "
                               "shown: document.getElementById('scope-panel') ? "
                               "getComputedStyle(document.getElementById('scope-panel')).display : 'n/a', "
                               "xaxis: document.getElementById('xaxis').value})"))
    prc.check("after a reload the scope closed with its Close button stays closed, the linear axis stays",
              kept["scope"] is False and kept["shown"] == "none" and kept["xaxis"] == "lin", json.dumps(kept))
    await cdp.shot(out / "main_3_reloaded.png")
    await js(f"document.getElementById('show-scope').checked = true; "
             f"document.getElementById('show-scope').dispatchEvent(new Event('change')); {prc.SET}('xaxis', 'log')")
    await asyncio.sleep(0.5)
    prc.check("main page: no JavaScript errors", len(cdp.errors) == n_err, "; ".join(cdp.errors[n_err:n_err + 3]))


async def generator_page(cdp, args, out):
    n_err = len(cdp.errors)
    await open_page(cdp, args, "/generator")
    js = cdp.js

    async def until(expr, seconds=5.0):
        t0 = time.monotonic()
        while time.monotonic() - t0 < seconds:
            if await js(expr):
                return True
            await asyncio.sleep(0.2)
        return False

    # A source's row exists only once the user adds it (interfaces.md, Section 25.4): Add takes tone 2 first, and
    # Convert makes it source 1 (row 1), whose settings dialog is the source dialog with its Kind list.
    await js("ws.send(JSON.stringify({type: 'generator_rows', action: 'add'})); 1")
    added = await until("!!(state && state.generator && state.generator.added.includes('tone1'))")
    await js("ws.send(JSON.stringify({type: 'generator_rows', action: 'convert', slot: 'tone1', kind: 'wave'})); 1")
    converted = await until("!!(state && state.generator && state.generator.rows.includes('source0'))")
    prc.check("a row added and converted to a source (source 1)", added and converted,
              f"added {added}, converted {converted}")
    await asyncio.sleep(0.3)
    await js("openDialog(1); 1")
    await asyncio.sleep(0.5)
    labels = {}
    for kind in ("wave", "white", "multitone"):
        await js(f"{prc.SET}('d-kind', '{kind}')")
        await asyncio.sleep(0.4)
        labels[kind] = await js("document.querySelector('label[for=\"d-level\"]').textContent")
    prc.check("the source level's label follows the kind (peak, rms re a full-scale sine, the peak of the tones' sum)",
              labels == {"wave": "Peak level (dBFS)", "white": "RMS level (dBFS, a full-scale sine is 0)",
                         "multitone": "Peak level of the sum (dBFS)"}, json.dumps(labels))
    await js(f"{prc.SET}('d-kind', 'wave')")
    await cdp.shot(out / "generator_1_dialog.png")
    await js("document.body.focus(); document.body.dispatchEvent(new KeyboardEvent('keydown', "
             "{key: 'Escape', bubbles: true})); 1")
    await asyncio.sleep(0.3)
    prc.check("Escape on the page shuts the open dialog",
              await js("!document.getElementById('src-dialog').open"), "")
    # the row added for the check goes again, so the gateway's rows are as they were
    await js("ws.send(JSON.stringify({type: 'generator_rows', action: 'remove', slot: 'source0'})); 1")
    prc.check("the row added for the check removed again",
              await until("!!(state && state.generator && !state.generator.rows.includes('source0'))"), "")
    prc.check("generator page: no JavaScript errors", len(cdp.errors) == n_err, "; ".join(cdp.errors[n_err:n_err + 3]))


async def lockin_page(cdp, args, out):
    n_err = len(cdp.errors)
    await open_page(cdp, args, "/lockin")
    js = cdp.js
    # one demodulator on a fixed oscillator, which needs no output
    for fid, v in (("li-demod", "0"), ("li-input", "single"), ("li-a", "1"), ("li-ref", "oscillator"),
                   ("li-freq", "1000"), ("li-tau", "0.05")):
        await js(f"{prc.SET}('{fid}', '{v}')")
    await js("document.getElementById('li-set').click()")
    await asyncio.sleep(4.0)
    rows = await js("document.querySelectorAll('#li-stats tr').length")
    prc.check("a demodulator on gives a statistics row", rows >= 1, str(rows))
    colour = await js("document.querySelector('#li-read tr td').style.color")
    prc.check("its number is written in its colour (the colour key)", "--ch1" in (colour or ""), str(colour))
    await js("document.getElementById('li-hold').click()")
    await asyncio.sleep(0.3)
    t0 = await js("document.getElementById('li-stats').textContent")
    await asyncio.sleep(2.0)
    t1 = await js("document.getElementById('li-stats').textContent")
    hold_text = await js("document.getElementById('li-hold').textContent")
    prc.check("Hold freezes the statistics (text unchanged over 2 s) and reads 'Resume plots'",
              t0 == t1 and hold_text == "Resume plots", hold_text)
    await cdp.shot(out / "lockin_1_held.png")
    await js("document.getElementById('li-hold').click()")
    await asyncio.sleep(2.5)
    t2 = await js("document.getElementById('li-stats').textContent")
    prc.check("Resume lets the statistics go on (text changed)", t2 != t1, "")
    # the controller's units in degrees (usability review 6.1); nothing is sent
    await js("document.getElementById('li-fb-box').open = true; 1")
    await js(f"{prc.SET}('li-c-q', 'phase')")
    await js(f"{prc.SET}('li-c-act', 'phase')")
    c = json.loads(await js("JSON.stringify({kp: document.getElementById('li-c-kp-label').textContent, "
                            "ki: document.getElementById('li-c-ki-label').textContent, "
                            "min: document.getElementById('li-c-min').value, max: document.getElementById('li-c-max').value, "
                            "lo: document.getElementById('li-c-min').min, hi: document.getElementById('li-c-min').max, "
                            "slew: document.getElementById('li-c-slew-label').textContent})"))
    prc.check("a phase held by the tone's phase: gains in degrees per degree, limits -180 to 180 within -360 to 360",
              c["kp"] == "Proportional gain (° per °)" and c["ki"] == "Integral gain (° per ° per s)"
              and float(c["min"]) == -180 and float(c["max"]) == 180 and c["lo"] == "-360" and c["hi"] == "360"
              and c["slew"] == "Slew limit (° per s, 0: none)", json.dumps(c, ensure_ascii=False))
    await cdp.shot(out / "lockin_2_controller.png")
    await js(f"{prc.SET}('li-c-act', 'amplitude')")
    await js(f"{prc.SET}('li-c-q', 'r')")
    await js("document.getElementById('li-off').click()")
    await asyncio.sleep(0.5)
    prc.check("lock-in page: no JavaScript errors", len(cdp.errors) == n_err, "; ".join(cdp.errors[n_err:n_err + 3]))


async def meters_page(cdp, args, out):
    n_err = len(cdp.errors)
    await open_page(cdp, args, "/meters")
    js = cdp.js
    msg0 = await js("document.getElementById('mt-msg').textContent")
    await js("window._answer = false; document.getElementById('mt-reset').click(); 1")
    await asyncio.sleep(1.5)
    r = json.loads(await js("JSON.stringify({asked: window._asked, msg: document.getElementById('mt-msg').textContent})"))
    prc.check("Reset Leq and holds asks first, and a No resets nothing",
              len(r["asked"]) == 1 and "history line" in r["asked"][0] and r["msg"] == msg0, json.dumps(r))
    btn = json.loads(await js("JSON.stringify({set: document.querySelector('.meter-set').textContent, "
                              "setTitle: document.querySelector('.meter-set').title, "
                              "rm: document.querySelector('.meter-close').textContent, "
                              "rmTitle: document.querySelector('.meter-close').title})"))
    prc.check("a meter's buttons: the Settings glyph and '×' titled 'Remove …' (ui_audit.md, SHR-18)",
              btn["set"] == "\ue713" and btn["setTitle"] == "Settings" and btn["rm"] == "×" and
              btn["rmTitle"].startswith("Remove "), json.dumps(btn, ensure_ascii=False))
    drag = await js("[document.querySelector('.meter').draggable, document.querySelector('.meter-head').draggable]")
    prc.check("a meter moves by its head only (panel not draggable, head draggable)", drag == [False, True],
              json.dumps(drag))
    await cdp.shot(out / "meters_1.png")
    prc.check("meters page: no JavaScript errors", len(cdp.errors) == n_err, "; ".join(cdp.errors[n_err:n_err + 3]))


async def run(args, out):
    async with ClientSession() as http:
        t0 = time.monotonic()
        while True:
            try:
                targets = await (await http.get(f"http://127.0.0.1:{args.cdp_port}/json/list")).json()
                page = next(t for t in targets if t.get("type") == "page")
                break
            except (OSError, StopIteration, ValueError):
                if time.monotonic() - t0 > 20:
                    raise
                await asyncio.sleep(0.3)
        ws = await http.ws_connect(page["webSocketDebuggerUrl"], max_msg_size=64 * 1024 * 1024)
        cdp = prc.Cdp(ws)
        task = asyncio.create_task(cdp.pump())
        for method in ("Runtime.enable", "Log.enable", "Page.enable"):
            await cdp.call(method)
        await cdp.call("Emulation.setDeviceMetricsOverride", width=args.width, height=args.height,
                       deviceScaleFactor=1, mobile=False)
        await prc.wait_for_page(http, f"http://127.0.0.1:{args.port}/")
        for part in (main_page, generator_page, lockin_page, meters_page):
            print(part.__name__.replace("_", " "))
            try:
                await part(cdp, args, out)
            except Exception as e:  # one part's failure is reported, and the others still run
                prc.check(f"{part.__name__} ran to its end", False, repr(e))
        task.cancel()


prc.run = run
if __name__ == "__main__":
    sys.exit(prc.main())
