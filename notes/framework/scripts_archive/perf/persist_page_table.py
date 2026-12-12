"""frontend/web/app.js, first step: FLAG_ZERO_RUNS, the picture's bytes decoded when first read (zeroRunsDecode), coloured through a table of 256 colours on canvases kept per channel, and the views without scope, spectrum and persistence while the tab is hidden.

    python persist_page_table.py frontend/web/app.js"""
import sys
from pathlib import Path
p = Path(sys.argv[1])
s = p.read_text(encoding="utf-8")
def rep(old, new):
    global s
    assert s.count(old) == 1, old[:80]
    s = s.replace(old, new)

rep('''const KIND_SCOPE = 1, KIND_SPECTRUM = 2, KIND_SPECTROGRAM = 3, KIND_PERSIST = 7, FLAG_CROSS = 2;''',
    '''const KIND_SCOPE = 1, KIND_SPECTRUM = 2, KIND_SPECTROGRAM = 3, KIND_PERSIST = 7, FLAG_CROSS = 2;
const FLAG_ZERO_RUNS = 256;  // a persistence picture's bytes are zero-run coded (interfaces.md, Section 24.5)''')

rep('''        f.records = dv.getFloat64(48, true);
        f.seq = dv.getFloat64(56, true);
        f.bytes = new Uint8Array(buf, 64, f.channels * f.w * f.h);
    }
    return f;
}''', '''        f.records = dv.getFloat64(48, true);
        f.seq = dv.getFloat64(56, true);
        // The bytes are decoded when the picture is first drawn or read: of several pictures that arrive between two
        // frames of the display only the newest is decoded.
        const n = f.channels * f.w * f.h, body = new Uint8Array(buf, 64);
        let bytes = (f.flags & FLAG_ZERO_RUNS) ? null : body.subarray(0, n);
        Object.defineProperty(f, "bytes", {get: () => bytes || (bytes = zeroRunsDecode(body, n))});
    }
    return f;
}

// Zero-run coding (interfaces.md, Section 24.5; gateway/src/zero_runs.h): tokens of the number of zero bytes and the
// number of literal bytes, both unsigned LEB128, then the literal bytes, until the n bytes are filled.
function zeroRunsDecode(src, n) {
    const out = new Uint8Array(n), len = src.length;
    let i = 0, o = 0;
    while (i < len) {
        let z = 0, l = 0, shift = 0, v;
        do { v = src[i++]; z |= (v & 127) << shift; shift += 7; } while (v & 128 && shift < 35);
        shift = 0;
        do { v = src[i++]; l |= (v & 127) << shift; shift += 7; } while (v & 128 && shift < 35);
        if (i > len || z > n - o || l > n - o - z || l > len - i) throw new Error("persistence picture: damaged coding");
        o += z;  // the zeros are there already
        out.set(src.subarray(i, i + l), o);
        o += l;
        i += l;
    }
    if (o !== n) throw new Error("persistence picture: coding ends short");
    return out;
}''')

old_canvases = s[s.index("// One canvas per channel. Channel colour:"):s.index("// The picture spans the traces' time from f.x0")]
new_canvases = '''// One canvas per channel, kept from picture to picture while the size stays. Channel colour: the channel's colour with
// opacity v / 255 = sqrt(share). Colour map: the share s = (v / 255)^2 picks the colour of the spectrogram's map, with
// opacity min(1, s / 0.2), so that pixels below a fifth of the brightest fade into the background. Each byte is
// coloured through a table of its 256 colours (persistTable), one 32-bit write per pixel.
const persistTables = new Map();
function persistTable(colour, mapName, ch) {
    const rgb = colour === "map" ? null : cssRgb(cssVar(TRACES[ch % TRACES.length]));
    const key = colour === "map" ? `map:${mapName}` : `rgb:${rgb.join(",")}`;
    let t = persistTables.get(key);
    if (t) return t;
    const map = COLORMAPS[mapName] || COLORMAPS.viridis, px = new Uint8ClampedArray(4 * 256);
    for (let v = 1; v < 256; v++) {  // byte 0 stays transparent
        const o = 4 * v;
        if (colour === "map") {
            const s = (v / 255) * (v / 255), e = map[Math.min(255, Math.round(s * 255))];
            px[o] = 255 * e[0]; px[o + 1] = 255 * e[1]; px[o + 2] = 255 * e[2];
            px[o + 3] = 255 * Math.min(1, s / 0.2);
        } else {
            px[o] = rgb[0]; px[o + 1] = rgb[1]; px[o + 2] = rgb[2]; px[o + 3] = v;
        }
    }
    t = new Uint32Array(px.buffer);  // the pixels' bytes r, g, b, a in memory order, as ImageData holds them
    persistTables.set(key, t);
    return t;
}

let persistImages = [];  // per channel {cv, cx, img, px}: the canvases and images kept between pictures
function persistCanvases(f) {
    const colour = $("persist-colour").value, mapName = $("sg-cmap").value;
    const c = persistCache;
    if (c && c.frame === f && c.colour === colour && c.map === mapName) return c.canvases;
    const n = f.w * f.h, bytes = f.bytes;
    if (persistImages.length !== f.channels || persistImages.some(m => m.cv.width !== f.w || m.cv.height !== f.h)) {
        persistImages = Array.from({length: f.channels}, () => {
            const cv = document.createElement("canvas");
            cv.width = f.w;
            cv.height = f.h;
            const cx = cv.getContext("2d"), img = cx.createImageData(f.w, f.h);
            return {cv, cx, img, px: new Uint32Array(img.data.buffer)};
        });
    }
    for (let ch = 0; ch < f.channels; ch++) {
        const m = persistImages[ch], t = persistTable(colour, mapName, ch), px = m.px;
        const src = bytes.subarray(ch * n, (ch + 1) * n);
        for (let i = 0; i < n; i++) px[i] = t[src[i]];
        m.cx.putImageData(m.img, 0, 0);
    }
    const canvases = persistImages.map(m => m.cv);
    persistCache = {frame: f, colour, map: mapName, canvases};
    return canvases;
}

'''
s = s.replace(old_canvases, new_canvases)

rep('''function sendViews() {
    send({type: "views", scope: $("show-scope").checked, spectrum: $("show-spectrum").checked,
          spectrogram: $("show-spectrogram").checked, persist: $("show-scope").checked, readout: true});
}''', '''// While the tab is hidden nothing is drawn, so the views of which a page shows only the newest frame are not asked
// for: the scope, its persistence and the spectrum. The spectrogram keeps coming, since its rows build its picture, and
// so does the readout. When the tab shows again the gateway sends each view's newest frame at once (Section 8); the
// engine counts every trace into the persistence meanwhile.
function sendViews() {
    const shown = !document.hidden;
    send({type: "views", scope: shown && $("show-scope").checked, spectrum: shown && $("show-spectrum").checked,
          spectrogram: $("show-spectrogram").checked, persist: shown && $("show-scope").checked, readout: true});
}
document.addEventListener("visibilitychange", () => { if (synced) sendViews(); });''')
p.write_text(s, encoding="utf-8")
print("ok")
