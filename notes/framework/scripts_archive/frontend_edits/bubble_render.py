"""The information bubbles of the pages opened one by one in a headless Edge, without an engine or a gateway (the pages
served as files by zoom_render_check.py's server, free ports): each bubble's width, height, whether it scrolls and how
far, and with --shots a picture of each. For choosing and checking the rewrites of framework_plan.md, Section 78.6.
Run from frontend/checks:

    python <this file> <output folder> [--shots | --full] [--page fra.html] [--id fra-ir-help ...]

--full takes the picture with the bubble's height cap lifted, the whole text in view; its height is then the text's."""
import asyncio
import base64
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from aiohttp import ClientSession, web  # noqa: E402

import zoom_render_check as zr  # noqa: E402

PAGES = ["index.html", "generator.html", "lockin.html", "fra.html", "sweeps.html", "impedance.html", "meters.html",
         "files.html", "filters.html", "calibration.html", "xy.html", "waterfall.html", "zoomspectrum.html"]

# Opens one bubble as a click on its icon does (header.js pins it), measures it and closes it again.
MEASURE = """(async id => {
  const pop = document.getElementById(id), btn = document.querySelector(`button.info[data-info="${id}"]`);
  if (!pop) return {id, missing: true};
  // a bubble in a panel the page shows only later (no measurement yet, a dialog): its ancestors shown, so that it lays
  // out as it will there
  for (let e = pop.parentElement; e && e !== document.body; e = e.parentElement) {
    if (e.tagName === 'DETAILS' && !e.open) e.open = true;
    if (e.tagName === 'DIALOG' && !e.open) e.show();
    // a page may set hidden again as it redraws (fra.js its SNR panel): an inline display that outranks it
    if (e.hidden) { e.hidden = false; e.style.setProperty('display', 'block', 'important'); }
    if (getComputedStyle(e).display === 'none') e.style.display = 'block';
  }
  if (btn) btn.click(); else pop.showPopover();
  await new Promise(r => setTimeout(r, 150));
  const r = pop.getBoundingClientRect();
  const out = {id, open: pop.matches(':popover-open'), x: r.left + scrollX, y: r.top + scrollY, width: r.width,
               height: r.height, scroll: pop.scrollHeight - pop.clientHeight,
               wide: pop.scrollWidth - pop.clientWidth};  // wider than the bubble: an equation that does not fit
  return out;
})"""
CLOSE = """(id => { const pop = document.getElementById(id);
  const btn = document.querySelector(`button.info[data-info="${id}"]`);
  if (btn && pop.matches(':popover-open')) btn.click();
  if (pop.matches(':popover-open')) pop.hidePopover(); return true; })"""


async def run(args, port, cdp_port, out):
    runner = web.AppRunner(zr.pages_app())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    rows = []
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
        # a window tall enough for a whole bubble with --full: a fixed element shows only inside the window
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1400, height=3600 if args.full else 900,
                       deviceScaleFactor=1, mobile=False)
        for name in args.pages:
            await zr.open_page(cdp, f"http://127.0.0.1:{port}", f"/static/{name}",
                               "[...document.querySelectorAll('button.info')].some(b => b.hasAttribute("
                               "'aria-describedby'))")  # header.js has attached its handlers
            ids = args.ids or await cdp.js("[...document.querySelectorAll('.info-pop[id]')].map(p => p.id)")
            for pid in ids:
                m = await cdp.js(f"{MEASURE}({json.dumps(pid)})")
                if m.get("missing"):
                    continue
                m["page"] = name
                rows.append(m)
                if args.full and m["open"]:  # the picture of the whole text: the height cap lifted for it
                    m.update(await cdp.js(f"(() => {{ const p = document.getElementById({json.dumps(pid)});"
                                          " p.style.maxHeight = 'none'; p.style.top = '4px'; const r = p.getBoundingClientRect();"
                                          " return {x: r.left + scrollX, y: r.top + scrollY, width: r.width,"
                                          " height: r.height}; })()"))
                if args.shots and m["open"] and m["height"] > 0:
                    r = await cdp.call("Page.captureScreenshot", format="png",
                                       clip={"x": m["x"] - 2, "y": m["y"] - 2, "width": m["width"] + 4,
                                             "height": m["height"] + 4, "scale": 2})
                    (out / f"{name[:-5]}__{pid}.png").write_bytes(base64.b64decode(r["data"]))
                await cdp.js(f"{CLOSE}({json.dumps(pid)})")
        task.cancel()
        await ws.close()
    await runner.cleanup()
    rows.sort(key=lambda m: -(m["height"] + 1000 * (m["scroll"] > 1)))
    print("| Page | Bubble | Width | Height | Scrolls by (px) | Too wide by (px) |")
    print("|---|---|---|---|---|---|")
    for m in rows:
        print(f"| {m['page']} | `{m['id']}` | {m['width']:.0f} | {m['height']:.0f} | "
              f"{m['scroll']:.0f}{'' if m['open'] else ' (did not open)'} | {m.get('wide', 0):.0f} |")
    print(f"\n{len(rows)} bubbles; {sum(1 for m in rows if m['scroll'] > 1)} scroll; "
          f"{sum(1 for m in rows if m.get('wide', 0) > 1)} too wide")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    a = sys.argv[1:]
    out = Path(a[0])
    out.mkdir(parents=True, exist_ok=True)

    class Args:
        shots = "--shots" in a or "--full" in a
        full = "--full" in a
        pages = [a[a.index("--page") + 1]] if "--page" in a else PAGES
        ids = a[a.index("--id") + 1:] if "--id" in a else None
    port, cdp_port = zr.free_port(8833), zr.free_port(9289)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    edge = subprocess.Popen([str(zr.programs.browser()), *zr.programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}",
                             "--window-size=1400,900", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(run(Args, port, cdp_port, out))
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        time.sleep(0.5)
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    main()
