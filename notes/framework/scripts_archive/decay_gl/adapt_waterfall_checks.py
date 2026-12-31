"""The 3D waterfall window's checks adapted to its drawing moved into the shared module wf3dview.js (framework_plan.md,
Section 181.6): what they read of the window's drawing state now comes through the window's view, wfView (the 2D
picture wfView.pic.pic and its spare canvas, the WebGL state wfView.gl, the mode, the camera, the flag of a repaint
due), the moved functions are called on it (perspectiveTicks, perspectiveEdges, perspectiveSegments, ringColumns,
resetCamera) or on Wf3dView and Wf3d (clampCamera, heights), and the page check loads wf3dview.js. The checks keep
what they check; only the names they reach the state by change.

Each replacement is exact text or a pattern with the count it must have in its file; a file is written only when every
count matches, with its own line endings, and nothing is written for a file whose counts do not.

Usage:  python adapt_waterfall_checks.py <frontend/checks folder>
"""
import re
import sys
from pathlib import Path

PERSP_F = "{boxH: 0.55, levelUnit: 'dBFS', depth: depthTicks}"
EDITS = {
    "waterfall_page_check.js": [
        ('"wf3dgl.js", "waterfall.js"]', '"wf3dgl.js", "wf3dview.js", "waterfall.js"]', 1),
        ('run("pic")', 'run("wfView.pic.pic")', 22),
        ('run("spare")', 'run("wfView.pic.spare")', 4),
        (re.compile(r"(?<![\w.])heights\("), "Wf3d.heights(", 3),
        ('check("waterfall.html loads sgramgl.js and wf3dgl.js after wf3d.js and before waterfall.js (1 = yes)",\n'
         '      yes(html.indexOf("/static/wf3d.js") < html.indexOf("/static/sgramgl.js") &&\n'
         '          html.indexOf("/static/sgramgl.js") < html.indexOf("/static/wf3dgl.js") &&\n'
         '          html.indexOf("/static/wf3dgl.js") < html.indexOf("/static/waterfall.js")), 1, 0);',
         'check("waterfall.html loads sgramgl.js, wf3dgl.js and wf3dview.js after wf3d.js and before waterfall.js " +\n'
         '      "(1 = yes)",\n'
         '      yes(html.indexOf("/static/wf3d.js") < html.indexOf("/static/sgramgl.js") &&\n'
         '          html.indexOf("/static/sgramgl.js") < html.indexOf("/static/wf3dgl.js") &&\n'
         '          html.indexOf("/static/wf3dgl.js") < html.indexOf("/static/wf3dview.js") &&\n'
         '          html.indexOf("/static/wf3dview.js") < html.indexOf("/static/waterfall.js")), 1, 0);', 1),
        ('run("glState.mode")', 'run("wfView.mode()")', 1),
        ("run(\"repaintDue = true; requestDraw.now('wf')\")", "run(\"wfView.repaint(); requestDraw.now('wf')\")", 2),
        ('run("camera")', 'run("wfView.camera")', 2),
        (re.compile(r"(?<![\w.])clampCamera\("), "Wf3dView.clampCamera(", 2),
        ("return perspectiveTicks(columns(g).ax, scale(), 0.55); })()",
         f"return wfView.perspectiveTicks(columns(g).ax, scale(), {PERSP_F}); }})()", 1),
        (re.compile(r"(?<![\w.])perspectiveEdges\("), "wfView.perspectiveEdges(", 2),
        ("    const s = perspectiveSegments(ax, sc, 0.55, E), T = perspectiveTicks(ax, sc, 0.55), "
         "k = T.freq.length + 4;",
         f"    const f = {PERSP_F};\n"
         "    const s = wfView.perspectiveSegments(ax, sc, f, E), T = wfView.perspectiveTicks(ax, sc, f), "
         "k = T.freq.length + 4;", 1),
        ('    const W = run("Wf3d"), db = W.drawBehind;\n'
         '    W.drawBehind = (...a) => { behind++; return db(...a); };',
         "    // the 2D picture's add (wf3d.js, Wf3d.stack, in the window's view), which draws the slices behind the picture\n"
         '    const S = run("wfView.pic"), add0 = S.add;\n'
         "    S.add = function (...a) { const ok = add0.apply(this, a); if (ok) behind++; return ok; };", 1),
        ("    W.drawBehind = db;", "    S.add = add0;", 1),
        ('run("repaintDue")', 'run("wfView.due")', 2),
    ],
    "waterfall_render_check.py": [
        ('PIXELS = "(() => { window.__px = pic.cx.getImageData(0, 0, pic.cv.width, pic.cv.height).data; '
         'return __px.length / 4; })()"',
         'PIXELS = ("(() => { const p = wfView.pic.pic; window.__px = p.cx.getImageData(0, 0, p.cv.width, '
         'p.cv.height).data; "\n          "return __px.length / 4; })()")', 1),
        ("flushed = () => pic.cx.getImageData(0, 0, 1, 1);", "flushed = () => wfView.pic.pic.cx.getImageData(0, 0, 1, 1);",
         1),
        ('COMPARE = """(() => { const a = window.__before, b = pic.cx.getImageData(0, 0, pic.cv.width, '
         'pic.cv.height).data;',
         'COMPARE = """(() => { const a = window.__before, p = wfView.pic.pic;\n'
         '  const b = p.cx.getImageData(0, 0, p.cv.width, p.cv.height).data;', 1),
        ("repaintDue = true;", "wfView.repaint();", 6),
        ("repaint: repaintDue", "repaint: wfView.due", 2),
    ],
    "wf_gl_render_check.py": [
        ("typeof glApply === 'function'", "typeof wfView === 'object'", 1),
        ("mode: glState.mode", "mode: wfView.mode()", 2),
        ("const r = glState.r,", "const r = wfView.gl.r,", 1),
        ("const before = glState.key,", "const before = wfView.gl.key,", 1),
        ("key: glState.key", "key: wfView.gl.key", 2),
        ("  const ring = window.__ring, g = geometry(plot), {M, C} = glColumns(g, columns(g));",
         "  const ring = window.__ring, g = geometry(plot);\n"
         "  const {M, C} = wfView.ringColumns(frameOf(g, columns(g), scale(), look()));", 1),
        ('SCALES = """(() => { const ax = columns(geometry(plot)).ax, T = perspectiveTicks(ax, scale(), boxHeight());',
         'SCALES = """(() => { const g = geometry(plot), C = columns(g), ax = C.ax;\n'
         "  const T = wfView.perspectiveTicks(ax, scale(), frameOf(g, C, scale(), look()));", 1),
        ('await cdp.js(f"camera = clampCamera({{az: {az}, el: 25, zoom: 1}}), true")',
         'await cdp.js(f"wfView.camera = {{az: {az}, el: 25, zoom: 1}}, true")', 1),
        ('await cdp.js("resetCamera(), true")', 'await cdp.js("wfView.resetCamera(), true")', 1),
        ("({...camera})", "({...wfView.camera})", 6),
        (re.compile(r"(?<![\w.])camera\.zoom\b"), "wfView.camera.zoom", 1),
        ("# (webgl_drawing_review.md, correctness case 4): glAdd skips the batch,",
         "# (webgl_drawing_review.md, correctness case 4): the drawing's add (wf3dview.js) skips the batch,", 1),
    ],
    "wf_capture_check.py": [
        ("(waterfall.js, labelAdd)", "(wf3dview.js, labelAdd)", 1),
    ],
}


def apply(text, edits, name):
    for old, new, want in edits:
        if isinstance(old, re.Pattern):
            got = len(old.findall(text))
            if got == want:
                text = old.sub(new, text)
        else:
            got = text.count(old)
            if got == want:
                text = text.replace(old, new)
        if got != want:
            return None, f"{name}: {old if isinstance(old, str) else old.pattern!r} found {got} times, not {want}"
    return text, ""


def main():
    folder = Path(sys.argv[1])
    results = {}
    for name, edits in EDITS.items():
        raw = (folder / name).read_bytes()
        crlf = b"\r\n" in raw
        text, why = apply(raw.decode("utf-8").replace("\r\n", "\n"), edits, name)
        if text is None:
            raise SystemExit(f"nothing written: {why}")
        results[name] = (text, crlf)
    for name, (text, crlf) in results.items():
        (folder / name).write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
        print(f"{name}: {len(EDITS[name])} replacements")


if __name__ == "__main__":
    main()
