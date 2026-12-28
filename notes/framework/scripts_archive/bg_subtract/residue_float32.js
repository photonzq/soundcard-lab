// The residue a bin equal to the background leaves when the subtraction runs on dB levels of 32-bit floats against
// the background's float64 powers (bgsub.js subtractLevels), for the two ways a row reaches the 3D window:
// (a) a coded row: level f32(q * 0.01) against the background 10^(q/1000) of the same code q;
// (b) a row sent as floats: level f32(L) against the background of its code q = round(100 L) (sgAddRows, sgCode).
const f32 = new Float32Array(1);
const r = x => (f32[0] = x, f32[0]);
let worstA = -Infinity, nA = 0, posA = 0;
for (let q = -16000; q <= 0; q++) {          // -160 to 0 dB
    const L = r(q * 0.01), p = Math.pow(10, L / 10) - Math.pow(10, q / 1000);
    nA++;
    if (p > 0) { posA++; worstA = Math.max(worstA, 10 * Math.log10(p) - q / 100); }
}
let worstB = -Infinity, sumB = 0, nB = 0;
for (let k = 0; k < 200000; k++) {
    const L = r(-160 + 160 * Math.random()), q = Math.round(L * 100);
    const p = Math.pow(10, L / 10) - Math.pow(10, q / 1000);
    if (p > 0) { const d = 10 * Math.log10(p) - q / 100; worstB = Math.max(worstB, d); sumB += d; nB++; }
}
console.log(`(a) coded rows: ${posA} of ${nA} codes leave a positive residue; the largest ${worstA.toFixed(1)} dB relative to the background`);
console.log(`(b) float rows: ${nB} of 200000 leave one; the largest ${worstB.toFixed(1)} dB, the mean ${(sumB / nB).toFixed(1)} dB`);
