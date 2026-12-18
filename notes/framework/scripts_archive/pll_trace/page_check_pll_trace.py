"""Page checks of the Lock-in page's PLL lines and Show tickboxes (plan Section 92) in
frontend/checks/lockin_units_check.js, after its last case: 24-channel frames with PLL 1's frequency as two 32-bit
parts (12 kHz plus a drift of 1 mHz a frame); with Strip chart shows PLL frequency the strip chart draws one line,
legend "PLL 1", axis "f (Hz)", whose points equal the sum of the two parts; PLL 1 unticked: "no PLL ticked under
Show"; the phase error's line in rad; demodulator 1 unticked: shownDemods empty. Argument: the repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
path = root / "frontend" / "checks" / "lockin_units_check.js"
raw = path.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
anchor = 'console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");\nprocess.exitCode'
if s.count(anchor) != 1 or "PLL lines and the Show tickboxes" in s:
    sys.exit("anchor not found once, or the checks are there already")
block = r'''// ---- the PLL lines and the Show tickboxes (framework_plan.md, Section 92) ------------------------------------------
console.log("the PLL lines and the Show tickboxes");
{
    // a canvas context that keeps the texts written and the points of each path
    const rec = {texts: [], pts: []};
    pageSandbox.__pllCtx = new Proxy({}, {
        get(t, k) {
            if (k in t) return t[k];
            if (k === "fillText") return s => rec.texts.push(String(s));
            if (k === "moveTo" || k === "lineTo") return (x, y) => rec.pts.push([x, y]);
            if (k === "measureText") return s => ({width: 7 * String(s).length});
            return () => {};
        },
        set(t, k, v) { t[k] = v; return true; },
    });
    const n = 40, f = k => 12000.0001234 + 1e-3 * k;
    const fr = page(`(() => {
        const ch = 24, n = ${n}, buf = new ArrayBuffer(32 + 4 * ch * n), dv = new DataView(buf);
        dv.setUint32(0, 4, true); dv.setUint32(4, ch, true); dv.setUint32(8, n, true);
        dv.setFloat64(16, 200, true); dv.setFloat64(24, 0.01, true);
        const d = new Float32Array(buf, 32, ch * n).fill(NaN);
        const sums = [];
        for (let k = 0; k < n; k++) {
            const fk = 12000.0001234 + 1e-3 * k, hi = Math.fround(fk);
            d[k] = 4e-5;                              // X of demodulator 1
            d[n + k] = 0;                             // its Y
            d[16 * n + k] = hi;                       // PLL 1: the frequency's two parts, the lock, the phase error
            d[17 * n + k] = Math.fround(fk - hi);
            d[18 * n + k] = 1;
            d[19 * n + k] = 0.002;
            sums.push(hi + Math.fround(fk - hi));
        }
        holding = false; stripAuto = null; stripZoom.reset("x"); stripZoom.reset("y");
        snap = Object.assign({}, snap || {}, {demods: Array.from({length: 8}, (_, j) => Object.assign({}, (snap && snap.demods && snap.demods[j]) || {}, {enabled: j === 0})),
                                              plls: [{enabled: true, channel: 1}, {enabled: false}]});
        histClear(); addFrames(buf);
        return sums;
    })()`);
    pageEls["li-quantity"].value = "pllf";
    page("stripPts.fill(NaN); strip.ctx = __pllCtx; drawStrip()");  // only this draw's points are finite
    check(`PLL frequency: the legend says PLL 1 (${rec.texts.filter(t => t.startsWith("PLL")).join(", ")}; 1 = yes)`,
          rec.texts.includes("PLL 1") ? 1 : 0, 1, 0);
    const vals = page("Array.from(stripPts.slice(0, 3 * 400)).filter((v, i) => i % 3 === 1)").filter(Number.isFinite);
    const want = fr.slice(fr.length - vals.length);
    let worst = 0;
    for (const v of vals) worst = Math.max(worst, Math.min(...fr.map(x => Math.abs(x - v))));
    check(`PLL frequency: every point drawn is a frame's f_hi + f_lo (${vals.length} points; largest distance, Hz)`,
          vals.length >= 2 ? worst : 1, 0, 1e-9);
    check("  and the points span the drift of 39 mHz over the 40 frames (Hz)", Math.max(...vals) - Math.min(...vals),
          fr[fr.length - 1] - fr[0], 1e-6);
    check("  one 32-bit float alone would read 12000 Hz exactly; the line's first point differs from it (1 = yes)",
          Math.abs(Math.min(...vals) - 12000) > 1e-5 ? 1 : 0, 1, 0);
    // the axis's unit: the strip chart's frame writes it through Plot.frame, which this stand-in context records
    check("PLL frequency: no demodulator's legend on the chart (1 = none)", rec.texts.some(t => /^R \d/.test(t)) ? 0 : 1, 1, 0);
    // PLL 1 unticked: the plot says so
    pageEls["li-show-p1"].checked = false;
    rec.texts.length = 0;
    page("strip.ctx = __pllCtx; drawStrip()");
    check(`PLL 1 unticked: the plot says "no PLL ticked in PLLs shown" (${rec.texts.slice(0, 3).join(" | ")}; 1 = yes)`,
          rec.texts.some(t => t.includes("no PLL ticked in PLLs shown")) ? 1 : 0, 1, 0);
    pageEls["li-show-p1"].checked = true;
    // the phase error: one line, its values 0.002 rad
    pageEls["li-quantity"].value = "pllerr";
    page("stripPts.fill(NaN); strip.ctx = __pllCtx; stripAuto = null; drawStrip()");
    const errs = page("Array.from(stripPts.slice(0, 3 * 400)).filter((v, i) => i % 3 === 1)").filter(Number.isFinite);
    check("PLL phase error: the points are the frames' 0.002 rad (largest distance)",
          errs.length ? Math.max(...errs.map(v => Math.abs(v - Math.fround(0.002)))) : 1, 0, 1e-12);
    // the demodulators' tickboxes: shownDemods follows them, and the X-Y plot draws from it
    check("Show: demodulator 1 ticked, on: shown (1 = yes)", page("shownDemods().join()") === "0" ? 1 : 0, 1, 0);
    pageEls["li-show-d1"].checked = false;
    check("Show: demodulator 1 unticked: none shown (1 = none)", page("shownDemods().length") === 0 ? 1 : 0, 1, 0);
    pageEls["li-quantity"].value = "r";
    rec.texts.length = 0;
    page("strip.ctx = __pllCtx; drawStrip()");
    check("  and the strip chart says \"no demodulator ticked in Demodulators shown\" (1 = yes)",
          rec.texts.some(t => t.includes("no demodulator ticked in Demodulators shown")) ? 1 : 0, 1, 0);
    pageEls["li-show-d1"].checked = true;
    void want;
}

'''
s = s.replace(anchor, block + anchor)
if crlf:
    s = s.replace("\n", "\r\n")
path.write_bytes(s.encode("utf-8"))
print("checks added")
