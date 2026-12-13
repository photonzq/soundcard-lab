"""zoom_render_check.py: sections for the plots that stream and the others added with them (interfaces.md, Section 9.8):
the main page's correlation and slices, the Meters trend (two axes) and histogram, the Impedance strip chart, and the
lock-in's strip chart, X-Y plot and phasor diagram; a --pages option to run some of the pages only.
Usage: python render_streams_sections.py <path to frontend/checks/zoom_render_check.py>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1])
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")


def sub(old, new):
    global s
    n = s.count(old)
    assert n == 1, f"{n} matches for: {old[:80]!r}"
    s = s.replace(old, new)


SECTIONS = r'''
# ---- the main page: the correlation and the spectrogram's slices ----------------------------------------------------

# A spectrum frame with the cross row holding a correlation against lag (a peak 1 ms late), the cross box open on the
# correlation, and 200 spectrogram rows of 513 bins (a tone wandering about 1 kHz), the slices on at a held point.
MAIN_DATA = """(() => {
  const n = 4097, half = (n - 1) / 2, rate = 48000;
  const data = new Float32Array(3 * n);
  for (let i = 0; i < n; i++) {
    const t = (i - half) / rate;
    data[i] = data[n + i] = -100;
    data[2 * n + i] = Math.exp(-Math.pow((t - 0.001) / 0.0003, 2)) * Math.cos(2 * Math.PI * 3000 * (t - 0.001));
  }
  specFrame = {kind: KIND_SPECTRUM, flags: FLAG_CROSS, channels: 3, points: n, data, x0: 0, dx: 1};
  $("cross").value = "correlation"; crossFields();
  $("cross-box").open = true;
  window.addRows = (count, first) => {
    const bins = 513, dx = 46.875, ri = 0.05, pad = (4 - count % 4) % 4;
    const buf = new ArrayBuffer(56 + count + pad + 4 * count * bins), dv = new DataView(buf);
    dv.setUint32(0, KIND_SPECTROGRAM, true); dv.setUint32(8, bins, true); dv.setFloat64(24, dx, true);
    dv.setUint32(32, count, true); dv.setUint32(36, 0, true); dv.setFloat64(40, ri, true);
    const rows = new Float32Array(buf, 56 + count + pad, count * bins);
    for (let j = 0; j < count; j++) {
      const f0 = 1000 + 400 * Math.sin((first + j) / 15);
      for (let k = 0; k < bins; k++) rows[j * bins + k] = -110 + 70 * Math.exp(-Math.pow((k * dx - f0) / 120, 2));
    }
    sgAddRows(buf);
  };
  addRows(200, 0);
  $("sg-slices").checked = true; sliceFields();
  requestDraw();
  return n;
})()"""


async def main_page(cdp, base, out):
    print("Main page: the correlation and the spectrogram's slices")
    await open_page(cdp, base, "/", "typeof corrZoom === 'object' && typeof sgAddRows === 'function'")
    await cdp.js(MAIN_DATA)
    await cdp.frames()
    await cdp.js("sgPin = {fr: 1000, age: 2}; requestDraw()")
    await cdp.frames()
    vis = json.loads(await cdp.js("JSON.stringify({corr: corrPlot.visible, row: sliceRowPlot.visible,"
                                  " bin: sliceBinPlot.visible, sg: sgramPlot.visible})"))
    check("the correlation and both slices are shown", all(vis.values()), json.dumps(vis))
    ids = await cdp.js("['corr-plot', 'sg-slice-row', 'sg-slice-bin'].filter(k => { const b = document.getElementById(k + '-zoom');"
                       " return b && b.closest('.plot-head') === document.getElementById(k).previousElementSibling; }).join(',')")
    check("Zoom, Undo and Home in the heading right above each of the three plots", ids == "corr-plot,sg-slice-row,sg-slice-bin",
          ids)
    # the correlation: x and y
    g, px, py = await zoom_rect(cdp, "corrPlot", "corr-plot", 0.45, 0.60, 0.10, 0.50)
    nx, ny = expected_view(g, px, py)
    cz = json.loads(await cdp.js("JSON.stringify({x: corrZoom.group.x, y: corrZoom.yView})"))
    check("correlation: the rectangle became its view", cz["x"] is not None and cz["y"] is not None, json.dumps(cz))
    if cz["x"] and cz["y"]:
        check_close("correlation: x view's ends against the rectangle's, px", px_error(g, "x", cz["x"], nx), 0, 1.0)
        check_close("correlation: y view's ends against the rectangle's, px", px_error(g, "y", cz["y"], ny), 0, 1.0)
    await cdp.shot(out / "main_01_correlation_zoomed.png", "#cross-box")
    # the row slice: frequency (its axis's kind) and level
    g, px, py = await zoom_rect(cdp, "sliceRowPlot", "sg-slice-row", 0.30, 0.70, 0.05, 0.60)
    nx, ny = expected_view(g, px, py)
    rz = json.loads(await cdp.js("JSON.stringify({x: rowZoom.group.x, y: rowZoom.yView})"))
    check("row slice: the rectangle became its view", rz["x"] is not None and rz["y"] is not None, json.dumps(rz))
    if rz["x"] and rz["y"]:
        check_close("row slice: x view's ends against the rectangle's, px", px_error(g, "x", rz["x"], nx), 0, 1.0)
    # the bin slice: its time streams; zoomed in x it stops following, at Home it follows again
    g, px, py = await zoom_rect(cdp, "sliceBinPlot", "sg-slice-bin", 0.50, 0.80, 0.50, 0.505)
    before = json.loads(await cdp.js("JSON.stringify({x: binZoom.group.x, total: sg.total})"))
    await cdp.js("addRows(40, 200); requestDraw('spectrogram')")
    await cdp.frames()
    after = json.loads(await cdp.js("JSON.stringify({x: binZoom.last.x, total: sg.total,"
                                    " newest: (sg.total - 1) * sg.rowInterval})"))
    check("bin slice: zoomed in x (flat rectangle)", before["x"] is not None, json.dumps(before))
    if before["x"]:
        check_close("bin slice: 40 rows later the time drawn stays (difference of the left end, s)",
                    after["x"][0] - before["x"][0], 0, 1e-9)
    await cdp.shot(out / "main_02_slices_zoomed.png", "#sg-slices-box")
    await cdp.js("document.getElementById('sg-slice-bin-home').click()")
    await cdp.frames()
    end = json.loads(await cdp.js("JSON.stringify({x: binZoom.last.x, newest: (sg.total - 1) * sg.rowInterval})"))
    check_close("bin slice: at Home it follows again (right end against the newest row, s)", end["x"][1], end["newest"], 1e-9)


# ---- the Meters page: the trend (two axes) and the histogram ----------------------------------------------------------

# Two traces in two units (an RMS in dBFS on the left axis, a peak frequency in Hz on the right), 180 s of values every
# 0.2 s up to now; the trend's box open on its last minute.
METERS_TREND = """(() => {
  $("mt-trend-box").open = true;
  for (const t of [...trend.traces]) removeTrace(t.id);
  addTrace({reading: "rms", ch: 0, unit: "dBFS"}, false);
  addTrace({reading: "peak_freq", ch: 0, unit: "Hz"}, false);
  const now = Date.now() / 1000;
  window.pushTrend = (from, to) => {
    for (let t = from; t <= to; t += 0.2) {
      trend.traces[0].data.push(t, -20 + 3 * Math.sin(t / 7) + 0.5 * Math.sin(t * 1.3));
      trend.traces[1].data.push(t, 1000 + 40 * Math.sin(t / 11));
    }
  };
  pushTrend(now - 180, now);
  $("mt-tr-span").value = "60"; $("mt-tr-span").dispatchEvent(new Event("change"));
  scheduleTrend();
  return trend.traces.length;
})()"""

# A histogram message (kind 8, interfaces.md, Section 29): two channels, 256 bins over ±1 FS, normal counts.
METERS_HIST = """(() => {
  $("mt-hist-box").open = true;
  const C = 2, B = 256, lo = -1, dx = 2 / B;
  const buf = new ArrayBuffer(80 + C * 96 + C * B * 8), dv = new DataView(buf);
  dv.setUint32(0, 8, true); dv.setUint32(4, C, true); dv.setUint32(8, B, true); dv.setUint32(12, 0, true);
  dv.setFloat64(16, lo, true); dv.setFloat64(24, dx, true); dv.setFloat64(32, 1, true); dv.setFloat64(40, 10, true);
  dv.setFloat64(48, 48000, true); dv.setFloat64(56, 0, true); dv.setFloat64(64, 0, true);
  for (let c = 0; c < C; c++) {
    const mean = c ? 0.1 : -0.05, sd = c ? 0.15 : 0.08, o = 80 + c * 96;
    [480000, mean, sd, Math.hypot(mean, sd), -0.9, 0.9, 0, 0, 0, 0, 0].forEach((v, k) => dv.setFloat64(o + 8 * k, v, true));
    const counts = new Float64Array(buf, 80 + C * 96 + c * B * 8, B);
    for (let b = 0; b < B; b++) {
      const x = lo + (b + 0.5) * dx;
      counts[b] = Math.round(480000 * dx / (sd * Math.sqrt(2 * Math.PI)) * Math.exp(-0.5 * Math.pow((x - mean) / sd, 2)));
    }
  }
  ScmHistogram.channels(2);
  ScmHistogram.frame(buf);
  ScmHistogram.paint();
  return C;
})()"""


async def meters(cdp, base, out):
    print("Meters page: the trend and the histogram")
    await open_page(cdp, base, "/meters", "typeof trendZoom === 'object' && trendZoom !== null && typeof addTrace === 'function'")
    n = await cdp.js(METERS_TREND)
    await cdp.frames()
    check("two traces in two units", n == 2, f"{n} traces")
    g, px, py = await zoom_rect(cdp, "trendPlot", "mt-tr-plot", 0.40, 0.80, 0.15, 0.70)
    nx, ny = expected_view(g, px, py)
    tz = json.loads(await cdp.js("JSON.stringify({x: trendZoom.group.x, y: trendZoom.yView, y2: trendZoom.yView2,"
                                 " home2: trendZoom.homeRange && trendZoom.last.y2})"))
    check("trend: the rectangle became its view on x, y and the second axis",
          tz["x"] is not None and tz["y"] is not None and tz["y2"] is not None, json.dumps(tz))
    if tz["x"] and tz["y"]:
        check_close("trend: x view's ends against the rectangle's, px", px_error(g, "x", tz["x"], nx), 0, 1.0)
        check_close("trend: y view's ends against the rectangle's, px", px_error(g, "y", tz["y"], ny), 0, 1.0)
    await cdp.js("new Promise(r => setTimeout(r, 1500))")
    await cdp.js("pushTrend(Date.now() / 1000 - 1.5, Date.now() / 1000); scheduleTrend()")
    await cdp.frames()
    later = await cdp.js("trendZoom.last.x")
    if tz["x"]:
        check_close("trend: 1.5 s later the time drawn stays (difference of the left end, s)", later[0] - tz["x"][0], 0, 1e-9)
    await cdp.shot(out / "meters_01_trend_zoomed.png", "#mt-trend-box")
    await cdp.js("document.getElementById('mt-tr-plot-home').click()")
    await cdp.frames()
    home = json.loads(await cdp.js("JSON.stringify({x: trendZoom.last.x, now: Date.now() / 1000})"))
    check_close("trend: at Home it follows again (right end against now, s)", home["x"][1], home["now"], 2.0)
    # the histogram
    await cdp.js(METERS_HIST)
    await cdp.frames()
    hz_ok = await cdp.js("!!document.getElementById('mt-hist-plot-zoom')")
    check("histogram: its zoom buttons made with its plot", hz_ok)
    if hz_ok:
        g, px, py = await zoom_rect(cdp, "ScmHistogram.plot", "mt-hist-plot", 0.30, 0.60, 0.05, 0.60)
        nx, ny = expected_view(g, px, py)
        hz = json.loads(await cdp.js("JSON.stringify({x: ScmHistogram.plot.zoom.group.x, y: ScmHistogram.plot.zoom.yView})"))
        check("histogram: the rectangle became its view", hz["x"] is not None and hz["y"] is not None, json.dumps(hz))
        if hz["x"] and hz["y"]:
            check_close("histogram: x view's ends against the rectangle's, px", px_error(g, "x", hz["x"], nx), 0, 1.0)
            check_close("histogram: y view's ends against the rectangle's, px", px_error(g, "y", hz["y"], ny), 0, 1.0)
        await cdp.js("{ const s = document.getElementById('mt-hist-scale'); s.value = 'log'; s.dispatchEvent(new Event('change')); }")
        await cdp.frames()
        check("histogram: the logarithmic scale drops the y view", await cdp.js("ScmHistogram.plot.zoom.yView === null"))
        await cdp.shot(out / "meters_02_histogram_zoomed.png", "#mt-hist-box")


# ---- the Impedance page's strip chart --------------------------------------------------------------------------------

# 200 spot readings, one a second up to now, of |Z| wandering about 8 ohm; the spot panel shown.
IMPEDANCE_STRIP = """(() => {
  strip.length = 0;
  const now = Date.now() / 1000;
  window.pushStrip = (from, to) => {
    for (let t = from; t <= to; t += 1) strip.push([t, {now: {abs: 8 + 0.5 * Math.sin(t / 9), phase_deg: 10 * Math.sin(t / 13),
      rs: 8, xs: 1, cs: 1e-6, ls: 1e-4, rp: 9, cp: 1e-6, lp: 1e-3, gp: 0.1, bp: 0.01, q: 0.1, d: 10}}]);
  };
  pushStrip(now - 199, now);
  document.getElementById('imp-spot-panel').hidden = false;
  document.getElementById('imp-strip-q').value = 'abs';
  requestDraw('strip');
  return strip.length;
})()"""


async def impedance_strip(cdp, base, out):
    print("Impedance page: the strip chart")
    await open_page(cdp, base, "/impedance", "typeof stripZoom === 'object' && typeof drawStrip === 'function'")
    await cdp.js(IMPEDANCE_STRIP)
    await cdp.frames()
    g, px, py = await zoom_rect(cdp, "stripPlot", "imp-strip", 0.40, 0.80, 0.10, 0.80)
    nx, ny = expected_view(g, px, py)
    sz = json.loads(await cdp.js("JSON.stringify({x: stripZoom.group.x, y: stripZoom.yView})"))
    check("strip chart: the rectangle became its view", sz["x"] is not None and sz["y"] is not None, json.dumps(sz))
    if sz["x"] and sz["y"]:
        check_close("strip chart: x view's ends against the rectangle's, px", px_error(g, "x", sz["x"], nx), 0, 1.0)
        check_close("strip chart: y view's ends against the rectangle's, px", px_error(g, "y", sz["y"], ny), 0, 1.0)
    await cdp.js("pushStrip(strip.at(-1)[0] + 1, strip.at(-1)[0] + 30); requestDraw('strip')")
    await cdp.frames()
    later = await cdp.js("stripZoom.last.x")
    if sz["x"]:
        check_close("strip chart: 30 readings later the time drawn stays (difference of the left end, s)",
                    later[0] - sz["x"][0], 0, 1e-9)
    await cdp.shot(out / "impedance_04_strip_zoomed.png", "#imp-spot-panel")


# ---- the lock-in page ------------------------------------------------------------------------------------------------

# Two demodulators on (a snapshot that says so, R and theta for the phasors) and 60 s of frames at 50 per second: X
# and Y of each turning slowly, the second smaller.
LOCKIN_DATA = """(() => {
  snap = {demods: Array.from({length: LI_DEMODS}, (_, j) => ({enabled: j < 2, r: j ? 0.04 : 0.1, phase: j ? 2.2 : 0.6,
                                                           x: 0, y: 0}))};
  window.pushFrames = (t0, n) => {
    const ch = 2 * LI_DEMODS, dx = 0.02, buf = new ArrayBuffer(32 + 4 * ch * n), dv = new DataView(buf);
    dv.setUint32(0, KIND_LOCKIN, true); dv.setUint32(4, ch, true); dv.setUint32(8, n, true);
    dv.setFloat64(16, t0, true); dv.setFloat64(24, dx, true);
    const v = new Float32Array(buf, 32, ch * n);
    for (let k = 0; k < n; k++) {
      const t = t0 + k * dx;
      for (let j = 0; j < 2; j++) {
        const r = (j ? 0.04 : 0.1) * (1 + 0.1 * Math.sin(t / 5)), a = (j ? 2.2 : 0.6) + 0.3 * Math.sin(t / 8);
        v[(2 * j) * n + k] = r * Math.cos(a);
        v[(2 * j + 1) * n + k] = r * Math.sin(a);
      }
    }
    addFrames(buf);
  };
  pushFrames(0, 3000);
  requestDraw();
  return chart.n;
})()"""


async def lockin(cdp, base, out):
    print("Lock-in page: the strip chart, the X-Y plot and the phasors")
    await open_page(cdp, base, "/lockin", "typeof stripZoom === 'object' && typeof addFrames === 'function'")
    n = await cdp.js(LOCKIN_DATA)
    await cdp.frames()
    check("the history holds the frames given", n == 3000, f"{n} frames")
    st = await cdp.js("(() => { const t = document.getElementById('li-strip-zoom').parentElement;"
                      " const next = t.nextElementSibling; return next ? next.className : ''; })()")
    check("strip chart: the zoom buttons before its first scale control", "scale" in st, st)
    g, px, py = await zoom_rect(cdp, "strip", "li-strip", 0.40, 0.80, 0.10, 0.80)
    nx, ny = expected_view(g, px, py)
    sz = json.loads(await cdp.js("JSON.stringify({x: stripZoom.group.x, y: stripZoom.yView})"))
    check("strip chart: the rectangle became its view", sz["x"] is not None and sz["y"] is not None, json.dumps(sz))
    if sz["x"] and sz["y"]:
        check_close("strip chart: x view's ends against the rectangle's, px", px_error(g, "x", sz["x"], nx), 0, 1.0)
        check_close("strip chart: y view's ends against the rectangle's, px", px_error(g, "y", sz["y"], ny), 0, 1.0)
    await cdp.js("pushFrames(60, 500); requestDraw()")
    await cdp.frames()
    later = await cdp.js("stripZoom.last.x")
    if sz["x"]:
        check_close("strip chart: 10 s of frames later the time drawn stays (difference of the left end, s)",
                    later[0] - sz["x"][0], 0, 1e-9)
    await cdp.js("{ const f = document.getElementById('li-span'); f.value = '20'; f.dispatchEvent(new Event('change')); }")
    await cdp.frames()
    check("strip chart: the time span (its scale control) drops the x view", await cdp.js("stripZoom.group.x === null"))
    # the X-Y plot and the phasors: equal scales in their squares
    for name, plot, prefix in (("X-Y plot", "polarSquare", "li-polar"), ("phasors", "phasorSquare", "li-phasor")):
        g, px, py = await zoom_rect(cdp, plot, prefix, 0.55, 0.90, 0.10, 0.30)
        z = json.loads(await cdp.js(f"JSON.stringify({{last: {plot}.zoom.last, zoomed: {plot}.zoom.zoomed, side: {plot}.pw}})"))
        L = z["last"]
        check(f"{name}: zoomed", z["zoomed"] is True, json.dumps(z)[:200])
        if z["zoomed"]:
            check_close(f"{name}: equal scales in the square, (x span) / (y span) - 1",
                        (L["x"][1] - L["x"][0]) / (L["y"][1] - L["y"][0]) - 1, 0, 1e-9)
    await cdp.shot(out / "lockin_01_zoomed.png")
'''

sub("""

async def run(args, out, base):""", "\n" + SECTIONS + """

async def run(args, out, base):""")
sub("""        for page_check in (fra, filters, editor, impedance, calibration, sweeps):
            await page_check(cdp, base, out)""",
    """        pages = {"fra": fra, "filters": filters, "editor": editor, "impedance": impedance, "calibration": calibration,
                 "sweeps": sweeps, "main": main_page, "meters": meters, "strip": impedance_strip, "lockin": lockin}
        for key in (args.pages.split(",") if args.pages else pages):
            page_check = pages[key]
            await page_check(cdp, base, out)""")
sub("""    ap.add_argument("--height", type=int, default=1100)""",
    """    ap.add_argument("--height", type=int, default=1100)
    ap.add_argument("--pages", default="", help="some of fra,filters,editor,impedance,calibration,sweeps,main,meters,"
                                                "strip,lockin (default: all)")""")
sub("""Nothing plays sound and no engine is started.""",
    """Main page: the correlation and the two slices of the spectrogram, each with its own heading; the bin slice's time
streams, so a zoom of x stops it following (more rows come and the time drawn stays) and Home lets it follow again.
Meters page: the trend with two axes (a rectangle takes the second axis's same rows), its time stopping while zoomed
and following at Home; the histogram, whose logarithmic scale drops the y view. Impedance page: the strip chart, its
time stopping while zoomed. Lock-in page: the strip chart (its buttons before its scale controls, its time stopping
while zoomed, its time span dropping the x view), and the X-Y plot and the phasors on equal scales in their squares.

Nothing plays sound and no engine is started.""")

p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("zoom_render_check.py edited;", "CRLF" if crlf else "LF")
