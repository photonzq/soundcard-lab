"""Performance profile of the pages in a headless browser (Microsoft Edge on Windows, Chrome or Chromium elsewhere, as
the checks find it), driven over the DevTools protocol, with the engine and the gateway started here (--local) or
running elsewhere and reached at a URL (--url), for example on another computer over a cable or Wi-Fi.

For each page, after a warm-up, over a window of --seconds:

- the WebSocket messages the page receives and sends, per kind (the text messages by their "type", the binary ones by
  the kind in their header: scope, spectrum, spectrogram rows, lock-in stream, output trace, output spectrum,
  persistence picture): messages and bytes per second, the average size, and the arrival intervals (mean, standard
  deviation, 95th percentile, largest) of each kind seen at least five times;
- the drawing: the animation frames in which any canvas was drawn, counted by a requestAnimationFrame loop of the
  profiler's own (so that draws made outside requestAnimationFrame count too), against all animation frames; canvas
  calls, DOM mutations and long tasks (over 50 ms);
- the renderer's main thread: the share of time in tasks, script, layout and style (Performance.getMetrics), the JS
  heap and its growth over the window;
- the browser's processes (renderer, GPU, utility, browser) by CPU in percent of one core and resident memory;
- the engine and the gateway by CPU and memory: with psutil when started here, or with perf_sampler.py run on their
  machine through --remote-cmd, a command that runs Python there with the script on its standard input.

Before the pages, the HTTP round trip of a small file is timed --rtt times (median, 95th percentile, largest). Last,
all pages are opened at once, each in a window of its own, and the processes are measured over one window. The
results go to --json and a table to the console. Nothing is played: --local opens no output stream unless --with-output.

--set PAGE:ID=VALUE (repeatable) sets a control of a page after it loads and fires its change event, as a user's choice
does, before the warm-up: --set main:persist=records:32 --set main:persist-count=sample --set main:persist-colour=map
measures the scope's persistence (colour grading), for example.

    python frontend/tools/perf_profile.py --local [--fps 30] [--seconds 15] [--json FILE]
    python frontend/tools/perf_profile.py --url http://HOST:8765 --remote-cmd "ssh USER@HOST python3 -" [--json FILE]

The gateway listens on 127.0.0.1 unless started with --host; it asks for no password, so give it the address of a
network you trust, or reach it through an SSH tunnel (ssh -L 8765:127.0.0.1:8765 USER@HOST, then --url
http://127.0.0.1:8765). The browser runs with --disable-gpu, as in the checks, unless --gpu: its canvases are then
drawn on the CPU, which a desktop browser does on the GPU.
"""
import argparse
import asyncio
import base64
import json
import shlex
import shutil
import statistics
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import psutil
from aiohttp import ClientSession, WSMsgType

CHECKS = Path(__file__).resolve().parents[1] / "checks"
sys.path.insert(0, str(CHECKS))
import page_render_check as prc  # noqa: E402
from page_render_check import Engine, EngineGone, L, gateway_command, programs  # noqa: E402

PAGES = ["/", "/generator", "/lockin", "/fra", "/sweeps", "/impedance", "/meters", "/files", "/filters", "/calibration"]
BINARY_KINDS = {1: "bin scope", 2: "bin spectrum", 3: "bin spectrogram", 4: "bin lock-in", 5: "bin output trace",
                6: "bin output spectrum", 7: "bin persistence"}
SAMPLER = (Path(__file__).resolve().parent / "perf_sampler.py").read_text(encoding="utf-8")

# Installed before the page's own scripts: counters of canvas calls, DOM mutations and long tasks, and an animation
# frame loop that counts the frames in which any canvas call happened.
INSTRUMENT = r"""
(() => {
  const P = window.__perf = {canvas: 0, drawFrames: 0, frames: 0, dom: 0, longTasks: 0, longMs: 0};
  const C = CanvasRenderingContext2D.prototype;
  for (const m of ["stroke", "fill", "fillRect", "putImageData", "drawImage", "clearRect", "fillText", "strokeRect"]) {
    const f = C[m];
    C[m] = function (...a) { P.canvas++; return f.apply(this, a); };
  }
  let last = 0;
  const raf = window.requestAnimationFrame.bind(window);
  const tick = () => { P.frames++; if (P.canvas !== last) { P.drawFrames++; last = P.canvas; } raf(tick); };
  raf(tick);
  try {
    new PerformanceObserver(l => { for (const e of l.getEntries()) { P.longTasks++; P.longMs += e.duration; } })
      .observe({type: "longtask", buffered: true});
  } catch (e) {}
  new MutationObserver(ms => { P.dom += ms.length; })
    .observe(document, {subtree: true, childList: true, characterData: true, attributes: true});
})();
"""


# A control of the page set to a value, with its change event, as a user's choice: "ok", or why not.
SET_CONTROL = """(() => { const e = document.getElementById(%s); if (!e) return "no such control";
  e.value = %s; e.dispatchEvent(new Event("change", {bubbles: true})); return "ok"; })()"""


def browser_procs(profile):
    key = str(profile).lower()
    out = []
    for p in psutil.process_iter(["name", "cmdline"]):
        try:
            if ((p.info["name"] or "").lower() in programs.BROWSER_PROCESSES
                    and key in " ".join(p.info["cmdline"] or []).lower()):
                out.append(p)
        except psutil.Error:
            pass
    return out


def proc_kind(p):
    try:
        cmd = " ".join(p.cmdline())
    except psutil.Error:
        return "gone"
    for k in ("renderer", "gpu-process", "utility"):
        if f"--type={k}" in cmd:
            return k
    return "browser" if "--type=" not in cmd else "other"


def proc_name(p):
    try:
        return p.name().removesuffix(".exe")
    except psutil.Error:
        return "gone"


class ProcWatch:
    """CPU in percent of one core, resident memory and count of a set of processes over a window, by label."""

    def __init__(self, procs, label):
        self.procs, self.label = procs, label
        self.c0, self.t0 = {}, 0.0

    def start(self):
        self.t0 = time.monotonic()
        self.c0 = {}
        for p in self.procs:
            try:
                self.c0[p.pid] = sum(p.cpu_times()[:2])
            except psutil.Error:
                pass

    def stop(self):
        dt = time.monotonic() - self.t0
        out = {}
        for p in self.procs:
            try:
                c = sum(p.cpu_times()[:2]) - self.c0.get(p.pid, 0.0)
                e = out.setdefault(self.label(p), {"cpu_pct": 0.0, "rss_mb": 0.0, "count": 0})
                e["cpu_pct"] += 100.0 * c / dt
                e["rss_mb"] += p.memory_info().rss / 1e6
                e["count"] += 1
            except psutil.Error:
                pass
        return out


def intervals(ts):
    d = sorted(b - a for a, b in zip(ts, ts[1:]))
    if len(d) < 4:
        return None
    return {"mean_ms": 1000 * statistics.fmean(d), "sd_ms": 1000 * statistics.pstdev(d),
            "p95_ms": 1000 * d[int(0.95 * (len(d) - 1))], "max_ms": 1000 * d[-1]}


def percentiles(xs):
    xs = sorted(xs)
    return {"median_ms": statistics.median(xs), "p95_ms": xs[int(0.95 * (len(xs) - 1))], "max_ms": xs[-1],
            "min_ms": xs[0]}


class Recorder:
    """The WebSocket frames the DevTools protocol reports for the page, by direction and kind."""

    def __init__(self):
        self.on = False
        self.rx, self.tx, self.times = {}, {}, {}

    def reset(self):
        self.rx, self.tx, self.times = {}, {}, {}

    def event(self, m):
        meth = m.get("method")
        if not self.on or meth not in ("Network.webSocketFrameReceived", "Network.webSocketFrameSent"):
            return
        r = m["params"]["response"]
        data = r.get("payloadData", "")
        if r.get("opcode") == 2:
            raw = base64.b64decode(data) if data else b""
            kind = BINARY_KINDS.get(struct.unpack_from("<I", raw)[0], "bin other") if len(raw) >= 4 else "bin other"
            size = len(raw)
        else:
            size = len(data.encode("utf-8"))
            try:
                kind = json.loads(data).get("type", "(no type)")
            except (ValueError, AttributeError):
                kind = "(not JSON)"
        received = meth.endswith("Received")
        e = (self.rx if received else self.tx).setdefault(kind, [0, 0])
        e[0] += 1
        e[1] += size
        if received:
            self.times.setdefault(kind, []).append(m["params"]["timestamp"])


class Cdp(prc.Cdp):
    def __init__(self, ws, recorder):
        super().__init__(ws)
        self.recorder = recorder

    async def pump(self):
        async for msg in self.ws:
            if msg.type != WSMsgType.TEXT:
                continue
            m = json.loads(msg.data)
            if "id" in m and m["id"] in self.pending:
                self.pending.pop(m["id"]).set_result(m)
                continue
            self.recorder.event(m)
            if m.get("method") == "Runtime.exceptionThrown":
                d = m["params"]["exceptionDetails"]
                self.errors.append(d.get("exception", {}).get("description", d.get("text", "")))


async def metrics(cdp):
    return {m["name"]: m["value"] for m in (await cdp.call("Performance.getMetrics"))["metrics"]}


def remote_start(cmd, seconds):
    if not cmd:
        return None
    p = subprocess.Popen(shlex.split(cmd, posix=sys.platform != "win32"), stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    p.stdin.write(f"SECONDS = {seconds}\n" + SAMPLER)
    p.stdin.close()
    return p


def remote_end(p):
    if p is None:
        return None
    out = p.stdout.read()
    p.wait(60)
    try:
        return json.loads(out.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"error": (out + p.stderr.read())[-300:]}


async def http_rtt(http, base, n):
    ts = []
    for _ in range(n):
        t0 = time.perf_counter()
        async with http.get(base + "/theme.css") as r:
            await r.read()
        ts.append(1000 * (time.perf_counter() - t0))
        await asyncio.sleep(0.05)
    return percentiles(ts)


async def window(args, cdp, rec, profile_dir, server_watch):
    """One measuring window on the page shown: the counters before and after, the frames recorded in between."""
    bw = ProcWatch(browser_procs(profile_dir), proc_kind)
    rem = remote_start(args.remote_cmd, args.seconds)
    m0, p0 = await metrics(cdp), json.loads(await cdp.js("JSON.stringify(window.__perf)"))
    rec.reset()
    rec.on = True
    bw.start()
    if server_watch:
        server_watch.start()
    t_start = time.monotonic()
    await asyncio.sleep(args.seconds)
    dt = time.monotonic() - t_start
    rec.on = False
    m1, p1 = await metrics(cdp), json.loads(await cdp.js("JSON.stringify(window.__perf)"))
    return {
        "rx": {k: {"per_s": v[0] / dt, "kB_per_s": v[1] / dt / 1e3, "avg_bytes": v[1] / max(v[0], 1),
                   "intervals": intervals(rec.times.get(k, [])) if v[0] >= 5 else None}
               for k, v in sorted(rec.rx.items(), key=lambda kv: -kv[1][1])},
        "tx": {k: {"per_s": v[0] / dt, "kB_per_s": v[1] / dt / 1e3} for k, v in rec.tx.items()},
        "rx_kB_per_s": sum(v[1] for v in rec.rx.values()) / dt / 1e3,
        "rx_msgs_per_s": sum(v[0] for v in rec.rx.values()) / dt,
        "frames_per_s": (p1["frames"] - p0["frames"]) / dt,
        "draw_frames_per_s": (p1["drawFrames"] - p0["drawFrames"]) / dt,
        "canvas_calls_per_s": (p1["canvas"] - p0["canvas"]) / dt,
        "dom_mutations_per_s": (p1["dom"] - p0["dom"]) / dt,
        "long_tasks": p1["longTasks"] - p0["longTasks"], "long_ms": p1["longMs"] - p0["longMs"],
        "main_busy_pct": 100 * (m1["TaskDuration"] - m0["TaskDuration"]) / dt,
        "script_pct": 100 * (m1["ScriptDuration"] - m0["ScriptDuration"]) / dt,
        "layout_pct": 100 * (m1["LayoutDuration"] - m0["LayoutDuration"]) / dt,
        "style_pct": 100 * (m1["RecalcStyleDuration"] - m0["RecalcStyleDuration"]) / dt,
        "heap_mb": m1["JSHeapUsedSize"] / 1e6, "heap_growth_mb": (m1["JSHeapUsedSize"] - m0["JSHeapUsedSize"]) / 1e6,
        "nodes": m1.get("Nodes"),
        "browser": bw.stop(),
        "server": server_watch.stop() if server_watch else remote_end(rem),
    }


async def profile(args, base, profile_dir, server_watch):
    rec = Recorder()
    results = {"base": base, "fps": args.fps, "persist_rate": args.persist_rate, "seconds": args.seconds, "pages": {}}
    async with ClientSession() as http:
        t0 = time.monotonic()
        while True:
            try:
                targets = await (await http.get(f"http://127.0.0.1:{args.cdp_port}/json/list")).json()
                page = next(t for t in targets if t.get("type") == "page")
                break
            except (OSError, StopIteration, ValueError):
                if time.monotonic() - t0 > 20:
                    raise
                await asyncio.sleep(0.3)
        ws = await http.ws_connect(page["webSocketDebuggerUrl"], max_msg_size=256 * 1024 * 1024)
        cdp = Cdp(ws, rec)
        task = asyncio.create_task(cdp.pump())
        for method in ("Runtime.enable", "Page.enable", "Performance.enable", "Network.enable"):
            await cdp.call(method)
        await cdp.call("Emulation.setDeviceMetricsOverride", width=args.width, height=args.height,
                       deviceScaleFactor=1, mobile=False)
        await cdp.call("Page.addScriptToEvaluateOnNewDocument", source=INSTRUMENT)
        await prc.wait_for_page(http, base + "/")
        results["http_rtt"] = await http_rtt(http, base, args.rtt)
        print(f"HTTP round trip over {args.rtt}: " + ", ".join(f"{k} {v:.1f}" for k, v in results["http_rtt"].items()))
        for path in args.pages:
            await cdp.call("Page.navigate", url=base + path)
            if args.settings.get(path):
                await asyncio.sleep(1.5)  # the page connected and took its first state
                for ident, value in args.settings[path]:
                    done = await cdp.js(SET_CONTROL % (json.dumps(ident), json.dumps(value)))
                    print(f"  {path}: set {ident} = {value}: {done}")
            await asyncio.sleep(args.warmup)
            r = await window(args, cdp, rec, profile_dir, server_watch)
            r["errors"] = list(cdp.errors)
            cdp.errors.clear()
            results["pages"][path] = r
            print_page(path, r)
        if not args.no_all:
            # every page at once, each in a window of its own so that none runs as a hidden, throttled tab
            tabs = []
            for path in args.pages:
                tabs.append((await cdp.call("Target.createTarget", url=base + path, newWindow=True))["targetId"])
            await asyncio.sleep(args.warmup + 2)
            bw = ProcWatch(browser_procs(profile_dir), proc_kind)
            rem = remote_start(args.remote_cmd, args.seconds)
            bw.start()
            if server_watch:
                server_watch.start()
            await asyncio.sleep(args.seconds)
            results["all_pages_at_once"] = {"pages": len(tabs) + 1, "browser": bw.stop(),
                                            "server": server_watch.stop() if server_watch else remote_end(rem)}
            for t in tabs:
                await cdp.call("Target.closeTarget", targetId=t)
            a = results["all_pages_at_once"]
            print(f"all {a['pages']} pages at once: browser "
                  f"{sum(v['cpu_pct'] for v in a['browser'].values()):.1f}% / "
                  f"{sum(v['rss_mb'] for v in a['browser'].values()):.0f} MB; server {json.dumps(a['server'])}")
        task.cancel()
    return results


def fmt_server(srv, k):
    e = (srv or {}).get(k) or {}
    return f"{e.get('cpu_pct', float('nan')):5.1f}% {e.get('rss_mb', float('nan')):6.1f} MB"


def print_page(path, r):
    br = sum(v["cpu_pct"] for v in r["browser"].values())
    print(f"{path:13} rx {r['rx_msgs_per_s']:6.1f} msg/s {r['rx_kB_per_s']:8.1f} kB/s | drawn {r['draw_frames_per_s']:5.1f} "
          f"of {r['frames_per_s']:5.1f} frames/s | main {r['main_busy_pct']:5.1f}% (script {r['script_pct']:4.1f}, "
          f"layout {r['layout_pct']:4.1f}, style {r['style_pct']:4.1f}) | long {r['long_tasks']} | heap "
          f"{r['heap_mb']:5.1f} MB ({r['heap_growth_mb']:+.2f}) | browser {br:5.1f}% | engine "
          f"{fmt_server(r['server'], 'engine')} | gateway {fmt_server(r['server'], 'gateway')}")
    for k, v in list(r["rx"].items())[:8]:
        iv = v["intervals"]
        ivs = (f"  every {iv['mean_ms']:6.1f} ms (sd {iv['sd_ms']:5.1f}, p95 {iv['p95_ms']:6.1f}, max {iv['max_ms']:6.1f})"
               if iv else "")
        print(f"    {k:20} {v['per_s']:6.1f}/s {v['kB_per_s']:8.2f} kB/s {v['avg_bytes']:8.0f} B{ivs}")
    if r["errors"]:
        print("    page errors:", r["errors"][:3])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--local", action="store_true", help="start the engine and the gateway here")
    ap.add_argument("--url", default=None, help="the address of a gateway that runs elsewhere")
    ap.add_argument("--remote-cmd", default=None,
                    help="a command that runs Python on the gateway's machine with a script on its standard input")
    ap.add_argument("--pages", nargs="+", default=None,
                    help="the pages by name: main (the scope and spectrum page), generator, lockin, fra, sweeps, "
                         "impedance, meters, files, filters, calibration (default: all ten); a leading slash is "
                         "allowed where the shell leaves it alone")
    ap.add_argument("--fps", type=float, default=30, help="--local: the gateway's --fps")
    ap.add_argument("--persist-rate", type=float, default=10,
                    help="--local: the gateway's --persist-rate (persistence pictures per second at most)")
    ap.add_argument("--port", type=int, default=8797, help="--local: the gateway's port")
    ap.add_argument("--cdp-port", type=int, default=9373)
    ap.add_argument("--seconds", type=float, default=15.0, help="the measuring window per page")
    ap.add_argument("--warmup", type=float, default=4.0)
    ap.add_argument("--rtt", type=int, default=50, help="HTTP round trips to time")
    ap.add_argument("--width", type=int, default=1600)
    ap.add_argument("--height", type=int, default=1000)
    ap.add_argument("--with-output", action="store_true", help="--local: open the output stream too (nothing plays)")
    ap.add_argument("--gpu", action="store_true", help="let the browser use the GPU (the checks use --disable-gpu)")
    ap.add_argument("--no-all", action="store_true", help="skip the window with every page open at once")
    ap.add_argument("--set", action="append", default=[], metavar="PAGE:ID=VALUE",
                    help="set a control of a page after it loads (repeatable), e.g. main:persist=records:32")
    ap.add_argument("--json", default=None, help="write the results here")
    args = ap.parse_args()
    if not args.local and not args.url:
        ap.error("give --local or --url")
    args.settings = {}
    for s in args.set:
        page, _, rest = s.partition(":")
        ident, eq, value = rest.partition("=")
        if not eq or not ident:
            ap.error(f"--set {s!r}: give PAGE:ID=VALUE")
        path = "/" if page.strip("/") in ("", "main", "index") else "/" + page.strip("/")
        args.settings.setdefault(path, []).append((ident, value))
    if args.pages is None:
        args.pages = PAGES
    else:
        pages = []
        for name in args.pages:
            path = "/" if name.strip("/") in ("", "main", "index") else "/" + name.strip("/")
            if path not in PAGES:
                ap.error(f"no page {name!r} (a path the shell rewrote? give the names without slashes)")
            pages.append(path)
        args.pages = pages
    profile_dir = Path(tempfile.mkdtemp(prefix="scm-perf-browser-"))
    logs = Path(tempfile.mkdtemp(prefix="scm-perf-logs-"))
    eng = gw = browser = None
    server_watch = None
    try:
        if args.local:
            eargs = ["--capture-shared"] + (["--render-shared"] if args.with_output else ["--no-render"])
            eng = subprocess.Popen([str(prc.engine_bin() / programs.ENGINE)] + eargs,
                                   stdout=open(logs / "engine.txt", "w"), stderr=subprocess.STDOUT)
            t0 = time.monotonic()
            while True:
                try:
                    Engine("perf-probe").connect().close()
                    break
                except EngineGone:
                    if eng.poll() is not None or time.monotonic() - t0 > 10:
                        raise RuntimeError(f"the engine did not start; its output is in {logs / 'engine.txt'}")
                    time.sleep(0.2)
            gw = subprocess.Popen(gateway_command() + ["--port", str(args.port), "--fps", str(args.fps),
                                                       "--persist-rate", str(args.persist_rate)],
                                  stdout=open(logs / "gateway.txt", "w"), stderr=subprocess.STDOUT)
            server_watch = ProcWatch([psutil.Process(eng.pid), psutil.Process(gw.pid)], proc_name)
            base = f"http://127.0.0.1:{args.port}"
        else:
            base = args.url.rstrip("/")
        args.cdp_port = prc.free_port(args.cdp_port)
        flags = [*programs.BROWSER_FLAGS, "--headless=new", "--no-first-run", "--no-default-browser-check",
                 "--disable-extensions", "--mute-audio", f"--remote-debugging-port={args.cdp_port}",
                 f"--user-data-dir={profile_dir}", f"--window-size={args.width},{args.height}", "about:blank"]
        if not args.gpu:
            flags.insert(0, "--disable-gpu")
        browser = subprocess.Popen([str(prc.EDGE), *flags], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        res = asyncio.run(profile(args, base, profile_dir, server_watch))
        res.update(settings={p: [f"{i}={v}" for i, v in s] for p, s in args.settings.items()})
        res.update(mode="local" if args.local else "remote", browser_program=Path(str(prc.EDGE)).name, gpu=args.gpu,
                   machine=psutil.cpu_count(), with_output=args.with_output)
        if args.json:
            Path(args.json).write_text(json.dumps(res, indent=1), encoding="utf-8")
            print("results in", args.json)
    finally:
        if browser is not None:
            browser.terminate()
        if gw is not None:
            gw.terminate()
            gw.wait(5)
        if eng is not None:
            try:
                e = Engine("perf-stop").connect()
                e.command(L.CMD_SHUTDOWN)
                e.close()
                eng.wait(10)
            except Exception:
                eng.terminate()
        time.sleep(0.5)
        prc.stop_edge(profile_dir)
        shutil.rmtree(profile_dir, ignore_errors=True)
        shutil.rmtree(logs, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
