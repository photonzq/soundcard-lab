"""The shared header of every page in one row, in a headless Microsoft Edge (interfaces.md, Section 8.3): the page
links, then the messages next to the acquisition summary, the summary, its Clear, Settings, the output indicator and
Stop output. No line is kept for messages: the status line, the recording's indicator, the clipping badges and Stop
output's reply sit in row 1, in the room between the links and the summary. Without an engine or a gateway: the pages
are served by the static server of zoom_render_check.py, whose DevTools client this check also uses.

On each of the twelve pages with the header and at three window widths, the check fills the summary as the gateway's
state does ("192 kHz · exclusive · Gaps 0 · Underruns 0") and measures the header with no message. Then a status
message at the error level: the header keeps one row's height, the links, the summary's right end and text, Clear,
Settings, the output indicator and Stop output do not move, the summary's text is not cut, and the status line ends
next to the summary. Then every message at once (also the recording's indicator and Stop recording, both clipping
badges and a Stop output reply), where the row is out of room: the header still keeps one row's height and the links,
the summary's right end, Clear, Settings, the output indicator and Stop output stay, no message lies over the links,
and the status line keeps room next to the summary; it prints how many pixels the status line has and whether the
summary is cut. Screenshots of the main page's header go to --out.

Nothing plays sound and no engine is started; Edge is stopped and its temporary profile deleted at the end.

    python frontend/checks/header_row_render_check.py [--out DIR] [--cdp-port 9255]"""

import argparse
import asyncio
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession, web

import zoom_render_check as zr  # its static server, DevTools client and printed checks
from zoom_render_check import check, check_close

PAGES = ["/", "/generator", "/lockin", "/fra", "/sweeps", "/impedance", "/meters", "/files", "/filters", "/calibration",
         "/correlation", "/static/xy.html", "/static/waterfall.html"]
SUMMARY = "192 kHz · exclusive · Gaps 0 · Underruns 0"

# The header's parts that must stay put, and the header's own box; the status line's box and its text's width.
MEASURE = """(() => {
  const box = e => { if (!e || !e.getClientRects().length) return null;
                     const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; };
  const q = s => document.querySelector(s), links = [...document.querySelectorAll('.page-links a')];
  const st = document.getElementById('status'), rg = document.createRange();
  let textWidth = 0;
  if (st) { rg.selectNodeContents(st); textWidth = rg.getBoundingClientRect().width; }
  return {header: box(q('header')), firstLink: box(links[0]), lastLink: box(links.at(-1)),
          summary: box(q('#hdr-health')), clear: box(q('#hdr-health-clear')), gear: box(q('#hdr-settings-open')),
          summaryCut: (e => e ? e.scrollWidth > e.clientWidth : null)(q('#hdr-health')),
          output: box(q('#hdr-output')), stop: box(q('.stop-engine')), status: box(st), statusText: textWidth,
          msgs: box(q('.header-msgs')), line: !!q('.header-line'), main: box(q('main'))};
})()"""

QUIET = f"""(() => {{
  const h = document.getElementById('hdr-health'); h.textContent = {json.dumps(SUMMARY)}; h.title = h.textContent;
  ScmHeader.status('', 'ok');
  for (const b of document.querySelectorAll('.clip-badge')) b.classList.add('off');
  const m = document.querySelector('.stop-message'); if (m) m.textContent = '';
  for (const id of ['hdr-rec', 'hdr-rec-stop']) {{ const e = document.getElementById(id); if (e) e.hidden = true; }}
}})()"""

ONE = """ScmHeader.status('the gateway is not reachable; retrying', 'error')"""

LOUD = """(() => {
  ScmHeader.status('the gateway is not reachable; retrying', 'error');
  for (const b of document.querySelectorAll('.clip-badge')) b.classList.remove('off');
  const m = document.querySelector('.stop-message'); if (m) m.textContent = 'output stopped';
  const rec = document.getElementById('hdr-rec'), stop = document.getElementById('hdr-rec-stop');
  if (rec) { rec.textContent = '● Recording 0:12'; rec.hidden = false; }
  if (stop) stop.hidden = false;
})()"""

STAY = ["firstLink", "lastLink", "clear", "gear", "output", "stop"]  # and the summary's right end


def stays(tag, a, b, what):
    """The header's height and the parts that must not move, between the quiet header a and the header b."""
    check_close(f"{tag}: the header's height with {what} against none (px)",
                (b["header"][3] - b["header"][1]) - (a["header"][3] - a["header"][1]), 0, 0.5)
    moved = {k: max(abs(x - y) for x, y in zip(a[k], b[k])) for k in STAY if a[k] and b[k]}
    if a["summary"] and b["summary"]:
        moved["summary's right end"] = abs(a["summary"][2] - b["summary"][2])
    check(f"{tag}: with {what}, the links, the summary's right end, Clear, Settings, the output indicator and Stop "
          "output stay (largest move, px)", max(moved.values(), default=0) <= 0.5,
          json.dumps({k: round(v, 2) for k, v in moved.items()}))


async def page_at(cdp, base, out, path, width):
    tag = f"{path} at {width}"
    await zr.open_page(cdp, base, path, "typeof ScmHeader === 'object' && document.getElementById('hdr-health')")
    await cdp.js(QUIET)
    await cdp.frames(3)
    a = await cdp.js(MEASURE)
    if path == "/":
        await cdp.shot(out / f"header_{width}_quiet.png", "header")
    check(f"{tag}: no line kept under row 1 (no .header-line)", not a["line"], json.dumps(a["line"]))
    check(f"{tag}: the header in one row (the summary level with the last link, px between their tops, at most 8)",
          a["summary"] is not None and a["lastLink"] is not None and abs(a["summary"][1] - a["lastLink"][1]) <= 8,
          json.dumps([a["summary"], a["lastLink"]]))
    # a status message alone, the usual case: nothing visible moves, the summary stays whole
    await cdp.js(ONE)
    await cdp.frames(3)
    b = await cdp.js(MEASURE)
    if path == "/":
        await cdp.shot(out / f"header_{width}_status.png", "header")
    stays(tag, a, b, "a status message")
    check(f"{tag}: with a status message the summary's text is not cut", b["summaryCut"] is False,
          json.dumps(b["summaryCut"]))
    st = b["status"]
    if st and b["summary"]:
        check(f"{tag}: the status line ends next to the summary (px between, 12, the row's gap)",
              abs(b["summary"][0] - st[2] - 12) <= 0.5, f"{b['summary'][0] - st[2]:.1f} px")
        check(f"{tag}: the status line in row 1, level with the summary (px between their tops, at most 8)",
              abs(st[1] - b["summary"][1]) <= 8, f"{st[1] - b['summary'][1]:.1f} px")
    one = (st[2] - st[0]) if st else 0
    # every message at once, where the row is out of room
    await cdp.js(LOUD)
    await cdp.frames(3)
    c = await cdp.js(MEASURE)
    if path == "/":
        await cdp.shot(out / f"header_{width}_messages.png", "header")
    stays(tag, a, c, "every message")
    sc = c["status"]
    check(f"{tag}: with every message, none over the links (the messages' left edge - the last link's right, px, "
          "at least 0)", c["msgs"] is not None and c["msgs"][0] - c["lastLink"][2] >= 0,
          f"{(c['msgs'][0] - c['lastLink'][2]) if c['msgs'] else None}")
    check(f"{tag}: with every message, the status line keeps room next to the summary (px, more than 0)",
          sc is not None and sc[2] - sc[0] > 0, f"{(sc[2] - sc[0]) if sc else 0:.0f} px")
    print(f"  {tag}: header {a['header'][3] - a['header'][1]:.0f} px tall; a status message alone has {one:.0f} px "
          f"for {b['statusText']:.0f} px of text; with every message {(sc[2] - sc[0]) if sc else 0:.0f} px, the "
          f"summary {'cut' if c['summaryCut'] else 'whole'}")
    return a, b, c


async def browse(args, out, base):
    async with ClientSession() as session:
        t0 = time.monotonic()
        while True:
            try:
                targets = await (await session.get(f"http://127.0.0.1:{args.cdp_port}/json/list")).json()
                page = next(t for t in targets if t.get("type") == "page")
                break
            except (OSError, StopIteration, ValueError):
                if time.monotonic() - t0 > 20:
                    raise
                await asyncio.sleep(0.3)
        ws = await session.ws_connect(page["webSocketDebuggerUrl"], max_msg_size=64 * 1024 * 1024)
        cdp = zr.Cdp(ws)
        task = asyncio.create_task(cdp.pump())
        for method in ("Runtime.enable", "Log.enable", "Page.enable"):
            await cdp.call(method)
        print("The header: one row, the messages next to the acquisition summary")
        for width in (1600, 1440, 1280):
            await cdp.call("Emulation.setDeviceMetricsOverride", width=width, height=900, deviceScaleFactor=1,
                           mobile=False)
            for path in PAGES:
                await page_at(cdp, base, out, path, width)
        check("no uncaught exception in the pages", not cdp.exceptions, "; ".join(cdp.exceptions[:5]))
        task.cancel()
        await ws.close()


async def run(args, out, base):
    loop = asyncio.get_running_loop()
    loop.set_exception_handler(lambda lp, ctx: None if isinstance(ctx.get("exception"), ConnectionResetError)
                               else lp.default_exception_handler(ctx))
    runner = web.AppRunner(zr.pages_app())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", args.port).start()
    try:
        await browse(args, out, base)
    finally:
        await runner.cleanup()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None, help="folder for the screenshots (default: a new temporary folder)")
    ap.add_argument("--port", type=int, default=8799, help="the port of the pages' server")
    ap.add_argument("--cdp-port", type=int, default=9255)
    args = ap.parse_args()
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="scm-header-row-"))
    out.mkdir(parents=True, exist_ok=True)
    args.port = zr.free_port(args.port)
    args.cdp_port = zr.free_port(args.cdp_port)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    print(f"pages from {zr.WEB} at http://127.0.0.1:{args.port}; screenshots in {out}")
    edge = subprocess.Popen([str(zr.programs.browser()), *zr.programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={args.cdp_port}", f"--user-data-dir={profile}",
                             "--window-size=1600,900", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(run(args, out, f"http://127.0.0.1:{args.port}"))
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        time.sleep(0.5)
        try:
            import psutil
            key = str(profile).lower()
            for p in psutil.process_iter(["name", "cmdline"]):
                try:
                    if (p.info["name"] or "").lower() in zr.programs.BROWSER_PROCESSES and \
                            key in " ".join(p.info["cmdline"] or []).lower():
                        p.kill()
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
        except ImportError:
            pass
        shutil.rmtree(profile, ignore_errors=True)
    print("all checks passed" if not zr.FAILED else f"{len(zr.FAILED)} checks failed: {zr.FAILED}")
    return 1 if zr.FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
