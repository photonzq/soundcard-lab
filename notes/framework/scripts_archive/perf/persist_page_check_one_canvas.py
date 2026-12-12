"""frontend/checks/page_logic_check.js: the colour checks for one canvas, the expected pixels composited in the check, and a scope frame drawing nothing while a picture is shown.

    python persist_page_check_one_canvas.py frontend/checks/page_logic_check.js"""
import sys
from pathlib import Path
p = Path(sys.argv[1])
s = p.read_text(encoding="utf-8")
start = s.index('''    const imgs = run("persistImages");''')
end = s.index('''    elements.persist.value = "off";
    fire("persist");

    // The tab hidden''')
new = '''    // The expected pixels, composited here on their own: each channel's colour (r, g, b, a bytes), a later channel's
    // over an earlier one's, source-over without premultiplying, every component rounded.
    const over = (t, b) => {
        const at = t[3] / 255, ab = b[3] / 255, wb = ab * (1 - at), a = at + wb;
        if (a <= 0) return [0, 0, 0, 0];
        return [0, 1, 2].map(k => Math.round((t[k] * at + b[k] * wb) / a)).concat([Math.round(255 * a)]);
    };
    const expected = (b, colourOf) => {
        const out = new Uint8Array(4 * W * H);
        for (let i = 0; i < W * H; i++) {
            let px = [0, 0, 0, 0];
            for (let c = 0; c < 2; c++) {
                const v = b[c * W * H + i];
                if (v === 0) continue;
                const col = colourOf(c, v);
                px = px[3] === 0 ? col : over(col, px);
            }
            out.set(px, 4 * i);
        }
        return out;
    };
    const differing = (got, want) => want.reduce((a, v, k) => a + (got[k] !== v), 0);
    const img = run("persistImage");
    check("one canvas for the channels, of the picture's size (1 = yes)",
          img.cv.width === W && img.cv.height === H ? 1 : 0, 1, 0);
    const rgb = [[200, 40, 10], [10, 120, 250]];
    const byChannel = (c, v) => [...rgb[c], v];
    check("channel colour: pixel components differing from (the channel's colour, opacity v), channel 2 over channel 1",
          differing(img.cv.pixels[0], expected(bytes, byChannel)), 0, 0);
    const cv0 = img.cv;
    elements["persist-colour"].value = "map";
    run("requestDraw('scope')");
    const map = run(`COLORMAPS[$("sg-cmap").value]`), q = new Uint8ClampedArray(4);  // the map the page has selected
    const byMap = (c, v) => {
        const s = (v / 255) * (v / 255), e = map[Math.min(255, Math.round(s * 255))];
        q[0] = 255 * e[0]; q[1] = 255 * e[1]; q[2] = 255 * e[2]; q[3] = 255 * Math.min(1, s / 0.2);
        return Array.from(q);
    };
    check(`colour map (${elements["sg-cmap"].value}): pixel components differing from the map's colour at round(255 s), opacity 255 min(1, s / 0.2), channel 2 over channel 1`,
          differing(run("persistImage").cv.pixels[0], expected(bytes, byMap)), 0, 0);
    elements["persist-colour"].value = "channel";
    const bytes2 = bytes.map(v => (v ? 255 - v + 1 : 0));
    for (let x = 0; x < W; x += 3) bytes2[W * H + 3 * W + x] = 0;  // channel 2 dark in some pixels channel 1 lights
    deliver(picture(W, H, 2, bytes2, false, seq));
    const f2 = run("persistFrame");
    check("an uncoded picture (no flag 256): its bytes as they came (bytes differing)",
          Array.from(f2.bytes).reduce((a, v, i) => a + (v !== bytes2[i]), 0), 0, 0);
    check("a second picture of the same size draws on the same canvas (1 = kept)",
          run("persistImage").cv === cv0 ? 1 : 0, 1, 0);
    check("and its pixels follow the new bytes (components differing from the composite)",
          differing(run("persistImage").cv.pixels[0], expected(bytes2, byChannel)), 0, 0);
    deliver(picture(W, H, 2, bytes2, true, seq));
    check("the same picture coded: the same pixels (components differing from the composite)",
          differing(run("persistImage").cv.pixels[0], expected(bytes2, byChannel)), 0, 0);
    deliver(picture(W + 4, H, 2, new Uint8Array(2 * (W + 4) * H), true, seq));
    check("a picture of another size gets a canvas of its size (1 = yes)",
          run("persistImage").cv.width === W + 4 && run("persistImage").cv !== cv0 ? 1 : 0, 1, 0);
    // A scope frame alone does not redraw the scope while a picture is shown; a picture does.
    elements.scope.ctx.calls.drawImage = 0;
    deliver(frame(1, 2, 480, 0, -0.001, 1 / 48000, scopeVals));
    const afterScope = elements.scope.ctx.calls.drawImage || 0;
    deliver(picture(W + 4, H, 2, new Uint8Array(2 * (W + 4) * H), true, seq));
    check(`while a picture is shown: a scope frame draws nothing, a picture draws itself (${afterScope} then ${elements.scope.ctx.calls.drawImage || 0} drawImage calls; 1 = yes)`,
          afterScope === 0 && (elements.scope.ctx.calls.drawImage || 0) === 1 ? 1 : 0, 1, 0);
'''
s = s[:start] + new + s[end:]
p.write_text(s, encoding="utf-8")
print("ok")
