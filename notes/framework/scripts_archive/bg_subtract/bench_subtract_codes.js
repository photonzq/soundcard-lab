// Plan Section 172.6: the spectrogram's background subtraction timed in Node, for rows of 1025, 4097 and 16 385 bins
// (FFT lengths 2048, 8192 and 32 768), 2000 rows each after 50 rows to warm up. "table": frontend/web/bgsub.js as
// built, BgSub.subtractCodes, a look-up of the codes' difference per bin; "exact": a power and a logarithm per bin,
// BgSub.subtractCodeExact, as the subtraction was first written. The levels are made-up codes between -120 and -90 dB
// against a background of -120 dB.
//
//     node bench_subtract_codes.js table|exact
"use strict";
const path = require("path");
const BgSub = require(path.join(__dirname, "..", "..", "..", "..", "frontend", "web", "bgsub.js"));

const mode = process.argv[2] === "exact" ? "exact" : "table";
for (const bins of [1025, 4097, 16385]) {
    const bg = {rows: 1, bins, power: new Float64Array(bins).fill(1e-12)};
    const rows = 2000, src = new Int16Array(rows * bins), out = new Int16Array(bins);
    for (let i = 0; i < src.length; i++) src[i] = -12000 + (i * 7919 % 3000);
    const run = r => {
        if (mode === "table") BgSub.subtractCodes(bg, 0, src, r * bins, out, 0, bins);
        else for (let i = 0; i < bins; i++) out[i] = BgSub.subtractCodeExact(bg, 0, i, src[r * bins + i]);
    };
    for (let r = 0; r < 50; r++) run(r);
    const t0 = process.hrtime.bigint();
    for (let r = 0; r < rows; r++) run(r);
    const ms = Number(process.hrtime.bigint() - t0) / 1e6;
    console.log(`${mode}, ${bins} bins: ${(1000 * ms / rows).toFixed(1)} us per row, ${ms.toFixed(0)} ms for ${rows} rows`);
}
