"""Whether a floating dialog lies above the sticky button bar at a panel's foot, page by page, in the headless Microsoft
Edge of knob_shots.py against a plain file server (no gateway, no engine). On each page with such a bar it opens the
Settings dialog (the gear's, dialog.floating, opened with show() as the page opens it), places it over the bar's first
button, and asks the browser which element is on top at the button's centre: "dialog" is right, "button" is the fault
(the bar painted over the dialog), and writes a screenshot of the Lock-in page with the dialog over the bar. With
--head the pages get the style sheet as committed in HEAD instead of the working file, to show the fault before the
fix.

Usage: python dialog_stacking_check.py <repository root> <out dir> [--head]"""
import asyncio
import subprocess
import sys
from pathlib import Path

HEAD = "--head" in sys.argv
sys.argv = [sys.argv[0], sys.argv[1], sys.argv[2]]
sys.path.insert(0, sys.argv[1] + "/notes/framework/scripts_archive/knob")
import knob_shots as ks  # noqa: E402
from aiohttp import web  # noqa: E402

REPO = Path(sys.argv[1])
OUT = Path(sys.argv[2])
# the pages whose sticky bar (style.css: .buttons:has(> :is(...)), z-index 2) holds these buttons
PAGES = [("/lockin", "lockin.html", "li-set"), ("/fra", "fra.html", "fra-start"),
         ("/sweeps", "sweeps.html", "sw-start"), ("/filters", "filters.html", "f-apply"),
         ("/impedance", "impedance.html", "imp-measure"), ("/files", "files.html", "rec-start"),
         ("/", "index.html", "tone-toggle")]

PROBE = """(() => {
    const b = document.getElementById(%r), d = document.getElementById('hdr-settings');
    if (!b) return 'no button';
    if (!d) return 'no dialog';
    b.scrollIntoView({block: 'center'});
    d.show();
    const r = b.getBoundingClientRect();
    d.style.left = Math.max(0, Math.round(r.left - 20)) + 'px';
    d.style.top = Math.max(0, Math.round(r.top - 20)) + 'px';
    const e = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
    const z = getComputedStyle(d).zIndex;
    const top = e && d.contains(e) ? 'dialog' : e && (e === b || b.contains(e)) ? 'button' : e ? (e.id || e.tagName) : 'none';
    d.close();
    return top + ' (the dialog\\'s z-index ' + z + ')';
})()"""


async def run():
    async with ks.ClientSession() as http:
        await ks.prc.wait_for_page(http, f"http://127.0.0.1:{ks.PORT}/lockin")
        cdp, ws, task = await ks.page(http, "/lockin")
        print("style sheet:", "HEAD's" if HEAD else "the working file's")
        for path, _, button in PAGES:
            await cdp.call("Page.navigate", url=f"http://127.0.0.1:{ks.PORT}{path}")
            await asyncio.sleep(2.0)
            print(f"  {path:12s} {button:14s} on top at its centre: {await cdp.js(PROBE % button)}")
            if path == "/lockin":  # a picture of it, the dialog over the bar's buttons
                await cdp.js("(() => { const b = document.getElementById('li-set'), d = document.getElementById("
                             "'hdr-settings'); d.show(); const r = b.getBoundingClientRect(); d.style.left = "
                             "Math.round(r.left - 20) + 'px'; d.style.top = Math.round(r.top - 20) + 'px'; })()")
                await asyncio.sleep(0.3)
                await ks.shot(cdp, OUT / ("lockin_dialog_head.png" if HEAD else "lockin_dialog.png"))
                await cdp.js("document.getElementById('hdr-settings').close()")
        task.cancel()
        await ws.close()


def static_server():
    root = REPO / "frontend" / "web"
    app = web.Application()
    for path, page, _ in PAGES:
        app.router.add_get(path, lambda r, p=page: web.FileResponse(root / p))
    app.router.add_get("/theme.css", lambda r: web.Response(text="", content_type="text/css"))
    if HEAD:
        css = subprocess.run(["git", "show", "HEAD:frontend/web/style.css"], cwd=REPO, capture_output=True,
                             check=True).stdout
        app.router.add_get("/static/style.css", lambda r: web.Response(body=css, content_type="text/css"))
    app.router.add_static("/static/", root)
    return app


async def run_static():
    runner = web.AppRunner(static_server())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", ks.PORT).start()
    try:
        await run()
    finally:
        await runner.cleanup()


ks.static_server = static_server
ks.run = run
ks.run_static = run_static

if __name__ == "__main__":
    ks.main()
