"""The 3D waterfall window drawn by WebGL2 (frontend/web/wf3dgl.js; framework_plan.md, Sections 156.11 to 156.13)
against its 2D drawing, in a headless Edge: the window served without an engine or a gateway (zoom_render_check's
static server) and fed the made-up rows of waterfall_render_check.py, posted to it as the main page posts them.

With the graphics processor allowed:
- Automatic draws with WebGL (plot.glArea).
- The oblique view: the plot area as WebGL draws it against the 2D drawing, from screenshots. The two smooth the edges
  differently (four samples a pixel against the 2D canvas's own coverage), so the pictures are compared after a mean
  over 5 by 5 pixels, which keeps how much of each line is drawn and where, the labels' boxes left out (the canvas
  smooths its text in colour, the page in grey); a picture of the differences is saved. The times inside the plot area
  are page text, and the text canvas over the plot area stays hidden while the slices stream.
- The perspective view: View, the gimbal button and Reset view enabled, Angle disabled; the stack drawn; its labels as
  page text inside the plot; the scales on the edges nearer the camera (Section 156.14), so that from the start and from
  behind the frequencies' and the times' labels lie off the slices, and from the side the times'.
- The camera: a drag and the wheel with the gimbal off leave it; with the gimbal on a drag turns it by 0.4° a pixel
  across and 0.3° up and down, a notch of the wheel moves it 10 % further, a double click and Reset view bring back its
  start; the browser keeps it.
- A lost context: the 2D drawing again, the perspective drawn oblique and said so; WebGL chosen again draws again.
- Automatic chosen after WebGL: WebGL draws 300 ms later, the retired context's loss, whose event comes in a task of
  its own, not taken for the new one's (webgl_drawing_review.md, correctness case 2).
- A batch of rows taken while the frequency axis is switched, the axis switched back before the next draw: that draw
  fills the ring again, its newest row the newest slice's levels and break flag (correctness case 4).
With the drawing on the processor (--disable-gpu): Automatic draws in 2D; WebGL draws with the software renderer, the
same rows in both views as the graphics processor draws them (its pictures from the first run, compared as above). The
2D canvas drawn on the processor smooths its one-pixel lines lighter than the graphics processor's, so the software
renderer's picture against it is printed and not checked.

    python wf_gl_render_check.py [--out DIR]

Screenshots go to --out (default: notes/framework/research_records/waterfall_webgl/local/, ignored).
"""
import argparse
import asyncio
import base64
import io
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession, web
from PIL import Image, ImageChops, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import zoom_render_check as zr  # noqa: E402  (its static server, DevTools client, Edge's path and flags)
import waterfall_render_check as wr  # noqa: E402  (its made-up rows, SYNTH)

READY = "typeof plot === 'object' && typeof wfView === 'object' && typeof slices !== 'undefined'"
GEOMETRY = """(() => { const P = plot, r = P.canvas.getBoundingClientRect();
  return {x: r.left + scrollX, y: r.top + scrollY, w: r.width, h: r.height, l: P.m.l, t: P.m.t, pw: P.pw, ph: P.ph,
          dpr: P.dpr, gl: !!P.glArea, mode: wfView.mode(), view: $("wf-view").value, slices: slices.length}; })()"""
# the labels shown as page text: their texts and boxes in the page, and the plot's canvas's box
LABELS = """(() => { const c = plot.canvas.getBoundingClientRect();
  return {canvas: [c.left, c.top, c.right, c.bottom], sx: scrollX, sy: scrollY,
    labels: [...document.querySelectorAll('.wf-label')]
    .filter(e => !e.hidden).map(e => { const r = e.getBoundingClientRect();
      return {t: e.textContent, box: [r.left, r.top, r.right, r.bottom]}; })}; })()"""
# A batch of rows taken while the frequency axis is switched, the axis switched back before the next draw
# (webgl_drawing_review.md, correctness case 4): the rows handed to the window's own handling of their message
# (takeRows) at once, so that they come between the two switches without a frame; the ring's alloc and push watched,
# the levels of its last push kept, and the newest slice's levels reduced again to compare with them.
SKIPPED = """(() => {
  const r = wfView.gl.r, fx = $("wf-faxis"), was = fx.value;
  window.__ring = null;
  if (!r || !slices.length) return {axis: was, error: "no ring"};
  const ring = window.__ring = {r, alloc: r.alloc, push: r.push, allocs: 0, last: null, brk: null};
  r.alloc = (m, c) => { ring.allocs++; return ring.alloc(m, c); };
  r.push = (lv, brk) => { ring.last = lv.slice(); ring.brk = brk; return ring.push(lv, brk); };
  const before = wfView.gl.key, newest = slices[0];
  fx.value = [...fx.options].map(o => o.value).find(v => v !== was);
  const post = window.postMessage;
  window.postMessage = m => takeRows(m);
  try { __rows(every()); } finally { window.postMessage = post; }
  const out = {axis: was, before, key: wfView.gl.key, added: slices[0] !== newest, pushed: ring.last !== null};
  fx.value = was;
  return out;
})()"""
REFILLED = """(() => {
  const ring = window.__ring, g = geometry(plot);
  const {M, C} = wfView.ringColumns(frameOf(g, columns(g), scale(), look()));
  if (!ring) return {allocs: 0, key: null, same: false, M, brk: null, want_brk: null, error: "no ring"};
  ring.r.alloc = ring.alloc;
  ring.r.push = ring.push;
  const want = Wf3d.levels(slices[0], C, new Float32Array(M)), last = ring.last;
  let same = !!last && last.length === M;
  for (let i = 0; same && i < M; i++) same = last[i] === want[i];
  return {allocs: ring.allocs, key: wfView.gl.key, same, M, brk: ring.brk, want_brk: slices[0].brk};
})()"""


def check(name, ok, detail=""):
    zr.check(name, ok, str(detail))


async def shot(cdp, x, y, w, h):
    r = await cdp.call("Page.captureScreenshot", format="png",
                       clip={"x": x, "y": y, "width": w, "height": h, "scale": 1})
    return Image.open(io.BytesIO(base64.b64decode(r["data"]))).convert("RGB")


def differ(a, b, tol=8):
    """The share of pixels whose largest channel difference exceeds tol, and the largest difference."""
    pa, pb = a.load(), b.load()
    n = bad = worst = 0
    for y in range(min(a.height, b.height)):
        for x in range(min(a.width, b.width)):
            d = max(abs(pa[x, y][c] - pb[x, y][c]) for c in range(3))
            n += 1
            bad += d > tol
            worst = max(worst, d)
    return bad / max(1, n), worst


# The oblique pictures compared after a mean over 5 by 5 pixels: a pixel differing by more than 16 of 255 there is
# counted. Where a line crosses a pixel's edge the two drawings share its coverage between neighbouring pixels
# differently, which the mean takes away; a line drawn paler, missing or out of place stays. Measured when the check was
# written (framework_plan.md, Section 156.13), the labels left out: 814 pixels with the fills pushed back by one depth
# unit, which left one slice's line pale along some 50 pixels, and 43 with 64 units; pixel by pixel the two differ from
# the 2D drawing alike (4.94 and 4.92 % by more than 8 of 255). BLURRED_LIMIT lies between them.
BLURRED_RADIUS, BLURRED_TOL, BLURRED_LIMIT = 2, 16, 200


def label_mask(lab, x0, y0, w, h, pad=3):
    """The labels' boxes, padded by pad pixels, in a picture whose top left lies at (x0, y0) of the page."""
    m = Image.new("1", (w, h), 0)
    d = ImageDraw.Draw(m)
    for x in lab["labels"]:
        l, t, r, b = x["box"]
        d.rectangle([l + lab["sx"] - x0 - pad, t + lab["sy"] - y0 - pad, r + lab["sx"] - x0 + pad,
                     b + lab["sy"] - y0 + pad], fill=1)
    return m


def blurred_differ(a, b, mask):
    """The pixels outside mask that differ by more than BLURRED_TOL after a mean over (2 BLURRED_RADIUS + 1) squared
    pixels: their count and the largest difference."""
    a, b = a.filter(ImageFilter.BoxBlur(BLURRED_RADIUS)), b.filter(ImageFilter.BoxBlur(BLURRED_RADIUS))
    pa, pb, pm = a.load(), b.load(), mask.load()
    bad = worst = 0
    for y in range(min(a.height, b.height)):
        for x in range(min(a.width, b.width)):
            if pm[x, y]:
                continue
            d = max(abs(pa[x, y][c] - pb[x, y][c]) for c in range(3))
            bad += d > BLURRED_TOL
            worst = max(worst, d)
    return bad, worst


# The perspective view's labels over the slices: the plot area shot with the labels hidden, and for each label of the
# frequencies, of the times and of the levels the share of its box whose pixels take the slices' colours, a pixel whose
# blue and red differ by more than 12 of 255 (the channel's fills and lines, and the marker's; the floor's lines, the
# frame, the text and the background are grey or white); the units are not counted. OVER_STACK_LIMIT: the share a
# label's box may hold, for a tick's end or a slice's edge it touches.
OVER_STACK_LIMIT = 0.05
SCALES = """(() => { const g = geometry(plot), C = columns(g), ax = C.ax;
  const T = wfView.perspectiveTicks(ax, scale(), frameOf(g, C, scale(), look()));
  return {level: T.level.map(o => o.text), units: [T.levelUnit, ax.unit],
          time: T.time.flatMap(o => [o.text, `${o.text} ${T.timeUnit}`])}; })()"""


async def labels_over_stack(cdp, g, inset=2):
    """For the frequencies', the times' and the levels' labels: (the largest share of a box over the slices' colours,
    its text, the labels counted)."""
    lab, sets = await cdp.js(LABELS), await cdp.js(SCALES)
    await cdp.js("document.querySelectorAll('.wf-label').forEach(e => e.style.visibility = 'hidden'), true")
    await settle(cdp)
    img = await plot_area(cdp, g, inset)
    await cdp.js("document.querySelectorAll('.wf-label').forEach(e => e.style.visibility = ''), true")
    p, x0, y0 = img.load(), g["x"] + g["l"] + inset, g["y"] + g["t"] + inset
    out = {"frequencies": [0.0, "none", 0], "times": [0.0, "none", 0], "levels": [0.0, "none", 0]}
    for x in lab["labels"]:
        if x["t"] in sets["units"]:
            continue
        k = "times" if x["t"] in sets["time"] else "levels" if x["t"] in sets["level"] else "frequencies"
        l, t, r, b = (round(v) for v in x["box"])
        l, t, r, b = l + lab["sx"] - x0, t + lab["sy"] - y0, r + lab["sx"] - x0, b + lab["sy"] - y0
        box = [(i, j) for j in range(max(0, t), min(img.height, b)) for i in range(max(0, l), min(img.width, r))]
        if not box:
            continue
        share = sum(1 for i, j in box if abs(p[i, j][2] - p[i, j][0]) > 12) / len(box)
        out[k][2] += 1
        if share > out[k][0]:
            out[k][:2] = [share, x["t"]]
    return out


def painted(img, bg, tol=12):
    """The share of pixels that differ from the background bg by more than tol in some channel (the fills, at 15 % of
    the channel's colour over the background, differ from it by about 23 of 255)."""
    p = img.load()
    n = sum(1 for y in range(img.height) for x in range(img.width)
            if max(abs(p[x, y][c] - bg[c]) for c in range(3)) > tol)
    return n / max(1, img.width * img.height)


async def settle(cdp, n=4):
    await asyncio.sleep(0.05)
    await cdp.frames(n)


async def fresh(cdp):
    """A frame drawn now, the rows counted as just come (no stale line over the plot)."""
    await cdp.js("lastRowsAt = performance.now(); requestDraw.now('wf'); true")
    await settle(cdp)


async def set_wf(cdp, choice):
    await cdp.js(f"ScmDisplay.set({{wf: '{choice}'}}), true")
    await settle(cdp)
    await fresh(cdp)


async def set_view(cdp, view):
    await cdp.js(f"(() => {{ const v = $('wf-view'); v.value = '{view}'; v.dispatchEvent(new Event('change'));"
                 " return true; })()")
    await settle(cdp)
    await fresh(cdp)


async def plot_area(cdp, g, inset=2):
    """The plot area's screenshot, inset by a few pixels from the frame."""
    return await shot(cdp, g["x"] + g["l"] + inset, g["y"] + g["t"] + inset, g["pw"] - 2 * inset, g["ph"] - 2 * inset)


async def plot_bg(cdp):
    return await cdp.js("Wf3d.cssRgb(cssVar('--plot'))")


async def click_at(cdp, x, y, count=1):
    """A click, or a double click (count 2), as a person's: each press and release with its click count."""
    await cdp.call("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y)
    for k in range(1, count + 1):
        await cdp.call("Input.dispatchMouseEvent", type="mousePressed", x=x, y=y, button="left", buttons=1,
                       clickCount=k)
        await cdp.call("Input.dispatchMouseEvent", type="mouseReleased", x=x, y=y, button="left", clickCount=k)


def random_port():
    """A port the system gives free on 127.0.0.1, so that no other check's or program's fixed port is taken."""
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


async def centre_of(cdp, selector):
    r = await cdp.js(f"(() => {{ const e = document.querySelector('{selector}'); e.scrollIntoView({{block: 'center'}});"
                     " const r = e.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    return r


def labels_outside(info):
    """The labels shown whose boxes reach out of the plot's canvas."""
    l, t, r, b = info["canvas"]
    return [x for x in info["labels"] if not (x["box"][0] >= l - 1 and x["box"][2] <= r + 1 and
                                             x["box"][1] >= t - 1 and x["box"][3] <= b + 1)]


def compare(a, b, mask, what, checked=True):
    """Two pictures of one view: pixel by pixel (printed), and over 5 by 5 pixels with the labels left out (checked,
    or printed where checked is False)."""
    share, worst = differ(a, b)
    big, _ = differ(a, b, 40)
    n, worst_b = blurred_differ(a, b, mask)
    print(f"  {what}, pixel by pixel: {100 * share:.3f} % differ by more than 8 of 255, {100 * big:.3f} % by more "
          f"than 40, largest {worst}")
    text = (f"{what}, over 5 by 5 pixels, the labels left out: {n} pixels differ by more than {BLURRED_TOL} of 255 "
            f"(largest {worst_b}; at most {BLURRED_LIMIT})")
    if checked:
        check(text, n <= BLURRED_LIMIT, n)
    else:
        print(f"  {text}: not checked")


async def gpu_checks(cdp, base, out):
    await cdp.call("Emulation.setDeviceMetricsOverride", width=1400, height=900, deviceScaleFactor=1, mobile=False)
    await zr.open_page(cdp, base, "/static/waterfall.html", READY)
    why = zr.no_webgl2(await zr.webgl2(cdp), "auto")
    if why:  # a browser without WebGL2 on a graphics processor, as headless Chrome on a computer without one
        zr.skip("the waterfall's checks with the graphics processor", why)
        return "skipped"
    await cdp.js(wr.SYNTH)
    await set_wf(cdp, "auto")
    await cdp.js("__rows(40, true)")
    await settle(cdp)
    await cdp.js("__rows(3)")
    await settle(cdp)
    await fresh(cdp)
    g = await cdp.js(GEOMETRY)
    check(f"Automatic with the graphics processor: the slices drawn by WebGL ({g['mode']})", g["gl"] and
          g["mode"] == "gl-gpu", g)
    check(f"  the stack filled: {g['slices']} slices", g["slices"] >= 40, g["slices"])

    # the oblique view, WebGL against 2D
    gl_img_by_gl = g["gl"]
    gl_img = await plot_area(cdp, g)
    gl_img.save(out / "wf_gl_oblique.png")
    await cdp.shot(out / "wf_gl_oblique_window.png", "#wf-panel")
    lab = await cdp.js(LABELS)
    text_hidden = await cdp.js("plot.glArea.textCanvas.hidden")
    outside = labels_outside(lab)
    times = [x["t"] for x in lab["labels"]]
    check(f"  the times inside the plot area as page text ({', '.join(times)}), inside the plot",
          len(times) >= 1 and not outside, outside[:3])
    check("  the text canvas over the plot area hidden while the slices stream: nothing blended over the picture",
          text_hidden, text_hidden)
    await set_wf(cdp, "2d")
    g2 = await cdp.js(GEOMETRY)
    check("2D canvas chosen: the slices drawn in 2D", not g2["gl"], g2["gl"])
    d2_img = await plot_area(cdp, g2)
    d2_img.save(out / "wf_2d_oblique.png")
    diff = ImageChops.difference(gl_img, d2_img).point(lambda v: min(255, 4 * v))
    diff.save(out / "wf_oblique_difference_x4.png")
    lab2 = await cdp.js(LABELS)
    check(f"  no page text in 2D ({len(lab2['labels'])} labels shown)", not lab2["labels"], lab2["labels"][:3])
    mask_o = label_mask(lab, g["x"] + g["l"] + 2, g["y"] + g["t"] + 2, *gl_img.size)
    compare(gl_img, d2_img, mask_o, "the oblique view by WebGL as by the 2D canvas")

    # the perspective view
    await set_wf(cdp, "auto")
    await set_view(cdp, "perspective")
    g = await cdp.js(GEOMETRY)
    ctl = await cdp.js("({angle: $('wf-angle').disabled, gimbal: $('wf-gimbal').disabled,"
                       " reset: $('wf-reset-view').disabled, pressed: $('wf-gimbal').getAttribute('aria-pressed'),"
                       " note: $('wf-message').textContent})")
    check("Perspective by WebGL: Angle disabled, the gimbal (off) and Reset view enabled, no note of the view",
          ctl["angle"] and not ctl["gimbal"] and not ctl["reset"] and ctl["pressed"] == "false" and
          "Perspective" not in ctl["note"], ctl)
    p_img = await plot_area(cdp, g)
    p_img.save(out / "wf_gl_perspective.png")
    await cdp.shot(out / "wf_gl_perspective_window.png", "#wf-panel")
    bg = await plot_bg(cdp)
    share_p = painted(p_img, bg)
    check(f"  the stack drawn: {100 * share_p:.1f} % of the plot area painted (at least 10 %)", share_p > 0.10, share_p)
    lab = await cdp.js(LABELS)
    mask_p = label_mask(lab, g["x"] + g["l"] + 2, g["y"] + g["t"] + 2, *p_img.size)
    outside = labels_outside(lab)
    check(f"  its labels as page text inside the plot: {len(lab['labels'])} "
          f"({', '.join(x['t'] for x in lab['labels'][:12])} ...)", len(lab["labels"]) >= 8 and not outside,
          outside[:3])

    # the scales on the edges nearer the camera (Section 156.14), the level scale at the back end of the times' edge
    # (Section 156.15): from the start, the frequencies', the times' and the levels' labels off the slices; from behind
    # on the right, where the level scale stands at the corner nearest the camera, in front of the stack, the
    # frequencies' and the times'; from the left side, where the frequency edges are seen end on and the slices stand
    # along them, the times' (broadside) and the levels'
    for az, scales in ((30, ("frequencies", "times", "levels")), (-160, ("frequencies", "times")),
                       (95, ("times", "levels"))):
        await cdp.js(f"wfView.camera = {{az: {az}, el: 25, zoom: 1}}, true")
        await fresh(cdp)
        await cdp.shot(out / f"wf_gl_perspective_{az}.png", "#wf-panel")
        over = await labels_over_stack(cdp, g)
        for k in sorted(set(over) - set(scales)):
            worst, which, n = over[k]
            print(f"  from {az}°, the {k}' labels: {n}, at most {100 * worst:.1f} % of a box over the slices "
                  f"({which}); not checked")
        for k in scales:
            worst, which, n = over[k]
            check(f"  from {az}°, the {k}' labels off the slices: {n} labels, at most {100 * worst:.1f} % of a box "
                  f"over the slices' colours ({which}; at most {100 * OVER_STACK_LIMIT:.0f} %)",
                  n > 0 and worst <= OVER_STACK_LIMIT, worst)
    await cdp.js("wfView.resetCamera(), true")
    await fresh(cdp)

    # the camera and the gimbal
    cam0 = await cdp.js("({...wfView.camera})")
    cx, cy = await centre_of(cdp, "#wf")
    await cdp.drag(cx, cy, cx + 100, cy + 50)
    await cdp.call("Input.dispatchMouseEvent", type="mouseWheel", x=cx, y=cy, deltaX=0, deltaY=100)
    await settle(cdp)
    cam1 = await cdp.js("({...wfView.camera})")
    check(f"the gimbal off: a drag and the wheel leave the camera ({cam1})", cam1 == cam0, cam1)
    gx, gy = await centre_of(cdp, "#wf-gimbal")
    await click_at(cdp, gx, gy)
    await settle(cdp)
    pressed = await cdp.js("$('wf-gimbal').getAttribute('aria-pressed')")
    check("the gimbal pressed: on (aria-pressed true)", pressed == "true", pressed)
    cx, cy = await centre_of(cdp, "#wf")
    await cdp.drag(cx, cy, cx + 100, cy + 50)
    await settle(cdp)
    cam2 = await cdp.js("({...wfView.camera})")
    zr.check_close("  a drag 100 px across turns the camera by 40° (az, degrees)", cam2["az"], cam0["az"] + 40, 0.01)
    zr.check_close("  and 50 px down raises it by 15° (el, degrees)", cam2["el"], cam0["el"] + 15, 0.01)
    await fresh(cdp)
    t_img = await plot_area(cdp, g)
    t_img.save(out / "wf_gl_perspective_turned.png")
    check("  the picture turned with it (the plot area changed)", differ(t_img, p_img)[0] > 0.01, "")
    await cdp.call("Input.dispatchMouseEvent", type="mouseWheel", x=cx, y=cy, deltaX=0, deltaY=100)
    await settle(cdp)
    zr.check_close("  a notch of the wheel moves it 10 % further (zoom)", (await cdp.js("wfView.camera.zoom")), 1.1, 1e-9)
    kept = await cdp.js("JSON.parse(localStorage.getItem('scm-wf-camera'))")
    check(f"  the browser keeps the camera ({kept})", kept == await cdp.js("({...wfView.camera})"), kept)
    await click_at(cdp, cx, cy, 2)
    await settle(cdp)
    cam3 = await cdp.js("({...wfView.camera})")
    check(f"  a double click brings back the start ({cam3})", cam3 == {"az": 30, "el": 25, "zoom": 1}, cam3)
    await cdp.drag(cx, cy, cx - 60, cy)
    rx, ry = await centre_of(cdp, "#wf-reset-view")
    await click_at(cdp, rx, ry)
    await settle(cdp)
    cam4 = await cdp.js("({...wfView.camera})")
    check(f"  Reset view brings back the start ({cam4})", cam4 == {"az": 30, "el": 25, "zoom": 1}, cam4)
    gx, gy = await centre_of(cdp, "#wf-gimbal")
    await click_at(cdp, gx, gy)  # the gimbal off again
    await settle(cdp)

    # a lost context
    await cdp.js("(() => { plot.glArea.webgl.getExtension('WEBGL_lose_context').loseContext(); return true; })()")
    await asyncio.sleep(0.3)
    await settle(cdp)
    await fresh(cdp)
    after = await cdp.js("({gl: !!plot.glArea, mode: wfView.mode(), angle: $('wf-angle').disabled,"
                         " note: $('wf-message').textContent})")
    g = await cdp.js(GEOMETRY)
    lost_img = await plot_area(cdp, g)
    lost_img.save(out / "wf_lost_context_2d.png")
    share_l = painted(lost_img, await plot_bg(cdp))
    check(f"a lost context: the slices drawn in 2D ({100 * share_l:.1f} % painted), the perspective drawn oblique and "
          "said so, Angle enabled", not after["gl"] and after["mode"] == "2d" and share_l > 0.10 and
          not after["angle"] and "Perspective needs the WebGL drawing" in after["note"], after)
    await set_wf(cdp, "webgl")
    again = await cdp.js(GEOMETRY)
    check("  WebGL chosen again: drawn by WebGL again", again["gl"], again)
    await set_view(cdp, "oblique")
    await set_wf(cdp, "auto")
    # Automatic chosen after WebGL (webgl_drawing_review.md, correctness case 2): the switch disposes the area in use,
    # whose context dispose() loses; the browser brings that loss's event later, in a task of its own, which the retired
    # area does not pass on, so that WebGL still draws
    await asyncio.sleep(0.3)
    await settle(cdp)
    back = await cdp.js(GEOMETRY)
    check(f"  Automatic chosen after WebGL: drawn by WebGL 300 ms later ({back['mode']}), the retired context's loss "
          "not taken for the new one's", back["gl"] and back["mode"] == "gl-gpu", back)
    # a batch of rows taken while the frequency axis is switched, the axis switched back before the next draw
    # (webgl_drawing_review.md, correctness case 4): the drawing's add (wf3dview.js) skips the batch, its columns not the ring's, and clears the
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
    return {"oblique": (gl_img, mask_o), "perspective": (p_img, mask_p)} if gl_img_by_gl else None


async def cpu_checks(cdp, base, out, ref):
    await cdp.call("Emulation.setDeviceMetricsOverride", width=1400, height=900, deviceScaleFactor=1, mobile=False)
    await zr.open_page(cdp, base, "/static/waterfall.html", READY)
    await cdp.js(wr.SYNTH)
    await set_wf(cdp, "auto")
    await cdp.js("__rows(40, true)")  # the rows of the first run
    await settle(cdp)
    await cdp.js("__rows(3)")
    await settle(cdp)
    await fresh(cdp)
    g = await cdp.js(GEOMETRY)
    check("drawing on the processor: Automatic draws in 2D (no WebGL on a graphics processor)", not g["gl"], g)
    why = zr.no_webgl2(await zr.webgl2(cdp), "force")
    if why:  # no software renderer either: WebGL chosen draws in 2D, which the check above already saw
        zr.skip("the waterfall drawn by WebGL's software renderer", why)
        return
    d2_img = await plot_area(cdp, g)
    await set_wf(cdp, "webgl")
    g = await cdp.js(GEOMETRY)
    check("  WebGL chosen: drawn by WebGL with the software renderer", g["gl"] and g["mode"] == "gl-any", g)
    if not g["gl"]:
        return
    a = await plot_area(cdp, g)
    a.save(out / "wf_swiftshader_oblique.png")
    mask = label_mask(await cdp.js(LABELS), g["x"] + g["l"] + 2, g["y"] + g["t"] + 2, *a.size)
    await set_view(cdp, "perspective")
    p = await plot_area(cdp, await cdp.js(GEOMETRY))
    p.save(out / "wf_swiftshader_perspective.png")
    share_p = painted(p, await plot_bg(cdp))
    check(f"  the perspective view drawn by the software renderer: {100 * share_p:.1f} % of the plot area painted",
          share_p > 0.10, share_p)
    if ref == "skipped":
        zr.skip("the software renderer's pictures against the graphics processor's",
                "the run with the graphics processor was skipped, above, so there are none to compare with")
    elif ref:
        compare(a, ref["oblique"][0], ref["oblique"][1],
                "the oblique view by the software renderer as by the graphics processor")
        compare(p, ref["perspective"][0], ref["perspective"][1],
                "the perspective view by the software renderer as by the graphics processor")
    else:
        check("  the graphics processor's pictures from the first run, to compare with", False, "none")
    compare(a, d2_img, mask, "the oblique view by the software renderer against the 2D canvas drawn on the processor",
            checked=False)
    await set_view(cdp, "oblique")


async def one_run(gpu, out, ref=None):
    port, cdp_port = random_port(), random_port()
    runner = web.AppRunner(zr.pages_app())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    base = f"http://127.0.0.1:{port}"
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    flags = [] if gpu else ["--disable-gpu"]
    edge = subprocess.Popen([str(zr.programs.browser()), *zr.programs.BROWSER_FLAGS, "--headless=new", *flags,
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
            print("with the graphics processor allowed" if gpu else "drawing on the processor (--disable-gpu)")
            result = await (gpu_checks(cdp, base, out) if gpu else cpu_checks(cdp, base, out, ref))
            check("no exception in the page", not cdp.exceptions, cdp.exceptions[:3])
            errors = [e for e in cdp.other_errors if "WebGL2" in e]  # sgramgl.js's and waterfall.js's
            check("no error from the WebGL drawing in the console", not errors, errors[:3])
            task.cancel()
            await ws.close()
            return result
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        time.sleep(0.5)
        shutil.rmtree(profile, ignore_errors=True)
        await runner.cleanup()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE.parents[1] / "notes" / "framework" / "research_records" /
                                         "waterfall_webgl" / "local"))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    ref = asyncio.run(one_run(True, out))
    asyncio.run(one_run(False, out, ref))
    print(zr.summary())
    return 1 if zr.FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
