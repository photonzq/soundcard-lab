"""A one-off load of every page from two folders of pages in a headless Edge, the repository's frontend/web and a
package's web/ whose scripts esbuild minified (notes/framework/framework_plan.md, Section 43.6): each page is served as
the render checks serve the pages without a gateway (frontend/checks/zoom_render_check.py, pages_app, with its WEB
pointed at the folder), opened, given 3 s, and its uncaught exceptions listed; a page of the package must throw
nothing that the same page of the repository does not. Not part of the build: the checks test the repository's
scripts, and this only looked at a package's pages once.

    python page_load_trial.py <package's web folder> [--width 1400] [--height 900]
"""
import argparse
import asyncio
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from aiohttp import ClientSession, web

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "frontend" / "checks"))
import zoom_render_check as zr  # noqa: E402  (its static routes, DevTools client, Edge's path and flags)


async def load_all(session, cdp_port, folder, port):
    zr.WEB = Path(folder)
    runner = web.AppRunner(zr.pages_app())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    targets = await (await session.get(f"http://127.0.0.1:{cdp_port}/json/list")).json()
    page = next(t for t in targets if t.get("type") == "page")
    ws = await session.ws_connect(page["webSocketDebuggerUrl"], max_msg_size=16 * 1024 * 1024)
    cdp = zr.Cdp(ws)
    task = asyncio.create_task(cdp.pump())
    for method in ("Runtime.enable", "Page.enable"):
        await cdp.call(method)
    found = {}
    for html in sorted(Path(folder).glob("*.html")):
        name = html.stem
        cdp.exceptions.clear()
        await cdp.call("Page.navigate", url=f"http://127.0.0.1:{port}/" + ("" if name == "index" else name))
        await asyncio.sleep(3)
        found[name] = list(cdp.exceptions)
    task.cancel()
    await ws.close()
    await runner.cleanup()
    return found


async def run(args):
    cdp_port = zr.free_port(9200 + int(time.time()) % 500)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    edge = subprocess.Popen([str(zr.programs.browser()), *zr.programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}",
                             f"--window-size={args.width},{args.height}", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        async with ClientSession() as session:
            t0 = time.monotonic()
            while True:
                try:
                    await (await session.get(f"http://127.0.0.1:{cdp_port}/json/list")).json()
                    break
                except (OSError, ValueError):
                    if time.monotonic() - t0 > 20:
                        raise
                    await asyncio.sleep(0.3)
            before = await load_all(session, cdp_port, ROOT / "frontend" / "web", zr.free_port(8700))
            after = await load_all(session, cdp_port, args.web, zr.free_port(8701))
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        time.sleep(0.5)
        shutil.rmtree(profile, ignore_errors=True)
    bad = 0
    for name in sorted(before):
        new = [e for e in after.get(name, []) if e not in before[name]]
        ok = name in after and not new
        bad += not ok
        print(f"  {'ok  ' if ok else 'FAIL'} {name}: {len(after.get(name, []))} uncaught exceptions from the package's "
              f"page, {len(before[name])} from the repository's" + ("" if ok else f"; new: {new[:2]}"))
    print("all pages load as the repository's do" if not bad else f"{bad} pages differ")
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("web")
    ap.add_argument("--width", type=int, default=1400)
    ap.add_argument("--height", type=int, default=900)
    sys.exit(1 if asyncio.run(run(ap.parse_args())) else 0)


if __name__ == "__main__":
    main()
