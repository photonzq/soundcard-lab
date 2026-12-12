"""frontend/web/app.js, second step: the picture coloured straight from its zero-run coding onto one canvas for all channels (persistCanvas), a later channel composited over an earlier one (persistOver).

    python persist_page_one_canvas.py frontend/web/app.js"""
import sys
from pathlib import Path
p = Path(sys.argv[1])
s = p.read_text(encoding="utf-8")
def rep(old, new):
    global s
    assert s.count(old) == 1, old[:80]
    s = s.replace(old, new)

rep('''let persistCache = null;  // {frame, colour, map, canvases}: the picture as drawn, until another arrives''',
    '''let persistCache = null;  // {frame, colour, map}: the picture as drawn on persistImage, until another arrives''')

rep('''        const n = f.channels * f.w * f.h, body = new Uint8Array(buf, 64);
        let bytes = (f.flags & FLAG_ZERO_RUNS) ? null : body.subarray(0, n);
        Object.defineProperty(f, "bytes", {get: () => bytes || (bytes = zeroRunsDecode(body, n))});''',
    '''        const n = f.channels * f.w * f.h, body = new Uint8Array(buf, 64);
        f.coded = (f.flags & FLAG_ZERO_RUNS) ? body : null;
        let bytes = f.coded ? null : body.subarray(0, n);
        Object.defineProperty(f, "bytes", {get: () => bytes || (bytes = zeroRunsDecode(body, n))});''')

start = s.index("// One canvas per channel, kept from picture to picture while the size stays.")
end = s.index("// The picture spans the traces' time from f.x0")
new_block = '''// One canvas for all channels, kept from picture to picture while the size stays. Channel colour: the channel's colour
// with opacity v / 255 = sqrt(share). Colour map: the share s = (v / 255)^2 picks the colour of the spectrogram's map,
// with opacity min(1, s / 0.2), so that pixels below a fifth of the brightest fade into the background. Each byte is
// coloured through a table of its 256 colours (persistTable); a pixel that an earlier channel lit too gets the later
// channel's colour over it (persistOver), as drawing one channel's layer over the other's would.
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

// Colour `top` over colour `below` (both r, g, b, a bytes in memory order, not premultiplied), source-over:
// alpha = a_t + a_b (1 - a_t), each colour component (c_t a_t + c_b a_b (1 - a_t)) / alpha, rounded.
function persistOver(top, below) {
    const at = (top >>> 24) / 255, ab = (below >>> 24) / 255, wb = ab * (1 - at), a = at + wb;
    if (a <= 0) return 0;
    const mix = sh => Math.round((((top >>> sh) & 255) * at + ((below >>> sh) & 255) * wb) / a);
    return (mix(0) | (mix(8) << 8) | (mix(16) << 16) | (Math.round(255 * a) << 24)) >>> 0;
}

let persistImage = null;  // {cv, cx, img, px}: the canvas and its image, kept between pictures of one size
function persistCanvas(f) {
    const colour = $("persist-colour").value, mapName = $("sg-cmap").value;
    const c = persistCache;
    if (c && c.frame === f && c.colour === colour && c.map === mapName) return persistImage.cv;
    const n = f.w * f.h;
    if (!persistImage || persistImage.cv.width !== f.w || persistImage.cv.height !== f.h) {
        const cv = document.createElement("canvas");
        cv.width = f.w;
        cv.height = f.h;
        const cx = cv.getContext("2d"), img = cx.createImageData(f.w, f.h);
        persistImage = {cv, cx, img, px: new Uint32Array(img.data.buffer)};
    }
    const px = persistImage.px, tables = Array.from({length: f.channels}, (_, ch) => persistTable(colour, mapName, ch));
    px.fill(0);
    // the lit bytes of channel ch from offset `at` of its picture, `count` of them from src[from]
    const paint = (ch, at, src, from, count) => {
        const t = tables[ch];
        for (let j = 0; j < count; j++) {
            const v = src[from + j];
            if (v === 0) continue;
            const k = at + j, below = px[k];
            px[k] = below === 0 ? t[v] : persistOver(t[v], below);
        }
    };
    if (f.coded) {  // straight from the zero-run coding: the runs of zeros are skipped, never visited
        const src = f.coded, len = src.length;
        let i = 0, o = 0;
        while (i < len) {
            let z = 0, l = 0, shift = 0, v;
            do { v = src[i++]; z |= (v & 127) << shift; shift += 7; } while (v & 128 && shift < 35);
            shift = 0;
            do { v = src[i++]; l |= (v & 127) << shift; shift += 7; } while (v & 128 && shift < 35);
            if (i > len || o + z + l > f.channels * n || l > len - i)
                throw new Error("persistence picture: damaged coding");
            o += z;
            for (let k = 0; k < l;) {  // a literal may run on into the next channel's picture
                const ch = Math.floor(o / n), at = o - ch * n, count = Math.min(l - k, n - at);
                paint(ch, at, src, i + k, count);
                k += count;
                o += count;
            }
            i += l;
        }
    } else {
        for (let ch = 0; ch < f.channels; ch++) paint(ch, 0, f.bytes, ch * n, n);
    }
    persistImage.cx.putImageData(persistImage.img, 0, 0);
    persistCache = {frame: f, colour, map: mapName};
    return persistImage.cv;
}

'''
s = s[:start] + new_block + s[end:]
rep('''    for (const cv of persistCanvases(f)) c.drawImage(cv, left, P.m.t, width, P.ph);''',
    '''    c.drawImage(persistCanvas(f), left, P.m.t, width, P.ph);''')
p.write_text(s, encoding="utf-8")
print("ok")
