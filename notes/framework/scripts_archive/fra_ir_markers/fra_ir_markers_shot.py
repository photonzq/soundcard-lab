"""A screenshot of the FRA page's Impulse response plot with its harmonic markers, H1 over the peak and H2 to H5 ahead of
it, and its time axis titled with its direction (frontend/web/fra.js, drawImpulse). The pages are served statically by
zoom_render_check.py's server, with no gateway and no engine, to a headless Microsoft Edge with a fresh temporary
profile; a synthetic impulse kept from 0.8 s ahead of its peak, with small responses at the harmonics' places, and a
fra_harmonics with the 2nd to the 5th harmonic are put into the page, which then draws the whole record. Prints the
texts the plot drew and saves the panel.

Usage: python fra_ir_markers_shot.py <repository root> <out dir>
"""
import asyncio
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(sys.argv[1])
OUT = Path(sys.argv[2])
sys.path.insert(0, str(REPO / "frontend"))
sys.path.insert(0, str(REPO / "frontend" / "checks"))
import zoom_render_check as zr  # noqa: E402
from aiohttp import ClientSession, web  # noqa: E402
from scm_client import programs  # noqa: E402

# A logarithmic sweep's impulse: the linear response at frame 0 and the harmonics' smaller responses at their places,
# the offsets of fra_page_check.js's harmonics (L = 0.43 s: -298, -472, -596 and -692 ms).
INJECT = """(() => {
  method.value = 'impulse'; method.dispatchEvent(new Event('change'));
  const rate = 48000, first = -0.8 * rate, end = 0.1 * rate;
  const offsets = [[2, -298], [3, -472], [4, -596], [5, -692]];
  impulse = {type: 'fra_impulse', run: 8, sample_rate: rate, first_frame: first, end_frame: end, peak_frame: 0,
             response: 0, reference: -1, output: 0, excitation: 0};
  const at = (k, f0, a) => (k < f0 ? 0 : a * Math.exp(-(k - f0) / 300) * Math.cos(2 * Math.PI * 1000 * (k - f0) / rate));
  impulseSamples = Float32Array.from({length: end - first}, (_, i) => { const k = i + first;
    let v = at(k, 0, 0.5);
    for (const [h, ms] of offsets) v += at(k, ms * rate / 1000, 0.5 * Math.pow(10, -(25 + 5 * h) / 20));
    return v; });
  // as fra_page_check.js's harmonics message: levels at four frequencies, the 4th and the 5th not read
  sweepHarmonics = {type: 'fra_harmonics', run: 8, low_hz: 100, high_hz: 1000, sample_rate: rate,
    rate_constant_s: 0.43, highest: 5, freq_hz: [100, 200, 400, 800], thd_dbc: [-40, -45, null, null],
    thd_noise_dbc: [-50, -51, null, null], cut: [], message: '',
    harmonics: offsets.map(([k, ms]) => ({k, offset_ms: ms, low_hz: 154, high_hz: 477,
      dbc: k < 4 ? [-36 - 5 * k, -41 - 5 * k, null, null] : [null, null, null, null],
      noise_dbc: [null, null, null, null]}))};
  fullImpulse = true;
  const n = 41, f = Array.from({length: n}, (_, k) => 20 * Math.pow(1000, k / (n - 1)));
  gatedResult = {type: 'fra_result', run: 8, method: 'impulse', output: 0, response: 0, reference: -1,
    normalized: false, level_dbfs: -20, sample_rate: rate, sweep_s: 3, excitation: 0, start_ms: -5, end_ms: 50,
    rows: [f, f.map(() => 0), f.map(x => -x / 100)]};
  showResult(gatedResult);
  requestDraw(['impulse']);
  return impulseSamples.length;
})()"""


async def browse(port, cdp_port):
    async with ClientSession() as session:
        t0 = time.monotonic()
        while True:
            try:
                targets = await (await session.get(f"http://127.0.0.1:{cdp_port}/json/list")).json()
                page = next(t for t in targets if t.get("type") == "page")
                break
            except (OSError, StopIteration, ValueError):
                if time.monotonic() - t0 > 20:
                    raise
                await asyncio.sleep(0.3)
        ws = await session.ws_connect(page["webSocketDebuggerUrl"], max_msg_size=64 * 1024 * 1024)
        cdp = zr.Cdp(ws)
        task = asyncio.create_task(cdp.pump())
        for domain in ("Runtime", "Log", "Page"):
            await cdp.call(f"{domain}.enable")
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1100, deviceScaleFactor=1, mobile=False)
        await cdp.call("Page.navigate", url=f"http://127.0.0.1:{port}/fra")
        t0 = time.monotonic()
        while not await cdp.js("typeof drawImpulse === 'function' && typeof showResult === 'function'"):
            if time.monotonic() - t0 > 20:
                raise TimeoutError("the FRA page did not load")
            await asyncio.sleep(0.2)
        print("  samples:", await cdp.js(INJECT))
        await asyncio.sleep(1.0)
        texts = await cdp.js("""(() => { const c = impulsePlot.ctx, got = [], f = c.fillText;
            c.fillText = function (t, x, y) { got.push(String(t)); return f.apply(this, arguments); };
            drawImpulse(); c.fillText = f; return JSON.stringify(got); })()""")
        print("  texts drawn:", texts)
        await cdp.shot(OUT / "fra_ir_markers.png", "#fra-impulse-panel")
        print("  exceptions:", cdp.exceptions or "none")
        task.cancel()
        await ws.close()


async def run(port, cdp_port):
    runner = web.AppRunner(zr.pages_app())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    try:
        await browse(port, cdp_port)
    finally:
        await runner.cleanup()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    port, cdp_port = zr.free_port(8793), zr.free_port(9249)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    edge = subprocess.Popen([str(programs.browser()), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}",
                             "--window-size=1600,1100", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(run(port, cdp_port))
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    main()
