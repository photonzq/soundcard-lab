"""Plan Sections 174.1 and 174.6: what a headless Edge keeps of text with letters inserted at once into a type=number
field (the DevTools' Input.insertText, as an input method inserts it; a paste from the clipboard was not tried).
Result in Edge 159: "1.5kHz" and "1.5k" became 1.5, "2.2 u" 2.2 and "1,5" 15, none marked invalid. Run from
frontend/checks, its path as the argument:

    python si_insert_probe.py <frontend/checks>"""
import asyncio
import random
import subprocess
import sys
import tempfile
from pathlib import Path

from aiohttp import ClientSession

sys.path.insert(0, sys.argv[1])  # frontend/checks
import zoom_render_check as zr  # noqa: E402

PAGE = """<!doctype html><meta charset=utf-8><input id=f type=number step=any><input id=g type=text>
<script>
window.log = [];
const f = document.getElementById("f");
for (const t of ["input", "change"]) f.addEventListener(t, () => log.push(t + ":" + f.value));
window.mode = "input";
document.addEventListener("keydown", e => {
  if (e.target !== f || e.key !== "k") return;
  e.preventDefault();
  log.push("keydown-k:" + JSON.stringify(f.value));
  f.value = String(Number(f.value) * 1000);
  f.dispatchEvent(new Event("input", {bubbles: true}));
  if (mode === "both") f.dispatchEvent(new Event("change", {bubbles: true}));
}, true);
</script>"""

KEYS = {"1": ("Digit1", 49), "5": ("Digit5", 53), ".": ("Period", 190), "k": ("KeyK", 75),
        "Enter": ("Enter", 13), "Tab": ("Tab", 9)}


async def press(cdp, k):
    code, vk = KEYS[k]
    text = {"Enter": "\r", "Tab": ""}.get(k, k)
    p = dict(key=k, code=code, windowsVirtualKeyCode=vk)
    await cdp.call("Input.dispatchKeyEvent", type="keyDown", text=text, **p) if text else \
        await cdp.call("Input.dispatchKeyEvent", type="rawKeyDown", **p)
    await cdp.call("Input.dispatchKeyEvent", type="keyUp", **p)


async def case(cdp, text):
    await cdp.js("(() => { f.value = ''; f.focus(); return true; })()")
    await cdp.call("Input.insertText", text=text)
    print(f"insertText {text!r:10s} -> value {await cdp.js('JSON.stringify(f.value)')}, badInput "
          f"{await cdp.js('f.validity.badInput')}")


async def main():
    port = zr.free_port(random.randint(20000, 40000))
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    edge = subprocess.Popen([str(zr.programs.browser()), *zr.programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                             "--no-first-run", "--disable-extensions", f"--remote-debugging-port={port}",
                             f"--user-data-dir={profile}", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        async with ClientSession() as s:
            for _ in range(60):
                try:
                    t = await (await s.get(f"http://127.0.0.1:{port}/json/list")).json()
                    page = next(x for x in t if x.get("type") == "page")
                    break
                except (OSError, StopIteration, ValueError):
                    await asyncio.sleep(0.3)
            ws = await s.ws_connect(page["webSocketDebuggerUrl"])
            cdp = zr.Cdp(ws)
            task = asyncio.create_task(cdp.pump())
            await cdp.call("Runtime.enable")
            await cdp.call("Page.enable")
            await cdp.call("Page.setContent" if False else "Page.navigate", url="data:text/html," + PAGE.replace("#", "%23"))
            await asyncio.sleep(1)
            for text in ("1.5kHz", "1.5k", "2.2 u", "1,5", "42"):
                await case(cdp, text)
            print("browser:", (await cdp.call("Browser.getVersion"))["product"])
            task.cancel()
            await ws.close()
    finally:
        edge.terminate()


asyncio.run(main())
