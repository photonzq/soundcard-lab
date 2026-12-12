"""Check of the rule that clipped text is shown whole on hover (frontend/web/header.js; interfaces.md, Section 9.6) in a
headless Microsoft Edge with a fresh profile, the pages served from disk by the file server of splitter_check.py (no
gateway, no engine), on every page. On each page:

1. every element that can cut its text (an ellipsis, a clipped box that does not wrap, a clamp of lines), shown and
   without a title of its own, gets a text far too long for it; the mouse is moved onto it over the DevTools protocol;
   its title must then be its whole text;
2. a text field gets a value longer than it shows; on hover its title must be the value;
3. the first such element gets a short text again; on the next hover its title must be gone;
4. an element with a title of the page's own keeps it on hover, also when its text is cut.

Each check prints its value, the reference, the error and the tolerance.
Usage: python clip_titles_check.py <repository root>"""
import asyncio
import json
import sys
from pathlib import Path

REPO = Path(sys.argv[1])
sys.argv = [sys.argv[0], str(REPO), str(REPO / "notes" / "framework" / "scripts_archive" / "splitter")]
sys.path.insert(0, str(REPO / "notes" / "framework" / "scripts_archive" / "splitter"))
sys.path.insert(0, str(REPO / "notes" / "framework" / "scripts_archive" / "knob"))
import knob_shots as ks  # noqa: E402
import splitter_check as sc  # noqa: E402

PAGES = ["/", "/generator", "/lockin", "/fra", "/sweeps", "/impedance", "/meters", "/files", "/filters", "/calibration"]
LONG = "A text far longer than its box can show, so that it is cut, " * 3 + "and it ends here."

# The elements that can cut their text, shown on the page and without a title of their own: each gets an index in
# data-clip-test and LONG as its text; returns their boxes.
PREPARE = """
    const out = [];
    const all = [...document.querySelectorAll('body *')].filter(el => {
        if (['SELECT', 'CANVAS', 'INPUT', 'TEXTAREA', 'BUTTON', 'svg', 'math', 'OPTION'].includes(el.tagName)) return false;
        if (el.closest('[popover], dialog:not([open]), details:not([open]) > *:not(summary), [hidden]')) return false;
        if (el.children.length) return false;  // a leaf that holds text
        const cs = getComputedStyle(el);
        const cuts = cs.textOverflow === 'ellipsis' || (cs.webkitLineClamp && cs.webkitLineClamp !== 'none') ||
            (cs.overflowX === 'hidden' && cs.whiteSpace === 'nowrap');
        const r = el.getBoundingClientRect();
        return cuts && !el.title && r.width > 8 && r.height > 6 && cs.visibility !== 'hidden';
    });
    all.forEach((el, i) => { el.dataset.clipTest = String(i); el.textContent = LONG; });
    return all.map(el => { el.scrollIntoView({block: 'center'}); const r = el.getBoundingClientRect();
                           return {i: +el.dataset.clipTest, id: el.id || el.className || el.tagName,
                                   x: r.x + Math.min(r.width / 2, 20), y: r.y + r.height / 2}; });
"""


async def hover(cdp, x, y):
    await cdp.call("Input.dispatchMouseEvent", type="mouseMoved", x=5, y=5, buttons=0)
    await cdp.call("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y, buttons=0)
    await asyncio.sleep(0.05)


async def box(cdp, selector):
    return await sc.js(cdp, f"const el = document.querySelector('{selector}'); el.scrollIntoView({{block: 'center'}}); "
                            "const r = el.getBoundingClientRect(); return {x: r.x + Math.min(r.width / 2, 20), "
                            "y: r.y + r.height / 2};")


async def page_checks(cdp, path):
    print(f"page {path}")
    await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1000, deviceScaleFactor=1, mobile=False)
    await cdp.call("Page.navigate", url=f"http://127.0.0.1:{ks.PORT}{path}")
    await asyncio.sleep(2.0)
    found = await sc.js(cdp, f"const LONG = {json.dumps(LONG)};" + PREPARE)
    good, names = 0, []
    for f in found:
        # each element is brought into view again before its hover, since the page may have scrolled
        b = await sc.js(cdp, f"const el = document.querySelector('[data-clip-test=\"{f['i']}\"]'); "
                             "el.scrollIntoView({block: 'center'}); const r = el.getBoundingClientRect(); "
                             "return {x: r.x + Math.min(r.width / 2, 20), y: r.y + r.height / 2};")
        await hover(cdp, b["x"], b["y"])
        t = await sc.js(cdp, f"const el = document.querySelector('[data-clip-test=\"{f['i']}\"]'); "
                             "let e = el; while (e && !e.title) e = e.parentElement; "
                             "return {title: e ? e.title : '', clipped: el.scrollWidth > el.clientWidth + 1 || "
                             "el.scrollHeight > el.clientHeight + 1};")
        if not t["clipped"] or t["title"] == " ".join(LONG.split()):
            good += 1
        else:
            names.append(f"{f['id']}: '{t['title'][:40]}'")
    sc.check(f"{path}: cut texts shown whole on hover ({len(found)} elements; not: {names[:3]})", good, len(found), 0)
    # a text field longer than it shows
    field = await sc.js(cdp, "const f = [...document.querySelectorAll('input[type=text], input:not([type]), "
                             "input[type=number]')].find(i => !i.title && i.getBoundingClientRect().width > 20 && "
                             "!i.closest('[hidden], details:not([open]) > *:not(summary), dialog:not([open])')); "
                             "if (!f) return null; f.dataset.clipField = '1'; "
                             "f.value = f.type === 'number' ? '123456789012345678901234567890' : LONG_V; return true;"
                             .replace("LONG_V", json.dumps(LONG)))
    if field:
        b = await box(cdp, "[data-clip-field='1']")
        await hover(cdp, b["x"], b["y"])
        t = await sc.js(cdp, "const f = document.querySelector('[data-clip-field=\"1\"]'); "
                             "return {title: f.title, value: f.value, cut: f.scrollWidth > f.clientWidth + 1};")
        sc.check(f"{path}: a text field longer than it shows has its value as its title (1 = yes)",
                 1 if (not t["cut"] or t["title"] == " ".join(t["value"].split())) else 0, 1, 0)
    if found:
        f = found[0]
        await sc.js(cdp, f"document.querySelector('[data-clip-test=\"{f['i']}\"]').textContent = 'ok'; return 0;")
        b = await box(cdp, f"[data-clip-test='{f['i']}']")
        await hover(cdp, b["x"], b["y"])
        t = await sc.js(cdp, f"const el = document.querySelector('[data-clip-test=\"{f['i']}\"]'); "
                             "return {title: el.title, auto: el.dataset.clipTitle === undefined ? null : 1};")
        sc.check(f"{path}: a text that fits again loses the tooltip (1 = gone)",
                 1 if t["title"] == "" and t["auto"] is None else 0, 1, 0)
        # the page's own title is kept
        await sc.js(cdp, f"const el = document.querySelector('[data-clip-test=\"{f['i']}\"]'); el.textContent = "
                         f"{json.dumps(LONG)}; el.title = 'the page\\'s own'; return 0;")
        b = await box(cdp, f"[data-clip-test='{f['i']}']")
        await hover(cdp, b["x"], b["y"])
        own = await sc.js(cdp, f"return document.querySelector('[data-clip-test=\"{f['i']}\"]').title;")
        sc.check(f"{path}: a title of the page's own is kept on hover (1 = yes)", 1 if own == "the page's own" else 0,
                 1, 0)


async def run():
    async with ks.ClientSession() as http:
        await ks.prc.wait_for_page(http, f"http://127.0.0.1:{ks.PORT}/")
        cdp, ws, task = await ks.page(http, "/")
        for p in PAGES:
            await page_checks(cdp, p)
        task.cancel()
        await ws.close()
    print("all checks passed" if not sc.FAILED else f"{len(sc.FAILED)} checks failed: {sc.FAILED}")


if __name__ == "__main__":
    ks.static_server = sc.static_server
    ks.run = run
    ks.main()
