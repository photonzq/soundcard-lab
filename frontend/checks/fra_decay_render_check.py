"""Renders the FRA page's decay views pop-up (fra_decay.js; interfaces.md, Section 13.10; framework_plan.md, Section
122) in a headless Microsoft Edge against a stand-in gateway, so that the pop-up can be looked at and what it sends and
saves checked. No engine is started and nothing is played.

The stand-in serves the real page files (frontend/web) and talks to the page over a WebSocket: a state with an input
and an output, then an impulse measurement (run 3) of a made-up room response with modes at 50, 54 and 58 Hz
(framework_plan.md, Figure 374), its samples at /fra/impulse/3, the gate's reply and the room results with a broadband
and a 63 Hz band. It answers the pop-up's decay requests with slices worked out here by the windows of Section 13.10
(the sliding window, the cumulative spectral decay and the burst decay), and refuses fewer than 2 slices as the gateway
does. Edge runs with a fresh temporary profile on ports of the check's own. The check picks the 63 Hz band, opens the
pop-up from the panel's Decay button and reads: the request of the Room case; the band line with the resolution; each
label of the form beside its own field; a drawing in the plot; the cursor's readout; the Speaker case's request (the
cumulative spectral decay); the burst decay's fields and request, the cursor's line emptied, its form's pairs; the band
line's count of the slices drawn where the plot cannot hold all 201; Save CSV's text in REW's conventions, its band line
without that count; the shared 3D drawing (wf3dview.js; framework_plan.md, Sections 181.4 to 181.6): on the processor
Automatic draws in 2D and Projection's Perspective is drawn oblique and said so, WebGL chosen in Settings' 3D drawing
draws the slices with the software renderer, the labels inside the plot area as page text, the perspective view with
its labels and the gimbal, the cursor reading nothing there, the camera turned by a drag and kept under the pop-up's own
key, Reset view, and the WebGL area given back when the pop-up closes and taken again when it opens; a refusal on the
message line. It saves a screenshot of each view and collects console errors and uncaught exceptions.

    python frontend/checks/fra_decay_render_check.py [--out DIR]"""
import argparse
import asyncio
import datetime
import json
import random
import shutil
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

WEB = FRONTEND / "web"
RATE = 48000
RUN = 3
FAILED = []


def check(name, ok, detail=""):
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}{': ' + detail if detail else ''}")


def made_up_impulse():
    """Figure 374's three modes (50, 54 and 58 Hz; T60 0.9, 0.15 and 0.8 s) after a direct sound, 2 s at 48 kHz."""
    t = np.arange(2 * RATE) / RATE
    h = np.zeros_like(t)
    h[0] = 1.0
    for f, t60, a in ((50.0, 0.9, 0.02), (54.0, 0.15, 0.03), (58.0, 0.8, 0.02)):
        h += a * np.exp(-3 * np.log(10) / t60 * t) * np.sin(2 * np.pi * f * t)
    return h.astype(np.float32)


IMPULSE = made_up_impulse()
PEAK = int(np.argmax(np.abs(IMPULSE)))


def grid(lo, hi, ppo):
    n = int(np.floor(ppo * np.log2(hi / lo) + 1e-9))
    return lo * 2.0 ** (np.arange(n + 1) / ppo)


def fourier_reply(m):
    """The sliding window and the cumulative spectral decay of Section 13.10: a Hann left side of the rise time ending
    at the delay, a Tukey 0.25 right side of the window after it (moved with the delay, or held where the first slice's
    ends), levels in dB smoothed over 1/N octave."""
    fs, p = RATE, PEAK
    nr, nright = round(m["rise_ms"] * fs / 1000), round(m["window_ms"] * fs / 1000)
    mt = max(1, round(0.25 * nright))
    nfft = 1 << int(np.ceil(np.log2(max(4 * (nr + nright), 16384))))
    f = grid(max(m["low_hz"], 1.0), min(m["high_hz"], 0.45 * fs), m["ppo"])
    half = 2.0 ** (0.5 / m["smoothing"]) if m["smoothing"] else 1.0
    csd = m["view"] == "csd"

    def right(j):
        w = np.ones_like(j, dtype=float)
        w[j >= nright] = 0.0
        k = j - (nright - mt)
        sel = (k >= 0) & (j < nright)
        w[sel] = 0.5 + 0.5 * np.cos(np.pi * (k[sel] + 0.5) / mt)
        w[j < 0] = 1.0
        return w

    delays, levels = [], []
    for k in range(m["slices"]):
        tau = m["range_ms"] * k / (m["slices"] - 1)
        ts = round(tau * fs / 1000)
        start, end = p + ts - nr, (p + nright if csd else p + ts + nright)
        i = np.arange(start, end)
        j = i - start
        w = np.where(j < nr, 0.5 - 0.5 * np.cos(np.pi * (j + 0.5) / nr), 1.0)
        w *= right(i - p) if csd else right(i - (p + ts))
        x = np.where((i >= 0) & (i < IMPULSE.size), IMPULSE[np.clip(i, 0, IMPULSE.size - 1)], 0.0) * w
        pw = np.abs(np.fft.rfft(x, nfft)) ** 2
        df = fs / nfft
        row = []
        for fr in f:
            kl, kh = int(np.ceil(fr / half / df)), min(int(np.floor(fr * half / df)), pw.size - 1)
            v = pw[kl:kh + 1].mean() if m["smoothing"] and kh >= kl else np.interp(fr / df, np.arange(pw.size), pw)
            row.append(round(10 * np.log10(v), 2) if v > 0 else None)
        delays.append(tau)
        levels.append(row)
    settings = {k: m[k] for k in ("low_hz", "high_hz", "rise_ms", "window_ms", "range_ms", "smoothing", "slices", "ppo")}
    return {"freq_hz": [round(x, 4) for x in f], "delays": delays, "delay_unit": "ms", "levels": levels,
            "settings": settings, "resolution_hz": fs / (nr + nright)}


def burst_reply(m):
    """The burst decay of Section 13.10: a Gaussian band of unit gain at each f, sigma_t f = sqrt(ln 2) / (pi (2^(b/2) -
    2^(-b/2))), its envelope normalised by the band's own peak, read n periods after the peak."""
    fs, p, b = RATE, PEAK, 1.0 / m["bandwidth"]
    c = np.sqrt(np.log(2)) / (np.pi * (2 ** (b / 2) - 2 ** (-b / 2)))
    f = grid(max(m["low_hz"], 10.0), min(m["high_hz"], 0.45 * fs * 2 ** (-b / 2)), m["ppo"])
    n = np.arange(m["slices"]) * m["periods"] / (m["slices"] - 1)
    nfft = 1 << int(np.ceil(np.log2(IMPULSE.size * 2)))
    X = np.fft.rfft(IMPULSE.astype(float), nfft)
    fb = np.arange(X.size) * fs / nfft
    levels = np.full((n.size, f.size), np.nan)
    for i, fr in enumerate(f):
        sf = fr / (2 * np.pi * c)
        g = np.exp(-(fb - fr) ** 2 / (2 * sf * sf))
        z = np.fft.ifft(np.concatenate([2 * X * g, np.zeros(nfft - X.size)]))[:IMPULSE.size + 100]
        peak = (2 * g.sum() - g[0] - g[-1]) / nfft
        q = p + n * fs / fr
        env = np.interp(q, np.arange(z.size), np.abs(z)) / peak
        levels[:, i] = 20 * np.log10(env)
    return {"freq_hz": [round(x, 4) for x in f], "delays": list(n), "delay_unit": "periods",
            "levels": [[round(v, 2) if np.isfinite(v) else None for v in row] for row in levels],
            "settings": {k: m[k] for k in ("low_hz", "high_hz", "bandwidth", "periods", "slices", "ppo")}}


def decay_reply(m):
    base = {"type": "fra_decay", "run": m.get("run"), "revision": m.get("revision"), "view": m.get("view")}
    if m.get("slices", 0) < 2:
        return dict(base, error="Take 2 to 401 slices.")
    body = burst_reply(m) if m["view"] == "burst" else fourier_reply(m)
    return dict(base, **body, peak_ms=PEAK * 1000 / RATE, note="")


def stream(direction):
    return {"direction": direction, "device": "Speakers (stand-in)" if direction == "output" else "Microphone (stand-in)",
            "state": "running", "share_mode": "shared", "wait_mode": "event", "rate": RATE, "channels": 2,
            "format": "float32", "buffer_frames": 480, "measured_rate_hz": RATE, "session": 1, "counters": {},
            "processing": {"mode": "shared", "raw_active": False}}


STATE = {"type": "state", "status": "running", "level": "ok", "engine": {"pid": 100}, "fra_available": True,
         "fra_phase": "idle", "input": stream("input"), "output": stream("output"), "filter": {"active": False},
         "fra_out": {"outputs": 1, "playing": False, "shared": {}}}
IMPULSE_MSG = {"type": "fra_impulse", "run": RUN, "first_frame": 0, "end_frame": int(IMPULSE.size), "peak_frame": PEAK,
               "sample_rate": RATE, "response": 0, "reference": -1, "output": 0, "excitation": 0, "level_dbfs": -20,
               "low_hz": 20.0, "high_hz": 20000.0, "sweep_s": 2.0, "tail_s": 1.0, "periods": 0, "level": "peak",
               "rms_dbfs": -23.0}


def gate_reply(m):
    f = [20.0, 100.0, 1000.0, 10000.0, 20000.0]
    return {"type": "fra_gate", "run": RUN, "revision": m.get("revision"), "start_ms": m.get("start_ms", -5),
            "end_ms": m.get("end_ms", 50), "taper_ms": 1, "gate_resolution_hz": 18.18, "method": "impulse",
            "excitation": 0, "sweep_s": 2, "at_peak": False, "output": 0, "response": 0, "reference": -1,
            "level_dbfs": -20, "sample_rate": RATE, "low_hz": 20, "high_hz": 20000,
            "rows": [f, [0.0] * 5, [0.0] * 5, [None] * 5, [None] * 5, [None] * 5]}


def band(label, centre, lo, hi):
    return {"label": label, "centre_hz": centre, "low_hz": lo, "high_hz": hi, "edt_s": 0.6, "t20_s": 0.7, "t30_s": 0.72,
            "r_edt": -0.99, "r_t20": -0.995, "r_t30": -0.997, "curvature_pct": 2.0, "c50_db": 1.0, "c80_db": 3.0,
            "d50": 0.5, "ts_ms": 60.0, "inr_db": 60.0, "crossing_ms": 900.0, "note": "",
            "decay_db": [0, -10, -20, -30, -40, -50]}


ROOM = {"type": "fra_room", "run": RUN, "sample_rate": RATE, "start_ms": 0.0, "end_ms": 1000.0, "decay_step_ms": 5.0,
        "bands": [band("broadband", 0, 20.0, 20000.0), band("63", 63.0957, 44.6684, 89.1251)], "message": ""}


def make_app(received, go):
    async def page(request):
        return web.FileResponse(WEB / "fra.html")

    async def impulse(request):
        return web.Response(body=IMPULSE.tobytes(), content_type="application/octet-stream")

    async def ws_handler(request):
        ws = web.WebSocketResponse(max_msg_size=64 * 1024 * 1024)
        await ws.prepare(request)
        await ws.send_str(json.dumps(STATE))

        async def measurement():
            await go.wait()
            await ws.send_str(json.dumps(IMPULSE_MSG))
            await asyncio.sleep(0.8)
            await ws.send_str(json.dumps(ROOM))

        task = asyncio.create_task(measurement())
        async for msg in ws:
            if msg.type != WSMsgType.TEXT:
                continue
            m = json.loads(msg.data)
            received.append(m)
            if m.get("type") == "fra" and m.get("action") == "gate":
                await ws.send_str(json.dumps(gate_reply(m)))
            elif m.get("type") == "fra" and m.get("action") == "decay":
                await ws.send_str(json.dumps(decay_reply(m)))
        task.cancel()
        return ws

    app = web.Application()
    app.router.add_get("/fra", page)
    app.router.add_get("/theme.css", lambda r: web.Response(text="", content_type="text/css"))
    app.router.add_get("/favicon.ico", lambda r: web.Response(status=204))
    app.router.add_get(f"/fra/impulse/{RUN}", impulse)
    app.router.add_get("/ws", ws_handler)
    app.router.add_static("/static/", WEB)
    return app


# The form's grid takes a label and its field per pair of columns: the children shown, in order, are label, field,
# label, field, and so on, each label's field the one right after it (a hidden field whose label stays shifts every
# later pair).
PAIRS_JS = ("(() => { const v = [...document.querySelector('#fra-decay-dialog .fra-decay-form').children]"
            ".filter(e => getComputedStyle(e).display !== 'none'); const bad = []; for (let i = 0; i < v.length; i += 2) "
            "{ const a = v[i], b = v[i + 1]; if (a.tagName !== 'LABEL' || !b || a.htmlFor !== b.id) "
            "bad.push((a.textContent || a.id) + ' / ' + (b ? b.id : 'none')); } "
            "return JSON.stringify({n: v.length, bad}); })()")


def last_decay(received):
    d = [m for m in received if m.get("type") == "fra" and m.get("action") == "decay"]
    return d[-1] if d else {}


async def run(args, out, received, go):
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
        for domain in ("Runtime", "Log", "Page"):
            await cdp.call(f"{domain}.enable")
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1000, deviceScaleFactor=1, mobile=False)
        await cdp.call("Page.navigate", url=f"http://127.0.0.1:{args.port}/fra")
        await asyncio.sleep(2.0)
        check("no JavaScript errors while the page loads", not cdp.errors, "; ".join(cdp.errors[:3]))
        await cdp.js("(() => { const s = document.getElementById('fra-method'); s.value = 'impulse'; "
                     "s.dispatchEvent(new Event('change')); return true; })()")
        go.set()
        await asyncio.sleep(2.5)
        shown = await cdp.js("!document.getElementById('fra-room-panel').hidden")
        check("the impulse measurement's Room acoustics panel shown", shown is True)
        await cdp.js("(() => { const s = document.getElementById('fra-room-band'); s.value = '63'; "
                     "s.dispatchEvent(new Event('change')); return true; })()")
        await cdp.js("document.getElementById('fra-room-decay-open').click(); true")
        await asyncio.sleep(1.5)
        opened = await cdp.js("document.getElementById('fra-decay-dialog').open && "
                              "!!document.querySelector('#fra-decay-dialog > h2.dlg-bar')")
        check("Decay… opens the pop-up, with its title bar", opened is True)
        m = last_decay(received)
        want = {"view": "window", "run": RUN, "rise_ms": 100, "window_ms": 500, "range_ms": 300, "slices": 51,
                "smoothing": 48, "ppo": 96}
        check("the Room case's request", all(m.get(k) == v for k, v in want.items()) and
              abs(m.get("low_hz", 0) - 44.6684) < 1e-3 and abs(m.get("high_hz", 0) - 89.1251) < 1e-3, json.dumps(m))
        band_line = await cdp.js("document.getElementById('fra-decay-band').textContent")
        check("the band line: the 63 Hz octave, its edges and the resolution",
              band_line == "63 Hz octave, 44.7 Hz to 89.1 Hz, resolution 1.67 Hz", band_line)
        pairs = json.loads(await cdp.js(PAIRS_JS))
        check("the sliding window's form: 10 labels, each beside its own field", pairs["n"] == 20 and not pairs["bad"],
              json.dumps(pairs))
        drawn = await cdp.js("(() => { const c = document.getElementById('fra-decay-plot'), x = c.getContext('2d'); "
                             "const d = x.getImageData(0, 0, c.width, c.height).data; const r0 = d[0], g0 = d[1], "
                             "b0 = d[2]; let n = 0; for (let i = 0; i < d.length; i += 4) if (Math.abs(d[i] - r0) + "
                             "Math.abs(d[i + 1] - g0) + Math.abs(d[i + 2] - b0) > 30) n++; return n; })()")
        check("slices drawn in the plot (pixels unlike the background, more than 5000)", drawn > 5000, str(drawn))
        await cdp.call("Page.bringToFront")
        await cdp.js("(() => { const c = document.getElementById('fra-decay-plot'), r = c.getBoundingClientRect(); "
                     "c.dispatchEvent(new PointerEvent('pointermove', {clientX: r.left + r.width * 0.45, "
                     "clientY: r.top + r.height * 0.75, bubbles: true})); return true; })()")
        cursor = await cdp.js("document.getElementById('fra-decay-cursor').textContent")
        check("the cursor's readout: a frequency, a delay and a level", "Hz" in cursor and " ms: " in cursor and
              "dB" in cursor, cursor)
        await shot(cdp, out / "fra_decay_1_room.png")
        # the Speaker case: the cumulative spectral decay
        await cdp.js("(() => { const s = document.getElementById('fra-decay-case'); s.value = 'speaker'; "
                     "s.dispatchEvent(new Event('change')); return true; })()")
        await asyncio.sleep(1.0)
        m = last_decay(received)
        want = {"view": "csd", "rise_ms": 1, "window_ms": 10, "range_ms": 9, "slices": 51}
        check("the Speaker case's request", all(m.get(k) == v for k, v in want.items()), json.dumps(m))
        # the burst decay: its own fields, its request
        await cdp.js("(() => { const s = document.getElementById('fra-decay-view'); s.value = 'burst'; "
                     "s.dispatchEvent(new Event('change')); return true; })()")
        await asyncio.sleep(2.0)
        fields = await cdp.js("JSON.stringify(['rise', 'window', 'range', 'smoothing', 'bandwidth', 'periods'].map(n => "
                              "document.getElementById('fra-decay-' + n).hidden))")
        check("the burst decay's fields shown, the window's hidden",
              json.loads(fields) == [True, True, True, True, False, False], fields)
        m = last_decay(received)
        want = {"view": "burst", "bandwidth": 3, "periods": 40, "slices": 201, "ppo": 48}
        check("the burst decay's request", all(m.get(k) == v for k, v in want.items()), json.dumps(m))
        cursor = await cdp.js("document.getElementById('fra-decay-cursor').textContent")
        check("the cursor's line emptied by the new slices", cursor == "", cursor)
        pairs = json.loads(await cdp.js(PAIRS_JS))
        check("the burst decay's form: 8 labels, each beside its own field", pairs["n"] == 16 and not pairs["bad"],
              json.dumps(pairs))
        # 201 slices are more than the plot's height holds at 2 px a step: every s-th drawn, s dividing 200 where
        # that still draws at least half as many as fit, and the band line says how many
        band_line = await cdp.js("document.getElementById('fra-decay-band').textContent")
        tail = band_line.rsplit("; ", 1)[-1]
        drawn_n = int(tail.split(" ")[0]) if tail.endswith(" of 201 slices drawn") else 0
        check("the band line says how many of the 201 slices are drawn, evenly spaced to the last",
              drawn_n >= 2 and 200 % (drawn_n - 1) == 0, band_line)
        await shot(cdp, out / "fra_decay_2_burst.png")
        # Save CSV in REW's conventions
        text = await cdp.js("(async () => { let blob = null; const keep = URL.createObjectURL; "
                            "URL.createObjectURL = b => { blob = b; return keep.call(URL, b); }; "
                            "document.getElementById('fra-decay-csv').click(); URL.createObjectURL = keep; "
                            "return blob ? await blob.text() : ''; })()")
        lines = text.split("\r\n")
        heads = [s for s in lines if s.startswith("* ")]
        data = [s for s in lines if s and not s.startswith("* ")]
        check("Save CSV: header lines begin with '* ', the last the columns' names",
              len(heads) >= 6 and heads[-1].startswith("* Freq(Hz), 0 periods, "), heads[-1] if heads else "")
        check("  its band line without the plot's drawn-slices note",
              any(s == "* Band: 63 Hz octave, 44.7 Hz to 89.1 Hz" for s in heads), "; ".join(heads[:4]))
        ok_rows = bool(data) and all(s[0].isdigit() for s in data) and ", " in data[0] and \
            len(data[0].split(", ")) == 1 + 201
        check("  its data lines begin with the frequency, a comma and a space between values, a level per slice",
              ok_rows, data[0][:60] if data else "")
        freqs = [float(s.split(", ")[0]) for s in data]
        check("  the frequencies rise", all(b > a for a, b in zip(freqs, freqs[1:])))
        # its written time as ISO 8601 and as Unix seconds after the title (interfaces.md, Section 37)
        times = dict(s[2:].split(": ", 1) for s in heads[1:3] if ": " in s)
        try:
            back = datetime.datetime.fromisoformat(times["written"]).timestamp()
            same = abs(back - float(times["written_unix"])) < 5e-4
        except (KeyError, ValueError):
            same = False
        check("  'written' and 'written_unix' after the title, the ISO text reading back as the Unix seconds",
              same, "; ".join(heads[1:3]))
        await check_drawing(cdp, out)
        # a refusal on the message line
        await cdp.js("(() => { const s = document.getElementById('fra-decay-slices'); s.value = '1'; "
                     "s.dispatchEvent(new Event('change')); return true; })()")
        await asyncio.sleep(1.0)
        msg = await cdp.js("(() => { const e = document.getElementById('fra-decay-msg'); "
                           "return e.textContent + '|' + e.className; })()")
        check("a refusal on the message line, in the error colour", msg == "Take 2 to 401 slices.|small msg-line status-error",
              msg)
        check("no JavaScript errors", not cdp.errors, "; ".join(cdp.errors[:3]))
        task.cancel()
        await ws.close()


# The shared 3D drawing (wf3dview.js; framework_plan.md, Sections 181.4 to 181.6) as the pop-up shows it: its plot
# (globalThis.ScmPlots, which capture.js reads too), whether WebGL draws its plot area, the message line, and the gimbal
# button and Reset view.
STATE_JS = ("(() => { const P = (globalThis.ScmPlots || []).find(p => p.canvas.id === 'fra-decay-plot'); "
            "const g = document.getElementById('fra-decay-gimbal'), r = document.getElementById('fra-decay-reset-view'); "
            "return JSON.stringify({gl: !!(P && P.glArea), open: document.getElementById('fra-decay-dialog').open, "
            "msg: document.getElementById('fra-decay-msg').textContent, gimbal: g.disabled, reset: r.disabled, "
            "pressed: g.getAttribute('aria-pressed')}); })()")
# The pixels unlike the plot area's background in its WebGL canvas, its last frame drawn again in this task first, as
# capture.js does (the canvas keeps no drawing buffer between frames); -1 where WebGL does not draw.
GL_PIXELS_JS = ("(() => { const P = (globalThis.ScmPlots || []).find(p => p.canvas.id === 'fra-decay-plot'); "
                "if (!P || !P.glArea) return -1; P.glArea.repaint(); const s = P.glArea.canvas, "
                "c = document.createElement('canvas'); c.width = s.width; c.height = s.height; "
                "const x = c.getContext('2d'); x.drawImage(s, 0, 0); "
                "const d = x.getImageData(0, 0, c.width, c.height).data, r0 = d[0], g0 = d[1], b0 = d[2]; let n = 0; "
                "for (let i = 0; i < d.length; i += 4) if (Math.abs(d[i] - r0) + Math.abs(d[i + 1] - g0) + "
                "Math.abs(d[i + 2] - b0) > 30) n++; return n; })()")
# The labels shown as page text over the plot area (wf3dview.js, labelAdd).
LABELS_JS = ("JSON.stringify([...document.querySelectorAll('#fra-decay-dialog .wf-label')].filter(e => !e.hidden)"
             ".map(e => e.textContent))")


async def set_projection(cdp, value):
    await cdp.js("(() => { const s = document.getElementById('fra-decay-projection'); "
                 f"s.value = '{value}'; s.dispatchEvent(new Event('change')); return true; }})()")
    await asyncio.sleep(0.5)


async def cursor_at(cdp, fx, fy):
    """The cursor's line after the pointer moves to (fx, fy) of the plot's box."""
    await cdp.js("(() => { const c = document.getElementById('fra-decay-plot'), r = c.getBoundingClientRect(); "
                 f"c.dispatchEvent(new PointerEvent('pointermove', {{clientX: r.left + r.width * {fx}, "
                 f"clientY: r.top + r.height * {fy}, bubbles: true}})); return true; }})()")
    return await cdp.js("document.getElementById('fra-decay-cursor').textContent")


async def check_drawing(cdp, out):
    """The pop-up drawn through the shared 3D view (wf3dview.js), the user's S1 and P1 (framework_plan.md, Section
    181.5): drawn on the processor (--disable-gpu) Automatic draws in 2D, Perspective drawn oblique and said so; WebGL
    chosen in Settings' 3D drawing (key wf), the software renderer draws the plot area, the slices and the labels as page
    text, the perspective view with the gimbal and Reset view enabled, its labels at their projected places, the cursor
    reading nothing there; the camera turned by a drag with the gimbal on and kept under the pop-up's own key, Reset view
    bringing back its start; closing the pop-up gives back the WebGL area and opening it takes it again."""
    print("the shared 3D drawing")
    await set_projection(cdp, "perspective")
    st = json.loads(await cdp.js(STATE_JS))
    check("drawn on the processor, Automatic: the 2D canvas draws, no WebGL plot area", st["open"] and not st["gl"],
          json.dumps(st))
    check("  Perspective chosen: drawn oblique, the message line says so, the gimbal and Reset view disabled",
          "Perspective needs the WebGL drawing" in st["msg"] and st["gimbal"] and st["reset"], json.dumps(st))
    reading = await cursor_at(cdp, 0.45, 0.75)
    check("  the cursor still reads, the slices being drawn oblique", " periods: " in reading, reading)
    await set_projection(cdp, "oblique")
    st = json.loads(await cdp.js(STATE_JS))
    check("  Oblique again: no note of the view on the message line", "Perspective" not in st["msg"], st["msg"])
    # WebGL chosen in Settings' 3D drawing: the software renderer draws, as WebGL accepts it
    await cdp.js("ScmDisplay.set({wf: 'webgl'}), true")
    await asyncio.sleep(1.0)
    st = json.loads(await cdp.js(STATE_JS))
    check("WebGL chosen in Settings' 3D drawing: the pop-up's plot area drawn by WebGL", st["gl"], json.dumps(st))
    px = await cdp.js(GL_PIXELS_JS)
    check("  the slices drawn by WebGL (pixels unlike the background, more than 5000)", px > 5000, str(px))
    labels = json.loads(await cdp.js(LABELS_JS))
    check("  the delays inside the plot area as page text (labels shown)", len(labels) > 0, json.dumps(labels))
    reading = await cursor_at(cdp, 0.45, 0.75)
    check("  the cursor reads in the oblique view drawn by WebGL", " periods: " in reading, reading)
    await shot(cdp, out / "fra_decay_3_webgl_oblique.png")
    await set_projection(cdp, "perspective")
    st = json.loads(await cdp.js(STATE_JS))
    check("Perspective by WebGL: the gimbal (off) and Reset view enabled, no note of the view",
          not st["gimbal"] and not st["reset"] and st["pressed"] == "false" and "Perspective" not in st["msg"],
          json.dumps(st))
    px = await cdp.js(GL_PIXELS_JS)
    check("  the stack drawn in perspective (pixels unlike the background, more than 5000)", px > 5000, str(px))
    labels = json.loads(await cdp.js(LABELS_JS))
    check("  its labels at their projected places as page text: the frequency unit, the level unit and the delays' "
          "unit", "Hz" in labels and "dB" in labels and any(t.endswith(" periods") for t in labels), json.dumps(labels))
    reading = await cursor_at(cdp, 0.45, 0.75)
    check("  the cursor reads nothing in the perspective view", reading == "", reading)
    await shot(cdp, out / "fra_decay_4_webgl_perspective.png")
    # the camera: the gimbal on, a drag 100 px across turns it by 40° (0.4° a pixel), kept under the pop-up's own key
    await cdp.js("document.getElementById('fra-decay-gimbal').click(), true")
    box = json.loads(await cdp.js("JSON.stringify(document.getElementById('fra-decay-plot').getBoundingClientRect())"))
    x0, y0 = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    await cdp.call("Input.dispatchMouseEvent", type="mouseMoved", x=x0, y=y0)
    await cdp.call("Input.dispatchMouseEvent", type="mousePressed", x=x0, y=y0, button="left", buttons=1, clickCount=1)
    await cdp.call("Input.dispatchMouseEvent", type="mouseMoved", x=x0 + 100, y=y0, button="left", buttons=1)
    await cdp.call("Input.dispatchMouseEvent", type="mouseReleased", x=x0 + 100, y=y0, button="left", buttons=0,
                   clickCount=1)
    await asyncio.sleep(0.3)
    kept = json.loads(await cdp.js("JSON.stringify([JSON.parse(localStorage.getItem('scm-decay-camera')), "
                                   "JSON.parse(localStorage.getItem('scm-wf-camera'))])"))
    check(f"the gimbal on: a drag 100 px across turns the camera from 30° to 70°, kept under scm-decay-camera "
          f"({kept[0]}), the 3D waterfall's camera left alone ({kept[1]})",
          kept[0] is not None and abs(kept[0]["az"] - 70) < 0.01 and kept[0]["el"] == 25 and kept[1] is None, json.dumps(kept))
    await shot(cdp, out / "fra_decay_5_webgl_turned.png")
    await cdp.js("document.getElementById('fra-decay-reset-view').click(), true")
    await asyncio.sleep(0.3)
    kept = json.loads(await cdp.js("localStorage.getItem('scm-decay-camera')"))
    check(f"  Reset view: the camera's start again, kept ({kept})", kept == {"az": 30, "el": 25, "zoom": 1}, json.dumps(kept))
    await cdp.js("document.getElementById('fra-decay-gimbal').click(), true")
    # closing gives back the WebGL area, opening takes it again
    await cdp.js("document.getElementById('fra-decay-close').click(), true")
    await asyncio.sleep(0.5)
    st = json.loads(await cdp.js(STATE_JS))
    check("closed: the pop-up's WebGL area given back", not st["open"] and not st["gl"], json.dumps(st))
    await cdp.js("document.getElementById('fra-room-decay-open').click(); true")
    await asyncio.sleep(1.5)
    st = json.loads(await cdp.js(STATE_JS))
    px = await cdp.js(GL_PIXELS_JS)
    check(f"  opened again: drawn by WebGL again, the stack drawn ({px} pixels)", st["open"] and st["gl"] and px > 5000,
          json.dumps(st))
    await set_projection(cdp, "oblique")
    await cdp.js("ScmDisplay.set({wf: 'auto'}), true")
    await asyncio.sleep(1.0)
    st = json.loads(await cdp.js(STATE_JS))
    check("Automatic again on the processor: the 2D canvas draws", st["open"] and not st["gl"], json.dumps(st))


async def shot(cdp, path):
    import base64
    box = json.loads(await cdp.js("JSON.stringify(document.getElementById('fra-decay-dialog').getBoundingClientRect())"))
    r = await cdp.call("Page.captureScreenshot", format="png",
                       clip={"x": box["x"] - 6, "y": box["y"] - 6, "width": box["width"] + 12,
                             "height": box["height"] + 12, "scale": 1})
    Path(path).write_bytes(base64.b64decode(r["data"]))
    print(f"  screenshot {path}")


async def serve_and_run(args, out):
    received, go = [], asyncio.Event()
    runner = web.AppRunner(make_app(received, go))
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", args.port).start()
    try:
        await run(args, out, received, go)
    finally:
        await runner.cleanup()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None, help="folder for the screenshots (default: a new temporary folder)")
    args = ap.parse_args()
    # ports of the check's own, so that another check's server or browser on fixed ports is never reached
    args.port = free_port(random.randint(20000, 29999))
    args.cdp_port = free_port(random.randint(30000, 39999))
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="scm-decay-"))
    out.mkdir(parents=True, exist_ok=True)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    print(f"screenshots in {out}")
    edge = subprocess.Popen([str(EDGE), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu", "--no-first-run",
                             "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={args.cdp_port}", f"--user-data-dir={profile}",
                             "--window-size=1600,1000", "about:blank"],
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
