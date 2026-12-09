"""Screenshots of a few pages served by the gateway (no engine needed), in a headless Microsoft Edge with a fresh
profile, to look at the information buttons; prints the first information button's size on each page.
Usage: python info_button_shots.py <repository root> <out dir> <tag>"""
import asyncio
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(sys.argv[1])
sys.path.insert(0, str(REPO / "frontend" / "checks"))
import page_render_check as prc  # noqa: E402
from aiohttp import ClientSession  # noqa: E402

OUT, TAG = Path(sys.argv[2]), sys.argv[3]
PORT, CDP = 8841, 9291


async def run():
    async with ClientSession() as http:
        await prc.wait_for_page(http, f"http://127.0.0.1:{PORT}/filters")
        t0 = time.monotonic()
        while True:
            try:
                targets = await (await http.get(f"http://127.0.0.1:{CDP}/json/list")).json()
                tgt = next(t for t in targets if t.get("type") == "page")
                break
            except Exception:
                if time.monotonic() - t0 > 20:
                    raise
                await asyncio.sleep(0.3)
        ws = await http.ws_connect(tgt["webSocketDebuggerUrl"], max_msg_size=0)
        cdp = prc.Cdp(ws)
        task = asyncio.create_task(cdp.pump())
        await cdp.call("Page.enable")
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1500, height=1000, deviceScaleFactor=2, mobile=False)
        for path in ("/filters", "/lockin", "/"):
            await cdp.call("Page.navigate", url=f"http://127.0.0.1:{PORT}{path}")
            await asyncio.sleep(2.5)
            await cdp.js("document.querySelectorAll('details').forEach(d => d.open = true); true")
            await asyncio.sleep(0.5)
            box = await cdp.js("(function(){const b=document.querySelector('button.info:not([hidden])'); if(!b) return null;"
                               " const r=b.getBoundingClientRect(); return [r.width, r.height];})()")
            print(f"{path}: first info button {box[0]:.1f} x {box[1]:.1f} px" if box else f"{path}: no info button")
            name = "main" if path == "/" else path.strip("/")
            await cdp.shot(OUT / f"{TAG}_{name}.png")
        task.cancel()
        await ws.close()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-"))
    glog = open(OUT / f"gateway_{TAG}.txt", "w")
    gw = subprocess.Popen([sys.executable, str(REPO / "frontend" / "gateway.py"), "--port", str(PORT)], stdout=glog,
                          stderr=subprocess.STDOUT)
    edge = subprocess.Popen([str(prc.EDGE), "--headless=new", "--disable-gpu", "--no-first-run",
                             "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={CDP}", f"--user-data-dir={profile}", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(run())
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        gw.terminate()
        gw.wait(5)
        glog.close()
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    main()
