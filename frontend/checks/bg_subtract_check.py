"""Checks the background subtracted from the main page's spectrum and spectrogram (frontend/web/bgsub.js and app.js;
notes/framework/framework_plan.md, Sections 172.3, 172.5 and 172.6) in a headless Edge, the pages served without an
engine or a gateway (capture_check.pages_app) and fed stand-in rows and frames (sgram_gl_render_check's steady rows,
a slope from -130 to -10 dBFS with three narrow lines; spectrum frames handed as the page's own message handler
hands them):

- the spectrogram, drawn in 2D and then by WebGL: a background measured from 0.5 s of rows, the switch Bkg pressed,
  the plot area at the colour map's lowest colour where the rows equal the background, a row with a tone 10 dB above
  it read by the cursor's code as Eq. (568) gives, Bottom at the background's 5th percentile as an entry of its own,
  not stored across reloads, the picture's Shown line naming the subtraction, and the switch released giving the
  earlier Bottom back;
- the gear's dialog: open for the plot, its line saying what is held, Escape shutting it;
- the rows handed to the 3D waterfall window (Section 172.7), to a stand-in window: raw while the switch is off;
  with it pressed, the live rows and the slices asked for less the background, code for code as the 2D
  spectrogram draws them, the tone by Eq. (568), the background named and Bottom's entry sent; raw again once
  it is released;
- the spectrum: a background measured from 0.3 s of frames, the frame drawn less the background (the floor where
  they are equal, Eq. (568) at a tone), Bottom's entry, the picture's Shown line;
- no exception in the page.

    python frontend/checks/bg_subtract_check.py
"""
import asyncio
import math
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession, web

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import capture_check as cc  # noqa: E402  (its pages, picture helper and Edge's start)
zr, sg = cc.zr, cc.sg


def check(name, ok, detail=""):
    zr.check(name, ok, str(detail))


def percentile_db(levels, p):
    """The level below which the fraction p of the levels lie, as bgsub.js's percentileDb takes it."""
    v = sorted(levels)
    return v[min(len(v) - 1, math.floor(p * (len(v) - 1)))]


STEADY = lambda i: -15.0 if i in (300, 301, 700) else -130 + 120 * i / 1025  # noqa: E731  (sg.SETUP's __steady)

# the spectrum's stand-in frames: two channels of 4097 bins at 48 kHz / 8192, a slope from -140 to -40 dBFS, and a
# tone at bin 1000 of `tone` dBFS (null: none); handed as app.js's handler hands a received frame
SPEC = """(() => {
  window.__specLevel = (i, tone) => (tone !== null && i === 1000) ? tone : -140 + 100 * i / 4097;
  window.__spec = tone => {
    const m = 4097, data = new Float32Array(2 * m);
    for (let c = 0; c < 2; c++) for (let i = 0; i < m; i++) data[c * m + i] = __specLevel(i, tone);
    const f = {kind: KIND_SPECTRUM, channels: 2, points: m, flags: 0, x0: 0, dx: 48000 / 8192, data};
    specRaw = f; bgFeedSpectrum(f); specFrame = bgSpectrumFrame(f); requestDraw("spectrum");
    return true;
  };
  return true;
})()"""

STATE_SG = """(() => { const st = bgState.spectrogram, sel = document.getElementById('sg-bottom');
  const o = [...sel.options].find(o => o.dataset.bg);
  return {on: st.on, held: !!st.bg, frames: st.bg ? st.bg.frames : 0, type: st.bg ? st.bg.type : null,
          pressed: document.getElementById('sg-bg').getAttribute('aria-pressed'), value: sel.value,
          bg: o ? o.value : null, text: o ? o.text : null, axis: [freqAxis(inputRate(), sg.dx).fmin,
          freqAxis(inputRate(), sg.dx).fmax], dx: sg.dx, gl: !!sgramPlot.glArea}; })()"""

LOWEST = """(() => { const lut = sgLut(); return [lut[0], lut[1], lut[2]]; })()"""


async def spectrogram(cdp, mode):
    print(f"the spectrogram, drawn {'in 2D' if mode == '2d' else 'by WebGL'}")
    await sg.set_gl(cdp, mode)
    await sg.fill_steady(cdp)
    await cdp.js("setField(document.getElementById('sg-bg-seconds'), '0.5'), true")
    await cdp.js("bgStartMeasure('spectrogram'), true")
    await cdp.js("(() => { for (let k = 0; k < 20; k++) __hand(__mk(3, __steady)); return true; })()")
    s = await cdp.js(STATE_SG)
    check("a background measured from 0.5 s of rows (47 rows of 10.67 ms at least)", s["held"] and s["frames"] >= 47,
          s)
    before = s["value"]
    await cdp.js("document.getElementById('sg-bg').click(), true")
    await cdp.js(sg.FRAMES)
    s = await cdp.js(STATE_SG)
    check("  the switch pressed: subtracting, aria-pressed true", s["on"] and s["pressed"] == "true", s)
    check(f"  drawn {'by WebGL' if mode != '2d' else 'in 2D'}", s["gl"] == (mode != "2d"), s)
    lo, hi = max(1, math.ceil(s["axis"][0] / s["dx"])), math.floor(s["axis"][1] / s["dx"])
    want = math.floor(percentile_db([STEADY(i) for i in range(lo, min(1024, hi) + 1)], 0.05))
    check(f"  Bottom at the background's 5th percentile, an entry of its own ({want} dBFS)",
          s["bg"] is not None and float(s["bg"]) == want and s["value"] == s["bg"] and "(background)" in s["text"], s)
    stored = await cdp.js("Object.keys(localStorage).filter(k => k.endsWith(':sg-bottom'))"
                          ".map(k => localStorage.getItem(k))")
    check("  the entry is not stored across reloads", s["bg"] not in (stored or []), stored)
    # rows equal to the background: nothing positive left, the colour map's lowest colour across the plot area
    g = await cdp.js(sg.GEOMETRY)
    img = await sg.plot_area(cdp, g, inset=4)
    lowest = tuple(await cdp.js(LOWEST))
    px = list(img.getdata())
    share = sum(1 for p in px if max(abs(p[k] - lowest[k]) for k in range(3)) <= 8) / len(px)
    check("  rows equal to the background drawn at the lowest colour (share of the plot area's pixels > 0.95)",
          share > 0.95, f"{share:.4f}")
    # a row with a tone 10 dB above the background at bin 500 (level -130 + 120 x 500 / 1025 = -71.46 dBFS)
    await cdp.js("__hand(__mk(1, (j, i) => i === 500 ? __steady(j, i) + 10 : __steady(j, i))), true")
    q = await cdp.js("(() => { const slot = (sg.head - 1 + sg.cap) % sg.cap; "
                     "return [sgCodeAt(slot, 500), sgCodeAt(slot, 400)]; })()")
    L = STEADY(500)
    exact = 10 * math.log10(10 ** ((L + 10) / 10) - 10 ** (L / 10))
    check("  the tone 10 dB above the background reads 10 log10(10^((L+10)/10) - 10^(L/10)) (+- 0.02 dB)",
          abs(q[0] / 100 - exact) <= 0.02, f"{q[0] / 100} against {exact:.3f}")
    check("  a bin equal to the background reads the floor code -32768", q[1] == -32768, q)
    pic = await cc.picture(cdp, "sgramPlot.canvas", g["l"] / 2, g["t"] + g["ph"] / 2)
    shown = next((ln for ln in pic["lines"] if ln.startswith("Shown:")), "")
    check("  the picture's Shown line names the subtraction",
          "background subtracted (mean of 0.5 s, measured at" in shown, shown)
    await cdp.js("document.getElementById('sg-bg').click(), true")
    s = await cdp.js(STATE_SG)
    check("  the switch released: not subtracting, Bottom's entry gone, the earlier Bottom chosen again",
          not s["on"] and s["pressed"] == "false" and s["bg"] is None and s["value"] == before, s)
    pic = await cc.picture(cdp, "sgramPlot.canvas", g["l"] / 2, g["t"] + g["ph"] / 2)
    check("  the picture without it", not any("background subtracted" in ln for ln in pic["lines"]), pic["lines"])


# A stand-in for the 3D waterfall window (framework_plan.md, Section 172.7): counted as open (hidden, so that no hello
# is needed), keeping the messages the page posts to it.
WF_STUB = """(() => { window.__wf = []; wfWin = {closed: false, postMessage: m => window.__wf.push(m)};
  wfHidden = true; wfHelloAt = performance.now(); return wfOpen(); })()"""
TONE_ROW = "(j, i) => i === 500 ? __steady(j, i) + 10 : __steady(j, i)"
HAND_WF = f"(() => {{ const b = __mk(1, {TONE_ROW}); sgAddRows(b); forwardWaterfall(b); return true; }})()"
# the last message to the window: its newest row at the tone's bin and at a bin equal to the background, how far its
# codes lie from the 2D spectrogram's newest row as drawn (sgCodeAt), and the main page's Bottom entry
WF_LAST = """(() => { const m = __wf.at(-1), o = (m.rows - 1) * m.bins, slot = (sg.head - 1 + sg.cap) % sg.cap;
  let worst = 0;
  for (let i = 0; i < m.bins; i++)
    worst = Math.max(worst, Math.abs(Math.round(m.data[o + i] * 100) - sgCodeAt(slot, i)));
  const e = [...document.getElementById('sg-bottom').options].find(o => o.dataset.bg);
  return {history: m.history, seq: m.seq, rows: m.rows, bg: m.bg, bgBottom: m.bgBottom, tone: m.data[o + 500],
          flat: m.data[o + 400], worst, entry: e ? e.value : null}; })()"""


async def waterfall(cdp):
    print("the rows handed to the 3D waterfall window (framework_plan.md, Section 172.7)")
    ok = await cdp.js(WF_STUB)
    check("a stand-in window counted as open", ok is True, ok)
    L = STEADY(500)
    exact = 10 * math.log10(10 ** ((L + 10) / 10) - 10 ** (L / 10))
    await cdp.js(HAND_WF)
    r = await cdp.js(WF_LAST)
    check("the subtraction off: the row as it came, nothing named, no Bottom entry sent",
          r["bg"] == "" and r["bgBottom"] is None and abs(r["tone"] - (L + 10)) <= 1e-4, r)
    await cdp.js("document.getElementById('sg-bg').click(), true")
    await cdp.js(HAND_WF)
    r = await cdp.js(WF_LAST)
    check(f"the switch pressed: the tone 10 dB above the background as Eq. (568) gives ({exact:.3f} dBFS, +- 0.02 dB)",
          abs(r["tone"] - exact) <= 0.02, r)
    check("  a bin equal to the background at a kept row's floor, the code -32768 (-327.68 dB)",
          abs(r["flat"] + 327.68) < 1e-3, r)
    check("  every bin the code the 2D spectrogram draws for the same row (sgCodeAt; largest difference 0)",
          r["worst"] == 0, r)
    check("  the background named as the spectrogram's picture names it",
          r["bg"].startswith("background subtracted (mean of 0.5 s, measured at"), r)
    check("  Bottom's entry sent: the main page's at the background's 5th percentile",
          r["entry"] is not None and r["bgBottom"] == float(r["entry"]), r)
    await cdp.js("postWaterfallSlices(4, 1, 7), true")
    r = await cdp.js(WF_LAST)
    check("the slices the window asks for (history) subtracted as well, the newest the tone's row",
          r["history"] and r["seq"] == 7 and r["rows"] == 4 and abs(r["tone"] - exact) <= 0.02 and
          abs(r["flat"] + 327.68) < 1e-3 and r["worst"] == 0 and r["bg"].startswith("background subtracted"), r)
    await cdp.js("document.getElementById('sg-bg').click(), true")
    await cdp.js(HAND_WF)
    r = await cdp.js(WF_LAST)
    check("the switch released: raw rows again, nothing named, no Bottom entry sent",
          r["bg"] == "" and r["bgBottom"] is None and abs(r["tone"] - (L + 10)) <= 1e-4, r)
    await cdp.js("(() => { wfWin = null; wfHidden = false; wfHelloAt = -Infinity; return true; })()")


async def dialog(cdp):
    print("the gear's dialog")
    await cdp.js("document.getElementById('sg-bg-gear').click(), true")
    d = await cdp.js("(() => { const d = document.getElementById('bg-dialog'); return {open: d.open, "
                     "title: document.getElementById('bg-title').textContent, "
                     "status: document.getElementById('bg-status').textContent, "
                     "seconds: document.getElementById('bg-seconds').value}; })()")
    check("it opens for the spectrogram with its length (0.5 s) and says what is held",
          d["open"] and d["title"] == "Background: spectrogram" and d["seconds"] == "0.5" and
          d["status"].startswith("Mean of 0.5 s") and "not subtracted" in d["status"], d)
    await cdp.key("Escape")
    check("  Escape shuts it", not await cdp.js("document.getElementById('bg-dialog').open"), "")


async def spectrum(cdp):
    print("the spectrum")
    await cdp.js(SPEC)
    before = await cdp.js("document.getElementById('ybottom').value")
    await cdp.js("setField(document.getElementById('spec-bg-seconds'), '0.3'), true")
    await cdp.js("bgStartMeasure('spectrum'), true")
    for _ in range(10):
        await cdp.js("__spec(null)")
        await asyncio.sleep(0.05)
    held = await cdp.js("(() => { const b = bgState.spectrum.bg; return b ? {frames: b.frames, rows: b.rows} : null; })()")
    check("a background measured from 0.3 s of frames, two rows of 4097 bins (frames about 60 ms apart: 4 or more)",
          held and held["rows"] == 2 and held["frames"] >= 4, held)
    await cdp.js("document.getElementById('spec-bg').click(), true")
    await cdp.js("__spec(-110)")
    r = await cdp.js("(() => ({on: bgState.spectrum.on, flat: specFrame.data[400], tone: specFrame.data[1000], "
                     "raw: specRaw.data[1000], value: document.getElementById('ybottom').value, "
                     "bg: [...document.getElementById('ybottom').options].filter(o => o.dataset.bg).map(o => o.value), "
                     "axis: [freqAxis(inputRate(), 48000 / 8192).fmin, freqAxis(inputRate(), 48000 / 8192).fmax], "
                     "top: specScale().top, shift: specScale().shift}))()")
    L = -140 + 100 * 1000 / 4097
    exact = 10 * math.log10(10 ** (-110 / 10) - 10 ** (L / 10))
    check("  subtracting: the frame drawn equals the background at bin 400, the floor -300", r["on"] and
          r["flat"] == -300, r)
    check("  a tone of -110 dBFS at bin 1000, 5.6 dB above the background, less it (+- 0.001 dB)", abs(r["tone"] - exact) <= 1e-3,
          f"{r['tone']} against {exact:.4f}")
    check("  the frame as received keeps the raw level", r["raw"] == -110, r["raw"])
    dx = 48000 / 8192
    lo, hi = max(1, math.ceil(r["axis"][0] / dx)), math.floor(r["axis"][1] / dx)
    want = math.floor(percentile_db([-140 + 100 * i / 4097 for i in range(lo, min(4096, hi) + 1)], 0.05) + r["shift"]
                      - r["top"])
    check(f"  Bottom's entry at the background's 5th percentile ({want} in the list's terms)",
          r["bg"] and float(r["bg"][0]) == want and r["value"] == r["bg"][0], r)
    g = await cdp.js(cc.RECT.format(canvas="specPlot.canvas"))
    pic = await cc.picture(cdp, "specPlot.canvas", g["l"] / 2, g["t"] + g["ph"] / 2)
    shown = next((ln for ln in pic["lines"] if ln.startswith("Shown:")), "")
    check("  the picture's Shown line names the subtraction", "background subtracted (mean of 0.3 s" in shown, shown)
    await cdp.js("document.getElementById('spec-bg').click(), true")
    r = await cdp.js("({on: bgState.spectrum.on, value: document.getElementById('ybottom').value, "
                     "flat: specFrame.data[400]})")
    check("  released: the raw frame drawn and the earlier Bottom", not r["on"] and r["value"] == before and
          r["flat"] != -300, r)


async def run():
    uploads = Path(tempfile.mkdtemp(prefix="scm-bg-up-"))
    port, cdp_port = zr.free_port(8881), zr.free_port(9341)
    runner = web.AppRunner(cc.pages_app(uploads))
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    base = f"http://127.0.0.1:{port}"
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    edge = subprocess.Popen([str(zr.programs.browser()), *zr.programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}",
                             "--window-size=1400,900", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        async with ClientSession() as session:
            t0 = time.monotonic()
            while True:
                try:
                    targets = await (await session.get(f"http://127.0.0.1:{cdp_port}/json/list")).json()
                    page = next(t for t in targets if t.get("type") == "page")
                    break
                except (OSError, StopIteration, ValueError):
                    if time.monotonic() - t0 > 20:
                        raise
                    await asyncio.sleep(0.3)
            ws = await session.ws_connect(page["webSocketDebuggerUrl"], max_msg_size=64 * 1024 * 1024)
            cdp = zr.Cdp(ws)
            task = asyncio.create_task(cdp.pump())
            for method in ("Runtime.enable", "Page.enable"):
                await cdp.call(method)
            await cdp.call("Emulation.setDeviceMetricsOverride", width=1400, height=900, deviceScaleFactor=1,
                           mobile=False)
            await zr.open_page(cdp, base, "/", cc.READY + " && typeof bgSwitch === 'function'")
            await cdp.js(sg.SETUP)
            await spectrogram(cdp, "2d")
            await dialog(cdp)
            await waterfall(cdp)
            why = zr.no_webgl2(await zr.webgl2(cdp), "force")
            if why:  # no WebGL2 at all in this browser: WebGL chosen draws in 2D, as the 2D part above
                zr.skip("the spectrogram drawn by WebGL", why)
            else:
                await spectrogram(cdp, "webgl")
            await spectrum(cdp)
            check("no exception in the page", not cdp.exceptions, cdp.exceptions[:3])
            task.cancel()
            await ws.close()
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        time.sleep(0.5)
        shutil.rmtree(profile, ignore_errors=True)
        shutil.rmtree(uploads, ignore_errors=True)
        await runner.cleanup()


def main():
    asyncio.run(run())
    print(zr.summary())
    return 1 if zr.FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
