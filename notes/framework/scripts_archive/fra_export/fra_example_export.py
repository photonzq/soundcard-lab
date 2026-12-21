"""The example that ships with the scripts' examples (frontend/examples/fra_loopback_e2x2.py; framework_plan.md,
Sections 118 and 120), made as a user makes one: a stepped-sine result of the E2x2's analog loop as the gateway sent it
(pzfit_loopback_live.py writes it) handed to the FRA page in a headless Microsoft Edge through a stand-in WebSocket, as
the gateway would send it; the curve fit asked for in the dialog and answered by the gateway's own code
(pzfit_check --reply); then the list's Save .py clicked and its download written to OUT_PY. No engine and no gateway
run; the page and its scripts come from frontend/web through a static server (pzfit_dialog_render.py's).

    python fra_example_export.py RESULT_JSON PZFIT_CHECK OUT_PY [--mode max|fixed] [--poles N] [--zeros N]
        [--floor F] [--hi HZ] [--fixed-zeros "0; 0"] [--delay fitted|none|entered] [--stable on|off]

Without options the dialog is left as it opens, with its defaults: the fully automatic fit (Max Order to 20 poles and
20 zeros, the floor 0.003, the delay fitted from three starts, stable poles, all points), as the user asked for the
shipped file ("let's do a full automatic pole fitting ... not do a hand crafted thing for this"). The options set a
field only when given, for studies.

Printed: the entry's line in the list, the settings the page sent, the fit's outcome and roots, the dialog's line and
the file written.
"""
import argparse
import asyncio
import functools
import json
import shutil
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from aiohttp import ClientSession

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pz_fit"))
import pzfit_dialog_render as render  # noqa: E402  (Handler, FAKE_SOCKET, answer_last, roots_words, prc, programs)


async def make(args, cdp_port, url, out):
    result = json.loads(Path(args.result).read_text(encoding="utf-8"))
    async with ClientSession() as http:
        for _ in range(100):
            try:
                async with http.get(f"http://127.0.0.1:{cdp_port}/json") as r:
                    targets = await r.json()
                page = next(t for t in targets if t["type"] == "page")
                break
            except Exception:
                await asyncio.sleep(0.1)
        async with http.ws_connect(page["webSocketDebuggerUrl"], max_msg_size=0) as ws:
            cdp = render.prc.Cdp(ws)
            pump = asyncio.create_task(cdp.pump())
            await cdp.call("Runtime.enable")
            await cdp.call("Page.enable")
            await cdp.call("Page.addScriptToEvaluateOnNewDocument", source=render.FAKE_SOCKET)
            await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1100, deviceScaleFactor=1,
                           mobile=False)
            await cdp.call("Page.navigate", url=url)
            for _ in range(100):
                if await cdp.js("typeof FraHistory !== 'undefined' && document.readyState === 'complete'"):
                    break
                await asyncio.sleep(0.1)
            await asyncio.sleep(0.5)
            # the result as the gateway sends it: the page keeps it in its list as a measurement
            await cdp.js(f"window.__deliver({json.dumps(result)})")
            await asyncio.sleep(0.5)
            words = await cdp.js("FraHistory.last() ? historyText(FraHistory.last()) : ''")
            print(f"  the list's entry: {words}")
            await cdp.js("document.getElementById('fra-hist-fit').click()")
            await asyncio.sleep(0.5)
            set_field = ("(id, v) => { const f = document.getElementById(id); f.value = v;"
                         " f.dispatchEvent(new Event('change')); }")
            # only the fields given; without options the dialog keeps its defaults
            fields = [("fra-fit-mode", args.mode), ("fra-fit-poles", args.poles), ("fra-fit-zeros", args.zeros),
                      ("fra-fit-floor", args.floor), ("fra-fit-delay-mode", args.delay), ("fra-fit-hi", args.hi),
                      ("fra-fit-fixed-z", args.fixed_zeros)]
            for fid, v in fields:
                if v is None:
                    continue
                if await cdp.js(f"!!document.getElementById('{fid}')"):
                    await cdp.js(f"({set_field})('{fid}', {json.dumps(str(v))})")
                else:
                    print(f"  (no field {fid} in the dialog)")
            if args.stable is not None:
                on = "true" if args.stable == "on" else "false"
                await cdp.js("(() => { const b = document.getElementById('fra-fit-stable'); "
                             f"b.checked = {on}; b.dispatchEvent(new Event('change')); }})()")
            await cdp.js("window.__sent.length = 0; document.getElementById('fra-fit-go').click()")
            await asyncio.sleep(0.3)
            req, reply = await render.answer_last(cdp, args, out, "example")
            print(f"  the settings the page sent: {json.dumps((req or {}).get('settings'))}")
            if reply is None or not reply.get("ok"):
                raise SystemExit(f"the fit failed: {reply}")
            print(f"  the fit: {reply['why']}, {reply['free_poles']} poles and {reply['free_zeros']} zeros free, "
                  f"chi2/nu {reply['chi2_nu']:.4g}, K {reply['gain']:.6g}, T {reply['delay']:.4g} s, region "
                  f"{reply['f_lo']} to {reply['f_hi']} Hz")
            print(f"    poles {render.roots_words(reply['poles'])}")
            print(f"    zeros {render.roots_words(reply['zeros'])}")
            print("  the dialog's line: " + await cdp.js("document.getElementById('fra-fit-status').textContent"))
            dl = out / "downloads"
            dl.mkdir(exist_ok=True)
            for old in dl.iterdir():
                old.unlink()
            await cdp.call("Page.setDownloadBehavior", behavior="allow", downloadPath=str(dl))
            await cdp.js("document.getElementById('fra-hist-save-py').click()")
            for _ in range(40):
                got = [x for x in dl.iterdir() if x.suffix == ".py"]
                if got:
                    break
                await asyncio.sleep(0.25)
            if not got:
                raise SystemExit("no download came")
            time.sleep(0.3)
            shutil.copyfile(got[0], args.out_py)
            print(f"  the list's Save .py gave {got[0].name}; written to {Path(args.out_py).name}")
            pump.cancel()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("result")
    ap.add_argument("check_exe")
    ap.add_argument("out_py")
    ap.add_argument("--mode", default=None, choices=["max", "fixed"])
    ap.add_argument("--poles", type=int, default=None)
    ap.add_argument("--zeros", type=int, default=None)
    ap.add_argument("--floor", type=float, default=None)
    ap.add_argument("--hi", type=float, default=None)
    ap.add_argument("--fixed-zeros", default=None)
    ap.add_argument("--delay", default=None, choices=["fitted", "none", "entered"])
    ap.add_argument("--stable", default=None, choices=["on", "off"])
    args = ap.parse_args()
    out = Path(tempfile.mkdtemp(prefix="fra-example-"))
    port = render.prc.free_port(8833)
    server = socketserver.ThreadingTCPServer(("127.0.0.1", port), functools.partial(render.Handler))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    cdp_port = render.prc.free_port(9283)
    profile = Path(tempfile.mkdtemp(prefix="fra-example-edge-"))
    edge = subprocess.Popen([str(render.prc.EDGE), *render.programs.BROWSER_FLAGS, "--headless=new", "--disable-gpu",
                             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={cdp_port}", f"--user-data-dir={profile}", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(make(args, cdp_port, f"http://127.0.0.1:{port}/fra", out))
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()
        time.sleep(0.5)
        render.prc.stop_edge(profile)
        shutil.rmtree(profile, ignore_errors=True)
        shutil.rmtree(out, ignore_errors=True)
        server.shutdown()


if __name__ == "__main__":
    main()
