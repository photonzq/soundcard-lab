"""Live check of the import of FRD, CSV and ZMA files (plan Section 169) with a package's own engine, gateway and pages,
measuring the computer's built-in speaker into its microphone (no cable; the user agreed that the speaker sounds).

The package (by default %USERPROFILE%\\soundcard-build\\soundcardlab) is run as it is: its bin\\engine.exe (both
streams in shared mode, so other programs keep their devices) and its bin\\gateway.exe serving its own web folder on a
free local port; a headless Edge opens the pages and drives them as a user would, through their buttons and their file
inputs (a File put into the input's files with a DataTransfer, then its change event).

The FRA page:
  1. a stepped-sine run (100 Hz to 10 kHz, --points, at --dbfs, single channel, the page's defaults otherwise) and a
     swept-sine run, each a measurement of the list;
  2. Save of the stepped run (its CSV caught from the page's downloadFile) imported again: the same frequencies, gain
     and unwrapped phase as the measurement shows;
  3. the swept run written as an FRD file (frequency, dB, phase wrapped to +-180 degrees, 6 decimals) and imported:
     its gain and unwrapped phase against the measurement's within the file's digits;
  4. the swept run's gain alone (two columns): the page asks the gateway for the minimum phase, then adds the entry
     marked so, its phase finite at every point;
  5. the time response and the curve fit of an imported entry without an SNR: the gateway's replies arrive (ok), the
     fit with its points weighed by the floor alone;
  6. a file with a decimal comma refused on the note line;
the page's screenshot with the measurements and the imports shown.

The Impedance page:
  7. a ZMA file of a model loudspeaker (Re, fs, Qms, Qes, Le; the impedance of its electrical equivalent, 10 Hz to
     20 kHz) imported: the result bar, the result's run 0 and its points, the gateway's ZMA and CSV routes giving the
     file back, the T/S free-air capture's parameters against the model's;
  8. a file too large for a page message refused by the page, a file the gateway cannot read refused with its reason;
  9. where the input has two channels, a sweep of the device (speaker to microphone, so its impedance means nothing)
     replacing the imported file; otherwise Clear ending it;
the page's screenshot with the imported impedance.

Each check prints ok or FAIL with its value and reference. At the end Edge is closed, the gateway stopped and the
engine shut down with its command, if it is the one this check started. No engine may run before it starts.

    python import_live_check.py [--package DIR] [--dbfs -16] [--points 30] [--out DIR]
"""
import argparse
import asyncio
import json
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from aiohttp import ClientSession

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO / "frontend"))
sys.path.insert(0, str(REPO / "frontend" / "checks"))
from page_render_check import EDGE, stop_edge  # noqa: E402
from scm_client import programs  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402
from zoom_render_check import Cdp, free_port, open_page  # noqa: E402

FAILED = []


def check(name, ok, detail=""):
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}" + (f": {detail}" if detail else ""))


def check_close(name, value, reference, tol):
    err = abs(value - reference) if value is not None and reference is not None else math.inf
    check(name, err <= tol, f"value {value:.6g}, reference {reference:.6g}, error {err:.3g}, tolerance {tol:.3g}"
          if math.isfinite(err) else f"value {value}, reference {reference}")


async def wait_js(cdp, expr, timeout, what):
    t0 = time.monotonic()
    while True:
        v = await cdp.js(f"(() => {{ try {{ return {expr}; }} catch (_) {{ return null; }} }})()")
        if v:
            return v
        if time.monotonic() - t0 > timeout:
            raise TimeoutError(f"{what}: not within {timeout} s")
        await asyncio.sleep(0.25)


async def put_file(cdp, input_id, name, text_expr, button_id=None):
    """A file named `name` whose text is the page expression `text_expr`, chosen in the file input `input_id`, after a
    click on `button_id` as a user's (the browser's file chooser is intercepted, so that nothing waits on it)."""
    if button_id:
        await click(cdp, button_id)
        await asyncio.sleep(0.2)
    await cdp.js(f"""(() => {{ const f = new File([{text_expr}], {json.dumps(name)}, {{type: 'text/plain'}});
        const dt = new DataTransfer(); dt.items.add(f); const i = document.getElementById({json.dumps(input_id)});
        i.files = dt.files; i.dispatchEvent(new Event('change')); }})()""")


async def set_field(cdp, field_id, value):
    await cdp.js(f"""(() => {{ const e = document.getElementById({json.dumps(field_id)});
        e.value = {json.dumps(str(value))}; e.dispatchEvent(new Event('input', {{bubbles: true}}));
        e.dispatchEvent(new Event('change', {{bubbles: true}})); }})()""")


async def click(cdp, button_id):
    await cdp.js(f"document.getElementById({json.dumps(button_id)}).click()")


# ---- the FRA page ----------------------------------------------------------------------------------------------------

async def fra_run(cdp, method, timeout):
    """Runs one measurement with the page's Run button and returns the list entry's id once its result is complete."""
    n0 = await cdp.js("FraHistory.list().length")
    await set_field(cdp, "fra-method", method)
    await asyncio.sleep(1.0)  # the settings reach the gateway and come back in the state
    await wait_js(cdp, "!document.getElementById('fra-start').disabled", 20, "Run usable")
    await click(cdp, "fra-start")
    try:
        return await wait_js(cdp, f"""(() => {{ const e = FraHistory.last();
            return FraHistory.list().length > {n0} && e && (e.result.method || 'stepped') === {json.dumps(method)} &&
                !e.result.partial && e.result.run > 0 && status.phase === 'complete' ? e.id : null; }})()""",
                             timeout, f"the {method} run")
    except TimeoutError as e:
        state = await cdp.js("""JSON.stringify({status, message: el('message').textContent, n: FraHistory.list().length,
            last: FraHistory.last() && {run: FraHistory.last().result.run, method: FraHistory.last().result.method,
            partial: !!FraHistory.last().result.partial}, phase: deviceState && deviceState.fra_phase})""")
        raise TimeoutError(f"{e}; {state}")


CURVE = "(id => { const c = curveOf(shownResult(FraHistory.get(id))); return {f: c.f, db: c.db, deg: c.deg}; })"


async def curve(cdp, entry_id):
    return await cdp.js(f"{CURVE}({entry_id})")


async def import_fra(cdp, name, text_expr, timeout=20):
    n0 = await cdp.js("FraHistory.list().length")
    await put_file(cdp, "fra-hist-import-file", name, text_expr, "fra-hist-import")
    await wait_js(cdp, f"FraHistory.list().length > {n0} || (el('history-note').textContent || '').startsWith('Not')",
                  timeout, f"the import of {name}")
    note = await cdp.js("el('history-note').textContent")
    added = await cdp.js(f"FraHistory.list().length > {n0} ? FraHistory.last().id : null")
    return added, note


def turns_diff(a, b):
    """The largest difference of two phases (deg) less whole turns, and the turns: an import unwraps from its first
    point, the page's curve of a measurement from its own anchor (1 kHz for a phase divided there)."""
    d = np.asarray(a, float) - np.asarray(b, float)
    if d.size == 0 or np.asarray(a).shape != np.asarray(b).shape:
        return math.inf, []
    t = np.round(d / 360.0)
    return float(np.max(np.abs(d - 360.0 * t))), sorted(set(int(x) for x in t))


def max_diff(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return float(np.max(np.abs(a - b))) if a.shape == b.shape and a.size else math.inf


async def fra_part(cdp, base, args, out):
    await open_page(cdp, base, "/fra", "document.readyState === 'complete' && deviceState && "
                    "deviceState.input?.state === 'running' && deviceState.output?.state === 'running' && "
                    "FraHistory.persistent !== undefined")
    dev = await cdp.js("({in: deviceState.input.device, out: deviceState.output.device, "
                       "rate: deviceState.input.rate, ch: deviceState.input.channels})")
    print(f"  devices: {dev['out']} -> {dev['in']}, {dev['rate']} Hz, {dev['ch']} input channels")
    await set_field(cdp, "fra-mode", "single")
    await set_field(cdp, "fra-low", 100)
    await set_field(cdp, "fra-high", 10000)
    await set_field(cdp, "fra-points", args.points)
    await set_field(cdp, "fra-level", args.dbfs)

    print("1. a stepped-sine run and a swept-sine run, speaker to microphone")
    stepped = await fra_run(cdp, "stepped", 180)
    s = await curve(cdp, stepped)
    total = await cdp.js("status.total")  # --points, and the 1 kHz point a normalized run adds where it lacks one
    check("the stepped run is in the list with its points", len(s["f"]) == total and total >= args.points,
          f"{len(s['f'])} points, the run's {total}")
    swept = await fra_run(cdp, "impulse", 120)
    w = await curve(cdp, swept)
    check("the swept run is in the list, dense", len(w["f"]) > 200, f"{len(w['f'])} points")
    level = await cdp.js(f"(() => {{ const c = curveOf(shownResult(FraHistory.get({stepped}))); "
                         "const k = c.f.findIndex(x => x >= 1000); return c.db[k]; })()")
    print(f"  the stepped run's gain near 1 kHz: {level} dB (normalized runs read 0 there)")

    print("2. Save of the stepped run imported again")
    await cdp.js("window.__saved = null; downloadFile = (url, name) => fetch(url).then(r => r.text())"
                 ".then(t => { window.__saved = {name, t}; });")
    await cdp.js(f"FraHistory.pick({stepped}); displayResult();")
    await click(cdp, "fra-hist-save")
    saved = await wait_js(cdp, "window.__saved", 10, "Save's CSV")
    header = [ln for ln in saved["t"].splitlines() if not ln.startswith("#")][0]
    print(f"  {saved['name']}: header {header}")
    i1, note = await import_fra(cdp, saved["name"], json.dumps(saved["t"]))
    check("Save's CSV imported", i1 is not None, note)
    if i1 is not None:
        c1 = await curve(cdp, i1)
        check("  the same frequencies", max_diff(c1["f"], s["f"]) == 0.0, f"{len(c1['f'])} points")
        check("  the same gain (dB)", max_diff(c1["db"], s["db"]) < 1e-9,
              f"max difference {max_diff(c1['db'], s['db']):.3g}")
        res, turns = turns_diff(c1["deg"], s["deg"])
        check("  the same phase, up to whole turns (deg)", res < 1e-9, f"max difference {res:.3g}, turns {turns}")
        fmt = await cdp.js(f"FraHistory.get({i1}).result.imported.format")
        check("  read as this page's CSV", fmt == "this page's CSV", fmt)

    print("3. the swept run as an FRD file")
    wrapped = [((d + 180.0) % 360.0) - 180.0 for d in w["deg"]]
    frd = "* the swept run, speaker to microphone\n* Freq(Hz) SPL(dB) Phase(degrees)\n" + "".join(
        f"{f:.6f} {db:.6f} {p:.6f}\n" for f, db, p in zip(w["f"], w["db"], wrapped) if db is not None and p is not None)
    i2, note = await import_fra(cdp, "swept.frd", json.dumps(frd))
    check("the FRD file imported", i2 is not None, note)
    if i2 is not None:
        c2 = await curve(cdp, i2)
        dd = max_diff(c2["db"], [x for x, p in zip(w["db"], w["deg"]) if x is not None and p is not None])
        check("  its gain within the file's digits (dB)", dd < 1e-5, f"max difference {dd:.3g}")
        # the unwrapped phase may differ from the measurement's by whole turns where the file's own unwrapping starts
        # from another point; the difference must be a multiple of 360 degrees within the file's digits
        res, turns = turns_diff(c2["deg"], [p for x, p in zip(w["db"], w["deg"]) if x is not None and p is not None])
        check("  its phase within the file's digits, up to whole turns (deg)", res < 1e-5,
              f"max difference {res:.3g}, turns {turns}")

    print("4. the swept run's gain alone: the minimum phase from the gateway")
    mag = "frequency_hz,gain\n" + "".join(f"{f!r},{db!r}\n" for f, db in zip(w["f"], w["db"]) if db is not None)
    i3, note = await import_fra(cdp, "swept-gain.csv", json.dumps(mag), timeout=30)
    check("the gain alone imported with its minimum phase", i3 is not None and "minimum phase" in note, note)
    if i3 is not None:
        c3 = await curve(cdp, i3)
        check("  its phase finite at every point", all(x is not None and math.isfinite(x) for x in c3["deg"]),
              f"{len(c3['deg'])} points")
        mp = await cdp.js(f"FraHistory.get({i3}).result.imported.min_phase")
        check("  marked as the minimum phase", mp is True, str(mp))

    print("5. the SNR kept from this page's CSV; the time response and the curve fit of an import without one")
    if i1 is not None:
        same = await cdp.js(f"""(() => {{ const a = snrValues(FraHistory.get({i1}).result),
            b = snrValues(FraHistory.get({stepped}).result); return Array.isArray(a) && Array.isArray(b) &&
            a.length === b.length && a.every((v, k) => v === b[k] || (v === null && !Number.isFinite(b[k]))); }})()""")
        check("the re-imported CSV keeps the run's SNR", same is True, str(same))
    if i2 is not None:
        await cdp.js(f"timeCache.clear(); FraHistory.pick({i2}); displayResult();")
        await wait_js(cdp, "[...timeCache.values()].some(v => v && v.ok)", 30, "the time response of the FRD import")
        check("the FRD import's time response came from the gateway (ok)", True)
        snr = await cdp.js("(() => { const m = fitMeasurement(); "
                           "return m && (!m.snr || m.snr.every(v => v === null)); })()")
        check("  its fit's data has no SNR", snr is True, str(snr))
        await click(cdp, "fra-hist-fit")
        await asyncio.sleep(0.5)
        await click(cdp, "fra-fit-go")
        fit = await wait_js(cdp, f"FraHistory.get({i2}).fit || null", 180, "the fit")
        status_text = await cdp.js("document.getElementById('fra-fit-status').textContent")
        check("  the fit came without an SNR, its points weighed by the floor", fit is not None,
              f"{len(fit.get('poles') or [])} poles, {len(fit.get('zeros') or [])} zeros; {status_text}")
        await click(cdp, "fra-fit-close")

    print("6. a file with a decimal comma")
    _, note = await import_fra(cdp, "comma.txt", json.dumps("100,5 1,0 2,0\n200 1 2\n"))
    check("refused with its reason", note == "Not imported: comma.txt: line 1 writes a decimal comma: the reader "
          "takes a decimal point", note)
    await cdp.js("document.getElementById('fra-history-list').click()")

    # the measurements and the imports shown together
    for eid in (stepped, swept, i1, i2, i3):
        if eid is not None:
            await cdp.js(f"FraHistory.isShown({eid}) || FraHistory.toggle({eid})")
    await cdp.frames(3)
    await cdp.shot(out / "fra-imports.png")
    check("no JavaScript errors on the FRA page", not cdp.exceptions, "; ".join(cdp.exceptions[:3]))


# ---- the Impedance page ----------------------------------------------------------------------------------------------

MODEL = {"re": 6.0, "fs": 48.0, "qms": 3.5, "qes": 0.45, "le": 0.5e-3}


def model_z(f):
    m = MODEL
    res = m["re"] * m["qms"] / m["qes"]
    zmot = res / (1 + 1j * m["qms"] * (f / m["fs"] - m["fs"] / f))
    return m["re"] + 1j * 2 * np.pi * f * m["le"] + zmot


def zma_text():
    f = np.geomspace(10.0, 20000.0, 300)
    z = model_z(f)
    return "".join(f"{a:.6g} {b:.9g} {c:.6g}\r\n" for a, b, c in zip(f, np.abs(z), np.degrees(np.angle(z)))), f, z


async def impedance_part(cdp, base, http, out):
    await open_page(cdp, base, "/impedance", "document.readyState === 'complete' && imp && deviceState")
    text, f, z = zma_text()

    print("7. a ZMA file of a model loudspeaker")
    await put_file(cdp, "imp-zma-file", "model-driver.zma", json.dumps(text), "imp-zma-import")
    await wait_js(cdp, "result && result.imported", 15, "the imported result")
    r = await cdp.js("({run: result.run, n: result.f.length, name: result.imported.name, bar: "
                     "document.getElementById('imp-result-info').textContent, "
                     "msg: document.getElementById('imp-message').textContent})")
    check("the result names the file, run 0, 300 points",
          r["name"] == "model-driver.zma" and r["run"] == 0 and r["n"] == 300, json.dumps(r))
    check("  the result bar says so", r["bar"].startswith("Imported from model-driver.zma at "), r["bar"])
    zma = await (await http.get(f"{base}/impedance/result.zma")).text()
    rows = np.array([[float(x) for x in ln.split()] for ln in zma.strip().splitlines()])
    back = rows[:, 1] * np.exp(1j * np.radians(rows[:, 2]))
    check("  Save ZMA gives the file back (|Z| relative, 9 and 6 digits)",
          rows.shape == (300, 3) and float(np.max(np.abs(back - z) / np.abs(z))) < 2e-5,
          f"{rows.shape}, max relative difference {float(np.max(np.abs(back - z) / np.abs(z))):.3g}")
    csv = await (await http.get(f"{base}/impedance/result.csv")).text()
    first = csv.splitlines()[0]
    check("  the CSV's first line names the file", first.startswith("# impedance imported from model-driver.zma"),
          first)

    await cdp.js("document.getElementById('imp-ts-details') && (document.getElementById('imp-ts-details').open = true)")
    await click(cdp, "imp-ts-cap-free")
    ts = await wait_js(cdp, "ts && ts.result && ts.result.ok ? ts.result : null", 30, "the T/S parameters")
    for key, name, ref, rel in (("re_ohm", "Re (ohm)", MODEL["re"], 0.02), ("fs_hz", "fs (Hz)", MODEL["fs"], 0.02),
                                ("qms", "Qms", MODEL["qms"], 0.03), ("qes", "Qes", MODEL["qes"], 0.03),
                                ("qts", "Qts", MODEL["qms"] * MODEL["qes"] / (MODEL["qms"] + MODEL["qes"]), 0.03)):
        check_close(f"  T/S of the imported file: {name}", ts.get(key), ref, rel * ref)
    free = await cdp.js("ts.free && ts.free.imported")
    check("  the free-air capture names the file", free == "model-driver.zma", str(free))
    await cdp.frames(3)
    await cdp.shot(out / "impedance-import.png")

    print("8. files refused")
    await put_file(cdp, "imp-zma-file", "big.zma", "'1000 8 0\\n'.repeat(130000)", "imp-zma-import")
    await asyncio.sleep(0.5)
    msg = await cdp.js("document.getElementById('imp-message').textContent")
    check("a file too large for a page message refused by the page",
          msg.startswith("Not imported: big.zma is too large"), msg)
    await put_file(cdp, "imp-zma-file", "bad.zma", json.dumps("100 8\n"), "imp-zma-import")
    await wait_js(cdp, "document.getElementById('imp-message').textContent.startsWith('The file was not imported')", 10,
                  "the gateway's refusal")
    msg = await cdp.js("document.getElementById('imp-message').textContent")
    check("a file the gateway cannot read refused with its reason", "does not hold three" in msg, msg)
    kept = await cdp.js("result && result.imported && result.imported.name")
    check("  the file before stays", kept == "model-driver.zma", str(kept))

    print("9. the imported file ended")
    ch = await cdp.js("deviceState.input.channels")
    if ch >= 2:
        await wait_js(cdp, "!document.getElementById('imp-measure').disabled", 20, "Measure device usable")
        await click(cdp, "imp-measure")
        await wait_js(cdp, "result && !result.partial && !result.imported && result.run > 0", 120, "the device's sweep")
        check("a sweep of the device replaced the file", await cdp.js("!result.imported && result.run > 0"), "")
    else:
        await cdp.js("window.confirm = () => true")
        await click(cdp, "imp-clear")
        await wait_js(cdp, "!result", 10, "Clear")
        check(f"Clear ended the file ({ch} input channel; no sweep)", True)
    check("no JavaScript errors on the Impedance page", not cdp.exceptions, "; ".join(cdp.exceptions[:3]))


# ---- the run ---------------------------------------------------------------------------------------------------------

async def run(args, base, out):
    cdp_port = free_port(random.randint(30000, 39999))
    profile = Path(tempfile.mkdtemp(prefix="scm-import-live-"))
    edge = subprocess.Popen(
        [str(EDGE), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu", "--no-first-run",
         "--no-default-browser-check", "--disable-extensions", "--mute-audio",
         f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}", "--window-size=1600,1300", "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    task = None
    try:
        async with ClientSession() as http:
            t0 = time.monotonic()
            while True:
                try:
                    targets = await (await http.get(f"http://127.0.0.1:{cdp_port}/json/list")).json()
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
            await cdp.call("Page.setInterceptFileChooserDialog", enabled=True)  # the import buttons' choosers
            await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1300, deviceScaleFactor=1,
                           mobile=False)
            try:
                await fra_part(cdp, base, args, out)
            except (TimeoutError, RuntimeError) as e:
                check("the FRA part ran to its end", False, str(e))
            cdp.exceptions.clear()
            try:
                await impedance_part(cdp, base, http, out)
            except (TimeoutError, RuntimeError) as e:
                check("the Impedance part ran to its end", False, str(e))
            task.cancel()
            await ws.close()
    finally:
        stop_edge(edge)
        shutil.rmtree(profile, ignore_errors=True)


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # the fit's status holds chi
    ap = argparse.ArgumentParser()
    ap.add_argument("--package", default=str(Path(os.environ["USERPROFILE"]) / "soundcard-build" / "soundcardlab"))
    ap.add_argument("--dbfs", type=float, default=-16.0, help="the stimulus peak (dBFS); the built-in speaker needs it")
    ap.add_argument("--points", type=int, default=30)
    ap.add_argument("--out", default=None, help="the screenshots' folder (default: a new temporary folder)")
    args = ap.parse_args()
    pkg = Path(args.package)
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="scm-import-shots-"))
    out.mkdir(parents=True, exist_ok=True)
    print(f"package {pkg} ({(pkg / 'VERSION').read_text().strip()}); screenshots in {out}")
    try:  # only one engine runs on a computer: never start a second one or stop another program's
        probe = Engine("import-live-probe").connect()
        pid = probe.pid
        probe.close()
        print(f"an engine is already running (process {pid}); not started")
        return 2
    except (EngineGone, FileNotFoundError, ValueError, OSError):
        pass
    logdir = Path(tempfile.mkdtemp(prefix="scm-import-live-logs-"))
    elog, glog = open(logdir / "engine.txt", "w"), open(logdir / "gateway.txt", "w")
    eng = subprocess.Popen([str(pkg / "bin" / "engine.exe"), "--capture-shared", "--render-shared"], stdout=elog,
                           stderr=subprocess.STDOUT)
    gw = None
    try:
        t0 = time.monotonic()
        while True:
            pid = None
            try:
                probe = Engine("import-live-probe").connect()
                pid = probe.pid
                probe.close()
            except (EngineGone, FileNotFoundError, ValueError, OSError):
                pass
            if pid == eng.pid:
                break
            if eng.poll() is not None or time.monotonic() - t0 > 10:
                raise RuntimeError(f"the engine did not start; see {logdir / 'engine.txt'}")
            time.sleep(0.2)
        time.sleep(1.0)
        port = free_port(random.randint(40000, 49999))
        gw = subprocess.Popen([str(pkg / "bin" / "gateway.exe"), "--local-only", "--web", str(pkg / "web"),
                               "--port", str(port)], stdout=glog, stderr=subprocess.STDOUT)
        time.sleep(1.5)
        asyncio.run(run(args, f"http://127.0.0.1:{port}", out))
    except (TimeoutError, RuntimeError) as e:
        check("the check ran to its end", False, str(e))
    finally:
        if gw is not None:
            gw.terminate()
            try:
                gw.wait(5)
            except subprocess.TimeoutExpired:
                gw.kill()
        try:
            e = Engine("import-live-stop").connect()
            if e.pid == eng.pid:  # SHUTDOWN only to the engine this check started
                print(f"engine: {e.command(L.CMD_SHUTDOWN)['reply']}")
            e.close()
            eng.wait(10)
        except Exception as ex:
            print(f"engine did not stop by command ({ex}); terminating it")
            eng.terminate()
        elog.close()
        glog.close()
    print(f"logs in {logdir}")
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
