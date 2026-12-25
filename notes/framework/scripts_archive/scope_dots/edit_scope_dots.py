"""One-off edit for the user's first step towards a better scope trace: a dots display, the samples drawn each as a dot
of its own instead of joined by straight lines.

- frontend/web/index.html: the Scope panel's list Draw (`sdraw`: Lines, the default, or Dots), remembered by the
  browser (data-persist), with its information.
- frontend/web/plot.js: `scopePath` takes `dots`: each value a square of 2 px in the trace's colour, a minimum-maximum
  frame's pairs as two dots each, and the path left empty for the caller's stroke.
- frontend/web/app.js: `drawScope` passes the list's choice; a change redraws the scope.
- frontend/checks/page_logic_check.js: Dots draws a square for every value of every channel shown, filled once per
  channel, both for samples and for minimum-maximum pairs; Lines draws none.
- notes/framework/interfaces.md: Section 9.13.

Argument: the repository root (the Drive checkout or a copy of it).
"""
import sys
from pathlib import Path

INFO = ("Lines joins the samples with straight lines. Dots draws each sample as a dot of its own, with nothing "
        "between: at short spans the samples lie several pixels apart, and the straight lines between them are not "
        "what the input held. Where the span holds more samples than twice the plot's width, each pixel column is "
        "drawn as its lowest and highest sample, two dots. The persistence picture and the measurements do not "
        "change.")

EDITS = {
    "frontend/web/index.html": [
        ("""                <label for="tmode">Trigger mode</label>
""", f"""                <label for="sdraw">Draw<button type="button" class="info" id="sdraw-help-i" data-info="sdraw-help" aria-label="Information">&#xE946;</button><span id="sdraw-help" class="info-pop" popover="manual">{INFO}</span></label>
                <select id="sdraw" data-persist>
                    <option value="lines" selected>Lines</option>
                    <option value="dots">Dots</option>
                </select>
                <label for="tmode">Trigger mode</label>
"""),
    ],
    "frontend/web/plot.js": [
        ("""// The path of one channel of a scope frame f (values d): minimum-maximum pairs as vertical strokes, or the samples
// joined. X maps a time in s and Y a value in FS to the plot area.
function scopePath(P, X, Y, f, d) {
    const c = P.ctx;
    c.beginPath();
    if (f.flags & 1) {  // minimum-maximum pairs
""", """// The path of one channel of a scope frame f (values d): minimum-maximum pairs as vertical strokes, or the samples
// joined. X maps a time in s and Y a value in FS to the plot area. With dots (interfaces.md, Section 9.13), each value
// is drawn as a square of 2 px in the stroke's colour, a pair's minimum and maximum as two, and the path is left empty
// for the caller's stroke.
function scopePath(P, X, Y, f, d, dots) {
    const c = P.ctx;
    c.beginPath();
    if (dots) {
        const pairs = (f.flags & 1) !== 0;
        for (let i = 0; i < f.points; i++) {
            const t = pairs ? f.x0 + (Math.floor(i / 2) + 0.5) * f.dx : f.x0 + i * f.dx;
            c.rect(P.m.l + X(t) - 1, P.m.t + Y(d[i]) - 1, 2, 2);
        }
        c.fillStyle = c.strokeStyle;
        c.fill();
        c.beginPath();
        return;
    }
    if (f.flags & 1) {  // minimum-maximum pairs
"""),
    ],
    "frontend/web/app.js": [
        ("""            scopePath(P, X, k === 1 ? Y : v => Y(v * k), f, d);
""", """            scopePath(P, X, k === 1 ? Y : v => Y(v * k), f, d, $("sdraw").value === "dots");  // Section 9.13
"""),
        ("""$("persist-colour").addEventListener("change", () => requestDraw("scope"));
""", """$("persist-colour").addEventListener("change", () => requestDraw("scope"));
$("sdraw").addEventListener("change", () => requestDraw("scope"));  // lines or dots (interfaces.md, Section 9.13)
"""),
    ],
    "frontend/checks/page_logic_check.js": [
        ("""    check(`both ticked: the legend names both, as on the Lock-in page (${d.texts.filter(t => /^Ch /.test(t))})`,
          d.texts.includes("Ch 1") && d.texts.includes("Ch 2") ? 1 : 0, 1, 0);
""", """    check(`both ticked: the legend names both, as on the Lock-in page (${d.texts.filter(t => /^Ch /.test(t))})`,
          d.texts.includes("Ch 1") && d.texts.includes("Ch 2") ? 1 : 0, 1, 0);
    // the Draw list (interfaces.md, Section 9.13): Dots draws a square of its own for every value of every channel
    // shown, filled once per channel; Lines draws none
    const squares = draw => {
        const was = elements["sdraw"].value;
        elements["sdraw"].value = draw;
        sctx.calls.rect = 0;
        sctx.calls.fill = 0;
        run("drawScope()");
        elements["sdraw"].value = was;
        return {rect: sctx.calls.rect || 0, fill: sctx.calls.fill || 0};
    };
    check(`Draw lists Lines first, the default ("${elements["sdraw"].value}")`,
          elements["sdraw"].value === "lines" ? 1 : 0, 1, 0);
    let lines = squares("lines"), dots = squares("dots");
    check(`Dots: a square for each of 2 x 480 samples, filled once per channel (${dots.rect - lines.rect} squares, ` +
          `${dots.fill - lines.fill} fills more than Lines)`,
          dots.rect - lines.rect === 960 && dots.fill - lines.fill === 2 ? 1 : 0, 1, 0);
    deliver(frame(1, 2, 400, 1, -0.001, 1e-5, new Float32Array(2 * 400).map((_, i) => (i % 2 ? 0.5 : -0.5))));
    lines = squares("lines");
    dots = squares("dots");
    check(`Dots on minimum-maximum pairs: two squares a pair, 2 x 200 pairs (${dots.rect - lines.rect} squares more)`,
          dots.rect - lines.rect === 800 ? 1 : 0, 1, 0);
    deliver(frame(1, 2, 480, 0, -0.001, 1 / 48000, vals));  // the samples again, for the checks below
"""),
    ],
    "notes/framework/interfaces.md": [
        ("""Node checks and `frontend/checks/nyquist_popup_render_check.py` (framework_plan.md, Section 144.7).

## 10. Results computed by the engine: the results mapping
""", """Node checks and `frontend/checks/nyquist_popup_render_check.py` (framework_plan.md, Section 144.7).

### 9.13 The scope's trace as lines or as dots

The user asked for a dots display as a first step towards a better scope trace. The Scope panel's list Draw (`sdraw`,
remembered by the browser as the panel's other lists are) chooses how a trace is drawn: Lines, the default, joins the
values with straight lines as before; Dots draws each value as a square of 2 px in the channel's colour, with nothing
between, so that the samples themselves are seen. At short spans they lie several pixels apart, and the lines between
them are not what the input held. A frame of minimum-maximum pairs (a span of more frames than twice the plot's width,
Section 10) is drawn as each pair's minimum and maximum, two dots in each pixel column. The choice is the page's alone:
the engine, the gateway, the persistence picture, the cursor's readout and the measurements are unchanged. The code is
`scopePath` in `frontend/web/plot.js`; `page_logic_check.js` checks a square for every value of every channel shown,
for samples and for minimum-maximum pairs, and none with Lines.

## 10. Results computed by the engine: the results mapping
"""),
    ],
}


def main():
    root = Path(sys.argv[1])
    for rel, edits in EDITS.items():
        path = root / rel
        raw = path.read_bytes().decode("utf-8")
        crlf = "\r\n" in raw
        text = raw.replace("\r\n", "\n")
        for old, new in edits:
            if text.count(old) != 1:
                sys.exit(f"{rel}: the text to replace is there {text.count(old)} times: {old[:80]!r}")
            text = text.replace(old, new)
        if crlf:
            text = text.replace("\n", "\r\n")
        path.write_bytes(text.encode("utf-8"))
        print(rel, "edited")


if __name__ == "__main__":
    main()
