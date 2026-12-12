"""frontend/checks/page_logic_check.js: Uint32Array in the stand-in, and the section "persistence pictures" (decoding, colours against the formulas, kept canvases, hidden tab), first for one canvas per channel.

    python persist_page_check.py frontend/checks/page_logic_check.js"""
import sys
from pathlib import Path
p = Path(sys.argv[1])
s = p.read_text(encoding="utf-8")
def rep(old, new):
    global s
    assert s.count(old) == 1, old[:80]
    s = s.replace(old, new)
rep("""    console, Math, JSON, Object, Array, Float32Array, Float64Array, Uint8Array, Uint8ClampedArray, Int32Array,""",
    """    console, Math, JSON, Object, Array, Float32Array, Float64Array, Uint8Array, Uint8ClampedArray, Int32Array, Uint32Array,""")
section = r'''
// ---- the persistence pictures (interfaces.md, Section 24.5) ----------------------------------------------------------
// The zero-run decoding against codings worked out by hand, a coded and an uncoded picture fed through the connection,
// each pixel's colour against the formula of Section 24.5 (channel colour: the channel's colour with opacity v; colour
// map: the map's colour at round(255 s), s = (v / 255)^2, opacity 255 min(1, s / 0.2)), the canvases kept from one
// picture to the next of the same size, and the views asked for while the tab is hidden.
console.log("persistence pictures");
{
    const hexBytes = h => Uint8Array.from(h.match(/../g).map(x => parseInt(x, 16)));
    const d = run("zeroRunsDecode")(hexBytes("030405060007030109"), 11);
    check(`decoding 03 04 05 06 00 07 03 01 09 gives 3 zeros, 5 6 0 7, 3 zeros, 9 ("${Array.from(d).join(" ")}"; 1 = yes)`,
          Array.from(d).join(" ") === "0 0 0 5 6 0 7 0 0 0 9" ? 1 : 0, 1, 0);
    const d2 = run("zeroRunsDecode")(hexBytes("a09c010101"), 20001);
    check("decoding a09c01 01 01: a run of 20000 zeros (a three-byte count), then 1 (1 = yes)",
          d2[20000] === 1 && d2.subarray(0, 20000).every(v => v === 0) ? 1 : 0, 1, 0);
    let threw = 0;
    try { run("zeroRunsDecode")(hexBytes("0304050600070301"), 11); } catch (e) { threw = 1; }
    check("a coding cut short is refused (1 = refused)", threw, 1, 0);
    threw = 0;
    try { run("zeroRunsDecode")(hexBytes("030405060007030109"), 12); } catch (e) { threw = 1; }
    check("a coding that fills fewer bytes than the picture has is refused (1 = refused)", threw, 1, 0);

    // A coding as the gateway's (a token per stretch of zeros and of lit bytes; the gateway also keeps short gaps in
    // the literal, which the decoder reads the same way).
    const code = b => {
        const out = [];
        const varint = n => { while (n >= 128) { out.push((n & 127) | 128); n >>>= 7; } out.push(n); };
        let i = 0;
        while (i < b.length) {
            let z = i;
            while (z < b.length && b[z] === 0) z++;
            let e = z;
            while (e < b.length && b[e] !== 0) e++;
            varint(z - i); varint(e - z);
            for (let k = z; k < e; k++) out.push(b[k]);
            i = e;
        }
        return Uint8Array.from(out);
    };
    const picture = (w, h, ch, bytes, coded, seq) => {
        const body = coded ? code(bytes) : bytes, buf = new ArrayBuffer(64 + body.length), dv = new DataView(buf);
        dv.setUint32(0, 7, true); dv.setUint32(4, ch, true); dv.setUint32(8, w * h, true);
        dv.setUint32(12, coded ? 256 : 0, true); dv.setFloat64(16, -0.001, true); dv.setFloat64(24, 0.01 / w, true);
        dv.setUint32(32, w, true); dv.setUint32(36, h, true); dv.setUint32(40, 1, true); dv.setUint32(44, 1, true);
        dv.setFloat64(48, 321, true); dv.setFloat64(56, seq, true);
        new Uint8Array(buf, 64).set(body);
        return buf;
    };
    // 2 channels of 16 x 8 pixels: a band of bytes 1 to 255 in rows 2 to 5, zeros elsewhere
    const W = 16, H = 8, bytes = new Uint8Array(2 * W * H);
    for (let c = 0; c < 2; c++)
        for (let y = 2; y < 6; y++)
            for (let x = 0; x < W; x++) bytes[c * W * H + y * W + x] = 1 + ((c * 97 + y * 31 + x * 17) % 255);
    run("rgbCache.set('--ch1', [200, 40, 10]); rgbCache.set('--ch2', [10, 120, 250])");  // the channels' colours
    elements.persist.value = "records:32";
    fire("persist");
    const seq = run("persistSeq");
    deliver(picture(W, H, 2, bytes, true, seq));
    const f = run("persistFrame");
    check("a coded picture: flagged (flags & 256) and smaller than its bytes (1 = yes)",
          (f.flags & 256) && f.points === W * H ? 1 : 0, 1, 0);
    const diff = Array.from(f.bytes).reduce((a, v, i) => a + (v !== bytes[i]), 0);
    check("a coded picture: bytes differing from the picture's after decoding", diff, 0, 0);
    check("a coded picture of the settings in force is drawn (1 = shown)", run("persistShown() !== null") ? 1 : 0, 1, 0);
    const imgs = run("persistImages");
    check("one canvas per channel, of the picture's size (1 = yes)",
          imgs.length === 2 && imgs.every(m => m.cv.width === W && m.cv.height === H) ? 1 : 0, 1, 0);
    const rgb = [[200, 40, 10], [10, 120, 250]];
    let wrong = 0;
    for (let c = 0; c < 2; c++) {
        const px = imgs[c].cv.pixels[0];
        for (let i = 0; i < W * H; i++) {
            const v = bytes[c * W * H + i], want = v === 0 ? [0, 0, 0, 0] : [...rgb[c], v];
            for (let k = 0; k < 4; k++) wrong += px[4 * i + k] !== want[k];
        }
    }
    check("channel colour: pixel components differing from (the channel's colour, opacity v)", wrong, 0, 0);
    const cvs = imgs.map(m => m.cv);
    elements["persist-colour"].value = "map";
    run("requestDraw('scope')");
    const map = run("COLORMAPS.viridis"), q = new Uint8ClampedArray(4);
    wrong = 0;
    for (let c = 0; c < 2; c++) {
        const px = run("persistImages")[c].cv.pixels[0];
        for (let i = 0; i < W * H; i++) {
            const v = bytes[c * W * H + i];
            if (v === 0) { q.fill(0); } else {
                const s = (v / 255) * (v / 255), e = map[Math.min(255, Math.round(s * 255))];
                q[0] = 255 * e[0]; q[1] = 255 * e[1]; q[2] = 255 * e[2]; q[3] = 255 * Math.min(1, s / 0.2);
            }
            for (let k = 0; k < 4; k++) wrong += px[4 * i + k] !== q[k];
        }
    }
    check("colour map: pixel components differing from the map's colour at round(255 s), opacity 255 min(1, s / 0.2)",
          wrong, 0, 0);
    elements["persist-colour"].value = "channel";
    const bytes2 = bytes.map(v => (v ? 255 - v + 1 : 0));
    deliver(picture(W, H, 2, bytes2, false, seq));
    const f2 = run("persistFrame");
    check("an uncoded picture (no flag 256): its bytes as they came (bytes differing)",
          Array.from(f2.bytes).reduce((a, v, i) => a + (v !== bytes2[i]), 0), 0, 0);
    check("a second picture of the same size draws on the same canvases (1 = kept)",
          run("persistImages").every((m, c) => m.cv === cvs[c]) ? 1 : 0, 1, 0);
    check("and its pixels follow the new bytes (opacity of the first lit pixel)",
          run("persistImages")[0].cv.pixels[0][4 * (2 * W) + 3], bytes2[2 * W], 0);
    deliver(picture(W + 4, H, 2, new Uint8Array(2 * (W + 4) * H), true, seq));
    check("a picture of another size gets canvases of its size (1 = yes)",
          run("persistImages").every(m => m.cv.width === W + 4) && run("persistImages")[0].cv !== cvs[0] ? 1 : 0, 1, 0);
    elements.persist.value = "off";
    fire("persist");

    // The tab hidden: no scope, persistence or spectrum frames asked for; the spectrogram and the readout still.
    sandbox.document.hidden = true;
    docEvent("visibilitychange");
    let vm1 = sent.filter(m => m.type === "views").pop();
    check(`hidden tab: the scope, persistence and spectrum not asked for, the spectrogram and readout as before (${JSON.stringify(vm1)}; 1 = yes)`,
          !vm1.scope && !vm1.persist && !vm1.spectrum && vm1.spectrogram === elements["show-spectrogram"].checked &&
          vm1.readout ? 1 : 0, 1, 0);
    sandbox.document.hidden = false;
    docEvent("visibilitychange");
    vm1 = sent.filter(m => m.type === "views").pop();
    check(`shown again: the views as the panels say (${JSON.stringify(vm1)}; 1 = yes)`,
          vm1.scope === elements["show-scope"].checked && vm1.persist === elements["show-scope"].checked &&
          vm1.spectrum === elements["show-spectrum"].checked ? 1 : 0, 1, 0);
}

console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");'''
old = '''
console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");'''
assert s.count(old) == 1
s = s.replace(old, section)
p.write_text(s, encoding="utf-8")
print("ok")
