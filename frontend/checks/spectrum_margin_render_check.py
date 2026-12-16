"""The spectrum's right margin and its cursor readout on the main page, in a headless Microsoft Edge (interfaces.md,
Section 9.2), without an engine or a gateway: the page files are served from frontend/web by the static server of
zoom_render_check.py, whose DevTools client this check also uses.

The spectrum keeps a right margin as wide as the spectrogram's colour bar, so that the two frequency axes line up in
the waterfall orientation. That margin holds the Save CSV link and the FFT's points and noise bandwidth (ENBW), one
word or value a line, with the bin width in the column's title; the heading keeps the title and the cursor readout,
whose text is smaller than the heading's other small text. The page is given a made-up state and spectrum (a
16384-point FFT at 192 kHz with HFT144D's 4.5386 bins of ENBW, two inputs) through the browser's debugging port.

At each of three window widths the check finds: the column inside the margin and right of the plot area; each of its
lines no wider than the column; the link where a click lands on it; the lines points, 16384, ENBW and 53.19 Hz; the
title with the bin; and, with the pointer over the plot, the readout's two inputs in full, not cut. Then the octave
bands (1/3 and the narrowest, 1/24), the triggered spectrum, a minimized panel (no column) and a maximized one (the
column follows the canvas). Each check prints what it found; screenshots of the spectrum's panel go to --out.

Nothing plays sound and no engine is started; Edge is stopped and its temporary profile deleted at the end.

    python frontend/checks/spectrum_margin_render_check.py [--out DIR] [--cdp-port 9251]"""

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

# The made-up state and spectrum: a 16384-point FFT at 192 kHz (bin 11.71875 Hz), HFT144D's ENBW of 4.5386 bins
# (framework_plan.md, Section 63: 53.19 Hz here), two inputs with tones at 1 kHz and 3 kHz over a floor.
SETUP = """(() => {
  const rate = 192000, nfft = 16384, bin = rate / nfft, m = nfft / 2 + 1;
  state = {spectrum: {nfft, bin_hz: bin, enbw_bins: 4.5386, window: "hft144d", triggered: false},
           input: {rate, channels: 2}};
  $("rta-on").checked = false; rtaFields();
  $("spec-triggered").checked = false;
  updateSpecInfo();
  const fd = new Float32Array(2 * m);
  for (let k = 0; k < m; k++) {
    const f = k * bin, peak = (f0, h) => h * Math.exp(-Math.pow((f - f0) / (2 * bin), 2));
    fd[k] = -130 + 2 * Math.sin(k) + peak(1000, 110);
    fd[m + k] = -135 + 2 * Math.cos(k) + peak(3000, 105);
  }
  specFrame = {kind: KIND_SPECTRUM, channels: 2, points: m, flags: 0, x0: 0, dx: bin, data: fd};
  requestDraw();
  return true;
})()"""

# What the margin's column and the heading hold, and where: the canvas, the plot area's right edge, the column's box,
# each line's width against the column's, the element under the link's centre, and the readout's widths and font.
LAYOUT = """(() => {
  const P = specPlot, c = P.canvas.getBoundingClientRect();
  const side = document.getElementById('spec-side'), info = document.getElementById('spec-info');
  const link = document.getElementById('spec-csv'), head = document.querySelector('#spectrum-panel .plot-head');
  const out = document.getElementById('spec-cursor');
  const box = e => { const r = e.getBoundingClientRect(); return {l: r.left, t: r.top, r: r.right, b: r.bottom}; };
  const lines = info ? [...info.querySelectorAll(':scope > div > div')].map(e => {
    const rg = document.createRange(); rg.selectNodeContents(e); const b = e.getBoundingClientRect();
    return {text: e.textContent, width: rg.getBoundingClientRect().width, top: b.top, bottom: b.bottom,
            pair: [...info.children].indexOf(e.parentElement), hidden: getComputedStyle(e).visibility}; }) : [];
  let under = null;
  if (link) { const b = link.getBoundingClientRect(); const e = document.elementFromPoint((b.left + b.right) / 2,
                                                                                    (b.top + b.bottom) / 2);
              under = e === link || (e && link.contains(e)); }
  return {canvas: {l: c.left, t: c.top, r: c.right, b: c.bottom}, plotRight: c.left + P.m.l + P.pw, mr: P.m.r,
          side: side && side.offsetParent ? box(side) : null, sideWidth: side ? side.clientWidth : 0,
          lines, title: info ? info.title : null, link: link ? {box: box(link), href: link.getAttribute('href'),
          text: link.textContent, under} : null,
          inHead: {info: !!(head && head.querySelector('#spec-info')), csv: !!(head && head.querySelector('#spec-csv'))},
          readout: {text: out.textContent, cw: out.clientWidth, sw: out.scrollWidth,
                    gap: out.getBoundingClientRect().left - document.getElementById('spec-scale-help-i')
                                                                       .getBoundingClientRect().right,
                    font: getComputedStyle(out).fontSize, family: getComputedStyle(out).fontFamily},
          filtered: (() => { const f = head.querySelector('.filtered-mark');
                             return {display: getComputedStyle(f).display, hidden: f.classList.contains('slot-hidden')};
                           })()};
})()"""


async def settle(cdp, n=4):
    await cdp.frames(n)
    await asyncio.sleep(0.15)
    await cdp.frames(2)


async def layout(cdp):
    return json.loads(await cdp.js(f"JSON.stringify({LAYOUT})"))


async def hover_spectrum(cdp, fx=0.30, fy=0.35):
    """The pointer over the plot area at fractions fx, fy of its width and height, as a person moves it."""
    g = await cdp.js("(() => { const r = specPlot.canvas.getBoundingClientRect(); return {l: r.left, t: r.top,"
                     " ml: specPlot.m.l, mt: specPlot.m.t, pw: specPlot.pw, ph: specPlot.ph}; })()")
    x, y = g["l"] + g["ml"] + fx * g["pw"], g["t"] + g["mt"] + fy * g["ph"]
    await cdp.mouse("mouseMoved", x - 3, y)
    await cdp.mouse("mouseMoved", x, y)
    await settle(cdp)


def column_checks(tag, L, want_lines):
    """The column inside the margin, its lines whole, the link where a click lands, the lines as wanted."""
    side, cv = L["side"], L["canvas"]
    check(f"{tag}: the info line and Save CSV left the heading", not L["inHead"]["info"] and not L["inHead"]["csv"],
          json.dumps(L["inHead"]))
    if side is None:
        check(f"{tag}: the margin's column shown", False, "no #spec-side shown")
        return
    check(f"{tag}: the column starts right of the plot area, px (column left - plot right, at least 4)",
          side["l"] - L["plotRight"] >= 4, f"{side['l'] - L['plotRight']:.1f} px")
    check_close(f"{tag}: the column ends at the canvas's right edge, px", side["r"] - cv["r"], 0, 0.5)
    check(f"{tag}: the column within the canvas's height", side["t"] >= cv["t"] - 0.5 and side["b"] <= cv["b"] + 0.5,
          f"column {side['t']:.1f} to {side['b']:.1f}, canvas {cv['t']:.1f} to {cv['b']:.1f}")
    widest = max([ln["width"] for ln in L["lines"]] + [0])
    check(f"{tag}: the widest line within the column, px (widest - column width, at most 0)",
          widest <= L["sideWidth"] + 0.01, f"widest {widest:.1f} px, column {L['sideWidth']} px")
    lk = L["link"]
    check(f"{tag}: Save CSV in the column, where a click lands on it",
          lk is not None and lk["under"] and side["l"] - 0.5 <= lk["box"]["l"] and lk["box"]["r"] <= side["r"] + 0.5,
          json.dumps(lk)[:200])
    shown = [ln["text"] for ln in L["lines"] if ln["hidden"] != "hidden"]
    check(f"{tag}: the lines {want_lines}", shown == want_lines, json.dumps(shown))
    # each word over its value, the pairs and the link 6 px apart: the space between consecutive lines, 0 within a pair
    lines = L["lines"]
    if lk is not None and lines:
        check_close(f"{tag}: Save CSV to the first pair, px", lines[0]["top"] - lk["box"]["b"], 6, 0.5)
    for a, b in zip(lines, lines[1:]):
        want = 0 if a["pair"] == b["pair"] else 6
        check_close(f"{tag}: '{a['text']}' to '{b['text']}', px ({'one pair' if want == 0 else 'the next pair'})",
                    b["top"] - a["bottom"], want, 0.5)


async def at_width(cdp, out, width, height):
    tag = f"{width} x {height}"
    await cdp.call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1, mobile=False)
    await settle(cdp, 6)
    await hover_spectrum(cdp)
    L = await layout(cdp)
    column_checks(tag, L, ["points", "16384", "ENBW", "53.19 Hz"])
    check(f"{tag}: the column's title has the bin", bool(L["title"]) and "bin 11.72 Hz" in L["title"],
          json.dumps(L["title"]))
    r = L["readout"]
    check(f"{tag}: the readout has both inputs", "Ch 1" in r["text"] and "Ch 2" in r["text"], json.dumps(r["text"]))
    check_close(f"{tag}: the readout starts right after the information icon (the empty 'filtered' slot gives way), "
                "px from the icon: its 3 px margin and the heading's 6 px gap", r["gap"], 9, 0.5)
    if width >= 1440:
        check(f"{tag}: the readout not cut, px (text width - room, at most 0)", r["sw"] <= r["cw"],
              f"text {r['sw']} px in {r['cw']} px: {r['text']!r}")
    else:  # the heading's controls leave too little for two inputs in one line: measured, not judged
        print(f"  {tag}: the readout {'fits' if r['sw'] <= r['cw'] else 'is cut'}: text {r['sw']} px in "
              f"{r['cw']} px")
    print(f"  {tag}: the readout's room {r['cw']} px for its {len(r['text'])} characters at {r['font']}")
    await cdp.shot(out / f"spectrum_{width}.png", "#spectrum-panel")
    return L


async def main_page(cdp, base, out, width, height):
    print("Main page: the spectrum's margin and readout")
    await zr.open_page(cdp, base, "/", "typeof specPlot === 'object' && typeof updateSpecInfo === 'function'")
    await cdp.js(SETUP)
    await settle(cdp, 6)
    first = None
    for w, h in ((width, height), (1440, 900), (1280, 800)):
        L = await at_width(cdp, out, w, h)
        first = first or L
    check("the readout's font smaller than the heading's other small text (11 px against 12 px)",
          first["readout"]["font"] == "11px", first["readout"]["font"])
    check("the readout in the monospaced font as before", "Mono" in first["readout"]["family"] or
          "Consolas" in first["readout"]["family"], first["readout"]["family"])
    check("Save CSV keeps its address", first["link"] is not None and first["link"]["href"] == "/api/trace/spectrum.csv",
          json.dumps(first["link"])[:120])
    # an input filter in force: the "filtered" mark shown stays in the heading while the readout shows
    await cdp.js("document.querySelector('#spectrum-panel .filtered-mark').classList.remove('slot-hidden')")
    await hover_spectrum(cdp, 0.32)
    shown = (await layout(cdp))["filtered"]
    check("a filter in force: the 'filtered' mark stays beside the readout", shown["display"] != "none", json.dumps(shown))
    await cdp.js("document.querySelector('#spectrum-panel .filtered-mark').classList.add('slot-hidden')")
    await cdp.call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1, mobile=False)
    await settle(cdp, 6)
    # the octave bands: 1/3 and the narrowest, 1/24; no ENBW, as before
    for b in ("3", "24"):
        await cdp.js(f"$('rta-on').checked = true; $('rta-bands').value = '{b}'; rtaFields(); updateSpecInfo();")
        await settle(cdp)
        column_checks(f"1/{b} octave bands", await layout(cdp), ["bands", f"1/{b} octave", "points", "16384"])
        await cdp.shot(out / f"spectrum_bands_{b}.png", "#spectrum-panel")
    await cdp.js("$('rta-on').checked = false; rtaFields(); updateSpecInfo();")
    # the triggered spectrum: a line of its own under the others
    await cdp.js("$('spec-triggered').checked = true; updateSpecInfo();")
    await settle(cdp)
    column_checks("triggered", await layout(cdp), ["points", "16384", "ENBW", "53.19 Hz", "triggered"])
    await cdp.shot(out / "spectrum_triggered.png", "#spectrum-panel")
    await cdp.js("$('spec-triggered').checked = false; updateSpecInfo();")
    # minimized: the heading alone, no column; maximized: the column follows the larger canvas
    await cdp.js("document.querySelector('[data-panel=spectrum] [data-act=min]').click()")
    await settle(cdp)
    check("minimized: no column shown", (await layout(cdp))["side"] is None)
    await cdp.js("document.querySelector('[data-panel=spectrum] [data-act=min]').click()")
    await settle(cdp)
    await cdp.js("document.querySelector('[data-panel=spectrum] [data-act=max]').click()")
    await settle(cdp, 6)
    L = await layout(cdp)
    column_checks("maximized", L, ["points", "16384", "ENBW", "53.19 Hz"])
    await cdp.shot(out / "spectrum_maximized.png", "#spectrum-panel")
    await cdp.js("document.querySelector('[data-panel=spectrum] [data-act=max]').click()")
    await settle(cdp)
    # the spectrogram under it in the waterfall orientation: the colour bar in the same margin (a picture only)
    await cdp.shot(out / "spectrum_and_spectrogram.png", ".plots")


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
        await cdp.call("Emulation.setDeviceMetricsOverride", width=args.width, height=args.height,
                       deviceScaleFactor=1, mobile=False)
        await main_page(cdp, base, out, args.width, args.height)
        check("no uncaught exception in the main page", not cdp.exceptions, "; ".join(cdp.exceptions[:5]))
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
    ap.add_argument("--port", type=int, default=8795, help="the port of the pages' server")
    ap.add_argument("--cdp-port", type=int, default=9251)
    ap.add_argument("--width", type=int, default=1600)
    ap.add_argument("--height", type=int, default=1000)
    args = ap.parse_args()
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="scm-spec-margin-"))
    out.mkdir(parents=True, exist_ok=True)
    args.port = zr.free_port(args.port)
    args.cdp_port = zr.free_port(args.cdp_port)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    print(f"pages from {zr.WEB} at http://127.0.0.1:{args.port}; screenshots in {out}")
    edge = subprocess.Popen([str(zr.programs.browser()), *zr.programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={args.cdp_port}", f"--user-data-dir={profile}",
                             f"--window-size={args.width},{args.height}", "about:blank"],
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
