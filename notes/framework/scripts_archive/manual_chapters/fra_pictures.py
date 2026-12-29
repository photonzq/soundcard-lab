"""Pictures of the FRA page from a real measurement, for the manual or any later example: the plots as a right-click
exports them, with their bar (framework_plan.md, Sections 170.5 and 170.10), and screenshots of the panels, taken in
a headless Microsoft Edge with a fresh temporary profile in the light theme, so that the measurements list starts
empty.

The program runs either on this computer, already started by the user or another script (--url, the gateway's
address), or on another computer reached by SSH (--ssh USER@HOST), where the script starts an engine and a gateway of
their own instance (--instance, 7 by default) from an installed package (--remote-release, the folder with bin/ and
web/), both streams on one audio interface (--device, a word of its name) in exclusive mode at one rate (--rate), and
the gateway on 127.0.0.1 there alone, on a free port, without mDNS. It reaches that gateway through an SSH tunnel to a
free local port, and at the end stops both programs by the process numbers it started. It starts nothing while an
engine or a gateway already runs there, since another program may hold the interface.

On the FRA page it sets what is asked and leaves the page's defaults otherwise: the method (and the impulse method's
stimulus), one input and which, the band, the points, the level or the automatic level (its gear's On, its other
settings as they are), the automatic refinement, Normalize. It waits --quiet-start seconds (the E2x2 slips mostly in
its first 30 s; e2x2_frame_drops.md, Section 9.3), runs, and waits for the run's end. Where the input's runs of exact
zeros grew during the run, the interface slipped and every input's phase stepped from then on (framework_plan.md,
Section 77): with --ssh and --slip-retries it then stops everything and starts again from scratch, otherwise it says so
and goes on. With --fit it runs the curve fit of the
measurement with the dialog's defaults, adds its model to the list and picks the measurement again, so that the bars'
"Settings:" lines describe the measurement. Then it saves, in the output folder, each name after --prefix:
- export_<plot>.png for each plot of --export (the canvases' ids without "fra-": magnitude, phase, delay, coherence,
  snr, drive, distortion, time, polar, impulse, room-decay, sti-mtf), the picture a right-click in the plot's margin
  exports, with its PNG text (ScmCapture.take); a plot whose panel is hidden is skipped and said so;
- page.png, setup.png, list.png and fit.png for each of --shots: the page at the window's size, the Measurement setup
  panel, the Measurements panel and the Curve fit dialog after Fit (with --fit).
It prints the streams line, the fields as the page holds them before the run, the run's messages, the result bar, the
fit's status and table, each export's bar, the page's JavaScript errors, and stops the output (POST /stop) at the end.

Usage:
    python fra_pictures.py <repository root> <out folder> (--url URL | --ssh USER@HOST) [--remote-release DIR]
        [--device E2x2] [--rate 192000] [--instance 7] [--method stepped|impulse] [--excitation CODE]
        [--response N] [--low HZ] [--high HZ] [--points N] [--level DBFS] [--auto-level] [--refine] [--no-normalize]
        [--fit] [--export magnitude,phase] [--shots page,setup,list,fit] [--prefix ch09_] [--width 1600]
        [--height 1000] [--scale 2] [--timeout 900] [--quiet-start 35] [--slip-retries 2]
It also saves the result as the page holds it, <prefix>result_run<N>.json, with norm_db, the gain at 1 kHz that a
normalized curve was divided by.
The repository root gives frontend/checks/page_render_check.py and frontend/scm_client.
"""
import argparse
import asyncio
import base64
import json
import random
import shlex
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
ap.add_argument("repo")
ap.add_argument("out")
where = ap.add_mutually_exclusive_group(required=True)
where.add_argument("--url", help="a running gateway's address, such as http://127.0.0.1:8765")
where.add_argument("--ssh", help="USER@HOST of a computer with an installed package to start there")
ap.add_argument("--remote-release", default="~/soundcardlab-release/current")
ap.add_argument("--device", default="E2x2")
ap.add_argument("--rate", type=int, default=192000)
ap.add_argument("--instance", type=int, default=7)
ap.add_argument("--method", choices=["stepped", "impulse"], default="stepped")
ap.add_argument("--excitation", help="the impulse method's stimulus, its code in fra.html's Stimulus list")
ap.add_argument("--response", type=int, help="the Response input, counted from 1 (default: the page's)")
ap.add_argument("--low", type=float)
ap.add_argument("--high", type=float)
ap.add_argument("--points", type=int)
ap.add_argument("--level", type=float)
ap.add_argument("--auto-level", action="store_true")
ap.add_argument("--refine", action="store_true")
ap.add_argument("--no-normalize", action="store_true")
ap.add_argument("--fit", action="store_true")
ap.add_argument("--export", default="magnitude")
ap.add_argument("--shots", default="page,setup,list")
ap.add_argument("--prefix", default="fra_")
ap.add_argument("--width", type=int, default=1600)
ap.add_argument("--height", type=int, default=1000)
ap.add_argument("--scale", type=float, default=2.0)
ap.add_argument("--timeout", type=float, default=900.0, help="the run's longest wait, s")
ap.add_argument("--quiet-start", type=float, default=0.0,
                help="seconds to wait after the page shows the streams, before the run (the E2x2: 35)")
ap.add_argument("--clear-counters", action="store_true",
                help="clear the streams' counters (the header's x) just before the run, so that the header holds only "
                     "what the run itself met")
ap.add_argument("--slip-retries", type=int, default=0,
                help="with --ssh: times to start again from scratch when the input's runs of exact zeros grow "
                     "during the run")
ARGS = ap.parse_args()
REPO, OUT = Path(ARGS.repo), Path(ARGS.out)
sys.path.insert(0, str(REPO / "frontend" / "checks"))
sys.path.insert(0, str(REPO / "frontend"))
import page_render_check as prc  # noqa: E402
from aiohttp import ClientSession  # noqa: E402
from scm_client import programs  # noqa: E402

EXPORTS = [s for s in ARGS.export.split(",") if s]
SHOTS = [s for s in ARGS.shots.split(",") if s]
# Sets a control's value and sends a change event that bubbles: the FRA page sends its settings to the gateway from
# the form's change listener (fra.js, sendSettings), and a field whose change the gateway never received is set back to
# the gateway's value at its next state message (ScmFollow).
SET = """(function (id, value) { const el = document.getElementById(id); el.value = value;
  el.dispatchEvent(new Event('change', {bubbles: true})); return el.value; })"""
# Ticks or clears a box as a click does, the page's own listeners then running.
TICK = """(function (id, on) { const b = document.getElementById(id); if (b.checked !== on) b.click();
  return b.checked; })"""
BY_ID = "document.getElementById"


# ---- the program on another computer -----------------------------------------------------------------------------
def ssh(command, check=True, timeout=60):
    r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", ARGS.ssh, command],
                       capture_output=True, text=True, timeout=timeout)
    if check and r.returncode != 0:
        raise RuntimeError(f"ssh: exit {r.returncode}: {r.stdout.strip()} {r.stderr.strip()}")
    return r


# Starts the engine, then the gateway on a free port of 127.0.0.1, each in its own session with its output in a log
# folder; prints "STARTED <engine pid> <gateway pid> <port> <log folder>", or BUSY with what runs, or why it failed.
REMOTE_START = r"""
R=$(cd {release} && pwd -P) || {{ echo "NO_RELEASE"; exit 2; }}
running=$(pgrep -a -x 'engine|gateway')
[ -n "$running" ] && {{ echo "BUSY $(echo "$running" | tr '\n' ';')"; exit 3; }}
L=$(mktemp -d /tmp/scm-pictures-XXXXXX)
cd "$R"
setsid bin/engine --instance {inst} --capture-device {dev} --render-device {dev} --rate {rate} \
    > "$L/engine.txt" 2>&1 < /dev/null &
E=$!
sleep 2
kill -0 $E 2>/dev/null || {{ echo "ENGINE_DIED"; tail -5 "$L/engine.txt"; exit 4; }}
for try in 1 2 3 4 5 6; do
    P=$(( RANDOM % 20000 + 20000 ))
    ss -ltn | grep -q ":$P " && continue
    setsid bin/gateway --instance {inst} --local-only --port $P --port-tries 1 --no-mdns \
        > "$L/gateway.txt" 2>&1 < /dev/null &
    G=$!
    for i in $(seq 50); do
        ss -ltn | grep -q "127.0.0.1:$P " && break
        kill -0 $G 2>/dev/null || break
        sleep 0.2
    done
    ss -ltn | grep -q "127.0.0.1:$P " && {{ echo "STARTED $E $G $P $L"; exit 0; }}
done
echo "GATEWAY_FAILED"; kill -TERM $E; exit 5
"""

# Stops the two programs by their numbers, TERM first and KILL after 10 s, and says what became of them.
REMOTE_STOP = r"""
kill -TERM {gw} 2>/dev/null; sleep 1; kill -TERM {eng} 2>/dev/null
for i in $(seq 50); do kill -0 {gw} 2>/dev/null || kill -0 {eng} 2>/dev/null || break; sleep 0.2; done
for p in {gw} {eng}; do kill -0 $p 2>/dev/null && {{ kill -KILL $p; echo "$p killed"; }}; done
echo "stopped; logs in {logs}"; tail -3 {logs}/engine.txt; tail -3 {logs}/gateway.txt
"""


def free_local_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def open_tunnel(remote_port):
    port = free_local_port()
    tunnel = subprocess.Popen(["ssh", "-o", "BatchMode=yes", "-o", "ExitOnForwardFailure=yes", "-N", "-L",
                               f"{port}:127.0.0.1:{remote_port}", ARGS.ssh],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    t0 = time.monotonic()
    while time.monotonic() - t0 < 20:
        if tunnel.poll() is not None:
            raise RuntimeError("the SSH tunnel ended")
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1):
                return tunnel, port
        except OSError:
            time.sleep(0.3)
    tunnel.terminate()
    raise RuntimeError("the SSH tunnel did not open")


# ---- the page ----------------------------------------------------------------------------------------------------
async def connect(http, cdp_port):
    t0 = time.monotonic()
    while True:
        try:
            targets = await (await http.get(f"http://127.0.0.1:{cdp_port}/json/list")).json()
            tgt = next(t for t in targets if t.get("type") == "page")
            break
        except Exception:
            if time.monotonic() - t0 > 20:
                raise
            await asyncio.sleep(0.3)
    ws = await http.ws_connect(tgt["webSocketDebuggerUrl"], max_msg_size=0)
    cdp = prc.Cdp(ws)
    task = asyncio.create_task(cdp.pump())
    for domain in ("Page", "Runtime", "Log", "Network"):
        await cdp.call(f"{domain}.enable")
    return cdp, ws, task


async def metrics(cdp, height):
    await cdp.call("Emulation.setDeviceMetricsOverride", width=ARGS.width, height=height,
                   deviceScaleFactor=ARGS.scale, mobile=False)


async def until(cdp, expr, timeout, what):
    t0 = time.monotonic()
    while not await cdp.js(expr):
        if time.monotonic() - t0 > timeout:
            raise TimeoutError(what)
        await asyncio.sleep(0.3)


async def text(cdp, element_id):
    return await cdp.js(f"(({BY_ID}('{element_id}') || {{}}).innerText || '').replace(/[ \\t]+/g, ' ').trim()")


async def shot(cdp, name, element=None):
    """The viewport, or the box of the element that the JavaScript expression `element` gives, as a PNG in OUT."""
    params = {"format": "png"}
    if element:
        box = json.loads(await cdp.js(
            f"(() => {{ const r = ({element}).getBoundingClientRect(); "
            f"return JSON.stringify({{x: r.x + scrollX, y: r.y + scrollY, w: r.width, h: r.height}}); }})()"))
        params["clip"] = {"x": box["x"], "y": box["y"], "width": box["w"], "height": box["h"], "scale": 1}
        params["captureBeyondViewport"] = True
    r = await cdp.call("Page.captureScreenshot", **params)
    (OUT / (ARGS.prefix + name)).write_bytes(base64.b64decode(r["data"]))
    print(f"  saved {ARGS.prefix + name}")


async def export(cdp, plot):
    """The picture that a right-click in the margin of the plot on canvas fra-<plot> exports, unless its panel is
    hidden."""
    visible = await cdp.js(f"(() => {{ const c = {BY_ID}('fra-{plot}'); return !!c && c.getClientRects().length > 0 "
                           f"&& c.getBoundingClientRect().width > 0; }})()")
    if not visible:
        print(f"  export_{plot}.png skipped: its panel is hidden")
        return
    pic = json.loads(await cdp.js(
        f"ScmCapture.take({BY_ID}('fra-{plot}'), 2, 2).then(p => "
        f"JSON.stringify({{url: p.url, lines: p.lines, name: p.name, w: p.width, h: p.height}}))"))
    name = f"{ARGS.prefix}export_{plot}.png"
    (OUT / name).write_bytes(base64.b64decode(pic["url"].split(",", 1)[1]))
    print(f"  saved {name}, {pic['w']} x {pic['h']} (the page would name it {pic['name']}); its bar:")
    for line in pic["lines"]:
        print(f"    {line}")


async def run_and_wait(cdp, timeout):
    """Run, then wait until the page's status reports this run complete, failed or cancelled."""
    r0 = await cdp.js("status.run")
    await cdp.js(f"{BY_ID}('fra-start').click()")
    t0, said = time.monotonic(), ""
    while True:
        st = json.loads(await cdp.js("JSON.stringify(status)"))
        line = await text(cdp, "fra-message")
        if line != said:
            print(f"  [{time.monotonic() - t0:6.1f} s] {line}")
            said = line
        if st.get("run", 0) > r0 and st.get("phase") in ("complete", "failed", "cancelled"):
            break
        if time.monotonic() - t0 > timeout:
            raise TimeoutError(f"run did not end: {st}")
        await asyncio.sleep(0.5)
    await asyncio.sleep(2.0)  # the result, the history entry and the gateway's analyses arrive after the status
    print(f"  run {st.get('run')}: {st.get('phase')} after {time.monotonic() - t0:.1f} s")
    print(f"  result: {await text(cdp, 'fra-result-info')}")
    # the result as the gateway sent it (interfaces.md, Section 13), for reading the gains afterwards: the gain at 1 kHz
    # that a normalized curve was divided by (norm_db), and the rows (frequency, H1 in dB and degrees, ..., the drive)
    data = json.loads(await cdp.js("JSON.stringify(result || null)"))
    if data:
        (OUT / f"{ARGS.prefix}result_run{data.get('run')}.json").write_text(json.dumps(data), encoding="utf-8")
        print(f"  saved {ARGS.prefix}result_run{data.get('run')}.json; norm_db {data.get('norm_db')}, "
              f"norm_deg {data.get('norm_deg')}, {len(data['rows'][0])} points")
    return st


class Slipped(Exception):
    """The input's runs of exact zeros grew during the run: the interface slipped (framework_plan.md, Section 77;
    e2x2_frame_drops.md, Section 9.3), which shifts every input's phase lastingly from that moment on."""


async def zero_runs(cdp):
    """The input's runs of exact zeros as the gateway's state counts them, -1 where the state has no count."""
    return await cdp.js("(deviceState && deviceState.input && deviceState.input.counters && "
                        "deviceState.input.counters.zero_runs) ?? -1")


async def set_up(cdp):
    """The fields as asked, each sent to the gateway as a user's change would send it."""
    await cdp.js(f"{SET}('fra-method', {json.dumps(ARGS.method)})")
    if ARGS.method == "impulse" and ARGS.excitation is not None:
        await cdp.js(f"{SET}('fra-excitation', {json.dumps(ARGS.excitation)})")
    await cdp.js(f"{SET}('fra-mode', 'single')")
    if ARGS.response is not None:
        await cdp.js(f"{SET}('fra-response', {json.dumps(str(ARGS.response - 1))})")
    for field, value in (("low", ARGS.low), ("high", ARGS.high), ("points", ARGS.points), ("level", ARGS.level)):
        if value is not None:
            await cdp.js(f"{SET}('fra-{field}', {json.dumps(str(value))})")
    if ARGS.method == "stepped":
        await cdp.js(f"{TICK}('fra-normalize', {json.dumps(not ARGS.no_normalize)})")
        await cdp.js(f"{TICK}('fra-refine', {json.dumps(ARGS.refine)})")
        # the automatic level: its gear's dialog, On ticked or cleared there, then Close
        await cdp.js(f"{BY_ID}('fra-auto-gear').click()")
        await until(cdp, f"!!{BY_ID}('fra-auto-dialog') && {BY_ID}('fra-auto-dialog').open", 10, "no level dialog")
        await cdp.js(f"{TICK}('fra-auto-on', {json.dumps(ARGS.auto_level)})")
        await asyncio.sleep(0.3)
        await cdp.js(f"{BY_ID}('fra-auto-close').click()")
    await asyncio.sleep(1.5)  # the gateway's echo of the settings, which the fields then keep
    held = json.loads(await cdp.js(
        "JSON.stringify(Object.fromEntries(['method', 'excitation', 'mode', 'output', 'response', 'low', 'high', "
        "'points', 'level', 'settle', 'dwell', 'normalize', 'refine'].map(k => { const e = document.getElementById("
        "'fra-' + k); return [k, !e ? null : e.type === 'checkbox' ? e.checked : (e.value ?? e.innerText)]; })))"))
    held["auto_level"] = json.loads(await cdp.js("JSON.stringify(autoUi.value())"))
    print("  the fields before the run:", json.dumps(held))


async def curve_fit(cdp):
    """The curve fit of the measurement picked last with the dialog's defaults; its model added to the list, the
    measurement picked again."""
    measured = await cdp.js("FraHistory.last().id")
    await cdp.js(f"{BY_ID}('fra-hist-fit').click()")
    await until(cdp, f"!!{BY_ID}('fra-fit-dialog') && {BY_ID}('fra-fit-dialog').open", 10, "no fit dialog")
    await asyncio.sleep(1.0)
    print("  fit of:", await text(cdp, "fra-fit-of"))
    await cdp.js(f"{BY_ID}('fra-fit-go').click()")
    t0 = time.monotonic()
    while time.monotonic() - t0 < 300:
        st = await text(cdp, "fra-fit-status")
        if st.startswith("Good fit") or st.startswith("No good fit") or "refused" in st or "failed" in st:
            break
        await asyncio.sleep(0.5)
    await asyncio.sleep(1.5)
    print(f"  fit after {time.monotonic() - t0:.1f} s:", await text(cdp, "fra-fit-status"))
    print("  table:\n   ", (await text(cdp, "fra-fit-table")).replace("\n", "\n    "))
    if "fit" in SHOTS:
        # in a window tall enough to hold the whole dialog: a capture beyond the viewport lays the page out again,
        # and the dialog, which floats in the viewport, moves away from the box measured before
        await metrics(cdp, 2400)
        await asyncio.sleep(1.5)
        await shot(cdp, "fit.png", f"{BY_ID}('fra-fit-dialog')")
        await metrics(cdp, ARGS.height)
        await asyncio.sleep(1.0)
    await cdp.js(f"{BY_ID}('fra-fit-add').click()")
    await asyncio.sleep(1.0)
    await cdp.js(f"{BY_ID}('fra-fit-close').click()")
    await asyncio.sleep(0.5)
    await cdp.js(f"FraHistory.pick({measured})")
    await asyncio.sleep(1.5)
    print("  list:", await text(cdp, "fra-history-panel"))
    print("  result:", await text(cdp, "fra-result-info"))


async def run(base, may_retry=False):
    cdp_port = prc.free_port(random.randint(40001, 60000))
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-"))
    edge = subprocess.Popen([str(prc.EDGE), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}",
                             f"--window-size={ARGS.width},{ARGS.height}", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        async with ClientSession() as http:
            await prc.wait_for_page(http, base + "/")
            cdp, ws, task = await connect(http, cdp_port)
            await metrics(cdp, ARGS.height)
            await cdp.call("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": "light"}])
            await cdp.call("Page.navigate", url=base + "/fra")
            await until(cdp, "typeof status !== 'undefined' && typeof FraHistory !== 'undefined'", 30, "no FRA page")
            await until(cdp, f"(({BY_ID}('fra-devices') || {{}}).innerText || '').includes('Hz')", 30,
                        "no streams line")
            await asyncio.sleep(1.0)
            print("  streams:", await text(cdp, "fra-devices"))
            try:
                await set_up(cdp)
                if ARGS.quiet_start > 0:
                    print(f"  waiting {ARGS.quiet_start:.0f} s before the run, past the interface's usual slips")
                    await asyncio.sleep(ARGS.quiet_start)
                if ARGS.clear_counters:  # the header's Clear (header.js): a counters reset of both streams
                    await cdp.js(f"{BY_ID}('hdr-health-clear').click()")
                    await until(cdp, "((deviceState && deviceState.input && deviceState.input.counters && "
                                "deviceState.input.counters.zero_runs) ?? 0) === 0", 10, "the counters not cleared")
                    await asyncio.sleep(1.0)
                    print("  the streams' counters cleared; the gateway's status:",
                          await cdp.js("(deviceState && deviceState.status) || '(none)'"))
                before = await zero_runs(cdp)
                await run_and_wait(cdp, ARGS.timeout)
                after = await zero_runs(cdp)
                print(f"  the input's runs of exact zeros: {before} before the run, {after} after it")
                if after > before:
                    if may_retry:
                        raise Slipped()
                    print("  WARNING: the input slipped during the run; its phase steps from that moment on")
                if ARGS.fit:
                    await curve_fit(cdp)
                for plot in EXPORTS:
                    await export(cdp, plot)
                if "page" in SHOTS:
                    await shot(cdp, "page.png")
                await metrics(cdp, 2400)  # tall enough that the side column shows each panel whole
                await asyncio.sleep(1.5)
                if "setup" in SHOTS:
                    await shot(cdp, "setup.png", f"{BY_ID}('fra-form').closest('.panel')")
                if "list" in SHOTS:
                    await shot(cdp, "list.png", f"{BY_ID}('fra-history-panel')")
                await metrics(cdp, ARGS.height)
            finally:
                r = await cdp.js("fetch('/stop', {method: 'POST', headers: {'Content-Type': 'application/json'}, "
                                 "body: '{}'}).then(r => r.json()).then(j => j.message)")
                print("  output stopped:", r)
                await asyncio.sleep(0.8)
                print("  JavaScript errors:", cdp.errors or "none")
                task.cancel()
                await ws.close()
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        time.sleep(0.5)
        prc.stop_edge(profile)
        shutil.rmtree(profile, ignore_errors=True)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    if ARGS.url:
        asyncio.run(run(ARGS.url.rstrip("/")))
        return
    start = REMOTE_START.format(release=shlex.quote(ARGS.remote_release).replace("'~/", "~/'"),
                                inst=ARGS.instance, dev=shlex.quote(ARGS.device), rate=ARGS.rate)
    for attempt in range(1 + max(0, ARGS.slip_retries)):
        if attempt:
            print(f"  attempt {attempt + 1}: the programs, the browser and its profile started afresh")
        r = ssh(start, check=False)
        said = r.stdout.strip().splitlines()
        if r.returncode != 0 or not said or not said[-1].startswith("STARTED"):
            raise SystemExit(f"not started there: {r.stdout.strip()} {r.stderr.strip()}")
        _, eng, gw, port, logs = said[-1].split()
        print(f"  started there: engine {eng}, gateway {gw} on 127.0.0.1:{port} (instance {ARGS.instance}); "
              f"logs in {logs}")
        tunnel = None
        try:
            tunnel, local = open_tunnel(port)
            print(f"  tunnel: 127.0.0.1:{local} here to 127.0.0.1:{port} there")
            asyncio.run(run(f"http://127.0.0.1:{local}", may_retry=attempt < ARGS.slip_retries))
            return
        except Slipped:
            print("  the input slipped during the run: no pictures from it")
        finally:
            if tunnel is not None:
                tunnel.terminate()
                try:
                    tunnel.wait(10)
                except subprocess.TimeoutExpired:
                    tunnel.kill()
            print(ssh(REMOTE_STOP.format(gw=gw, eng=eng, logs=logs), check=False).stdout.strip())


if __name__ == "__main__":
    main()
