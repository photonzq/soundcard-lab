"""Checks in a headless Microsoft Edge the SI prefixes typed into the frequency, linear-level, resistance, capacitance
and inductance number fields (units.js; interfaces.md, Section 9.17; framework_plan.md, Sections 174 and 174.7, Table
400), against a stand-in gateway. No engine is started and nothing is played.

The stand-in serves the real page files (frontend/web) at the gateway's routes and accepts each page's WebSocket at
/ws with a state of two inputs and two outputs, so that the Calibration page makes its rows; it keeps what the pages
send. Edge runs with a fresh temporary profile on ports of the check's own. It checks:
  - on each of the 14 pages, the number fields that carry data-si-prefix as the page is loaded are those of Table 400
    (by id, or the tuner's A4 field by data-f="ref"), every field the page's HTML has is among them, and no other
    number field carries it; the attribute's value is the power of ten of the field's unit (-12 for the Impedance
    page's C in pF, -9 for its L in nH, empty elsewhere); on the Generator page, a block of each kind made by FilterBlocks marks a field exactly
    when its label is in Hz, and the coefficients block's "Designed at (Hz)" is marked;
  - with keys pressed as a user presses them, in a marked field added to the main page: 1.5 then k reads 1500 and one
    input event; Enter then fires one change, and so does leaving the field by Tab; 2 with M, k, m, u and n reads 2e6,
    2e3, 2e-3, 2e-6 and 2e-9; 1.1 with m reads 0.0011 exactly; -5 with m reads -0.005; 1e3 with k reads 1e6; a held
    key (repeat) and Ctrl+k change nothing, nor do K (not a prefix) and k in an empty field; k in a field without the
    attribute changes nothing;
  - the fallback for a browser that fires no change after a script's write: after a conversion, focusout gives one
    change and a second focusout none, and none when the field was written again after the conversion;
  - paste: "1.5k" reads 1500 and the paste is taken, "2.2 u" reads 2.2e-6, while "42" and "1.5kHz" are left to the
    browser; SiPrefix.parse and SiPrefix.apply on edge cases;
  - where a marked field of a page takes focus as loaded and keeps it when typed into, 3 typed then k reads 3000 in
    that real field;
  - on the Generator page, the tone's frequency entered as 1.5 then k and committed sends a tone message with
    freq_hz 1500: the page's own compliance and command take the converted number;
  - on the Impedance page, 100 then n in R's capacitance (pF) reads 100000, 10 then u in its inductance (nH) 10000,
    4.7 then u in the standard's capacitance 4700000, a paste of "100n" there 100000, and R's capacitance 100 then n,
    committed, sends the settings message with r.c_pf 100000; R itself takes 4.7 then k as 4700;
  - no script error from units.js on any page.

    python frontend/checks/si_prefix_render_check.py"""
import asyncio
import json
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession, WSMsgType, web

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from page_render_check import EDGE, Cdp, free_port, stop_edge  # noqa: E402
from scm_client import programs  # noqa: E402

WEB = FRONTEND / "web"
FAILED = []

# Table 400: the page's route, its file, and its marked fields in the HTML
PAGES = [("/", "index.html", ["freq", "src-freq", "src-freq2", "band-lo", "band-hi", "m-flo", "m-fhi",
                              "tlevel", "thyst", "twlow", "twhigh", "src-value"]),
         ("/generator", "generator.html", ["t-freq", "d-freq", "d-freq2", "pv-level", "d-offset", "d-value",
                                           "d-volts", "t-volts"]),
         ("/fra", "fra.html", ["fra-low", "fra-high", "fra-trigger"]),
         ("/impedance", "impedance.html", ["imp-low", "imp-high", "imp-spot-f", "imp-input-ohm", "imp-r-ohm",
                                           "imp-std-ohm", "imp-ts-re", "imp-r-c", "imp-std-c", "imp-r-l",
                                           "imp-std-l"]),
         ("/sweeps", "sweeps.html", ["sw-fstart", "sw-fstop", "sw-stop-vrms", "sw-stop-w", "sw-stop-load",
                                     "sw-load"]),
         ("/lockin", "lockin.html", ["li-freq", "li-f-freq", "li-pf", "li-pbw", "li-rate", "li-c-sp", "li-c-min",
                                     "li-c-max", "li-pmin"]),
         ("/filters", "filters.html", ["f-highpass-corner", "f-lowpass-corner"]),
         ("/calibration", "calibration.html", ["cal-fcal"]),
         ("/waterfall", "waterfall.html", ["wf-xlo", "wf-xhi"]),
         ("/zoomspectrum", "zoomspectrum.html", ["zs-centre"]),
         ("/xy", "xy.html", ["xy-xlo", "xy-xhi", "xy-ylo", "xy-yhi"]),
         ("/meters", "meters.html", []),
         ("/correlation", "correlation.html", []),
         ("/files", "files.html", [])]
# The power of ten of a field's unit, the attribute's value (Section 174.7); every other marked field has an empty one
UNITS = {"imp-r-c": "-12", "imp-std-c": "-12", "imp-r-l": "-9", "imp-std-l": "-9"}
# Table 400's fields that scripts make: by id, or by data-f for the tuner's A4 field
SCRIPT_MADE = re.compile(r"^(gm-[a-z]+-(freq|band)|fra-fit-(lo|hi|scale)|cal-(in|out)-(v|vpp)-\d+|"
                         r"rec-(tlevel|thyst|twlow|twhigh)|[a-z0-9-]+-designed-at-hz|data-f=ref)$")


def check(name, ok, detail=""):
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}{': ' + detail if detail else ''}")


def stream(direction):
    return {"direction": direction, "device": "Speakers (stand-in)" if direction == "output" else "Microphone (stand-in)",
            "state": "running", "share_mode": "shared", "wait_mode": "event", "rate": 48000, "channels": 2,
            "format": "float32", "buffer_frames": 480, "measured_rate_hz": 48000, "session": 1, "counters": {},
            "processing": {"mode": "shared", "raw_active": False}}


STATE = {"type": "state", "status": "running", "level": "ok", "engine": {"pid": 100}, "fra_available": True,
         "fra_phase": "idle", "input": stream("input"), "output": stream("output"), "filter": {"active": False},
         "fra_out": {"outputs": 1, "playing": False, "shared": {}}}


def make_app(received):
    async def ws_handler(request):
        ws = web.WebSocketResponse(max_msg_size=64 * 1024 * 1024)
        await ws.prepare(request)
        await ws.send_str(json.dumps(STATE))
        async for msg in ws:
            if msg.type == WSMsgType.TEXT:
                try:
                    received.append(json.loads(msg.data))
                except ValueError:
                    pass
        return ws

    app = web.Application()
    for route, name, _ in PAGES:
        app.router.add_get(route, lambda r, n=name: web.FileResponse(WEB / n))
    app.router.add_get("/theme.css", lambda r: web.Response(text="", content_type="text/css"))
    app.router.add_get("/favicon.ico", lambda r: web.Response(status=204))
    app.router.add_get("/ws", ws_handler)
    app.router.add_static("/static/", WEB)
    return app


# Every number field on the page: its key (id, or data-f=...), whether it is marked, and whether it takes focus
FIELDS_JS = """(() => [...document.querySelectorAll('input[type=number]')].map(e => {
    const key = e.id || (e.dataset.f ? 'data-f=' + e.dataset.f : '(no id)');
    const before = document.activeElement;
    e.focus();
    const shown = document.activeElement === e;
    e.blur();
    if (before && before.focus) before.focus();
    return {key, marked: e.hasAttribute('data-si-prefix'), unit: e.getAttribute('data-si-prefix'), shown};
}))()"""

# The test fields on the main page: a marked one, one without the attribute, and a text field to leave them for
SETUP_JS = """(() => {
    for (const id of ['scm-si-a', 'scm-si-b', 'scm-si-c']) document.getElementById(id)?.remove();
    const box = document.createElement('div');
    box.style.cssText = 'position: fixed; left: 10px; top: 10px; z-index: 99999; background: white';
    box.innerHTML = '<input id="scm-si-a" type="number" step="any" data-si-prefix>' +
                    '<input id="scm-si-b" type="number" step="any"><input id="scm-si-c" type="text">';
    document.body.append(box);
    window.scmLog = [];
    for (const id of ['scm-si-a', 'scm-si-b'])
        for (const t of ['input', 'change'])
            document.getElementById(id).addEventListener(t, e => scmLog.push({id, t, v: e.target.value, trusted: e.isTrusted}));
    return true;
})()"""

KEYS = {"k": ("KeyK", 75, 0), "m": ("KeyM", 77, 0), "u": ("KeyU", 85, 0), "n": ("KeyN", 78, 0),
        "M": ("KeyM", 77, 8), "K": ("KeyK", 75, 8), "Enter": ("Enter", 13, 0), "Tab": ("Tab", 9, 0)}


async def key(cdp, name, modifiers=None, repeat=False):
    code, vk, mods = KEYS[name]
    if modifiers is not None:
        mods = modifiers
    text = {"Enter": "\r", "Tab": ""}.get(name, name)
    p = dict(key=name, code=code, windowsVirtualKeyCode=vk, modifiers=mods, autoRepeat=repeat)
    if text and not (mods & 2):
        await cdp.call("Input.dispatchKeyEvent", type="keyDown", text=text, **p)
    else:
        await cdp.call("Input.dispatchKeyEvent", type="rawKeyDown", **p)
    await cdp.call("Input.dispatchKeyEvent", type="keyUp", **p)


async def typed(cdp, fid, text, keep=False):
    """Empties the field (unless keep), focuses it and types text, as the keyboard would; the events logged start
    after the typing. Returns whether the field still has the focus."""
    await cdp.js(f"(() => {{ const e = document.getElementById({json.dumps(fid)}); if (!{json.dumps(keep)}) e.value = '';"
                 " e.focus(); return true; })()")
    if text:
        await cdp.call("Input.insertText", text=text)
    return await cdp.js(f"(() => {{ scmLog.length = 0; return document.activeElement === "
                        f"document.getElementById({json.dumps(fid)}); }})()")


async def value(cdp, fid):
    return await cdp.js(f"document.getElementById({json.dumps(fid)}).value")


async def log(cdp):
    return await cdp.js("scmLog.slice()")


async def behaviour(cdp):
    """The prefixes typed, committed and pasted, in the test fields on the main page."""
    await cdp.js(SETUP_JS)
    await typed(cdp, "scm-si-a", "1.5")
    await key(cdp, "k")
    v, lg = await value(cdp, "scm-si-a"), await log(cdp)
    check("1.5 then k reads 1500, one input event", v == "1500" and [e["t"] for e in lg] == ["input"], f"{v!r} {lg}")
    await key(cdp, "Enter")
    await asyncio.sleep(0.1)
    ch = [e for e in await log(cdp) if e["t"] == "change"]
    check("Enter then fires one change, with 1500", len(ch) == 1 and ch[0]["v"] == "1500", json.dumps(ch))
    await typed(cdp, "scm-si-a", "1.5")
    await key(cdp, "k")
    await key(cdp, "Tab")
    await asyncio.sleep(0.1)
    ch = [e for e in await log(cdp) if e["t"] == "change"]
    check("leaving the field by Tab fires one change, with 1500", len(ch) == 1 and ch[0]["v"] == "1500",
          json.dumps(ch))
    for p, want in (("M", 2e6), ("k", 2e3), ("m", 2e-3), ("u", 2e-6), ("n", 2e-9)):
        await typed(cdp, "scm-si-a", "2")
        await key(cdp, p)
        v = await value(cdp, "scm-si-a")
        check(f"2 then {p} reads {want:g}", v != "" and abs(float(v) - want) <= 1e-12 * want, repr(v))
    for text, p, want in (("1.1", "m", "0.0011"), ("-5", "m", "-0.005"), ("1e3", "k", "1000000")):
        await typed(cdp, "scm-si-a", text)
        await key(cdp, p)
        v = await value(cdp, "scm-si-a")
        check(f"{text} then {p} reads {want}", v == want, repr(v))
    for what, act in (("a held k (repeat)", lambda: key(cdp, "k", repeat=True)),
                      ("Ctrl+k", lambda: key(cdp, "k", modifiers=2)),
                      ("K, not a prefix", lambda: key(cdp, "K"))):
        await typed(cdp, "scm-si-a", "2")
        await act()
        v = await value(cdp, "scm-si-a")
        check(f"{what} leaves 2", v == "2", repr(v))
    await typed(cdp, "scm-si-a", "")
    await key(cdp, "k")
    v = await value(cdp, "scm-si-a")
    check("k in an empty field leaves it empty", v == "", repr(v))
    await typed(cdp, "scm-si-b", "2")
    await key(cdp, "k")
    v, lg = await value(cdp, "scm-si-b"), await log(cdp)
    check("k in a field without data-si-prefix leaves 2, no event", v == "2" and not lg, f"{v!r} {lg}")
    # the fallback: a browser that fires no change after a script's write gets one on focusout
    r = await cdp.js("""(() => {
        const e = document.getElementById('scm-si-a');
        e.value = '4'; scmLog.length = 0;
        e.dispatchEvent(new KeyboardEvent('keydown', {key: 'k', bubbles: true, cancelable: true}));
        e.dispatchEvent(new FocusEvent('focusout', {bubbles: true}));
        return new Promise(res => setTimeout(() => {
            const first = scmLog.filter(x => x.t === 'change').length;
            e.dispatchEvent(new FocusEvent('focusout', {bubbles: true}));
            setTimeout(() => res({v: e.value, first, second: scmLog.filter(x => x.t === 'change').length - first}), 20);
        }, 20));
    })()""")
    check("after a conversion, focusout without the browser's change gives one change, a second none",
          r["v"] == "4000" and r["first"] == 1 and r["second"] == 0, json.dumps(r))
    r = await cdp.js("""(() => {
        const e = document.getElementById('scm-si-a');
        e.value = '4'; scmLog.length = 0;
        e.dispatchEvent(new KeyboardEvent('keydown', {key: 'k', bubbles: true, cancelable: true}));
        e.value = '5';
        e.dispatchEvent(new FocusEvent('focusout', {bubbles: true}));
        return new Promise(res => setTimeout(() => res({v: e.value, changes: scmLog.filter(x => x.t === 'change').length}), 20));
    })()""")
    check("a field written again after the conversion (here by a script) gets no change from the fallback",
          r["v"] == "5" and r["changes"] == 0, json.dumps(r))
    # paste
    for text, taken, want in (("1.5k", True, "1500"), ("2.2 u", True, "0.0000022"), ("42", False, "7"),
                              ("1.5kHz", False, "7")):
        r = await cdp.js(f"""(() => {{
            const e = document.getElementById('scm-si-a');
            e.value = '7';
            const dt = new DataTransfer(); dt.setData('text/plain', {json.dumps(text)});
            const ev = new ClipboardEvent('paste', {{clipboardData: dt, bubbles: true, cancelable: true}});
            e.dispatchEvent(ev);
            return {{v: e.value, taken: ev.defaultPrevented}};
        }})()""")
        what = f"reads {want}, the paste taken" if taken else "left to the browser"
        check(f"paste of {text!r}: {what}", r["taken"] == taken and r["v"] == want, json.dumps(r))
    r = await cdp.js("""(() => ({
        a: SiPrefix.apply('1.5', 'k'), b: SiPrefix.apply('', 'k'), c: SiPrefix.apply('1.5', 'K'),
        d: SiPrefix.apply('.5', 'M'), e: SiPrefix.apply('1e-3', 'k'), f: SiPrefix.parse(' 3 M '),
        g: SiPrefix.parse('k'), h: SiPrefix.parse('1.5K'), i: SiPrefix.parse('1.5\\u00b5'), j: SiPrefix.parse('1,5k'),
        k: Object.keys(SiPrefix.POWERS).join(''), l: SiPrefix.apply('100', 'n', -12), m: SiPrefix.apply('10', 'u', -9),
        n: SiPrefix.apply('1', 'k', NaN), o: SiPrefix.parse('100n', -12),
        p: (() => { const e = document.createElement('input'); e.setAttribute('data-si-prefix', '-12');
                    const a = SiPrefix.unitOf(e); e.setAttribute('data-si-prefix', ''); const b = SiPrefix.unitOf(e);
                    e.setAttribute('data-si-prefix', 'pF'); return [a, b, SiPrefix.unitOf(e)]; })()}))()""")
    want = {"a": 1500, "b": None, "c": None, "d": 500000, "e": 1, "f": 3000000, "g": None, "h": None, "i": None,
            "j": None, "k": "Mkmun", "l": 100000, "m": 10000, "n": None, "o": 100000, "p": [-12, 0, None]}
    check("SiPrefix.apply and parse: 1.5 k, '' k, 1.5 K, .5 M, 1e-3 k, ' 3 M ', 'k', '1.5K', 1.5 and the micro sign, "
          "'1,5k'; the five; 100 n in pF, 10 u in nH, a unit not a number, '100n' in pF; unitOf -12, '' and 'pF'",
          r == want, json.dumps(r))


CONVERT_JS = """((id, text, key) => {
    const e = document.getElementById(id);
    e.value = text;
    e.dispatchEvent(new KeyboardEvent('keydown', {key, bubbles: true, cancelable: true}));
    return e.value;
})"""


async def impedance(cdp, received):
    """The capacitance and inductance fields in pF and nH, and a converted capacitance followed to its message."""
    for fid, text, key_, want in (("imp-r-c", "100", "n", "100000"), ("imp-r-l", "10", "u", "10000"),
                                  ("imp-std-c", "4.7", "u", "4700000"), ("imp-std-l", "2", "m", "2000000")):
        v = await cdp.js(f"{CONVERT_JS}({json.dumps(fid)}, {json.dumps(text)}, {json.dumps(key_)})")
        check(f"{fid} ({'pF' if fid.endswith('c') else 'nH'}): {text} then {key_} reads {want}", v == want, repr(v))
    r = await cdp.js("""(() => {
        const e = document.getElementById('imp-std-c');
        e.value = '7';
        const dt = new DataTransfer(); dt.setData('text/plain', '100n');
        const ev = new ClipboardEvent('paste', {clipboardData: dt, bubbles: true, cancelable: true});
        e.dispatchEvent(ev);
        return {v: e.value, taken: ev.defaultPrevented};
    })()""")
    check("imp-std-c: a paste of '100n' reads 100000 (pF)", r["v"] == "100000" and r["taken"], json.dumps(r))
    del received[:]
    await cdp.js("""(() => {
        const e = document.getElementById('imp-r-c');
        e.value = '100';
        e.dispatchEvent(new KeyboardEvent('keydown', {key: 'n', bubbles: true, cancelable: true}));
        e.dispatchEvent(new Event('change', {bubbles: true}));
        return e.value;
    })()""")
    await asyncio.sleep(0.5)
    sent = [m for m in received if m.get("type") == "impedance" and m.get("action") == "settings" and "r" in m]
    check("R's capacitance 100 then n, committed, sends r.c_pf 100000", bool(sent) and
          sent[-1]["r"].get("c_pf") == 100000, json.dumps(sent[-1:]))
    await cdp.js("(() => { window.scmLog = []; return true; })()")
    if await typed(cdp, "imp-r-ohm", "4.7"):
        await key(cdp, "k")
        v = await value(cdp, "imp-r-ohm")
        check("imp-r-ohm (ohm): 4.7 typed then k reads 4700", v == "4700", repr(v))
        await cdp.js("document.getElementById('imp-r-ohm').blur()")
    else:
        print("  ..   imp-r-ohm takes no focus as loaded; its conversion stands on the fields above")


async def run(args, received):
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
        typed_real = []
        for route, name, fields in PAGES:
            print(f"{route} ({name})")
            errors_before = len(cdp.errors)
            await cdp.call("Page.navigate", url=f"http://127.0.0.1:{args.port}{route}")
            await asyncio.sleep(2.5)
            await cdp.call("Page.bringToFront")
            loaded = await cdp.js("typeof SiPrefix === 'object'")
            check("units.js is loaded (SiPrefix)", loaded is True)
            got = await cdp.js(FIELDS_JS)
            marked = [f["key"] for f in got if f["marked"]]
            missing = [k for k in fields if k not in marked]
            check(f"the {len(fields)} fields of the HTML carry data-si-prefix", not missing, ", ".join(missing))
            stray = [k for k in marked if k not in fields and not SCRIPT_MADE.match(k)]
            check("no other number field carries it", not stray, ", ".join(stray))
            made = [k for k in marked if k not in fields]
            if made:
                print(f"  ..   marked by the page's scripts: {', '.join(made)}")
            unmarked_made = [f["key"] for f in got if not f["marked"] and SCRIPT_MADE.match(f["key"])]
            check("every field of Table 400 that the scripts made is marked", not unmarked_made,
                  ", ".join(unmarked_made))
            wrong_unit = [f"{f['key']}={f['unit']!r}" for f in got if f["marked"] and f["unit"] != UNITS.get(f["key"], "")]
            check("each marked field's unit power as Section 174.7 gives it", not wrong_unit, ", ".join(wrong_unit))
            shown = [f["key"] for f in got if f["marked"] and f["shown"] and f["key"] in fields]
            await cdp.js("(() => { window.scmLog = []; return true; })()")
            for fid in shown:
                # a field the page disables or hides once something is typed (the Filters page's corner of a side
                # that is off) loses the focus before the key: the next field is taken
                if not await typed(cdp, fid, "3"):
                    print(f"  ..   {fid}: lost the focus when typed into (the page's own rule); the next field is taken")
                    continue
                await key(cdp, "k")
                v = await value(cdp, fid)
                check(f"{fid}: 3 typed then k reads 3000", v == "3000", repr(v))
                await cdp.js(f"document.getElementById({json.dumps(fid)}).blur()")
                typed_real.append(fid)
                break
            if route == "/":
                await behaviour(cdp)
            if route == "/impedance":
                await impedance(cdp, received)
            if route == "/generator":
                r = await cdp.js("""(() => {
                    const c = document.createElement('div'); document.body.append(c);
                    const list = FilterBlocks.KINDS.map(k => FilterBlocks.create(k, {fs: 48000}));
                    FilterBlocks.make(c, {blocks: () => list, prefix: 'scm-fb'}).render();
                    const rows = [...c.querySelectorAll('input[type=number]')].map(e => {
                        const l = c.querySelector('label[for="' + e.id + '"]');
                        const text = l ? l.textContent : (e.getAttribute('aria-label') || '');
                        return {text, hz: /\\(Hz\\)/.test(text), marked: e.hasAttribute('data-si-prefix')};
                    });
                    c.remove();
                    return rows;
                })()""")
                wrong = [x["text"] for x in r if x["hz"] != x["marked"]]
                hz = [x["text"] for x in r if x["marked"]]
                check("filter blocks of every kind: a field is marked exactly when its label is in Hz",
                      bool(hz) and not wrong, f"marked: {hz}; wrong: {wrong}")
                check("the coefficients block's 'Designed at (Hz)' is among them",
                      any(t.startswith("Designed at") for t in hz), json.dumps(hz))
                del received[:]
                await cdp.js("""(() => {
                    const e = document.getElementById('t-freq');
                    e.value = '1.5';
                    e.dispatchEvent(new KeyboardEvent('keydown', {key: 'k', bubbles: true, cancelable: true}));
                    e.dispatchEvent(new Event('change', {bubbles: true}));
                    return e.value;
                })()""")
                await asyncio.sleep(0.5)
                tones = [m for m in received if m.get("type") == "tone" and "freq_hz" in m]
                check("the tone's frequency 1.5 then k, committed, sends a tone message with freq_hz 1500",
                      bool(tones) and tones[-1]["freq_hz"] == 1500, json.dumps(tones[-1:]))
            mine = [e for e in cdp.errors[errors_before:] if "units.js" in e or "SiPrefix" in e]
            other = len(cdp.errors) - errors_before - len(mine)
            check("no script error from units.js", not mine, "; ".join(mine[:2]))
            if other:
                print(f"  ..   {other} other console error(s) on this page against the stand-in, not this check's")
        check("real fields typed into as well (at least 3 pages)", len(typed_real) >= 3, ", ".join(typed_real))
        task.cancel()
        await ws.close()


async def serve_and_run(args):
    # a page's WebSocket reset as Edge leaves the page is no fault of the check: not printed as one
    loop = asyncio.get_running_loop()
    loop.set_exception_handler(lambda lp, ctx: None if isinstance(ctx.get("exception"), ConnectionResetError)
                               else lp.default_exception_handler(ctx))
    received = []
    runner = web.AppRunner(make_app(received))
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", args.port).start()
    try:
        await run(args, received)
    finally:
        await runner.cleanup()


def main():
    class Args:
        pass
    args = Args()
    # ports of the check's own, so that another check's server or browser on fixed ports is never reached
    args.port = free_port(random.randint(20000, 29999))
    args.cdp_port = free_port(random.randint(30000, 39999))
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    edge = subprocess.Popen([str(EDGE), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu", "--no-first-run",
                             "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={args.cdp_port}", f"--user-data-dir={profile}",
                             "--window-size=1600,1000", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(serve_and_run(args))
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
