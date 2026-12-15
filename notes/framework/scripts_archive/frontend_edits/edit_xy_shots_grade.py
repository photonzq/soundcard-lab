r"""xy_window_shots.py, the render check of the X-Y window: cases of the heading's scale controls and of the
persistence drawn from the engine's picture (framework_plan.md, Section 76.7). The stand-in opener keeps the
grading settings of the latest hello; before the main page is marked closed, the check steps the x and y controls on
independent and on equal scales and from By hand, turns the persistence on and reads the settings sent, posts
pictures of the settings' number (and one of an older number) as the main page posts them, and measures the colours
drawn: the Y input's colour, the colour map's brightest entry, the fade after 1 s, a zoom's new settings and Clear.
The anchors must occur exactly once. Argument: the path of xy_window_shots.py.

    python edit_xy_shots_grade.py <path to xy_window_shots.py>"""
import sys
from pathlib import Path

p = Path(sys.argv[1])
s = p.read_text(encoding="utf-8")


def sub(old, new):
    global s
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"anchor found {n} times: {old[:90]!r}")
    s = s.replace(old, new)


sub("""OPENER = \"\"\"window.opener = {closed: false, hellos: 0, byes: 0,
  postMessage(m) { if (m && m.type === 'scm-xy-hello') this.hellos++; if (m && m.type === 'scm-xy-bye') this.byes++; }};""",
    """OPENER = \"\"\"window.opener = {closed: false, hellos: 0, byes: 0, grade: null,
  postMessage(m) { if (m && m.type === 'scm-xy-hello') { this.hellos++; this.grade = m.grade; }
    if (m && m.type === 'scm-xy-bye') this.byes++; }};""")

sub('''        await case("stale", "no trace for 4.5 s: 'no new trace for 3 s' on the plot", circle, settle=4.5)''',
    '''        await case("stale", "no trace for 4.5 s: 'no new trace for 3 s' on the plot", circle, settle=4.5)
        await scale_and_grade_cases(cdp, case, setv, circle, ell)''')

sub('''def line(name, m, expect):''',
    '''# The heading's boxes, the side panel's Range and the axes drawn.
SCALES = """JSON.stringify({x: document.getElementById('xy-x-scale-val').textContent,
  y: document.getElementById('xy-y-scale-val').textContent, range: document.getElementById('xy-range').value,
  dx: drawn && drawn.x, dy: drawn && drawn.y, pw: plot.pw, ph: plot.ph})"""

# A picture of the settings' number as the main page posts it: w x h bytes, the rows from `band[0]` to `band[1]` - 1
# lit at 255, the rest 0; fade and rate as given.
PICTURE = """(function (o) { const g = window.opener.grade; const w = g.width, h = g.height, bytes = new Uint8Array(w * h);
  for (let r = o.band[0]; r < o.band[1]; r++) bytes.fill(255, r * w, (r + 1) * w);
  window.postMessage({type: 'scm-xy-picture', w, h, bytes, fade: o.fade ?? 1, rate: o.rate ?? 0, rowFirst: o.band[0],
    rowEnd: o.band[1], generation: 1, records: 48000, seq: o.seq ?? g.seq, x0: g.x_range[0],
    dx: (g.x_range[1] - g.x_range[0]) / w}, location.origin); return true; })"""

# The colour in the plot area at the middle of the picture's row `row` (of h) and at its column w / 4, and the
# background's at a row far from it (the picture's row 1), as [r, g, b] of the canvas.
COLOUR_AT = """(function (row, other) { const P = plot, c = P.canvas, k = c.width / c.clientWidth, h = window.opener.grade.height;
  const at = r => Array.from(P.ctx.getImageData(Math.round((P.m.l + P.pw / 4) * k),
    Math.round((P.m.t + (r + 0.5) / h * P.ph) * k), 1, 1).data.slice(0, 3));
  return JSON.stringify({lit: at(row), bg: at(other)}); })"""


async def scale_and_grade_cases(cdp, case, setv, circle, ell):
    """The heading's scale controls, then the persistence drawn from the engine's picture."""
    async def scales(name, expect):
        await asyncio.sleep(0.3)  # the draw after the latest change
        m = json.loads(await cdp.js(SCALES))
        await cdp.shot(OUT / f"xy_{name}.png")
        print(f"{name}\\n   boxes x {m['x']!r}, y {m['y']!r}; Range {m['range']}; axes X {m['dx']} Y {m['dy']}; "
              f"plot area {m['pw']} x {m['ph']} px\\n   expected: {expect}")
        return m

    async def click(id_):
        await cdp.js(f"document.getElementById({json.dumps(id_)}).click(), true")
        await asyncio.sleep(0.3)

    await setv("xy-scale", "independent")
    await case("ellipse_for_scales", "the ellipse 0.8 x 0.2 FS, independent, auto: X [-1, 1], Y [-0.25, 0.25]", ell)
    await scales("scales_auto", "boxes greyed at the value at or above each half-range: x '±1 FS', y '±0.5 FS'")
    await click("xy-x-scale-dn")
    await scales("scales_x_down", "x one step down from 1: '±0.5 FS', X [-0.5, 0.5]; y still Auto")
    await click("xy-y-scale-up")
    await scales("scales_y_up", "y one step up from its half-range 0.25: '±0.5 FS', Y [-0.5, 0.5]")
    await click("xy-x-scale-auto")
    await click("xy-y-scale-auto")
    await scales("scales_auto_again", "Auto on both: X [-1, 1], Y [-0.25, 0.25] again")
    await setv("xy-scale", "equal")
    await case("ellipse_equal_scales", "equal, auto: one unit per pixel", ell)
    await scales("scales_equal_auto", "equal, Auto: the shorter axis (y, 466 px) '±1 FS' (its half-range 0.879), "
                 "the longer (x, 530 px) at the value at or above its own half-range 1: '±1 FS'")
    await click("xy-y-scale-dn")
    await scales("scales_equal_step", "equal, one step down on y from 0.879: the shorter axis y '±0.5 FS', Y [-0.5, 0.5]; "
                 "x follows at 1:1, ±0.5 x 530/466 = ±0.569, its box '±0.569 FS'")
    await click("xy-x-scale-up")
    await scales("scales_equal_step_x", "equal, + on x steps the shared value 0.5 to 1: y '±1 FS', x '±1.14 FS'")
    await click("xy-x-scale-auto")
    await setv("xy-range", "hand")
    for id_, v in (("xy-xlo", "0"), ("xy-xhi", "1"), ("xy-ylo", "-0.3"), ("xy-yhi", "0.3")):
        await setv(id_, v)
    await setv("xy-scale", "independent")
    await scales("scales_hand", "by hand X [0, 1], Y [-0.3, 0.3]: the boxes show the half-widths, x '±0.5 FS', "
                 "y '±0.3 FS'")
    await click("xy-x-scale-up")
    await scales("scales_hand_step", "+ on x leaves By hand: Range from the heading, x '±1 FS' (from 0.5), y at the "
                 "value at or above 0.3: '±0.5 FS'")
    await click("xy-x-scale-auto")
    await click("xy-y-scale-auto")

    # the persistence: on, its settings with the hello; then pictures of their number
    await setv("xy-scale", "equal")
    await case("circle_for_grade", "the circle, equal, auto", circle)
    await setv("xy-persist", "2")
    await asyncio.sleep(0.5)
    g = json.loads(await cdp.js("JSON.stringify(window.opener.grade)"))
    m = json.loads(await cdp.js(SCALES))
    print(f"grade_settings\\n   sent with the hello: {g}\\n   expected: on, length_by seconds, length 2, width "
          f"floor({m['pw']} / 4) x 4 = {int(m['pw'] // 4 * 4)}, height {round(m['ph'])}, x 0, y 1, x_range {m['dx']}, "
          f"y_range {m['dy']} (factors 1)")
    await cdp.js(f"{PICTURE}({{band: [20, 30]}})")
    await asyncio.sleep(0.4)
    cols = json.loads(await cdp.js(f"{COLOUR_AT}(25, 1)"))
    trace_rgb = json.loads(await cdp.js("JSON.stringify(cssRgb(cssVar(TRACES[1])))"))
    print(f"grade_picture\\n   the band's colour {cols['lit']}, the background {cols['bg']}; input 2's colour "
          f"{trace_rgb}\\n   expected: the band in input 2's colour, the trace not drawn")
    await case("grade_picture", "the picture's band of rows 20 to 29 in input 2's colour in place of the circle", None,
               settle=0.2)
    await setv("xy-colour", "map")
    await asyncio.sleep(0.3)
    cols = json.loads(await cdp.js(f"{COLOUR_AT}(25, 1)"))
    top = json.loads(await cdp.js("JSON.stringify(COLORMAPS.viridis[255].map(v => Math.round(255 * v)))"))
    print(f"grade_colour_map\\n   the band's colour {cols['lit']}; viridis's brightest entry {top}\\n   expected: equal "
          "within 1")
    await case("grade_colour_map", "the band in viridis's brightest colour", None, settle=0.2)
    await setv("xy-colour", "channel")
    await cdp.js(f"{PICTURE}({{band: [20, 30], fade: 1, rate: Math.log(255) / 2}})")
    await asyncio.sleep(1.0)
    cols = json.loads(await cdp.js(f"{COLOUR_AT}(25, 1)"))
    print(f"grade_fade\\n   after about 1 s: the band {cols['lit']}, the background {cols['bg']}, input 2's colour "
          f"{trace_rgb}\\n   expected: F = exp(-ln 255 / 2 x t), at t = 1 s 0.0626, sqrt 0.25: index 64 of 255, an "
          "opacity of 0.25 over the background")
    await case("grade_fade", "the band faded to a quarter's opacity after 1 s", None, settle=0.1)
    seq = json.loads(await cdp.js("JSON.stringify(window.opener.grade.seq)"))
    await cdp.js(f"{PICTURE}({{band: [40, 50], seq: {seq} - 1}})")
    await asyncio.sleep(0.3)
    cols = json.loads(await cdp.js(f"{COLOUR_AT}(45, 1)"))
    print(f"grade_old_seq\\n   a picture of the number before, rows 40 to 49: {cols['lit']} (background {cols['bg']})"
          "\\n   expected: not shown, the background")
    await cdp.js("zoom.take({l: 0.30 * plot.pw, r: 0.75 * plot.pw, t: 0.40 * plot.ph, b: 0.55 * plot.ph}),"
                 " requestDraw.now('xy'), true")
    await asyncio.sleep(0.4)
    g2 = json.loads(await cdp.js("JSON.stringify(window.opener.grade)"))
    m = json.loads(await cdp.js(SCALES))
    print(f"grade_zoom\\n   after a zoom: seq {g2['seq']} (was {seq}), x_range {g2['x_range']}, y_range "
          f"{g2['y_range']}\\n   expected: a new number and the view's ranges, X {m['dx']} Y {m['dy']}")
    await cdp.js("zoom.home(), true")
    await asyncio.sleep(0.3)
    s1 = json.loads(await cdp.js("JSON.stringify(window.opener.grade.seq)"))
    await click("xy-persist-clear")
    s2 = json.loads(await cdp.js("JSON.stringify(window.opener.grade.seq)"))
    print(f"grade_clear\\n   Clear: seq {s1} to {s2}\\n   expected: one more")
    await setv("xy-persist", "off")
    await asyncio.sleep(0.4)
    print(f"grade_off\\n   off: the hello's settings {await cdp.js('JSON.stringify(window.opener.grade)')}"
          "\\n   expected: null")


def line(name, m, expect):''')
p.write_text(s, encoding="utf-8")
print(f"patched {p}")
