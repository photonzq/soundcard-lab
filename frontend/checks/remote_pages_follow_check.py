"""Whether each page shows a setting that a program changes over the REST routes (framework_plan.md, Section 50.9;
interfaces.md, Section 39.2): no page is locked, and an open page follows the state, as it follows another page's
change. It starts an engine (both streams in shared mode), a gateway on its own port and a headless Microsoft Edge
(Chrome or Chromium on Linux) with a fresh profile, opens each page, waits for its first state, changes one of the page's
settings with POST /api/v1/message, waits until the page's control shows the new value, and sets the old value back the
same way. On the first page it also checks the header's note of the program's change (shown at once, with the
program's address and the message's type). Nothing plays: the tone's frequency is changed while the tone is off.

| Page | The setting changed | The control that shows it |
|---|---|---|
| / | the spectrum's FFT length | #nfft |
| /generator | tone 1's frequency | the diagram's tone block (the tone dialog's field follows while it is open) |
| /lockin | the history's length | #li-hist (hours) |
| /fra | the stepped sine's points | #fra-points |
| /sweeps | the settle time | #sw-settle |
| /impedance | the start frequency | #imp-low |
| /meters | the update interval | #mt-interval |
| /files | the snapshots' autosave; the recording's length | #snap-auto; #rec-seconds |

The Filters page (a filter applied elsewhere comes into its form; framework_plan.md, Section 86.14) and the Calibration
page (its file's fields, set by a new calibration) are left out: changing them would replace the user's filter or
calibration.

    python frontend/checks/remote_pages_follow_check.py [--port 8798] [--cdp-port 9247]"""
import argparse
import asyncio
import json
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


def check(name, ok, value, reference):
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value!r}, reference {reference!r}")


def at(state, path):
    v = state
    for k in path.split("."):
        v = v[int(k)] if isinstance(v, list) else v.get(k) if isinstance(v, dict) else None
    return v


def num_text(v):
    """A number as a page writes it into a field: JavaScript's String(Number)."""
    f = float(v)
    return str(int(f)) if f == int(f) else repr(f)


# Each case: the page, a name, and three functions of the state now: the message that sets the new value, the message
# that sets the old one back, and the text the control shows for the new value; and the page script that reads the
# control.
def nfft_case(st):
    old = int(st["spectrum"]["nfft"])
    new = 8192 if old != 8192 else 16384
    return {"type": "spectrum", "nfft": new}, {"type": "spectrum", "nfft": old}, str(new)


def tone_case(st):
    # the diagram's tone block shows the frequency (toneFreq, written at every state); the tone dialog's field follows
    # the state while the dialog is open and when it opens, so a closed dialog's field is not what the page shows
    old = float(st["tone"].get("requested_freq_hz") or st["tone"]["freq_hz"])
    new = 1234.0 if old != 1234.0 else 1500.0
    shows = lambda f: f"rows[0].block.textContent.includes(hz({f!r}))"  # noqa: E731
    return {"type": "tone", "freq_hz": new}, {"type": "tone", "freq_hz": old}, True, (shows(old), True), shows(new)


def history_case(st):
    old = float(st["lockin"]["history_s"])
    new = 7200.0 if old != 7200.0 else 3600.0
    return {"type": "lockin", "history_s": new}, {"type": "lockin", "history_s": old}, num_text(new / 3600)


def fra_case(st):
    old = dict(st["fra_settings"])
    new = dict(old, points=int(old.get("points") or 10) + 7)
    return ({"type": "fra", "action": "settings", "settings": new},
            {"type": "fra", "action": "settings", "settings": old}, str(new["points"]))


def sweep_case(st):
    old = dict(st["sweep_settings"])
    new = dict(old, settle_ms=float(old.get("settle_ms") or 50) + 13)
    return ({"type": "sweep", "action": "settings", "settings": new},
            {"type": "sweep", "action": "settings", "settings": old}, num_text(new["settle_ms"]))


def impedance_case(st):
    old = float(st["impedance"]["cfg"]["low_hz"])
    new = 25.0 if old != 25.0 else 30.0
    return ({"type": "impedance", "action": "settings", "low_hz": new},
            {"type": "impedance", "action": "settings", "low_hz": old}, num_text(new))


def meters_case(st):
    old = float(st["meters_interval"])
    new = 0.5 if old != 0.5 else 0.2
    return {"type": "meters", "interval_s": new}, {"type": "meters", "interval_s": old}, num_text(new)


def autosave_case(st):
    f = st["files"]
    old = bool(f["autosave"])
    return ({"type": "files", "action": "options", "autosave": not old, "formats": f["formats"]},
            {"type": "files", "action": "options", "autosave": old, "formats": f["formats"]}, not old)


def record_case(st):
    # a length of none (record until stopped) shows as the length list's "stop", the seconds' field left as it was
    old = st["record"]["settings"].get("seconds")
    new = 12.5 if old != 12.5 else 20.0
    back = None if old else ("document.getElementById('rec-length').value", "stop")
    return {"type": "record", "seconds": new}, {"type": "record", "seconds": old}, num_text(new), back


value_of = lambda el: f"document.getElementById('{el}').value"  # noqa: E731
CASES = [
    ("/", "the spectrum's FFT length", nfft_case, value_of("nfft")),
    ("/generator", "tone 1's frequency in the diagram's tone block", tone_case, None),
    ("/lockin", "the history's length (hours)", history_case, value_of("li-hist")),
    ("/fra", "the stepped sine's points", fra_case, value_of("fra-points")),
    ("/sweeps", "the settle time", sweep_case, value_of("sw-settle")),
    ("/impedance", "the start frequency", impedance_case, value_of("imp-low")),
    ("/meters", "the update interval", meters_case, value_of("mt-interval")),
    ("/files", "the snapshots' autosave", autosave_case, "document.getElementById('snap-auto').checked"),
    ("/files", "the recording's length", record_case, value_of("rec-seconds")),
]

# the page has had a state: its header's status line was written from one (header.js, ScmHeader.last)
READY = "!!(globalThis.ScmHeader && ScmHeader.last && ScmHeader.last.fromState)"


async def post(http, base, msg):
    async with http.post(base + "/api/v1/message", data=json.dumps(msg),
                         headers={"Content-Type": "application/json"}) as r:
        return r.status, await r.json(content_type=None)


async def state(http, base):
    async with http.get(base + "/api/v1/state") as r:
        return await r.json(content_type=None)


async def wait_value(cdp, expr, want, timeout):
    t0 = time.monotonic()
    got = None
    while time.monotonic() - t0 < timeout:
        got = await cdp.js(expr)
        if got == want:
            return got
        await asyncio.sleep(0.1)
    return got


async def run(args):
    base = f"http://127.0.0.1:{args.port}"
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
        for m in ("Runtime.enable", "Page.enable"):
            await cdp.call(m)
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1000, deviceScaleFactor=1, mobile=False)
        await prc.wait_for_page(http, base + "/")
        first = True
        for path, name, case, expr in CASES:
            print(f"page {path}: {name}")
            await cdp.call("Page.navigate", url=base + path)
            t1 = time.monotonic()
            while not await cdp.js(f"location.pathname === '{path}' && document.readyState === 'complete' && {READY}"):
                if time.monotonic() - t1 > 20:
                    raise TimeoutError(f"{path}: no state within 20 s")
                await asyncio.sleep(0.2)
            await asyncio.sleep(1.0)  # the controls built from the first state
            change, restore, want, *more = case(await state(http, base))
            if len(more) > 1:  # a case whose probe names the value it looks for
                expr = more[1]
            before = await cdp.js(expr)
            back_expr, back_want = more[0] if more and more[0] else (expr, before)
            st, ans = await post(http, base, change)
            check(f"{path}: the change taken (status)", st == 200, st, 200)
            got = await wait_value(cdp, expr, want, 5.0)
            check(f"{path}: {name} shown after the program's change (was {before!r})", got == want, got, want)
            if first:
                note = await cdp.js("(() => { const n = document.getElementById('hdr-remote');"
                                    " return n && !n.hidden ? n.textContent : null; })()")
                check("the header's note of the program's change", note == f"A program at 127.0.0.1 sent {change['type']}",
                      note, f"A program at 127.0.0.1 sent {change['type']}")
                first = False
            st, ans = await post(http, base, restore)
            got = await wait_value(cdp, back_expr, back_want, 5.0)
            check(f"{path}: {name} back to the old value", got == back_want, got, back_want)
        await ws.close()
        task.cancel()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8798)
    ap.add_argument("--cdp-port", type=int, default=9247)
    args = ap.parse_args()
    bindir = prc.engine_bin()
    try:  # only one engine can run on a computer: never start a second one or stop another program's
        probe = prc.Engine("follow-probe")
        probe.connect()
        pid = probe.pid
        probe.close()
        print(f"an engine is already running (process {pid}); not started. Run this check when no engine runs.")
        return 2
    except (prc.EngineGone, FileNotFoundError, ValueError, OSError):
        pass
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    logs = Path(tempfile.mkdtemp(prefix="scm-follow-logs-"))
    print(f"engine {bindir / programs.ENGINE}; gateway: {gateway_name()}; logs in {logs}")
    elog, glog = open(logs / "engine.txt", "w"), open(logs / "gateway.txt", "w")
    eng = subprocess.Popen([str(bindir / programs.ENGINE), "--capture-shared", "--render-shared"], stdout=elog,
                           stderr=subprocess.STDOUT)
    gw = edge = None
    try:
        t0 = time.monotonic()
        while True:
            try:
                prc.Engine("follow-probe").connect().close()
                break
            except prc.EngineGone:
                if eng.poll() is not None or time.monotonic() - t0 > 10:
                    raise RuntimeError("the engine did not start")
                time.sleep(0.2)
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)], stdout=glog, stderr=subprocess.STDOUT)
        args.cdp_port = prc.free_port(args.cdp_port)
        edge = subprocess.Popen([str(prc.EDGE), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                                 "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                                 f"--remote-debugging-port={args.cdp_port}", f"--user-data-dir={profile}",
                                 "--window-size=1600,1000", "about:blank"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        asyncio.run(run(args))
    except Exception as e:  # a failure that stops the run is reported as a failed check, after the cleanup below
        check("the run completes", False, f"{type(e).__name__}: {e}", "no exception")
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
            e = prc.Engine("follow-stop")
            e.connect()
            e.command(prc.L.CMD_SHUTDOWN)
            e.close()
            eng.wait(10)
        except Exception:
            eng.terminate()
        elog.close()
        glog.close()
        prc.stop_edge(profile)
        shutil.rmtree(profile, ignore_errors=True)
    print(f"{len(FAILED)} failed: {FAILED}" if FAILED else "all checks passed")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
