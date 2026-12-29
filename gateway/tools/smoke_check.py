"""A first check of a running gateway, without an engine: the pages and
their files are served, the theme has the accent variables, and the WebSocket sends a state message whose fields are
those of the gateway's default state (gateway/src/state_defaults.inc). Prints one line per check with its
value, the reference, the error and the tolerance. Run on the desktop computer:

    python gateway/tools/smoke_check.py [--port 8766]"""
import argparse
import asyncio
import json
import re
from pathlib import Path

from aiohttp import ClientSession, WSMsgType

FAILED = []


def check(name, value, reference, tolerance=0):
    err = abs(value - reference)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value}, reference {reference}, error {err}, tolerance {tolerance}")


def defaults():
    text = (Path(__file__).resolve().parents[1] / "src" / "state_defaults.inc").read_text(encoding="utf-8")
    # the JSON text is written as one string literal per line, which the compiler joins
    return json.loads("".join(re.findall(r'R"json\((.*?)\)json"', text, re.S)))


async def run(port):
    base = f"http://127.0.0.1:{port}"
    async with ClientSession() as http:
        for path in ("/", "/generator", "/lockin", "/meters", "/filters", "/fra", "/sweeps", "/static/style.css",
                     "/static/plot.js"):
            async with http.get(base + path) as r:
                body = await r.read()
                check(f"GET {path}: status 200 and a body", int(r.status == 200 and len(body) > 100), 1)
                check(f"GET {path}: Cache-Control no-cache", int(r.headers.get("Cache-Control") == "no-cache"), 1)
        async with http.get(base + "/static/../gateway.py") as r:
            check("GET /static/../gateway.py: refused", int(r.status in (400, 403, 404)), 1)
        async with http.get(base + "/theme.css") as r:
            css = await r.text()
            check("theme.css has --accent, --accent-dark1 and --accent-dark2",
                  int(all(v in css for v in ("--accent:", "--accent-dark1:", "--accent-dark2:"))), 1)
        async with http.get(base + "/favicon.ico") as r:
            check("favicon.ico: status", r.status, 200)
            check("favicon.ico: MIME type", int(r.content_type == "image/vnd.microsoft.icon"), 1)
            icon = await r.read()
            count = int.from_bytes(icon[4:6], "little")
            check("favicon.ico: ICO header and directory",
                  int(icon[:4] == b"\x00\x00\x01\x00" and count > 0 and len(icon) > 6 + 16 * count), 1)
            tag = r.headers.get("ETag")
            check("favicon.ico: revalidate", int(bool(tag) and r.headers.get("Cache-Control") == "no-cache"), 1)
        if tag:
            async with http.get(base + "/favicon.ico", headers={"If-None-Match": tag}) as r:
                check("favicon.ico: unchanged", r.status, 304)
        async with http.post(base + "/stop", data="x", headers={"Content-Type": "text/plain"}) as r:
            check("POST /stop as text: 415", r.status, 415)
        ref = defaults()
        async with http.ws_connect(base + "/ws") as ws:
            state = None
            for _ in range(20):
                msg = await asyncio.wait_for(ws.receive(), 5.0)
                if msg.type == WSMsgType.TEXT:
                    m = json.loads(msg.data)
                    if m.get("type") == "state":
                        state = m
                        break
            check("a state message arrives", int(state is not None), 1)
            if state is not None:
                missing = sorted(set(ref) - set(state))
                print(f"    fields missing: {missing}")
                check("the state message has every field of the Python gateway's", len(missing), 0)

                def shape(v):
                    if isinstance(v, dict):
                        return {k: shape(x) for k, x in v.items()}
                    if isinstance(v, list):
                        return [shape(x) for x in v[:1]]
                    return type(v).__name__ if v is not None else None
                for key in ("scope", "spectrum", "tone", "sources", "lockin", "filter", "generator", "impedance"):
                    if key in state:
                        check(f"field {key}: the same keys as the Python gateway's",
                              int(set(json.dumps(shape(state[key]))) == set(json.dumps(shape(ref[key])))
                                  if False else (set(state[key]) == set(ref[key]) if isinstance(ref[key], dict) else
                                                 len(state[key]) == len(ref[key]))), 1)
    print(f"{len(FAILED)} checks failed: {FAILED}" if FAILED else "all checks passed")


ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, default=8766)
asyncio.run(run(ap.parse_args().port))
