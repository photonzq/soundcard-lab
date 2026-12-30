"""Check of the plots' heights (frontend/web/splitter.js, the plots' heights; interfaces.md, Section 9.5, item 7) in a
headless Microsoft Edge with a fresh profile, the pages served from disk by a plain file server (no gateway, no
engine), on every page whose plots' column has them. On each page, with the mouse driven over the DevTools protocol:

1. one separator under each plot shown, and none under a plot hidden (most of the FRA page's panels);
2. a drag of 120 px down on the first plot's separator: while the button is held only the guide line moves and the
   plot keeps its height; on release the plot is 120 px taller, within a pixel, and every other plot shown keeps its
   height, the column scrolling when the plots no longer fit;
3. the heights are kept across a reload;
4. a drag far up stops at the plot's least height (its plots' 170 px of plot with their padding and border, and what
   lies above and below them in the plot);
5. the arrow key down makes the plot 16 px taller; a double click gives every plot of the column the page's own
   height again, and so does Home.

On the main page also: a minimized plot hides its separator and is its heading only, and gets its height back when it
opens; while a plot is maximized no separator shows and the maximized plot fills the column. The side bars'
separators (splitter_check.py) stay as they were: one per side bar.

Each check prints its value, the reference, the error and the tolerance, as the other checks do. The file server and
the browser's debugging port take random free ports. With a second argument, a folder, it saves there a screenshot
of the main page with its first plot made taller and the separator under it focused (plot_heights_main.png).
Usage: python plot_heights_check.py <repository root> [<folder for the screenshot>]"""
import asyncio
import json
import random
import sys
from pathlib import Path

REPO = Path(sys.argv[1])
SHOTS = Path(sys.argv[2]) if len(sys.argv) > 2 else None
sys.argv = [sys.argv[0], str(REPO), str(SHOTS or (REPO / "notes" / "framework" / "scripts_archive" / "plot_heights"))]
sys.path.insert(0, str(REPO / "notes" / "framework" / "scripts_archive" / "knob"))
import knob_shots as ks  # noqa: E402
from aiohttp import web  # noqa: E402

FAILED = []
PAGES = ["/", "/fra", "/sweeps", "/filters", "/impedance", "/zoomspectrum", "/lockin", "/generator", "/calibration",
         "/correlation"]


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
    for page in PAGES[1:]:
        app.router.add_get(page, lambda r, p=page: web.FileResponse(root / f"{p[1:]}.html"))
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
    await asyncio.sleep(0.3)


# The plots of the column as splitter.js takes them, each with its separator and its height; the least height of the
# first plot as interfaces.md, Section 9.5, item 7, gives it; the column's scrolling.
STATE = """
    const plots = document.querySelector('main > .plots');
    const isPlot = e => e.classList.contains('panel') && e.classList.contains('plot');
    const items = [...plots.children].filter(e => isPlot(e) || e.querySelector('.panel.plot'));
    const shown = e => !e.hidden && !e.classList.contains('minimized') && getComputedStyle(e).display !== 'none';
    const px = v => parseFloat(v) || 0;
    const own = d => { const c = getComputedStyle(d); return Math.max(170, px(c.minHeight)) + (c.boxSizing === 'border-box'
        ? 0 : px(c.paddingTop) + px(c.paddingBottom) + px(c.borderTopWidth) + px(c.borderBottomWidth)); };
    const leastOf = e => { const h = e.getBoundingClientRect().height;
        const ps = isPlot(e) ? [e] : [...e.querySelectorAll('.panel.plot')];
        return Math.ceil(ps.reduce((m, d) => Math.max(m, h - d.getBoundingClientRect().height + own(d)), 170)); };
    return {items: items.map(e => { const r = e.getBoundingClientRect(); const s = e.nextElementSibling;
                const sr = s && s.classList.contains('plot-sizer') ? s.getBoundingClientRect() : null;
                return {h: Math.round(r.height * 10) / 10, shown: shown(e), sized: e.dataset.plotH !== undefined,
                        sep: sr ? {x: sr.x + sr.width / 2, y: sr.y + sr.height / 2, hidden: s.hidden || sr.height === 0}
                                : null}; }),
            seps: document.querySelectorAll('.plot-sizer').length,
            sideSeps: document.querySelectorAll('.splitter:not(.splitter-h)').length,
            asides: document.querySelectorAll('main > aside').length,
            least: items.length ? leastOf(items[0]) : 0,
            scroll: plots.scrollHeight > plots.clientHeight + 1,
            guides: document.querySelectorAll('.splitter-guide').length};
"""


async def top_of(cdp, n):
    """Scrolls the column so that the separator of plot n is in view, and returns its centre."""
    await cdp.js(f"(() => {{ const p = document.querySelector('main > .plots'); const isPlot = e => "
                 f"e.classList.contains('panel') && e.classList.contains('plot'); const it = [...p.children].filter(e => "
                 f"isPlot(e) || e.querySelector('.panel.plot'))[{n}]; it.nextElementSibling.scrollIntoView({{block: "
                 f"'center'}}); return 0; }})()")
    await asyncio.sleep(0.2)
    s = await js(cdp, STATE)
    return s, s["items"][n]["sep"]


async def drag(cdp, sep, dy, steps=6, hold=None):
    await mouse(cdp, "mouseMoved", sep["x"], sep["y"], buttons=0)
    await mouse(cdp, "mousePressed", sep["x"], sep["y"])
    for k in range(1, steps + 1):
        await mouse(cdp, "mouseMoved", sep["x"], sep["y"] + dy * k / steps)
    await asyncio.sleep(0.2)
    mid = await js(cdp, STATE) if hold else None
    await mouse(cdp, "mouseReleased", sep["x"], sep["y"] + dy, buttons=0)
    await asyncio.sleep(0.5)
    return mid


async def page_checks(cdp, path):
    print(f"page {path}")
    await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1000, deviceScaleFactor=1, mobile=False)
    await cdp.call("Page.navigate", url=f"http://127.0.0.1:{ks.PORT}{path}")
    await asyncio.sleep(2.0)
    await cdp.js("localStorage.clear(); 0")
    await cdp.call("Page.reload")
    await asyncio.sleep(2.0)
    s = await js(cdp, STATE)
    shown = [i for i, it in enumerate(s["items"]) if it["shown"]]
    check(f"{path}: a separator under each plot ({len(s['items'])} plots)", s["seps"], len(s["items"]), 0)
    check(f"{path}: separators shown under the plots shown ({len(shown)} shown)",
          sum(1 for it in s["items"] if it["sep"] and not it["sep"]["hidden"]), len(shown), 0)
    check(f"{path}: none shown under a plot hidden (count)",
          sum(1 for it in s["items"] if not it["shown"] and it["sep"] and not it["sep"]["hidden"]), 0, 0)
    check(f"{path}: the side bars' separators as before, one per side bar", s["sideSeps"], s["asides"], 0)
    if not shown:
        return
    n = shown[0]
    s, sep = await top_of(cdp, n)
    before = [it["h"] for it in s["items"]]
    mid = await drag(cdp, sep, 120, hold=True)
    check(f"{path}: while dragging, a guide line shown", mid["guides"], 1, 0)
    check(f"{path}: while dragging, the plot keeps its height (px)", mid["items"][n]["h"], before[n], 0.5)
    after = await js(cdp, STATE)
    check(f"{path}: on release, the plot 120 px taller (px)", after["items"][n]["h"] - before[n], 120, 1)
    check(f"{path}: and the guide line gone", after["guides"], 0, 0)
    for m in shown[1:]:
        check(f"{path}: plot {m + 1} keeps its height (px)", after["items"][m]["h"], before[m], 1)
    await cdp.call("Page.reload")
    await asyncio.sleep(2.0)
    again = await js(cdp, STATE)
    check(f"{path}: the heights kept across a reload (plot {n + 1}, px)", again["items"][n]["h"], after["items"][n]["h"], 1)
    for m in shown[1:]:
        check(f"{path}: and plot {m + 1}'s (px)", again["items"][m]["h"], after["items"][m]["h"], 1)
    # far up: the plot's least height
    s, sep = await top_of(cdp, n)
    await drag(cdp, sep, -2000, steps=3)
    low = await js(cdp, STATE)
    check(f"{path}: dragged far up, the plot at its least height (px)", low["items"][n]["h"], low["least"], 1)
    # far down, beyond the window: the column scrolls, the other plots keep their heights
    s, sep = await top_of(cdp, n)
    await drag(cdp, sep, 1000 - sep["y"] - 4, steps=4)
    big = await js(cdp, STATE)
    if sum(it["h"] for it in big["items"] if it["shown"]) > 900:
        check(f"{path}: the plots taller than the column: it scrolls (1 = yes)", 1 if big["scroll"] else 0, 1, 0)
    for m in shown[1:]:
        check(f"{path}: after the drags, plot {m + 1} still at its height (px)", big["items"][m]["h"], after["items"][m]["h"], 1)
    # the keyboard and the double click
    await cdp.js(f"(() => {{ const p = document.querySelector('main > .plots'); const isPlot = e => "
                 f"e.classList.contains('panel') && e.classList.contains('plot'); [...p.children].filter(e => isPlot(e) || "
                 f"e.querySelector('.panel.plot'))[{n}].nextElementSibling.focus(); return 0; }})()")
    k0 = await js(cdp, STATE)
    await key(cdp, "ArrowDown", 40)
    k1 = await js(cdp, STATE)
    check(f"{path}: the arrow key down makes the plot 16 px taller (px)", k1["items"][n]["h"] - k0["items"][n]["h"], 16, 1)
    await key(cdp, "Home", 36)
    home = await js(cdp, STATE)
    check(f"{path}: Home gives every plot the page's own height (count of plots with a height of their own)",
          sum(1 for it in home["items"] if it["sized"]), 0, 0)
    check(f"{path}: and plot {n + 1} its height before the drags (px)", home["items"][n]["h"], before[n], 1)
    s, sep = await top_of(cdp, n)
    await drag(cdp, sep, 60, steps=2)
    s, sep = await top_of(cdp, n)
    await mouse(cdp, "mousePressed", sep["x"], sep["y"], clicks=1)
    await mouse(cdp, "mouseReleased", sep["x"], sep["y"], buttons=0, clicks=1)
    await mouse(cdp, "mousePressed", sep["x"], sep["y"], clicks=2)
    await mouse(cdp, "mouseReleased", sep["x"], sep["y"], buttons=0, clicks=2)
    await asyncio.sleep(0.5)
    dbl = await js(cdp, STATE)
    check(f"{path}: a double click gives every plot the page's own height (count with a height of their own)",
          sum(1 for it in dbl["items"] if it["sized"]), 0, 0)
    check(f"{path}: and plot {n + 1} its height before the drags (px)", dbl["items"][n]["h"], before[n], 1)
    if path == "/":
        await main_page_folds(cdp)
        if SHOTS:
            await cdp.js("localStorage.clear(); 0")
            await cdp.call("Page.reload")
            await asyncio.sleep(2.0)
            s, sep = await top_of(cdp, 0)
            await drag(cdp, sep, 120, steps=3)
            await cdp.js("document.querySelector('.plot-sizer').focus(); 0")
            await asyncio.sleep(0.3)
            await ks.shot(cdp, SHOTS / "plot_heights_main.png")


async def main_page_folds(cdp):
    """The main page's minimize and maximize (app.js, setMinimized and setMaximized) with a height chosen."""
    s, sep = await top_of(cdp, 1)
    await drag(cdp, sep, 80, steps=2)
    sized = await js(cdp, STATE)
    h1 = sized["items"][1]["h"]
    await cdp.js("setMinimized('spectrum', true); 0")
    await asyncio.sleep(0.4)
    mn = await js(cdp, STATE)
    check("/: the spectrum minimized: its separator hidden (1 = yes)", 1 if mn["items"][1]["sep"]["hidden"] else 0, 1, 0)
    check("/: and the panel its heading only (1 = under 60 px)", 1 if mn["items"][1]["h"] < 60 else 0, 1, 0)
    await cdp.js("setMinimized('spectrum', false); 0")
    await asyncio.sleep(0.4)
    op = await js(cdp, STATE)
    check("/: opened again, the spectrum at the height chosen (px)", op["items"][1]["h"], h1, 1)
    await cdp.js("setMaximized('spectrum'); 0")
    await asyncio.sleep(0.4)
    mx = await js(cdp, STATE)
    check("/: the spectrum maximized: no separator shown (count)",
          sum(1 for it in mx["items"] if it["sep"] and not it["sep"]["hidden"]), 0, 0)
    col = await js(cdp, "const p = document.querySelector('main > .plots'); return Math.round(p.clientHeight);")
    check("/: and the maximized spectrum fills the column (px)", mx["items"][1]["h"], col, 2)
    await cdp.js("setMaximized(null); 0")
    await asyncio.sleep(0.4)
    back = await js(cdp, STATE)
    check("/: maximized no more, the spectrum at the height chosen (px)", back["items"][1]["h"], h1, 1)
    check("/: and its separator shown again (1 = yes)", 0 if back["items"][1]["sep"]["hidden"] else 1, 1, 0)


async def run():
    async with ks.ClientSession() as http:
        await ks.prc.wait_for_page(http, f"http://127.0.0.1:{ks.PORT}/")
        cdp, ws, task = await ks.page(http, "/")
        for p in PAGES:
            await page_checks(cdp, p)
        errs = [e for e in cdp.errors if "WebSocket" not in str(e) and "404" not in str(e)]
        check(f"the pages' JavaScript errors, apart from the refused WebSocket ({errs[:3]})", len(errs), 0, 0)
        task.cancel()
        await ws.close()
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")


if __name__ == "__main__":
    ks.PORT = ks.prc.free_port(random.randint(20000, 29999))
    ks.CDP = random.randint(30000, 39999)  # knob_shots.main moves it on to a free port
    ks.static_server = static_server
    ks.run = run
    ks.main()
