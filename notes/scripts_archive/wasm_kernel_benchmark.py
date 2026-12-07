"""Short benchmark (a few seconds): one DSP kernel as WebAssembly, as JavaScript, in NumPy and with numba.

The kernel is the pole-zero-corrected trapezoid of Section 13.2 written as a per-sample loop (rise k = 4 samples,
k + flat l = 5, decay constant M = 9.6 samples), over one second of a 192 kHz signal in 64-bit floats. No WebAssembly
compiler is installed on this machine, so the module is assembled here by hand: the script writes the binary format
byte by byte (type, function, memory, export and code sections) and the loop in WebAssembly instructions. A small
JavaScript runner then times the module and the same loop in plain JavaScript under Node.js, whose V8 engine is the
one in Chromium-based browsers; no browser is used. Python times the vectorised NumPy form and a numba loop. All four
results are checked against each other.

Outputs go to scripts_archive/wasm_kernel/ (trapezoid.wasm, runner.js), and the printed table to
../research_records/wasm_kernel_benchmark_output.txt.
Run:  python wasm_kernel_benchmark.py
"""
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
WORK = HERE / "wasm_kernel"
OUT = HERE.parent / "research_records" / "wasm_kernel_benchmark_output.txt"
N, K, L, M = 192_000, 4, 5, 9.6
REPS = 60


# ------------------------------------------------------------------ WebAssembly binary, written by hand
def uleb(n):
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def sleb(n):
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if (n == 0 and not b & 0x40) or (n == -1 and b & 0x40):
            out.append(b)
            return bytes(out)
        out.append(b | 0x80)


def vec(items):
    return uleb(len(items)) + b"".join(items)


def name(s):
    return uleb(len(s)) + s.encode()


def section(sid, payload):
    return bytes([sid]) + uleb(len(payload)) + payload


I32, F64 = 0x7F, 0x7C
LGET, LSET = 0x20, 0x21
I32C, I32ADD, I32SUB, I32SHL, I32GES = 0x41, 0x6A, 0x6B, 0x74, 0x4E
F64LOAD, F64STORE, F64ADD, F64SUB, F64MUL = 0x2B, 0x39, 0xA0, 0xA1, 0xA2
BLOCK, LOOP, IF, END, BR, BRIF, VOID = 0x02, 0x03, 0x04, 0x0B, 0x0C, 0x0D, 0x40
MEMARG = bytes([3, 0])        # alignment 2^3, offset 0

# parameters: 0 n (i32), 1 k (i32), 2 l (i32), 3 m (f64); locals: 4 i (i32), 5 d, 6 p, 7 s (f64), 8 out (i32)
n_, k_, l_, m_, i_, d_, p_, s_, o_ = range(9)


def g(x):
    return bytes([LGET, x])


def st(x):
    return bytes([LSET, x])


def c(v):
    return bytes([I32C]) + sleb(v)


def addr_of(index_code):                 # byte address of element: index * 8
    return index_code + c(3) + bytes([I32SHL])


def load(index_code):
    return addr_of(index_code) + bytes([F64LOAD]) + MEMARG


body = b"".join([
    g(n_), c(3), bytes([I32SHL]), st(o_),                                   # out = n * 8
    bytes([BLOCK, VOID, LOOP, VOID]),
    g(i_), g(n_), bytes([I32GES, BRIF, 1]),                                 # if i >= n: leave
    load(g(i_)), st(d_),                                                    # d = v[i]
    g(i_), g(k_), bytes([I32GES, IF, VOID]),                                # if i >= k: d -= v[i-k]
    g(d_), load(g(i_) + g(k_) + bytes([I32SUB])), bytes([F64SUB]), st(d_), bytes([END]),
    g(i_), g(l_), bytes([I32GES, IF, VOID]),                                # if i >= l: d -= v[i-l]
    g(d_), load(g(i_) + g(l_) + bytes([I32SUB])), bytes([F64SUB]), st(d_), bytes([END]),
    g(i_), g(k_), g(l_), bytes([I32ADD, I32GES, IF, VOID]),                 # if i >= k+l: d += v[i-k-l]
    g(d_), load(g(i_) + g(k_) + bytes([I32SUB]) + g(l_) + bytes([I32SUB])), bytes([F64ADD]), st(d_),
    bytes([END]),
    g(p_), g(d_), bytes([F64ADD]), st(p_),                                  # p += d
    g(s_), g(p_), g(m_), g(d_), bytes([F64MUL, F64ADD, F64ADD]), st(s_),    # s += p + m d
    g(o_), addr_of(g(i_)), bytes([I32ADD]), g(s_), bytes([F64STORE]) + MEMARG,   # out[i] = s
    g(i_), c(1), bytes([I32ADD]), st(i_),                                   # i += 1
    bytes([BR, 0, END, END, END]),                                          # loop, block, function
])
locals_decl = vec([uleb(1) + bytes([I32]), uleb(3) + bytes([F64]), uleb(1) + bytes([I32])])
func_body = locals_decl + body

module = b"\0asm" + (1).to_bytes(4, "little") + b"".join([
    section(1, vec([bytes([0x60]) + vec([bytes([I32]), bytes([I32]), bytes([I32]), bytes([F64])]) + vec([])])),
    section(3, vec([uleb(0)])),
    section(5, vec([bytes([0x00]) + uleb(64)])),                           # 64 pages of 64 KiB = 4 MiB
    section(7, vec([name("trap") + bytes([0x00]) + uleb(0), name("mem") + bytes([0x02]) + uleb(0)])),
    section(10, vec([uleb(len(func_body)) + func_body])),
])

RUNNER = r"""
const fs = require('fs');
const { performance } = require('perf_hooks');
const [N, K, L, M, REPS] = process.argv.slice(2).map(Number);
const bytes = fs.readFileSync(__dirname + '/trapezoid.wasm');
const instance = new WebAssembly.Instance(new WebAssembly.Module(bytes), {});
const mem = new Float64Array(instance.exports.mem.buffer);
for (let i = 0; i < N; i++) mem[i] = Math.sin(0.001 * i) + 0.5 * Math.sin(0.37 * i);
const vin = mem.slice(0, N);
function trapJS(v, out, n, k, l, m) {
  let p = 0, s = 0;
  for (let i = 0; i < n; i++) {
    let d = v[i];
    if (i >= k) d -= v[i - k];
    if (i >= l) d -= v[i - l];
    if (i >= k + l) d += v[i - k - l];
    p += d; s += p + m * d; out[i] = s;
  }
}
function time(fn) {
  const t = [];
  for (let r = 0; r < REPS; r++) { const t0 = performance.now(); fn(); t.push(performance.now() - t0); }
  t.sort((a, b) => a - b);
  return { min: t[0], median: t[Math.floor(t.length / 2)], first: null };
}
const t0 = performance.now(); instance.exports.trap(N, K, L, M); const firstWasm = performance.now() - t0;
const wasm = time(() => instance.exports.trap(N, K, L, M));
wasm.first = firstWasm;
const outW = mem.slice(N, 2 * N);
const outJ = new Float64Array(N);
const t1 = performance.now(); trapJS(vin, outJ, N, K, L, M); const firstJS = performance.now() - t1;
const js = time(() => trapJS(vin, outJ, N, K, L, M));
js.first = firstJS;
let maxdiff = 0, sum = 0;
for (let i = 0; i < N; i++) { maxdiff = Math.max(maxdiff, Math.abs(outW[i] - outJ[i])); sum += outW[i]; }
console.log(JSON.stringify({ node: process.version, v8: process.versions.v8, wasm, js, maxdiff, sum,
                             last: outW[N - 1] }));
"""


def trapezoid_vec(v, k, l, m):
    d = v.copy()
    d[k:] -= v[:-k]
    d[l:] -= v[:-l]
    d[k + l:] += v[:-(k + l)]
    p = np.cumsum(d)
    return np.cumsum(p + m * d)


def main():
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    WORK.mkdir(exist_ok=True)
    (WORK / "trapezoid.wasm").write_bytes(module)
    (WORK / "runner.js").write_text(RUNNER, encoding="utf-8")
    res = subprocess.run(["node", str(WORK / "runner.js"), str(N), str(K), str(L), str(M), str(REPS)],
                         capture_output=True, text=True, timeout=120)
    if res.returncode != 0:
        raise SystemExit(res.stderr)
    js = json.loads(res.stdout)

    i = np.arange(N)
    v = np.sin(0.001 * i) + 0.5 * np.sin(0.37 * i)
    ref = trapezoid_vec(v, K, L, M)
    t = []
    for _ in range(REPS):
        t0 = time.perf_counter()
        trapezoid_vec(v, K, L, M)
        t.append(time.perf_counter() - t0)
    numpy_ms = (min(t) * 1e3, float(np.median(t)) * 1e3)

    import numba

    @numba.njit
    def trap_loop(v, k, l, m):
        n = v.shape[0]
        out = np.empty(n)
        p = 0.0
        s = 0.0
        for i in range(n):
            d = v[i]
            if i >= k:
                d -= v[i - k]
            if i >= l:
                d -= v[i - l]
            if i >= k + l:
                d += v[i - k - l]
            p += d
            s += p + m * d
            out[i] = s
        return out

    t0 = time.perf_counter()
    out_nb = trap_loop(v, K, L, M)
    first_nb = (time.perf_counter() - t0) * 1e3
    t = []
    for _ in range(REPS):
        t0 = time.perf_counter()
        trap_loop(v, K, L, M)
        t.append(time.perf_counter() - t0)
    numba_ms = (min(t) * 1e3, float(np.median(t)) * 1e3)

    lines = [
        f"Python {platform.python_version()} | numpy {np.__version__} | numba {numba.__version__} | "
        f"Node {js['node']} (V8 {js['v8']}) | CPU: {platform.processor()}",
        f"Kernel: pole-zero trapezoid, per-sample loop, k = {K}, l = {L}, M = {M}, n = {N} (one second at 192 kHz), "
        f"64-bit floats; module size {len(module)} bytes",
        f"{'implementation':<42s} {'min (ms)':>9s} {'median (ms)':>12s} {'first call (ms)':>16s} {'load at 192 kHz':>16s}",
    ]
    rows = [("WebAssembly (hand-assembled), Node/V8", js["wasm"]["min"], js["wasm"]["median"], js["wasm"]["first"]),
            ("JavaScript loop, Node/V8", js["js"]["min"], js["js"]["median"], js["js"]["first"]),
            ("numba loop, Python", numba_ms[0], numba_ms[1], first_nb),
            ("NumPy vectorised, Python", numpy_ms[0], numpy_ms[1], float("nan"))]
    for name_, mn, md, first in rows:
        lines.append(f"{name_:<42s} {mn:9.3f} {md:12.3f} {first:16.1f} {100 * md / 1000:15.3f} %")
    lines.append("checks:")
    lines.append(f"   max |WebAssembly - JavaScript| = {js['maxdiff']:.3e}")
    lines.append(f"   max |numba - NumPy| = {np.max(np.abs(out_nb - ref)):.3e}")
    lines.append(f"   last output: WebAssembly {js['last']:.12g}, NumPy {ref[-1]:.12g}, "
                 f"relative difference {abs(js['last'] - ref[-1]) / abs(ref[-1]):.2e}")
    lines.append(f"   sum of outputs: WebAssembly {js['sum']:.12g}, NumPy {ref.sum():.12g}")
    text = "\n".join(lines)
    print(text)
    OUT.write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
