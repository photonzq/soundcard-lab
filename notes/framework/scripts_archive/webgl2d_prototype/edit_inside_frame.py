"""The spectrogram's picture drawn inside the plot's frame (framework_plan.md, Section 156.10, the user's choice), by
WebGL and by the 2D canvas alike: plot.js gains inner(), the plot area one CSS pixel in from each side with its edges on
whole pixels (where the plot area's tile lies with tiles); app.js draws the picture into that rectangle. The frequency
axis stays exact, each pixel column showing the frequency the axis gives at its place (sgColumns from the column's
fraction of the axis, f0 + fw c / F), so that a tone stays on its grid line; the time axis is fitted into the inner
rectangle, the newest row just under the frame, and the time grid, the break ticks, the held point and the cursor's
age follow the same mapping (sgMap.R). The render check then finds the event row from the first draw and the whole plot
the same both ways. Applied to the working files (their line endings kept); each replacement must find its text once.

    python edit_inside_frame.py REPO_ROOT
"""
import sys
from pathlib import Path

EDITS = {}


def edit(path, old, new):
    EDITS.setdefault(path, []).append((old, new))


W = "frontend/web/"
edit(W + "plot.js", r"""    // The tiles placed and sized for the margins in force""",
     r"""    // The plot area inside its frame (framework_plan.md, Section 156.10): one CSS pixel in from each side, where the
    // frame's line lies, its edges on whole pixels of the screen with tiles (the plot area's tile, layoutTiles) or of
    // the canvas without them. {l, t, w, h} in the plot's CSS pixels.
    inner() {
        const sd = this.tiles ? this.mdpr : this.dpr, snap = v => Math.round(v * sd) / sd;
        const pw = this.boxedAxes ? Math.round(this.pw) : this.pw, ph = this.boxedAxes ? Math.round(this.ph) : this.ph;
        const l = snap(this.m.l + 1), t = snap(this.m.t + 1);
        const r = Math.max(l, snap(this.m.l + pw - 1)), b = Math.max(t, snap(this.m.t + ph - 1));
        return {l, t, w: r - l, h: b - t};
    }

    // The tiles placed and sized for the margins in force""")

A = W + "app.js"
edit(A, r"""function sgColumns(F) {
    const ax = freqAxis(inputRate(), sg.dx);
    sg.lo = new Int32Array(F); sg.hi = new Int32Array(F); sg.w = new Float32Array(F);
    for (let c = 0; c < F; c++) {
        const fa = ax.at(c / F), fb = ax.at((c + 1) / F);""",
     r"""// The columns lie inside the frame (Section 156.10): column c covers the axis's fraction f0 + fw c / F to
// f0 + fw (c + 1) / F (sgPrepare sets sg.f0 and sg.fw), so that each shows the frequency the axis gives at its place.
function sgColumns(F) {
    const ax = freqAxis(inputRate(), sg.dx), at = c => ax.at(sg.f0 + sg.fw * c / F);
    sg.lo = new Int32Array(F); sg.hi = new Int32Array(F); sg.w = new Float32Array(F);
    for (let c = 0; c < F; c++) {
        const fa = at(c), fb = at(c + 1);""")
edit(A, r"""            const u = Math.min(sg.bins - 1.000001, Math.max(0, ax.at((c + 0.5) / F) / sg.dx));""",
     r"""            const u = Math.min(sg.bins - 1.000001, Math.max(0, at(c + 0.5) / sg.dx));""")
edit(A, r"""function sgPrepare() {
    const P = sgramPlot, waterfall = $("sg-orient").value === "waterfall";
    const F = Math.max(1, Math.round((waterfall ? P.pw : P.ph) * P.dpr));""",
     r"""function sgPrepare() {
    const P = sgramPlot, waterfall = $("sg-orient").value === "waterfall";
    // the picture inside the frame (Section 156.10): F device pixels along the frequency axis, which they cover from
    // the axis's fraction f0 by fw (the classic orientation's frequencies rise from the bottom)
    const R = P.inner();
    const F = Math.max(1, Math.round((waterfall ? R.w : R.h) * P.dpr));
    sg.f0 = waterfall ? (R.l - P.m.l) / P.pw : (P.m.t + P.ph - R.t - R.h) / P.ph;
    sg.fw = waterfall ? R.w / P.pw : R.h / P.ph;
    const place = [R.l, R.t, R.w, R.h, P.m.l, P.m.t, P.pw, P.ph, waterfall].join("/");""")
edit(A, r"""    const key = [F, sg.cap, sg.bins, sg.dx, $("xaxis").value, $("f-lo").value, $("f-hi").value, $("sg-cmap").value,""",
     r"""    const key = [F, place, sg.cap, sg.bins, sg.dx, $("xaxis").value, $("f-lo").value, $("f-hi").value,
                 $("sg-cmap").value,""")
edit(A, r"""        const colKey = [F, sg.cap, sg.bins, sg.dx, $("xaxis").value, $("f-lo").value, $("f-hi").value,
                        inputRate()].join(",");""",
     r"""        const colKey = [F, place, sg.cap, sg.bins, sg.dx, $("xaxis").value, $("f-lo").value, $("f-hi").value,
                        inputRate()].join(",");""")
edit(A, r"""    sgMap = {waterfall, ax, span};
    if (sg.count > 0) sgPrepare();
    if (sg.count > 0 && P.glArea) {  // the picture drawn by WebGL here, before the grid (sgramgl.js)
        const s = sg.scale, top = s.top - s.off, bottom = s.bottom - s.off;
        P.glArea.picture({area: [P.m.l, P.m.t, P.pw, P.ph], head: sg.head, count: sg.count, classic: !waterfall,""",
     r"""    const R = P.inner();  // the picture inside the frame; its time axis fitted into it (Section 156.10)
    sgMap = {waterfall, ax, span, R};
    if (sg.count > 0) sgPrepare();
    if (sg.count > 0 && P.glArea) {  // the picture drawn by WebGL here, before the grid (sgramgl.js)
        const s = sg.scale, top = s.top - s.off, bottom = s.bottom - s.off;
        P.glArea.picture({area: [R.l, R.t, R.w, R.h], head: sg.head, count: sg.count, classic: !waterfall,""")
edit(A, r"""        c.beginPath(); c.rect(P.m.l, P.m.t, P.pw, P.ph); c.clip();
        c.imageSmoothingEnabled = false;
        // Image coordinates (x: frequency pixel, y': row position, oldest 0 to newest cap - 1) to the screen.
        if (waterfall) c.transform(P.pw / sg.F, 0, 0, -P.ph / sg.cap, P.m.l, P.m.t + P.ph);
        else c.transform(0, -P.ph / sg.F, P.pw / sg.cap, 0, P.m.l, P.m.t + P.ph);""",
     r"""        c.beginPath(); c.rect(R.l, R.t, R.w, R.h); c.clip();
        c.imageSmoothingEnabled = false;
        // Image coordinates (x: frequency pixel, y': row position, oldest 0 to newest cap - 1) to the screen, inside
        // the frame (Section 156.10)
        if (waterfall) c.transform(R.w / sg.F, 0, 0, -R.h / sg.cap, R.l, R.t + R.h);
        else c.transform(0, -R.h / sg.F, R.w / sg.cap, 0, R.l, R.t + R.h);""")
edit(A, r"""        for (let t = 0; t <= span + 1e-9; t += tst) P.gridY(t / span * P.ph, fmt(-t / timeAxis.scale, tst / timeAxis.scale));
    } else {
        frequencyGrid(P, ax, true);
        for (let t = 0; t <= span + 1e-9; t += tst) P.gridX((1 - t / span) * P.pw, fmt(-t / timeAxis.scale, tst / timeAxis.scale));
    }""",
     r"""        // the time axis as the picture's, inside the frame (Section 156.10)
        for (let t = 0; t <= span + 1e-9; t += tst)
            P.gridY(R.t - P.m.t + t / span * R.h, fmt(-t / timeAxis.scale, tst / timeAxis.scale));
    } else {
        frequencyGrid(P, ax, true);
        for (let t = 0; t <= span + 1e-9; t += tst)
            P.gridX(R.l - P.m.l + (1 - t / span) * R.w, fmt(-t / timeAxis.scale, tst / timeAxis.scale));
    }""")
edit(A, r"""        if (waterfall) { const y = lineAt(P.m.t + age * P.ph, P.dpr); c.moveTo(P.m.l, y); c.lineTo(P.m.l + 8, y); }
        else { const x = lineAt(P.m.l + (1 - age) * P.pw, P.dpr); c.moveTo(x, P.m.t + P.ph); c.lineTo(x, P.m.t + P.ph - 8); }""",
     r"""        if (waterfall) { const y = lineAt(R.t + age * R.h, P.dpr); c.moveTo(P.m.l, y); c.lineTo(P.m.l + 8, y); }
        else {
            const x = lineAt(R.l + (1 - age) * R.w, P.dpr);
            c.moveTo(x, P.m.t + P.ph); c.lineTo(x, P.m.t + P.ph - 8);
        }""")
edit(A, r"""    const P = sgramPlot, {waterfall, ax, span} = sgMap;
    placeReadout(P, out);
    crosshair(P);
    const u = waterfall ? (hover.x - P.m.l) / P.pw : 1 - (hover.y - P.m.t) / P.ph;
    const age = (waterfall ? (hover.y - P.m.t) / P.ph : 1 - (hover.x - P.m.l) / P.pw) * span;""",
     r"""    const P = sgramPlot, {waterfall, ax, span, R} = sgMap;
    placeReadout(P, out);
    crosshair(P);
    const u = waterfall ? (hover.x - P.m.l) / P.pw : 1 - (hover.y - P.m.t) / P.ph;
    // the age as the picture places it, inside the frame (Section 156.10)
    const age = Math.max(0, (waterfall ? (hover.y - R.t) / R.h : 1 - (hover.x - R.l) / R.w)) * span;""")
edit(A, r"""    const P = sgramPlot, {waterfall, ax, span} = sgMap;
    const u = waterfall ? (x - P.m.l) / P.pw : 1 - (y - P.m.t) / P.ph;
    const age = (waterfall ? (y - P.m.t) / P.ph : 1 - (x - P.m.l) / P.pw) * span;""",
     r"""    const P = sgramPlot, {waterfall, ax, span, R} = sgMap;
    const u = waterfall ? (x - P.m.l) / P.pw : 1 - (y - P.m.t) / P.ph;
    const age = (waterfall ? (y - R.t) / R.h : 1 - (x - R.l) / R.w) * span;  // inside the frame (Section 156.10)""")
edit(A, r"""    const {waterfall, ax, span} = sgMap, c = P.ctx;
    const x = P.m.l + (waterfall ? ax.frac(sgPin.fr) * P.pw : (1 - sgPin.age / span) * P.pw);
    const y = P.m.t + (waterfall ? sgPin.age / span * P.ph : (1 - ax.frac(sgPin.fr)) * P.ph);""",
     r"""    const {waterfall, ax, span, R} = sgMap, c = P.ctx;
    const x = waterfall ? P.m.l + ax.frac(sgPin.fr) * P.pw : R.l + (1 - sgPin.age / span) * R.w;
    const y = waterfall ? R.t + sgPin.age / span * R.h : P.m.t + (1 - ax.frac(sgPin.fr)) * P.ph;""")

C = "frontend/checks/sgram_gl_render_check.py"
edit(C, r"""        # the plot area's outermost pixel row lies under the frame (with tiles, in the margins' tile): the event moved
        # first past two pixel rows' worth of rows
        await cdp.js(f"(() => {{ for (let k = 0; k < {int(2 * g['cap'] / h) + 2}; k++) sgAddRows(window.__floor);"
                     " drawSpectrogram(); return true; })()")
        seen = 0""",
     r"""        # the picture lies inside the frame (framework_plan.md, Section 156.10): the event counted from the draw in which
        # it is the newest row, just under the frame
        seen = 0""")
edit(C, r"""    check(f"  the whole plot with its margins (differing: {100 * share_m:.2f} %, largest {worst_m})", share_m < 0.02,
          f"{share_m:.4f}")""",
     r"""    check(f"  the whole plot with its margins and frame, the picture inside the frame both ways (differing: "
          f"{100 * share_m:.2f} %, largest {worst_m})", share_m < 0.001, f"{share_m:.4f}")""")
edit(C, r"""- One row at the top of the colour scale among floor rows, moved one row a draw once past the frame's pixel row: WebGL
  shows it in every draw (each pixel row the largest of its rows), the 2D canvas in about h / cap of them (the nearest
  row).""",
     r"""- One row at the top of the colour scale among floor rows, moved one row a draw from the draw in which it is the
  newest row, just under the frame: WebGL shows it in every draw (each pixel row the largest of its rows), the 2D canvas
  in about h / cap of them (the nearest row).""")

IF = "notes/framework/interfaces.md"
edit(IF, r"""  nearest row, so that a one-row event shows in every draw instead of about $h/\mathrm{cap}$ of them. The plot area's
  outermost device pixels lie under the frame in the margins' tiles, as with Section 153's tiles, so that the newest
  rows, about $\mathrm{cap}/h$ of them, are covered by the frame's line where the 2D canvas shows them through it.""",
     r"""  nearest row, so that a one-row event shows in every draw instead of about $h/\mathrm{cap}$ of them.
- **Inside the frame** (framework_plan.md, Section 156.10), both ways: the picture fills the plot area less one CSS
  pixel on each side, where the frame's line lies (`Plot.inner()`, the plot area's tile with tiles), so that no row
  lies under the frame. The frequency axis stays exact, each pixel column showing the frequency the axis gives at its
  place (`sgColumns` from the column's fraction of the axis); the time axis is fitted into the inner rectangle, the
  newest row just under the frame, and the time grid, the break ticks, the held point and the cursor's age follow it.""")


def main():
    root = Path(sys.argv[1])
    out = {}
    for rel, pairs in EDITS.items():
        raw = (root / rel).read_bytes().decode("utf-8")
        crlf = "\r\n" in raw
        text = raw.replace("\r\n", "\n")
        for old, new in pairs:
            if text.count(old) != 1:
                sys.exit(f"{rel}: found {text.count(old)} times: {old[:80]!r}")
            text = text.replace(old, new)
        out[rel] = text.replace("\n", "\r\n") if crlf else text
    for rel, text in out.items():
        (root / rel).write_bytes(text.encode("utf-8"))
        print("written", rel)


if __name__ == "__main__":
    main()
