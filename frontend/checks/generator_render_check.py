"""Renders the generator page in a headless Microsoft Edge against a stand-in gateway, so that the block diagram and
the preview can be looked at and JavaScript errors are caught. No engine is started and nothing is played.

The stand-in serves the real page files (frontend/web) and the accent colours as the gateway does, and talks to the
page over a WebSocket with synthetic messages: a state in which source 3 plays a square wave on output 2 and source 5
pink noise on both outputs, with filters applied on source 3, source 5 and input 1 whose previews it answers when the
filter boxes ask for their curves (interfaces.md, Section 25.5), the preview frames (kinds 5 and 6) that scm_client.monitor computes from one second of
such output, and the output readout; source 3 is modulated (AM by its own 10 Hz sine, FM by its own 5 Hz sine) and
input 1 in amplitude by input 2 (interfaces.md, Section 42). Edge runs with a fresh temporary profile and its debugging
port; the check reads the positions of the routing boxes against the wires they sit on, the texts of the blocks, filter
boxes and modulation boxes that the ellipsis cuts, the rows' buttons against their blocks' edges and the three lines
under the diagram (ui_audit.md, GEN-1 to GEN-8), the layout (framework_plan.md, Section 100.11: the diagram's panel
across the page above the preview, the separator between them, the two plots side by side, half the width each, under
the folded settings and measurements),
opens a source's settings dialog and a row's modulation dialog, collects console errors and uncaught exceptions, and
saves a screenshot after each step.

    python frontend/checks/generator_render_check.py [--out DIR] [--width 1600] [--height 1000]"""
import argparse
import asyncio
import json
import math
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from aiohttp import ClientSession, WSMsgType, web

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from page_render_check import EDGE, Cdp, free_port, stop_edge  # noqa: E402
from scm_client import programs  # noqa: E402
from scm_client import genfilter as GF  # noqa: E402
from processing_checks import FakeStream  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client import reader as R  # noqa: E402
from scm_client.accent import read_accent  # noqa: E402
from scm_client.monitor import OutputMonitor  # noqa: E402

WEB = FRONTEND / "web"
HEADER = struct.Struct("<IIIIdd")
RATE = 48000
FAILED = []


def check(name, ok, detail=""):
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}{': ' + detail if detail else ''}")


def synthetic_output():
    """One second of two output channels: output 1 pink noise of rms 10^(-30/20)/sqrt(2) (-30 dBFS), output 2 the
    same noise plus a square wave of peak 0.1 at 1 kHz."""
    rng = np.random.default_rng(3)
    n = RATE
    spec = np.fft.rfft(rng.standard_normal(n))
    f = np.fft.rfftfreq(n, 1 / RATE)
    spec[1:] /= np.sqrt(f[1:])
    spec[0] = 0
    pink = np.fft.irfft(spec, n)
    pink *= 10 ** (-30 / 20) / np.sqrt(2) / np.sqrt(np.mean(pink ** 2))
    t = np.arange(n) / RATE
    square = 0.1 * np.where(np.sin(2 * np.pi * 1000 * t + 1e-9) >= 0, 1.0, -1.0)
    return np.stack([pink, pink + square], axis=1).astype(np.float32)


def preview_messages():
    """The binary frames and the readout the gateway would send for the synthetic output."""
    R.atomics.fence = lambda: None
    s = FakeStream(capacity=1 << 17, channels=2, largest_write=480, block_capacity=512)
    s.rate = RATE
    mon = OutputMonitor(s)
    mon.configure({"span": 0.005, "trigger": "auto", "channel": 1, "level": 0.0, "nfft": 8192,
                   "window": "blackmanharris7", "average": 8})
    mon.poll()
    x = synthetic_output()
    for k in range(0, RATE, 480):
        s.write(x[k:k + 480], L.BLK_SESSION_START if k == 0 else 0)
    mon.poll()
    x0, dx, v, mm = mon.scope_trace(726)
    scope = HEADER.pack(5, v.shape[0], v.shape[1], 1 if mm else 0, x0, dx) + np.ascontiguousarray(v, "<f4").tobytes()
    db = mon.spectrum_rows()
    spec = HEADER.pack(6, db.shape[0], db.shape[1], 0, 0.0, RATE / 8192) + np.ascontiguousarray(db, "<f4").tobytes()
    readout = json.dumps(dict(type="out_readout", **mon.readout()))
    return scope, spec, readout


# Applied filters of the stand-in state (interfaces.md, Section 25.5): per slot the blocks, designed at the stand-in's
# rate by scm_client/genfilter.py, the gateway's twin, whose summary and sections the state lists and whose plots (the
# log grid from 10 Hz to 0.45 fs with the poles' and zeros' frequencies, Section 25.4) the stand-in answers to a box's
# preview, as the gateway's genfilter_view. The notch is narrow (Q 30): its null lies between the log grid's points.
FILTERS = {s: GF.design(b, float(RATE)) for s, b in {
    "source2": [{"kind": "highpass", "bypass": False, "type": "butterworth", "order": 2, "corner_hz": 20}],
    "source4": [{"kind": "lowpass", "bypass": False, "type": "butterworth", "order": 8, "corner_hz": 5000}],
    "source6": [{"kind": "notch", "bypass": False, "freq_hz": 50, "q": 30}],
}.items()}


def filters_state():
    return {s: {"blocks": d["blocks"], "summary": d["summary"], "sections": d["sections"], "parallel": d["parallel"],
                "taps": d["length"], "delay_ms": d["delay_ms"], "streaming_ok": d["streaming_ok"], "message": "",
                "loaded": True, "fs": float(RATE)}
            for s, d in FILTERS.items()}


def filter_view(slot):
    """The gateway's answer to a preview of a slot's applied blocks: its design's figures and plots."""
    d = FILTERS[slot]
    return json.dumps(dict({"type": "genfilter_view", "slot": slot, "fs": float(RATE), "output": True, "ok": True,
                            "summary": d["summary"], "sections": d["sections"], "parallel": d["parallel"],
                            "taps": d["length"], "delay_ms": d["delay_ms"], "streaming_ok": d["streaming_ok"],
                            "problems": [], "roots": {"poles": [], "zeros": [], "blocks": []}}, **GF.plots(d)))


# The rows' modulation in the stand-in state (interfaces.md, Section 42.1): source 3 (slot source2) by its own
# oscillators in amplitude and frequency, input 1 (slot source6) in amplitude by input 2, raw.
def _part(type_, source="own", depth=0.0, freq=0.0, shape="sine", row="", input_=1, ring="filtered"):
    return {"type": type_, "source": source, "shape": shape, "depth": depth, "freq": freq, "phase_deg": 0.0,
            "row": row, "input": input_, "ring": ring}


MODULATION = {
    "source2": {"am": _part("am", depth=0.3, freq=10.0), "angle": _part("fm", depth=50.0, freq=5.0), "in_engine": True,
                "held_by_sweep": False, "warning": "", "top_hz": 1355.0},
    "source6": {"am": _part("am", source="input", depth=0.5, input_=2, ring="raw"), "angle": _part("off"),
                "in_engine": True, "held_by_sweep": False, "warning": "", "top_hz": None},
}


def state_message():
    counters = {k: 0 for k in ("packets", "gap_events", "gap_frames", "refused_packets", "discontinuities",
                               "timestamp_errors", "silent_packets", "repeated_packets", "position_corrections",
                               "clipped_samples", "time_mismatches")}
    counters.update(packets=1200, discontinuities=1)

    def stream(direction):
        return {"slot": 0 if direction == "input" else 1, "direction": direction,
                "device": "Speakers (stand-in device)" if direction == "output" else "Microphone (stand-in device)",
                "state": "running", "share_mode": "shared", "wait_mode": "event", "rate": RATE, "channels": 2,
                "format": "float32", "buffer_frames": 480, "measured_rate_hz": 48000.02, "session": 1,
                "counters": counters,
                # the system's volume, shown on the output's third line (framework_plan.md, Section 105.1)
                "volume": {"known": True, "db": -12.5, "scalar": 0.45, "mute": True, "hardware": False, "changes": 0}}

    def source(**over):
        s = {"kind": "wave", "sub": 0, "freq": 1000.0, "freq2": 10000.0, "level_db": -20.0, "value": 0.0, "duty": 0.5,
             "phase_deg": 0.0, "seed": 1, "period": 65536, "order": 16, "length": 1.0, "fade_ms": 10.0, "repeat": 0.0,
             "ramp_ms": 10.0, "tones": [[1000.0, -20.0]], "channels": 0xFFFFFFFF, "on": False, "burst_period": 0.0,
             "burst_on": 0.0, "applied_db": None, "info": None, "message": "", "playing": False}
        s.update(over)
        return s

    sources = [source() for _ in range(8)]
    sources[2] = source(on=True, playing=True, channels=2, applied_db=-20.0, message="playing")
    sources[4] = source(kind="pink", level_db=-30.0, on=True, playing=True, applied_db=-30.0)
    sources[5] = source(kind="sweep", freq=20.0, freq2=20000.0, length=2.0, level_db=-12.0)
    # the inputs' rows (Section 25.5): input 1 plays on output 1, input 2 is off
    sources[6] = source(kind="pass", input=0, gain_db=0.0, channels=1, on=True, playing=True)
    sources[7] = source(kind="pass", input=1, gain_db=0.0, channels=2)
    inputs = ["source6", "source7"]
    return json.dumps({
        "type": "state", "status": "running", "level": "ok", "running": True, "engine": {"pid": 1, "heartbeat_ms": 100},
        "input": stream("input"), "output": stream("output"),
        "tone": {"on": False, "freq_hz": 1000.0, "dbfs": -20.0, "channels": 0xFFFFFFFF, "applied_dbfs": None, "message": ""},
        "scope": {}, "spectrum": {}, "spectrogram": {}, "measure": {}, "engine_live": True, "events": [],
        "accent_source": "UISettings", "sources": sources,
        # every row shown (interfaces.md, Section 25.5): the inputs' rows first, as the gateway lists them
        "generator": {"rows": inputs + ["tone0"] + [f"source{k}" for k in range(6)] + ["tone1", "tone2", "tone3", "fra"],
                      "inputs": inputs, "added": [f"source{k}" for k in range(6)] + ["tone1", "tone2", "tone3"],
                      "filters": filters_state(), "filter_messages": {}, "engine_slots": [],
                      "modulation": MODULATION, "modulation_messages": {}},
        "preview": {"span": 0.005, "trigger": "auto", "channel": 1, "level": 0.0, "nfft": 8192,
                    "window": "blackmanharris7", "average": 8, "pixels": 1000, "open": True, "rate": RATE,
                    "bin_hz": RATE / 8192}})


def make_app(received):
    accent = read_accent()
    scope, spec, readout = preview_messages()
    state = state_message()

    async def page(request):
        return web.FileResponse(WEB / "generator.html")

    async def theme(request):
        css = (":root {\n" f"    --accent: {accent['Accent']};\n" f"    --accent-dark1: {accent['AccentDark1']};\n"
               f"    --accent-dark2: {accent['AccentDark2']};\n" f"    --accent-light2: {accent['AccentLight2']};\n"
               f"    --accent-light3: {accent['AccentLight3']};\n" "}\n")
        return web.Response(text=css, content_type="text/css")

    async def ws_handler(request):
        ws = web.WebSocketResponse()
        await ws.prepare(request)

        async def feed():
            await ws.send_str(state)
            while not ws.closed:
                await ws.send_bytes(scope)
                await ws.send_bytes(spec)
                await ws.send_str(readout)
                await asyncio.sleep(0.2)

        task = asyncio.create_task(feed())
        async for msg in ws:
            if msg.type == WSMsgType.TEXT:
                m = json.loads(msg.data)
                received.append(m)
                # a filter box's preview of its slot's applied blocks (the editor stays shut in this check)
                if m.get("type") == "genfilter" and m.get("action") == "preview" and m.get("slot") in FILTERS:
                    await ws.send_str(filter_view(m["slot"]))
        task.cancel()
        return ws

    app = web.Application()
    app.router.add_get("/generator", page)
    app.router.add_get("/theme.css", theme)
    app.router.add_get("/favicon.ico", lambda request: web.Response(status=204))  # as the gateway
    app.router.add_get("/ws", ws_handler)
    app.router.add_static("/static/", WEB)
    return app


# Centre of every routing box relative to the diagram, and where the diagram's wires run (from the SVG lines).
GEOMETRY = """(function () {
  const d = document.getElementById('diagram').getBoundingClientRect();
  const boxes = [...document.querySelectorAll('#diagram .junction')].map(b => {
    const r = b.getBoundingClientRect(); return [r.left + r.width / 2 - d.left, r.top + r.height / 2 - d.top]; });
  const lines = [...document.querySelectorAll('#diagram line')].map(l =>
    ['x1', 'y1', 'x2', 'y2'].map(k => parseFloat(l.getAttribute(k))));
  const blocks = [...document.querySelectorAll('#diagram .block')].map(b => {
    const r = b.getBoundingClientRect(); return [r.left - d.left, r.top - d.top, r.width, r.height,
      b.scrollWidth > b.clientWidth + 1 || b.scrollHeight > b.clientHeight + 1]; });
  // the lines that the ellipsis cuts (their overflow is hidden, so the blocks' own scroll sizes do not show them)
  const cut = [...document.querySelectorAll('#diagram .block-text, #diagram .filter-text, #diagram .mod-text')]
    .filter(e => e.scrollWidth > e.clientWidth).map(e => e.textContent);
  // a row's buttons whose right edge passes its head's, the inner edge of its block (the block's overflow would cut
  // them)
  const past = [...document.querySelectorAll('#diagram .block-head button')].filter(b =>
    b.getBoundingClientRect().right > b.closest('.block-head').getBoundingClientRect().right + 0.5)
    .map(b => b.getAttribute('aria-label') || b.textContent);
  return {boxes, lines, blocks, cut, past};
})()"""


# Each filter box: whether it keeps room for a curve, the points of its line, the curve's size and whether it lies
# inside the box, and the gap between the box's text and the curve.
CURVES = """(function () {
  return [...document.querySelectorAll('#diagram .filter-box')].map(b => {
    const r = b.getBoundingClientRect(), s = b.querySelector('.filter-curve'), c = s.getBoundingClientRect();
    const xy = (s.querySelector('polyline').getAttribute('points') || '').split(' ').filter(p => p)
      .map(p => p.split(',').map(Number));
    const right = Math.max(...[...b.querySelectorAll('.filter-text')].map(e => e.getBoundingClientRect().right));
    return {label: b.getAttribute('aria-label'), has: b.classList.contains('has-curve'), n: xy.length, w: c.width,
            h: c.height, inside: c.left >= r.left && c.right <= r.right && c.top >= r.top && c.bottom <= r.bottom,
            gap: c.left - right, low: Math.max(0, ...xy.map(p => p[1]))};
  });
})()"""


# The layout with the curves against the same page with them taken away (no box keeping their room, no line): the
# position and size of every element of the diagram's panel and of the plots beside it, but the curves themselves; of
# the boxes' text lines, which give way to a curve by design, all but the width. Returns how many elements were
# compared and how many moved.
LAYOUT = """(function () {
  const els = () => [...document.querySelectorAll('#diagram-panel *, .plots, .plots *')].filter(e =>
    !e.closest('.filter-curve'));
  const snap = () => els().map(e => { const r = e.getBoundingClientRect();
    const v = e.classList.contains('filter-text') ? [r.left, r.top, r.height] : [r.left, r.top, r.width, r.height];
    return v.map(x => Math.round(x * 100) / 100).join(); });
  const boxes = [...document.querySelectorAll('#diagram .filter-box')];
  const saved = boxes.map(b => [b.className, b.querySelector('polyline').getAttribute('points')]);
  const withCurves = snap();
  boxes.forEach(b => { b.classList.remove('has-curve'); b.querySelector('polyline').setAttribute('points', ''); });
  const without = snap();
  boxes.forEach((b, k) => { b.className = saved[k][0]; b.querySelector('polyline').setAttribute('points', saved[k][1]); });
  let moved = 0;
  for (let k = 0; k < Math.min(withCurves.length, without.length); k++) if (withCurves[k] !== without[k]) moved++;
  return {n: withCurves.length, m: without.length, moved};
})()"""

# A line drawn far outside its curve's 48 x 36 px (as no answer can make it): the curve keeps its size, the box its
# size and position, and the box scrolls nowhere; the line is put back afterwards.
CLIP = """(function () {
  const b = document.querySelector('#diagram .filter-box.has-curve'), s = b.querySelector('.filter-curve');
  const pl = s.querySelector('polyline'), was = pl.getAttribute('points');
  const rect = e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height].join(); };
  const before = [rect(b), rect(s), b.scrollWidth, b.scrollHeight];
  pl.setAttribute('points', '-500,-500 900,40 -300,900 4000,-2000');
  const after = [rect(b), rect(s), b.scrollWidth, b.scrollHeight];
  pl.setAttribute('points', was);
  return {same: before.join('|') === after.join('|'), before, after, w: b.clientWidth, h: b.clientHeight};
})()"""


# The diagram's top: the outputs' symbols' centres and bottom, the buses' x, the sum block, the first row and the
# right edge of the output device's text.
TOP = """(function () {
  const d = document.getElementById('diagram').getBoundingClientRect();
  const rel = r => [r.left - d.left, r.top - d.top, r.width, r.height];
  const syms = [...document.querySelectorAll('#diagram .bus-label')].map(e => e.getBoundingClientRect());
  const buses = [...document.querySelectorAll('#diagram .junction')].slice(0, syms.length).map(b => {
    const r = b.getBoundingClientRect(); return r.left + r.width / 2 - d.left; });
  const sum = rel(document.querySelector('#diagram .sum-block').getBoundingClientRect());
  const firstRow = Math.min(...[...document.querySelectorAll('#diagram .block-head')].map(e =>
    e.parentNode.getBoundingClientRect().top - d.top));
  const dev = [...document.querySelectorAll('#diagram .out-device .block-text')].map(e => {
    const r = document.createRange(); r.selectNodeContents(e); return r.getBoundingClientRect().right - d.left; });
  return {syms: syms.map(r => r.left + r.width / 2 - d.left), symBottom: Math.max(...syms.map(r => r.bottom - d.top)),
          buses, sum, firstRow, devRight: Math.max(...dev, 0)};
})()"""


# The layout (framework_plan.md, Section 100.11): the diagram's panel, the separator, the preview's settings, the plots'
# row with its two plots and the measurements, and main's box; each [left, top, right, bottom, width, height], and the
# panel's scroll sizes.
PAGE_LAYOUT = """(function () {
  const r = e => { if (!e) return null; const b = e.getBoundingClientRect();
    return [b.left, b.top, b.right, b.bottom, b.width, b.height]; };
  const main = document.querySelector('main'), cs = getComputedStyle(main);
  const panel = document.getElementById('diagram-panel');
  const plots = [...document.querySelectorAll('.plot-row > .panel.plot')];
  return {main: r(main), padL: parseFloat(cs.paddingLeft), padR: parseFloat(cs.paddingRight),
          panel: r(panel), scrollH: panel.scrollHeight, clientH: panel.clientHeight,
          seps: [...document.querySelectorAll('.splitter-h')].map(r),
          vseps: document.querySelectorAll('.splitter:not(.splitter-h)').length,
          settings: r(document.querySelector('.pv-panel')), row: r(document.querySelector('.plot-row')),
          plots: plots.map(r), side: r(document.querySelector('.pv-side')),
          box: r(document.getElementById('pv-box')), meas: r(document.getElementById('pv-meas-box')),
          snap: r(document.querySelector('.pv-panel .pv-snap')),
          gap: parseFloat(getComputedStyle(document.querySelector('.plot-row')).columnGap) || 0,
          heads: plots.map(p => p.querySelector('h2').textContent)};
})()"""

# The modulation boxes: per box its label, rectangle, its filter box's rectangle and its lines.
MOD_BOXES = """(function () {
  const r = e => { const b = e.getBoundingClientRect(); return [b.left, b.top, b.width, b.height]; };
  return [...document.querySelectorAll('#diagram .mod-box')].map(b => {
    const name = b.getAttribute('aria-label').replace(/: modulation$/, '');
    const f = [...document.querySelectorAll('#diagram .filter-box')].find(x =>
      x.getAttribute('aria-label') === name + ': filter');
    return {name, box: r(b), filter: f ? r(f) : null,
            lines: [...b.querySelectorAll('.mod-text')].map(e => e.textContent), title: b.title};
  });
})()"""


async def run(args, out, received):
    async with ClientSession() as http:
        t0 = time.monotonic()
        while True:
            try:
                targets = await (await http.get(f"http://127.0.0.1:{args.cdp_port}/json/list")).json()
                target = next(t for t in targets if t.get("type") == "page")
                break
            except (OSError, StopIteration, ValueError):
                if time.monotonic() - t0 > 20:
                    raise
                await asyncio.sleep(0.3)
        ws = await http.ws_connect(target["webSocketDebuggerUrl"], max_msg_size=64 * 1024 * 1024)
        cdp = Cdp(ws)
        task = asyncio.create_task(cdp.pump())
        await cdp.call("Runtime.enable")
        await cdp.call("Log.enable")
        await cdp.call("Page.enable")
        await cdp.call("Emulation.setDeviceMetricsOverride", width=args.width, height=args.height,
                       deviceScaleFactor=1, mobile=False)
        await cdp.call("Page.navigate", url=f"http://127.0.0.1:{args.port}/generator")
        await asyncio.sleep(2.0)
        # an error while the page loads leaves the diagram undrawn and every later check failing: name it first
        check("no JavaScript errors while the page loads", not cdp.errors, "; ".join(cdp.errors[:3]))
        views = [m for m in received if m.get("type") == "views"]
        # The page's own request names the preview views; the shared header's connection (header.js) asks for no traces.
        page_views = [m for m in views if "out_scope" in m]
        header_views = [m for m in views if "out_scope" not in m]
        check("the page asked for the preview views only",
              bool(page_views) and page_views[-1].get("out_scope") and not page_views[-1].get("scope"))
        check("the header's connection asked for no traces",
              all(not any(m.get(v) for v in ("scope", "spectrum", "spectrogram")) for m in header_views))
        g = await cdp.js(GEOMETRY)
        boxes, lines, blocks = g["boxes"], g["lines"], g["blocks"]
        check("26 routing boxes (13 rows: inputs 1 and 2, tone 1, sources 1 to 6, tones 2 to 4, the FRA excitation; "
              "2 outputs)", len(boxes) == 26, f"{len(boxes)}")
        names = await cdp.js("[...document.querySelectorAll('#diagram .block-name')].map(e => e.textContent.trim())")
        check("the inputs' rows first, then the tone generator", names[:3] == ["Input 1", "Input 2", "Tone generator"],
              str(names[:3]))
        ins = await cdp.js("[...document.querySelectorAll('#diagram .in-label')].filter(e => /^Input /.test("
                           "e.title)).map(e => e.getBoundingClientRect().right)")
        left = min(b[0] for b in blocks if abs(b[3] - 70) < 1)  # the rows' blocks, 70 px high (not the sum or output)
        check("two inputs' symbols, both left of the rows' blocks", len(ins) == 2 and max(ins) - await cdp.js(
            "document.getElementById('diagram').getBoundingClientRect().left") < left, f"{ins}, blocks at {left:.0f}")
        # Every box is centred on a horizontal wire and on a vertical bus, to within a pixel.
        hy = sorted({round(l[1], 1) for l in lines if l[1] == l[3]})
        vx = sorted({round(l[0], 1) for l in lines if l[0] == l[2]})
        # (no boxes, wires or buses drawn: an infinite offset, a failed check, and the run goes on to report the
        # page's script errors)
        off = max((min(abs(by - y) for y in hy) + min(abs(bx - x) for x in vx) for bx, by in boxes),
                  default=math.inf) if hy and vx else math.inf
        check("each routing box sits on the crossing of its wire and its bus (largest offset, px)", off <= 1.0,
              f"{off:.2f}")
        # Nothing overflows a block, no line of a block or filter box is cut with an ellipsis in this state, and no
        # row's button reaches past its block's inner edge, where the block would cut it (GEN-4 to GEN-6, GEN-8).
        over = [str(i) for i, b in enumerate(blocks) if b[4]]
        check("no block's text overflows its box, none is cut with an ellipsis, and no button passes its block's edge",
              not over and not g["cut"] and not g["past"],
              "; ".join(x for x in ("blocks " + ", ".join(over) if over else "",
                                     "cut: " + " | ".join(g["cut"]) if g["cut"] else "",
                                     "buttons past their block: " + ", ".join(g["past"]) if g["past"] else "") if x))
        # The filter boxes' curves (interfaces.md, Section 25.5): the boxes of the three slots with a filter ask for
        # their previews one after another and draw them, 48 x 36 px inside the box and clear of its text.
        cv = await cdp.js(CURVES)
        drawn = sorted(c["label"] for c in cv if c["has"] and c["n"] > 20)
        bare = [c["label"] for c in cv if not c["has"] and c["n"] == 0]
        check("the three boxes with a filter draw its curve, the other ten none",
              drawn == ["Input 1: filter", "Source 3: filter", "Source 5: filter"] and len(bare) == len(cv) - 3,
              f"drawn {drawn}, {len(bare)} without")
        sized = [c for c in cv if c["has"]]
        check("each curve 48 x 36 px, inside its box, at least 4 px right of the box's text (smallest gap, px)",
              bool(sized) and all(abs(c["w"] - 48) < 0.5 and abs(c["h"] - 36) < 0.5 and c["inside"] and c["gap"] >= 4
                                  for c in sized),
              ", ".join(f"{c['label']} {c['w']:.0f}x{c['h']:.0f} gap {c['gap']:.1f}" for c in sized))
        notch = next((c for c in cv if c["label"] == "Input 1: filter"), None)
        check("Input 1's narrow notch (50 Hz, Q 30) reaches the curve's bottom, -60 dB: its null is a point of the "
              "preview's grid (lowest y, px; bottom 35)", notch is not None and notch["low"] >= 34.95,
              f"{notch['low'] if notch else None}")
        asked = [m.get("slot") for m in received if m.get("type") == "genfilter"]
        check("one preview asked for per filter, one after another", sorted(asked) == sorted(FILTERS), str(asked))
        lay = await cdp.js(LAYOUT)
        check("the curves move or resize nothing: every element of the diagram's panel and the plots where it is "
              "without them (elements moved)", lay["n"] == lay["m"] and lay["n"] > 100 and lay["moved"] == 0,
              f"{lay['moved']} of {lay['n']} moved ({lay['m']} without the curves)")
        clip = await cdp.js(CLIP)
        check("a line far outside its 48 x 36 px is clipped: the curve, its box and the box's scroll size unchanged",
              clip["same"] and clip["after"][2] <= clip["w"] and clip["after"][3] <= clip["h"],
              f"before {clip['before']}, after {clip['after']}, box {clip['w']}x{clip['h']}")
        # The three lines under the diagram (GEN-1): each one line, 16 px, tall, also the empty refusals and warnings.
        diag = await cdp.js("['diag-playing', 'diag-refusals', 'diag-warnings'].map(id => {"
                            " const e = document.getElementById(id); return [e.getBoundingClientRect().height,"
                            " e.textContent]; })")
        check("the three lines under the diagram 16 px tall each, empty or not, what plays said on the first",
              len(diag) == 3 and all(abs(h - 16) < 0.5 for h, _ in diag) and diag[0][1].startswith("Playing: "),
              ", ".join(f"{h:.1f} px '{t}'" for h, t in diag))
        live = await cdp.js("document.querySelectorAll('#diagram line.live').length")
        # sources 3 and 5 and input 1: three row wires, two segments on each output bus, and input 1's line
        check("wires of what plays drawn in the accent colour (8 segments)", live == 8, f"{live}")
        # The top: the outputs' symbols centred on their buses, above the slim sum block, which sits above the first
        # row; the output device's lines left of the sum block.
        top = await cdp.js(TOP)
        off = max(abs(c - x) for c, x in zip(top["syms"], top["buses"])) if top["syms"] else 99
        check("two outputs' symbols, each centred on its bus (largest offset, px)",
              len(top["syms"]) == 2 and off <= 1.5, f"{len(top['syms'])} symbols, {off:.2f}")
        check("the symbols above the sum block, the sum block above the first row",
              top["symBottom"] <= top["sum"][1] and top["sum"][1] + top["sum"][3] < top["firstRow"],
              f"symbols end {top['symBottom']:.0f}, sum {top['sum'][1]:.0f}+{top['sum'][3]:.0f}, "
              f"row at {top['firstRow']:.0f}")
        check("the output device's lines end left of the sum block", top["devRight"] <= top["sum"][0],
              f"{top['devRight']:.0f} vs {top['sum'][0]:.0f}")
        # The sum strip spans only the buses: 16 px past the first and the last, its count being short.
        edge = max(abs(top["sum"][0] - (top["buses"][0] - 16)),
                   abs(top["sum"][0] + top["sum"][2] - (top["buses"][-1] + 16))) if top["buses"] else 99
        check("the sum strip spans only the buses, 16 px past the first and the last (largest offset, px)",
              edge <= 1.0, f"{edge:.2f}, strip {top['sum'][0]:.0f}+{top['sum'][2]:.0f}")
        # The layout (framework_plan.md, Sections 100.11 and 105): the diagram's panel across the page above the
        # preview, a separator between them, the settings and the measurements folded above the two plots, which stand
        # side by side, half the width each, the Snapshot button on the folds' line.
        lay2 = await cdp.js(PAGE_LAYOUT)
        inner = lay2["main"][4] - lay2["padL"] - lay2["padR"]
        check("the diagram's panel spans the page's width (panel width vs main's inner width, px)",
              abs(lay2["panel"][4] - inner) <= 1.0, f"{lay2['panel'][4]:.1f} vs {inner:.1f}")
        check("the panel at most 55 % of the page's height, scrolling the taller diagram",
              lay2["panel"][5] <= 0.55 * lay2["main"][5] + 1 and lay2["scrollH"] > lay2["clientH"],
              f"panel {lay2['panel'][5]:.0f} px of {lay2['main'][5]:.0f}, content {lay2['scrollH']} px")
        sep = lay2["seps"][0] if lay2["seps"] else None
        check("one separator across the page, 6 px, in the gap between the panel and the preview, and no other",
              len(lay2["seps"]) == 1 and lay2["vseps"] == 0 and abs(sep[5] - 6) < 0.5 and
              abs(sep[1] - lay2["panel"][3]) <= 0.5 and abs(sep[3] - lay2["settings"][1]) <= 0.5,
              f"{lay2['seps']}, panel bottom {lay2['panel'][3]:.1f}, settings top {lay2['settings'][1]:.1f}")
        plots = lay2["plots"]
        half = (lay2["row"][4] - lay2["gap"]) / 2
        check("Output in time and Output spectrum side by side under the folds, half the plots' row each (px)",
              lay2["heads"] == ["Output in time", "Output spectrum"] and abs(plots[0][1] - plots[1][1]) < 0.5 and
              plots[0][2] < plots[1][0] and all(abs(p[4] - half) <= 1.0 for p in plots) and
              abs(plots[1][2] - lay2["row"][2]) <= 0.5 and lay2["settings"][3] < lay2["row"][1] and lay2["side"] is None,
              f"plots {[round(p[4], 1) for p in plots]} of half {half:.1f}, row {lay2['row']}")
        check("the measurements' fold and the Snapshot button on the settings' line, right of it, folded",
              abs(lay2["meas"][1] - lay2["box"][1]) <= 1.0 and abs(lay2["snap"][1] - lay2["box"][1]) <= 6.0 and
              lay2["box"][2] < lay2["meas"][0] and lay2["meas"][2] < lay2["snap"][0] and lay2["settings"][5] < 50,
              f"settings {lay2['box']}, measurements {lay2['meas']}, snapshot {lay2['snap']}, panel {lay2['settings']}")
        check("each plot at least 170 px tall", all(p[5] >= 170 for p in plots), ", ".join(f"{p[5]:.0f}" for p in plots))
        # The modulation boxes (interfaces.md, Section 42.3): one per row but the FRA stimulus's, 20 px after the filter
        # box, as large; source 3's and input 1's lines.
        mods = await cdp.js(MOD_BOXES)
        place_ok = all(m["filter"] and abs(m["box"][0] - (m["filter"][0] + m["filter"][2] + 20)) <= 0.5 and
                       abs(m["box"][1] - m["filter"][1]) <= 0.5 and abs(m["box"][2] - 200) <= 0.5 and
                       abs(m["box"][3] - 70) <= 0.5 for m in mods)
        check("12 modulation boxes (every row but the FRA stimulus), each 200 x 70 px, 20 px right of its filter box",
              len(mods) == 12 and place_ok and not any(m["name"] == "FRA stimulus" for m in mods),
              f"{len(mods)} boxes")
        by = {m["name"]: m for m in mods}
        check("Source 3's box: 'AM 30 % · sine 10 Hz' over 'FM ±50 Hz · sine 5 Hz'",
              by.get("Source 3", {}).get("lines") == ["AM 30 % · sine 10 Hz", "FM ±50 Hz · sine 5 Hz"],
              str(by.get("Source 3", {}).get("lines")))
        check("Input 1's box: 'AM 50 %/FS · Input 2, raw' (and the FM index line empty)",
              by.get("Input 1", {}).get("lines") == ["AM 50 %/FS · Input 2, raw", ""], str(by.get("Input 1", {}).get("lines")))
        check("the other rows' boxes: 'No modulation'",
              all(m["lines"][0] == "No modulation" for m in mods if m["name"] not in ("Source 3", "Input 1")))
        await cdp.shot(out / "generator_1_page.png")
        await cdp.js("document.querySelector('#diagram button[aria-label=\"Input 1 settings\"]').click()")
        await asyncio.sleep(0.5)
        hid = await cdp.js("['d-kind', 'd-input', 'd-gain', 'd-ring'].map(id => document.getElementById(id)"
                           ".getClientRects().length === 0)")
        check("Input 1's settings: Kind and Input hidden, Gain and Signal shown", hid == [True, True, False, False],
              str(hid))
        await cdp.shot(out / "generator_1b_input_dialog.png")
        await cdp.js("document.getElementById('d-close').click()")
        await cdp.js("document.querySelector('#diagram button[aria-label=\"Source 3 settings\"]').click()")
        await asyncio.sleep(0.5)
        check("Settings of source 3 opens its dialog", await cdp.js("document.getElementById('src-dialog').open"))
        check("the dialog is not modal (the page behind it still takes clicks)",
              not await cdp.js("document.getElementById('src-dialog').matches(':modal')"))
        dl = await cdp.js("(function () { const r = document.getElementById('src-dialog').getBoundingClientRect(),"
                          " p = document.getElementById('diagram').getBoundingClientRect();"
                          " return [r.left - p.right, r.bottom <= innerHeight, r.top >= 0]; })()")
        check("the dialog sits right of the diagram, inside the window", dl[0] >= 0 and dl[1] and dl[2],
              f"gap {dl[0]:.0f} px")
        await cdp.shot(out / "generator_2_dialog.png")
        await cdp.js("document.getElementById('d-close').click()")
        # The modulation's dialog (genmod.js): opened from source 3's box, not modal, its fields filled, inside the
        # window and clear of the box it came from.
        await cdp.js("document.querySelector('#diagram .mod-box[aria-label=\"Source 3: modulation\"]').click()")
        await asyncio.sleep(0.5)
        gm = await cdp.js("(function () { const d = document.getElementById('gm-dialog'), r = d.getBoundingClientRect(),"
                          " b = document.querySelector('#diagram .mod-box[aria-label=\"Source 3: modulation\"]')"
                          ".getBoundingClientRect(), v = id => document.getElementById(id).value;"
                          " return {open: d.open, modal: d.matches(':modal'), title: document.getElementById('gm-title')"
                          ".textContent, rect: [r.left, r.top, r.right, r.bottom], box: [b.left, b.right],"
                          " fields: [v('gm-am-type'), v('gm-am-depth'), v('gm-am-unit'), v('gm-angle-type'),"
                          " v('gm-angle-depth'), v('gm-angle-unit')], index: document.getElementById('gm-angle-index')"
                          ".textContent, w: innerWidth, h: innerHeight}; })()")
        check("Source 3's modulation box opens its dialog, not modal, titled 'Modulation: Source 3'",
              gm["open"] and not gm["modal"] and gm["title"] == "Modulation: Source 3", f"{gm['title']}")
        check("its fields: AM 30 %, FM 50 Hz, the index 10 under the deviation",
              gm["fields"] == ["am", "30", "pct", "fm", "50", "hz"] and gm["index"] == "index Δf/f_m 10",
              f"{gm['fields']} {ascii(gm['index'])}")  # ascii: a Windows console may not print the delta
        r = gm["rect"]
        check("the dialog inside the window, clear of the box (right or left of it)",
              r[0] >= 0 and r[1] >= 0 and r[2] <= gm["w"] and r[3] <= gm["h"] and
              (r[0] >= gm["box"][1] or r[2] <= gm["box"][0]), f"{r}, box {gm['box']}")
        await cdp.shot(out / "generator_4_modulation_dialog.png")
        await cdp.js("document.getElementById('gm-close').click()")
        # The measurements unfolded: the table under its summary, the plots lower by the fold's growth, still side by side
        await cdp.js("document.getElementById('pv-meas-box').open = true")
        await asyncio.sleep(0.4)
        mo = await cdp.js(PAGE_LAYOUT)
        rows = await cdp.js("document.querySelectorAll('#pv-table tr').length")
        check("the measurements unfolded: the table's rows shown, the plots still side by side and at least 170 px tall",
              rows >= 6 and mo["meas"][5] > 100 and all(p[5] >= 170 for p in mo["plots"]) and
              abs(mo["plots"][0][1] - mo["plots"][1][1]) < 0.5,
              f"{rows} rows, fold {mo['meas'][5]:.0f} px, plots {[round(p[5]) for p in mo['plots']]} px tall")
        await cdp.shot(out / "generator_3b_measurements.png")
        await cdp.js("document.getElementById('pv-meas-box').open = false")
        await cdp.js("document.getElementById('pv-box').open = true")
        await asyncio.sleep(0.3)
        await cdp.shot(out / "generator_3_preview_settings.png")
        check("no JavaScript errors", not cdp.errors, "; ".join(cdp.errors))
        task.cancel()
        await ws.close()


async def serve_and_run(args, out):
    received = []
    runner = web.AppRunner(make_app(received))
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", args.port)
    await site.start()
    try:
        await run(args, out, received)
    finally:
        await runner.cleanup()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None, help="folder for the screenshots (default: a new temporary folder)")
    ap.add_argument("--port", type=int, default=8768)
    ap.add_argument("--cdp-port", type=int, default=9334)
    ap.add_argument("--width", type=int, default=1600)
    ap.add_argument("--height", type=int, default=1000)
    args = ap.parse_args()
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="scm-generator-"))
    out.mkdir(parents=True, exist_ok=True)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    print(f"screenshots in {out}")
    args.cdp_port = free_port(args.cdp_port)
    edge = subprocess.Popen([str(EDGE), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu", "--no-first-run",
                             "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={args.cdp_port}", f"--user-data-dir={profile}",
                             f"--window-size={args.width},{args.height}", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(serve_and_run(args, out))
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        time.sleep(0.5)
        stop_edge(profile)
        shutil.rmtree(profile, ignore_errors=True)
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
