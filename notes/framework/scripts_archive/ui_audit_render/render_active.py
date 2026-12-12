"""Screenshots of the pages while they measure, for a usability review by eye (ui_audit.md, "The active pass"): the
engine (both streams in shared mode) and a gateway built from this checkout, the pages in a headless Microsoft Edge with a
fresh profile, driven through their own controls as a user would: the tone started on the main page; the Generator and
the Meters seen with it; a lock-in demodulator set; a high-pass applied on the Filters page; the tone stopped; a stepped
sine and a 1 s sweep on the FRA page; a short level sweep on the Sweeps page; an impedance sweep of 10 points; the Files
and Calibration pages; then every page again at 1100 x 760 as left. The sound goes from the computer's output to its
input through the air (no cable), at the pages' default levels, about a minute in all. At the end the demodulator, the
filter and the tone are switched off, and the engine and gateway this script started are stopped.

    python render_active.py --engine <engine.exe> --gateway <gateway.exe> --out <folder> [--port 8791]
"""
import argparse
import asyncio
import base64
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO / "frontend" / "checks"))
sys.path.insert(0, str(REPO / "frontend"))
import page_render_check as prc  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402

CDP = 9312
WIDE, NARROW = (1536, 864), (1100, 760)

CLICK = "(id => { const b = document.getElementById(id); if (!b || b.disabled) return false; b.click(); return true; })"
SET = ("((id, v) => { const e = document.getElementById(id); if (!e) return null; if (e.type === 'checkbox') e.checked = v;"
       " else e.value = v; e.dispatchEvent(new Event('input')); e.dispatchEvent(new Event('change')); return true; })")
CLICK_TEXT = ("(t => { const b = [...document.querySelectorAll('button')].find(x => x.textContent.trim() === t"
              " && !x.disabled && x.offsetParent !== null); if (!b) return false; b.click(); return true; })")


def engine_pid():
    try:
        e = Engine("ui-active-probe").connect()
        pid = e.pid
        e.close()
        return pid
    except (EngineGone, FileNotFoundError, ValueError, OSError):
        return None


class Tab:
    def __init__(self, http, port, out):
        self.http, self.port, self.out = http, port, out
        self.cdp = self.ws = self.task = self.id = None

    async def open(self, page, size):
        async with self.http.put(f"http://127.0.0.1:{CDP}/json/new?about:blank") as r:
            tgt = await r.json()
        self.id = tgt["id"]
        self.ws = await self.http.ws_connect(tgt["webSocketDebuggerUrl"], max_msg_size=0)
        self.cdp = prc.Cdp(self.ws)
        self.task = asyncio.create_task(self.cdp.pump())
        await self.cdp.call("Page.enable")
        await self.cdp.call("Runtime.enable")
        await self.cdp.call("Emulation.setDeviceMetricsOverride", width=size[0], height=size[1], deviceScaleFactor=1,
                            mobile=False)
        await self.cdp.call("Page.navigate", url=f"http://127.0.0.1:{self.port}{page}")
        await asyncio.sleep(2.5)
        return self

    async def js(self, expr):
        return await self.cdp.js(expr)

    async def click(self, el_id):
        ok = await self.js(f"{CLICK}({el_id!r})")
        print(f"    click {el_id}: {'done' if ok else 'not there or disabled'}")
        return ok

    async def click_text(self, text):
        ok = await self.js(f"{CLICK_TEXT}({text!r})")
        print(f"    click '{text}': {'done' if ok else 'not found'}")
        return ok

    async def set(self, el_id, value):
        import json
        return await self.js(f"{SET}({el_id!r}, {json.dumps(value)})")

    async def until(self, expr, timeout, what):
        t0 = time.monotonic()
        while time.monotonic() - t0 < timeout:
            if await self.js(expr):
                return True
            await asyncio.sleep(0.5)
        print(f"    {what}: not reached in {timeout} s")
        return False

    async def shot(self, name, full=False):
        params = {"format": "png"}
        if full:
            size = await self.js("[document.documentElement.scrollWidth, document.documentElement.scrollHeight]")
            params.update(captureBeyondViewport=True, clip={"x": 0, "y": 0, "width": size[0], "height": size[1],
                                                             "scale": 1})
        r = await self.cdp.call("Page.captureScreenshot", **params)
        Path(self.out / f"{name}.png").write_bytes(base64.b64decode(r["data"]))
        errs = f"; page errors {self.cdp.errors}" if self.cdp.errors else ""
        print(f"  shot {name}{errs}")

    async def close(self):
        if self.task:
            self.task.cancel()
        if self.ws is not None:
            await self.ws.close()
        try:
            async with self.http.get(f"http://127.0.0.1:{CDP}/json/close/{self.id}"):
                pass
        except Exception:
            pass


async def run(args):
    out = Path(args.out)
    async with ClientSession() as http:
        await prc.wait_for_page(http, f"http://127.0.0.1:{args.port}/")
        T = lambda: Tab(http, args.port, out)  # noqa: E731

        print("main page: the tone started")
        t = await T().open("/", WIDE)
        await t.click("tone-toggle")
        await asyncio.sleep(3)
        await t.shot("main_tone")
        await t.close()
        for page, name in (("/generator", "generator_tone"), ("/meters", "meters_tone")):
            t = await T().open(page, WIDE)
            await asyncio.sleep(1.5)
            await t.shot(name)
            await t.close()

        print("lock-in: demodulator 1 set at its defaults (1 kHz, input 1)")
        t = await T().open("/lockin", WIDE)
        await t.click("li-set")
        await asyncio.sleep(5)
        await t.shot("lockin_on")
        await t.close()

        print("filters: a high-pass applied")
        t = await T().open("/filters", WIDE)
        await t.set("f-highpass-on", True)
        await asyncio.sleep(0.5)
        await t.click("f-apply")
        await asyncio.sleep(2)
        await t.shot("filters_applied")
        await t.close()

        print("main page: the tone stopped")
        t = await T().open("/", WIDE)
        await t.click("tone-toggle")
        await asyncio.sleep(1)
        await t.shot("main_stopped")
        await t.close()

        print("FRA: a stepped sine of 12 points")
        t = await T().open("/fra", WIDE)
        await t.set("fra-points", 12)
        await t.click("fra-start")
        await asyncio.sleep(2.5)
        await t.shot("fra_stepped_running")
        await t.until("!document.getElementById('fra-start').disabled", 60, "stepped sine done")
        await asyncio.sleep(1)
        await t.shot("fra_stepped_done")
        print("FRA: a 1 s sweep")
        await t.set("fra-method", "impulse")
        await t.set("fra-sweep", 1)
        await asyncio.sleep(0.5)
        await t.click("fra-start")
        await asyncio.sleep(1.5)
        await t.shot("fra_sweep_running")
        await t.until("!document.getElementById('fra-start').disabled", 60, "sweep done")
        await asyncio.sleep(2.5)
        await t.shot("fra_sweep_done")
        await t.close()

        print("Sweeps: -40 to -20 dBFS in steps of 4 dB")
        t = await T().open("/sweeps", WIDE)
        await t.set("sw-lstart", -40)
        await t.set("sw-lstop", -20)
        await t.set("sw-lstep", 4)
        await asyncio.sleep(0.5)
        await t.click("sw-start")
        await asyncio.sleep(3)
        await t.shot("sweeps_running")
        await t.until("!document.getElementById('sw-start').disabled", 90, "level sweep done")
        await asyncio.sleep(1)
        await t.shot("sweeps_done")
        await t.close()

        print("Impedance: a sweep of 10 points")
        t = await T().open("/impedance", WIDE)
        await t.set("imp-points", 10)
        await asyncio.sleep(0.5)
        await t.click("imp-measure")
        await asyncio.sleep(3)
        await t.shot("impedance_running")
        await t.until("!document.getElementById('imp-measure').disabled", 60, "impedance sweep done")
        await asyncio.sleep(1)
        await t.shot("impedance_done")
        await t.close()

        for page, name in (("/files", "files_after"), ("/calibration", "calibration_after")):
            t = await T().open(page, WIDE)
            await t.shot(name)
            await t.close()

        print("every page at 1100 x 760 as left (the tone on again for the main page, the Generator and the Meters)")
        t = await T().open("/", NARROW)
        await t.click("tone-toggle")
        await asyncio.sleep(3)
        await t.shot("main_tone_1100")
        await t.close()
        for page in ("/generator", "/meters", "/lockin", "/filters", "/fra", "/sweeps", "/impedance", "/files",
                     "/calibration"):
            t = await T().open(page, NARROW)
            await asyncio.sleep(1.5)
            await t.shot(page.strip("/") + "_1100")
            await t.close()

        print("switching off what the run set: the tone, the demodulator, the filter")
        t = await T().open("/", WIDE)
        await t.click("tone-toggle")
        await t.close()
        t = await T().open("/lockin", WIDE)
        await t.click_text("Demodulator off")
        await t.close()
        t = await T().open("/filters", WIDE)
        await t.click_text("Switch off")
        await asyncio.sleep(1)
        await t.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True)
    ap.add_argument("--gateway", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--port", type=int, default=8791)
    args = ap.parse_args()
    if engine_pid() is not None:
        print("an engine already runs; not started")
        return 2
    Path(args.out).mkdir(parents=True, exist_ok=True)
    logs = Path(tempfile.mkdtemp(prefix="scm-ui-active-"))
    elog, glog = open(logs / "engine.txt", "w"), open(logs / "gateway.txt", "w")
    eng = subprocess.Popen([args.engine, "--capture-shared", "--render-shared"], stdout=elog, stderr=subprocess.STDOUT)
    gw = edge = None
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-"))
    try:
        t0 = time.monotonic()
        while engine_pid() != eng.pid:
            if eng.poll() is not None or time.monotonic() - t0 > 10:
                raise RuntimeError(f"the engine did not start; see {logs / 'engine.txt'}")
            time.sleep(0.2)
        time.sleep(1.0)
        gw = subprocess.Popen([args.gateway, "--local-only", "--web", str(REPO / "frontend" / "web"), "--port",
                               str(args.port)], stdout=glog, stderr=subprocess.STDOUT)
        edge = subprocess.Popen([str(prc.EDGE), "--headless=new", "--disable-gpu", "--no-first-run",
                                 "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                                 f"--remote-debugging-port={CDP}", f"--user-data-dir={profile}", "about:blank"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        asyncio.run(run(args))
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
            e = Engine("ui-active-stop").connect()
            if e.pid == eng.pid:
                print("engine:", e.command(L.CMD_SHUTDOWN)["reply"])
            e.close()
            eng.wait(10)
        except Exception as ex:
            print(f"engine did not stop by command ({ex}); terminating it")
            eng.terminate()
        elog.close()
        glog.close()
        shutil.rmtree(profile, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
