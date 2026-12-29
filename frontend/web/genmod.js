// The modulation of a Generator row and its dialog (notes/framework/interfaces.md, Section 42.3; framework_plan.md,
// Sections 100.11 and 105): one dialog, not modal, opened from the modulation boxes of the Generator page's rows (its
// tones and sources; the FRA stimulus has none), and the two lines of those boxes (box). Each row has an amplitude part
// (AM, or AM with its carrier suppressed) and an angle part (PM or FM), each with its own modulating signal: the row's
// own oscillator (a sine, triangle, square or sawtooth at a frequency and a phase at output frame 0), another row (all
// it plays, per full scale) or an input. Apply sends the message "genmod" with both parts; Off switches both off; Close
// or Escape shuts the dialog. The fields are filled when the dialog opens and are not overwritten by the gateway's
// state while it is open; the row's reply (a refusal or a reservation) and the row's warnings (the band rule's, from the
// gateway, and the modulated peak against full scale, from the page) are shown under the parts, each on a line of its
// own. The page loads this script after genfilter.js and before its own script, gives it a send function and what it
// knows of its rows (init) and every state message (update). The dialog is built when the script loads, before
// header.js gives its information icons their behaviour (Section 9.3).
"use strict";

const GenMod = (() => {
    const ABOUT = "Modulation of this row, applied after the row's filter (framework_plan.md, Section 100). AM " +
        "multiplies what the row plays by 1 + m s(t), or by m s(t) with its carrier suppressed, s being the " +
        "modulating signal between −1 and 1: each sideband of a sine is 20 log10(m/2) dBc, and the peak grows by the " +
        "factor 1 + m (a factor below zero is kept: the exact product). PM adds β s(t) to the phase of the row's " +
        "carrier, FM the integral of the deviation Δf s(t); a sine then makes lines J_n(β) at f_c + n f_m, β = " +
        "Δf/f_m for FM. PM and FM need a carrier: a tone, a wave (then played from its harmonics) or a table played " +
        "as one cycle. A wave under AM is played from its harmonics too, those below 0.45 fs less the modulating " +
        "signal's highest line, so that no sideband folds back. The level set stays the carrier's, and the lock-in's " +
        "and the preview's references stay the unmodulated carrier's. A change fades in over the engine's ramp; FM " +
        "by the row's own oscillator over at least one of its periods, at most 10 s. A row the Sweeps page's sweep " +
        "borrows plays unmodulated while the sweep runs.";
    const SOURCE_ABOUT = "Own oscillator: a sine, triangle, square or sawtooth at its frequency, with its phase at " +
        "output frame 0, as a tone's phase is; 0° is its rising zero crossing (the square's rising edge), and the " +
        "preview can trigger on it. Its lines are kept below 0.45 fs − f_c, fs being the output's rate and f_c the " +
        "carrier, so that the products stay below 0.45 fs; for AM of a wave or a table played as one cycle, a " +
        "triangle, square or sawtooth keeps half of 0.45 fs and the wave the other half. Another row: what that " +
        "row plays, after its filter and its own modulation, in full scale, so that the depth or deviation is per " +
        "FS; a row cannot take itself, and rows cannot take one another in a loop. An input: an input channel " +
        "through the pass-through, Filtered (after the Filters page's filter) or Raw, late by the pass-through's " +
        "offset.";
    const BAND_ABOUT = "The highest frequency in the other row's or the input's signal, as you know it. A wave, or a " +
        "table played as one cycle, in this row then keeps its harmonics above the fundamental below 0.45 fs less " +
        "this band, so that the sidebands stay below 0.45 fs and nothing folds back about fs/2. Left empty, half of " +
        "0.45 fs is taken, and the wave keeps the other half. Lines of the signal above the band fold back. A tone " +
        "in this row needs no room and is played as it is.";
    const DEPTH_ABOUT = "AM: the depth m in %, or the level of each sideband of a sine in dBc, 20 log10(m/2). PM: " +
        "the peak deviation in rad or degrees. FM: the peak deviation Δf in Hz, or in % of the carrier, as wow and " +
        "flutter is quoted; the index Δf/f_m shows below it for the row's own oscillator. With another row or an " +
        "input as the signal, per FS of that signal. The page warns, under the parts, when the row's peak as its " +
        "level gives it (before its filter) times the largest amplitude factor, 1 + m S (or m S with the carrier " +
        "suppressed), passes full scale, where the level limit clips the output; S is the modulating signal's " +
        "peak: 1 for a sine, the band-limited shape's own peak for a triangle, square or sawtooth of few harmonics " +
        "(a square of one harmonic is 4/π), the other row's peak, or 1 FS for an input. A row of noise, an input's " +
        "row and a file have no peak the page knows, and are not checked.";

    let sendFn = () => {}, state = null, slot = null, ctx = null, lastAnchor = null;
    const parts = {};  // the fields of each part ("am", "angle")

    function node(tag, props, parent) {
        const e = document.createElement(tag);
        for (const [k, v] of Object.entries(props || {})) e[k] = v;
        if (parent) parent.append(e);
        return e;
    }
    // A number with at most 4 significant digits, without trailing zeros.
    const fmt = v => (Number.isFinite(v) ? String(Number(v.toPrecision(4))) : "");

    // An information icon and its bubble (Section 9.3), given their behaviour by header.js.
    function infoIcon(id, text, parent) {
        const b = node("button", {type: "button", className: "info", id: id + "-i", textContent: "\uE946"}, parent);
        b.dataset.info = id;
        b.setAttribute("aria-label", "Information");
        const p = node("span", {className: "info-pop", id, textContent: text}, parent);
        p.setAttribute("popover", "manual");
        return b;
    }
    function select(id, options) {
        const s = node("select", {id});
        for (const [v, t] of options) s.add(new Option(t, v));
        return s;
    }
    // A label and its control in the form's grid, hidden together.
    function field(form, id, label, control, about) {
        const l = node("label", {htmlFor: id, textContent: label}, form);
        if (about) infoIcon(`${id}-about`, about, l);
        form.append(control);
        return {label: l, control, show(on) { l.hidden = control.hidden = !on; }};
    }

    // ---- the dialog -------------------------------------------------------------------------------------------------
    const dlg = node("dialog", {id: "gm-dialog", className: "floating gm-dialog"});
    dlg.setAttribute("aria-labelledby", "gm-title");
    const head = node("h2", {}, dlg);
    // the title takes the focus when the dialog opens (autofocus), not the information icon beside it, whose bubble
    // header.js shows on focus
    const titleEl = node("span", {id: "gm-title", textContent: "Modulation", tabIndex: -1, autofocus: true}, head);
    infoIcon("gm-about", ABOUT, head);

    const UNITS = {am: [["pct", "%"], ["dbc", "dBc, each sideband"]], pm: [["rad", "rad"], ["deg", "degrees"]],
                   fm: [["hz", "Hz"], ["pct", "% of the carrier"]]};

    function makePart(key, legend, types) {
        const fs = node("fieldset", {className: "gm-part", id: `gm-${key}`}, dlg);
        node("legend", {textContent: legend}, fs);
        const form = node("div", {className: "form gm-form"}, fs);
        const p = {key};
        p.type = field(form, `gm-${key}-type`, "Type", select(`gm-${key}-type`, types)).control;
        p.source = field(form, `gm-${key}-src`, "Modulating signal",
                         select(`gm-${key}-src`, [["own", "Own oscillator"], ["row", "Another row"], ["input", "An input"]]),
                         key === "am" ? SOURCE_ABOUT : "").control;
        p.shapeF = field(form, `gm-${key}-shape`, "Shape", select(`gm-${key}-shape`, [["sine", "Sine"],
            ["triangle", "Triangle"], ["square", "Square"], ["sawtooth", "Sawtooth"]]));
        p.freqF = field(form, `gm-${key}-freq`, "Frequency (Hz)",
                        node("input", {id: `gm-${key}-freq`, type: "number", min: "0", step: "any", value: "10"}));
        p.phaseF = field(form, `gm-${key}-phase`, "Phase (degrees)",
                         node("input", {id: `gm-${key}-phase`, type: "number", step: "any", value: "0"}));
        p.rowF = field(form, `gm-${key}-row`, "Row", select(`gm-${key}-row`, []));
        p.inputF = field(form, `gm-${key}-input`, "Input", select(`gm-${key}-input`, [["1", "Input 1"]]));
        p.ringF = field(form, `gm-${key}-ring`, "Signal", select(`gm-${key}-ring`, [["filtered", "Filtered"], ["raw", "Raw"]]));
        // the band of another row or an input in the amplitude part, for which a wave makes room (framework_plan.md,
        // Section 129)
        if (key === "am") {
            p.bandF = field(form, `gm-${key}-band`, "Band (Hz)",
                            node("input", {id: `gm-${key}-band`, type: "number", min: "0", step: "any",
                                           placeholder: "half of 0.45 fs"}), BAND_ABOUT);
        }
        // the frequencies take the SI prefixes M, k, m, u and n (units.js; interfaces.md, Section 9.17)
        for (const f of [p.freqF, p.bandF]) if (f) f.control.dataset.siPrefix = "";
        const dl = node("label", {htmlFor: `gm-${key}-depth`, textContent: key === "am" ? "Depth" : "Deviation"}, form);
        if (key === "am") infoIcon("gm-depth-about", DEPTH_ABOUT, dl);
        const box = node("span", {className: "gm-depth"}, form);
        p.depth = node("input", {id: `gm-${key}-depth`, type: "number", min: "0", step: "any"}, box);
        p.unit = node("select", {id: `gm-${key}-unit`}, box);
        p.unit.setAttribute("aria-label", key === "am" ? "Unit of the depth" : "Unit of the deviation");
        // the angle part's line for the FM index, under the deviation: always there, empty when there is no index, so
        // that a change of type moves nothing
        if (key === "angle") {
            node("span", {}, form);
            p.index = node("span", {className: "small value gm-index", id: `gm-${key}-index`}, form);
        }
        return p;
    }
    parts.am = makePart("am", "Amplitude", [["off", "Off"], ["am", "AM"], ["dsb", "AM, carrier suppressed"]]);
    parts.angle = makePart("angle", "Angle", [["off", "Off"], ["pm", "PM"], ["fm", "FM"]]);
    const msgEl = node("p", {id: "gm-msg", className: "small msg-line"}, dlg);
    const warnEl = node("p", {id: "gm-warn", className: "small msg-line status-warning"}, dlg);
    const buttons = node("div", {className: "buttons dialog-buttons"}, dlg);
    const applyBtn = node("button", {type: "button", id: "gm-apply", textContent: "Apply"}, buttons);
    const offBtn = node("button", {type: "button", id: "gm-off", textContent: "Off"}, buttons);
    const closeBtn = node("button", {type: "button", id: "gm-close", textContent: "Close"}, buttons);
    document.body.append(dlg);

    // ---- units --------------------------------------------------------------------------------------------------------
    const unitsOf = kind => UNITS[kind === "dsb" || kind === "am" ? "am" : kind === "fm" ? "fm" : "pm"];
    // The depth as the message carries it (m, rad or Hz) from the value shown in a unit, and back; fc the carrier.
    function toBase(kind, unit, v, fc) {
        if (kind === "am" || kind === "dsb") return unit === "dbc" ? 2 * Math.pow(10, v / 20) : v / 100;
        if (kind === "pm") return unit === "deg" ? v * Math.PI / 180 : v;
        if (kind === "fm") return unit === "pct" ? v / 100 * fc : v;
        return v;
    }
    function fromBase(kind, unit, v, fc) {
        if (kind === "am" || kind === "dsb") return unit === "dbc" ? (v > 0 ? 20 * Math.log10(v / 2) : -Infinity) : v * 100;
        if (kind === "pm") return unit === "deg" ? v * 180 / Math.PI : v;
        if (kind === "fm") return unit === "pct" ? (fc > 0 ? v / fc * 100 : NaN) : v;
        return v;
    }
    // The depth's field, written from a value in the message's unit (m, rad or Hz) and shown in the unit chosen to four
    // significant digits; read back as that value while its text is still the one written and the quantity the same
    // (AM with or without its carrier, PM, FM), so that a change of unit, or Apply without a new value, never moves the
    // depth by the rounding of its text.
    const family = kind => (kind === "dsb" ? "am" : kind);
    function writeDepth(p, base) {
        const fc = ctx ? ctx.carrier(slot) : 0, text = fmt(fromBase(p.type.value, p.unit.value, base, fc));
        p.depth.value = text;
        Object.assign(p.depth.dataset, {base: String(base), text, family: family(p.type.value)});
    }
    function readDepth(p, unit = p.unit.value) {
        const d = p.depth.dataset, kind = p.type.value;
        if (d.text === p.depth.value && d.family === family(kind) && d.base !== undefined) return Number(d.base);
        return toBase(kind, unit, parseFloat(p.depth.value), ctx ? ctx.carrier(slot) : 0);
    }

    // ---- the modulating signal's peak (the warning; DEPTH_ABOUT) ---------------------------------------------------------
    // s(x) = sum b_k sin(2 pi k x), the shapes as the engine's series (engine/src/gen_mod.cpp, series_coef).
    function coef(shape, k) {
        if (shape === "triangle") return k % 2 === 0 ? 0 : (((k - 1) / 2) % 2 === 0 ? 8 : -8) / (Math.PI * Math.PI * k * k);
        if (shape === "square") return k % 2 === 0 ? 0 : 4 / (Math.PI * k);
        if (shape === "sawtooth") return (k % 2 === 1 ? 2 : -2) / (Math.PI * k);
        return k === 1 ? 1 : 0;
    }
    // The peak of the own oscillator as played: the sine 1; a shape of K = floor(band / f_m) harmonics, below 32 the
    // series cut after K (its peak sampled at 64 K + 256 points of a period), from 32 the stretched edge kernel, whose
    // overshoot is negligible (1). band = 0.45 fs - f_c with a carrier, else 0.45 fs (as the gateway sends it).
    const peakCache = new Map();
    function shapePeak(shape, freq, fs, fc) {
        if (shape === "sine" || !(freq > 0) || !(fs > 0)) return 1;
        const band = fc > 0 ? Math.max(0.45 * fs - fc, 1) : 0.45 * fs;
        const K = Math.max(1, Math.floor(band / freq));
        if (K >= 32) return 1;
        const key = `${shape}:${K}`;
        if (peakCache.has(key)) return peakCache.get(key);
        const M = 64 * K + 256;
        let top = 0;
        for (let j = 0; j < M; j++) {
            let v = 0;
            for (let k = 1; k <= K; k++) v += coef(shape, k) * Math.sin(2 * Math.PI * k * j / M);
            top = Math.max(top, Math.abs(v));
        }
        peakCache.set(key, top);
        return top;
    }
    // The largest amplitude factor of a row's AM part (1 when it has none), the modulating signal's peak S from the
    // own oscillator, the other row's peak (ctx.peak; 1 FS when unknown) or 1 FS for an input.
    function amFactor(s, p) {
        if (!p || (p.type !== "am" && p.type !== "dsb")) return 1;
        const fs = ctx ? ctx.rate() : 48000, fc = ctx ? ctx.carrier(s) : 0;
        let S = 1;
        if (p.source === "own") S = shapePeak(p.shape, p.freq, fs, fc);
        else if (p.source === "row" && ctx) { const q = ctx.peak(p.row); S = q > 0 ? q : 1; }
        return p.type === "am" ? 1 + p.depth * S : p.depth * S;
    }
    // The page's warning for a row's setting: its modulated peak past full scale, or "".
    function peakWarning(s, m) {
        if (!m || !ctx || m.held_by_sweep) return "";
        const P = ctx.peak(s), A = amFactor(s, m.am);
        if (!(P > 0) || !(P * A > 1)) return "";
        return `the modulated peak, ${fmt(P * A)} FS (${fmt(20 * Math.log10(P * A))} dBFS), passes full scale: ` +
            "the level limit clips it";
    }

    // ---- what a row shows ---------------------------------------------------------------------------------------------
    const setting = s => (state && state.generator && state.generator.modulation ? state.generator.modulation[s] : null) || null;
    const on = p => !!p && !!p.type && p.type !== "off";
    // A part in a few words: "AM 30 % · sine 10 Hz", "FM ±50 Hz · sine 5 Hz", "PM 1 rad/FS · Source 2".
    function partText(p, nameOf) {
        if (!on(p)) return "";
        const perFs = p.source === "own" ? "" : "/FS";
        const what = p.type === "am" ? `AM ${fmt(p.depth * 100)} %${perFs}` : p.type === "dsb" ?
            `AM-SC ${fmt(p.depth * 100)} %${perFs}` : p.type === "pm" ? `PM ${fmt(p.depth)} rad${perFs}` :
            `FM ±${fmt(p.depth)} Hz${perFs}`;
        const from = p.source === "own" ? `${p.shape} ${fmt(p.freq)} Hz` : p.source === "row" ?
            (nameOf ? nameOf(p.row) : p.row) : `Input ${p.input}${p.ring === "raw" ? ", raw" : ""}`;
        return `${what} · ${from}`;
    }
    // The FM index of the own oscillator, Δf / f_m, or "".
    const indexText = p => (on(p) && p.type === "fm" && p.source === "own" && p.freq > 0 ? `index ${fmt(p.depth / p.freq)}` : "");
    // A row's warnings: the gateway's (the band rule's, or a part that does nothing) and the page's (the peak).
    function warnings(s) {
        const m = setting(s);
        if (!m) return [];
        return [m.warning || "", peakWarning(s, m)].filter(Boolean);
    }
    // A row's modulation box: two lines, each {text, cls} with cls "none" (dimmed), "status-warning" or "", and a title
    // with every part in full. A row with both parts shows one on each line; with one part, the second line gives the
    // FM index, or that the setting is not in the engine (no output stream, or refused for this output) or is off
    // while the Sweeps page's sweep borrows the row. Any warning colours both lines.
    function box(s, nameOf) {
        const m = setting(s);
        if (!m || (!on(m.am) && !on(m.angle)))
            return {lines: [{text: "No modulation", cls: "none"}, {text: "", cls: ""}], title: "No modulation"};
        const a = partText(m.am, nameOf), b = partText(m.angle, nameOf), w = warnings(s);
        let second = a && b ? b : indexText(m.angle);
        if (m.held_by_sweep) second = "Off while the sweep plays";
        else if (!m.in_engine) second = "Not in the engine";
        const cls = w.length || m.held_by_sweep || !m.in_engine ? "status-warning" : "";
        const title = [a, b && `${b}${indexText(m.angle) ? ` (${indexText(m.angle)})` : ""}`].filter(Boolean).join("; ") +
            (m.held_by_sweep ? ". Off while the Sweeps page's sweep plays in this row" : "") +
            (!m.held_by_sweep && !m.in_engine ? ". Not in the engine" : "") + w.map(x => `. ${x}`).join("");
        return {lines: [{text: a || b, cls}, {text: second, cls}], title};
    }

    // ---- the form -----------------------------------------------------------------------------------------------------
    function showFields(p) {
        const kind = p.type.value, active = kind !== "off", src = p.source.value;
        p.source.disabled = !active;
        p.shapeF.show(active && src === "own");
        p.freqF.show(active && src === "own");
        p.phaseF.show(active && src === "own");
        p.rowF.show(active && src === "row");
        p.inputF.show(active && src === "input");
        p.ringF.show(active && src === "input");
        if (p.bandF) p.bandF.show(active && src !== "own");
        p.depth.disabled = p.unit.disabled = !active;
        const list = unitsOf(kind), want = list.map(u => u[0]).join(",");
        if (p.unit.dataset.units !== want) {
            const keep = p.unit.value;
            p.unit.innerHTML = "";
            for (const [v, t] of list) p.unit.add(new Option(t, v));
            if (list.some(u => u[0] === keep)) p.unit.value = keep;
            p.unit.dataset.units = want;
        }
        p.unit.dataset.prev = p.unit.value;
        if (!p.index) return;
        const dev = kind === "fm" ? readDepth(p) : NaN, fm = parseFloat(p.freqF.control.value);
        setText(p.index, kind === "fm" && src === "own" && fm > 0 && Number.isFinite(dev) ? `index Δf/f_m ${fmt(dev / fm)}` : "");
    }
    function fillLists(p, row, input) {
        const sel = p.rowF.control, list = ctx ? ctx.rows().filter(r => r.slot !== slot) : [];
        sel.innerHTML = "";
        for (const r of list) sel.add(new Option(r.name, r.slot));
        if (list.some(r => r.slot === row)) sel.value = row;
        // the active inputs (framework_plan.md, Section 145.12), the one in use kept and marked when it is not one
        const isel = p.inputF.control, n = Math.max(1, ctx ? ctx.inputs() : 1, Number(input) || 1);
        const act = globalThis.ScmSettings?.activeInputs ? ScmSettings.activeInputs(ctx ? ctx.inputs() : 1) : null;
        const want = Number(input) || 1;
        isel.innerHTML = "";
        for (let k = 1; k <= n; k++) {
            const on = !act || act.includes(k);
            if (on || k === want) isel.add(new Option(`Input ${k}${on ? "" : " (not active)"}`, String(k)));
        }
        isel.value = String(want);
    }
    function fill(p, v) {
        p.type.value = on(v) ? v.type : "off";
        p.source.value = v && v.source ? v.source : "own";
        p.shapeF.control.value = v && v.shape ? v.shape : "sine";
        // the frequency and the phase exactly as set: a rounded text, fmt's four digits, would be sent back by
        // Apply (10 007 Hz as 10 010 Hz)
        p.freqF.control.value = v && v.freq > 0 ? String(v.freq) : (p.key === "am" ? "10" : "5");
        p.phaseF.control.value = v && Number.isFinite(v.phase_deg) ? String(v.phase_deg) : "0";
        fillLists(p, v ? v.row : "", v ? v.input : 1);
        p.ringF.control.value = v && v.ring === "raw" ? "raw" : "filtered";
        if (p.bandF) p.bandF.control.value = v && v.band_hz > 0 ? String(v.band_hz) : "";  // exact, as stated
        p.unit.dataset.units = "";
        showFields(p);
        if (on(v)) writeDepth(p, v.depth);
        else {
            p.depth.value = p.key === "am" ? "30" : "1";
            p.depth.dataset.text = "";  // typed, as it were: read in the unit shown
        }
        showFields(p);
    }
    // A part from its fields, as the message carries it; null, with the reason added to why, for a field that is not a
    // number.
    function read(p, why) {
        const kind = p.type.value;
        if (kind === "off") return {type: "off"};
        const fc = ctx ? ctx.carrier(slot) : 0, v = readDepth(p);
        const what = p.key === "am" ? "Depth" : "Deviation";
        if (kind === "fm" && p.unit.value === "pct" && !(fc > 0)) { why.push(`${what} in % needs a carrier`); return null; }
        if (!Number.isFinite(v)) { why.push(`${what}: not a number`); return null; }
        const out = {type: kind, source: p.source.value, depth: v};
        if (out.source === "own") {
            const f = parseFloat(p.freqF.control.value), ph = parseFloat(p.phaseF.control.value);
            if (!(f > 0)) { why.push("Frequency: a number above 0"); return null; }
            Object.assign(out, {shape: p.shapeF.control.value, freq: f, phase_deg: Number.isFinite(ph) ? ph : 0});
        } else if (out.source === "row") {
            if (!p.rowF.control.value) { why.push("Row: no other row to take"); return null; }
            out.row = p.rowF.control.value;
        } else {
            Object.assign(out, {input: parseInt(p.inputF.control.value, 10) || 1, ring: p.ringF.control.value});
        }
        if (p.bandF && out.source !== "own") {  // empty: not stated
            const t = p.bandF.control.value.trim(), b = Number(t);
            if (t !== "" && !(b >= 0)) { why.push("Band: a number 0 or more, or empty"); return null; }
            if (t !== "") out.band_hz = b;
        }
        return out;
    }
    function message() {
        const why = [], am = read(parts.am, why), angle = read(parts.angle, why);
        return why.length ? {why: why.join("; ")} : {msg: {type: "genmod", slot, am, angle}};
    }

    // The reply when it answers this page's own request (replies.js; interfaces.md, Section 8.3): a refusal in the
    // error colour, a reservation ("kept; ...") in the caution colour; a plain confirmation ("set", "off", "sent: ...")
    // is not shown (ui_audit.md, GEN-19).
    let note = "";  // the page's own refusal (a field that is not a number), until Apply or Off again
    const replyKind = t => !t ? null : /^refused|^not /.test(t) ? "error" : /^kept;|^off while/.test(t) ? "warning" : null;
    function showLines() {
        if (slot === null) return;
        const g = state && state.generator ? state.generator : {};
        const said = g.modulation_messages && g.modulation_messages[slot] ? g.modulation_messages[slot] : "";
        const mine = said && typeof ScmReplies === "object" ? ScmReplies.mine(state, `generator.modulation_messages.${slot}`) : !!said;
        const kind = mine ? replyKind(said) : null;
        const text = note || (kind ? said : "");
        setText(msgEl, text);
        msgEl.title = text;
        msgEl.className = "small msg-line" + (note || kind === "error" ? " status-error" : kind === "warning" ? " status-warning" : "");
        const w = warnings(slot).join("; ");
        setText(warnEl, w);
        warnEl.title = w;
    }

    for (const p of [parts.am, parts.angle]) {
        p.unit.addEventListener("change", () => {  // the value shown follows its unit
            const base = readDepth(p, p.unit.dataset.prev);
            if (Number.isFinite(base)) writeDepth(p, base);
            showFields(p);
        });
        for (const e of [p.type, p.source, p.depth, p.freqF.control]) e.addEventListener("change", () => showFields(p));
    }
    applyBtn.addEventListener("click", () => {
        const r = message();
        note = r.why ? `Not sent: ${r.why}` : "";
        if (r.msg) sendFn(r.msg);
        showLines();
    });
    offBtn.addEventListener("click", () => {
        note = "";
        sendFn({type: "genmod", slot, action: "off"});
        showLines();
    });
    function close() {
        if (dlg.open) dlg.close();
    }
    closeBtn.addEventListener("click", close);
    // Escape shuts the dialog, also when the focus has gone back to the page, but first an information bubble that is
    // open (header.js closes that). The page's own Escape, which shuts its dialogs, does not act on the same key press.
    document.addEventListener("keydown", e => {
        if (e.key !== "Escape" || e.defaultPrevented || !dlg.open) return;
        let bubble = false;
        try { bubble = !!document.querySelector(".info-pop:popover-open"); } catch (_) { bubble = false; }
        if (!bubble) close();
        e.preventDefault();
    });

    // ---- placing ----------------------------------------------------------------------------------------------------
    // Below the page's header, so that it never covers Stop output there.
    function topLimit() {
        const hd = typeof document.querySelector === "function" ? document.querySelector("header") : null;
        return hd && hd.getBoundingClientRect ? Math.round(hd.getBoundingClientRect().bottom) + 8 : 8;
    }
    // Beside the box it was opened from (to its right, else to its left), unless that covers another open dialog: then
    // to the right of that dialog, to its left, or at either edge of the window, the first of these that covers none;
    // where none is free, the one that covers the least (as the filter editor, genfilter.js).
    function place(anchor) {
        if (anchor !== undefined) lastAnchor = anchor;
        const W = window.innerWidth || 1280, H = window.innerHeight || 800, top0 = topLimit();
        const w = dlg.getBoundingClientRect().width, h = dlg.getBoundingClientRect().height;
        const r = lastAnchor && lastAnchor.getBoundingClientRect ? lastAnchor.getBoundingClientRect() : null;
        let first = r ? r.right + 12 : (W - w) / 2;
        if (first + w > W - 8) first = r ? r.left - w - 12 : W - w - 8;
        const clamp = x => Math.round(Math.max(8, Math.min(x, W - w - 8)));
        let shown = [];
        try { shown = Array.from(document.querySelectorAll("dialog[open]")); } catch (_) { shown = []; }
        const obs = shown.filter(d => d !== dlg && typeof d.getBoundingClientRect === "function")
            .map(d => d.getBoundingClientRect()).filter(o => o.right > o.left);
        const covered = x => obs.reduce((s, o) => s + Math.max(0, Math.min(x + w, o.right) - Math.max(x, o.left)), 0);
        const tries = [first, ...obs.flatMap(o => [o.right + 12, o.left - w - 12]), 8, W - w - 8].map(clamp);
        const free = tries.find(x => covered(x) === 0);
        dlg.style.left = (free !== undefined ? free : tries.reduce((b, x) => (covered(x) < covered(b) ? x : b))) + "px";
        dlg.style.top = Math.round(Math.max(top0, Math.min(r ? r.top : top0, H - h - 8))) + "px";
    }

    // The dialog for slot s ("tone0" to "tone3", "source0" to "source7"), titled with the page's name for it, its fields
    // from the row's setting. PM and FM are offered only on a row with a carrier (ctx.carrier above 0).
    function open(s, name, anchor) {
        slot = s;
        note = "";
        setText(titleEl, `Modulation: ${name}`);
        const m = setting(s), carrier = ctx ? ctx.carrier(s) > 0 : true;
        fill(parts.am, m ? m.am : null);
        fill(parts.angle, m ? m.angle : null);
        for (const o of parts.angle.type.options) o.disabled = o.value !== "off" && !carrier;
        parts.angle.type.title = carrier ? "" : "PM and FM need a carrier: a tone, a wave or a table played as one cycle";
        showLines();
        if (!dlg.open) dlg.show();
        place(anchor || null);
        if (typeof GenFilter === "object" && GenFilter.avoidDialogs) GenFilter.avoidDialogs();
    }

    return {
        // c.send(message); c.rows() the rows shown that can modulate, [{slot, name}]; c.inputs() the input stream's
        // channels; c.carrier(slot) the row's carrier frequency in Hz (0: none); c.rate() the output's rate; c.peak(slot)
        // the row's peak in FS as its level gives it (null: not known, a noise)
        init(c) {
            if (c && c.send) sendFn = c.send;
            ctx = c || null;
        },
        update(m) {
            state = m;
            if (dlg.open) showLines();
        },
        open, close, box, warnings,
        isOpen: () => dlg.open,
        openSlot: () => (dlg.open ? slot : null),
        // placed again beside the box it was opened from, clear of the page's dialogs open now
        avoidDialogs: () => { if (dlg.open) place(); },
        dialog: dlg,
        // for the checks
        partText, toBase, fromBase, shapePeak, amFactor, message, parts,
    };
})();
