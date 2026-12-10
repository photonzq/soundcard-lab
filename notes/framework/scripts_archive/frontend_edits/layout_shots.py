"""Screenshots of every page for a layout review, in a headless Microsoft Edge with a fresh temporary profile, against
the gateway with the stand-in engine of sweeps_shots.py (nothing is played). For each page: the whole window at
1600 x 1000 and at 1280 x 800, a crop of the header's right end at twice the scale, and the vertical centres of the
header's items (title, status, links, Stop output, the output icon, the clipping badges), so that their alignment
can be read as numbers. Prints the JavaScript errors the pages raised.
Usage: python layout_shots.py <repository root> <out dir> [page ...]   (pages: index generator lockin fra sweeps
       impedance meters files filters calibration; default all)"""
import asyncio
import base64
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sweeps_shots as SS  # noqa: E402

PAGES = ["index", "generator", "lockin", "fra", "sweeps", "impedance", "meters", "files", "filters", "calibration"]
SIZES = [(1600, 1000), (1280, 800)]

HEADER_PROBE = """(function () {
  const h = document.querySelector('header');
  if (!h) return 'no header';
  const items = [];
  const add = (name, el) => { if (!el || el.hidden) return; const r = el.getBoundingClientRect();
    if (r.width === 0) return; items.push(name + ' ' + (r.top + r.height / 2).toFixed(1) + ' [' + r.top.toFixed(1) +
    '..' + r.bottom.toFixed(1) + ']'); };
  add('title', h.querySelector('h1'));
  add('status', h.querySelector('#hdr-status, .status'));
  add('first link', h.querySelector('.page-links a, .page-links span'));
  add('stop', [...h.querySelectorAll('button')].find(b => /Stop output/.test(b.textContent)));
  add('output icon', document.getElementById('hdr-output'));
  add('clip in', document.getElementById('hdr-clip-in'));
  add('clip out', document.getElementById('hdr-clip-out'));
  const hr = h.getBoundingClientRect();
  return 'header ' + hr.top.toFixed(1) + '..' + hr.bottom.toFixed(1) + ' | ' + items.join(' | ');
})()"""


async def shoot(repo, out, pages):
    sys.path.insert(0, str(repo / "frontend" / "checks"))
    import page_render_check as prc
    from aiohttp import ClientSession
    async with ClientSession() as http:
        await prc.wait_for_page(http, f"http://127.0.0.1:{SS.PORT}/sweeps")
        t0 = time.monotonic()
        while True:
            try:
                targets = await (await http.get(f"http://127.0.0.1:{SS.CDP}/json/list")).json()
                tgt = next(t for t in targets if t.get("type") == "page")
                break
            except Exception:
                if time.monotonic() - t0 > 20:
                    raise
                await asyncio.sleep(0.3)
        ws = await http.ws_connect(tgt["webSocketDebuggerUrl"], max_msg_size=0)
        cdp = prc.Cdp(ws)
        task = asyncio.create_task(cdp.pump())
        for domain in ("Page", "Runtime", "Log"):
            await cdp.call(f"{domain}.enable")
        for w, hgt in SIZES:
            await cdp.call("Emulation.setDeviceMetricsOverride", width=w, height=hgt, deviceScaleFactor=1,
                           mobile=False)
            for page in pages:
                n_err = len(cdp.errors)
                path = "/" if page == "index" else f"/{page}"
                await cdp.call("Page.navigate", url=f"http://127.0.0.1:{SS.PORT}{path}")
                await asyncio.sleep(2.5)
                await cdp.shot(out / f"{page}_{w}.png")
                if w == SIZES[0][0]:
                    shot = await cdp.call("Page.captureScreenshot", format="png",
                                          clip={"x": w - 520, "y": 0, "width": 520, "height": 48, "scale": 2})
                    (out / f"{page}_header_end.png").write_bytes(base64.b64decode(shot["data"]))
                    print(f"{page}: {await cdp.js(HEADER_PROBE)}")
                errs = cdp.errors[n_err:]
                if errs:
                    print(f"  errors on {page} at {w}: {errs}")
        task.cancel()
        await ws.close()


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    repo, out = Path(sys.argv[1]), Path(sys.argv[2])
    pages = sys.argv[3:] or PAGES
    sys.path.insert(0, str(repo / "frontend" / "checks"))
    import page_render_check as prc
    out.mkdir(parents=True, exist_ok=True)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-"))
    glog = open(out / "gateway_layout_shots.txt", "w")
    gw = subprocess.Popen([sys.executable, SS.__file__, "serve", str(repo), str(SS.PORT)], stdout=glog,
                          stderr=subprocess.STDOUT)
    edge = subprocess.Popen([str(prc.EDGE), "--headless=new", "--disable-gpu", "--no-first-run",
                             "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={SS.CDP}", f"--user-data-dir={profile}", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(shoot(repo, out, pages))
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
