"""The buttons of a page's plot headings, measured and shot in a headless Edge with a fresh profile, the page's files
served as they are (/static/ from frontend/web, the page at /<name>), with no gateway and no engine: the page shows no
data, which leaves the headings' layout as it is. For each heading (.plot-head) the text, height and width of every
button in it, and a screenshot of the page.
Usage: python heading_buttons_shot.py <repository root> <out dir> <page name, e.g. lockin> [--port 8861]
"""
import argparse
import asyncio
import functools
import http.server
import sys
import tempfile
import threading
from pathlib import Path

MEASURE = """(function () {
  return [...document.querySelectorAll('.plot-head')].map(h => ({
    heading: (h.querySelector('h2') || {}).textContent || '',
    buttons: [...h.querySelectorAll('button')].filter(b => b.getClientRects().length).map(b => {
      const r = b.getBoundingClientRect(), s = getComputedStyle(b);
      return [b.id || b.textContent.trim(), Math.round(r.height * 10) / 10, Math.round(r.width * 10) / 10, s.fontSize];
    })}));
})()"""


def serve(web, port):
    class Handler(http.server.SimpleHTTPRequestHandler):
        def translate_path(self, path):
            p = path.split("?")[0]
            if p.startswith("/static/"):
                return str(web / p[len("/static/"):])
            if p == "/theme.css":
                return str(web / "style.css")  # the gateway writes theme.css from the Windows accent; any CSS stands in
            return str(web / (p.strip("/") + ".html"))

        def log_message(self, *a):
            pass
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


async def shoot(url, out, prc):
    import subprocess
    from aiohttp import ClientSession
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    port = prc.free_port(9395)
    edge = subprocess.Popen([str(prc.EDGE), "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                             "--disable-extensions", f"--user-data-dir={profile}", f"--remote-debugging-port={port}",
                             "--window-size=1600,1000", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        async with ClientSession() as http:
            for _ in range(100):
                try:
                    targets = await (await http.get(f"http://127.0.0.1:{port}/json/list")).json()
                    target = next(t for t in targets if t.get("type") == "page")
                    break
                except Exception:
                    await asyncio.sleep(0.2)
            ws = await http.ws_connect(target["webSocketDebuggerUrl"], max_msg_size=64 * 1024 * 1024)
            cdp = prc.Cdp(ws)
            task = asyncio.create_task(cdp.pump())
            await cdp.call("Page.enable")
            await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1000, deviceScaleFactor=1, mobile=False)
            await cdp.call("Page.navigate", url=url)
            await asyncio.sleep(3.0)
            heads = await cdp.js(MEASURE)
            await cdp.shot(out / "page.png")
            task.cancel()
            return heads
    finally:
        edge.terminate()
        prc.stop_edge(profile)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("out")
    ap.add_argument("page")
    ap.add_argument("--port", type=int, default=8861)
    args = ap.parse_args()
    root = Path(args.root).resolve()
    sys.path.insert(0, str(root / "frontend" / "checks"))
    sys.path.insert(0, str(root / "frontend"))
    import page_render_check as prc
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    httpd = serve(root / "frontend" / "web", args.port)
    try:
        heads = asyncio.run(shoot(f"http://127.0.0.1:{args.port}/{args.page}", out, prc))
    finally:
        httpd.shutdown()
    enc = sys.stdout.encoding or "utf-8"  # a console that cannot show an icon's glyph gets "?"
    say = lambda line: print(line.encode(enc, "replace").decode(enc))
    for h in heads:
        say(f"{h['heading']}:")
        for name, height, width, font in h["buttons"]:
            say(f"    {name}: {height} x {width} px, font {font}")


if __name__ == "__main__":
    main()
