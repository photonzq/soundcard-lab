"""zoom_render_check.py: a section for the main page's scope and spectrum (interfaces.md, Section 9.8, "The scope and the
spectrum"): their buttons before the scale controls; a scope zoom of both axes, the points asked for while its time is
zoomed, the axes the cursor, the trigger and the persistence picture read (scopeMap, lastScopeY), the trigger's drag
kept out while Zoom is on, Time span dropping the x view; a spectrum zoom on its logarithmic axis, the axis the cursor
reads (specMap), Top dropping the y view, and "zoomed" right of the mini legend.
Usage: python render_scope_section.py <path to frontend/checks/zoom_render_check.py>"""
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


SECTION = r'''
# ---- the main page: the scope and the spectrum ------------------------------------------------------------------------

# A two-channel scope trace over the span set (1 kHz and 3 kHz, 2000 points from the trigger position on) and a
# two-channel spectrum of 4097 bins at 48 kHz (peaks at 1 kHz and 3 kHz over a floor), the cross-spectrum off.
SCOPE_DATA = """(() => {
  $("cross").value = "off"; crossFields();
  const span = parseFloat($("span").value), x0 = -parseFloat($("tpos").value) * span, n = 2000, dx = span / n;
  const sd = new Float32Array(2 * n);
  for (let i = 0; i < n; i++) {
    const t = x0 + i * dx;
    sd[i] = 0.5 * Math.sin(2 * Math.PI * 1000 * t);
    sd[n + i] = 0.2 * Math.sin(2 * Math.PI * 3000 * t + 0.4);
  }
  scopeFrame = {kind: KIND_SCOPE, channels: 2, points: n, flags: 0, x0, dx, data: sd};
  const m = 4097, df = 24000 / (m - 1), fd = new Float32Array(2 * m);
  for (let k = 0; k < m; k++) {
    const f = k * df, peak = (f0, h) => h * Math.exp(-Math.pow((f - f0) / (2 * df), 2));
    fd[k] = -110 + 2 * Math.sin(k) + peak(1000, 104);
    fd[m + k] = -115 + 2 * Math.cos(k) + peak(3000, 101);
  }
  specFrame = {kind: KIND_SPECTRUM, channels: 2, points: m, flags: 0, x0: 0, dx: df, data: fd};
  requestDraw();
  return [span, n];
})()"""


async def scope_spectrum(cdp, base, out):
    print("Main page: the scope and the spectrum")
    await open_page(cdp, base, "/", "typeof scopeZoom === 'object' && typeof specZoom === 'object'")
    span, n = await cdp.js(SCOPE_DATA)
    await cdp.frames()
    place = json.loads(await cdp.js("""JSON.stringify(['scope', 'spectrum'].map(k => {
        const t = document.getElementById(k + '-zoom').parentElement, next = t.nextElementSibling;
        return next ? next.className : ''; }))"""))
    check("scope and spectrum: the zoom buttons before the scale controls", all("scales" in c for c in place),
          json.dumps(place))
    base_px = await cdp.js("scopePixels()")
    # the scope: x and y; more points asked for while x is zoomed
    g, px, py = await zoom_rect(cdp, "scopePlot", "scope", 0.40, 0.60, 0.20, 0.60)
    nx, ny = expected_view(g, px, py)
    z = json.loads(await cdp.js("JSON.stringify({x: scopeZoom.group.x, y: scopeZoom.yView, map: scopeMap,"
                                " last: lastScopeY, px: scopePixels(), pw: scopePlot.pw, dpr: devicePixelRatio || 1,"
                                " rate: inputRate()})"))
    check("scope: the rectangle became its view", z["x"] is not None and z["y"] is not None, json.dumps(z)[:300])
    if z["x"] and z["y"]:
        check_close("scope: x view's ends against the rectangle's, px", px_error(g, "x", z["x"], nx), 0, 1.0)
        check_close("scope: y view's ends against the rectangle's, px", px_error(g, "y", z["y"], ny), 0, 1.0)
        check_close("scope: the cursor's and the trigger's x axis (scopeMap) is the view's (left end)",
                    z["map"]["x0"], z["x"][0], 1e-12)
        check_close("scope: the level range the trigger and the persistence picture read (lastScopeY) is the view's",
                    z["last"]["ymax"], z["y"][1], 1e-12)
        want = min(32768, math.ceil(span * z["rate"]), round(base_px * span / (z["x"][1] - z["x"][0])))
        check_close("scope: the points asked for while zoomed (plot width x span / view width, capped)",
                    z["px"], max(base_px, want), 0)
    # the trigger's level line: with Zoom on a press on it starts no drag
    await cdp.js("document.getElementById('scope-zoom').click()")
    g = await geometry(cdp, "scopePlot")
    ly = await cdp.js("(() => { const m = scopeLevelMarks().find(k => !k.off); return m ? m.y : null; })()")
    if ly is not None:
        x0, y0 = round(g["left"] + g["ml"] + 30), round(g["top"] + ly)
        await cdp.mouse("mouseMoved", x0, y0)
        await cdp.mouse("mousePressed", x0, y0, 1)
        await cdp.mouse("mouseMoved", x0 + 80, y0 + 40, 1)
        drag_trig = await cdp.js("dragTrig")
        await cdp.mouse("mouseReleased", x0 + 80, y0 + 40)
        await cdp.frames()
        check("scope: with Zoom on, a press on the trigger's level line starts no trigger drag", drag_trig is None,
              f"dragTrig {drag_trig}")
    else:
        check("scope: a level line in the view to press on", False, "none in view")
    await cdp.shot(out / "scope_01_zoomed.png", ".panel:has(#scope)")
    await cdp.js("{ const s = document.getElementById('span'); s.selectedIndex = (s.selectedIndex + 1) % s.options.length;"
                 " s.dispatchEvent(new Event('change')); }")
    await cdp.frames()
    check("scope: Time span drops the x view", await cdp.js("scopeZoom.group.x === null"))
    check_close("scope: and the points asked for are the plot's width again", await cdp.js("scopePixels()"), base_px, 0)
    # the spectrum: its logarithmic or linear axis, x and y
    g, px, py = await zoom_rect(cdp, "specPlot", "spectrum", 0.45, 0.75, 0.05, 0.60)
    nx, ny = expected_view(g, px, py)
    sz = json.loads(await cdp.js("JSON.stringify({x: specZoom.group.x, y: specZoom.yView, fmin: specMap.ax.fmin,"
                                 " at0: specMap.ax.at(0), legend: specPlot.legendRight, ml: specPlot.m.l})"))
    check("spectrum: the rectangle became its view", sz["x"] is not None and sz["y"] is not None, json.dumps(sz))
    if sz["x"] and sz["y"]:
        check_close("spectrum: x view's ends against the rectangle's, px", px_error(g, "x", sz["x"], nx), 0, 1.0)
        check_close("spectrum: y view's ends against the rectangle's, px", px_error(g, "y", sz["y"], ny), 0, 1.0)
        check_close("spectrum: the cursor's axis (specMap) starts at the view (relative)", sz["at0"] / sz["x"][0] - 1, 0, 1e-12)
    check("spectrum: a mini legend drawn, so that 'zoomed' goes right of it", sz["legend"] is not None and
          sz["legend"] > sz["ml"], json.dumps(sz))
    await cdp.shot(out / "spectrum_01_zoomed.png", ".panel:has(#spectrum)")
    await cdp.js("{ const s = document.getElementById('ytop'); s.selectedIndex = Math.max(0, s.selectedIndex - 1);"
                 " s.dispatchEvent(new Event('change')); }")
    await cdp.frames()
    check("spectrum: Top drops the y view, the x view stays",
          await cdp.js("specZoom.yView === null && specZoom.group.x !== null"))
'''

sub("""

async def run(args, out, base):""", "\n" + SECTION + """

async def run(args, out, base):""")
sub("""                 "sweeps": sweeps, "main": main_page, "meters": meters, "strip": impedance_strip, "lockin": lockin}""",
    """                 "sweeps": sweeps, "main": main_page, "meters": meters, "strip": impedance_strip, "lockin": lockin,
                 "scope": scope_spectrum}""")
sub("""    ap.add_argument("--pages", default="", help="some of fra,filters,editor,impedance,calibration,sweeps,main,meters,"
                                                "strip,lockin (default: all)")""",
    """    ap.add_argument("--pages", default="", help="some of fra,filters,editor,impedance,calibration,sweeps,main,meters,"
                                                "strip,lockin,scope (default: all)")""")
sub("""Nothing plays sound and no engine is started.""",
    """Main page, the scope and the spectrum: their buttons before the scale controls; a scope zoom of both axes, the
points asked for while its time is zoomed, the axes its cursor, trigger and persistence picture read, the trigger's
drag kept out while Zoom is on, Time span dropping the x view and the points asked for with it; a spectrum zoom, the
axis its cursor reads, the mini legend that "zoomed" goes right of, and Top dropping the y view.

Nothing plays sound and no engine is started.""")
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("zoom_render_check.py edited;", "CRLF" if crlf else "LF")
