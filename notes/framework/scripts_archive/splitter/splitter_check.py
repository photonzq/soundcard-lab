"""Check of the movable separators between the plots and the side bars (frontend/web/splitter.js; interfaces.md,
Section 9.5) in a headless Microsoft Edge with a fresh profile, the pages served from disk by a plain file server (no
gateway, no engine), on the main page, the Lock-in page, the FRA page (its side bar on the left), the Sweeps page (a
side bar on each side) and the Impedance page. On each page and side bar, with the mouse driven over the DevTools
protocol:

1. one separator per side bar, shown in a 1600 px window;
2. a drag of 120 px: while the button is held only the guide line moves, the side bar and the plots' first canvas
   keep their widths (nothing is laid out again); on release the side bar takes the new width, within a pixel, and
   the canvas follows;
3. the width is kept across a reload;
4. a drag far beyond the limits stops at them: the plots keep at least 400 px, the side bar at least 80 % of its
   usual width;
5. the arrow keys move the separator by 16 px; Home, and a double click, give the usual width back;
6. in a 700 px window, where the FRA page stacks its side bar above the plots, the separator hides.

On the Generator page, whose block diagram stands in a panel above the preview (framework_plan.md, Section 100.11), the
separator across the page between them: one, and no side bar's; a drag of 120 px down moves only the guide line while
the button is held, and on release the panel is 120 px taller and the plots lower by as much; the height is kept across
a reload; a drag far down leaves the plots their 240 px and one far up the panel its 120 px; the arrow key down moves it
by 16 px; Home and a double click give the panel its own height again.

Each check prints its value, the reference, the error and the tolerance, as the other checks do.
Usage: python splitter_check.py <repository root>"""
import asyncio
import json
import sys
from pathlib import Path

REPO = Path(sys.argv[1])
sys.argv = [sys.argv[0], str(REPO), str(REPO / "notes" / "framework" / "scripts_archive" / "splitter")]
sys.path.insert(0, str(REPO / "notes" / "framework" / "scripts_archive" / "knob"))
import knob_shots as ks  # noqa: E402
from aiohttp import web  # noqa: E402

FAILED = []
PAGES = ["/", "/lockin", "/fra", "/sweeps", "/impedance"]


def check(name, value, reference, tolerance):
    err = abs(value - reference)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value}, reference {reference}, error {err:.3g}, "
          f"tolerance {tolerance}")


def static_server():
    root = REPO / "frontend" / "web"
    app = web.Application()
    app.router.add_get("/", lambda r: web.FileResponse(root / "index.html"))
    for page in ("lockin", "fra", "sweeps", "impedance", "generator", "files", "filters", "meters", "calibration"):
        app.router.add_get(f"/{page}", lambda r, p=page: web.FileResponse(root / f"{p}.html"))
    app.router.add_get("/theme.css", lambda r: web.Response(text="", content_type="text/css"))
    app.router.add_static("/static/", root)
    return app


async def js(cdp, code):
    return json.loads(await cdp.js(f"JSON.stringify((() => {{ {code} }})())"))


async def mouse(cdp, kind, x, y, buttons=1, clicks=1):
    await cdp.call("Input.dispatchMouseEvent", type=kind, x=x, y=y, button="left", buttons=buttons,
                   clickCount=clicks)


async def key(cdp, name, code):
    for kind in ("keyDown", "keyUp"):
        await cdp.call("Input.dispatchKeyEvent", type=kind, key=name, code=name, windowsVirtualKeyCode=code)
    await asyncio.sleep(0.2)


STATE = """
    const seps = [...document.querySelectorAll('.splitter')];
    const asides = [...document.querySelectorAll('main > aside')];
    const plots = document.querySelector('main > .plots');
    const canvas = plots ? plots.querySelector('canvas') : null;
    return {seps: seps.map(s => { const r = s.getBoundingClientRect(); return {x: r.x + r.width / 2,
                                  y: r.y + r.height / 2, hidden: s.hidden || r.width === 0}; }),
            asides: asides.map(a => Math.round(a.getBoundingClientRect().width * 10) / 10),
            usual: asides.map(a => { const w = a.style.width; a.style.width = ''; const u = a.getBoundingClientRect().width;
                                     a.style.width = w; return Math.round(u * 10) / 10; }),
            plots: plots ? Math.round(plots.getBoundingClientRect().width) : 0,
            canvas: canvas ? Math.round(canvas.getBoundingClientRect().width) : 0,
            guides: document.querySelectorAll('.splitter-guide').length};
"""


async def page_checks(http, cdp, path):
    print(f"page {path}")
    await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1000, deviceScaleFactor=1, mobile=False)
    await cdp.call("Page.navigate", url=f"http://127.0.0.1:{ks.PORT}{path}")
    await asyncio.sleep(2.0)
    await cdp.js("localStorage.clear(); 0")
    await cdp.call("Page.reload")
    await asyncio.sleep(2.0)
    s = await js(cdp, STATE)
    check(f"{path}: one separator per side bar ({len(s['asides'])} side bars)", len(s["seps"]), len(s["asides"]), 0)
    check(f"{path}: the separators shown in a 1600 px window (count hidden)", sum(x["hidden"] for x in s["seps"]), 0, 0)
    for i, sep in enumerate(s["seps"]):
        name = f"{path}, side bar {i + 1}"
        right = await js(cdp, f"const a = document.querySelectorAll('main > aside')[{i}]; "
                              f"return !!(document.querySelector('main > .plots').compareDocumentPosition(a) & "
                              f"Node.DOCUMENT_POSITION_FOLLOWING);")
        w0, c0 = s["asides"][i], s["canvas"]
        dx = -120 if right else 120  # widen the side bar by 120 px
        await mouse(cdp, "mouseMoved", sep["x"], sep["y"], buttons=0)
        await mouse(cdp, "mousePressed", sep["x"], sep["y"])
        for k in range(1, 7):
            await mouse(cdp, "mouseMoved", sep["x"] + dx * k / 6, sep["y"])
        await asyncio.sleep(0.2)
        mid = await js(cdp, STATE)
        check(f"{name}: while dragging, a guide line shown", mid["guides"], 1, 0)
        check(f"{name}: while dragging, the side bar keeps its width (px)", mid["asides"][i], w0, 0.5)
        check(f"{name}: while dragging, the plots' canvas keeps its width (px)", mid["canvas"], c0, 0)
        await mouse(cdp, "mouseReleased", sep["x"] + dx, sep["y"], buttons=0)
        await asyncio.sleep(0.4)
        after = await js(cdp, STATE)
        check(f"{name}: on release, the side bar 120 px wider (px)", after["asides"][i] - w0, 120, 1)
        check(f"{name}: and the guide line gone", after["guides"], 0, 0)
        if c0:  # a page with two plots side by side (Lock-in) gives each part of the width
            check(f"{name}: the plots' first canvas narrower, by up to the same (1 = yes; {c0 - after['canvas']} px)",
                  1 if 0 < c0 - after["canvas"] <= 122 else 0, 1, 0)
        await cdp.call("Page.reload")
        await asyncio.sleep(2.0)
        again = await js(cdp, STATE)
        check(f"{name}: the width kept across a reload (px)", again["asides"][i], after["asides"][i], 1)
        # far beyond the limits: both ways
        sep = again["seps"][i]
        for far, what in ((dx * 20, "wide"), (-dx * 20, "narrow")):
            await mouse(cdp, "mousePressed", sep["x"], sep["y"])
            await mouse(cdp, "mouseMoved", sep["x"] + far, sep["y"])
            await mouse(cdp, "mouseReleased", sep["x"] + far, sep["y"], buttons=0)
            await asyncio.sleep(0.4)
            lim = await js(cdp, STATE)
            if what == "wide":
                check(f"{name}: dragged far wider: the plots keep at least 400 px (1 = yes; {lim['plots']} px)",
                      1 if lim["plots"] >= 399 else 0, 1, 0)
            else:
                check(f"{name}: dragged far narrower: 80 % of the usual width (px)", lim["asides"][i],
                      round(0.8 * lim["usual"][i]), 1)
            sep = lim["seps"][i]
        # the keyboard and the double click
        await cdp.js(f"document.querySelectorAll('.splitter')[{i}].focus(); 0")
        await key(cdp, "Home", 36)
        home = await js(cdp, STATE)
        check(f"{name}: Home gives the usual width (px)", home["asides"][i], home["usual"][i], 0.5)
        await key(cdp, "ArrowLeft", 37)
        k1 = await js(cdp, STATE)
        check(f"{name}: the left arrow moves the separator 16 px left (side bar width change, px)",
              k1["asides"][i] - home["asides"][i], 16 if right else -16, 0.5)
        sep = k1["seps"][i]
        await mouse(cdp, "mousePressed", sep["x"], sep["y"], clicks=1)
        await mouse(cdp, "mouseReleased", sep["x"], sep["y"], buttons=0, clicks=1)
        await mouse(cdp, "mousePressed", sep["x"], sep["y"], clicks=2)
        await mouse(cdp, "mouseReleased", sep["x"], sep["y"], buttons=0, clicks=2)
        await asyncio.sleep(0.4)
        dbl = await js(cdp, STATE)
        check(f"{name}: a double click gives the usual width (px)", dbl["asides"][i], dbl["usual"][i], 0.5)
        s = dbl
    if path == "/fra":
        await cdp.call("Emulation.setDeviceMetricsOverride", width=700, height=1000, deviceScaleFactor=1, mobile=False)
        await asyncio.sleep(0.6)
        narrow = await js(cdp, STATE)
        check("/fra in a 700 px window: the separator hidden (count hidden)",
              sum(x["hidden"] for x in narrow["seps"]), len(narrow["seps"]), 0)


GEN_STATE = """
    const seps = [...document.querySelectorAll('.splitter-h')];
    const panel = document.getElementById('diagram-panel'), plots = document.querySelector('main > .plots');
    const canvas = document.getElementById('ptime');
    return {seps: seps.map(s => { const r = s.getBoundingClientRect(); return {x: r.x + r.width / 2, y: r.y + r.height / 2,
                                  w: r.width, h: r.height}; }),
            vseps: document.querySelectorAll('.splitter:not(.splitter-h)').length,
            panel: Math.round(panel.getBoundingClientRect().height * 10) / 10,
            usual: (() => { const h = panel.style.height, m = panel.style.maxHeight; panel.style.height = '';
                            panel.style.maxHeight = ''; const u = panel.getBoundingClientRect().height;
                            panel.style.height = h; panel.style.maxHeight = m; return Math.round(u * 10) / 10; })(),
            plots: Math.round(plots.getBoundingClientRect().height * 10) / 10,
            canvas: Math.round(canvas.getBoundingClientRect().height),
            guides: document.querySelectorAll('.splitter-guide').length};
"""


async def generator_checks(cdp):
    print("page /generator")
    await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1000, deviceScaleFactor=1, mobile=False)
    await cdp.call("Page.navigate", url=f"http://127.0.0.1:{ks.PORT}/generator")
    await asyncio.sleep(2.0)
    await cdp.js("localStorage.clear(); 0")
    await cdp.call("Page.reload")
    await asyncio.sleep(2.0)
    s = await js(cdp, GEN_STATE)
    check("/generator: one separator across the page, none beside a side bar (count)", len(s["seps"]) * 10 + s["vseps"],
          10, 0)
    if not s["seps"]:
        return
    sep = s["seps"][0]
    check("/generator: the separator 6 px high", sep["h"], 6, 0.5)
    p0, q0, c0 = s["panel"], s["plots"], s["canvas"]
    await mouse(cdp, "mouseMoved", sep["x"], sep["y"], buttons=0)
    await mouse(cdp, "mousePressed", sep["x"], sep["y"])
    for k in range(1, 7):
        await mouse(cdp, "mouseMoved", sep["x"], sep["y"] + 120 * k / 6)
    await asyncio.sleep(0.2)
    mid = await js(cdp, GEN_STATE)
    check("/generator: while dragging, a guide line shown", mid["guides"], 1, 0)
    check("/generator: while dragging, the panel keeps its height (px)", mid["panel"], p0, 0.5)
    check("/generator: while dragging, the time plot's canvas keeps its height (px)", mid["canvas"], c0, 0)
    await mouse(cdp, "mouseReleased", sep["x"], sep["y"] + 120, buttons=0)
    await asyncio.sleep(0.4)
    after = await js(cdp, GEN_STATE)
    check("/generator: on release, the panel 120 px taller (px)", after["panel"] - p0, 120, 1)
    check("/generator: the plots 120 px lower (px)", q0 - after["plots"], 120, 1)
    check("/generator: and the guide line gone", after["guides"], 0, 0)
    await cdp.call("Page.reload")
    await asyncio.sleep(2.0)
    again = await js(cdp, GEN_STATE)
    check("/generator: the height kept across a reload (px)", again["panel"], after["panel"], 1)
    sep = again["seps"][0]
    for far, what in ((4000, "down"), (-4000, "up")):
        await mouse(cdp, "mousePressed", sep["x"], sep["y"])
        await mouse(cdp, "mouseMoved", sep["x"], sep["y"] + far)
        await mouse(cdp, "mouseReleased", sep["x"], sep["y"] + far, buttons=0)
        await asyncio.sleep(0.4)
        lim = await js(cdp, GEN_STATE)
        if what == "down":
            check(f"/generator: dragged far down: the plots keep 240 px (px)", lim["plots"], 240, 1)
        else:
            check(f"/generator: dragged far up: the panel keeps 120 px (px)", lim["panel"], 120, 1)
        sep = lim["seps"][0]
    await cdp.js("document.querySelector('.splitter-h').focus(); 0")
    await key(cdp, "Home", 36)
    home = await js(cdp, GEN_STATE)
    check("/generator: Home gives the panel its own height (px)", home["panel"], home["usual"], 0.5)
    await key(cdp, "ArrowDown", 40)
    k1 = await js(cdp, GEN_STATE)
    check("/generator: the down arrow moves the separator 16 px down (panel height change, px)",
          k1["panel"] - home["panel"], 16, 0.5)
    sep = k1["seps"][0]
    await mouse(cdp, "mousePressed", sep["x"], sep["y"], clicks=1)
    await mouse(cdp, "mouseReleased", sep["x"], sep["y"], buttons=0, clicks=1)
    await mouse(cdp, "mousePressed", sep["x"], sep["y"], clicks=2)
    await mouse(cdp, "mouseReleased", sep["x"], sep["y"], buttons=0, clicks=2)
    await asyncio.sleep(0.4)
    dbl = await js(cdp, GEN_STATE)
    check("/generator: a double click gives the panel its own height (px)", dbl["panel"], dbl["usual"], 0.5)


async def run():
    async with ks.ClientSession() as http:
        await ks.prc.wait_for_page(http, f"http://127.0.0.1:{ks.PORT}/")
        cdp, ws, task = await ks.page(http, "/")
        for p in PAGES:
            await page_checks(http, cdp, p)
        await generator_checks(cdp)
        errs = [e for e in cdp.errors if "WebSocket" not in str(e) and "404" not in str(e)]
        check(f"the pages' JavaScript errors, apart from the refused WebSocket ({errs[:3]})", len(errs), 0, 0)
        task.cancel()
        await ws.close()
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")


if __name__ == "__main__":
    ks.static_server = static_server
    ks.run = run
    ks.main()
