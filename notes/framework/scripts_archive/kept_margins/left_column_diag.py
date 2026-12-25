"""Plan Section 152: which device columns left of the main page's scope plot area darken when the scope is drawn again
and again with the same axes, at 1 device pixel to a CSS pixel, and what the page draws there: the distance of each
column's pixels from the backdrop's colour (mean over the middle half of the plot area's height), after one draw with
the margins painted afresh and after 150 draws, for the columns from 6 CSS pixels left of the plot area to 2 inside.
Uses the static server and DevTools client of frontend/checks/zoom_render_check.py; no engine, no gateway.

Run from frontend/checks:  python <this script>"""
import asyncio
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from aiohttp import ClientSession, web  # noqa: E402

import zoom_render_check as zr  # noqa: E402

COLS = """((P) => {
  const k = document.createElement('canvas'); k.width = k.height = 1;
  const g = k.getContext('2d'); g.fillStyle = P.backdrop; g.fillRect(0, 0, 1, 1);
  const bg = [...g.getImageData(0, 0, 1, 1).data.slice(0, 3)], d = P.dpr;
  const y0 = Math.floor((P.m.t + 0.25 * P.ph) * d), y1 = Math.floor((P.m.t + 0.75 * P.ph) * d), out = {};
  for (let x = Math.floor((P.m.l - 6) * d); x < Math.ceil((P.m.l + 2) * d); x++) {
    const p = P.ctx.getImageData(x, y0, 1, y1 - y0).data;
    let s = 0; for (let i = 0; i < p.length; i += 4) s += Math.hypot(p[i] - bg[0], p[i + 1] - bg[1], p[i + 2] - bg[2]);
    out[x] = +(s / (y1 - y0)).toFixed(1);
  }
  return {ml: P.m.l, cols: out};
})"""


WHO = """(() => {
  const P = scopePlot, c = P.ctx, d = P.dpr, x = Math.floor((P.m.l - 1) * d);
  const y0 = Math.floor(P.m.t * d), y1 = Math.floor((P.m.t + P.ph) * d);
  P.marginSig = null; drawScope();
  const col = () => Array.from(c.getImageData(x, y0, 1, y1 - y0).data).join(',');
  const hits = [];
  const names = ['fill', 'stroke', 'fillRect', 'strokeRect', 'fillText', 'drawImage', 'putImageData'];
  const orig = {};
  for (const n of names) {
    orig[n] = c[n];
    c[n] = function (...a) {
      const before = col(); const r = orig[n].apply(this, a);
      if (col() !== before) hits.push(n + ' ' + JSON.stringify(a.slice(0, 4)) + ' at ' +
        (new Error().stack.split('\\n')[2] || '').trim());
      return r;
    };
  }
  try { drawScope(); } finally { for (const n of names) c[n] = orig[n]; }
  return hits;
})()"""


async def main(port, cdp_port):
    runner = web.AppRunner(zr.pages_app())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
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
        for method in ("Runtime.enable", "Page.enable"):
            await cdp.call(method)
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1400, height=900, deviceScaleFactor=1, mobile=False)
        await zr.open_page(cdp, f"http://127.0.0.1:{port}", "/", "typeof scopePlot === 'object'")
        await cdp.js("(() => { const span = parseFloat($('span').value), n = 2000, x0 = -parseFloat($('tpos').value) * span;"
                     " const data = new Float32Array(n); for (let i = 0; i < n; i++) data[i] = 0.5 * Math.sin(i / 40);"
                     " scopeFrame = {kind: KIND_SCOPE, channels: 1, points: n, flags: 0, x0, dx: span / n, data};"
                     " requestDraw(); return true; })()")
        await cdp.frames(8)
        await cdp.js("(() => { scopePlot.marginSig = null; drawScope(); return true; })()")
        print("after one draw:", await cdp.js(f"{COLS}(scopePlot)"))
        print("tmode:", await cdp.js("$('tmode').value"), "tpos:", await cdp.js("$('tpos').value"))
        await cdp.js("(() => { for (let i = 0; i < 150; i++) drawScope(); return true; })()")
        print("after 150 draws:", await cdp.js(f"{COLS}(scopePlot)"))
        # which canvas call marks the column one CSS pixel left of the plot area: each drawing call wrapped, the
        # column's pixels compared before and after it, on a draw that follows a fresh one
        print("the calls that change that column:", await cdp.js(WHO))
        task.cancel()
        await ws.close()
    await runner.cleanup()


if __name__ == "__main__":
    port, cdp_port = zr.free_port(8831), zr.free_port(9281)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    edge = subprocess.Popen([str(zr.programs.browser()), *zr.programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}",
                             "--window-size=1400,900", "about:blank"], stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
    try:
        asyncio.run(main(port, cdp_port))
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        time.sleep(0.5)
        shutil.rmtree(profile, ignore_errors=True)
