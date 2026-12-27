"""Screenshots of the pages in the dark theme (framework_plan.md, Section 165.7), for a look by eye. The pages are served
statically by zoom_render_check.py's server, with no gateway and no engine, to a headless Microsoft Edge with a fresh
temporary profile; before each page loads, the browser's display settings are given the choice Dark (the key
"scm-display", the field theme), as the gear's Theme row stores it. Each page is drawn at 1440 x 900 and saved as
dark_<page>.png; the main page is saved once more with the gear's dialog open (dark_index_settings.png) and once in
the light theme for comparison (light_index.png). Prints each page's data-theme and its exceptions.

Usage: python dark_shots.py <repository root> <out dir>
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

PAGES = ["index", "fra", "generator", "lockin", "meters", "sweeps", "impedance", "filters", "files", "calibration",
         "correlation", "waterfall", "xy", "zoomspectrum"]


async def shoot(cdp, port, name, theme, out_name, open_gear=False):
    await cdp.call("Page.navigate", url=f"http://127.0.0.1:{port}/")  # an origin page to write the storage on
    await asyncio.sleep(0.3)
    await cdp.js(f"localStorage.setItem('scm-display', JSON.stringify({{theme: '{theme}'}})); 1")
    await cdp.call("Page.navigate", url=f"http://127.0.0.1:{port}/{name}")
    t0 = time.monotonic()
    while not await cdp.js("document.readyState === 'complete'"):
        if time.monotonic() - t0 > 20:
            raise TimeoutError(name)
        await asyncio.sleep(0.2)
    await asyncio.sleep(1.2)
    if open_gear:
        await cdp.js("document.getElementById('hdr-settings-open')?.click(); 1")
        await asyncio.sleep(0.6)
    got = await cdp.js("document.documentElement.dataset.theme || '(none)'")
    await cdp.shot(OUT / out_name)
    print(f"  {name} ({theme}): data-theme {got}")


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
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1440, height=900, deviceScaleFactor=1, mobile=False)
        for name in PAGES:
            await shoot(cdp, port, name, "dark", f"dark_{name}.png")
        await shoot(cdp, port, "index", "dark", "dark_index_settings.png", open_gear=True)
        await shoot(cdp, port, "index", "light", "light_index.png")
        print("  exceptions:", cdp.exceptions or "none")
        task.cancel()
        await ws.close()


async def run(port, cdp_port):
    app = zr.pages_app()

    async def root(request):  # an empty page of the same origin, to write localStorage before a page loads
        return web.Response(text="<!DOCTYPE html><title>origin</title>", content_type="text/html")
    app.router.add_get("/", root)
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    try:
        await browse(port, cdp_port)
    finally:
        await runner.cleanup()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    port, cdp_port = zr.free_port(18713), zr.free_port(19317)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    edge = subprocess.Popen([str(programs.browser()), *programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}",
                             "--window-size=1440,900", "about:blank"],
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
