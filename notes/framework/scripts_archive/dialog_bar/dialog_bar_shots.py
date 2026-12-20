"""The floating dialogs' title bars (frontend/web/header.js, titleBar; style.css, dlg-bar and dlg-close) looked at in a
headless Microsoft Edge with a fresh temporary profile, the pages served by the plain file server of knob_shots.py (no
gateway, no engine; the refused WebSocket connection is expected). Every floating dialog of the main page, the
Generator, Lock-in, FRA and Sweeps pages is opened in turn, by its own opener where one can be called without a running
engine and by show() otherwise. For each it prints the title bar's box, whether the title wraps (the bar taller than 32
px), the close glyph's box and font, the button row left behind (gone, or the buttons it keeps), and writes a screenshot
of the dialog. It then drags the dialog by its bar with the browser's own mouse events (Input.dispatchMouseEvent:
pressed at the bar's left part, moved by +150, +80 in ten steps, released) and prints where it went against where it
should be; drags it far past the window's top left corner and checks it stops 8 px inside; presses the bar's information
icon, where there is one, and checks the dialog did not move; scrolls a dialog taller than its box and checks the bar
stays at the top; and clicks the close glyph and checks the dialog shut. It checks that opening put the focus where it
went before the glyph moved (FOCUS_BEFORE, from a run on the committed files). Then it places the tone dialog against
the right edge and narrows the window to 1280 px, and checks the dialog came back inside; then the three tallest again
in a window 600 px high, where they scroll. Prints the pages' JavaScript errors besides the refused WebSocket and the
paths the file server did not have (the pages' requests to the gateway, as /ws).

Usage: python dialog_bar_shots.py <repository root> <out dir>"""
import asyncio
import json
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO, OUT = Path(sys.argv[1]), Path(sys.argv[2])
sys.argv = [sys.argv[0], sys.argv[1], sys.argv[2]]
sys.path.insert(0, str(REPO / "notes" / "framework" / "scripts_archive" / "knob"))
import knob_shots as ks  # noqa: E402
import page_render_check as prc  # noqa: E402  (on the path through knob_shots)
from aiohttp import ClientSession, web  # noqa: E402

# (page, dialog id, how to open it: JavaScript run in the page, or None for show() at 40, 60)
DIALOGS = {
    "/": [
        ("knob-dialog", "document.getElementById('fold-tone').open = true; "
                        "Knob.open(KNOB_TONE, document.getElementById('freq-knob'))"),
        ("fft-dialog", "document.getElementById('nfft-pick').click()"),
        ("ic-dialog", None),
        ("hdr-settings", "document.getElementById('hdr-settings-open').click()"),
        ("pre-load-dialog", None),
        ("pre-report", None),
    ],
    "/generator": [
        ("src-dialog", None),
        ("tone-dialog", None),
        ("gf-dialog", "GenFilter.open('tone0', 'Tone 1', null)"),
        ("gm-dialog", "GenMod.open('tone0', 'Tone 1', null)"),
    ],
    "/lockin": [
        ("knob-dialog", "Knob.open(KNOB_LI.demod, document.getElementById('li-freq-knob'))"),
    ],
    "/fra": [
        ("fra-sti-dialog", None),
        ("fra-fit-dialog", "fitUi.open()"),
        ("fra-refine-dialog", "document.getElementById('fra-settings').disabled = false; "
                               "document.getElementById('fra-refine-gear').click()"),  # settings wait for the gateway
    ],
    "/sweeps": [
        ("sw-plots-dialog", None),
        ("sw-refine-dialog", "document.getElementById('sw-refine-gear').click()"),
    ],
}

SHORT = {
    "/": [("hdr-settings", "document.getElementById('hdr-settings-open').click()")],
    "/generator": [("gf-dialog", "GenFilter.open('tone0', 'Tone 1', null)")],
    "/fra": [("fra-fit-dialog", "fitUi.open()")],
}

# where the focus went when each dialog opened with the committed header.js and style.css, before the glyph moved
# (this script run on a copy of the pages with those two files, 20 December 2026)
FOCUS_BEFORE = {
    "knob-dialog": "button.knob-digit chosen 0", "fft-dialog": "button.fft-row 8192", "ic-dialog": "ic-title",
    "hdr-settings": "set-audio-about-i", "pre-load-dialog": "pre-go", "pre-report": "pre-report-close",
    "src-dialog": "d-title", "tone-dialog": "t-title", "gf-dialog": "gf-kind", "gm-dialog": "gm-title",
    "fra-sti-dialog": "fra-sti-d-title", "fra-fit-dialog": "fra-fit-about-i",
    "fra-refine-dialog": "fra-refine-threshold-help-i", "sw-plots-dialog": "sw-q-level",
    "sw-refine-dialog": "sw-refine-threshold-help-i",
}

MEASURE = """(() => {
  const d = document.getElementById(ID);
  if (!d) return JSON.stringify({missing: true});
  const box = e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height].map(Math.round); };
  const bar = d.querySelector(':scope > h2.dlg-bar'), close = d.querySelector('button.dlg-close');
  const row = d.querySelector(':scope > .dialog-buttons');
  const info = bar && bar.querySelector('button.info');
  return JSON.stringify({
    open: d.open, dialog: box(d), bar: bar ? box(bar) : null,
    title: bar ? Array.from(bar.childNodes).filter(c => c.tagName !== 'BUTTON' &&
        !(c.classList && c.classList.contains('info-pop'))).map(c => c.textContent).join('').trim() : null,
    close: close ? box(close) : null, closeFont: close ? getComputedStyle(close).fontFamily : null,
    closeId: close ? close.id : null, inBar: close ? close.parentElement === bar : false,
    row: row ? Array.from(row.children).map(b => b.textContent.trim() || b.id) : 'gone',
    info: info ? box(info) : null, scrolls: d.scrollHeight > d.clientHeight + 1,
    focus: (a => a ? (a.id || a.tagName.toLowerCase() + (a.className ? '.' + a.className : '') +
                     (a.textContent ? ' ' + a.textContent.trim().slice(0, 30) : '')) : null)(document.activeElement),
    focusOnClose: document.activeElement === close,
    barBg: bar ? getComputedStyle(bar).backgroundColor : null, cursor: bar ? getComputedStyle(bar).cursor : null});
})()"""


async def measure(cdp, did):
    return json.loads(await cdp.js(MEASURE.replace("ID", json.dumps(did))))


async def mouse(cdp, kind, x, y, buttons=0):
    await cdp.call("Input.dispatchMouseEvent", type=kind, x=x, y=y, button="left" if kind != "mouseMoved" or buttons
                   else "none", buttons=buttons, clickCount=1 if kind != "mouseMoved" else 0)


async def drag(cdp, x0, y0, dx, dy, steps=10):
    await mouse(cdp, "mouseMoved", x0, y0)
    await mouse(cdp, "mousePressed", x0, y0, 1)
    for i in range(1, steps + 1):
        await mouse(cdp, "mouseMoved", x0 + dx * i / steps, y0 + dy * i / steps, 1)
        await asyncio.sleep(0.02)
    await mouse(cdp, "mouseReleased", x0 + dx, y0 + dy)
    await asyncio.sleep(0.1)


def report(what, value, ref, ok):
    print(f"    {what}: {value}  (expected {ref})  {'ok' if ok else 'FAILED'}")
    return ok


async def one(cdp, page, did, how, n):
    await cdp.js("document.querySelectorAll('dialog[open]').forEach(d => d.close()); true")
    if how:
        await cdp.js(f"(() => {{ {how}; return true; }})()")
    else:
        await cdp.js(f"(() => {{ const d = document.getElementById({json.dumps(did)}); d.show(); "
                     "d.style.left = '40px'; d.style.top = '60px'; return true; })()")
    await asyncio.sleep(0.5)
    m = await measure(cdp, did)
    if m.get("missing") or not m["open"]:
        print(f"  {page} {did}: NOT OPEN ({m})")
        return 0, 1
    print(f"  {page} {did}: title {m['title']!r}")
    print(f"    dialog {m['dialog']}, bar {m['bar']}, close {m['close']} ({m['closeId']}, in the bar: {m['inBar']}, "
          f"font {m['closeFont']}), row {m['row']}, bar background {m['barBg']}, cursor {m['cursor']}, "
          f"info icon {m['info']}, scrolls {m['scrolls']}")
    print(f"    focus after opening: {m['focus']}")
    x, y, w, h = m["dialog"]
    await ks.shot(cdp, OUT / f"dlg_{n:02d}_{page.strip('/') or 'main'}_{did}.png")
    # an information icon that took the focus at opening shows its bubble, which stays where it is when the dialog is
    # moved below: shut it, as a press on the bar would
    await cdp.js("document.querySelectorAll('.info-pop').forEach(p => { try { p.hidePopover(); } catch (e) {} }); true")
    r = await cdp.call("Page.captureScreenshot", format="png",
                       clip={"x": max(0, x - 6), "y": max(0, y - 6), "width": w + 12, "height": h + 12, "scale": 1})
    import base64
    (OUT / f"dlg_{n:02d}_{did}_clip.png").write_bytes(base64.b64decode(r["data"]))
    good = bad = 0
    tally = lambda ok: (1, 0) if ok else (0, 1)  # noqa: E731
    checks = []
    checks.append(report("title on one line (bar height)", m["bar"][3], "32 to 34", 32 <= m["bar"][3] <= 34))
    checks.append(report("close glyph in the bar", m["inBar"], True, m["inBar"]))
    # opening focuses what it focused before the glyph moved (FOCUS_BEFORE): the field with autofocus, else the first
    # control (a dialog's focusing steps), the glyph only where it is the dialog's one control
    want = FOCUS_BEFORE.get(did)
    checks.append(report("focus as before the glyph moved", m["focus"], want, m["focus"] == want))
    # drag by the bar's left part, past the title's first letters (a press on the text is a press on the bar)
    bx, by, bw, bh = m["bar"]
    W, H = json.loads(await cdp.js("JSON.stringify([innerWidth, innerHeight])"))
    if x + 150 + w > W - 8 or y + 80 + h > H - 8:  # room to move down and right; else move up and left
        dx, dy = -150, -40
        await cdp.js(f"(() => {{ const d = document.getElementById({json.dumps(did)}); d.style.left = "
                     f"'{max(8, min(400, W - w - 8))}px'; d.style.top = '{max(8, min(200, H - h - 8))}px'; "
                     "return true; })()")
        await asyncio.sleep(0.2)
        m = await measure(cdp, did)
        x, y, w, h = m["dialog"]
        bx, by, bw, bh = m["bar"]
    else:
        dx, dy = 150, 80
    under = await cdp.js(f"(e => e ? (e.id || e.tagName) + ' ' + e.className : 'nothing')"
                         f"(document.elementFromPoint({bx + 12}, {by + bh // 2}))")
    await drag(cdp, bx + 12, by + bh // 2, dx, dy)
    m2 = await measure(cdp, did)
    print(f"    pressed at {bx + 12}, {by + bh // 2} on: {under}")
    # where it should go: moved with the pointer, but no closer than 8 px to an edge (a dialog of the window's
    # height less 16 px cannot move up or down at all)
    ex = max(8, min(x + dx, W - w - 8)) - x
    ey = max(8, min(y + dy, H - h - 8)) - y
    checks.append(report("moved by the drag", (m2["dialog"][0] - x, m2["dialog"][1] - y), (ex, ey),
                         abs(m2["dialog"][0] - x - ex) <= 1 and abs(m2["dialog"][1] - y - ey) <= 1))
    # far past the top left corner: stops 8 px inside
    bx, by = m2["bar"][0], m2["bar"][1]
    await drag(cdp, bx + 12, by + bh // 2, -3000, -3000, 5)
    m3 = await measure(cdp, did)
    checks.append(report("kept inside the window", tuple(m3["dialog"][:2]), (8, 8), tuple(m3["dialog"][:2]) == (8, 8)))
    # a press on the information icon does not drag
    if m3["info"] and m3["info"][2] > 0:  # a hidden icon (the Generator's units note) has no box
        ix, iy, iw, ih = m3["info"]
        await drag(cdp, ix + iw // 2, iy + ih // 2, 100, 100, 4)
        m4 = await measure(cdp, did)
        checks.append(report("info icon press leaves it", tuple(m4["dialog"][:2]), (8, 8),
                             tuple(m4["dialog"][:2]) == (8, 8)))
        await cdp.js("document.querySelectorAll('.info-pop').forEach(p => { try { p.hidePopover(); } catch (e) {} }); "
                     "true")
    # a dialog that scrolls keeps its bar at the top
    if m3["scrolls"]:
        await cdp.js(f"document.getElementById({json.dumps(did)}).scrollTop = 1e6; true")
        await asyncio.sleep(0.2)
        m5 = await measure(cdp, did)
        checks.append(report("bar stays at the top when scrolled", m5["bar"][1] - m5["dialog"][1], 0,
                             abs(m5["bar"][1] - m5["dialog"][1]) <= 1))
        await ks.shot(cdp, OUT / f"dlg_{n:02d}_{did}_scrolled.png", did, 6)
    # hover over the close glyph (the red of the title bar), then click it
    m6 = await measure(cdp, did)
    if m6["close"]:
        cx, cy, cw, ch = m6["close"]
        await mouse(cdp, "mouseMoved", cx + cw / 2, cy + ch / 2)
        await asyncio.sleep(0.2)
        await ks.shot(cdp, OUT / f"dlg_{n:02d}_{did}_hover.png", did, 6)
        await mouse(cdp, "mousePressed", cx + cw / 2, cy + ch / 2, 1)
        await mouse(cdp, "mouseReleased", cx + cw / 2, cy + ch / 2)
        await asyncio.sleep(0.2)
        m7 = await measure(cdp, did)
        checks.append(report("closed by the glyph", m7["open"], False, not m7["open"]))
        await mouse(cdp, "mouseMoved", 5, 5)
    for c in checks:
        g, b = tally(c)
        good += g
        bad += b
    return good, bad


async def run():
    good = bad = 0
    n = 0
    async with ClientSession() as http:
        await prc.wait_for_page(http, f"http://127.0.0.1:{ks.PORT}/")
        for page, dialogs in DIALOGS.items():
            cdp, ws, task = await ks.page(http, page)
            for did, how in dialogs:
                n += 1
                try:
                    g, b = await one(cdp, page, did, how, n)
                except Exception as e:  # noqa: BLE001
                    print(f"  {page} {did}: ERROR {e!r}")
                    g, b = 0, 1
                good += g
                bad += b
            other = [e for e in cdp.errors if "WebSocket" not in e]
            print(f"  {page} JavaScript errors besides the refused WebSocket:", other or "none")
            print(f"  {page} paths the file server did not have:", sorted(set(MISSING)) or "none")
            MISSING.clear()
            task.cancel()
            await ws.close()
        # a narrower window brings an open dialog back inside it: the tone dialog placed against the right edge of a
        # window 1600 px wide, then the window made 1280 px wide
        print("window 1600 -> 1280 px wide")
        cdp, ws, task = await ks.page(http, "/generator")
        await cdp.js("(() => { const d = document.getElementById('tone-dialog'); d.show(); "
                     "d.style.left = (innerWidth - d.offsetWidth - 8) + 'px'; d.style.top = '60px'; return true; })()")
        await asyncio.sleep(0.3)
        before = await measure(cdp, "tone-dialog")
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1280, height=1100, deviceScaleFactor=1, mobile=False)
        await asyncio.sleep(0.5)
        after = await measure(cdp, "tone-dialog")
        want = 1280 - after["dialog"][2] - 8
        ok = report("tone dialog's left after the resize", after["dialog"][0], f"{want} (it was {before['dialog'][0]})",
                    after["dialog"][0] == want)
        good, bad = good + ok, bad + (not ok)
        task.cancel()
        await ws.close()

        # a window 600 px high: the tall dialogs scroll (max-height 100vh - 16 px) and keep their bar at the top
        print("window 1280 x 600")
        for page, dialogs in SHORT.items():
            cdp, ws, task = await ks.page(http, page)
            await cdp.call("Emulation.setDeviceMetricsOverride", width=1280, height=600, deviceScaleFactor=1,
                           mobile=False)
            await asyncio.sleep(0.5)
            for did, how in dialogs:
                n += 1
                try:
                    g, b = await one(cdp, page, did, how, n)
                except Exception as e:  # noqa: BLE001
                    print(f"  {page} {did}: ERROR {e!r}")
                    g, b = 0, 1
                good += g
                bad += b
            task.cancel()
            await ws.close()
    print(f"checks: {good} ok, {bad} failed")


MISSING = []  # paths the file server did not have (the pages' requests to the gateway)


@web.middleware
async def note_missing(request, handler):
    try:
        return await handler(request)
    except web.HTTPNotFound:
        MISSING.append(request.path)
        raise


def static_server():
    root = REPO / "frontend" / "web"
    app = web.Application(middlewares=[note_missing])
    for route, f in (("/", "index"), ("/generator", "generator"), ("/lockin", "lockin"), ("/fra", "fra"),
                     ("/sweeps", "sweeps")):
        app.router.add_get(route, lambda r, f=f: web.FileResponse(root / f"{f}.html"))
    app.router.add_get("/theme.css", lambda r: web.Response(text="", content_type="text/css"))
    app.router.add_static("/static/", root)
    return app


async def run_static():
    runner = web.AppRunner(static_server())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", ks.PORT).start()
    try:
        await run()
    finally:
        await runner.cleanup()


def main():
    # ports of its own, not knob_shots.py's fixed 8847 and 9297: another script on those, run at the same time, would
    # serve these pages or lend its browser (a run here failed so, its pages without title bars)
    ks.PORT = prc.free_port(random.randint(20000, 29999))
    ks.CDP = prc.free_port(random.randint(30000, 39999))  # never a browser left from an earlier run
    OUT.mkdir(parents=True, exist_ok=True)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-"))
    edge = subprocess.Popen([str(prc.EDGE), "--headless=new", "--disable-gpu", "--no-first-run",
                             "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={ks.CDP}", f"--user-data-dir={profile}", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(run_static())
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        prc.stop_edge(profile)  # the launcher hands over to a browser process of its own
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    main()
