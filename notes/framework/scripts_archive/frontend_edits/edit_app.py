import pathlib
import sys

p = pathlib.Path(sys.argv[1])
s = p.read_text(encoding="utf-8")


def rep(old, new):
    global s
    assert s.count(old) == 1, (s.count(old), old[:80])
    s = s.replace(old, new)


# ---- trigger markers for the trigger types ------------------------------------------------------------------------
rep('''    if ($("tmode").value !== "free") {  // trigger time and level
        c.strokeStyle = cssVar("--marker");
        c.lineWidth = 1;
        const tx = Math.round(P.m.l + X(0)) + 0.5, ty = Math.round(P.m.t + Y(parseFloat($("tlevel").value) || 0)) + 0.5;
        c.beginPath(); c.moveTo(tx, P.m.t); c.lineTo(tx, P.m.t + P.ph); c.stroke();
        c.beginPath(); c.moveTo(P.m.l, ty); c.lineTo(P.m.l + P.pw, ty); c.stroke();
    }''', '''    if ($("tmode").value !== "free") {  // trigger time, and the trigger's level or window
        c.strokeStyle = cssVar("--marker");
        c.lineWidth = 1;
        const tx = Math.round(P.m.l + X(0)) + 0.5;
        c.beginPath(); c.moveTo(tx, P.m.t); c.lineTo(tx, P.m.t + P.ph); c.stroke();
        const type = $("ttype").value;
        const levels = type === "window" ? [num("twlow", -0.5), num("twhigh", 0.5)]
                     : type === "generator" ? [] : [num("tlevel", 0)];
        for (const lv of levels) {
            const ty = Math.round(P.m.t + Y(lv)) + 0.5;
            c.beginPath(); c.moveTo(P.m.l, ty); c.lineTo(P.m.l + P.pw, ty); c.stroke();
        }
    }''')

# ---- messages -------------------------------------------------------------------------------------------------------
rep('''function sendScope(action) {
    const m = {type: "scope", span: parseFloat($("span").value), mode: $("tmode").value,
               level: parseFloat($("tlevel").value) || 0, channel: parseInt($("tchan").value || "0", 10),
               slope: $("tslope").value, position: parseFloat($("tpos").value),
               holdoff: (parseFloat($("tholdoff").value) || 0) / 1000,
               pixels: Math.max(100, Math.round(scopePlot.pw * scopePlot.dpr))};
    if (action) m.action = action;
    send(m);
}''', '''// A number from a field, or a default when it holds none.
function num(id, d) {
    const v = parseFloat($(id).value);
    return isFinite(v) ? v : d;
}

function sendScope(action) {
    const m = {type: "scope", span: parseFloat($("span").value), mode: $("tmode").value, trigger: $("ttype").value,
               level: num("tlevel", 0), channel: parseInt($("tchan").value || "0", 10),
               slope: $("tslope").value, position: parseFloat($("tpos").value),
               holdoff: num("tholdoff", 0) / 1000, hysteresis: num("thyst", 0),
               low: num("twlow", -0.5), high: num("twhigh", 0.5), window_when: $("twwhen").value,
               pulse_negative: $("tpneg").value === "1", pulse_condition: $("tpcond").value,
               width_min: num("tpmin", 1) / 1000, width_max: num("tpmax", 2) / 1000,
               gen_tone: parseInt($("tgtone").value, 10) || 0, gen_phase_deg: num("tgphase", 0), delta: num("tdelta", 0),
               pixels: Math.max(100, Math.round(scopePlot.pw * scopePlot.dpr))};
    if (action) m.action = action;
    send(m);
}

// Show only the fields that the chosen trigger type or source kind uses (data-trig, data-kind).
function showFields(attr, value) {
    document.querySelectorAll(`[data-${attr}]`).forEach(el => { el.hidden = !el.dataset[attr].split(" ").includes(value); });
}

function sendMeasure() {
    send({type: "measure", f_lo: num("m-flo", 20), f_hi: num("m-fhi", 20000),
          harmonics: parseInt($("m-harm").value, 10) || 9});
}''')
rep('''    send(Object.assign({type: "spectrum", nfft: parseInt($("nfft").value, 10), window: $("window").value,
                        average, length_by: lengthBy,''', '''    send(Object.assign({type: "spectrum", nfft: parseInt($("nfft").value, 10), window: $("window").value,
                        overlap: parseFloat($("overlap").value), average, length_by: lengthBy,''')
rep('''function parseFrame(buf) {''', '''function maskOf(boxId) {
    let mask = 0;
    document.querySelectorAll(`#${boxId} input`).forEach((el, i) => { if (el.checked) mask |= 1 << i; });
    return mask;
}

function sourceMessage() {
    const kind = $("src-kind").value;
    const sub = {wave: "src-shape", sweep: "src-sweep", white: "src-dist", periodic: "src-colour", multitone: "src-phases"}[kind];
    const level = num("src-level", -20);
    const tones = $("src-tones").value.split(/[\\s,;]+/).map(parseFloat).filter(isFinite).slice(0, 4).map(f => [f, level]);
    return {type: "source", slot: parseInt($("src-slot").value, 10), kind, sub: sub ? parseInt($(sub).value, 10) : 0,
            freq: num("src-freq", 1000), freq2: num("src-freq2", 10000), level_db: level, value: num("src-value", 0),
            duty: num("src-duty", 50) / 100, phase_deg: num("src-phase", 0), length: num("src-length", 1),
            fade_ms: num("src-fade", 10), repeat: num("src-repeat", 0), period: parseInt($("src-period").value, 10),
            order: parseInt($("src-order").value, 10) || 16, seed: parseInt($("src-seed").value, 10) || 1,
            ramp_ms: num("src-ramp", 10), tones, channels: maskOf("src-outs"),
            burst_period: num("src-bperiod", 0), burst_on: num("src-bon", 0)};
}

function startSource() {
    const m = sourceMessage();
    // The engine reads a mask of 0 as every channel, so a source with no output ticked is not started.
    if (m.channels === 0 && document.querySelectorAll("#src-outs input").length > 0) {
        $("src-state").textContent = "Tick at least one output.";
        return;
    }
    m.on = true;
    send(m);
}

// Fill the source fields from the gateway's record of a source number.
function loadSource(k) {
    if (!state || !state.sources) return;
    const s = state.sources[k];
    $("src-kind").value = s.kind;
    const sub = {wave: "src-shape", sweep: "src-sweep", white: "src-dist", periodic: "src-colour", multitone: "src-phases"}[s.kind];
    if (sub) $(sub).value = String(s.sub);
    $("src-freq").value = s.freq; $("src-freq2").value = s.freq2; $("src-level").value = s.level_db;
    $("src-value").value = s.value; $("src-duty").value = s.duty * 100; $("src-phase").value = s.phase_deg;
    $("src-length").value = s.length; $("src-fade").value = s.fade_ms; $("src-repeat").value = s.repeat;
    $("src-period").value = String(s.period); $("src-order").value = s.order; $("src-seed").value = s.seed;
    $("src-ramp").value = s.ramp_ms; $("src-bperiod").value = s.burst_period; $("src-bon").value = s.burst_on;
    $("src-tones").value = s.tones.map(t => t[0]).join(" ");
    showFields("kind", s.kind);
}

const SOURCE_NAMES = {wave: ["square", "triangle", "sawtooth"], white: "white noise", pink: "pink noise", sweep: "sweep",
                      periodic: "periodic noise", multitone: "multitone", mls: "maximum-length sequence", dc: "DC"};

function sourceText(s, k) {
    let name = SOURCE_NAMES[s.kind];
    if (Array.isArray(name)) name = name[s.sub] || name[0];
    let t = `Source ${k + 1}: ${name}`;
    if (s.applied_db !== null) t += `, ${s.applied_db.toFixed(1)} dBFS`;
    if (s.kind === "multitone" && s.info) t += `, crest factor ${s.info.toFixed(2)}`;
    if (s.kind === "sweep" && s.info) t += `, ${s.info.toFixed(3)} s`;
    if (s.burst_period > 0) t += `, bursts of ${s.burst_on} s every ${s.burst_period} s`;
    return t;
}

function parseFrame(buf) {''')
rep('''function setOutputs(n) {
    const box = $("outs");''', '''function setSourceOutputs(n) {
    const box = $("src-outs");
    if (n === 0) { box.textContent = "no output stream"; return; }
    if (box.querySelectorAll("input").length === n) return;
    box.textContent = "";
    for (let i = 0; i < n; i++) {
        const lab = document.createElement("label");
        const cb = document.createElement("input");
        cb.type = "checkbox"; cb.checked = true;
        lab.append(cb, " " + (i + 1) + " ");
        box.append(lab);
    }
}

function setOutputs(n) {
    const box = $("outs");''')

# ---- state and readout ------------------------------------------------------------------------------------------------
rep('''        $("tpos").value = String(m.scope.position);
        $("tholdoff").value = m.scope.holdoff * 1000;
        $("nfft").value = String(m.spectrum.nfft);
        $("window").value = m.spectrum.window;''', '''        $("tpos").value = String(m.scope.position);
        $("tholdoff").value = m.scope.holdoff * 1000;
        $("ttype").value = m.scope.type;
        $("thyst").value = m.scope.hysteresis;
        $("twlow").value = m.scope.low; $("twhigh").value = m.scope.high; $("twwhen").value = m.scope.window_when;
        $("tpneg").value = m.scope.pulse_negative ? "1" : "0"; $("tpcond").value = m.scope.pulse_condition;
        $("tpmin").value = m.scope.width_min * 1000; $("tpmax").value = m.scope.width_max * 1000;
        $("tgtone").value = String(m.scope.gen_tone); $("tgphase").value = m.scope.gen_phase_deg;
        $("tdelta").value = m.scope.delta;
        showFields("trig", m.scope.type);
        $("nfft").value = String(m.spectrum.nfft);
        $("window").value = m.spectrum.window;
        $("overlap").value = String(m.spectrum.overlap);
        $("m-flo").value = m.measure.f_lo; $("m-fhi").value = m.measure.f_hi; $("m-harm").value = m.measure.harmonics;
        loadSource(parseInt($("src-slot").value, 10));''')
rep('''    setOutputs(m.output ? m.output.channels : 0);
    const t = m.tone;''', '''    setOutputs(m.output ? m.output.channels : 0);
    setSourceOutputs(m.output ? m.output.channels : 0);
    const k = parseInt($("src-slot").value, 10);
    const lines = m.sources.map((s, i) => (s.on || s.playing) ? sourceText(s, i) : null).filter(x => x);
    let ss = lines.length ? lines.join("; ") : "No source plays.";
    if (m.sources[k].message) ss += ` Source ${k + 1}: ${m.sources[k].message}.`;
    $("src-state").textContent = ss;
    const t = m.tone;''')
rep('''    if (m.engine) e += `<div>Engine process ${m.engine.pid}</div>`;''', '''    if (m.engine) e += `<div>Engine process ${m.engine.pid}; scope and spectrum computed by ` +
                       `${m.engine_live ? "the engine" : "the gateway's reference code (the engine publishes no results)"}</div>`;''')
rep('''             `own floor after ${mEq} FFT frames (5 dB for every tenfold more; a little less with the 50 % overlap). ` +''',
    '''             `own floor after ${mEq} FFT frames (5 dB for every tenfold more; a little less with overlapping segments). ` +''')
rep('''    $("cross-info").textContent = ci;
}''', '''    $("cross-info").textContent = ci;
    showMeasurements(m);
}

function cell(v, digits) {
    return v === null || v === undefined ? "–" : Number(v).toFixed(digits).replace("-", "−");
}

// The measurements of the readout as two tables, one column per input channel.
function showMeasurements(m) {
    const ms = m.measurements || {waveform: [], spectrum: []};
    const n = Math.max(ms.waveform.length, ms.spectrum.length);
    const head = "<tr><th></th>" + Array.from({length: n}, (_, c) =>
        `<th class="num" style="color: var(${TRACES[c % TRACES.length]})">Channel ${c + 1}</th>`).join("") + "</tr>";
    const row = (name, list, f) => `<tr><td>${name}</td>` + Array.from({length: n}, (_, c) =>
        `<td class="num">${list[c] ? f(list[c]) : "–"}</td>`).join("") + "</tr>";
    const w = ms.waveform;
    $("m-wave").innerHTML = w.length ? head +
        row("DC (FS)", w, x => cell(x.mean, 5)) + row("RMS (FS)", w, x => cell(x.rms, 5)) +
        row("RMS (dBFS)", w, x => cell(x.rms_dbfs, 2)) + row("AC RMS (FS)", w, x => cell(x.ac_rms, 5)) +
        row("Maximum (FS)", w, x => cell(x.max, 4)) + row("Minimum (FS)", w, x => cell(x.min, 4)) +
        row("Peak to peak (FS)", w, x => cell(x.pp, 4)) + row("Crest factor", w, x => cell(x.crest, 3)) +
        row("Frequency (Hz)", w, x => cell(x.freq_hz, 2)) : "";
    const sp = ms.spectrum;
    const h = k => x => { const e = x.harmonics.find(y => y.n === k); return e ? cell(e.dbc, 1) : "–"; };
    $("m-spec").innerHTML = sp.length ? head +
        row("Fundamental (Hz)", sp, x => cell(x.f1_hz, 3)) + row("Level (dBFS)", sp, x => cell(x.level_dbfs, 2)) +
        row("THD (%)", sp, x => cell(x.thd_pct, 4)) + row("THD (dB)", sp, x => cell(x.thd_db, 1)) +
        row("THD+N (%)", sp, x => cell(x.thdn_pct, 4)) + row("THD+N (dB)", sp, x => cell(x.thdn_db, 1)) +
        row("SINAD (dB)", sp, x => cell(x.sinad_db, 1)) + row("SNR (dB)", sp, x => cell(x.snr_db, 1)) +
        row("ENOB, full scale (bits)", sp, x => cell(x.enob, 2)) + row("Noise in band (dBFS)", sp, x => cell(x.noise_dbfs, 1)) +
        row("Noise density (dB re FS²/Hz)", sp, x => cell(x.noise_density_db, 1)) +
        row("H2 (dBc)", sp, h(2)) + row("H3 (dBc)", sp, h(3)) + row("H4 (dBc)", sp, h(4)) + row("H5 (dBc)", sp, h(5)) : "";
    const band = sp.find(x => x) ? sp.find(x => x).band_hz : null;
    $("m-source").textContent = (m.source === "engine" ? "From the engine's trace and spectrum" :
        "From the gateway's own trace and spectrum") + (band ? `; band ${band[0].toFixed(1)} to ${band[1].toFixed(1)} Hz.` : ".");
}''')

# ---- controls -----------------------------------------------------------------------------------------------------------
rep('''["span", "tmode", "tlevel", "tchan", "tslope", "tpos", "tholdoff"].forEach(id => $(id).addEventListener("change", () => {''',
    '''$("ttype").addEventListener("change", () => showFields("trig", $("ttype").value));
["span", "tmode", "tlevel", "tchan", "tslope", "tpos", "tholdoff", "ttype", "thyst", "twlow", "twhigh", "twwhen", "tpneg",
 "tpcond", "tpmin", "tpmax", "tgtone", "tgphase", "tdelta"].forEach(id => $(id).addEventListener("change", () => {''')
rep('''["nfft", "window", "avg-count", "avg-seconds", "cross", "cross-a", "cross-b"].forEach(id =>''',
    '''["nfft", "window", "overlap", "avg-count", "avg-seconds", "cross", "cross-a", "cross-b"].forEach(id =>''')
rep('''$("tone-on").addEventListener("click", () => sendTone(true));''', '''["m-flo", "m-fhi", "m-harm"].forEach(id => $(id).addEventListener("change", sendMeasure));
$("src-kind").addEventListener("change", () => showFields("kind", $("src-kind").value));
$("src-slot").addEventListener("change", () => loadSource(parseInt($("src-slot").value, 10)));
$("src-start").addEventListener("click", startSource);
$("src-stop").addEventListener("click", () => send({type: "source", slot: parseInt($("src-slot").value, 10), on: false}));
$("src-burst").addEventListener("click", () => send(Object.assign(sourceMessage(), {burst: true})));
$("tone-on").addEventListener("click", () => sendTone(true));''')
rep('''averagingInputs();
connect();''', '''averagingInputs();
showFields("trig", $("ttype").value);
showFields("kind", $("src-kind").value);
connect();''')
p.write_text(s, encoding="utf-8")
print("app.js extended")
