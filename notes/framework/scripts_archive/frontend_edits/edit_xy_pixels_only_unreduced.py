"""Main page (frontend/web/app.js): while the X-Y window is open, the points asked for are raised only when the trace
can then come unreduced, ceil(T f_s / 2) + 1 pixels up to the gateway's 65 536 (framework_plan.md, Section 76.2). A
longer span comes as minima and maxima whatever is asked for, which the window cannot draw, so asking for 65 536 then
only made every page's scope traces larger. frontend/checks/page_logic_check.js: a 2.7 s span asks for 64 801 points,
a 10 s span for no more than the plot's own. Run from the repository root.

    python edit_xy_pixels_only_unreduced.py"""
from pathlib import Path


def patch(path, edits):
    p = Path(path)
    raw = p.read_bytes().decode()
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in edits:
        assert s.count(old) == 1, (path, old)
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode())
    print(f"patched {p}")


patch("frontend/web/app.js", [
    ('''// pair) per pixel (interfaces.md, Section 9.8; the user's choice). While the X–Y window is open, at least every frame
// of the trace (xyPixels), which it needs.''',
     '''// pair) per pixel (interfaces.md, Section 9.8; the user's choice). While the X–Y window is open, at least every frame
// of the trace (xyPixels), which it needs, when the gateway allows that many.'''),
    ('''// The points the X–Y window needs: every frame of the span, two per pixel asked for, at most XY_MAX_PIXELS.
const xyPixels = () => Math.min(XY_MAX_PIXELS, Math.ceil(parseFloat($("span").value) * inputRate() / 2) + 1);''',
     '''// The points the X–Y window needs: every frame of the span, two per pixel asked for. A span of more frames than
// 2 * XY_MAX_PIXELS comes as minima and maxima whatever is asked for, which the window cannot draw: then nothing more
// is asked for, so that no page's scope gets larger traces for nothing.
const xyPixels = () => {
    // the span's frames, rounded (2.7 s at 48 kHz is 129 600.00000000001 in doubles); the + 1 covers a frame either way
    const px = Math.ceil(Math.round(parseFloat($("span").value) * inputRate()) / 2) + 1;
    return px <= XY_MAX_PIXELS ? px : 0;
};'''),
])

patch("frontend/checks/page_logic_check.js", [
    ('''    elements["span"].value = "10";
    run("sendScope()");
    check("X–Y: a 10 s span is held at the gateway's 65 536 points (pixels)", lastPixels(), 65536, 0);''',
     '''    elements["span"].value = "2.7";
    run("sendScope()");
    check("X–Y: a 2.7 s span asks for 129 600 frames: 64 801 points (pixels)", lastPixels(), 64801, 0);
    elements["span"].value = "10";
    run("sendScope()");
    check("X–Y: a 10 s span cannot come unreduced: no more than the plot's own points (pixels)", lastPixels(), before, 0);'''),
])
