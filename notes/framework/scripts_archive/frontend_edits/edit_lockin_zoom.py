"""lockin.js: zooming the lock-in page's plots (interfaces.md, Section 9.8), with its own copy of the zoom code (the
user's choice).
- The zoom section of plot.js, from its heading to its end marker, is copied in verbatim after ticks(), with the same
  end marker; zoom_logic_check.js checks that the two copies are the same and runs its checks on both.
- Plot (lockin.js's own) gains zoomedMark(right, top): "zoomed" in the secondary text colour on the plot area's colour,
  its box's right edge and top given (the strip chart's names of its lines take the top left, where plot.js puts it).
- The strip chart: its time streams, and the history's frames carry their own times (histT), so its x view is kept in
  them: while x is zoomed the view stays and the chart stops following; the span (its scale control) drops the x view,
  the y scale control, another quantity, other lines or another unit the y view.
- The X-Y plot and the phasor diagram zoom on equal scales in their squares; their zooms read the square's place from a
  stand-in object updated at each drawing. Another unit drops their views.
Usage: python edit_lockin_zoom.py <frontend/web folder>"""
import pathlib
import sys

web = pathlib.Path(sys.argv[1])
plot = (web / "plot.js").read_bytes().decode("utf-8").replace("\r\n", "\n")
HEAD = "// ---- zooming a plot (interfaces.md, Section 9.8)"
END = "// ---- end of zooming a plot"
a = plot.index(HEAD)
b = plot.index(END)
end_line = plot.index("\n", plot.index("\n", b) + 1)  # the marker is two comment lines
section = plot[a:end_line + 1]

p = web / "lockin.js"
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")
assert HEAD not in s


def sub(old, new):
    global s
    n = s.count(old)
    assert n == 1, f"{n} matches for: {old[:80]!r}"
    s = s.replace(old, new)


# the copy
sub("""function ticks(lo, hi, step, scale = 1) {
    const out = [];
    for (let y = Math.ceil(lo / step - 1e-9) * step; y <= hi + step * 1e-9; y += step)
        out.push([y, fmt(y / scale, step / scale)]);
    return out;
}
""",
    """function ticks(lo, hi, step, scale = 1) {
    const out = [];
    for (let y = Math.ceil(lo / step - 1e-9) * step; y <= hi + step * 1e-9; y += step)
        out.push([y, fmt(y / scale, step / scale)]);
    return out;
}

""" + section)

# the mark
sub("""    // Data that stopped coming: a line at the top of the plot area in the error colour over the last picture""",
    """    // A plot drawn over a zoom's view (interfaces.md, Section 9.8): "zoomed" in the secondary text colour on the plot
    // area's colour, its box's right edge at `right` and its top at `top` (by default the plot area's top right, where
    // the caller leaves room for "held"; plot.js puts it at the top left, which the strip chart's names take here).
    zoomedMark(right = this.m.l + this.pw - 4, top = this.m.t + 2) {
        const c = this.ctx, text = "zoomed";
        c.font = FONT;
        const w = (textWidth(c, text) || 7 * text.length) + 12;
        c.fillStyle = cssVar("--plot");
        c.fillRect(right - w, top, w, 18);
        c.fillStyle = cssVar("--text2");
        c.textAlign = "left"; c.textBaseline = "top";
        c.fillText(text, right - w + 6, top + 3);
    }

    // Data that stopped coming: a line at the top of the plot area in the error colour over the last picture""")

# the zooms
sub("""const phasor = new Plot($("li-phasor"), 8, "phasor");
""",
    """const phasor = new Plot($("li-phasor"), 8, "phasor");
// Zooming (interfaces.md, Section 9.8): the strip chart, whose time streams (its view is kept in the history's times,
// so that a zoomed chart stops following), and the X-Y and phasor plots on equal scales in their squares, whose places
// their zooms read from a stand-in updated at each drawing.
const stripZoom = zoomButtons("li-strip", new Zoom(strip, {onChange: () => requestDraw("strip")}));
const polarSquare = {canvas: polar.canvas, m: {l: 0, t: 0}, pw: 1, ph: 1};
const polarZoom = zoomButtons("li-polar", new Zoom(polarSquare, {equal: true, onChange: () => requestDraw("polar")}));
const phasorSquare = {canvas: phasor.canvas, m: {l: 0, t: 0}, pw: 1, ph: 1};
const phasorZoom = zoomButtons("li-phasor", new Zoom(phasorSquare, {equal: true, onChange: () => requestDraw("phasor")}));
let stripAxes = null, polarUnit = null, phasorUnit = null;  // what the zoomed axes showed when last drawn
// The right edge for "zoomed" at a plot's top right: left of "held" while the plots are held.
const zoomedRight = P => P.m.l + P.pw - 4 - (holding ? (textWidth(P.ctx, "held") || 28) + 16 : 0);
""")

# the strip chart
sub("""    const t1 = histT(nh - 1), t0 = t1 - num("li-span", 30), i0 = histFirstAt(t0);
    const red = stripReduce(fns, i0, nh, t0, t1, Math.max(1, Math.ceil(P.w * P.dpr)), show === "theta");""",
    """    // The time drawn (Section 9.8): it streams, so the view is kept in the history's own times; while x is zoomed it
    // stays and the chart stops following, at Home it follows again. Another quantity, other lines or another unit
    // drops the y view (the scale controls drop their axis's view).
    const tNew = histT(nh - 1), span = num("li-span", 30), xView = stripZoom.group.x;
    const t0 = xView ? xView[0] : tNew - span, t1 = xView ? xView[1] : tNew;
    const i0 = histFirstAt(t0), iEnd = xView ? Math.min(nh, histFirstAt(t1) + 1) : nh;
    const axesKey = show + lines.map(([j, w]) => `${j}${w}`).join(",") + plotUnit(on);
    if (stripAxes !== null && stripAxes !== axesKey) stripZoom.reset("y");
    stripAxes = axesKey;
    const red = stripReduce(fns, i0, iEnd, t0, t1, Math.max(1, Math.ceil(P.w * P.dpr)), show === "theta");"""),
sub("""    const sy = show === "theta" ? 45 : stripScale !== "auto" ? niceStep(hi - lo, 5) : (hi - lo) / 5;""",
    """    // the view: the time above, and the values' range unless zoomed (then a 1-2-5 step of its own)
    const view = stripZoom.view({x: [tNew - span, tNew], y: [lo, hi]});
    if (view.yZoomed) [lo, hi] = view.y;
    const sy = view.yZoomed ? niceStep(hi - lo, 5) : show === "theta" ? 45 : stripScale !== "auto" ?
        niceStep(hi - lo, 5) : (hi - lo) / 5;"""),
sub("""    for (let s = Math.ceil((t0 - t1) / sx) * sx; s <= 0; s += sx) P.gridX(X(t1 + s), fmt(s / timeAxis.scale, sx / timeAxis.scale));""",
    """    // the labels are the time before the newest frame, on the multiples of the step in the time drawn
    for (let s = Math.ceil((t0 - tNew) / sx - 1e-9) * sx; s <= t1 - tNew + sx * 1e-9; s += sx)
        P.gridX(X(tNew + s), fmt(s / timeAxis.scale, sx / timeAxis.scale));"""),
sub("""    P.frame(timeAxis.unit + " (0: latest)", show === "theta" ? "θ (°)" : plotUnit(on, ps));
    if (holding) P.held();
    if (staleSince) P.stale(...staleTexts());
    stripInfo(nh, t1);""",
    """    P.frame(timeAxis.unit + " (0: latest)", show === "theta" ? "θ (°)" : plotUnit(on, ps));
    if (holding) P.held();
    if (stripZoom.zoomed) P.zoomedMark(zoomedRight(P));
    if (staleSince) P.stale(...staleTexts());
    stripInfo(nh, tNew);"""),

# the X-Y plot
sub("""    const s = 2 * r / div, ps = axisScale(on, r);
    const grid = ticks(-r, r, s, ps);
    // the left margin from the widest label as measured (LCK-21), before the square is placed in it
    P.m.l = labelMargin(c, grid.map(([, lab]) => lab));
    const sq = square(P);
    const X = x => sq.ox + (x + r) / (2 * r) * sq.side, Y = y => sq.oy + (r - y) / (2 * r) * sq.side;
    c.lineWidth = 1;
    grid.forEach(([q, lab], i) => {
        const px = Math.round(X(q)) + 0.5, py = Math.round(Y(q)) + 0.5;
        c.strokeStyle = cssVar(Math.abs(q) < s / 1e6 ? "--frame" : "--grid");
        c.beginPath(); c.moveTo(px, sq.oy); c.lineTo(px, sq.oy + sq.side); c.stroke();
        c.beginPath(); c.moveTo(sq.ox, py); c.lineTo(sq.ox + sq.side, py); c.stroke();
        c.fillStyle = cssVar("--text2");""",
    """    let s = 2 * r / div, ps = axisScale(on, r);
    // the view (Section 9.8): equal scales in the square, whose place the zoom reads from polarSquare; another unit
    // drops it; a zoomed view has a grid of its own on each axis, of one step
    const unitKey = plotUnit(on);
    if (polarUnit !== null && polarUnit !== unitKey) polarZoom.reset();
    polarUnit = unitKey;
    const view = polarZoom.view({x: [-r, r], y: [-r, r]});
    const [x0, x1] = view.x, [y0, y1] = view.y;
    if (view.zoomed) {
        s = niceStep(x1 - x0, div);
        ps = axisScale(on, Math.max(Math.abs(x0), Math.abs(x1), Math.abs(y0), Math.abs(y1)));
    }
    const grid = view.zoomed ? ticks(x0, x1, s, ps) : ticks(-r, r, s, ps), gridY = view.zoomed ? ticks(y0, y1, s, ps) : grid;
    // the left margin from the widest label as measured (LCK-21), before the square is placed in it
    P.m.l = labelMargin(c, gridY.map(([, lab]) => lab));
    const sq = square(P);
    polarSquare.m.l = sq.ox; polarSquare.m.t = sq.oy; polarSquare.pw = polarSquare.ph = sq.side;
    const X = x => sq.ox + (x - x0) / (x1 - x0) * sq.side, Y = y => sq.oy + (y1 - y) / (y1 - y0) * sq.side;
    c.lineWidth = 1;
    gridY.forEach(([q, lab]) => {  // across, labelled at the left
        const py = Math.round(Y(q)) + 0.5;
        c.strokeStyle = cssVar(Math.abs(q) < s / 1e6 ? "--frame" : "--grid");
        c.beginPath(); c.moveTo(sq.ox, py); c.lineTo(sq.ox + sq.side, py); c.stroke();
        c.fillStyle = cssVar("--text2");
        c.textAlign = "right"; c.textBaseline = "middle"; c.fillText(lab, sq.ox - 6, py);
    });
    grid.forEach(([q, lab], i) => {  // up, labelled below
        const px = Math.round(X(q)) + 0.5;
        c.strokeStyle = cssVar(Math.abs(q) < s / 1e6 ? "--frame" : "--grid");
        c.beginPath(); c.moveTo(px, sq.oy); c.lineTo(px, sq.oy + sq.side); c.stroke();
        c.fillStyle = cssVar("--text2");"""),
sub("""        else { c.textAlign = "center"; c.fillText(lab, Math.max(half, Math.min(P.w - half, px)), sq.oy + sq.side + 6); }
        c.textAlign = "right"; c.textBaseline = "middle"; c.fillText(lab, sq.ox - 6, py);
    });""",
    """        else { c.textAlign = "center"; c.fillText(lab, Math.max(half, Math.min(P.w - half, px)), sq.oy + sq.side + 6); }
    });"""),
sub("""    c.textAlign = "right"; c.fillText("X", sq.ox + sq.side, sq.oy + sq.side + 18);
    if (holding) P.held();
    if (staleSince) P.stale(...staleTexts());
}""",
    """    c.textAlign = "right"; c.fillText("X", sq.ox + sq.side, sq.oy + sq.side + 18);
    if (holding) P.held();
    if (polarZoom.zoomed) P.zoomedMark(zoomedRight(P));
    if (staleSince) P.stale(...staleTexts());
}"""),

# the phasor diagram
sub("""    const sq = square(P);
    const cx = sq.ox + sq.side / 2, cy = sq.oy + sq.side / 2;""",
    """    const sq = square(P);
    let cx = sq.ox + sq.side / 2, cy = sq.oy + sq.side / 2;"""),
sub("""    const rad = Math.max(10, Math.min(sq.side / 2 - 22, cx - 6 - tw("180°"), P.w - 6 - tw("0°") - cx, cy - 18,
                                      P.h - cy - 18));""",
    """    let rad = Math.max(10, Math.min(sq.side / 2 - 22, cx - 6 - tw("180°"), P.w - 6 - tw("0°") - cx, cy - 18,
                                    P.h - cy - 18));
    const cxHome = cx;"""),
sub("""    const {step, rs} = phasorAuto, ps = axisScale(on, rs);  // the SI prefix of the outer circle's R in V or Pa
    c.lineWidth = 1;""",
    """    const {step, rs} = phasorAuto, ps = axisScale(on, rs);  // the SI prefix of the outer circle's R in V or Pa
    // the view (Section 9.8): equal scales in the square, whose place the zoom reads from phasorSquare; at home the
    // circle of R rs has the radius rad about the square's centre, and a zoom moves the centre and the scale; another
    // unit drops the view
    phasorSquare.m.l = sq.ox; phasorSquare.m.t = sq.oy; phasorSquare.pw = phasorSquare.ph = sq.side;
    const unitKey = plotUnit(on);
    if (phasorUnit !== null && phasorUnit !== unitKey) phasorZoom.reset();
    phasorUnit = unitKey;
    const half = sq.side / 2 / rad * rs, view = phasorZoom.view({x: [-half, half], y: [-half, half]});
    const k = sq.side / (view.x[1] - view.x[0]);  // pixels per unit of R
    cx = sq.ox - view.x[0] * k; cy = sq.oy + view.y[1] * k; rad = rs * k;
    if (view.zoomed) { c.save(); c.beginPath(); c.rect(sq.ox, sq.oy, sq.side, sq.side); c.clip(); }
    c.lineWidth = 1;"""),
sub("""        c.textAlign = "left"; c.textBaseline = "top";
        c.fillText(`${j + 1}`, sq.ox + 4, sq.oy + 4 + 16 * k);
    });
    c.lineWidth = 1;""",
    """        c.textAlign = "left"; c.textBaseline = "top";
        c.fillText(`${j + 1}`, sq.ox + 4, sq.oy + 4 + 16 * n);
    });
    if (view.zoomed) c.restore();
    c.lineWidth = 1;"""),
sub("""    on.forEach((j, k) => {
        const d = snap.demods[j], u = units[j], L = u.r(d.r) / rs * rad, ph = u.phase(d.phase);""",
    """    on.forEach((j, n) => {
        const d = snap.demods[j], u = units[j], L = u.r(d.r) / rs * rad, ph = u.phase(d.phase);"""),
sub("""    const unitRoom = sq.ox + sq.side - (cx + tw("90°") / 2 + 6);
    c.fillText(fitCanvasText(c, `R (${plotUnit(on, ps)})`, unitRoom), sq.ox + sq.side, sq.oy + 4);
    if (staleSince) P.stale(...staleTexts());""",
    """    const unitRoom = sq.ox + sq.side - (cxHome + tw("90°") / 2 + 6);
    c.fillText(fitCanvasText(c, `R (${plotUnit(on, ps)})`, unitRoom), sq.ox + sq.side, sq.oy + 4);
    if (view.zoomed) P.zoomedMark(sq.ox + sq.side - 4, sq.oy + sq.side - 22);  // the top's corners hold the names and R
    if (staleSince) P.stale(...staleTexts());"""),

# the scale controls drop their axis's view
sub("""    set: v => { stripScale = v; stripScaleIn = CalUnits.SYSTEMS[CalUnits.system()].linear; requestDraw("strip"); },""",
    """    set: v => {
        stripScale = v;
        stripScaleIn = CalUnits.SYSTEMS[CalUnits.system()].linear;
        stripZoom.reset("y");  // the y scale control: the y view goes (Section 9.8)
        requestDraw("strip");
    },"""),
sub("""$("li-span").addEventListener("change", sendStatsWindow);""",
    """$("li-span").addEventListener("change", sendStatsWindow);
$("li-span").addEventListener("change", () => stripZoom.reset("x"));  // the time span is the x scale control"""),

p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("lockin.js edited;", "CRLF" if crlf else "LF", f"(section of {len(section)} characters copied)")
