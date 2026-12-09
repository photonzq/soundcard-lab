"use strict";
// The Calibration page (notes/framework/interfaces.md, Section 22.5): the calibration file, Windows' volume, the
// factors of the outputs and inputs, the sound-pressure offsets, the response curves and the compensation. Every
// action is a message {type: "calibration", action, ...} to the gateway; the state's `calibration` field and the
// message `calibration_view` come back.

const $ = id => document.getElementById("cal-" + id);
const endpoint = document.getElementById("status");
let socket, state = null, view = null;
let builtIn = -1, builtOut = -1;
const plot = new Plot($("plot"), 18, () => drawPlot(), {boxedAxes: true});

function send(m) {
    if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify({type: "calibration", ...m}));
}

const num = v => (v === "" || v === null || v === undefined ? null : Number(v));
const fk = k => (k == null ? "–" : k.toPrecision(6) + " V/FS");
const fdb = (v, d = 2) => (v == null ? "–" : (v >= 0 ? "+" : "") + v.toFixed(d) + " dB");

function cell(tr, child) {
    const td = document.createElement("td");
    if (child !== undefined) td.append(child);
    tr.append(td);
    return td;
}

function input(type, attrs) {
    const el = document.createElement("input");
    el.type = type;
    Object.assign(el, attrs);
    return el;
}

function button(text, onclick, title) {
    const b = document.createElement("button");
    b.type = "button";
    b.textContent = text;
    if (title) b.title = title;
    b.addEventListener("click", onclick);
    return b;
}

function span(id) {
    const s = document.createElement("span");
    s.id = id;
    s.className = "small value";
    return s;
}

function fcal() {
    return Number($("fcal").value) || 1000;
}

// The rows are built once per channel count, so that typed values survive the state messages.
function buildOutputs(n) {
    const body = $("outputs");
    body.replaceChildren();
    for (let c = 0; c < n; c++) {
        const tr = document.createElement("tr");
        cell(tr, String(c + 1));
        const lvl = input("number", {min: -60, max: 0, step: "any", value: -10, id: `cal-out-lvl-${c}`});
        cell(tr, lvl);
        const td = cell(tr);
        td.append(button("Tone on", () => send({action: "tone", output: c, on: true, freq_hz: fcal(),
                                                dbfs: Number(lvl.value)})),
                  " ", button("Off", () => send({action: "tone", output: c, on: false})));
        const v = input("number", {min: 0, step: "any", id: `cal-out-v-${c}`});
        cell(tr, v);
        cell(tr, button("Set K", () => send({action: "set_output", output: c, v_dmm: num(v.value),
                                             a_fs: 10 ** (Number(lvl.value) / 20)})));
        cell(tr, span(`cal-out-k-${c}`));
        body.append(tr);
    }
}

function buildInputs(n) {
    const body = $("inputs");
    body.replaceChildren();
    for (let c = 0; c < n; c++) {
        const tr = document.createElement("tr");
        cell(tr, String(c + 1));
        cell(tr, button("Read", () => send({action: "read", input: c, freq_hz: fcal(), seconds: 1}),
                        "Measures the tone at the calibration frequency on this input"));
        cell(tr, span(`cal-in-read-${c}`));
        const v = input("number", {min: 0, step: "any", id: `cal-in-v-${c}`});
        cell(tr, v);
        cell(tr, button("Set K", () => send({action: "set_input", input: c, v_dmm: num(v.value)})));
        cell(tr, span(`cal-in-k-${c}`));
        const lc = input("number", {min: 40, max: 140, step: "any", value: 94, id: `cal-in-lcal-${c}`});
        cell(tr, lc);
        cell(tr, button("Set", () => send({action: "set_spl", input: c, l_cal_db: num(lc.value)}),
                        "Uses this input's last reading, taken with the microphone in the calibrator"));
        const s = input("number", {min: 0, step: "any", id: `cal-in-s-${c}`});
        cell(tr, s);
        cell(tr, button("Set", () => send({action: "set_sensitivity", input: c, s_v_per_pa: num(s.value) / 1000}),
                        "Needs the input's factor K"));
        cell(tr, span(`cal-in-spl-${c}`));
        body.append(tr);
    }
    const curves = $("curves");
    curves.replaceChildren();
    for (let c = 0; c < n; c++) {
        const tr = document.createElement("tr");
        cell(tr, String(c + 1));
        cell(tr, span(`cal-curve-${c}`));
        cell(tr, button("From FRA", () => send({action: "curve_from_fra", input: c}),
                        "The latest single-channel FRA result, measured through a loopback cable"));
        const file = input("file", {accept: ".csv,.txt,.cal,.frd"});
        file.addEventListener("change", async () => {
            const f = file.files[0];
            if (!f) return;
            send({action: "curve_csv", input: c, source: /\.cal$|mic/i.test(f.name) ? "mic" : "csv", file: f.name,
                  text: await f.text()});
            file.value = "";
        });
        cell(tr, file);
        const rule = document.createElement("select");
        rule.id = `cal-rule-${c}`;
        rule.append(new Option("Taper to 0 dB", "taper"), new Option("Hold the edge value", "hold"));
        cell(tr, rule);
        const lim = input("number", {min: 0, max: 30, step: "any", id: `cal-limit-${c}`, placeholder: "none"});
        cell(tr, lim);
        cell(tr, button("Apply", () => send({action: "curve_settings", input: c, range_rule: rule.value,
                                             boost_limit_db: lim.value === "" ? null : Number(lim.value)})));
        cell(tr, button("Remove", () => send({action: "curve_settings", input: c, clear: true})));
        curves.append(tr);
    }
}

function render() {
    const m = state;
    if (!m) return;
    const cal = m.calibration;
    if (socket?.readyState !== WebSocket.OPEN) {
        endpoint.className = "status-error";
        endpoint.textContent = "the gateway is not reachable; retrying";
    } else {
        endpoint.className = "status-" + (m.level || "ok");
        endpoint.textContent = m.status || "";
    }
    const nOut = m.output?.channels ?? 0, nIn = m.input?.channels ?? 0;
    if (nOut !== builtOut) { buildOutputs(nOut); builtOut = nOut; }
    if (nIn !== builtIn) { buildInputs(nIn); builtIn = nIn; }
    if (!cal) return;
    for (const [id, key] of [["name", "name"], ["note", "note"], ["instruments", "instruments"]])
        if (document.activeElement !== $(id)) $(id).value = cal[key] || "";
    if (document.activeElement !== $("fcal")) $("fcal").value = cal.f_cal_hz;
    // The list is made again only when it changes, so that a list the user has open is not closed under them.
    const files = $("files"), keep = files.value;
    if (files.dataset.names !== cal.files.join("\n")) {
        files.dataset.names = cal.files.join("\n");
        files.replaceChildren(...cal.files.map(n => new Option(n, n)));
        if (cal.files.includes(keep)) files.value = keep;
        else if (cal.files.includes(cal.name)) files.value = cal.name;
    }
    for (let c = 0; c < nOut; c++) {
        const e = cal.outputs.find(x => x.channel === c);
        const k = e?.k_v_per_fs;
        document.getElementById(`cal-out-k-${c}`).textContent = k == null ? "–" :
            fk(k) + ", full scale " + fdb(20 * Math.log10(k / Math.SQRT2)) + "V";
    }
    for (let c = 0; c < nIn; c++) {
        const e = cal.inputs.find(x => x.channel === c);
        const k = e?.k_v_per_fs;
        document.getElementById(`cal-in-k-${c}`).textContent = k == null ? "–" :
            fk(k) + ", full scale " + fdb(20 * Math.log10(k / Math.SQRT2)) + "V";
        const r = cal.reading?.input === c ? cal.reading : null;
        document.getElementById(`cal-in-read-${c}`).textContent = r ?
            `${r.level_dbfs.toFixed(3)} dBFS, ${r.x_rms_fs.toPrecision(6)} FS rms` + (r.clipped ? ", clipped" : "") : "–";
        document.getElementById(`cal-in-spl-${c}`).textContent = e?.fs_spl_db == null ? "–" :
            e.fs_spl_db.toFixed(2) + " dB SPL";
        const cv = e?.curve;
        // Short in the table; the whole description in the cell's tooltip.
        const hz = f => (f >= 1000 ? +(f / 1000).toPrecision(3) + "k" : String(Math.round(f)));
        const curveCell = document.getElementById(`cal-curve-${c}`);
        curveCell.textContent = !cv ? "none" : `${cv.source}, ${hz(cv.f_lo)}–${hz(cv.f_hi)} Hz` +
            (cv.biquads ? `, ${cv.biquads} biquads, ±${cv.max_error_db.toFixed(3)} dB` : "");
        curveCell.title = !cv ? "" : `${cv.source}${cv.file ? " (" + cv.file + ")" : ""}: ${cv.points} points from ` +
            `${Math.round(cv.f_lo)} Hz to ${Math.round(cv.f_hi)} Hz` + (cv.biquads ? `; its equaliser has ${cv.biquads} ` +
            `biquads, within ${cv.max_error_db.toFixed(3)} dB of the target over the curve's range` : "");
        if (cv) {
            const rule = document.getElementById(`cal-rule-${c}`), lim = document.getElementById(`cal-limit-${c}`);
            if (document.activeElement !== rule) rule.value = cv.range_rule || "taper";
            if (document.activeElement !== lim) lim.value = cv.boost_limit_db ?? "";
        }
    }
    const comp = cal.compensation;
    if (document.activeElement !== $("comp-on")) $("comp-on").checked = !!comp.on;
    if (document.activeElement !== $("comp-tol")) $("comp-tol").value = comp.tolerance_db;
    $("comp-info").textContent = comp.on ? (comp.loaded.length ? "Loaded on input " +
        comp.loaded.map(c => c + 1).join(", ") + "." : "On, but no input has a curve.") : "Off.";
    const vol = [];
    for (const [kind, s] of [["Input", m.input], ["Output", m.output]]) {
        const v = s?.volume;
        if (v?.known) vol.push(`${kind}: ${v.db >= 0 ? "+" : ""}${v.db.toFixed(2)} dB${v.mute ? ", muted" : ""}`);
    }
    $("volume").textContent = (vol.length ? vol.join("; ") + "." : "No streams.") +
        (cal.volume_ok ? "" : " " + cal.volume_message + ".");
    $("volume").className = "small" + (cal.volume_ok ? "" : " status-warning");
    $("message").textContent = cal.message || "";
    $("message").className = "small" + (/^refused/.test(cal.message || "") ? " status-error" : "");
}

function drawPlot() {
    const p = plot;
    if (!p.visible) return;
    p.begin();
    const inputs = view?.inputs ?? [];
    if (!inputs.length) {
        p.frame("Hz", "dB");
        p.message("No curve yet");
        $("plot-info").textContent = "";
        return;
    }
    const f = inputs[0].f;
    const lo = Math.log10(f[0]), hi = Math.log10(f.at(-1));
    const xpos = x => p.pw * (Math.log10(x) - lo) / (hi - lo);
    const vals = inputs.flatMap(i => [...i.target_db, ...(i.realised_db ?? [])]).filter(Number.isFinite);
    const bottom = Math.min(...vals, -1), top = Math.max(...vals, 1);
    const dy = niceStep(Math.max(2, top - bottom), 5);
    const domain = [Math.floor(bottom / dy) * dy, Math.ceil(top / dy) * dy];
    const ypos = v => p.ph * (domain[1] - v) / (domain[1] - domain[0]);
    for (let d = Math.floor(lo); d <= Math.ceil(hi); d++)
        for (const m of [1, 2, 5]) {
            const x = m * 10 ** d;
            if (x >= f[0] && x <= f.at(-1)) p.gridX(xpos(x), m === 1 ? (x >= 1000 ? x / 1000 + "k" : String(x)) : null);
        }
    for (let v = domain[0]; v <= domain[1] + dy / 100; v += dy) p.gridY(ypos(v), fmt(v, dy));
    p.clip();
    const c = p.ctx;
    for (const inp of inputs) {
        const color = cssVar(TRACES[inp.channel % TRACES.length]);
        for (const [trace, dash] of [[inp.target_db, [5, 4]], [inp.realised_db, []]]) {
            if (!trace) continue;
            c.strokeStyle = color;
            c.lineWidth = 1.5;
            c.setLineDash(dash);
            c.beginPath();
            trace.forEach((v, n) => (n ? c.lineTo : c.moveTo).call(c, p.m.l + xpos(f[n]), p.m.t + ypos(v)));
            c.stroke();
        }
    }
    c.setLineDash([]);
    p.unclip();
    p.frame("Hz", "dB");
    $("plot-info").textContent = inputs.map(i => "input " + (i.channel + 1)).join(", ");
}

function connect() {
    const protocol = location.protocol === "https:" ? "wss:" : "ws:";
    socket = new WebSocket(protocol + "//" + location.host + "/ws");
    socket.addEventListener("open", () => socket.send(JSON.stringify({
        type: "views", calibration: true, scope: false, spectrum: false, spectrogram: false,
    })));
    socket.addEventListener("message", event => {
        if (typeof event.data !== "string") return;
        const m = JSON.parse(event.data);
        if (m.type === "state") {
            state = m;
            render();
        } else if (m.type === "calibration_view") {
            view = m;
            drawPlot();
        }
    });
    socket.addEventListener("close", () => {
        render();
        setTimeout(connect, 1000);
    });
}

$("new").addEventListener("click", () => send({action: "file", op: "new", f_cal_hz: fcal()}));
$("save").addEventListener("click", () => send({action: "file", op: "save", name: $("name").value.trim(),
    note: $("note").value, instruments: $("instruments").value, f_cal_hz: fcal()}));
$("load").addEventListener("click", () => $("files").value && send({action: "file", op: "load", name: $("files").value}));
$("delete").addEventListener("click", () => {
    const n = $("files").value;
    if (n && confirm(`Delete the calibration ${n}?`)) send({action: "file", op: "delete", name: n});
});
$("fcal").addEventListener("change", () => send({action: "file", op: "settings", f_cal_hz: fcal()}));
$("import-file").addEventListener("change", async () => {
    const f = $("import-file").files[0];
    if (!f) return;
    send({action: "import_csv", part: $("import-part").value, text: await f.text()});
    $("import-file").value = "";
});
$("comp-apply").addEventListener("click", () => send({action: "compensation", on: $("comp-on").checked,
    tolerance_db: Number($("comp-tol").value)}));
$("comp-on").addEventListener("change", () => send({action: "compensation", on: $("comp-on").checked}));

drawPlot();
connect();
