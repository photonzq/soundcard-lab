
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
