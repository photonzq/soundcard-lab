"""Live check of the filter boxes' curves on the Generator page (notes/framework/interfaces.md, Section 25.5) against
the real gateway: the page keeps a preview of a slot's applied blocks only when the preview's summary is the applied
filter's, so the two must agree for the same blocks. The check starts its own engine (both streams in shared mode;
nothing plays) and gateway, and refuses to start while another engine runs. Over the gateway's WebSocket it applies a
filter to Source 4 (slot source3: a Butterworth high-pass at 20 Hz, order 2, and a notch at 50 Hz, Q 30), waits for the
state to show it loaded, asks for a preview of the same blocks as a filter box does, and compares the summary, the
sections and the rate. The preview's grid (Section 25.4) is 600 log points with the sections' roots' frequencies
added: the notch's null, 50 Hz, must be one of its points, at the floor of -300 dB with no phase and no group delay,
and the whole preview must equal the Python twin's plots (scm_client/genfilter.py) of the same blocks, every point
within the six digits both round to. Then the filter goes off, the engine is
stopped with SHUTDOWN and the gateway ends. Each check prints its value, the reference, the error and the tolerance.

    python frontend/checks/genfilter_curves_live_check.py [--port 8782]
           (SCM_ENGINE_BIN: the folder of the engine program; SCM_GATEWAY_BIN: the gateway, gateway_cmd.py)"""
import argparse
import asyncio
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from aiohttp import ClientSession, WSMsgType

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from end_to_end_check import FAILED, check, engine_bin  # noqa: E402
from scm_client import programs  # noqa: E402
from scm_client import genfilter as GF  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402
from gateway_cmd import gateway_command  # noqa: E402

SLOT = "source3"
BLOCKS = [{"kind": "highpass", "bypass": False, "type": "butterworth", "order": 2, "corner_hz": 20},
          {"kind": "notch", "bypass": False, "freq_hz": 50, "q": 30}]


async def next_of(ws, pred, timeout):
    """The next text message for which pred is true, or None after timeout seconds."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            msg = await ws.receive(timeout=max(0.05, end - time.monotonic()))
        except asyncio.TimeoutError:
            return None
        if msg.type != WSMsgType.TEXT:
            if msg.type in (WSMsgType.CLOSE, WSMsgType.CLOSED, WSMsgType.ERROR):
                return None
            continue
        m = json.loads(msg.data)
        if pred(m):
            return m
    return None


def applied_of(m):
    return ((m.get("generator") or {}).get("filters") or {}).get(SLOT) if m.get("type") == "state" else None


async def run(args):
    async with ClientSession() as http:
        t0 = time.monotonic()
        while True:
            try:
                ws = await http.ws_connect(f"http://127.0.0.1:{args.port}/ws", max_msg_size=0)
                break
            except OSError:
                if time.monotonic() - t0 > 20:
                    raise
                await asyncio.sleep(0.3)
        st = await next_of(ws, lambda m: m.get("type") == "state" and (m.get("output") or {}).get("state") == "running",
                           20)
        check("the gateway's state shows the output stream running (1 = yes)", float(st is not None), 1.0, 0)
        await ws.send_str(json.dumps({"type": "genfilter", "slot": SLOT, "action": "apply", "blocks": BLOCKS}))
        st = await next_of(ws, lambda m: bool(applied_of(m)) and applied_of(m).get("loaded"), 10)
        check("the filter applied and loaded in the state (1 = yes)", float(st is not None), 1.0, 0)
        if st is None:
            return
        a = applied_of(st)
        print(f"  applied summary: {a['summary']!r}, sections {a['sections']}, fs {a.get('fs')}")
        # a filter box's request: a preview of the applied blocks as the state lists them
        await ws.send_str(json.dumps({"type": "genfilter", "slot": SLOT, "action": "preview", "blocks": a["blocks"]}))
        v = await next_of(ws, lambda m: m.get("type") == "genfilter_view" and m.get("slot") == SLOT, 10)
        check("the gateway answers the preview (1 = yes)", float(v is not None), 1.0, 0)
        if v is None:
            return
        check("the preview's summary is the applied filter's, so the box keeps it (1 = yes)",
              float(v["summary"] == a["summary"]), 1.0, 0)
        check("the preview's sections are the applied filter's (count)", v["sections"], a["sections"], 0)
        check("the preview designed at the applied filter's rate (Hz)", v["fs"], a.get("fs", v["fs"]), 0)
        f, mag = np.array(v["f"], float), v["mag_db"]
        # the grid (interfaces.md, Section 25.4): 600 log points with the sections' roots' frequencies added
        check(f"the preview's grid, {len(f)} points: 600 log points and 1 to 2 roots' frequencies per section "
              f"({a['sections']} sections; 1 = yes)", float(600 < len(f) <= 600 + 2 * a["sections"]), 1.0, 0)
        check("  from 10 Hz (Hz)", f[0], 10.0, 1e-9)
        check("  to 0.45 fs (Hz)", f[-1], 0.45 * v["fs"], 1e-6 * v["fs"])
        check("  in rising order (1 = yes)", float(bool(np.all(np.diff(f) > 0))), 1.0, 0)
        k = int(np.argmin(np.abs(f - 50.0)))
        check("the notch's null, 50 Hz, is a point of the grid (Hz)", f[k], 50.0, 1e-4)
        check("  at the floor, -300 dB, so the box's curve reaches its bottom (dB)", mag[k], -300.0, 0)
        check("  with its phase and group delay not defined (1 = both null)",
              float(v["phase_deg"][k] is None and v["gd_ms"][k] is None), 1.0, 0)
        # the whole preview against the gateway's Python twin on the same blocks (both rounded to six digits)
        p = GF.plots(GF.design(a["blocks"], v["fs"]))
        check("the preview's grid is the Python twin's (points)", len(f), len(p["f"]), 0)
        if len(f) == len(p["f"]):
            check("  its frequencies (largest relative difference)",
                  float(np.max(np.abs(f / np.array(p["f"], float) - 1.0))), 0.0, 1e-6)
            both = [(x, y) for x, y in zip(mag, p["mag_db"]) if x is not None and y is not None]
            check("  its levels, every point (largest difference, dB)",
                  max(abs(x - y) for x, y in both) if len(both) == len(f) else 99.0, 0.0, 1e-3)
        await ws.send_str(json.dumps({"type": "genfilter", "slot": SLOT, "action": "off", "blocks": []}))
        st = await next_of(ws, lambda m: m.get("type") == "state" and not applied_of(m), 10)
        check("the filter off again: gone from the state (1 = yes)", float(st is not None), 1.0, 0)
        await ws.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8782)
    args = ap.parse_args()
    bindir = engine_bin()
    try:  # only one engine can run on a computer: never start a second one or stop another program's
        probe = Engine("genfilter-curves-probe")
        probe.connect()
        pid = probe.pid
        probe.close()
        print(f"an engine is already running (process {pid}); not started. Run this check when no engine runs.")
        sys.exit(2)
    except (EngineGone, FileNotFoundError, ValueError, OSError):
        pass
    logs = Path(tempfile.mkdtemp(prefix="scm-genfilter-curves-"))
    elog = open(logs / "engine.log", "w")
    glog = open(logs / "gateway.log", "w")
    eng = subprocess.Popen([str(bindir / programs.ENGINE), "--capture-shared", "--render-shared"], stdout=elog,
                           stderr=subprocess.STDOUT)
    gw = None
    try:
        time.sleep(1.5)
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)], stdout=glog, stderr=subprocess.STDOUT)
        asyncio.run(run(args))
    finally:
        if gw is not None:
            gw.terminate()
            gw.wait(5)
        try:
            e = Engine("genfilter-curves-check")
            e.connect()
            if e.pid == eng.pid:  # SHUTDOWN only to the engine this check started
                e.command(L.CMD_SHUTDOWN)
            e.close()
        except (EngineGone, FileNotFoundError, ValueError, OSError):
            pass
        try:
            eng.wait(10)
        except subprocess.TimeoutExpired:
            eng.kill()
        print("logs in", logs)
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")
    sys.exit(1 if FAILED else 0)


if __name__ == "__main__":
    main()
