"""Opens every page of the program in a headless Microsoft Edge against a running engine and gateway, waits until each
page shows what the gateway sent it, and saves a full-page screenshot per page, so that the pages drawn by the Python
gateway and by the compiled gateway can be laid side by side (framework_plan.md, Section 36.8, Table 76, "Page
screenshots").

It starts the engine (both streams in shared mode), the gateway named by gateway_cmd.gateway_command(), and Edge with a
fresh temporary profile and its own debugging port. It waits until the gateway answers HTTP before it opens any page.
Then for each of the eleven pages it checks that the page loads (HTTP 200), that the header's status line follows the
gateway's state (written from a state message: empty while the gateway's level is "ok", its text at "warning" or
"error"; interfaces.md, Section 8.3) and one element of the page's main panel is filled from the gateway's messages,
that the header holds the eleven page links with this page marked and its output indicator set, and that the console
shows no JavaScript errors, no uncaught exceptions and no network errors (such as a WebSocket connection refused). No
control that plays sound is operated. At the end it stops Edge, the gateway and the engine, and deletes the temporary
profile.

    python frontend/checks/all_pages_render_check.py [--out DIR] [--port 8785] [--cdp-port 9245]

With --compare it starts nothing: it lays the screenshots of two earlier runs side by side, the first folder at the
left and the second at the right, one image per page in --out:

    python frontend/checks/all_pages_render_check.py --compare PYTHON_DIR COMPILED_DIR --out COMPARE_DIR"""
import argparse
import asyncio
import base64
import json
import math
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientError, ClientSession

sys.path.insert(0, str(Path(__file__).resolve().parent))
import page_render_check as prc  # noqa: E402
from scm_client import programs  # noqa: E402
from gateway_cmd import gateway_command, gateway_name  # noqa: E402

FAILED = []

# The header's links in their order on every page, and the text of each.
LINKS = ["/", "/generator", "/lockin", "/fra", "/sweeps", "/impedance", "/meters", "/files", "/filters", "/calibration",
         "/correlation"]

# The text a device line shows before any state has arrived (fra.html, sweeps.html, impedance.html).
WAITING = "Waiting for the audio streams."


def devices_probe(element_id):
    """A device line of the FRA, Sweeps or Impedance page: filled once the state has arrived, with the devices and the
    rate, or with the reason the measurement cannot run; neither the text of the page as loaded nor the text shown
    without a connection."""
    return (f"(() => {{ const e = document.getElementById('{element_id}'); const t = e ? e.textContent.trim() : '';"
            f" return {{ok: t !== '' && t !== '{WAITING}' && !/not reachable/.test(t),"
            f" value: t + (e && e.classList.contains('status-error') ? ' [shown as an error]' : '')}}; }})()")


# Each page: a short name for its screenshot, its path, the text of its header link, the element of its main panel that
# the gateway's messages fill, and a page script that returns {ok, value} for that element.
PAGES = [
    ("01_scope", "/", "Scope and spectrum", "#tchan: the trigger's channel list, one entry per input channel",
     "(() => { const s = document.getElementById('tchan'); const n = s ? s.options.length : 0;"
     " return {ok: n >= 1, value: n + ' input channels listed'}; })()"),
    ("02_generator", "/generator", "Generator", "#diagram: the block diagram's rows with their summaries",
     "(() => { const r = [...document.querySelectorAll('#diagram .block-text')];"
     " return {ok: r.length >= 1 && r[0].textContent.trim() !== '',"
     " value: r.length + ' rows; first: ' + (r.length ? r[0].textContent.trim() : '')}; })()"),
    ("03_lockin", "/lockin", "Lock-in", "#li-read: the readout table's rows, from the lock-in's snapshots",
     "(() => { const r = document.querySelectorAll('#li-read tr');"
     " return {ok: r.length >= 1 && !document.querySelector('#li-read .status-error'),"
     " value: r.length + ' rows; first: ' + (r.length ? r[0].textContent.trim() : '')}; })()"),
    ("04_fra", "/fra", "FRA", "#fra-devices: the setup panel's device line", devices_probe("fra-devices")),
    ("05_sweeps", "/sweeps", "Sweeps", "#sw-devices: the setup panel's device line", devices_probe("sw-devices")),
    ("06_impedance", "/impedance", "Impedance", "#imp-devices: the setup panel's device line",
     devices_probe("imp-devices")),
    ("07_meters", "/meters", "Meters", "#mt-info: the time Leq and Max (Fast) have run, from the meters messages",
     "(() => { const t = document.getElementById('mt-info').textContent.trim();"
     " return {ok: /^Leq and Max \\(Fast\\) over \\d+(\\.\\d+)? s$/.test(t), value: t}; })()"),
    ("08_files", "/files", "Files", "#trace-links: the trace downloads the state offers",
     "(() => { const e = document.getElementById('trace-links'); const t = e.textContent.trim();"
     " return {ok: t !== '', value: e.querySelectorAll('a').length + ' links; ' + t.replace(/\\s+/g, ' ')}; })()"),
    ("09_filters", "/filters", "Filters", "#f-applied: the input filter applied, from the state",
     "(() => { const t = document.getElementById('f-applied').textContent.trim();"
     " return {ok: t.startsWith('Applied: '), value: t}; })()"),
    ("10_calibration", "/calibration", "Calibration", "#cal-outputs and #cal-inputs: one row per channel",
     "(() => { const o = document.querySelectorAll('#cal-outputs tr').length,"
     " i = document.querySelectorAll('#cal-inputs tr').length;"
     " return {ok: o >= 1 && i >= 1, value: o + ' output rows, ' + i + ' input rows'}; })()"),
    ("11_correlation", "/correlation", "Correlation", "#co-entries: an entry's box for each active input and pair",
     "(() => { const n = document.querySelectorAll('#co-entries label input').length;"
     " return {ok: n >= 1, value: n + ' entries offered'}; })()"),
]

# The header's status line (row 2), which every page writes from the state through ScmHeader (header.js) and which
# shows trouble only: empty while the gateway's level is "ok" (its "running" not shown), the gateway's text at
# "warning" or "error", after the page's own state if it has one (none while this check plays nothing). Before the
# first state it says "connecting to the gateway"; ScmHeader.last is the last call, fromState once a state was written.
STATUS = ("(() => { const t = (document.getElementById('status') || {}).textContent || '';"
          " const L = window.ScmHeader ? window.ScmHeader.last : null;"
          " const trouble = L && (L.level === 'warning' || L.level === 'error') ? L.text : '';"
          " const want = L ? [L.pageState, trouble].filter(Boolean).join(' \\u00b7 ') : null;"
          " return {ok: Boolean(L && L.fromState) && t === want && !/not reachable/.test(t),"
          " value: JSON.stringify({shown: t, level: L ? L.level : null, gateway: L ? L.text : null})}; })()")

# The header (header.js): its links, the one marked as this page, and the output indicator, which header.js sets from
# the state it receives over its own WebSocket.
HEADER = ("(() => { const a = [...document.querySelectorAll('.page-links a')];"
          " const cur = document.querySelector('.page-links a[aria-current=\"page\"]');"
          " const o = document.getElementById('hdr-output');"
          " return {count: a.length, paths: a.map(x => new URL(x.href).pathname),"
          " current: cur ? cur.textContent.trim() : '', output: o && !o.hidden ? o.title : ''}; })()")


def show(line):
    enc = sys.stdout.encoding or "utf-8"  # a console that cannot show a character (such as an arrow) gets "?"
    print(line.encode(enc, "replace").decode(enc))


def check_number(name, value, reference, tolerance):
    err = abs(value - reference)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    show(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.6g}, reference {reference:.6g}, error {err:.3g}, "
         f"tolerance {tolerance:.3g}")


def check_text(name, ok, value, reference):
    """A check whose value is a text: the error is 0 when the value meets the reference and 1 when it does not."""
    if not ok:
        FAILED.append(name)
    value = str(value).replace("\n", " ")
    if len(value) > 160:
        value = value[:157] + "..."
    show(f"  {'ok  ' if ok else 'FAIL'} {name}: value '{value}', reference {reference}, error {0 if ok else 1}, "
         f"tolerance 0")


async def full_page_shot(cdp, path, width, height):
    """A screenshot of the whole page, beyond the window where the page is taller or wider than it."""
    metrics = await cdp.call("Page.getLayoutMetrics")
    size = metrics.get("cssContentSize") or metrics["contentSize"]
    w = max(width, math.ceil(size["width"]))
    h = max(height, math.ceil(size["height"]))
    r = await cdp.call("Page.captureScreenshot", format="png", captureBeyondViewport=True,
                       clip={"x": 0, "y": 0, "width": w, "height": h, "scale": 1})
    Path(path).write_bytes(base64.b64decode(r["data"]))
    print(f"  screenshot {path} ({w} x {h})")


async def wait_until(cdp, expr, timeout):
    """Evaluate expr until it is true or the time is up; returns whether it became true. A page that is being replaced
    can refuse the evaluation, which counts as not yet."""
    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout:
        try:
            if await cdp.js(expr):
                return True
        except RuntimeError:
            pass
        await asyncio.sleep(0.2)
    return False


async def run(args, out):
    values = {}
    refused_total = 0
    async with ClientSession() as http:
        t0 = time.monotonic()
        while True:
            try:
                targets = await (await http.get(f"http://127.0.0.1:{args.cdp_port}/json/list")).json()
                page = next(t for t in targets if t.get("type") == "page")
                break
            except (OSError, ClientError, StopIteration, ValueError):
                if time.monotonic() - t0 > 20:
                    raise
                await asyncio.sleep(0.3)
        ws = await http.ws_connect(page["webSocketDebuggerUrl"], max_msg_size=64 * 1024 * 1024)
        cdp = prc.Cdp(ws)
        task = asyncio.create_task(cdp.pump())
        for m in ("Runtime.enable", "Log.enable", "Page.enable"):
            await cdp.call(m)
        await cdp.call("Emulation.setDeviceMetricsOverride", width=args.width, height=args.height,
                       deviceScaleFactor=1, mobile=False)
        base = f"http://127.0.0.1:{args.port}"
        # The gateway prints its address before its web server listens: no page is opened before it answers, so that
        # no page tries its WebSocket against a port that is not open yet.
        await prc.wait_for_page(http, base + "/")
        for name, path, link_text, what, probe in PAGES:
            url = base + path
            print(f"page {url}")
            async with http.get(url) as resp:
                status = resp.status
                await resp.read()
            check_number(f"{path}: the page loads (HTTP status)", status, 200, 0)
            cdp.errors.clear()  # the errors of this page only
            nav = await cdp.call("Page.navigate", url=url)
            if nav.get("errorText"):
                check_text(f"{path}: Edge opens the page", False, nav["errorText"], "no navigation error")
                continue
            here = await wait_until(cdp, f"location.pathname === '{path}' && document.readyState === 'complete'", 20)
            check_text(f"{path}: Edge shows the page", here, await cdp.js("location.pathname"), f"'{path}'")
            filled = await wait_until(cdp, f"{STATUS}.ok && {probe}.ok", 20)
            if not filled:
                print(f"  the page did not show the gateway's messages within 20 s")
            await asyncio.sleep(args.settle)  # plots and readouts that follow the state are drawn meanwhile
            st = await cdp.js(STATUS)
            check_text(f"{path}: status line written from the state, trouble only", st["ok"], st["value"],
                       "written from a state; empty at the level ok, the gateway's text at warning or error")
            pr = await cdp.js(probe)
            check_text(f"{path}: main panel filled ({what})", pr["ok"], pr["value"], "filled from the gateway")
            if path == "/":
                # The input stream's counters as the state gives them, printed for information: they decide whether
                # the status line says that the input has breaks.
                counters = await cdp.js("JSON.stringify(state && state.input ? state.input.counters : null)")
                print(f"  input counters: {counters}")
            hd = await cdp.js(HEADER)
            check_number(f"{path}: header has the eleven page links", hd["count"], len(LINKS), 0)
            check_text(f"{path}: header links point at the eleven pages in order", hd["paths"] == LINKS,
                       " ".join(hd["paths"]), " ".join(LINKS))
            check_text(f"{path}: header marks this page", hd["current"] == link_text, hd["current"], f"'{link_text}'")
            check_text(f"{path}: header output indicator set from the state", bool(hd["output"]), hd["output"],
                       "a non-empty tooltip")
            await full_page_shot(cdp, out / f"{name}.png", args.width, args.height)
            js_errors = [e for e in cdp.errors if not e.startswith("log: ")]
            log_errors = [e for e in cdp.errors if e.startswith("log: ")]
            refused = [e for e in log_errors if "ERR_CONNECTION_REFUSED" in e]
            refused_total += len(refused)
            check_number(f"{path}: JavaScript errors and uncaught exceptions (count; first: "
                         f"{js_errors[0][:120] if js_errors else 'none'})", len(js_errors), 0, 0)
            check_number(f"{path}: network errors in the console log (count; first: "
                         f"{log_errors[0][:120] if log_errors else 'none'})", len(log_errors), 0, 0)
            values[path] = {"status": st["value"], "main": pr["value"], "header": hd, "errors": list(cdp.errors)}
        check_number("all pages: 'WebSocket connection ... ERR_CONNECTION_REFUSED' log entries (count)",
                     refused_total, 0, 0)
        task.cancel()
        await ws.close()
    (out / "values.json").write_text(json.dumps(values, indent=1, ensure_ascii=False), encoding="utf-8")


def compare(left, right, out):
    """One image per page: the first folder's screenshot at the left, the second's at the right, each under a label,
    and the share of pixels that differ printed for orientation (live values differ between runs, so it is no check)."""
    from PIL import Image, ImageChops, ImageDraw, ImageFont
    try:
        font = ImageFont.load_default(size=28)
    except TypeError:  # an older Pillow has one default size only
        font = ImageFont.load_default()
    labels = (f"left: {left.name}", f"right: {right.name}")
    for name, path, *_ in PAGES:
        a, b = left / f"{name}.png", right / f"{name}.png"
        present = a.is_file() and b.is_file()
        check_text(f"{path}: both screenshots present", present, f"{a.is_file()}, {b.is_file()}", "True, True")
        if not present:
            continue
        ia, ib = Image.open(a).convert("RGB"), Image.open(b).convert("RGB")
        gap, head = 24, 48
        w, h = ia.width + gap + ib.width, max(ia.height, ib.height) + head
        img = Image.new("RGB", (w, h), (128, 128, 128))
        img.paste(ia, (0, head))
        img.paste(ib, (ia.width + gap, head))
        d = ImageDraw.Draw(img)
        d.text((10, 8), f"{path}   {labels[0]}", fill=(255, 255, 255), font=font)
        d.text((ia.width + gap + 10, 8), labels[1], fill=(255, 255, 255), font=font)
        img.save(out / f"{name}.png")
        same = ia.size == ib.size
        if same:
            diff = ImageChops.difference(ia, ib).convert("L").point(lambda v: 255 if v > 16 else 0)
            share = sum(diff.histogram()[255:]) / (ia.width * ia.height)
            print(f"  {out / (name + '.png')}: sizes {ia.size} both, {100 * share:.1f} % of pixels differ")
        else:
            print(f"  {out / (name + '.png')}: sizes differ, {ia.size} at the left and {ib.size} at the right")
    print("all comparisons made" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")
    return 1 if FAILED else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None, help="folder for the screenshots (default: a new temporary folder)")
    ap.add_argument("--port", type=int, default=8785)
    ap.add_argument("--cdp-port", type=int, default=9245)
    ap.add_argument("--width", type=int, default=1600)
    ap.add_argument("--height", type=int, default=1000)
    ap.add_argument("--settle", type=float, default=2.5, help="seconds after the state arrives before the screenshot")
    ap.add_argument("--compare", nargs=2, metavar=("LEFT_DIR", "RIGHT_DIR"),
                    help="lay two runs' screenshots side by side into --out instead of running")
    args = ap.parse_args()
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="scm-all-pages-"))
    out.mkdir(parents=True, exist_ok=True)
    print(f"output folder {out}")
    if args.compare:
        return compare(Path(args.compare[0]), Path(args.compare[1]), out)
    bindir = prc.engine_bin()
    try:  # only one engine can run on a computer: never start a second one or stop another program's
        probe = prc.Engine("all-pages-probe")
        probe.connect()
        pid = probe.pid
        probe.close()
        print(f"an engine is already running (process {pid}); not started. Run this check when no engine runs.")
        return 2
    except (prc.EngineGone, FileNotFoundError, ValueError, OSError):
        pass
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    logs = Path(tempfile.mkdtemp(prefix="scm-all-pages-logs-"))
    print(f"engine {bindir / programs.ENGINE}; gateway: {gateway_name()}")
    elog, glog = open(logs / "engine.txt", "w"), open(logs / "gateway.txt", "w")
    eng = subprocess.Popen([str(bindir / programs.ENGINE), "--capture-shared", "--render-shared"], stdout=elog,
                           stderr=subprocess.STDOUT)
    gw = edge = None
    try:
        t0 = time.monotonic()
        while True:
            try:
                prc.Engine("all-pages-probe").connect().close()
                break
            except prc.EngineGone:
                if eng.poll() is not None or time.monotonic() - t0 > 10:
                    raise RuntimeError("the engine did not start")
                time.sleep(0.2)
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)], stdout=glog, stderr=subprocess.STDOUT)
        args.cdp_port = prc.free_port(args.cdp_port)
        edge = subprocess.Popen([str(prc.EDGE), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu", "--no-first-run",
                                 "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                                 f"--remote-debugging-port={args.cdp_port}", f"--user-data-dir={profile}",
                                 f"--window-size={args.width},{args.height}", "about:blank"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        asyncio.run(run(args, out))
    except Exception as e:  # a failure that stops the run is reported as a failed check, after the cleanup below
        check_text("the run completes", False, f"{type(e).__name__}: {e}", "no exception")
    finally:
        if edge is not None:
            edge.terminate()
            try:
                edge.wait(10)
            except subprocess.TimeoutExpired:
                edge.kill()
        if gw is not None:
            gw.terminate()
            try:
                gw.wait(5)
            except subprocess.TimeoutExpired:
                gw.kill()
        try:
            e = prc.Engine("all-pages-stop").connect()
            if e.pid == eng.pid:  # SHUTDOWN only to the engine this check started
                e.command(prc.L.CMD_SHUTDOWN)
            e.close()
            eng.wait(10)
        except Exception:
            if eng.poll() is None:
                eng.terminate()
        elog.close()
        glog.close()
        time.sleep(0.5)
        prc.stop_edge(profile)
        shutil.rmtree(profile, ignore_errors=True)
        if not FAILED:
            shutil.rmtree(logs, ignore_errors=True)
    print(f"screenshots in {out}")
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}; logs in {logs}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
