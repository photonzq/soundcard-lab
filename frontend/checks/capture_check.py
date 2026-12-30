"""Checks the picture of a plot panel (frontend/web/capture.js; notes/framework/framework_plan.md, Section 170;
interfaces.md, Section 9.15) in a headless Edge, the pages served without an engine or a gateway
(zoom_render_check.pages_app) with a stand-in for the data folder's upload, drawing on the processor (--disable-gpu,
where WebGL draws with the software renderer when chosen):

- the picture's plot against a screenshot of the plot on the page, pixel for pixel within a small tolerance: the main
  page's scope (one 2D canvas), its spectrogram in 2D with the cursor drawn on the canvas, its spectrogram drawn by
  WebGL (split: the WebGL plot area repainted for the copy, the cursor's HTML lines drawn by the capture), and split
  by low-power drawing at a density of 2 (the plot area enlarged from its own);
- the bar: the page's name, the panel's title and the time on its first line; for the main page's scope, spectrum and
  spectrogram their settings and what they show (framework_plan.md, Section 170.7); the cursor's readout on a line of
  its own after a right-click in the plot area and none after one in a margin, also on the FRA page, whose cursor
  follows the pointer over the margins;
- the menu: a right-click opens it with the file's name, Save picture downloads that PNG, Save to the data folder
  sends it to the upload (pictures/), Copy picture clicked as a user clicks puts a PNG on the clipboard (the write
  started in the click, framework_plan.md, Section 171.3), Escape closes it, and Shift with the right-click leaves
  the browser's own menu; while an item works (framework_plan.md, Section 170.12), with the browser's PNG encoder
  slowed in the page, the line says so with every item disabled and the menu busy, the progress bar shows in its
  kept row only after 300 ms and goes with the outcome, the menu's height never changes and it never scrolls, and a
  right-click meanwhile keeps the earlier save's outcome off the new picture's line;
- the text in the picture's PNG (framework_plan.md, Section 170.9): right after IHDR the iTXt chunks Title,
  Creation Time, Description and, with a state on the page, Source, and a tIME, every CRC as zlib computes it,
  the texts as the bar gives them, read by this script and by Pillow; in the downloaded file too; and whether
  the clipboard's PNG keeps them, reported only;
- the lock-in page, whose plots are its own Plot class: the picture of its strip chart with its title.

    python frontend/checks/capture_check.py [--out FOLDER]

The pictures and the screenshots are written to --out (by default the system's temporary folder).
"""
import argparse
import asyncio
import base64
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zlib
from datetime import datetime, timezone
from pathlib import Path

from aiohttp import ClientSession, web
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import zoom_render_check as zr  # noqa: E402  (its static server, DevTools client, Edge's path and flags)
import sgram_gl_render_check as sg  # noqa: E402  (its stand-in spectrogram rows, screenshots and comparison)

READY = sg.READY + " && typeof ScmCapture === 'object'"
DATE = re.compile(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d")
NAME = re.compile(r"^[a-z0-9-]+-\d{8}-\d{6}\.png$")
RFC3339 = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d$")  # RFC 3339, Section 5.6, time-numoffset
TOL = 24          # the largest channel difference of a pixel that counts as the same (antialiased edges)
SHARE = 0.005     # the share of pixels allowed to differ by more


def check(name, ok, detail=""):
    zr.check(name, ok, str(detail))


def pages_app(upload_dir):
    """zoom_render_check's pages, and a stand-in for POST /api/data/upload that keeps the body as the gateway does
    and answers as it does (framework_plan.md, Section 86.18)."""
    app = zr.pages_app()

    async def upload(request):
        d, name = request.query.get("dir", "files"), request.query.get("name", "")
        body = await request.read()
        (upload_dir / d).mkdir(parents=True, exist_ok=True)
        (upload_dir / d / name).write_bytes(body)
        return web.json_response({"ok": True, "message": f"Uploaded {d}/{name} ({len(body) / 1e6:.1f} MB).",
                                  "file": f"{d}/{name}", "bytes": len(body)})
    app.router.add_post("/api/data/upload", upload)
    return app


def decode(url):
    return Image.open(io.BytesIO(base64.b64decode(url.split(",", 1)[1]))).convert("RGB")


def png_chunks(data):
    """The PNG's chunks: (type, data, CRC as stored, CRC as zlib.crc32 computes it over type and data)."""
    out, at = [], 8
    while at + 12 <= len(data):
        n = int.from_bytes(data[at:at + 4], "big")
        out.append((data[at + 4:at + 8].decode("latin-1"), data[at + 8:at + 8 + n],
                    int.from_bytes(data[at + 8 + n:at + 12 + n], "big"), zlib.crc32(data[at + 4:at + 8 + n])))
        at += 12 + n
    return out


def png_text(data):
    """The PNG's iTXt texts by keyword (W3C PNG third edition, Section 11.3.3.4: keyword, zero, compression flag and
    method, language tag and zero, translated keyword and zero, text) and its tIME as (year, month, day, hour, minute,
    second) (Section 11.3.5.1)."""
    texts, stamp = {}, None
    for kind, body, _, _ in png_chunks(data):
        if kind == "iTXt":
            k = body.index(b"\0")
            flag, rest = body[k + 1], body[k + 3:]
            rest = rest[rest.index(b"\0") + 1:]  # past the language tag
            rest = rest[rest.index(b"\0") + 1:]  # past the translated keyword
            texts[body[:k].decode("latin-1")] = (zlib.decompress(rest) if flag else rest).decode("utf-8")
        elif kind == "tIME":
            stamp = (int.from_bytes(body[:2], "big"), *body[2:7])
    return texts, stamp


def check_png_text(who, data, lines, source=None):
    """The text capture.js writes into the picture's PNG (framework_plan.md, Section 170.9): right after IHDR the iTXt
    chunks and a tIME, every CRC as zlib computes it; Title the bar's first line without the time, Creation Time that
    time in RFC 3339 with the local offset, Description the bar's other lines, Source the input device and its rate
    (where the page has a state), as this script reads them and as Pillow reads them; tIME the same moment in UTC."""
    chunks = png_chunks(data)
    kinds = [c[0] for c in chunks]
    n = sum(1 for k in kinds if k == "iTXt")
    check(f"{who}: IHDR, {n} iTXt chunks and a tIME, then the browser's chunks; every CRC as zlib.crc32 gives it",
          kinds[:n + 2] == ["IHDR", *["iTXt"] * n, "tIME"] and "IDAT" in kinds[n + 2:] and kinds[-1] == "IEND" and
          all(c[2] == c[3] for c in chunks), kinds)
    texts, stamp = png_text(data)
    parts = lines[0].split("  ·  ")
    expected = {"Title": " · ".join(parts[:-1]), "Creation Time": texts.get("Creation Time", ""),
                "Description": "\n".join(lines[1:])}
    if source:
        expected["Source"] = source
    check("  the texts: Title the bar's first line without the time, Description its other lines" +
          (", Source the input device and its rate" if source else ", no Source without a state"),
          texts == expected, {"value": texts, "reference": expected})
    pillow = Image.open(io.BytesIO(data))
    pillow.load()
    check("  Pillow reads the same texts", {k: str(v) for k, v in pillow.text.items()} == texts, pillow.text)
    created = texts.get("Creation Time", "")
    ok = bool(RFC3339.match(created))
    local = created[:19].replace("T", " ")
    utc = datetime.fromisoformat(created).astimezone(timezone.utc) if ok else None
    check(f"  Creation Time {created}: RFC 3339 with the offset, the bar's time ({parts[-1]})",
          ok and local == parts[-1], created)
    check(f"  tIME {stamp}: the same moment in UTC",
          utc is not None and stamp == (utc.year, utc.month, utc.day, utc.hour, utc.minute, utc.second), utc)
    return texts


TAKE = """(async () => {{ const c = {canvas}, p = await ScmCapture.take(c, {x}, {y});
  return {{url: p.url, lines: p.lines, bar: p.barHeight, s: p.scale, name: p.name, w: p.width, h: p.height}}; }})()"""
RECT = """(() => {{ const c = {canvas}; c.scrollIntoView({{block: 'center'}}); const r = c.getBoundingClientRect();
  const P = ScmCapture.plots().find(q => q.canvas === c);
  return {{x: r.left + scrollX, y: r.top + scrollY, vx: r.left, vy: r.top, w: r.width, h: r.height,
          l: P.m.l, t: P.m.t, pw: P.pw, ph: P.ph, tiles: !!P.tiles, gl: !!P.glArea}}; }})()"""


async def picture(cdp, canvas, x, y):
    return await cdp.js(TAKE.format(canvas=canvas, x=x, y=y))


# The boxes of the visible cursor readouts over the canvas, in its CSS pixels: HTML that the screen shows over the
# plot (the main page lays the spectrogram's readout over its top margin) and the picture puts in its bar instead.
READOUTS = """(() => {{ const c = {canvas}, b = c.getBoundingClientRect();
  return [...document.querySelectorAll('.cursor-readout')].filter(e => !e.hidden && e.textContent.trim())
    .map(e => e.getBoundingClientRect()).filter(r => r.right > b.left && r.left < b.right && r.bottom > b.top &&
                                                   r.top < b.bottom)
    .map(r => [r.left - b.left, r.top - b.top, r.right - b.left, r.bottom - b.top]); }})()"""


def masked(img, boxes, s):
    """The image with the boxes (CSS pixels) painted black, in both pictures alike."""
    img = img.copy()
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    for x0, y0, x1, y1 in boxes:
        d.rectangle([x0 * s - 1, y0 * s - 1, x1 * s + 1, y1 * s + 1], fill=(0, 0, 0))
    return img


async def compare(cdp, canvas, pic, who, out, cursor=None):
    """The picture's plot (below its bar) against a screenshot of the canvas's place on the page. With a cursor at
    (x, y), its lines (drawn by the capture where the page's are HTML, with their own dashes) and the readouts over the
    canvas are left out of the comparison."""
    g = await cdp.js(RECT.format(canvas=canvas))
    shot = await sg.shot(cdp, g["x"], g["y"], g["w"], g["h"])
    img = decode(pic["url"])
    s = pic["s"]
    top = round(pic["bar"] * s)
    plot = img.crop((0, top, img.width, img.height))
    stem = who.replace(" ", "_").replace(",", "")
    img.save(out / f"capture_{stem}.png")
    shot.save(out / f"screen_{stem}.png")
    if plot.size != shot.size:
        check(f"{who}: the picture's plot the size of the screenshot", False, f"{plot.size} against {shot.size}")
        return
    boxes = []
    if cursor:
        x, y = cursor
        boxes = [[x - 1, g["t"], x + 1, g["t"] + g["ph"]], [g["l"], y - 1, g["l"] + g["pw"], y + 1]]
        boxes += await cdp.js(READOUTS.format(canvas=canvas))
        plot, shot = masked(plot, boxes, s), masked(shot, boxes, s)
    share, worst = sg.differ(plot, shot, TOL)
    left_out = " (the cursor's lines and readouts left out)" if cursor else ""
    check(f"{who}: the picture's plot as the screen shows it{left_out} ({100 * share:.2f} % of {plot.width} x "
          f"{plot.height} pixels differ by more than {TOL}, at most {SHARE * 100:.1f} %)", share <= SHARE,
          f"largest {worst}")


def cursor_drawn(a, b, x, y, g):
    """The share of the cursor's column and row in the plot area where picture a (with the cursor) differs from
    picture b (without it): the lines drawn into a."""
    pa, pb = decode(a["url"]), decode(b["url"])
    s, top = a["s"], round(a["bar"] * a["s"])
    xs, ys = round(x * s), round(y * s) + top
    col = [(xs, top + round(v * s)) for v in range(int(g["t"]) + 2, int(g["t"] + g["ph"]) - 2)]
    row = [(round(u * s), ys) for u in range(int(g["l"]) + 2, int(g["l"] + g["pw"]) - 2)]
    def differs(pts, across):  # a point counts where the line differs at it or one pixel across the line
        n = 0
        for x0, y0 in pts:
            for k in (-1, 0, 1):
                q = (x0 + k, y0) if across == "x" else (x0, y0 + k)
                if max(abs(c1 - c2) for c1, c2 in zip(pa.getpixel(q), pb.getpixel(q))) > TOL:
                    n += 1
                    break
        return n / max(1, len(pts))
    return differs(col, "x"), differs(row, "y")


async def main_page(cdp, base, out):
    print("the main page")
    await cdp.call("Emulation.setDeviceMetricsOverride", width=1400, height=900, deviceScaleFactor=1, mobile=False)
    await zr.open_page(cdp, base, "/", READY)
    await cdp.js(sg.SETUP)
    await sg.set_gl(cdp, "2d")
    await sg.fill_steady(cdp)
    scope, sgram = "scopePlot.canvas", "sgramPlot.canvas"

    # the scope, one canvas, a right-click in its left margin
    g = await cdp.js(RECT.format(canvas=scope))
    pic = await picture(cdp, scope, g["l"] / 2, g["t"] + g["ph"] / 2)
    check("the scope: one canvas (not split)", not g["tiles"], g)
    await compare(cdp, scope, pic, "the scope one canvas", out)
    first = pic["lines"][0]
    check("  the bar's first line: the page's name, the panel's title and the time",
          first.startswith("Scope and spectrum") and "Scope" in first[18:] and DATE.search(first), first)
    check("  no cursor after a right-click in a margin", not any(ln.startswith("Cursor:") for ln in pic["lines"]),
          pic["lines"])
    check("  the file's name: the page, the plot and the time", NAME.match(pic["name"]) and
          pic["name"].startswith("index-scope-"), pic["name"])
    lines = pic["lines"]
    check("  the scope's settings and what it shows in the bar (framework_plan.md, Section 170.7)",
          any(ln.startswith("Settings: span ") and " mode" in ln for ln in lines) and
          any(ln.startswith("Shown: ") for ln in lines), lines)
    spec = "specPlot.canvas"
    g = await cdp.js(RECT.format(canvas=spec))
    lines = (await picture(cdp, spec, g["l"] / 2, g["t"] + g["ph"] / 2))["lines"]
    check("  the spectrum's: its FFT's points and window, overlap and averaging; the channels shown",
          any(ln.startswith("Settings: ") and " points · " in ln and "overlap " in ln and "averaging" in ln
              for ln in lines) and any(ln.startswith("Shown: ") for ln in lines), lines)

    # the spectrogram in 2D, the cursor on its canvas: a right-click in the plot area, then one in a margin
    g = await cdp.js(RECT.format(canvas=sgram))
    cx, cy = g["l"] + 0.4 * g["pw"], g["t"] + 0.5 * g["ph"]
    await cdp.mouse("mouseMoved", g["vx"] + cx, g["vy"] + cy)
    await cdp.frames()
    pic = await picture(cdp, sgram, cx, cy)
    await compare(cdp, sgram, pic, "the spectrogram 2D in the plot area", out, (cx, cy))
    check("  the cursor's readout in the bar after a right-click in the plot area",
          any(ln.startswith("Cursor:") for ln in pic["lines"]), pic["lines"])
    check("  the spectrogram's settings (its FFT's points and window) and the channel shown",
          any(ln.startswith("Settings: ") and " points · " in ln for ln in pic["lines"]) and
          any(ln.startswith("Shown: Ch ") for ln in pic["lines"]), pic["lines"])
    pic = await picture(cdp, sgram, g["l"] + 0.4 * g["pw"], g["t"] + g["ph"] + 10)
    await compare(cdp, sgram, pic, "the spectrogram 2D in a margin", out)
    check("  no cursor's readout after a right-click in the bottom margin",
          not any(ln.startswith("Cursor:") for ln in pic["lines"]), pic["lines"])
    hover = await cdp.js("hover")
    check("  the page's cursor hidden by the capture's pointerleave", hover is None, hover)

    # the spectrogram drawn by WebGL (the software renderer): split, the cursor's lines HTML
    why = zr.no_webgl2(await zr.webgl2(cdp), "force")
    if why:  # no WebGL2 at all in this browser: WebGL chosen draws in 2D, as the 2D part above
        zr.skip("the spectrogram drawn by WebGL and its picture", why)
    else:
        await sg.set_gl(cdp, "webgl")
        await sg.fill_steady(cdp)
        g = await cdp.js(RECT.format(canvas=sgram))
        check("the spectrogram drawn by WebGL: split, a WebGL plot area", g["tiles"] and g["gl"], g)
        await cdp.mouse("mouseMoved", g["vx"] + cx, g["vy"] + cy)
        await cdp.frames()
        lines_shown = await cdp.js("[...document.querySelectorAll('.sg-gl-cursor')].filter(e => !e.hidden).length")
        with_cursor = await picture(cdp, sgram, cx, cy)
        await compare(cdp, sgram, with_cursor, "the spectrogram WebGL in the plot area", out, (cx, cy))
        pic = await picture(cdp, sgram, g["l"] / 2, g["t"] + g["ph"] / 2)
        await compare(cdp, sgram, pic, "the spectrogram WebGL in a margin", out)
        col, row = cursor_drawn(with_cursor, pic, cx, cy, g)
        check(f"  the cursor's two HTML lines on the page ({lines_shown}) drawn into the picture: its column and row "
              f"differ from the margin's picture along {100 * col:.0f} % and {100 * row:.0f} % (dashes: about half)",
              lines_shown == 2 and 0.3 <= col <= 0.8 and 0.3 <= row <= 0.8, (col, row))

    # split by low-power drawing at a density of 2: the plot area at 1, the margins at 2
    await cdp.call("Emulation.setDeviceMetricsOverride", width=1400, height=900, deviceScaleFactor=2, mobile=False)
    await cdp.js("ScmDisplay.set({lowPower: true}), true")
    await sg.set_gl(cdp, "2d")
    await sg.fill_steady(cdp)
    g = await cdp.js(RECT.format(canvas=sgram))
    check("low-power drawing at a density of 2: the spectrogram split into tiles", g["tiles"] and not g["gl"], g)
    pic = await picture(cdp, sgram, g["l"] / 2, g["t"] + g["ph"] / 2)
    check("  the picture at the display's density (2)", pic["s"] == 2 and pic["w"] == round(2 * g["w"]), pic["s"])
    await compare(cdp, sgram, pic, "the spectrogram low-power density 2", out)
    await cdp.js("ScmDisplay.set({lowPower: false}), true")
    await cdp.call("Emulation.setDeviceMetricsOverride", width=1400, height=900, deviceScaleFactor=1, mobile=False)
    await cdp.frames()


# A state message, as the gateway sends it, on a socket of the check's own that the page registers for the header
# (header.js, scmSockets), and the scope's picture taken in the same task; then the socket's close, after which the
# header has no state, as before.
DEVICE = "Line In (Prüfgerät · 测试)"
WITH_STATE = """(async () => {{ const ws = new EventTarget(); ws.readyState = 1; ws.send = () => {{}};
  globalThis.scmSockets.push(ws);
  ws.dispatchEvent(new MessageEvent('message', {{data: JSON.stringify({{type: 'state', input: {{device: {device},
    rate: 96000, channels: 2, format: 'int24', share_mode: 'exclusive', buffer_frames: 480,
    counters: {{clipped_samples: 0, gap_events: 0}}}}, record: {{running: [], starting: []}}}})}}));
  const p = await ScmCapture.take(scopePlot.canvas, {x}, {y});
  ws.dispatchEvent(new Event('close'));
  return {{url: p.url, lines: p.lines, after: ScmHeader.input}}; }})()"""


async def picture_text(cdp):
    print("the text in the picture's PNG (framework_plan.md, Section 170.9)")
    scope = "scopePlot.canvas"
    g = await cdp.js(RECT.format(canvas=scope))
    x, y = g["l"] / 2, g["t"] + g["ph"] / 2
    pic = await picture(cdp, scope, x, y)
    check_png_text("the scope's picture, no state on the page", base64.b64decode(pic["url"].split(",", 1)[1]),
                   pic["lines"])
    pic = await cdp.js(WITH_STATE.format(device=json.dumps(DEVICE), x=x, y=y))
    check_png_text("the scope's picture with a state", base64.b64decode(pic["url"].split(",", 1)[1]), pic["lines"],
                   source=f"{DEVICE} (input, 96000 Hz)")
    check("  the header's input gone with the socket's close", pic["after"] is None, pic["after"])


MENU = """(() => { const m = document.querySelector('.capture-menu');
  if (!m) return null;
  const b = [...m.querySelectorAll('button')];
  return {open: m.matches(':popover-open'), msg: m.querySelector('.capture-msg').textContent,
          enabled: b.every(x => x.disabled === false), copy: !m.querySelector('[data-do=copy]').hidden}; })()"""


async def right_click(cdp, x, y, shift=False):
    p = {"x": x, "y": y, "button": "right", "clickCount": 1, "modifiers": 8 if shift else 0}
    await cdp.call("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y)
    await cdp.call("Input.dispatchMouseEvent", type="mousePressed", buttons=2, **p)
    await cdp.call("Input.dispatchMouseEvent", type="mouseReleased", buttons=0, **p)


async def menu_state(cdp, until, timeout=3.0):
    t0 = time.monotonic()
    while True:
        m = await cdp.js(MENU)
        if until(m) or time.monotonic() - t0 > timeout:
            return m
        await asyncio.sleep(0.1)


async def menu(cdp, downloads, uploads):
    print("the menu")
    g = await cdp.js(RECT.format(canvas="scopePlot.canvas"))
    x, y = g["vx"] + g["l"] / 2, g["vy"] + g["t"] + g["ph"] / 2
    await right_click(cdp, x, y)
    m = await menu_state(cdp, lambda m: m and m["open"] and m["enabled"])
    check("a right-click on a plot opens the menu, its items ready with the file's name",
          m and m["open"] and m["enabled"] and NAME.match(m["msg"]), m)
    check("  Copy picture offered on 127.0.0.1 (a secure context)", m and m["copy"], m)
    name = m["msg"] if m else ""
    await cdp.js("document.querySelector('.capture-menu [data-do=save]').click(), true")
    t0 = time.monotonic()  # the browser writes NAME.crdownload first and renames it once whole
    while not (downloads / name).is_file() and time.monotonic() - t0 < 15:
        await asyncio.sleep(0.2)
    data = (downloads / name).read_bytes() if (downloads / name).is_file() else b""
    check(f"  Save picture: {name} downloaded, a PNG", data[:8] == b"\x89PNG\r\n\x1a\n", len(data))
    texts, stamp = png_text(data)
    created = texts.get("Creation Time", "")
    check("  its text: Title, Creation Time (the file's time) and Description, and a tIME",
          sorted(texts) == ["Creation Time", "Description", "Title"] and stamp is not None and
          created[:19].replace("-", "").replace(":", "").replace("T", "-") == name[-19:-4], (texts, stamp, name))
    await cdp.js("document.querySelector('.capture-menu [data-do=data]').click(), true")
    m = await menu_state(cdp, lambda m: m and m["msg"].startswith("Uploaded"), timeout=15.0)
    kept = uploads / "pictures" / name
    sent = kept.read_bytes() if kept.is_file() else b""
    check("  Save to the data folder: the PNG sent to the upload into pictures/, the gateway's answer shown",
          sent[:8] == b"\x89PNG\r\n\x1a\n" and (not data or sent == data) and
          m["msg"] == f"Uploaded pictures/{name} ({len(sent) / 1e6:.1f} MB).", m)
    await copy(cdp)
    await cdp.key("Escape")
    m = await menu_state(cdp, lambda m: m and not m["open"])
    check("  Escape closes it", m and not m["open"], m)
    await right_click(cdp, x, y, shift=True)
    await asyncio.sleep(0.5)
    m = await cdp.js(MENU)
    check("Shift with the right-click: the menu not opened (the browser's own menu left)", m and not m["open"], m)
    await cdp.key("Escape")


# The browser's PNG encoder slowed in the page by DELAY ms (the callback of toBlob held back), for the checks of a
# save in progress; FAST_PNG puts the browser's own back.
SLOW_PNG = """(() => {{ window.__ownToBlob = window.__ownToBlob || HTMLCanvasElement.prototype.toBlob;
  HTMLCanvasElement.prototype.toBlob = function (cb, ...rest) {{
    return window.__ownToBlob.call(this, blob => setTimeout(() => cb(blob), {delay}), ...rest); }};
  return true; }})()"""
FAST_PNG = """(() => { if (window.__ownToBlob) HTMLCanvasElement.prototype.toBlob = window.__ownToBlob;
  return true; })()"""
# The menu while an item works: the line, busy, the bar shown, its row's height, every item disabled, the menu's height
BUSY = """(() => { const m = document.querySelector('.capture-menu'), p = m.querySelector('.capture-progress');
  return {msg: m.querySelector('.capture-msg').textContent, busy: m.getAttribute('aria-busy') === 'true',
          bar: getComputedStyle(p).visibility === 'visible', row: p.getBoundingClientRect().height,
          disabled: [...m.querySelectorAll('button')].every(b => b.disabled),
          height: Math.round(m.getBoundingClientRect().height), overflow: getComputedStyle(m).overflowX,
          over: [m.scrollWidth - m.clientWidth, m.scrollHeight - m.clientHeight]}; })()"""
SAVE_NOW = "(() => {{ document.querySelector('.capture-menu [data-do=save]').click(); return " + "{busy}" + "; }})()"


async def busy_state(cdp, until, timeout):
    t0 = time.monotonic()
    while True:
        s = await cdp.js(BUSY)
        if until(s) or time.monotonic() - t0 > timeout:
            return s, time.monotonic() - t0
        await asyncio.sleep(0.05)


async def menu_in_progress(cdp):
    print("the menu while a save works (Section 170.12)")
    g = await cdp.js(RECT.format(canvas="scopePlot.canvas"))
    x, y = g["vx"] + g["l"] / 2, g["vy"] + g["t"] + g["ph"] / 2
    await right_click(cdp, x, y)
    m = await menu_state(cdp, lambda m: m and m["open"] and m["enabled"])
    idle = await cdp.js(BUSY)
    # "over": how far the content passes the menu's box, in pixels across and down, printed to find what overflows
    check("  idle: the bar hidden, its row kept, the menu not busy and never scrolling (overflow hidden)",
          m and m["open"] and not idle["bar"] and idle["row"] > 0 and not idle["busy"] and
          idle["overflow"] == "hidden", idle)
    await cdp.js(SLOW_PNG.format(delay=1200))
    now = await cdp.js(SAVE_NOW.format(busy=BUSY))
    check("  Save picture, slow encoder: at once the line says so, every item disabled, the menu busy, no bar yet",
          now["msg"] == "Saving the picture…" and now["disabled"] and now["busy"] and not now["bar"], now)
    s, t = await busy_state(cdp, lambda s: s["bar"], 1.0)
    check(f"  the bar shows after about 300 ms ({t:.2f} s after the click's answer), the menu's height unchanged",
          s["bar"] and 0.15 <= t <= 0.9 and s["height"] == idle["height"] and s["busy"], (s, idle["height"]))
    s, t = await busy_state(cdp, lambda s: s["msg"].startswith("Sent to the browser's downloads as "), 5.0)
    check("  the outcome: the line says what was done, the bar hidden, the items enabled, the menu not busy",
          s["msg"].startswith("Sent to the browser's downloads as ") and not s["bar"] and not s["disabled"] and
          not s["busy"] and s["height"] == idle["height"], s)
    await cdp.js(SAVE_NOW.format(busy=BUSY))
    await right_click(cdp, x, y - 40)  # above the menu, which lies where the first right-click was
    m = await menu_state(cdp, lambda m: m and m["open"] and m["enabled"])
    await asyncio.sleep(1.6)  # the first save's encoder answers 1.2 s after its click
    s = await cdp.js(BUSY)
    check("  a right-click during a slow save: the new picture's name stays on the line, no bar, the menu not busy",
          bool(NAME.match(s["msg"])) and not s["bar"] and not s["busy"] and not s["disabled"], s)
    await cdp.js(FAST_PNG)
    await cdp.key("Escape")
    await menu_state(cdp, lambda m: m and not m["open"])


COPY_BUTTON = """(() => { const r = document.querySelector('.capture-menu [data-do=copy]').getBoundingClientRect();
  return {x: r.left + r.width / 2, y: r.top + r.height / 2}; })()"""
CLIPBOARD = """(async () => { const items = await navigator.clipboard.read();
  const types = items.flatMap(i => [...i.types]);
  const b = types.includes('image/png') ? await items[0].getType('image/png') : null;
  const url = b ? await new Promise(r => { const f = new FileReader(); f.onload = () => r(f.result);
                                           f.readAsDataURL(b); }) : '';
  return {types, size: b ? b.size : 0, head: b ? [...new Uint8Array(await b.slice(0, 8).arrayBuffer())] : [],
          url}; })()"""


async def copy(cdp):
    """Copy picture, clicked by the mouse as a user clicks it (a gesture, which a script's click() is not), with the
    clipboard allowed and the page focused as a shown window is; then the clipboard read back."""
    await cdp.call("Browser.grantPermissions", permissions=["clipboardReadWrite", "clipboardSanitizedWrite"])
    await cdp.call("Emulation.setFocusEmulationEnabled", enabled=True)
    b = await cdp.js(COPY_BUTTON)
    p = {"x": b["x"], "y": b["y"], "button": "left", "clickCount": 1}
    await cdp.call("Input.dispatchMouseEvent", type="mouseMoved", x=b["x"], y=b["y"])
    await cdp.call("Input.dispatchMouseEvent", type="mousePressed", buttons=1, **p)
    await cdp.call("Input.dispatchMouseEvent", type="mouseReleased", buttons=0, **p)
    m = await menu_state(cdp, lambda m: m and (m["msg"].startswith("Copied") or m["msg"].startswith("Not")),
                         timeout=15.0)
    clip = await cdp.js(CLIPBOARD) if m and m["msg"] == "Copied to the clipboard." else None
    check("  Copy picture: a PNG on the clipboard, the write started in the click",
          clip and "image/png" in clip["types"] and clip["size"] > 0 and
          bytes(clip["head"]) == b"\x89PNG\r\n\x1a\n",
          {"menu": m, "clipboard": {k: v for k, v in (clip or {}).items() if k != "url"}})
    # Whether the clipboard keeps the PNG's text is the browser's affair (framework_plan.md, Section 170.9: the user's
    # choice, the text written and each browser's clipboard checked): reported, not checked.
    if clip and clip.get("url"):
        data = base64.b64decode(clip["url"].split(",", 1)[1])
        texts, stamp = png_text(data)
        print(f"  note: the clipboard's PNG read back ({len(data)} bytes, chunks "
              f"{[c[0] for c in png_chunks(data)][:8]}) keeps the text: {'yes' if texts else 'no'} "
              f"({sorted(texts)}, tIME {stamp})")


async def fra_page(cdp, base):
    print("the FRA page: a cursor that follows the pointer over the margins")
    await zr.open_page(cdp, base, "/fra", "typeof responseZoom !== 'undefined' && typeof ScmCapture === 'object'")
    await cdp.js(zr.FRA_RESULT)
    await cdp.frames()
    canvas = "document.getElementById('fra-magnitude')"
    g = await cdp.js(RECT.format(canvas=canvas))
    cx, cy = g["l"] + 0.5 * g["pw"], g["t"] + 0.5 * g["ph"]
    await cdp.mouse("mouseMoved", g["vx"] + cx, g["vy"] + cy)
    await cdp.frames()
    pic = await picture(cdp, canvas, cx, cy)
    first = pic["lines"][0]
    check("the magnitude plot: the page's name and the panel's title in the bar", first.startswith("FRA") and
          "Magnitude" in first, first)
    check("  the cursor's readout in the bar after a right-click in the plot area",
          any(ln.startswith("Cursor:") for ln in pic["lines"]), pic["lines"])
    by = g["t"] + g["ph"] + 12  # the bottom margin, under the point: the page's cursor follows it there
    await cdp.mouse("mouseMoved", g["vx"] + cx, g["vy"] + by)
    await cdp.frames()
    shown = await cdp.js("[...document.querySelectorAll('.cursor-readout')].some(e => e.textContent.trim())")
    pic = await picture(cdp, canvas, cx, by)
    check("  in the bottom margin the page shows its cursor; the picture has none",
          shown and not any(ln.startswith("Cursor:") for ln in pic["lines"]), f"{shown}, {pic['lines']}")


async def lockin_page(cdp, base):
    print("the lock-in page: its own Plot class")
    await zr.open_page(cdp, base, "/lockin", "typeof ScmCapture === 'object' && (globalThis.ScmPlots || []).length >= 3")
    canvas = "document.getElementById('li-strip')"
    g = await cdp.js(RECT.format(canvas=canvas))
    pic = await picture(cdp, canvas, g["l"] / 2, g["t"] + g["ph"] / 2)
    first = pic["lines"][0]
    check("the strip chart: registered, its picture with the page's name in the bar",
          first.startswith("Lock-in") and DATE.search(first), first)
    check("  the picture the canvas's size under its bar (to the pixel)",
          abs(pic["w"] - g["w"]) <= 0.5 and abs(pic["h"] - (g["h"] + pic["bar"])) <= 0.5,
          (pic["w"], pic["h"], g["w"], g["h"]))


async def run(out):
    downloads = Path(tempfile.mkdtemp(prefix="scm-capture-dl-"))
    uploads = Path(tempfile.mkdtemp(prefix="scm-capture-up-"))
    port, cdp_port = zr.free_port(8851), zr.free_port(9311)
    runner = web.AppRunner(pages_app(uploads))
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    base = f"http://127.0.0.1:{port}"
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    edge = subprocess.Popen([str(zr.programs.browser()), *zr.programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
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
            await cdp.call("Page.setDownloadBehavior", behavior="allow", downloadPath=str(downloads))
            await main_page(cdp, base, out)
            await picture_text(cdp)
            await menu(cdp, downloads, uploads)
            await menu_in_progress(cdp)
            await fra_page(cdp, base)
            await lockin_page(cdp, base)
            check("no exception in the pages", not cdp.exceptions, cdp.exceptions[:3])
            task.cancel()
            await ws.close()
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        time.sleep(0.5)
        shutil.rmtree(profile, ignore_errors=True)
        shutil.rmtree(downloads, ignore_errors=True)
        shutil.rmtree(uploads, ignore_errors=True)
        await runner.cleanup()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(Path(tempfile.gettempdir()) / "scm-capture-check"))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    asyncio.run(run(out))
    print(zr.summary())
    return 1 if zr.FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
