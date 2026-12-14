"""Benchmark and pixel check of keepAxes (plot.js; interfaces.md, Section 9.9), in a headless Microsoft Edge with a
fresh profile and no GPU (the canvases drawn on the processor, as in the checks and performance_review.md), with no
engine and no gateway: the repository's frontend/web/plot.js draws a scope-like plot (a 1200 x 400 canvas, eleven x
labels, nine y labels, the units, two traces of 2000 points that move from frame to frame) on canvases made with and
without keepAxes.

1. Pixels: canvas A (keepAxes) draws frames 0 to N-1, canvas B (a full repaint) draws frame N-1 alone; their pixels
   are compared, and again after the y labels change on A at frame N/2 (its margins painted again).
2. Time: each kind draws F frames; after each frame getImageData of one pixel makes the browser draw the frame's
   commands on the processor at once, so that the time counted holds the drawing, not only the recording of the
   commands; the median of five rounds, in milliseconds a frame. A second plot without traces gives the axes' share.

Usage: python keep_axes_bench.py <repository root> [--frames 400] [--port 9391]
Prints the results as text; writes nothing into the repository.
"""
import argparse
import json
import re
import subprocess
import tempfile
from pathlib import Path

PAGE = r"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
:root { --plot: #ffffff; --grid: #e6e6e6; --text2: #5d5d5d; --frame: #a0a0a0; --error: #c42b1c; --zero: #c8c8c8;
        --text-disabled: #a0a0a0; --axis-stroke: #888888; --warning: #9d5d00; --ch1: #0063b1; --ch2: #c239b3; }
canvas { display: block; width: 1200px; height: 400px; }
</style></head><body>
<canvas id="a"></canvas><canvas id="b"></canvas><canvas id="c"></canvas>
<pre id="out">running</pre>
<script>const ScmDisplay = {pixelRatio: () => 1, backdropOf: () => "#f3f3f3", onChange: () => {}};</script>
<script src="PLOTJS"></script>
<script>
const W = 1200, H = 400, N = 2000;
const xs = new Float32Array(N), ys = [new Float32Array(N), new Float32Array(N)];
function traces(f) {
    for (let i = 0; i < N; i++) {
        xs[i] = i / (N - 1);
        ys[0][i] = 0.8 * Math.sin(2 * Math.PI * (i / 180 + f / 37)) + 0.05 * Math.sin(i * 1.7 + f);
        ys[1][i] = 0.5 * Math.sin(2 * Math.PI * (i / 90 + f / 23));
    }
}
function draw(P, f, yLabels, withTraces = true) {
    P.m.l = 60;
    P.begin();
    for (let k = 0; k <= 10; k++) P.gridX(k / 10 * P.pw, k % 2 === 0 ? String((k - 5) * 2) : null);
    yLabels.forEach((t, k) => P.gridY(k / (yLabels.length - 1) * P.ph, t));
    if (withTraces) {
        traces(f);
        P.clip();
        const c = P.ctx;
        for (let ch = 0; ch < 2; ch++) {
            c.strokeStyle = cssVar(ch ? "--ch2" : "--ch1"); c.lineWidth = 1;
            c.beginPath();
            for (let i = 0; i < N; i++) {
                const x = P.m.l + xs[i] * P.pw, y = P.m.t + (1 - (ys[ch][i] + 1) / 2) * P.ph;
                if (i) c.lineTo(x, y); else c.moveTo(x, y);
            }
            c.stroke();
        }
        P.unclip();
    }
    P.frame("ms", "FS");
}
const Y1 = ["1.00", "0.75", "0.50", "0.25", "0.00", "-0.25", "-0.50", "-0.75", "-1.00"];
const Y2 = ["2.0", "1.5", "1.0", "0.5", "0.0", "-0.5", "-1.0", "-1.5", "-2.0"];
const flush = P => P.ctx.getImageData(0, 0, 1, 1);
function pixels(P) { return P.ctx.getImageData(0, 0, P.canvas.width, P.canvas.height).data; }
const where = [];  // the first differing pixels: [x, y, A's RGB, B's RGB]
function differing(a, b) {
    let n = 0;
    for (let i = 0; i < a.length; i += 4)
        if (a[i] !== b[i] || a[i + 1] !== b[i + 1] || a[i + 2] !== b[i + 2]) {
            n++;
            if (where.length < 6) where.push([(i / 4) % W, Math.floor(i / 4 / W), [a[i], a[i + 1], a[i + 2]], [b[i], b[i + 1], b[i + 2]]]);
        }
    return n;
}
const out = {};
const A = new Plot(document.getElementById("a"), 14, null, {keepAxes: true});
const B = new Plot(document.getElementById("b"), 14, null);
const NF = 60;
for (let f = 0; f < NF; f++) draw(A, f, Y1);
draw(B, NF - 1, Y1);
out.pixels_same_axes = differing(pixels(A), pixels(B));
for (let f = NF; f < 2 * NF; f++) draw(A, f, f < NF + NF / 2 ? Y1 : Y2);
draw(B, 2 * NF - 1, Y2);
out.pixels_after_label_change = differing(pixels(A), pixels(B));
A.stale("No data from the gateway for 3 s, the traces shown are the last ones received, wider than the plot");
draw(A, 2 * NF, Y2);
draw(B, 2 * NF, Y2);
out.pixels_after_stale_line = differing(pixels(A), pixels(B));
out.pixels_total = A.canvas.width * A.canvas.height;
out.where = JSON.stringify(where);
out.margin = [A.m.l, A.m.t, A.pw, A.ph];
const F = FRAMES;
function time(P, withTraces) {
    const rounds = [];
    for (let r = 0; r < 5; r++) {
        const t0 = performance.now();
        for (let f = 0; f < F; f++) { draw(P, f, Y1, withTraces); flush(P); }
        rounds.push((performance.now() - t0) / F);
    }
    rounds.sort((a, b) => a - b);
    return rounds[2];
}
const C = new Plot(document.getElementById("c"), 14, null, {keepAxes: true});
time(B, true); time(C, true);  // warm-up
out.ms_full_with_traces = time(B, true);
out.ms_keep_with_traces = time(C, true);
out.ms_full_axes_only = time(B, false);
out.ms_keep_axes_only = time(C, false);
document.getElementById("out").textContent = "RESULT " + JSON.stringify(out);
</script></body></html>
"""


async def run_page(url, edge, port):
    """Opens url in a headless Edge with a fresh profile over the DevTools protocol (Edge's launcher hands over to a
    process of its own, so the page's text cannot be read from its output) and returns the page's result line."""
    import asyncio
    import sys
    from aiohttp import ClientSession
    profile = Path(tempfile.mkdtemp(prefix="scm-edge-profile-"))
    proc = subprocess.Popen([edge, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                             "--disable-extensions", "--allow-file-access-from-files", f"--user-data-dir={profile}",
                             f"--remote-debugging-port={port}", "--window-size=1300,1400", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        async with ClientSession() as http:
            for _ in range(100):
                try:
                    targets = await (await http.get(f"http://127.0.0.1:{port}/json/list")).json()
                    target = next(t for t in targets if t.get("type") == "page")
                    break
                except Exception:
                    await asyncio.sleep(0.2)
            ws = await http.ws_connect(target["webSocketDebuggerUrl"], max_msg_size=64 * 1024 * 1024)
            cdp = Cdp(ws)
            task = asyncio.create_task(cdp.pump())
            await cdp.call("Runtime.enable")
            await cdp.call("Page.enable")
            await cdp.call("Page.navigate", url=url)
            for _ in range(1200):
                await asyncio.sleep(0.5)
                try:
                    text = await cdp.js("document.getElementById('out') ? document.getElementById('out').textContent : ''")
                except Exception:
                    continue
                if text and text.startswith("RESULT"):
                    task.cancel()
                    return text, cdp.errors
            task.cancel()
            return "", cdp.errors
    finally:
        proc.terminate()
        stop_edge(profile)


def main():
    import asyncio
    import sys
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--frames", type=int, default=400)
    ap.add_argument("--port", type=int, default=9391)
    args = ap.parse_args()
    root = Path(args.root).resolve()
    sys.path.insert(0, str(root / "frontend" / "checks"))
    sys.path.insert(0, str(root / "frontend"))
    global Cdp, stop_edge
    from page_render_check import EDGE, Cdp, free_port, stop_edge  # noqa: E402
    plot_js = root / "frontend" / "web" / "plot.js"
    work = Path(tempfile.mkdtemp(prefix="scm-keepaxes-"))
    page = work / "bench.html"
    page.write_text(PAGE.replace("PLOTJS", plot_js.as_uri()).replace("FRAMES", str(args.frames)), encoding="utf-8")
    text, errors = asyncio.run(run_page(page.as_uri(), str(EDGE), free_port(args.port)))
    m = re.search(r"RESULT (\{.*\})", text)
    if not m:
        print("no result; page errors:", errors)
        raise SystemExit(1)
    for k, v in json.loads(m.group(1)).items():
        print(f"{k}: {v:.4f}" if isinstance(v, float) else f"{k}: {v}")


if __name__ == "__main__":
    main()
