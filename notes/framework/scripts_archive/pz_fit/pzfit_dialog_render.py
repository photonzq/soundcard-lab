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
and Refine answered the same way. Each view is saved as a PNG; the console's JavaScript errors are printed.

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
