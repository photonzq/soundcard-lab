"""Static render of the FRA and Sweeps pages with the automatic refinement's tick box, gear and popup: the pages served
from a copy of frontend/web (no gateway, no engine), headless Edge over its debugging port, the popup opened by script
(the form is disabled without a gateway), a screenshot of each page and of the popup's region, and the page's errors.

    python render_refine_pages.py <clone root> <out dir>

(framework_plan.md, Section 108.10.) Needs aiohttp and Microsoft Edge at its usual place.
"""
import asyncio
import base64
import json
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession, WSMsgType

ROOT = Path(sys.argv[1])
OUT = Path(sys.argv[2])
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class Cdp:
    def __init__(self, ws):
        self.ws, self.n, self.pending, self.errors = ws, 0, {}, []

    async def pump(self):
        async for msg in self.ws:
            if msg.type != WSMsgType.TEXT:
                continue
            m = json.loads(msg.data)
            if "id" in m and m["id"] in self.pending:
                self.pending.pop(m["id"]).set_result(m)
            elif m.get("method") == "Runtime.exceptionThrown":
                d = m["params"]["exceptionDetails"]
                self.errors.append("exception: " + d.get("exception", {}).get("description", d.get("text", "")))
            elif m.get("method") == "Runtime.consoleAPICalled" and m["params"]["type"] in ("error", "assert"):
                self.errors.append("console: " + " ".join(str(a.get("value", a.get("description", "")))
                                                           for a in m["params"]["args"]))

    async def call(self, method, **params):
        self.n += 1
        fut = asyncio.get_running_loop().create_future()
        self.pending[self.n] = fut
        await self.ws.send_str(json.dumps({"id": self.n, "method": method, "params": params}))
        r = await asyncio.wait_for(fut, 30)
        if "error" in r:
            raise RuntimeError(f"{method}: {r['error']}")
        return r.get("result", {})

    async def js(self, expr):
        r = await self.call("Runtime.evaluate", expression=expr, returnByValue=True, awaitPromise=True)
        if "exceptionDetails" in r:
            raise RuntimeError(f"script failed: {expr[:80]}: {r['exceptionDetails']}")
        return r["result"].get("value")

    async def shot(self, path, clip=None):
        params = {"format": "png"}
        if clip:
            params["clip"] = {**clip, "scale": 1}
        r = await self.call("Page.captureScreenshot", **params)
        Path(path).write_bytes(base64.b64decode(r["data"]))
        print("  screenshot", path)


OPEN = """(function (prefix) {
  const gear = document.getElementById(prefix + '-refine-gear'), d = document.getElementById(prefix + '-refine-dialog');
  gear.scrollIntoView({block: 'center'});
  const r = gear.getBoundingClientRect();
  d.show();
  const w = d.offsetWidth;
  d.style.left = Math.max(8, Math.min(r.left, innerWidth - w - 8)) + 'px';
  d.style.top = (r.bottom + 4) + 'px';
  const g = gear.getBoundingClientRect(), dr = d.getBoundingClientRect(), box = document.getElementById(prefix + '-refine');
  const lab = document.querySelector('label[for="' + prefix + '-refine"]').getBoundingClientRect();
  return {gear: [g.left, g.top, g.width, g.height], dialog: [dr.left, dr.top, dr.width, dr.height],
          box: box.getBoundingClientRect().width, label: [lab.left, lab.top, lab.width, lab.height],
          fields: [...d.querySelectorAll('input, select')].map(f => f.id + ':' + (f.type === 'checkbox' ? f.checked : f.value) + (f.disabled ? ' (off)' : ''))};
})"""


async def main():
    OUT.mkdir(parents=True, exist_ok=True)
    www = Path(tempfile.mkdtemp(prefix="refine-www-"))
    shutil.copytree(ROOT / "frontend" / "web", www / "static")
    for page in ("fra", "sweeps"):
        shutil.copy(www / "static" / f"{page}.html", www / f"{page}.html")
    port, cdp_port = free_port(), free_port()
    server = subprocess.Popen([sys.executable, "-m", "http.server", str(port), "--bind", "127.0.0.1"], cwd=www,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    profile = Path(tempfile.mkdtemp(prefix="refine-edge-"))
    edge = subprocess.Popen([str(EDGE), "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                             f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}",
                             "--window-size=1600,1000", "about:blank"])
    try:
        async with ClientSession() as http:
            for _ in range(100):
                try:
                    targets = await (await http.get(f"http://127.0.0.1:{cdp_port}/json/list")).json()
                    if any(t["type"] == "page" for t in targets):
                        break
                except Exception:
                    pass
                await asyncio.sleep(0.1)
            target = next(t for t in targets if t["type"] == "page")
            async with http.ws_connect(target["webSocketDebuggerUrl"], max_msg_size=0) as ws:
                cdp = Cdp(ws)
                pump = asyncio.create_task(cdp.pump())
                await cdp.call("Runtime.enable")
                await cdp.call("Page.enable")
                for page, prefix in (("fra", "fra"), ("sweeps", "sw")):
                    cdp.errors.clear()
                    await cdp.call("Page.navigate", url=f"http://127.0.0.1:{port}/{page}.html")
                    await asyncio.sleep(2.5)
                    info = await cdp.js(f"({OPEN})('{prefix}')")
                    await asyncio.sleep(0.5)
                    print(page, json.dumps(info))
                    await cdp.shot(OUT / f"refine_{page}_page.png")
                    gx, gy = info["label"][0], info["label"][1]
                    dx, dy, dw, dh = info["dialog"]
                    x0 = max(0, min(gx, dx) - 20)
                    y0 = max(0, min(gy, dy) - 60)
                    x1 = max(dx + dw, info["gear"][0] + info["gear"][2]) + 20
                    y1 = dy + dh + 20
                    await cdp.shot(OUT / f"refine_{page}_popup.png", {"x": x0, "y": y0, "width": x1 - x0, "height": y1 - y0})
                    # the tick box's information bubble
                    await cdp.js(f"document.getElementById('{prefix}-refine-dialog').close()")
                    print(page, "errors:", cdp.errors or "none")
                pump.cancel()
    finally:
        edge.terminate()
        server.terminate()
        time.sleep(1.0)
        shutil.rmtree(profile, ignore_errors=True)
        shutil.rmtree(www, ignore_errors=True)


asyncio.run(main())
