import asyncio
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from aiohttp import ClientSession

root = Path(__file__).resolve().parents[4]
out = (Path(os.environ["SCM_FRA_BROWSER_DIR"]) if "SCM_FRA_BROWSER_DIR" in os.environ
       else Path(tempfile.mkdtemp(prefix="scm-fra-browser-")))
out.mkdir(parents=True, exist_ok=True)
print(f"Browser artifacts in {out}")
sys.path.insert(0, str(root / "frontend" / "checks"))
from page_render_check import Cdp, EDGE, Engine, EngineGone, L, engine_bin

port, cdp_port = 18775, 19345
base = f"http://127.0.0.1:{port}"


async def until(cdp, expr, timeout=18):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if await cdp.js(expr):
            return
        await asyncio.sleep(0.12)
    raise TimeoutError(expr)


async def browser():
    async with ClientSession() as session:
        for _ in range(100):
            try:
                async with session.get(f"http://127.0.0.1:{cdp_port}/json/list") as response:
                    tabs = await response.json()
                page = next(t for t in tabs if t["type"] == "page")
                async with session.get(base + "/fra") as response:
                    assert response.status == 200
                break
            except (OSError, StopIteration):
                await asyncio.sleep(0.15)
        else:
            raise RuntimeError("Test HTTP endpoints did not start.")
        async with session.ws_connect(page["webSocketDebuggerUrl"], max_msg_size=64 * 1024 * 1024) as ws:
            cdp = Cdp(ws)
            pump = asyncio.create_task(cdp.pump())
            try:
                await cdp.call("Runtime.enable")
                await cdp.call("Log.enable")
                await cdp.call("Page.enable")
                await cdp.call("Emulation.setDeviceMetricsOverride", width=1460, height=960,
                               deviceScaleFactor=1, mobile=False)
                await cdp.call("Page.navigate", url=base + "/fra")
                await until(cdp, "document.getElementById('fra-start')?.disabled === false")
                assert await cdp.js("!document.getElementById('fra-wrap-phase').checked")
                assert await cdp.js("unwrapPhase([0, 170, -170, 0, null, 174, -176], 3)") == [
                    -360, -190, -170, 0, None, 174, 184]
                await cdp.js("document.getElementById('fra-start').click()")
                await until(cdp, "document.getElementById('fra-message').textContent.includes('Measurement complete')")
                await cdp.shot(out / "fra-single.png")
                one = await cdp.js("({samples: result.rows[0].length, normalized: result.normalized, "
                                   "anchor: result.rows[0].indexOf(1000), "
                                   "db: result.rows[1][result.rows[0].indexOf(1000)], "
                                   "degrees: result.rows[2][result.rows[0].indexOf(1000)]})")
                assert one["samples"] == 21 and one["normalized"] and one["anchor"] >= 0 and one["db"] == one["degrees"] == 0
                print("Default one-channel browser measurement:", one)
                await cdp.js("document.getElementById('fra-mode').value = 'pair'; "
                             "document.getElementById('fra-mode').dispatchEvent(new Event('change'));"
                             "document.getElementById('fra-points').value = 8; "
                             "document.getElementById('fra-start').click()")
                await until(cdp, "result?.reference === 0 && result?.response === 1")
                await cdp.shot(out / "fra-two-channel.png")
                await cdp.js("window.csvText = null; window.lastDownload = null; URL.createObjectURL = blob => { "
                             "blob.text().then(text => window.csvText = text); return 'about:blank'; }; "
                             "HTMLAnchorElement.prototype.click = function () { window.lastDownload = this.href; }; "
                             "document.getElementById('fra-export').click()")
                await until(cdp, "window.csvText !== null")
                csv = await cdp.js("window.csvText")
                assert csv.splitlines()[0] == "frequency_hz,h1_db,h1_phase_deg,h2_db,h2_phase_deg,coherence"
                assert len(csv.splitlines()) == 9
                (out / "fra-two-channel.csv").write_text(csv, encoding="utf-8", newline="")
                print("Two-channel browser measurement: 8 points and correct CSV headers.")
                await cdp.call("Emulation.setDeviceMetricsOverride", width=410, height=900,
                               deviceScaleFactor=1, mobile=True)
                await asyncio.sleep(0.35)
                await cdp.shot(out / "fra-narrow.png")
                dims = await cdp.js("({viewport: document.documentElement.clientWidth, "
                                    "content: document.documentElement.scrollWidth})")
                assert dims["viewport"] >= dims["content"], dims
                print("Narrow viewport:", dims)
                await cdp.call("Emulation.setDeviceMetricsOverride", width=1460, height=960,
                               deviceScaleFactor=1, mobile=False)
                await cdp.js("document.getElementById('fra-method').value = 'impulse'; "
                             "document.getElementById('fra-method').dispatchEvent(new Event('change')); ")
                assert await cdp.js("el('excitation').options.length === 7 && !el('sweep').hidden")
                await cdp.js("el('excitation').value = '4'; el('excitation').dispatchEvent(new Event('change'))")
                assert await cdp.js("!el('order').hidden && el('sweep').hidden")
                await cdp.js("el('excitation').value = '6'; el('excitation').dispatchEvent(new Event('change'))")
                assert await cdp.js("!el('trigger').hidden && el('output').disabled && el('sweep').hidden")
                await cdp.js("el('excitation').value = '0'; el('excitation').dispatchEvent(new Event('change')); "
                             "el('start').click()")
                await until(cdp, "gatedResult?.method === 'impulse'")
                assert await cdp.js("!document.getElementById('fra-impulse-panel').hidden && "
                                    "document.getElementById('fra-coherence-panel').hidden")
                await cdp.shot(out / "fra-impulse.png")
                assert await cdp.js("document.getElementById('fra-wav').tagName") == "BUTTON"
                await cdp.js("document.getElementById('fra-wav').click()")
                wav_url = await cdp.js("window.lastDownload")
                assert wav_url.startswith(base + "/fra/impulse/") and wav_url.endswith("?wav=1")
                async with session.get(wav_url) as wav:
                    assert wav.status == 200 and wav.content_type == "audio/wav"
                    assert (await wav.read())[:4] == b"RIFF"
                await cdp.js("document.getElementById('fra-zoom').click();"
                             "document.getElementById('fra-wrap-phase').click();"
                             "document.getElementById('fra-at-peak').checked = true;"
                             "document.getElementById('fra-apply-gate').click()")
                await until(cdp, "gatedResult.at_peak")
                assert await cdp.js("document.getElementById('fra-zoom').textContent === 'Fit gate'")
                await cdp.shot(out / "fra-impulse-full.png")
                print("Impulse page: full-resolution phase, wrapping, gate and WAV button verified.")
                assert not cdp.errors, cdp.errors
            finally:
                pump.cancel()


engine = gateway = edge = client = None
with (out / "browser-engine.txt").open("w") as elog, (out / "browser-gateway.txt").open("w") as glog:
    try:
        engine = subprocess.Popen([str(engine_bin() / "engine.exe"),
            "--capture-shared", "--render-shared"], stdout=elog, stderr=subprocess.STDOUT)
        for _ in range(60):
            try:
                client = Engine("fra-browser").connect()
            except EngineGone:
                time.sleep(0.15)
                continue
            assert client.pid == engine.pid
            break
        else:
            raise RuntimeError("Test engine did not start.")
        gateway = subprocess.Popen([sys.executable, str(root / "frontend/gateway.py"), "--port", str(port)],
                                   stdout=glog, stderr=subprocess.STDOUT)
        with tempfile.TemporaryDirectory(prefix="scm-fra-edge-") as profile:
            edge = subprocess.Popen([str(EDGE), "--headless=new", "--disable-gpu", "--no-first-run",
                "--disable-extensions", "--no-default-browser-check", "--mute-audio", f"--user-data-dir={profile}",
                f"--remote-debugging-port={cdp_port}", "about:blank"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                asyncio.run(browser())
            finally:
                edge.terminate()
                edge.wait(5)
                time.sleep(0.5)
    finally:
        if gateway is not None:
            gateway.terminate()
            gateway.wait(5)
        if client is not None and client.pid == engine.pid:
            client.command(L.CMD_SHUTDOWN)
            client.close()
            engine.wait(5)
        if engine is not None and engine.poll() is None:
            engine.terminate()
            engine.wait(5)
