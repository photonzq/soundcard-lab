// Short benchmark (a few seconds): the page-side decoding and rendering-help jobs, in plain JavaScript under Node.js.
//
// These are the small jobs for which WebAssembly is kept in the page (Section 13.11). Timing them in plain
// JavaScript shows which ones need help at all. Node.js uses V8, the engine of Chromium-based browsers; no browser is
// used. Each job runs 50 times; the median and the worst time are printed.
//
//  1. a Float32Array view on a received binary frame (two 4096-point spectra behind a 16-byte header): no copy
//  2. the same values read through a DataView with explicit little-endian order, into a new Float32Array
//  3. one second of two-channel 24-bit little-endian packed samples (1.152 MB) unpacked to 32-bit floats
//  4. DecompressionStream("deflate") of a zlib-compressed 1024 x 512 8-bit density snapshot
//  5. JSON.parse of the same two spectra as JSON text, for comparison with item 1
//  6. min-max reduction of one second of a 192 kHz trace (192 000 floats) to 1600 screen columns
//  7. colour mapping of a 1024 x 512 8-bit image through a 256-entry RGBA table (the CPU fallback without WebGL)
// It also checks that a Float64Array view at a byte offset that is not a multiple of 8 is refused.
//
// Run:  node page_decoding_benchmark.js   (writes ../research_records/page_decoding_benchmark_output.txt)

const fs = require('fs');
const path = require('path');
const zlib = require('zlib');
const { performance } = require('perf_hooks');

const REPS = 50;
function stats(t) {
  const s = [...t].sort((a, b) => a - b);
  return { median: s[Math.floor(s.length / 2)], max: s[s.length - 1] };
}
function timeSync(fn) {
  const t = [];
  let out;
  for (let r = 0; r < REPS; r++) { const t0 = performance.now(); out = fn(); t.push(performance.now() - t0); }
  return { ...stats(t), out };
}
async function timeAsync(fn) {
  const t = [];
  let out;
  for (let r = 0; r < REPS; r++) { const t0 = performance.now(); out = await fn(); t.push(performance.now() - t0); }
  return { ...stats(t), out };
}

(async () => {
  const lines = [`Node ${process.version} (V8 ${process.versions.v8})`];
  const row = (name, r, extra = '') =>
    lines.push(`${name.padEnd(64)} median ${r.median.toFixed(4).padStart(9)}  max ${r.max.toFixed(4).padStart(9)} ms${extra}`);

  // a binary frame: 16-byte header + 2 x 4096 float32
  const nval = 2 * 4096;
  const frame = new ArrayBuffer(16 + 4 * nval);
  const fv = new Float32Array(frame, 16);
  for (let i = 0; i < nval; i++) fv[i] = Math.sin(0.01 * i) * 1e-3;

  row('1. Float32Array view on the frame (no copy)', timeSync(() => new Float32Array(frame, 16, nval)));
  const dv = new DataView(frame);
  row('2. DataView, explicit little-endian, into a new Float32Array', timeSync(() => {
    const out = new Float32Array(nval);
    for (let i = 0; i < nval; i++) out[i] = dv.getFloat32(16 + 4 * i, true);
    return out;
  }));

  // 24-bit packed samples: one second, two channels
  const nsamp = 2 * 192000;
  const packed = new Uint8Array(3 * nsamp);
  for (let i = 0; i < nsamp; i++) {
    const v = Math.round(Math.sin(0.001 * i) * 8e6) & 0xFFFFFF;
    packed[3 * i] = v & 0xFF; packed[3 * i + 1] = (v >> 8) & 0xFF; packed[3 * i + 2] = (v >> 16) & 0xFF;
  }
  const r3 = timeSync(() => {
    const out = new Float32Array(nsamp);
    for (let i = 0, j = 0; i < nsamp; i++, j += 3) {
      const v = (packed[j] | (packed[j + 1] << 8) | (packed[j + 2] << 16)) << 8 >> 8;   // sign-extend 24 bits
      out[i] = v * (1 / 8388608);
    }
    return out;
  });
  row('3. unpack 1 s of 2-channel 24-bit samples (1.152 MB) to float32', r3,
      `; check sample 1000: ${r3.out[1000].toFixed(6)} vs ${(Math.round(Math.sin(1.0) * 8e6) / 8388608).toFixed(6)}`);

  // density snapshot, deflate-compressed
  const W = 1024, H = 512;
  const snap = new Uint8Array(W * H);
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    const c = 256 + 100 * Math.sin(2 * Math.PI * x / W);
    const band = Math.exp(-(((y - c) / 20) ** 2));
    snap[y * W + x] = Math.min(255, Math.round(Math.log1p(band * 1e4) / Math.log1p(1e4) * 255));
  }
  const comp = zlib.deflateSync(snap, { level: 1 });
  const r4 = await timeAsync(async () => {
    const ds = new Blob([comp]).stream().pipeThrough(new DecompressionStream('deflate'));
    return new Uint8Array(await new Response(ds).arrayBuffer());
  });
  let same = r4.out.length === snap.length;
  for (let i = 0; same && i < snap.length; i++) same = r4.out[i] === snap[i];
  row(`4. DecompressionStream("deflate"), ${(comp.length / 1024).toFixed(1)} kB -> 512 kB snapshot`, r4,
      `; output identical: ${same}`);

  const json = JSON.stringify({ seq: 0, data: Array.from(fv) });
  row(`5. JSON.parse of the two spectra as JSON (${(json.length / 1024).toFixed(0)} kB)`,
      timeSync(() => Float32Array.from(JSON.parse(json).data)));

  const trace = new Float32Array(192000);
  for (let i = 0; i < trace.length; i++) trace[i] = Math.sin(0.003 * i) + 0.1 * Math.sin(1.7 * i);
  row('6. min-max reduction of 192 000 samples to 1600 columns', timeSync(() => {
    const cols = 1600, per = trace.length / cols, out = new Float32Array(2 * cols);
    for (let c = 0; c < cols; c++) {
      let lo = Infinity, hi = -Infinity;
      for (let i = c * per; i < (c + 1) * per; i++) { const v = trace[i]; if (v < lo) lo = v; if (v > hi) hi = v; }
      out[c] = lo; out[cols + c] = hi;
    }
    return out;
  }));

  const lut = new Uint32Array(256);
  for (let i = 0; i < 256; i++) lut[i] = (255 << 24) | (i << 16) | ((255 - i) << 8) | (i >> 1);
  row('7. colour mapping of 1024 x 512 8-bit pixels through a 256-entry table', timeSync(() => {
    const out = new Uint32Array(W * H);
    for (let i = 0; i < out.length; i++) out[i] = lut[snap[i]];
    return out;
  }));

  let refused = false;
  try { new Float64Array(new ArrayBuffer(64), 4); } catch (e) { refused = e instanceof RangeError; }
  lines.push(`check: a Float64Array view at byte offset 4 is refused with a RangeError: ${refused}`);

  const text = lines.join('\n');
  console.log(text);
  fs.writeFileSync(path.join(__dirname, '..', 'research_records', 'page_decoding_benchmark_output.txt'), text + '\n');
})();
