"""Screenshots of the Sweeps page (interfaces.md, Section 26.4), the frequency-response page without its level sweep and
the Meters page's harmonic readings (Section 26.6), in a headless Microsoft Edge with a fresh temporary profile. The
gateway runs in a process of its own with the stand-in engine of frontend/checks/sweep_standin.py (the modelled device
y = 0.5 x - 0.2 x^3 with noise of 3e-6 FS on input 2, the device's input on input 1): its loop is replaced by one
that sends the state message, with stand-in records of the audio streams, and the meters of the stand-in, so that no
engine runs and nothing is played. Prints what the pages show and the JavaScript errors they raised.
Usage: python sweeps_shots.py <repository root> <out dir>
       python sweeps_shots.py serve <repository root> <port>   (the gateway with the stand-in, started by the first)"""
import asyncio
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

PORT, CDP = 8851, 9301


def serve(repo, port):
    sys.path.insert(0, str(repo / "frontend" / "checks"))
    sys.path.insert(0, str(repo / "frontend"))
    import numpy as np
    from aiohttp import web
    import sweep_standin as SI
    import gateway
    from scm_client import sweeper as SW

    gw = gateway.Gateway(30.0)
    eng = SI.StandInEngine(step_s=0.25)
    SI.install(gw, SW, eng)
    gw.results.slots["fra"] = {"index": 3, "kind": 3, "max_channels": 2, "max_points": 128}
    gw._set_status("stand-in engine, no audio", "ok")

    def stream(direction, device):
        return {"slot": 0 if direction == "input" else 1, "direction": direction, "device": device, "state": "running",
                "share_mode": "exclusive", "rate": 48000, "channels": 2, "format": "int24", "buffer_frames": 480,
                "measured_rate_hz": 48000.0,
                "counters": {"clipped_samples": 0}, "processing": {"mode": "exclusive", "raw_active": True},
                "volume": {"known": False}}
    base = gw._state_message

    def state_message():
        m = json.loads(base())
        m["input"], m["output"] = stream("input", "Line In (stand-in)"), stream("output", "Line Out (stand-in)")
        return json.dumps(m)
    gw._state_message = state_message

    def meters_result(number):
        # input 1 reads the tone, input 2 has no reading of this interval
        v = np.zeros((2, 48), dtype=np.float32)
        v[:, 0], v[:, 1], v[:, 9:21] = 1, 0.0707, -20.0
        v[0, 26:36] = [3, 1000.0, -20.0, 0.31, -96.5, -118.2, -96.6, -125.0, -999.0, 47]
        v[1, 26] = 2
        return SI.make_result(6, number, v, 0, 4800)

    async def pump():
        t_state, n = 0.0, 0
        while True:
            t = time.monotonic()
            n += 1
            eng.results.publish("meters", meters_result(n))
            await gw._send_meters()
            await gw._meters_harm_sync()
            if gw.sockets and (gw.state_dirty or t >= t_state):
                t_state, gw.state_dirty = t + 1.0, False
                await gw._broadcast(gw._state_message())
            await asyncio.sleep(0.1)
    gw.pump = pump
    web.run_app(gateway.make_app(gw), host="127.0.0.1", port=port, print=None)


async def shoot(repo, out):
    sys.path.insert(0, str(repo / "frontend" / "checks"))
    import page_render_check as prc
    from aiohttp import ClientSession

    async def text(cdp, id_):
        return await cdp.js(f"document.getElementById('{id_}').innerText")

    async def wait_done(cdp, run, seconds=60):
        t0 = time.monotonic()
        while time.monotonic() - t0 < seconds:
            if await cdp.js(f"!!result && result.run === {run} && status.phase !== 'measuring'"):
                return True
            await asyncio.sleep(0.3)
        return False

    async with ClientSession() as http:
        await prc.wait_for_page(http, f"http://127.0.0.1:{PORT}/sweeps")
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
        for domain in ("Page", "Runtime", "Log"):
            await cdp.call(f"{domain}.enable")
        await cdp.call("Emulation.setDeviceMetricsOverride", width=1600, height=1000, deviceScaleFactor=1, mobile=False)

        # 1. the page set up: a sweep of level at 1 kHz, the device's input on input 1 as the reference
        await cdp.call("Page.navigate", url=f"http://127.0.0.1:{PORT}/sweeps")
        await asyncio.sleep(2.5)
        for id_, v in (("sw-lstart", "-60"), ("sw-lstop", "0"), ("sw-lstep", "1"), ("sw-fstart", "1000"),
                       ("sw-response", "1"), ("sw-reference", "0"), ("sw-settle", "300"), ("sw-dwell", "500")):
            await cdp.js(f"{prc.SET}('{id_}', '{v}')")
        await cdp.js("document.getElementById('sw-stops-box').open = true; true")
        await asyncio.sleep(0.5)
        await cdp.shot(out / "sweeps_1_setup.png")
        print("  steps line:", await text(cdp, "sw-steps"), "| devices:", await text(cdp, "sw-devices"))

        # 2. the sweep of level run to its end, with its readings
        await cdp.js("document.getElementById('sw-stops-box').open = false; document.getElementById('sw-start').click(); true")
        print("  level sweep done:", await wait_done(cdp, 1))
        await asyncio.sleep(0.8)
        await cdp.shot(out / "sweeps_2_level_done.png")
        print("  message:", await text(cdp, "sw-message"))
        print("  readings:", (await text(cdp, "sw-readings")).replace("\n", " | "))
        await cdp.js(f"{prc.SET}('sw-axis', 'recv')")
        await asyncio.sleep(0.5)
        await cdp.shot(out / "sweeps_3_level_against_received.png")
        await cdp.js(f"{prc.SET}('sw-axis', 'gen')")

        # 3. a grid: -40 to 0 dBFS in 2 dB at 100 Hz, 1 kHz and 10 kHz, with the harmonics and the phase plotted
        await cdp.js("document.getElementById('sw-plots-open').click(); true")
        await asyncio.sleep(0.3)
        for q in ("harmonics", "phase"):
            await cdp.js(f"(function () {{ const b = document.getElementById('sw-q-{q}'); b.checked = true; "
                         f"b.dispatchEvent(new Event('change')); return true; }})()")
        await cdp.js("(function () { const b = document.getElementById('sw-q-gain'); b.checked = false; "
                     "b.dispatchEvent(new Event('change')); return true; })()")
        await asyncio.sleep(0.4)
        await cdp.shot(out / "sweeps_4_plots_dialog.png")
        await cdp.js("document.getElementById('sw-plots-close').click(); true")
        for id_, v in (("sw-fmode", "range"), ("sw-fstart", "100"), ("sw-fstop", "10000"), ("sw-fppd", "1"),
                       ("sw-lstart", "-40"), ("sw-lstep", "2"), ("sw-order", "levels_inner")):
            await cdp.js(f"{prc.SET}('{id_}', '{v}')")
        await cdp.js("document.getElementById('sw-start').click(); true")
        print("  grid done:", await wait_done(cdp, 2))
        await asyncio.sleep(0.8)
        await cdp.shot(out / "sweeps_5_grid.png")
        print("  keys:", await text(cdp, "sw-keys"), "| result:", await text(cdp, "sw-result-info"))

        # 4. CCIF from -40 to -6 dBFS, intermodulation plotted
        await cdp.js("(function () { const b = document.getElementById('sw-q-imd'); b.checked = true; "
                     "b.dispatchEvent(new Event('change')); return true; })()")
        for q in ("harmonics", "phase", "thdn"):
            await cdp.js(f"(function () {{ const b = document.getElementById('sw-q-{q}'); b.checked = false; "
                         f"b.dispatchEvent(new Event('change')); return true; }})()")
        for id_, v in (("sw-fmode", "one"), ("sw-stimulus", "ccif"), ("sw-lstart", "-40"), ("sw-lstop", "-6")):
            await cdp.js(f"{prc.SET}('{id_}', '{v}')")
        await cdp.js("document.getElementById('sw-start').click(); true")
        print("  CCIF done:", await wait_done(cdp, 3))
        await asyncio.sleep(0.8)
        await cdp.shot(out / "sweeps_6_ccif.png")
        print("  errors on the Sweeps page:", cdp.errors or "none")

        # 5. the frequency-response page without its level sweep
        n_err = len(cdp.errors)
        await cdp.call("Page.navigate", url=f"http://127.0.0.1:{PORT}/fra")
        await asyncio.sleep(2.5)
        await cdp.shot(out / "sweeps_7_fra_page.png")
        print("  FRA methods:", await cdp.js("[...document.getElementById('fra-method').options].map(o => o.text)"))
        print("  FRA panels:", await cdp.js("[...document.querySelectorAll('.plot')].map(p => p.id + (p.hidden ? ' (hidden)' : ''))"))
        print("  errors on the FRA page:", cdp.errors[n_err:] or "none")

        # 6. the Meters page with the harmonic readings
        n_err = len(cdp.errors)
        await cdp.call("Page.navigate", url=f"http://127.0.0.1:{PORT}/meters")
        await asyncio.sleep(2.0)
        await cdp.js("(function () { const b = document.getElementById('mt-harm-on'); b.checked = true; "
                     "b.dispatchEvent(new Event('change')); return true; })()")
        await asyncio.sleep(1.5)
        await cdp.shot(out / "sweeps_8_meters_harmonics.png")
        print("  meters table:", (await text(cdp, "mt-harm-table")).replace("\n", " | "))
        await cdp.js("document.getElementById('mt-harm-help-i').click(); true")
        await asyncio.sleep(0.4)
        await cdp.shot(out / "sweeps_9_meters_harmonics_bubble.png")
        print("  errors on the Meters page:", cdp.errors[n_err:] or "none")
        task.cancel()
        await ws.close()


def main():
    sys.stdout.reconfigure(encoding="utf-8")  # the pages write arrows, minus signs and ohms
    if sys.argv[1] == "serve":
        serve(Path(sys.argv[2]), int(sys.argv[3]))
        return
    repo, out = Path(sys.argv[1]), Path(sys.argv[2])
    sys.path.insert(0, str(repo / "frontend" / "checks"))
    import page_render_check as prc
    out.mkdir(parents=True, exist_ok=True)
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-"))
    glog = open(out / "gateway_sweeps_shots.txt", "w")
    gw = subprocess.Popen([sys.executable, __file__, "serve", str(repo), str(PORT)], stdout=glog,
                          stderr=subprocess.STDOUT)
    edge = subprocess.Popen([str(prc.EDGE), "--headless=new", "--disable-gpu", "--no-first-run",
                             "--no-default-browser-check", "--disable-extensions", "--mute-audio",
                             f"--remote-debugging-port={CDP}", f"--user-data-dir={profile}", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        asyncio.run(shoot(repo, out))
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
