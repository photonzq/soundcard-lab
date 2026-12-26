"""One-off edit: the fixes of the four correctness cases of notes/framework/webgl_drawing_review.md, which the user asked
to have fixed, each with its checks in the render checks, in four fixes after the review's cases.

Case 1, frontend/web/sgramgl.js (PICTURE_FS): the colour index clamped while a float and then converted to int, since
  GLSL ES 3.00 defines no conversion of a float beyond int's range (a linear Top of 1e-9 FS under 0 dBFS gives an index
  of about 1.8e11). frontend/checks/sgram_gl_render_check.py: rows of 0 dBFS under the smallest linear Top, every pixel
  of the picture the colour map's last colour and none its first, on the graphics processor and with the software
  renderer.
Case 2, sgramgl.js (area): a disposed area's context loss, which its own dispose() asks for and the browser brings
  later in a task of its own, is not passed to the page (opts.lost), so that a switch of the display setting between
  Automatic and WebGL does not end in 2D; the main page (sgGlLost) and the 3D waterfall window (glFail) alike.
  sgram_gl_render_check.py and wf_gl_render_check.py: the switches, WebGL drawing 300 ms after each.
Case 3, frontend/web/app.js (drawSpectrogram): the draw starts again when sgPrepare has gone over to 2D (the picture
  larger than WebGL's textures), since the frame begun before it went to the retired recorder.
  sgram_gl_render_check.py: fits() made false in the middle of a draw, the picture read back from the new context
  before any frame.
Case 4, frontend/web/waterfall.js (glAdd): a batch skipped because the ring holds other columns clears the ring's
  key, so that the next draw fills the ring even where the settings came back to the ring's own before it.
  wf_gl_render_check.py: rows taken with the frequency axis switched and switched back before the draw.

Arguments: the repository root and, optionally, keys (the fixes' edits applied in the order given, in place; with no
keys every edit in the order of FILES), or --file PATH KEY to apply one key's edits of one file to the file at PATH
(KEY: sgramgl1, sgcheck1, sgramgl2, sgcheck2, wfcheck2, app3, sgcheck3, waterfall4, wfcheck4), for the commits, one a
fix, built from HEAD's text. Each old text must occur exactly once.
"""
import sys
from pathlib import Path

SGRAMGL1 = [  # case 1: the colour index clamped while a float
    ("""    float idx = lin ? kl * pow(10.0, v / 20.0) : (v - bottom) * k;
    o = texelFetch(lut, ivec2(clamp(int(floor(idx + 0.5)), 0, 255), 0), 0);
}`;
""", """    float idx = lin ? kl * pow(10.0, v / 20.0) : (v - bottom) * k;
    // clamped while a float, then converted: an index beyond the range of int (a linear Top of 1e-9 FS under a level
    // of 0 dBFS gives about 1.8e11) has no defined conversion to int, so that a clamp after it could not be relied on
    // (The OpenGL ES Shading Language 3.00, revision 6, Section 5.4.1, p. 61,
    // https://registry.khronos.org/OpenGL/specs/es/3.0/GLSL_ES_Specification_3.00.pdf; webgl_drawing_review.md,
    // correctness case 1)
    o = texelFetch(lut, ivec2(int(clamp(floor(idx + 0.5), 0.0, 255.0)), 0), 0);
}`;
"""),
]

SGCHECK1 = [  # case 1's check: rows of 0 dBFS under the smallest linear Top
    ("""- A lost context: the drawing goes back to 2D and still draws.
With the drawing on the processor (--disable-gpu): Automatic draws in 2D; WebGL draws with the software renderer.
""", """- A linear Top of 1e-9 FS over rows of 0 dBFS: the picture all the colour map's last colour, none of it the first
  (webgl_drawing_review.md, correctness case 1).
- A lost context: the drawing goes back to 2D and still draws.
With the drawing on the processor (--disable-gpu): Automatic draws in 2D; WebGL draws with the software renderer, the
linear Top of 1e-9 FS as with the graphics processor.
"""),
    ('''async def gpu_checks(cdp, base, out):
''', '''# A linear Top of 1e-9 FS over rows of 0 dBFS (webgl_drawing_review.md, correctness case 1): every kept row a tone of
# 0 dBFS at bin 500 over a floor of -120 dBFS, the linear Top at its smallest step (1e-9 of the first step above full
# scale). The colour index, 255 A / A_top, is then about 1.8e11 at the tone, beyond the range of int, and 1.8e5 at the
# floor, so that every pixel of the picture takes the colour map's last colour, the grid's lines apart; an index
# converted to int before its clamp may give the first instead, since the conversion is not defined beyond int's range.
# The Top list is filled for the linear axis by sgScale. NEAR: the largest channel difference of a pixel counted as one
# of the two colours.
HUGE = """(() => {
  const set = (id, v) => { const e = $(id); e.value = v; e.dispatchEvent(new Event("change")); };
  window.__was = {laxis: $("sg-laxis").value, top: $("sg-top-lin").value};
  set("sg-laxis", "lin");
  sgScale();
  const sel = $("sg-top-lin");
  set("sg-top-lin", sel.options[sel.options.length - 1].value);
  const tone = __mk(4, (j, i) => (i === 500 ? 0 : -120));
  for (let k = 0; k < sg.cap / 4 + 4; k++) sgAddRows(tone);
  requestDraw("spectrogram");
  const map = COLORMAPS[$("sg-cmap").value], rgb = e => e.map(v => Math.round(255 * v));
  return {top: sel.options[sel.selectedIndex].text, first: rgb(map[0]), last: rgb(map[255])};
})()"""
UNDO_HUGE = """(() => {
  const set = (id, v) => { const e = $(id); e.value = v; e.dispatchEvent(new Event("change")); };
  set("sg-laxis", __was.laxis);
  set("sg-top-lin", __was.top || "auto");
  return true;
})()"""
NEAR = 24


async def huge_index(cdp, who):
    info = await cdp.js(HUGE)
    await cdp.js(FRAMES)
    g = await cdp.js(GEOMETRY)
    img = await plot_area(cdp, g)
    p, n = img.load(), img.width * img.height

    def count(ref):
        return sum(1 for y in range(img.height) for x in range(img.width)
                   if max(abs(p[x, y][c] - ref[c]) for c in range(3)) <= NEAR)
    first, last = count(info["first"]), count(info["last"])
    check(f"{who}, a linear Top of {info['top']} over rows of 0 dBFS: the picture the colour map's last colour "
          f"({100 * last / n:.1f} %), none of it the first ({first} pixels)",
          g["gl"] and first == 0 and last > 0.8 * n, f"WebGL {g['gl']}, {first} {last / n:.3f}")
    await cdp.js(UNDO_HUGE)
    await fill_steady(cdp)


async def gpu_checks(cdp, base, out):
'''),
    ("""
    # a lost context
    await set_gl(cdp, "auto")
""", """
    # a linear Top of 1e-9 FS over rows of 0 dBFS (webgl_drawing_review.md, correctness case 1)
    await set_gl(cdp, "auto")
    await huge_index(cdp, "WebGL on the graphics processor")

    # a lost context
    await set_gl(cdp, "auto")
"""),
    ("""        check(f"  steady rows: the software renderer's picture as the 2D canvas's (differing: {100 * share:.2f} %, "
              f"largest {worst})", share < 0.01, f"{share:.4f}")
""", """        check(f"  steady rows: the software renderer's picture as the 2D canvas's (differing: {100 * share:.2f} %, "
              f"largest {worst})", share < 0.01, f"{share:.4f}")
        await set_gl(cdp, "webgl")
        await huge_index(cdp, "  the software renderer")
"""),
]

SGRAMGL2 = [  # case 2: a disposed area's context loss not passed on
    ("""    // context; null where WebGL2 cannot draw (opts.caveat as available()). opts.lost(): called when the context is
    // lost, so that the page goes back to the 2D drawing. opts.depth and opts.antialias ask for a depth buffer and for
    // the context's multisampling (the 3D waterfall's slices, wf3dgl.js).
""", """    // context; null where WebGL2 cannot draw (opts.caveat as available()). opts.lost(): called when the context is
    // lost while the area is in use, so that the page goes back to the 2D drawing; not for the loss that dispose()
    // asks for. opts.depth and opts.antialias ask for a depth buffer and for the context's multisampling (the 3D
    // waterfall's slices, wf3dgl.js).
"""),
    ("""        let textUsed = false, cursorAt = null, lost = false;
""", """        let textUsed = false, cursorAt = null, lost = false, disposed = false;
"""),
    ("""        cv.addEventListener("webglcontextlost", e => {
            e.preventDefault();
            lost = true;
            if (opts.lost) opts.lost();
        });
""", """        // dispose() loses the context on purpose, and the browser fires its event later, in a task of its own, when a
        // new area may already draw in this one's place: that loss is not the page's (webgl_drawing_review.md,
        // correctness case 2)
        cv.addEventListener("webglcontextlost", e => {
            e.preventDefault();
            lost = true;
            if (opts.lost && !disposed) opts.lost();
        });
"""),
    ("""            dispose() {
                text.remove();
""", """            dispose() {
                disposed = true;  // the loss asked for below is not passed on (the listener above)
                text.remove();
"""),
]

SGCHECK2 = [  # case 2's check on the main page: Automatic to WebGL and back
    ("""- A change of the colour map: the time of the draw that follows, WebGL against 2D.
""", """- A change of the colour map: the time of the draw that follows, WebGL against 2D.
- The display setting switched from Automatic to WebGL and back: WebGL draws 300 ms after each switch, the retired
  context's loss, whose event comes in a task of its own, not taken for the new one's (webgl_drawing_review.md,
  correctness case 2).
"""),
    ('''async def gpu_checks(cdp, base, out):
''', '''# The display setting switched from Automatic to WebGL and back (webgl_drawing_review.md, correctness case 2): the
# renderer read after 10 frames and 300 ms, once the retired area's loss has come.
SWITCH = """(async () => {
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const frame = () => new Promise(r => requestAnimationFrame(() => r()));
  const out = {};
  for (const gl of ["webgl", "auto"]) {
    ScmDisplay.set({gl});
    for (let k = 0; k < 10; k++) await frame();
    await wait(300);
    out[gl] = {mode: sgGl.mode, failed: sgGl.failed, gl: !!sgramPlot.glArea};
  }
  return out;
})()"""


async def gpu_checks(cdp, base, out):
'''),
    ("""    # a linear Top of 1e-9 FS over rows of 0 dBFS (webgl_drawing_review.md, correctness case 1)
""", """    # the display setting switched from Automatic to WebGL and back (webgl_drawing_review.md, correctness case 2): each
    # switch disposes the area in use, whose context dispose() loses; the browser brings that loss's event later, in a
    # task of its own, which the retired area does not pass on, so that WebGL draws after each switch
    await set_gl(cdp, "auto")
    sw = await cdp.js(SWITCH)
    check(f"the setting switched from Automatic to WebGL and back: WebGL draws 300 ms after each switch "
          f"({sw['webgl']['mode']}, then {sw['auto']['mode']})",
          sw["webgl"] == {"mode": "gl-any", "failed": False, "gl": True} and
          sw["auto"] == {"mode": "gl-gpu", "failed": False, "gl": True}, sw)

    # a linear Top of 1e-9 FS over rows of 0 dBFS (webgl_drawing_review.md, correctness case 1)
"""),
]

WFCHECK2 = [  # case 2's check in the 3D waterfall window: WebGL to Automatic
    ("""- A lost context: the 2D drawing again, the perspective drawn oblique and said so; WebGL chosen again draws again.
""", """- A lost context: the 2D drawing again, the perspective drawn oblique and said so; WebGL chosen again draws again.
- Automatic chosen after WebGL: WebGL draws 300 ms later, the retired context's loss, whose event comes in a task of
  its own, not taken for the new one's (webgl_drawing_review.md, correctness case 2).
"""),
    ("""    await set_view(cdp, "oblique")
    await set_wf(cdp, "auto")
    # the graphics processor's two WebGL pictures, for the run on the processor
""", """    await set_view(cdp, "oblique")
    await set_wf(cdp, "auto")
    # Automatic chosen after WebGL (webgl_drawing_review.md, correctness case 2): the switch disposes the area in use,
    # whose context dispose() loses; the browser brings that loss's event later, in a task of its own, which the retired
    # area does not pass on, so that WebGL still draws
    await asyncio.sleep(0.3)
    await settle(cdp)
    back = await cdp.js(GEOMETRY)
    check(f"  Automatic chosen after WebGL: drawn by WebGL 300 ms later ({back['mode']}), the retired context's loss "
          "not taken for the new one's", back["gl"] and back["mode"] == "gl-gpu", back)
    # the graphics processor's two WebGL pictures, for the run on the processor
"""),
]

APP3 = [  # case 3: the draw starts again after a switch to 2D inside sgPrepare
    ("""    sgMap = {waterfall, ax, span, R};
    if (sg.count > 0) sgPrepare();
    if (sg.count > 0 && P.glArea) {  // the picture drawn by WebGL here, before the grid (sgramgl.js)
""", """    sgMap = {waterfall, ax, span, R};
    if (sg.count > 0) sgPrepare();
    // Where the picture is larger than WebGL's textures, sgPrepare goes over to 2D at once (Section 156.9), which makes
    // the plot area's tiles and their context again (Plot.useGl): the frame begun above went to the retired recorder,
    // whose drawing is lost, so the draw starts again with the new context (webgl_drawing_review.md, correctness
    // case 3).
    if (P.ctx !== c) return drawSpectrogram();
    if (sg.count > 0 && P.glArea) {  // the picture drawn by WebGL here, before the grid (sgramgl.js)
"""),
]

SGCHECK3 = [  # case 3's check: fits() false in the middle of a draw
    ("""- A linear Top of 1e-9 FS over rows of 0 dBFS: the picture all the colour map's last colour, none of it the first
""", """- WebGL's textures too small for the picture, found in the middle of a draw: the same draw paints the picture in 2D,
  read back before any frame (webgl_drawing_review.md, correctness case 3).
- A linear Top of 1e-9 FS over rows of 0 dBFS: the picture all the colour map's last colour, none of it the first
"""),
    ('''async def gpu_checks(cdp, base, out):
''', '''# WebGL's textures too small for the picture, found in the middle of a draw (webgl_drawing_review.md, correctness case
# 3): the area's fits() made false and the key cleared, so that sgPrepare asks it and goes over to 2D; the picture read
# back from the plot area's context after the draw, before any frame (the switch asks for another draw at the next
# frame), and its colours counted, inset by 3 CSS px from the frame. began: the renderer the draw begins with, WebGL's
# recorder as the plot area's context, or null.
FALLBACK = """(() => {
  const P = sgramPlot, began = P.glArea && P.ctx === P.glArea ? sgGl.mode : null;
  if (!began) return {began, gl: !!P.glArea, mode: sgGl.mode, colours: 0};
  P.glArea.fits = () => false;
  sg.key = "";
  drawSpectrogram();
  const R = P.inner(), g = P.ctx, m = g.getTransform();
  const x0 = Math.ceil(m.a * (R.l + 3) + m.e), y0 = Math.ceil(m.d * (R.t + 3) + m.f);
  const x1 = Math.floor(m.a * (R.l + R.w - 3) + m.e), y1 = Math.floor(m.d * (R.t + R.h - 3) + m.f);
  const d = g.getImageData(x0, y0, x1 - x0, y1 - y0).data, seen = new Set();
  for (let i = 0; i < d.length; i += 4) seen.add((d[i] << 16) | (d[i + 1] << 8) | d[i + 2]);
  return {began, gl: !!P.glArea, mode: sgGl.mode, colours: seen.size, box: [x0, y0, x1 - x0, y1 - y0]};
})()"""


async def gpu_checks(cdp, base, out):
'''),
    ("""    # a linear Top of 1e-9 FS over rows of 0 dBFS (webgl_drawing_review.md, correctness case 1)
""", """    # WebGL's textures too small for the picture, found in the middle of a draw (webgl_drawing_review.md, correctness
    # case 3): sgPrepare goes over to 2D, and the same draw paints the picture with the new context; the steady rows'
    # slope gives the picture many colours, the backdrop and the grid's lines a few. WebGL is chosen again from 2D
    # first, a switch that retires no WebGL area, so that the draw begins with WebGL.
    await set_gl(cdp, "2d")
    await set_gl(cdp, "auto")
    await fill_steady(cdp)
    fb = await cdp.js(FALLBACK)
    check(f"WebGL's textures too small, found in the middle of a draw begun with WebGL ({fb['began']}): that draw "
          f"paints the picture in 2D ({fb['colours']} colours in it)",
          fb["began"] == "gl-gpu" and not fb["gl"] and fb["mode"] == "2d" and fb["colours"] > 50, fb)
    await set_gl(cdp, "2d")
    await set_gl(cdp, "auto")

    # a linear Top of 1e-9 FS over rows of 0 dBFS (webgl_drawing_review.md, correctness case 1)
"""),
]

WATERFALL4 = [  # case 4: a skipped batch clears the ring's key
    ("""// New slices into the ring, the oldest first, when it holds this geometry's columns; otherwise the next draw fills it.
function glAdd(list, g) {
    const r = glState.r;
    if (!r || !src || !context) return;
    const {M, C} = glColumns(g, columns(g));
    if (glState.key !== `${M}|${C.key}|${keepOf(g)}|${sliceGen}`) return;
    for (const s of list) r.push(glLevels(s, C, M), s.brk);
}
""", """// New slices into the ring, the oldest first, when it holds this geometry's columns; otherwise the next draw fills it,
// the ring's key cleared so that it does so also where the settings come back to the ring's own before that draw,
// which would otherwise find the key unchanged and keep the ring without these slices (webgl_drawing_review.md,
// correctness case 4).
function glAdd(list, g) {
    const r = glState.r;
    if (!r || !src || !context) return;
    const {M, C} = glColumns(g, columns(g));
    if (glState.key !== `${M}|${C.key}|${keepOf(g)}|${sliceGen}`) {
        glState.key = "";
        return;
    }
    for (const s of list) r.push(glLevels(s, C, M), s.brk);
}
"""),
]

WFCHECK4 = [  # case 4's check: rows taken with the frequency axis switched and switched back before the draw
    ("""  its own, not taken for the new one's (webgl_drawing_review.md, correctness case 2).
""", """  its own, not taken for the new one's (webgl_drawing_review.md, correctness case 2).
- A batch of rows taken while the frequency axis is switched, the axis switched back before the next draw: that draw
  fills the ring again, its newest row the newest slice's levels and break flag (correctness case 4).
"""),
    ('''      return {t: e.textContent, box: [r.left, r.top, r.right, r.bottom]}; })}; })()"""
''', '''      return {t: e.textContent, box: [r.left, r.top, r.right, r.bottom]}; })}; })()"""
# A batch of rows taken while the frequency axis is switched, the axis switched back before the next draw
# (webgl_drawing_review.md, correctness case 4): the rows handed to the window's own handling of their message
# (takeRows) at once, so that they come between the two switches without a frame; the ring's alloc and push watched,
# the levels of its last push kept, and the newest slice's levels reduced again to compare with them.
SKIPPED = """(() => {
  const r = glState.r, fx = $("wf-faxis"), was = fx.value;
  window.__ring = null;
  if (!r || !slices.length) return {axis: was, error: "no ring"};
  const ring = window.__ring = {r, alloc: r.alloc, push: r.push, allocs: 0, last: null, brk: null};
  r.alloc = (m, c) => { ring.allocs++; return ring.alloc(m, c); };
  r.push = (lv, brk) => { ring.last = lv.slice(); ring.brk = brk; return ring.push(lv, brk); };
  const before = glState.key, newest = slices[0];
  fx.value = [...fx.options].map(o => o.value).find(v => v !== was);
  const post = window.postMessage;
  window.postMessage = m => takeRows(m);
  try { __rows(every()); } finally { window.postMessage = post; }
  const out = {axis: was, before, key: glState.key, added: slices[0] !== newest, pushed: ring.last !== null};
  fx.value = was;
  return out;
})()"""
REFILLED = """(() => {
  const ring = window.__ring, g = geometry(plot), {M, C} = glColumns(g, columns(g));
  if (!ring) return {allocs: 0, key: null, same: false, M, brk: null, want_brk: null, error: "no ring"};
  ring.r.alloc = ring.alloc;
  ring.r.push = ring.push;
  const want = Wf3d.levels(slices[0], C, new Float32Array(M)), last = ring.last;
  let same = !!last && last.length === M;
  for (let i = 0; same && i < M; i++) same = last[i] === want[i];
  return {allocs: ring.allocs, key: glState.key, same, M, brk: ring.brk, want_brk: slices[0].brk};
})()"""
'''),
    ("""          "not taken for the new one's", back["gl"] and back["mode"] == "gl-gpu", back)
    # the graphics processor's two WebGL pictures, for the run on the processor
""", """          "not taken for the new one's", back["gl"] and back["mode"] == "gl-gpu", back)
    # a batch of rows taken while the frequency axis is switched, the axis switched back before the next draw
    # (webgl_drawing_review.md, correctness case 4): glAdd skips the batch, its columns not the ring's, and clears the
    # ring's key, so that the next draw fills the ring again, its newest row the newest slice's. WebGL is chosen again
    # from 2D first, a switch that retires no WebGL area, so that the window draws with WebGL and holds a ring.
    await set_wf(cdp, "2d")
    await set_wf(cdp, "auto")
    s = await cdp.js(SKIPPED)
    check(f"rows taken with the frequency axis switched from {s['axis']} and back before the next draw: not pushed, "
          "the ring's key cleared", s.get("added") and not s.get("pushed") and s.get("key") == "", s)
    await settle(cdp)
    f = await cdp.js(REFILLED)
    check(f"  the next draw fills the ring again ({f['allocs']} made), its newest row the newest slice's {f['M']} "
          "levels and break flag", f["allocs"] >= 1 and f["same"] and f["brk"] == f["want_brk"] and
          f["key"] == s.get("before"), f)
    # the graphics processor's two WebGL pictures, for the run on the processor
"""),
]

# In the order the fixes are made and committed: case 1, case 2, case 3, case 4, each fix with its checks.
FILES = {"sgramgl1": ("frontend/web/sgramgl.js", SGRAMGL1),
         "sgcheck1": ("frontend/checks/sgram_gl_render_check.py", SGCHECK1),
         "sgramgl2": ("frontend/web/sgramgl.js", SGRAMGL2),
         "sgcheck2": ("frontend/checks/sgram_gl_render_check.py", SGCHECK2),
         "wfcheck2": ("frontend/checks/wf_gl_render_check.py", WFCHECK2),
         "app3": ("frontend/web/app.js", APP3),
         "sgcheck3": ("frontend/checks/sgram_gl_render_check.py", SGCHECK3),
         "waterfall4": ("frontend/web/waterfall.js", WATERFALL4),
         "wfcheck4": ("frontend/checks/wf_gl_render_check.py", WFCHECK4)}


def edit(path, pairs):
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    for a, b in pairs:
        if t.count(a) != 1:
            sys.exit(f"{path}: not once ({t.count(a)}): {a[:70]}")
        t = t.replace(a, b)
    open(path, "w", encoding="utf-8", newline="").write(t.replace("\n", nl))
    print("edited", path)


def main():
    if sys.argv[1] == "--file":
        edit(sys.argv[2], FILES[sys.argv[3]][1])
        return
    root = Path(sys.argv[1])
    for key in sys.argv[2:] or list(FILES):
        rel, pairs = FILES[key]
        edit(root / rel, pairs)


if __name__ == "__main__":
    main()
