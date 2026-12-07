"""Short benchmark (about 12 s): decoding and drawing of result frames in a browser page, fed by a Python gateway.

A local aiohttp server (127.0.0.1 only) serves one page and a WebSocket. For 300 ticks at 30 Hz it sends three binary
frames: two 4096-point spectra (32-bit floats), an 8192-channel histogram (32-bit counts), and one second of a 192 kHz
trace reduced in Python to 1600 columns of minimum and maximum. The page decodes each frame into a typed array, draws
it on an 800 x 400 canvas with the Canvas 2D API (two polylines, a stepped line, vertical min-max strokes), and
answers with its decoding and drawing times. Drawing is timed twice: the drawing calls alone, and the calls followed by
reading back one pixel, which forces the browser to finish rasterising. The server also records the round trip from
before encoding a frame to receiving the page's answer, and the time Python takes to reduce the trace.

Run:  python browser_draw_benchmark.py   then open http://127.0.0.1:8765/ in a browser; the server prints the
results and writes them to ../research_records/browser_draw_benchmark_output.txt when the run is complete.
"""
import asyncio
import json
import platform
import struct
import sys
import time
from pathlib import Path

import numpy as np
from aiohttp import web

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "research_records" / "browser_draw_benchmark_output.txt"
PORT = 8765
TICKS = 300
PERIOD = 1 / 30
HEADER = struct.Struct("<IIII")      # sequence, kind (1 spectra, 2 histogram, 3 trace), rows, columns

PAGE = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Drawing benchmark</title></head>
<body style="font-family: sans-serif">
<canvas id="c" style="width:800px;height:400px;border:1px solid #888"></canvas>
<p id="s">connecting</p>
<script>
const cv = document.getElementById('c');
const dpr = window.devicePixelRatio || 1;
cv.width = 800 * dpr; cv.height = 400 * dpr;
const ctx = cv.getContext('2d');
const W = cv.width, H = cv.height;
const ws = new WebSocket('ws://' + location.host + '/ws');
ws.binaryType = 'arraybuffer';
let n = 0;
function drawSpectra(a, rows, cols) {
  ctx.clearRect(0, 0, W, H);
  ctx.lineWidth = dpr;
  for (let r = 0; r < rows; r++) {
    ctx.strokeStyle = r ? '#9E403D' : '#385C9E';
    ctx.beginPath();
    for (let i = 0; i < cols; i++) {
      const x = i * W / (cols - 1), y = H / 2 - a[r * cols + i] * H * 100;
      if (i) ctx.lineTo(x, y); else ctx.moveTo(x, y);
    }
    ctx.stroke();
  }
}
function drawHistogram(a, cols) {
  ctx.clearRect(0, 0, W, H);
  ctx.strokeStyle = '#385C9E'; ctx.lineWidth = dpr;
  ctx.beginPath();
  let ymax = 1; for (let i = 0; i < cols; i++) if (a[i] > ymax) ymax = a[i];
  for (let i = 0; i < cols; i++) {
    const x0 = i * W / cols, x1 = (i + 1) * W / cols, y = H - a[i] / ymax * H * 0.9;
    if (i) ctx.lineTo(x0, y); else ctx.moveTo(x0, y);
    ctx.lineTo(x1, y);
  }
  ctx.stroke();
}
function drawTrace(a, cols) {
  ctx.clearRect(0, 0, W, H);
  ctx.strokeStyle = '#4D4D4D'; ctx.lineWidth = dpr;
  ctx.beginPath();
  for (let i = 0; i < cols; i++) {
    const x = (i + 0.5) * W / cols;
    ctx.moveTo(x, H / 2 - a[i] * H / 10); ctx.lineTo(x, H / 2 - a[cols + i] * H / 10);
  }
  ctx.stroke();
}
ws.onmessage = (ev) => {
  const t0 = performance.now();
  const h = new Uint32Array(ev.data, 0, 4);
  const seq = h[0], kind = h[1], rows = h[2], cols = h[3];
  const a = kind === 2 ? new Uint32Array(ev.data, 16) : new Float32Array(ev.data, 16);
  const t1 = performance.now();
  if (kind === 1) drawSpectra(a, rows, cols);
  else if (kind === 2) drawHistogram(a, cols);
  else drawTrace(a, cols);
  const t2 = performance.now();
  ctx.getImageData(0, 0, 1, 1);
  const t3 = performance.now();
  ws.send(JSON.stringify({seq: seq, kind: kind, decode: t1 - t0, draw: t2 - t1, flushed: t3 - t1,
                          hidden: document.hidden}));
  n++;
  if (n % 30 === 0) document.getElementById('s').textContent = 'frames: ' + n;
};
ws.onclose = () => { document.getElementById('s').textContent = 'done, frames: ' + n; };
</script></body></html>
"""


def frames():
    rng = np.random.default_rng(5)
    spectra = (rng.standard_normal((2, 4096)) * 1e-3).astype(np.float32)
    hist = rng.poisson(50, 8192).astype(np.uint32)
    trace = rng.standard_normal(192_000).astype(np.float32)
    return spectra, hist, trace


def reduce_trace(trace, cols=1600):
    blocks = trace[: (len(trace) // cols) * cols].reshape(cols, -1)
    return np.vstack([blocks.min(axis=1), blocks.max(axis=1)])


async def page(request):
    return web.Response(text=PAGE, content_type="text/html")


def summary(values, unit="ms"):
    v = np.asarray(values, dtype=float)
    q = np.percentile(v, [50, 99])
    return f"median {q[0]:7.3f}  p99 {q[1]:7.3f}  max {v.max():7.3f} {unit}  (n = {len(v)})"


async def ws_handler(request):
    ws = web.WebSocketResponse(max_msg_size=0)
    await ws.prepare(request)
    spectra, hist, trace = frames()
    sent = {}
    acks = []
    reduce_times = []

    async def reader():
        async for msg in ws:
            if msg.type == web.WSMsgType.TEXT:
                d = json.loads(msg.data)
                d["rtt"] = (time.perf_counter() - sent[(d["seq"], d["kind"])]) * 1e3
                acks.append(d)

    rtask = asyncio.create_task(reader())
    next_t = time.perf_counter()
    for seq in range(TICKS):
        next_t += PERIOD
        await asyncio.sleep(max(0.0, next_t - time.perf_counter()))
        t = time.perf_counter()
        sent[(seq, 1)] = t
        await ws.send_bytes(HEADER.pack(seq, 1, 2, 4096) + spectra.tobytes())
        t = time.perf_counter()
        sent[(seq, 2)] = t
        await ws.send_bytes(HEADER.pack(seq, 2, 1, 8192) + hist.tobytes())
        t = time.perf_counter()
        sent[(seq, 3)] = t
        red = reduce_trace(trace)
        reduce_times.append((time.perf_counter() - t) * 1e3)
        await ws.send_bytes(HEADER.pack(seq, 3, 2, red.shape[1]) + red.astype(np.float32).tobytes())
    await asyncio.sleep(1.0)
    await ws.close()
    rtask.cancel()
    report(acks, reduce_times, request.headers.get("User-Agent", ""))
    asyncio.get_running_loop().call_later(0.5, lambda: sys.exit(0))
    return ws


def report(acks, reduce_times, ua):
    names = {1: "two 4096-point spectra", 2: "8192-channel histogram", 3: "1 s trace as 1600 min-max columns"}
    browser = " ".join(tok for tok in ua.split() if tok.startswith(("Chrome/", "Firefox/", "Edg/", "Safari/")))
    lines = [f"Python {platform.python_version()} | numpy {np.__version__} | CPU: {platform.processor()}",
             f"Browser engine tokens from the User-Agent: {browser}",
             f"Page hidden during any frame: {any(a.get('hidden') for a in acks)}",
             f"Python: reduce 192 000 samples to 1600 min-max columns: {summary(reduce_times)}"]
    for k in (1, 2, 3):
        sel = [a for a in acks if a["kind"] == k]
        if not sel:
            continue
        lines.append(names[k])
        lines.append(f"   decode into a typed array         {summary([a['decode'] for a in sel])}")
        lines.append(f"   drawing calls                     {summary([a['draw'] for a in sel])}")
        lines.append(f"   drawing calls + forced raster     {summary([a['flushed'] for a in sel])}")
        lines.append(f"   round trip, send to page's answer {summary([a['rtt'] for a in sel])}")
    text = "\n".join(lines)
    print(text, flush=True)
    OUT.write_text(text + "\n", encoding="utf-8")


def main():
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    app = web.Application()
    app.router.add_get("/", page)
    app.router.add_get("/ws", ws_handler)
    print(f"serving on http://127.0.0.1:{PORT}/", flush=True)
    web.run_app(app, host="127.0.0.1", port=PORT, print=None)


if __name__ == "__main__":
    main()
