"""The main page's side of the scope's persistence (interfaces.md, Section 23.4): index.html and app.js."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        assert s.count(old) == 1, (rel, old[:80])
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


HELP = ("Every trace the engine takes goes into one picture, as a digital-phosphor oscilloscope draws it: the more "
        "often the traces pass through a pixel, the brighter it is, so that the steady waveform stands out and a rare "
        "glitch or a jittering edge shows as a faint haze. Traces that would overlap the one before are not taken, so "
        "that every moment is counted once. With a number of traces or seconds, a hit fades to 1/255 of a fresh one "
        "after that many traces or seconds of capture; Infinite keeps every hit. Once per trace counts each pixel the "
        "trace passes through once per trace (how often the waveform goes there); Per sample counts the time the "
        "waveform spends in each pixel, as on an analog oscilloscope, so that slow parts are brighter than fast edges. "
        "Channel colour draws each pixel in its channel's colour with an opacity that grows with the square root of "
        "its share of the channel's brightest pixel; Colour map uses the spectrogram's colour map. The newest trace is "
        "not drawn while the picture is shown. A change of a scope setting, of the vertical range or of the plot's "
        "size starts the picture again, as does Clear. The picture needs the engine.")

edit("frontend/web/index.html", [(
    """                <input id="tholdoff" type="number" min="0" max="1000" step="any" value="0">
            </div>
""", """                <input id="tholdoff" type="number" min="0" max="1000" step="any" value="0">
                <label for="persist">Persistence<button type="button" class="info" id="persist-help-i" data-info="persist-help" aria-label="Information">&#xE946;</button><span id="persist-help" class="info-pop" popover="manual">""" + HELP + """</span></label>
                <select id="persist" data-persist>
                    <option value="off" selected>Off</option>
                    <option value="records:8">8 traces</option>
                    <option value="records:32">32 traces</option>
                    <option value="records:128">128 traces</option>
                    <option value="seconds:0.5">0.5 s</option>
                    <option value="seconds:2">2 s</option>
                    <option value="seconds:10">10 s</option>
                    <option value="infinite:0">Infinite</option>
                </select>
                <label for="persist-count" data-pers="on">Counts</label>
                <select id="persist-count" data-pers="on" data-persist>
                    <option value="record" selected>Once per trace</option>
                    <option value="sample">Per sample (dwell)</option>
                </select>
                <label for="persist-colour" data-pers="on">Colouring</label>
                <select id="persist-colour" data-pers="on" data-persist>
                    <option value="channel" selected>Channel colour</option>
                    <option value="map">Colour map</option>
                </select>
            </div>
"""), (
    """                <button id="scope-run">Stop scope</button><button id="scope-single" title="Takes one triggered trace and stops">Single trace</button>
            </div>
            <p id="scope-state" class="small value" hidden></p>
            <p id="scope-msg" class="small" hidden></p>
""", """                <button id="scope-run">Stop scope</button><button id="scope-single" title="Takes one triggered trace and stops">Single trace</button><button id="persist-clear" data-pers="on" title="Starts the persistence picture again">Clear persistence</button>
            </div>
            <p id="scope-state" class="small value" hidden></p>
            <p id="scope-msg" class="small" hidden></p>
            <p id="persist-msg" class="small" hidden></p>
""")])

edit("frontend/web/app.js", [
    ("""const KIND_SCOPE = 1, KIND_SPECTRUM = 2, KIND_SPECTROGRAM = 3, FLAG_CROSS = 2;
""", """const KIND_SCOPE = 1, KIND_SPECTRUM = 2, KIND_SPECTROGRAM = 3, KIND_PERSIST = 7, FLAG_CROSS = 2;
"""),
    ("""let scopeFrame = null, specFrame = null;
""", """let scopeFrame = null, specFrame = null;
let persistFrame = null;  // the newest persistence picture (interfaces.md, Section 23.4)
"""),
    # drawing the picture in drawScope
    ("""    if (scopeFrame) {
        const f = scopeFrame;
        for (let ch = 0; ch < f.channels; ch++) {""", """    const picture = persistShown();
    if (picture) drawPersist(P, X, picture);
    if (scopeFrame && !picture) {  // the newest trace, which the persistence picture replaces
        const f = scopeFrame;
        for (let ch = 0; ch < f.channels; ch++) {"""),
    ("""    if (staleSince) P.stale(staleText());
    P.frame(xUnit, yp.unit || sharedUnit(scopeUnitRows()));
}
""", """    if (staleSince) P.stale(staleText());
    P.frame(xUnit, yp.unit || sharedUnit(scopeUnitRows()));
    sendPersist();  // the picture follows the plot's size and range
}

// ---- the scope's persistence (interfaces.md, Section 23.4) ----------------------------------------------------------
//
// The engine counts every trace into a picture of the plot's size, one per channel over the level range the plot
// shows for it (its axis range over the channel's factor), and sends it as bytes, 255 sqrt(share) (persistence.h). The
// page sends its settings whenever they change, the plot's size and range included, numbered by persistSeq; a picture
// is drawn only while it carries the number of the settings in force.
let persistSeq = 0, persistKey = "";
let persistCache = null;  // {frame, colour, map, canvases}: the picture as drawn, until another arrives

function persistChoice() {
    const [by, len] = $("persist").value.split(":");
    return by === "off" ? null : {length_by: by, length: parseFloat(len) || 0};
}

function sendPersist(force) {
    if (!synced || !ws || ws.readyState !== 1) return;
    const P = scopePlot, choice = persistChoice();
    const m = {type: "persist", on: !!choice, count: $("persist-count").value};
    if (choice) {
        Object.assign(m, choice);
        m.width = Math.max(16, Math.floor(P.pw / 4) * 4);
        m.height = Math.max(16, Math.round(P.ph));
        const {ymin, ymax} = lastScopeY;
        m.ranges = Array.from({length: Math.min(8, scopeChannels())}, (_, c) => {
            const k = linFactor(c);
            return [+(ymin / k).toPrecision(9), +(ymax / k).toPrecision(9)];
        });
    }
    const key = JSON.stringify(m);
    if (!force && key === persistKey) return;
    persistKey = key;
    m.seq = ++persistSeq;
    persistFrame = null;
    persistCache = null;
    send(m);
}

// The picture to draw: the newest of the settings in force, while the persistence is on.
function persistShown() {
    const f = persistFrame;
    return f && persistChoice() && f.seq === persistSeq ? f : null;
}

const rgbCache = new Map();
function cssRgb(color) {  // [r, g, b] of a CSS colour
    if (!rgbCache.has(color)) {
        const cv = document.createElement("canvas");
        cv.width = cv.height = 1;
        const cx = cv.getContext("2d");
        cx.fillStyle = color;
        cx.fillRect(0, 0, 1, 1);
        const d = cx.getImageData(0, 0, 1, 1).data;
        rgbCache.set(color, [d[0], d[1], d[2]]);
    }
    return rgbCache.get(color);
}

// One canvas per channel. Channel colour: the channel's colour with opacity v / 255 = sqrt(share). Colour map: the
// share s = (v / 255)^2 picks the colour of the spectrogram's map, with opacity min(1, s / 0.2), so that pixels below a
// fifth of the brightest fade into the background.
function persistCanvases(f) {
    const colour = $("persist-colour").value, mapName = $("sg-cmap").value;
    const c = persistCache;
    if (c && c.frame === f && c.colour === colour && c.map === mapName) return c.canvases;
    const map = COLORMAPS[mapName] || COLORMAPS.viridis, n = f.w * f.h, canvases = [];
    for (let ch = 0; ch < f.channels; ch++) {
        const cv = document.createElement("canvas");
        cv.width = f.w;
        cv.height = f.h;
        const cx = cv.getContext("2d"), img = cx.createImageData(f.w, f.h), px = img.data;
        const src = f.bytes.subarray(ch * n, (ch + 1) * n);
        const rgb = cssRgb(cssVar(TRACES[ch % TRACES.length]));
        for (let i = 0; i < n; i++) {
            const v = src[i];
            if (v === 0) continue;
            const o = 4 * i;
            if (colour === "map") {
                const s = (v / 255) * (v / 255), e = map[Math.min(255, Math.round(s * 255))];
                px[o] = 255 * e[0]; px[o + 1] = 255 * e[1]; px[o + 2] = 255 * e[2];
                px[o + 3] = 255 * Math.min(1, s / 0.2);
            } else {
                px[o] = rgb[0]; px[o + 1] = rgb[1]; px[o + 2] = rgb[2]; px[o + 3] = v;
            }
        }
        cx.putImageData(img, 0, 0);
        canvases.push(cv);
    }
    persistCache = {frame: f, colour, map: mapName, canvases};
    return canvases;
}

// The picture spans the traces' time from f.x0 over f.w columns of f.dx seconds, and the plot's height.
function drawPersist(P, X, f) {
    const c = P.ctx, left = P.m.l + X(f.x0), width = X(f.x0 + f.w * f.dx) - X(f.x0);
    c.save();
    c.imageSmoothingEnabled = true;
    for (const cv of persistCanvases(f)) c.drawImage(cv, left, P.m.t, width, P.ph);
    c.restore();
}

function persistFields() {
    showFields("pers", persistChoice() ? "on" : "");
}
"""),
    ("""    if (f.kind === KIND_SCOPE || f.kind === KIND_SPECTRUM) f.data = new Float32Array(buf, 32, f.channels * f.points);
    return f;""", """    if (f.kind === KIND_SCOPE || f.kind === KIND_SPECTRUM) f.data = new Float32Array(buf, 32, f.channels * f.points);
    if (f.kind === KIND_PERSIST) {  // then width, height, generation, flags, traces counted, the page's number
        f.w = dv.getUint32(32, true);
        f.h = dv.getUint32(36, true);
        f.generation = dv.getUint32(40, true);
        f.pflags = dv.getUint32(44, true);
        f.records = dv.getFloat64(48, true);
        f.seq = dv.getFloat64(56, true);
        f.bytes = new Uint8Array(buf, 64, f.channels * f.w * f.h);
    }
    return f;"""),
    ("""            if (f.kind === KIND_SCOPE) { scopeFrame = f; requestDraw("scope"); }""",
     """            if (f.kind === KIND_SCOPE) { scopeFrame = f; requestDraw("scope"); }
            else if (f.kind === KIND_PERSIST) { persistFrame = f; requestDraw("scope"); }"""),
    ("""function sendViews() {
    send({type: "views", scope: $("show-scope").checked, spectrum: $("show-spectrum").checked,
          spectrogram: $("show-spectrogram").checked});
}""", """function sendViews() {
    send({type: "views", scope: $("show-scope").checked, spectrum: $("show-spectrum").checked,
          spectrogram: $("show-spectrogram").checked, persist: $("show-scope").checked});
}"""),
    ("""    if (m.missed_frames) si += `, ${fnum(m.missed_frames, 6, 0, false)} frames missed by the gateway`;
    showIn($("scope-info"), si);""", """    if (m.missed_frames) si += `, ${fnum(m.missed_frames, 6, 0, false)} frames missed by the gateway`;
    const pic = persistShown();
    if (pic) si += `, persistence of ${fnum(pic.records, 7, 0, false)} traces`;
    showIn($("scope-info"), si);"""),
    ("""    showReply("scope-msg", m.scope.message);""", """    showReply("scope-msg", m.scope.message);
    showReply("persist-msg", m.persist && m.persist.on ? m.persist.message : "");"""),
    ("""$("counters-reset").addEventListener("click", () => send({type: "counters", action: "reset", streams: "input"}));""",
     """$("counters-reset").addEventListener("click", () => send({type: "counters", action: "reset", streams: "input"}));
["persist", "persist-count"].forEach(id => $(id).addEventListener("change", () => {
    persistFields();
    sendPersist();
    requestDraw("scope");
}));
$("persist-colour").addEventListener("change", () => requestDraw("scope"));
$("persist-clear").addEventListener("click", () => sendPersist(true));
persistFields();"""),
])
print("ok")
