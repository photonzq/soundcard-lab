"""Watch the input's controls through the gateway (interfaces.md, Section 28.6) and print them each time they change:
the mode, the microphone in use, the total gain, each control (kind, value, on the path, set by the engine), the
routes and the outside sources' messages, one block per change with the time since the start. Used on the Linux test
machine to follow a microphone switch (plan Section 37.9). Optionally sends one page request first.

    python input_controls_watch.py [--url ws://127.0.0.1:8765/ws] [--seconds 300]
                                   [--send '{"type": "input_controls", "action": "refresh"}']
"""
import argparse
import asyncio
import json
import time

import aiohttp


def summary(ic):
    if ic is None:
        return ["input_controls: null"]
    total = ic.get("total_db")
    lines = [f"mode {ic.get('mode')}, card {ic.get('card')!r}, microphone {ic.get('microphone')!r}, "
             f"total {'—' if total is None else f'{total:+.2f} dB'}, channels {ic.get('channel_map')}, "
             f"base {ic.get('base_volume')}, route volume {ic.get('route_volume')}"]
    for c in ic.get("controls", []):
        v = c.get("value_db")
        lines.append(f"  [{c.get('index')}] {c.get('name'):<20} {c.get('kind'):<8} {c.get('place'):<9} "
                     f"{'—' if v is None else f'{v:+7.2f} dB'}  path {int(bool(c.get('in_path')))}  "
                     f"set {int(bool(c.get('set_by_engine')))}  writable {int(bool(c.get('writable')))}  "
                     f"({c.get('where')})")
    for r in ic.get("routes", []):
        lines.append(f"  route {r.get('name')} ({r.get('description')}): available {r.get('available')}"
                     f"{', ACTIVE' if r.get('active') else ''}")
    for s in ic.get("sources", []):
        if s.get("status") not in ("ok", "not_used"):
            lines.append(f"  source {s.get('part')} {s.get('status')} [{s.get('tool')}]: {s.get('message')}")
    if ic.get("message"):
        lines.append(f"  reply: {ic.get('message')}")
    return lines


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="ws://127.0.0.1:8765/ws")
    ap.add_argument("--seconds", type=float, default=300.0)
    ap.add_argument("--send", default="")
    a = ap.parse_args()
    t0 = time.monotonic()
    last = None
    async with aiohttp.ClientSession() as session:
        async with session.ws_connect(a.url, heartbeat=10) as ws:
            if a.send:
                await ws.send_str(a.send)
                print(f"{0.0:7.1f} s sent {a.send}", flush=True)
            while time.monotonic() - t0 < a.seconds:
                try:
                    msg = await ws.receive(timeout=max(0.1, a.seconds - (time.monotonic() - t0)))
                except asyncio.TimeoutError:
                    break
                if msg.type != aiohttp.WSMsgType.TEXT:
                    if msg.type in (aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.ERROR):
                        print("the gateway closed the connection", flush=True)
                        break
                    continue
                m = json.loads(msg.data)
                if m.get("type") != "state":
                    continue
                ic = m.get("input_controls")
                view = summary(ic)
                # Changes only; the update counter alone does not count as a change.
                if view != last:
                    print(f"{time.monotonic() - t0:7.1f} s", flush=True)
                    print("\n".join(view), flush=True)
                    last = view


if __name__ == "__main__":
    asyncio.run(main())
