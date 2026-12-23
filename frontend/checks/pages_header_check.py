"""The shared header on the pages (notes/framework/interfaces.md, Section 8.3): loads /, /generator, /lockin, /fra,
/sweeps, /impedance, /meters, /files, /filters and /calibration in a headless Microsoft Edge against the engine and the
gateway (page_render_check.py's start-up, with its run() replaced), and checks on each page that the eleven links are
there with the page's own marked, that Stop output sits to their right, that the header's indicators exist, that the
header has the same outline on every page (one row: the title, the links, then the messages, that is Stop output's
reply, Stop recording, both clipping badges and the status line, then the acquisition summary and its Clear, the
Settings button, the output icon and Stop output), and that no JavaScript error occurs; saves a screenshot of each
page.

It also checks that no message moves anything else (ui_audit.md, the user's decisions on the header): on each page it
records the header's height, the top of `main`, the rectangles of Stop output, the output icon, the links, the
Settings button, the summary's Clear and the summary's right end, then writes the longest status through ScmHeader (a
page state and an error text far wider than the row's room), shows both clipping badges and a long Stop reply,
measures again in the same script, and requires every value unchanged within 0.5 px, the status and the reply cut
with their full texts in their titles, and the status in row 1; then it puts the header back as it was. The messages
themselves move among one another as they come and go. A second screenshot of each page, taken right after, shows
the header filled.
With --silent the engine opens no output and nothing is played (the FRA page then waits for the audio streams).

    python frontend/checks/pages_header_check.py --silent [--port 8767] [--cdp-port 9333] [--out DIR] [--width 1280]"""
import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import page_render_check as prc  # noqa: E402
from aiohttp import ClientSession  # noqa: E402

PAGES = [("/", "Scope and spectrum"), ("/generator", "Generator"), ("/lockin", "Lock-in"), ("/fra", "FRA"),
         ("/sweeps", "Sweeps"), ("/impedance", "Impedance"), ("/meters", "Meters"), ("/files", "Files"),
         ("/filters", "Filters"), ("/calibration", "Calibration"), ("/correlation", "Correlation")]

# The header's outline: each element's tag and id (or, without an id, its first class) by depth, the links inside the
# nav left out (checked by their texts). Classes that follow the state (the status colours, "off") are not part of it.
OUTLINE = ["header", "  h1", "  nav.page-links", "  div.header-end", "    span.header-msgs", "      span.stop-message",
           "      span#hdr-remote", "      button#hdr-rec-stop", "      span#hdr-clip-in", "      span#hdr-clip-out", "      span#status",
           "    span#hdr-health", "    button#hdr-health-clear", "    button#hdr-settings-open", "    span#hdr-output",
           "    button.stop-engine"]
OUTLINE_JS = """(() => {
  const out = [];
  const walk = (el, depth) => {
    if (el.tagName === 'A') return;
    out.push('  '.repeat(depth) + el.tagName.toLowerCase() +
             (el.id ? '#' + el.id : el.classList.length ? '.' + el.classList[0] : ''));
    for (const c of el.children) walk(c, depth + 1);
  };
  walk(document.querySelector('header'), 0);
  return JSON.stringify(out);
})()"""

# The layout before and after every message is shown, measured in one script so that no state message comes between;
# what the header showed is returned, for RESTORE_JS. The messages' own boxes are not measured: they move among one
# another as they come and go; the summary is measured by its right end, its slot giving up the room its text leaves.
LAYOUT_JS = """(() => {
  const rect = el => { const b = el.getBoundingClientRect(); return [b.left, b.top, b.width, b.height]; };
  const header = document.querySelector('header'), main = document.querySelector('main');
  const stop = document.querySelector('.stop-engine'), icon = document.getElementById('hdr-output');
  const nav = document.querySelector('.page-links'), line = document.getElementById('status');
  const cin = document.getElementById('hdr-clip-in'), cout = document.getElementById('hdr-clip-out');
  const reply = document.querySelector('.stop-message');
  const gear = document.getElementById('hdr-settings-open'), clear = document.getElementById('hdr-health-clear');
  const health = document.getElementById('hdr-health');
  const measure = () => ({header: header.getBoundingClientRect().height, main: main.getBoundingClientRect().top,
                          stop: rect(stop), icon: rect(icon), nav: rect(nav), gear: rect(gear), clear: rect(clear),
                          summaryRight: health.getBoundingClientRect().right});
  const before = measure();
  const kept = {last: window.ScmHeader.last, text: line.textContent, cls: line.className, title: line.title,
                reply: reply.textContent, replyTitle: reply.title, cin: cin.className, cout: cout.className};
  const LONG = ('no engine running (the directory mapping could not be opened: the engine is not running or runs ' +
                'as another user; start the engine first) ').repeat(4).trim();
  // longer than any room the header gives the messages, as LONG is: one reply of about 110 characters fits the room
  // at 1600 px and is rightly not cut
  const REPLY = ('12:00:00: a generator request was not understood (ValueError: invalid literal for int() with ' +
                 'base 10: abc) ').repeat(4).trim();
  window.ScmHeader.status(LONG, 'error', 'measuring', 'a detail of the status');
  cin.classList.remove('off');
  cout.classList.remove('off');
  reply.textContent = REPLY;
  reply.title = REPLY;
  const after = measure();
  const filled = {statusText: line.textContent, statusTitle: line.title, statusCut: line.scrollWidth > line.clientWidth,
                  replyCut: reply.scrollWidth > reply.clientWidth, replyTitle: reply.title === REPLY,
                  replyWidth: reply.scrollWidth, room: reply.parentElement.clientWidth,
                  badges: getComputedStyle(cin).visibility + ' ' + getComputedStyle(cout).visibility,
                  inRow1: rect(line)[1] < rect(stop)[1] + rect(stop)[3] &&
                          rect(line)[1] + rect(line)[3] > rect(stop)[1]};
  return JSON.stringify({before, after, filled, kept});
})()"""

# Puts the header back as LAYOUT_JS found it: the status through ScmHeader as last written, the reply and the badges.
RESTORE_JS = """((k) => {
  const line = document.getElementById('status'), reply = document.querySelector('.stop-message');
  const L = k.last;
  if (L && L.fromState) window.ScmHeader.gateway({status: L.text, level: L.level, status_detail: L.detail}, L.pageState);
  else if (L) window.ScmHeader.status(L.text, L.level, L.pageState, L.detail);
  else { line.textContent = k.text; line.className = k.cls; line.title = k.title; }
  reply.textContent = k.reply;
  reply.title = k.replyTitle;
  document.getElementById('hdr-clip-in').className = k.cin;
  document.getElementById('hdr-clip-out').className = k.cout;
  return true;
})"""


def largest_change(before, after):
    """The largest change of any measured value between the two layouts (px), and the value's name."""
    worst, name = 0.0, "none"
    for key, b in before.items():
        pairs = list(zip(b, after[key])) if isinstance(b, list) else [(b, after[key])]
        for i, (x, y) in enumerate(pairs):
            if abs(x - y) > worst:
                worst, name = abs(x - y), f"{key}[{i}]" if isinstance(b, list) else key
    return worst, name


def shot_name(path, suffix=""):
    return f"header{path.replace('/', '_') if path != '/' else '_main'}{suffix}.png"

# The fonts the browser draws (interfaces.md, Section 9; ui_audit.md, "A fallback for the Windows fonts"): on Windows
# a Segoe font, installed, for the text and the icons; elsewhere Selawik, served from fonts/ as "SCM Text" (the
# protocol names a downloaded font by its own family name, so "Selawik"), and "SCM Icons", also from fonts/. Read with
# the DevTools protocol's CSS.getPlatformFontsForNode, which lists the fonts that drew a node's own text.
FONT_PROBES = (("header h1", "text"), ("main h2, main label", "text"), ("#hdr-output", "icons"), ("button.info", "icons"))


async def platform_fonts_check(cdp, path):
    """For each selector of FONT_PROBES, the first element on the page that the browser draws: the fonts of its text,
    printed with where each came from and its glyph count, against the font this system should use."""
    await cdp.call("DOM.enable")
    await cdp.call("CSS.enable")
    root = (await cdp.call("DOM.getDocument", depth=0))["root"]["nodeId"]
    for selector, kind in FONT_PROBES:
        fonts = []
        for node in (await cdp.call("DOM.querySelectorAll", nodeId=root, selector=selector)).get("nodeIds", [])[:50]:
            fonts = (await cdp.call("CSS.getPlatformFontsForNode", nodeId=node)).get("fonts", [])
            if fonts:  # an element in a hidden panel draws nothing and reports no font
                break
        drawn = "; ".join(f"{f['familyName']} ({'downloaded' if f.get('isCustomFont') else 'installed'}, "
                          f"{f.get('glyphCount', 0):g} glyphs)" for f in fonts) or "no element drawn"
        if sys.platform == "win32":
            want = "a Segoe font, installed"
            ok = bool(fonts) and all(f["familyName"].startswith("Segoe") and not f.get("isCustomFont") for f in fonts)
        else:
            family = "Selawik" if kind == "text" else "SCM Icons"
            want = f"{family}, downloaded"
            most = max(fonts, key=lambda f: f.get("glyphCount", 0), default={})  # Greek letters come from system-ui
            ok = most.get("familyName") == family and bool(most.get("isCustomFont"))
        prc.check(f"{path}: {selector} drawn in {want}", ok, drawn)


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
        await prc.wait_for_page(http, f"http://127.0.0.1:{args.port}/")  # the gateway listens before any page is asked for
        outlines = {}
        for path, name in PAGES:
            n_err = len(cdp.errors)
            await cdp.call("Page.navigate", url=f"http://127.0.0.1:{args.port}{path}")
            await asyncio.sleep(3.0)
            h = json.loads(await cdp.js(
                "JSON.stringify({current: (document.querySelector('.page-links a[aria-current=\"page\"]') || {}).textContent,"
                " links: [...document.querySelectorAll('.page-links a')].map(a => a.textContent),"
                " stopRight: document.querySelector('.stop-engine').getBoundingClientRect().left >"
                "  document.querySelector('.page-links').getBoundingClientRect().right,"
                " badges: ['hdr-output', 'hdr-clip-in', 'hdr-clip-out'].every(i => !!document.getElementById(i))})"))
            prc.check(f"{path}: eleven links, '{name}' marked, Stop at the right, indicators present",
                      len(h["links"]) == 11 and h["current"] == name and h["stopRight"] and h["badges"], json.dumps(h))
            outline = json.loads(await cdp.js(OUTLINE_JS))
            outlines[path] = outline
            prc.check(f"{path}: the header's outline (one row, the parts in order)", outline == OUTLINE,
                      " | ".join(outline))
            await cdp.shot(out / shot_name(path))
            # Every message shown at once: nothing else may move (ui_audit.md, the header's decisions).
            lay = json.loads(await cdp.js(LAYOUT_JS))
            worst, what = largest_change(lay["before"], lay["after"])
            prc.check(f"{path}: the longest status, both badges and a Stop reply move nothing (largest change "
                      f"{worst:.2f} px, at {what}; tolerance 0.5 px)", worst <= 0.5,
                      f"header {lay['before']['header']:.1f} px high, main at {lay['before']['main']:.1f} px, "
                      f"Stop output at {lay['before']['stop']}")
            f = lay["filled"]
            prc.check(f"{path}: the status cut with an ellipsis, its full text in the title, in row 1",
                      f["statusCut"] and f["statusTitle"].startswith(f["statusText"]) and f["inRow1"],
                      f"cut {f['statusCut']}, in row 1 {f['inRow1']}")
            prc.check(f"{path}: the Stop reply cut, its full text in the title",
                      f["replyCut"] and f["replyTitle"], f"cut {f['replyCut']}, title {f['replyTitle']} (the reply "
                      f"{f['replyWidth']} px, the messages' room {f['room']} px)")
            prc.check(f"{path}: both badges shown while filled (visibility)", f["badges"] == "visible visible",
                      f["badges"])
            # a picture only: the next state message or the header's one-second refresh may already have written over
            # a slot when it is taken
            await cdp.shot(out / shot_name(path, "_filled"))
            await cdp.js(f"{RESTORE_JS}({json.dumps(lay['kept'])})")
            prc.check(f"{path}: no JavaScript errors", len(cdp.errors) == n_err, "; ".join(cdp.errors[n_err:n_err + 3]))
            await platform_fonts_check(cdp, path)
        distinct = len({json.dumps(o) for o in outlines.values()})
        prc.check("all ten headers have the same outline", distinct == 1, f"{distinct} different outlines")
        task.cancel()


prc.run = run
if __name__ == "__main__":
    sys.exit(prc.main())
