"""Short benchmark (about 10 s): what a Python web gateway costs between the engine's results and a browser.

A gateway reads result snapshots (here: two 4096-point spectra in 32-bit floats, and an 8192-channel histogram in
32-bit counts), encodes them and sends them through a WebSocket. This script measures

  1. the encoding: raw bytes behind a small binary header, JSON of the values (standard library), orjson with its
     NumPy option, and MessagePack of the raw bytes; time per snapshot and size;
  2. the one-way latency of a WebSocket frame from a server process (aiohttp) to a client process on the same PC,
     for the binary spectrum frame (1000 frames, one every 2 ms) and the JSON spectrum frame (300 frames, one every
     20 ms, since JSON takes several milliseconds to encode); the latency counts from before the encoding to after
     the client's decoding into a NumPy array.

The browser's own decoding and drawing are not included. On Windows time.perf_counter_ns() reads the performance
counter (QPC), common to all processes, so the send time travels in the frame header.
"""
import asyncio
import json
import platform
import struct
import sys
import time
from multiprocessing import Process, Queue

import numpy as np

# frames and spacing per kind: JSON takes several ms to encode, so it is paced slower to avoid measuring a queue
PACING = {"binary": (1000, 0.002), "json": (300, 0.020)}


def make_payloads():
    rng = np.random.default_rng(4)
    spectra = (rng.standard_normal((2, 4096)) * 1e-3).astype(np.float32)
    hist = rng.poisson(50, 8192).astype(np.uint32)
    return spectra, hist


HEADER = struct.Struct("<qIIII")   # send time (ns), sequence, dtype code, rows, columns


def encode_binary(arr, seq=0, t=0):
    a = np.atleast_2d(arr)
    code = 1 if a.dtype == np.float32 else 2
    return HEADER.pack(t, seq, code, a.shape[0], a.shape[1]) + a.tobytes()


def encode_json(arr, seq=0, t=0):
    return json.dumps({"t": t, "seq": seq, "data": arr.tolist()}).encode()


def timed(fn, n=200):
    t = []
    for _ in range(n):
        t0 = time.perf_counter()
        out = fn()
        t.append(time.perf_counter() - t0)
    return float(np.median(t)), len(out)


def encoding_tests():
    import msgpack
    import orjson
    spectra, hist = make_payloads()
    print("1. Encoding one snapshot (median of 200)")
    for name, arr in (("two 4096-point spectra, float32", spectra), ("8192-channel histogram, uint32", hist)):
        for label, fn in (
                ("raw bytes + 24-byte header", lambda: encode_binary(arr)),
                ("JSON, standard library", lambda: encode_json(arr)),
                ("orjson, NumPy option", lambda: orjson.dumps({"data": arr}, option=orjson.OPT_SERIALIZE_NUMPY)),
                ("MessagePack of the raw bytes", lambda: msgpack.packb({"data": arr.tobytes()})),
        ):
            t, size = timed(fn)
            print(f"   {name:<34s} {label:<30s} {t * 1e3:8.3f} ms  {size / 1024:8.1f} kB")


def ws_server(port_q, kind):
    from aiohttp import web
    spectra, _ = make_payloads()

    async def handler(request):
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        await ws.receive()                     # wait for the client's "ready"
        n_frames, period = PACING[kind]
        next_t = time.perf_counter()
        for seq in range(n_frames):
            next_t += period
            await asyncio.sleep(max(0.0, next_t - time.perf_counter()))
            t = time.perf_counter_ns()
            if kind == "binary":
                await ws.send_bytes(encode_binary(spectra, seq, t))
            else:
                await ws.send_str(encode_json(spectra, seq, t).decode())
        await ws.close()
        return ws

    async def main():
        app = web.Application()
        app.router.add_get("/ws", handler)
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, "127.0.0.1", 0)
        await site.start()
        port = site._server.sockets[0].getsockname()[1]
        port_q.put(port)
        await asyncio.sleep(30)
        await runner.cleanup()

    asyncio.run(main())


async def ws_client(port, kind):
    import aiohttp
    lat = []
    async with aiohttp.ClientSession() as s:
        async with s.ws_connect(f"http://127.0.0.1:{port}/ws", max_msg_size=0) as ws:
            await ws.send_str("ready")
            async for msg in ws:
                now = time.perf_counter_ns()
                if msg.type == aiohttp.WSMsgType.BINARY:
                    t, seq, code, r, c = HEADER.unpack_from(msg.data)
                    arr = np.frombuffer(msg.data, dtype=np.float32, offset=HEADER.size).reshape(r, c)
                    lat.append((now - t) * 1e-9)
                elif msg.type == aiohttp.WSMsgType.TEXT:
                    d = json.loads(msg.data)
                    arr = np.asarray(d["data"], dtype=np.float32)
                    lat.append((time.perf_counter_ns() - d["t"]) * 1e-9)
                else:
                    break
    return lat


def ws_tests():
    print("2. WebSocket frame, server process -> client process on this PC, aiohttp (latency from before the "
          "encoding to after the client's decoding into a NumPy array)")
    for kind in ("binary", "json"):
        q = Queue()
        p = Process(target=ws_server, args=(q, kind))
        p.start()
        port = q.get(timeout=30)
        lat = asyncio.run(ws_client(port, kind))
        p.terminate()
        p.join()
        v = np.array(lat) * 1e3
        q50, q99, q999 = np.percentile(v, [50, 99, 99.9])
        n_frames, period = PACING[kind]
        print(f"   {kind:<7s} spectrum frame, one per {period * 1e3:.0f} ms: median {q50:7.3f}  p99 {q99:7.3f}  p99.9 {q999:7.3f}  "
              f"max {v.max():7.3f} ms  (n = {len(v)})")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    import aiohttp
    print("Python", platform.python_version(), "| numpy", np.__version__, "| aiohttp", aiohttp.__version__,
          "| CPU:", platform.processor())
    encoding_tests()
    ws_tests()
