"""Live check of the gateway keeping its settings through a lapsed engine heartbeat (interfaces.md, Section 8): a client
of the gateway's WebSocket switches the scope's persistence on (infinite length, so that the count only grows while the
picture is not started again), logs each picture's traces counted, and halfway runs a command that pauses the engine
(on the gateway's computer: kill -STOP, a pause, kill -CONT). With the settings kept the count goes on from where it
was; a gateway that let the engine go and sent its settings again would start it from zero.

    python engine_wait_live.py --url ws://HOST:8765/ws --pause-cmd "ssh USER@HOST 'kill -STOP $(pgrep -x engine); sleep 1.5; kill -CONT $(pgrep -x engine)'"
"""
import argparse
import asyncio
import json
import struct
import subprocess
import time

from aiohttp import ClientSession


async def main(args):
    rows = []
    async with ClientSession() as http:
        async with http.ws_connect(args.url, max_msg_size=64 * 1024 * 1024) as ws:
            await ws.send_str(json.dumps({"type": "views", "scope": True, "spectrum": False, "spectrogram": False,
                                          "persist": True, "readout": False}))
            await ws.send_str(json.dumps({"type": "persist", "on": True, "count": "record", "length_by": "infinite",
                                          "length": 0, "width": 800, "height": 200,
                                          "ranges": [[-0.05, 0.05], [-0.05, 0.05]], "seq": 1}))
            t0 = time.monotonic()
            paused = None
            status = ""
            while time.monotonic() - t0 < args.seconds:
                if paused is None and time.monotonic() - t0 > args.seconds / 2:
                    paused = subprocess.Popen(args.pause_cmd, shell=True)
                    print(f"{time.monotonic() - t0:6.2f} s  pause command started")
                try:
                    m = await asyncio.wait_for(ws.receive(), 0.5)
                except asyncio.TimeoutError:
                    continue
                t = time.monotonic() - t0
                if m.type.name == "TEXT":
                    d = json.loads(m.data)
                    if d.get("type") == "state":
                        s = f"{d.get('level')}: {d.get('status')}"
                        if s != status:
                            status = s
                            print(f"{t:6.2f} s  status {s}")
                elif m.type.name == "BINARY" and len(m.data) >= 64 and struct.unpack_from("<I", m.data, 0)[0] == 7:
                    records, seq = struct.unpack_from("<dd", m.data, 48)
                    rows.append((t, records, seq))
            if paused is not None:
                paused.wait(30)
    # the count's course: each picture's traces, and every step down (a picture started again)
    downs = [(a, b) for a, b in zip(rows, rows[1:]) if b[1] < a[1]]
    gaps = [(a, b) for a, b in zip(rows, rows[1:]) if b[0] - a[0] > 0.5]
    print(f"pictures {len(rows)}, traces counted from {rows[0][1]:.0f} to {rows[-1][1]:.0f}" if rows else "no picture")
    for a, b in gaps:
        print(f"  no picture from {a[0]:.2f} s to {b[0]:.2f} s: traces {a[1]:.0f} then {b[1]:.0f}")
    print(f"  steps down in the count (the picture started again): {len(downs)}")
    for a, b in downs:
        print(f"    at {b[0]:.2f} s: {a[1]:.0f} then {b[1]:.0f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True)
    ap.add_argument("--pause-cmd", required=True)
    ap.add_argument("--seconds", type=float, default=16.0)
    asyncio.run(main(ap.parse_args()))
