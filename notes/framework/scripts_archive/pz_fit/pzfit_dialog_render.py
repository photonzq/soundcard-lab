"""The FRA page's curve-fit dialog rendered in a headless Microsoft Edge, to be looked at (framework_plan.md, Section
111.15). No engine and no gateway: a static server gives the page and its scripts from frontend/web, and the page's
WebSocket is a stand-in that keeps what the page sends and takes what the script delivers. The script puts response A
(gateway/checks/data/pzfit_reference.json, with each point's SNR) into the measurements' list with the fit the reference
made of it ("A, delay entered"), opens the dialog with Fit…, and shows the table in each of its three forms, then the fit
copied into table 1. Add to the list is then clicked twice, with A shown as measured and with A's 1k Norm switch on:
each new entry must take A's switch as it is shown. With --check-exe (the gateway's pzfit_check program) it then makes a fit as the page asks for one:
the dialog's delay entered as 0.25 ms, Fit clicked, the request the page sent answered by the gateway's own code
("pzfit_check --reply"), the reply delivered to the page, and the dialog and the plots shown with it; then roots are
knocked off by hand: Fixed Order 6/6 with Cancel pairs, the fit copied into table 1, its two extra zeros deleted there,
and Refine answered the same way. Last, the fit relative to the reference marked (Section 114): A times a known
response L is put into the list as the measurement H, with L marked Ref; the page must send H/L, which is A, so that the
gateway's fit is A's own; the overlay, drawn relative to L, must be the table's own response, and Add to the list must
add the table times L. L is then unmarked, and deleted. Then the fit of the data as shown (Section 115): A with its
1k Norm switch on, which divides the gain only, is fitted again; the data sent must be A's divided by its gain at 1 kHz,
the table A's roots with K divided so too, the overlay the table's own response; switched off, the status line must say
that the 1k Norm has changed and the overlay must follow A as measured. Last, the scripts (Section 116): the dialog's
Save .m and Save .py and the list's are clicked, the downloads caught, and the Python ones run: their data must be A
divided by its gain at 1 kHz, as shown, and their model the fit's, its response within the fit's deviation of the data.
Each view is saved as a PNG; the console's JavaScript errors are printed.

    python pzfit_dialog_render.py OUT_DIR [--check-exe PATH] [--width 1600 --height 1100]
"""
import argparse
import asyncio
import functools
import http.server
import json
import shutil
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from aiohttp import ClientSession

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
WEB = REPO / "frontend" / "web"
sys.path.insert(0, str(REPO / "frontend" / "checks"))
sys.path.insert(0, str(REPO / "frontend"))
import page_render_check as prc  # noqa: E402  (Cdp, free_port, stop_edge, EDGE)
from scm_client import programs  # noqa: E402


MISSING = []  # the paths the page asked for that the static server does not have


class Handler(http.server.SimpleHTTPRequestHandler):
    """/fra gives fra.html, /static/NAME the file NAME of frontend/web, /theme.css an empty sheet; the rest 404."""

    def do_GET(self):  # noqa: N802
        path = self.path.split("?")[0]
        if path in ("/fra", "/fra/"):
            self._send(WEB / "fra.html", "text/html; charset=utf-8")
        elif path.startswith("/static/") and (WEB / path[len("/static/"):]).is_file():
            name = path[len("/static/"):]
            kind = {"js": "text/javascript", "css": "text/css", "png": "image/png", "svg": "image/svg+xml",
                    "woff2": "font/woff2", "ttf": "font/ttf"}.get(name.rsplit(".", 1)[-1], "application/octet-stream")
            self._send(WEB / name, kind)
        elif path == "/theme.css":
            self._reply(b"", "text/css")
        else:
            MISSING.append(path)
            self.send_error(404)

    def _send(self, file, kind):
        self._reply(file.read_bytes(), kind)

    def _reply(self, body, kind):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def measurement_and_fit():
    """Response A as a stepped result's rows (frequency, gain dB, phase deg, ..., SNR in row 10) and the reference's
    fit of it with the delay entered, as the page keeps a fit with its entry."""
    import math
    ref = json.loads((REPO / "gateway" / "checks" / "data" / "pzfit_reference.json").read_text(encoding="utf-8"))
    c = ref["cases"]["A"]
    f, re, im, snr = c["f"], c["re"], c["im"], c["snr_db"]
    db = [20 * math.log10(math.hypot(a, b)) for a, b in zip(re, im)]
    deg = [math.degrees(math.atan2(b, a)) for a, b in zip(re, im)]
    nulls = [None] * len(f)
    rows = [f, db, deg, nulls, nulls, nulls, nulls, nulls, nulls, nulls, snr]
    result = {"type": "fra_result", "run": 1, "method": "stepped", "output": 0, "response": 1, "reference": -1,
              "normalized": False, "level_dbfs": -24, "settle_ms": 70, "dwell_ms": 240, "dwell_max_ms": 240,
              "offset_frames": 0, "sample_rate": 48000, "filtered": False, "rows": rows}
    e = next(x for x in ref["fits"] if x["name"] == "A, delay entered")["expect"]
    fit = {"gain": e["gain"], "delay": e["delay"], "poles": e["poles"], "zeros": e["zeros"],
           "pole_fixed": e["pole_fixed"], "zero_fixed": e["zero_fixed"], "why": e["why"],
           "steps": [[p, z, s] for (p, z), s in zip(e["steps"], e["scores"])], "cancelled": e["cancelled"],
           "free_poles": e["free_poles"], "free_zeros": e["free_zeros"], "chi2_nu": e["chi2_nu"], "score": e["score"],
           "es_db": e["es_db"], "ns_db": e["ns_db"], "points": e["points"], "region": [e["f_lo"], e["f_hi"]],
           "settings": None, "made_at": 0}
    return result, fit


# The page's WebSocket: open at once, keeping what the page sends in __sent; __deliver(m) hands it a message.
FAKE_SOCKET = """
(() => {
  window.__sent = [];
  class StandIn {
    constructor(url) { this.url = url; this.readyState = 1; this.listeners = {}; (window.__sockets ||= []).push(this);
                       setTimeout(() => this.fire("open", {}), 0); }
    addEventListener(t, fn) { (this.listeners[t] = this.listeners[t] || []).push(fn); }
    removeEventListener() {}
    send(m) { window.__sent.push(m); }
    close() {}
    fire(t, ev) { for (const fn of this.listeners[t] || []) fn(ev); if (this["on" + t]) this["on" + t](ev); }
  }
  StandIn.CONNECTING = 0; StandIn.OPEN = 1; StandIn.CLOSING = 2; StandIn.CLOSED = 3;
  window.WebSocket = StandIn;
  window.__deliver = m => { for (const s of window.__sockets || []) s.fire("message", {data: JSON.stringify(m)}); };
})();
"""


async def end_to_end(cdp, args, out):
    """The fit asked for from the page and answered by the gateway's code: the request's fields, the reply's table."""
    set_field = ("(id, v) => { const f = document.getElementById(id); f.value = v;"
                 " f.dispatchEvent(new Event('change')); }")
    await cdp.js(f"({set_field})('fra-fit-delay-mode', 'entered')")
    await cdp.js(f"({set_field})('fra-fit-delay', '0.25')")
    await cdp.js("window.__sent.length = 0; document.getElementById('fra-fit-go').click()")
    await asyncio.sleep(0.2)
    sent = [json.loads(m) for m in await cdp.js("window.__sent")]
    req = next((m for m in sent if m.get("action") == "fit"), None)
    if req is None:
        print("  FAIL the page sent no fit request")
        return
    s = req["settings"]
    print(f"  the request: {len(req['f'])} frequencies, {len(req['re'])} real and {len(req['im'])} imaginary parts, "
          f"{len(req['snr_db'] or [])} SNRs; settings mode {s['mode']}, delay_mode {s['delay_mode']}, "
          f"delay {s['delay']} s, region {s['f_lo']} to {s['f_hi']}")
    req_path, reply_path = out / "fit_request.json", out / "fit_reply.json"
    req_path.write_text(json.dumps(req), encoding="utf-8")
    t0 = time.perf_counter()
    subprocess.run([args.check_exe, "--reply", str(req_path), str(reply_path)], check=True)
    print(f"  the gateway's code answered in {time.perf_counter() - t0:.2f} s")
    reply = json.loads(reply_path.read_text(encoding="utf-8"))
    print(f"  the reply: ok {reply['ok']}, {reply.get('why')}, poles {reply.get('poles')}, zeros {reply.get('zeros')}, "
          f"K {reply.get('gain')}, chi2/nu {reply.get('chi2_nu')}")
    await cdp.js(f"window.__deliver({json.dumps(reply)})")
    await asyncio.sleep(0.5)
    print("  the status line: " + await cdp.js("document.getElementById('fra-fit-status').textContent"))
    await cdp.shot(out / "fit_dialog_end_to_end.png")
    await knock_off(cdp, args, out, set_field)


async def answer_last(cdp, args, out, tag):
    """The page's newest fit request answered by the gateway's code (pzfit_check --reply) and handed back."""
    sent = [json.loads(m) for m in await cdp.js("window.__sent")]
    req = next((m for m in reversed(sent) if m.get("action") == "fit"), None)
    if req is None:
        print(f"  FAIL the page sent no fit request ({tag})")
        return None, None
    req_path, reply_path = out / f"{tag}_request.json", out / f"{tag}_reply.json"
    req_path.write_text(json.dumps(req), encoding="utf-8")
    subprocess.run([args.check_exe, "--reply", str(req_path), str(reply_path)], check=True)
    reply = json.loads(reply_path.read_text(encoding="utf-8"))
    await cdp.js(f"window.__deliver({json.dumps(reply)})")
    await asyncio.sleep(0.5)
    return req, reply


async def knock_off(cdp, args, out, set_field):
    """Knocking roots off by hand: Fixed Order 6/6 with Cancel pairs keeps two extra zeros (a pair); the fit copied
    into table 1, every zero but the one near 0 Hz deleted there, and Refine fits the rest again."""
    await cdp.js(f"({set_field})('fra-fit-mode', 'fixed')")
    await cdp.js(f"({set_field})('fra-fit-poles', '6')")
    await cdp.js(f"({set_field})('fra-fit-zeros', '6')")
    await cdp.js("document.getElementById('fra-fit-pairs').click()")
    await asyncio.sleep(0.2)
    req, reply = await answer_last(cdp, args, out, "fixed66")
    if reply is None:
        return
    print(f"  Fixed Order 6/6 with Cancel pairs: {reply.get('free_poles')} poles, {reply.get('free_zeros')} zeros, "
          f"chi2/nu {reply.get('chi2_nu')}")
    await cdp.js("document.getElementById('fra-fit-copy1').click()")
    await asyncio.sleep(0.2)
    # the zeros come last in the table, ordered by modulus, a pair on one row: every zero row but the first (the zero
    # near 0 Hz) is deleted, the last first
    extra = len(reply.get("zeros", [])) - 1
    print(f"  the table's zero rows: {reply.get('zeros')}; deleting the last {extra}")
    for _ in range(extra):
        await cdp.js("(() => { const b = [...document.querySelectorAll('#fra-fit-table .fit-del')]; b.at(-1).click(); })()")
        await asyncio.sleep(0.2)
    await cdp.js("window.__sent.length = 0; document.getElementById('fra-fit-refine').click()")
    await asyncio.sleep(0.2)
    req, reply = await answer_last(cdp, args, out, "refine")
    if reply is None:
        return
    st = req.get("start") or {}
    print(f"  Refine's request: start with {len(st.get('poles', []))} poles and {len(st.get('zeros', []))} zeros listed "
          f"(pairs once), delay {st.get('delay')} s, settings mode {req['settings']['mode']}")
    print(f"  Refine's reply: {reply.get('why')}, {reply.get('free_poles')} poles, {reply.get('free_zeros')} zeros, "
          f"chi2/nu {reply.get('chi2_nu')}")
    print("  the status line: " + await cdp.js("document.getElementById('fra-fit-status').textContent"))
    print("  the table shown: " + await cdp.js("document.getElementById('fra-fit-which').value"))
    await cdp.shot(out / "fit_dialog_refine.png")


async def norm_share(cdp, out):
    """Add to the list takes the 1k Norm switch of the measurement it comes from, as that is shown (the user's request,
    framework_plan.md, Section 111.15): Add once with A shown as measured and once with A's switch on; each new entry's
    switch, whether the list shows it normalized, its gain at the point nearest 1 kHz and the table's message are read,
    and the first entry must keep its own state when A's changes. A's switch is set off again at the end."""
    src = await cdp.js("FraHistory.last().id")
    made = []
    for on in (False, True):
        if on:
            await cdp.js("document.getElementById('fra-hist-norm').click()")
            await asyncio.sleep(0.2)
        a_on = await cdp.js(f"FraHistory.normShown({src}, !!FraHistory.get({src}).result.normalized)")
        await cdp.js("document.getElementById('fra-fit-add').click()")
        await asyncio.sleep(0.3)
        new = await cdp.js("FraHistory.list()[0].id")
        made.append(new)
        state = await cdp.js(
            f"(() => {{ const e = FraHistory.get({new}); const r = shownResult(e); const f = r.rows[0];"
            " let k = 0; for (let i = 1; i < f.length; i++) if (Math.abs(Math.log(f[i] / 1000)) <"
            " Math.abs(Math.log(f[k] / 1000))) k = i;"
            " return {switch_on: FraHistory.normShown(e.id, !!e.result.normalized), shown_normalized: !!r.normalized,"
            " f_near: f[k], gain_near: r.rows[1][k], name: e.result.synthesized && e.result.synthesized.name,"
            " picked_last: FraHistory.last().id}; })()")
        note = await cdp.js("document.getElementById('fra-fit-table-note') ?"
                            " document.getElementById('fra-fit-table-note').textContent :"
                            " [...document.querySelectorAll('#fra-fit-dialog .msg-line')].map(p => p.textContent)"
                            ".find(t => t.startsWith('Added to the list')) || ''")
        print(f"  Add to the list with A's 1k Norm {'on' if a_on else 'off'}: the new entry's switch "
              f"{'on' if state['switch_on'] else 'off'}, shown normalized {state['shown_normalized']}, gain "
              f"{state['gain_near']:.4f} dB at {state['f_near']:.1f} Hz; A still picked last "
              f"{state['picked_last'] == src}; message: {note}")
    first = await cdp.js(f"FraHistory.normShown({made[0]}, false)")
    print(f"  the first entry's switch after A's changed: {'on' if first else 'off'}")
    await cdp.shot(out / "fit_add_norm.png")
    await cdp.js("document.getElementById('fra-hist-norm').click()")
    await asyncio.sleep(0.2)


def expanded(roots):
    """Roots listed as [re, im] in Hz, a pair once (im > 0), as the complex roots they stand for."""
    out = []
    for re, im in roots:
        out += [complex(re, im), complex(re, -im)] if im else [complex(re, 0)]
    return out


def response(t, f):
    """A table's response K prod(jf - z) / prod(jf - p) exp(-j 2 pi f T) at the frequencies f (Eq. 449)."""
    import cmath
    out = []
    for x in f:
        s, v = 1j * x, complex(t["gain"], 0)
        for z in expanded(t["zeros"]):
            v *= s - z
        for p in expanded(t["poles"]):
            v /= s - p
        out.append(v * cmath.exp(-2j * cmath.pi * x * (t.get("delay") or 0)))
    return out


def roots_words(roots):
    """Roots as their natural frequencies and Q, a real one as its value in Hz, in a few digits."""
    words = []
    for re, im in roots:
        f0 = (re * re + im * im) ** 0.5
        words.append(f"{f0:.5g} Hz Q {f0 / (-2 * re):.4g}" if im else f"{re:.5g} Hz (real)")
    return "; ".join(words)


async def relative_fit(cdp, args, out):
    """The fit relative to the reference marked (the user's request; framework_plan.md, Section 114). The
    measurement H is response A times a known L (a high-pass at 50 Hz and a low-pass of second order at 5 kHz, Q 0.8),
    at A's frequencies with A's SNR; L, with an SNR of 80 dB at each point, is marked Ref. The page must send H/L, which
    is A, so that the gateway's fit is A's own; the overlay, drawn relative to L, must be the table's own response (the
    two interpolations of L cancel); Add to the list must add the table times L. L is then unmarked, which the dialog
    must say, and deleted, after which there is no overlay and Add to the list refuses."""
    import cmath
    import math
    ref = json.loads((REPO / "gateway" / "checks" / "data" / "pzfit_reference.json").read_text(encoding="utf-8"))
    c = ref["cases"]["A"]
    f, snr = c["f"], c["snr_db"]
    a = [complex(x, y) for x, y in zip(c["re"], c["im"])]

    def l_of(x):
        s = 1j * x
        return s / (s + 50) * 5000 ** 2 / (s * s + s * 5000 / 0.8 + 5000 ** 2)
    lv = [l_of(x) for x in f]
    h = [x * y for x, y in zip(a, lv)]

    def result(run_no, vals, s):
        nulls = [None] * len(f)
        rows = [f, [20 * math.log10(abs(v)) for v in vals], [math.degrees(cmath.phase(v)) for v in vals],
                nulls, nulls, nulls, nulls, nulls, nulls, nulls, s]
        return {"type": "fra_result", "run": run_no, "method": "stepped", "output": 0, "response": 1, "reference": -1,
                "normalized": False, "level_dbfs": -24, "settle_ms": 70, "dwell_ms": 240, "dwell_max_ms": 240,
                "offset_frames": 0, "sample_rate": 48000, "filtered": False, "stored_only": True, "rows": rows}
    id_l = await cdp.js(f"FraHistory.addOwn('render:L', Date.now(), {json.dumps(result(2, lv, [80.0] * len(f)))},"
                        " true).id")
    id_h = await cdp.js(f"FraHistory.addOwn('render:H', Date.now(), {json.dumps(result(3, h, snr))}, false).id")
    await asyncio.sleep(0.3)
    no_l, no_h = await cdp.js(f"FraHistory.get({id_l}).no"), await cdp.js(f"FraHistory.get({id_h}).no")
    print(f"  H is #{no_h}, L is #{no_l}, marked Ref")
    print("  the of-line: " + await cdp.js("document.getElementById('fra-fit-of').textContent"))
    set_field = ("(id, v) => { const f = document.getElementById(id); f.value = v;"
                 " f.dispatchEvent(new Event('change')); }")
    for fid, v in (("fra-fit-mode", "max"), ("fra-fit-poles", "20"), ("fra-fit-zeros", "20"),
                   ("fra-fit-delay-mode", "entered"), ("fra-fit-delay", "0.25")):
        await cdp.js(f"({set_field})('{fid}', '{v}')")
    await cdp.js("window.__sent.length = 0; document.getElementById('fra-fit-go').click()")
    await asyncio.sleep(0.2)
    req, reply = await answer_last(cdp, args, out, "relative")
    if reply is None:
        return
    worst = max(abs(complex(x, y) - v) / abs(v) for x, y, v in zip(req["re"], req["im"], a))
    loss = max(s - q for s, q in zip(snr, req["snr_db"]))
    print(f"  the request: H/L against A, largest relative difference {worst:.2e}; each SNR at most {loss:.2e} dB "
          f"below A's (L's 80 dB adding its noise)")
    e = next(x for x in ref["fits"] if x["name"] == "A, delay entered")["expect"]
    print(f"  the fit: {reply.get('why')}, {reply.get('free_poles')} poles, {reply.get('free_zeros')} zeros, "
          f"chi2/nu {reply.get('chi2_nu')}, K {reply.get('gain')}, T {reply.get('delay')} s")
    print(f"    poles {roots_words(reply['poles'])}; zeros {roots_words(reply['zeros'])}")
    print(f"  A's own fit (the reference data): K {e['gain']}, T {e['delay']} s")
    print(f"    poles {roots_words(e['poles'])}; zeros {roots_words(e['zeros'])}")
    mine, theirs = response(reply, f), response(e, f)
    print("  the two fits' responses at A's frequencies: largest relative difference "
          f"{max(abs(x - y) / abs(y) for x, y in zip(mine, theirs)):.2e}")
    cancel = await cdp.js(
        "(() => { const own = fitUi.overlay(), shown = fitOverlay(FraHistory.last());"
        " if (!own || !shown) return null;"
        " const rel = relativeTo(shown.result, refCurve()); let n = 0, dDb = 0, dDeg = 0;"
        " own.result.rows[0].forEach((x, i) => { const p = own.result.rows[1][i], q = rel.db[i];"
        " if (p === null || q === null) return; n++; dDb = Math.max(dDb, Math.abs(p - q));"
        " const d = ((own.result.rows[2][i] - rel.deg[i]) % 360 + 540) % 360 - 180;"
        " dDeg = Math.max(dDeg, Math.abs(d)); }); return {n, dDb, dDeg}; })()")
    print(f"  the overlay drawn relative to L against the table's own response: {cancel}")
    await cdp.shot(out / "fit_relative.png")
    await cdp.js("document.getElementById('fra-fit-add').click()")
    await asyncio.sleep(0.3)
    added = await cdp.js(
        f"(() => {{ const e = FraHistory.list()[0], t = FraHistory.get({id_h}).fit, f = e.result.rows[0];"
        " const d = FraFit.math.dbDeg(FraFit.math.synth(t, f)), rel = relativeTo(e.result, refCurve());"
        f" const hRows = FraHistory.get({id_h}).result.rows; let dRel = 0, dH = 0;"
        " f.forEach((x, i) => { if (rel.db[i] !== null) dRel = Math.max(dRel, Math.abs(rel.db[i] - d.db[i]));"
        " if (e.result.rows[1][i] !== null) dH = Math.max(dH, Math.abs(e.result.rows[1][i] - hRows[1][i])); });"
        " return {name: e.result.synthesized.name, relative_to: e.result.synthesized.relative_to || null,"
        " dRel, dH}; })()")
    print(f"  Add to the list: {added['name']} (relative_to {added['relative_to']}); relative to L against the "
          f"table's own gain: {added['dRel']:.2e} dB at most; against H as measured: {added['dH']:.3g} dB at most")
    print("  the message: " + await cdp.js("document.getElementById('fra-fit-table-note').textContent"))
    await cdp.js(f"FraHistory.toggleRef({id_l})")
    await asyncio.sleep(0.3)
    print("  L unmarked: the of-line: " + await cdp.js("document.getElementById('fra-fit-of').textContent"))
    print("    the status line: " + await cdp.js("document.getElementById('fra-fit-status').textContent"))
    unmarked = await cdp.js(
        f"(() => {{ const o = fitOverlay(FraHistory.last()), h = FraHistory.get({id_h}).result.rows;"
        " if (!o) return null; let n = 0, d = 0; const f = o.result.rows[0];"
        " f.forEach((x, i) => { const v = interpLog(h[0], h[1], x); if (v === null || o.result.rows[1][i] === null)"
        " return; n++; d = Math.max(d, Math.abs(v - o.result.rows[1][i])); }); return {n, d}; })()")
    print(f"    the overlay (the table times L) against H as measured, H interpolated: {unmarked}")
    await cdp.shot(out / "fit_relative_unmarked.png")
    await cdp.js(f"FraHistory.toggleRef({id_l}); FraHistory.remove({id_l})")
    await asyncio.sleep(0.3)
    gone = await cdp.js("fitOverlay(FraHistory.last()) === null")
    caption = await cdp.js("(() => { const p = document.querySelector('#fra-fit-table p');"
                           " return p ? p.textContent : ''; })()")
    print(f"  L deleted: no overlay {gone}; the table's line: {caption}")
    print("    the status line: " + await cdp.js("document.getElementById('fra-fit-status').textContent"))
    await cdp.js("document.getElementById('fra-fit-add').click()")
    await asyncio.sleep(0.2)
    print("    Add to the list: " + await cdp.js("document.getElementById('fra-fit-table-note').textContent"))
    await cdp.shot(out / "fit_relative_ref_gone.png")


async def norm_fit(cdp, args, out):
    """The fit of the data as shown with the 1k Norm switch on (framework_plan.md, Section 115): response A picked last
    with no reference marked, its 1k Norm switch on, which divides the gain by its gain at 1 kHz and keeps the phase;
    the page must send A so divided, so that the gateway's fit has A's roots and its K divided by A's gain at 1 kHz;
    the overlay must be the table's own response over the data shown; with the switch off again, the status line must
    say that the 1k Norm has changed since and the overlay must follow A as measured, the switch's divisor added back."""
    import math
    ref = json.loads((REPO / "gateway" / "checks" / "data" / "pzfit_reference.json").read_text(encoding="utf-8"))
    c = ref["cases"]["A"]
    a = [complex(x, y) for x, y in zip(c["re"], c["im"])]
    id_a = await cdp.js("FraHistory.list().find(e => e.key === 'render:A').id")
    await cdp.js(f"(() => {{ if (FraHistory.ref()) FraHistory.toggleRef(FraHistory.ref().id);"
                 f" if (FraHistory.isShown({id_a})) FraHistory.toggle({id_a}); FraHistory.toggle({id_a}); }})()")
    await asyncio.sleep(0.3)
    if not await cdp.js(f"FraHistory.normShown({id_a}, false)"):
        await cdp.js("document.getElementById('fra-hist-norm').click()")
        await asyncio.sleep(0.3)
    print(f"  A picked last, 1k Norm on: {await cdp.js(f'FraHistory.normShown({id_a}, false)')}; the of-line: "
          + await cdp.js("document.getElementById('fra-fit-of').textContent"))
    await cdp.js("window.__sent.length = 0; document.getElementById('fra-fit-go').click()")
    await asyncio.sleep(0.2)
    req, reply = await answer_last(cdp, args, out, "norm_fit")
    if reply is None:
        return
    shown = await cdp.js(f"shownResult(FraHistory.get({id_a})).rows")
    k = min(range(len(c["f"])), key=lambda i: abs(math.log(c["f"][i] / 1000.0)))
    g1k = shown[1][k] - 20 * math.log10(abs(a[k]))  # the dB the switch shows A's gain at, less A's own
    worst = max(abs(abs(complex(x, y)) / abs(v) - 10 ** (g1k / 20)) for x, y, v in zip(req["re"], req["im"], a))
    ph = max(abs(math.remainder(math.atan2(y, x) - math.atan2(v.imag, v.real), 2 * math.pi))
             for x, y, v in zip(req["re"], req["im"], a))
    print(f"  the data sent: A's gain shown {g1k:.4f} dB from A's own, every point within {worst:.1e} of that ratio, "
          f"the phase as measured within {math.degrees(ph):.1e} deg")
    e = next(x for x in ref["fits"] if x["name"] == "A, delay entered")["expect"]
    print(f"  the fit: {reply.get('why')}, {reply.get('free_poles')} poles, {reply.get('free_zeros')} zeros, "
          f"chi2/nu {reply.get('chi2_nu')}, K {reply.get('gain')}, its ratio to A's own fit's K "
          f"{reply['gain'] / e['gain']:.6f} ({20 * math.log10(reply['gain'] / e['gain']):.4f} dB)")
    print(f"    poles {roots_words(reply['poles'])}; zeros {roots_words(reply['zeros'])}")
    print(f"  the fit kept: shown_db {await cdp.js(f'FraHistory.get({id_a}).fit.shown_db')}")
    over = ("(() => { const own = fitUi.overlay(), o = fitOverlay(FraHistory.last()); if (!own || !o) return null;"
            " let d = 0, p = 0; own.result.rows[0].forEach((x, i) => { const a = own.result.rows[1][i],"
            " b = o.result.rows[1][i]; if (a === null || b === null) return; d = Math.max(d, Math.abs(a - b));"
            " p = Math.max(p, Math.abs(((own.result.rows[2][i] - o.result.rows[2][i]) % 360 + 540) % 360 - 180)); });"
            " return {dDb: d, dDeg: p}; })()")
    print(f"  the overlay against the table's own response: {await cdp.js(over)}")
    await cdp.shot(out / "fit_norm_on.png")
    await cdp.js("document.getElementById('fra-hist-norm').click()")
    await asyncio.sleep(0.3)
    print("  1k Norm off: the status line: " + await cdp.js("document.getElementById('fra-fit-status').textContent"))
    follow = await cdp.js(
        f"(() => {{ const o = fitOverlay(FraHistory.last()), own = fitUi.overlay(), h = FraHistory.get({id_a}).result.rows;"
        " if (!o) return null; let n = 0, d = 0, s = 0; o.result.rows[0].forEach((x, i) => {"
        " const v = interpLog(h[0], h[1], x); if (v === null || o.result.rows[1][i] === null) return; n++;"
        " d = Math.max(d, Math.abs(v - o.result.rows[1][i]));"
        " s = Math.max(s, Math.abs(o.result.rows[1][i] - own.result.rows[1][i])); }); return {n, d, s}; })()")
    print(f"    the overlay against A as measured, A interpolated: {follow['d']:.3f} dB at most over {follow['n']} "
          f"points; raised above the table's own response by {follow['s']:.4f} dB")
    await cdp.js("document.getElementById('fra-hist-norm').click()")
    await asyncio.sleep(0.3)
    print("  1k Norm on again: the status line: " + await cdp.js("document.getElementById('fra-fit-status').textContent"))


async def export_scripts(cdp, args, out):
    """The dialog's and the list's Save .m and Save .py (framework_plan.md, Section 116), with A picked last, shown with
    its 1k Norm switch on and its fit made so (norm_fit): the browser's downloads go to OUT/downloads; each file's name,
    the dialog's line, and the Python scripts run here: their data against A divided by its gain at 1 kHz, their K_hz
    against the fit's, and their model's response against their data."""
    import cmath
    import math
    import runpy
    dl = out / "downloads"
    dl.mkdir(exist_ok=True)
    for old in dl.iterdir():
        old.unlink()
    await cdp.call("Page.setDownloadBehavior", behavior="allow", downloadPath=str(dl))
    fit_gain = await cdp.js("FraHistory.last().fit.gain")
    for bid in ("fra-fit-save-m", "fra-fit-save-py", "fra-hist-save-m", "fra-hist-save-py"):
        await cdp.js(f"document.getElementById('{bid}').click()")
        await asyncio.sleep(0.6)
        if bid == "fra-fit-save-m":
            print("  the dialog's line after Save .m: " + await cdp.js(
                "document.getElementById('fra-fit-table-note').textContent"))
    for _ in range(40):
        names = sorted(x.name for x in dl.iterdir() if not x.name.endswith(".crdownload"))
        if len(names) >= 4:
            break
        await asyncio.sleep(0.25)
    print(f"  downloads: {names}")
    ref = json.loads((REPO / "gateway" / "checks" / "data" / "pzfit_reference.json").read_text(encoding="utf-8"))
    c = ref["cases"]["A"]
    a = [complex(x, y) for x, y in zip(c["re"], c["im"])]
    for name in [n for n in names if n.endswith(".py")]:
        g = runpy.run_path(str(dl / name))
        h, hm = list(g["H"]), list(g["H_model"])
        k1k = min(range(len(c["f"])), key=lambda i: abs(math.log(c["f"][i] / 1000.0)))
        ratio = abs(h[k1k]) / abs(a[k1k])
        worst = max(abs(x / y / ratio - 1) for x, y in zip(h, a))
        dev = max(abs(20 * math.log10(abs(x) / abs(y))) for x, y in zip(hm, h))
        dph = max(abs(math.degrees(cmath.phase(x / y))) for x, y in zip(hm, h))
        print(f"  {name}: {len(h)} points, the data A times {ratio:.6f} ({20 * math.log10(ratio):.4f} dB) at every point "
              f"within {worst:.1e}; K_hz {g['K_hz']} against the fit's {fit_gain}; the model's response within "
              f"{dev:.3f} dB and {dph:.2f} deg of the data; the model object {type(g['model']).__name__}")
    for name in [n for n in names if n.endswith(".m")]:
        text = (dl / name).read_text(encoding="ascii")
        print(f"  {name}: {len(text.splitlines())} lines, ASCII, K_hz line: "
              f"{next(ln for ln in text.splitlines() if ln.startswith('K_hz'))}")


async def run(args, cdp_port, url, out):
    async with ClientSession() as http:
        for _ in range(100):
            try:
                async with http.get(f"http://127.0.0.1:{cdp_port}/json") as r:
                    targets = await r.json()
                page = next(t for t in targets if t["type"] == "page")
                break
            except Exception:
                await asyncio.sleep(0.1)
        async with http.ws_connect(page["webSocketDebuggerUrl"], max_msg_size=0) as ws:
            cdp = prc.Cdp(ws)
            pump = asyncio.create_task(cdp.pump())
            await cdp.call("Runtime.enable")
            await cdp.call("Log.enable")
            await cdp.call("Page.enable")
            await cdp.call("Page.addScriptToEvaluateOnNewDocument", source=FAKE_SOCKET)
            await cdp.call("Emulation.setDeviceMetricsOverride", width=args.width, height=args.height,
                           deviceScaleFactor=1, mobile=False)
            await cdp.call("Page.navigate", url=url)
            for _ in range(100):
                if await cdp.js("typeof FraHistory !== 'undefined' && document.readyState === 'complete'"):
                    break
                await asyncio.sleep(0.1)
            await asyncio.sleep(0.5)  # the history's store read
            result, fit = measurement_and_fit()
            await cdp.js(f"(() => {{ const e = FraHistory.addOwn('render:A', Date.now(), {json.dumps(result)}, false);"
                         f" FraHistory.setFit(e.id, {json.dumps(fit)}); return e.id; }})()")
            await cdp.js("document.getElementById('fra-hist-fit').click()")
            await asyncio.sleep(0.5)
            views = [("pz", "fit", "Pole-zero, the fit of #1"), ("residue", "fit", "Pole-residue"),
                     ("poly", "fit", "Polynomial")]
            for form, which, title in views:
                await cdp.js(f"(() => {{ const s = document.getElementById('fra-fit-form'); s.value = '{form}';"
                             f" s.dispatchEvent(new Event('change')); }})()")
                await asyncio.sleep(0.3)
                await cdp.shot(out / f"fit_dialog_{form}.png")
                print(f"  {title}")
            await cdp.js("(() => { const s = document.getElementById('fra-fit-form'); s.value = 'pz';"
                         " s.dispatchEvent(new Event('change'));"
                         " document.getElementById('fra-fit-copy1').click(); })()")
            await asyncio.sleep(0.3)
            await cdp.shot(out / "fit_dialog_table1.png")
            status = await cdp.js("document.getElementById('fra-fit-status').textContent")
            print(f"  the status line: {status}")
            await norm_share(cdp, out)
            if args.check_exe:
                await end_to_end(cdp, args, out)
                await relative_fit(cdp, args, out)
                await norm_fit(cdp, args, out)
                await export_scripts(cdp, args, out)
            errors = [e for e in cdp.errors if "WebSocket" not in e and "/ws" not in e and "ERR_CONNECTION" not in e]
            print(f"  console errors (the WebSocket's left out): {len(errors)}")
            for e in errors:
                print("    " + e)
            print(f"  paths the static server does not have: {sorted(set(MISSING))}")
            pump.cancel()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--check-exe", default="")
    ap.add_argument("--width", type=int, default=1600)
    ap.add_argument("--height", type=int, default=1100)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    port = prc.free_port(8796)
    server = socketserver.ThreadingTCPServer(("127.0.0.1", port), functools.partial(Handler))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    cdp_port = prc.free_port(9256)
    profile = Path(tempfile.mkdtemp(prefix="pzfit-render-"))
    edge = subprocess.Popen([str(prc.EDGE), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}",
                             f"--window-size={args.width},{args.height}", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(run(args, cdp_port, f"http://127.0.0.1:{port}/fra", out))
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        time.sleep(0.5)
        prc.stop_edge(profile)
        shutil.rmtree(profile, ignore_errors=True)
        server.shutdown()


if __name__ == "__main__":
    main()
