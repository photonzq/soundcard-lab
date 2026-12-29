"use strict";
// Physical units on the pages (notes/framework/interfaces.md, Section 22.6; framework_plan.md, Eqs. 75, 76 and 79).
// Every page shows full-scale units until the user picks physical ones on that page; the choice is kept per page in
// the browser. A page offers only what the calibration in force allows: volts (with levels in dBV or dBu) where a
// channel has its factor K in V/FS, sound pressure (dB SPL and Pa) where an input has L_FS, the level in dB SPL of a
// full-scale sine. A channel without what the choice needs stays in full scale, and says so in its unit.
//
// A page loads this script after plot.js, calls CalUnits.attach(select, {kinds, warn}) once,
// CalUnits.update(stateMessage) with every state message, and CalUnits.onChange(redraw). The conversions:
//   a level in dBFS, a full-scale sine reading 0 dBFS:  L = L_dBFS + offset(ch)
//       dBV: 20 log10(K / sqrt 2)    dBu: that + 2.2185 dB    dB SPL: L_FS
//   a value in FS (a sample, an rms, an amplitude):    v = x * factor(ch)
//       V: K                          Pa: sqrt 2 p0 10^(L_FS / 20), p0 = 20 uPa
//   a density in FS/sqrt(Hz) scales as a value; in dB re 1 FS^2/Hz it takes 20 log10(factor).
// Both read the input's entry for kind "input" and the output's for kind "output" (an output has no dB SPL).

// Display only. Callers keep samples, limits, cursor positions and commands in their original units.
const Engineering = (() => {
    const prefixes = [[1e12, "T"], [1e9, "G"], [1e6, "M"], [1e3, "k"], [1, ""], [1e-3, "m"],
                      [1e-6, "µ"], [1e-9, "n"], [1e-12, "p"], [1e-15, "f"]];
    function prefixFor(mag, lastScale) {
        if (!(mag > 0) || !Number.isFinite(mag)) return [1, ""];
        const last = lastScale && prefixes.find(([s]) => s === lastScale);
        if (last && mag >= 0.9 * lastScale && mag < 999.5 * lastScale) return last;
        return prefixes.find(([s]) => mag >= s * 0.9995) || prefixes.at(-1);
    }

    // Account for fractional steps such as 0.25 and 0.0025, including binary rounding of the step.
    function tick(value, step) {
        if (!(step > 0) || !Number.isFinite(step)) return String(value);
        let d = Math.max(0, -Math.floor(Math.log10(step) + 1e-9));
        for (let i = 0; i < 6; ++i) {
            const n = step * 10 ** d;
            if (Math.abs(n - Math.round(n)) < 1e-8) break;
            ++d;
        }
        const text = value.toFixed(Math.min(100, d));
        return Number(text) === 0 ? text.replace(/^-/, "") : text;
    }

    function time(seconds) {
        const [scale, pre] = prefixFor(Math.min(1, Math.abs(seconds)));
        return {scale, unit: pre + "s"};
    }

    function frequency(hz, digits = 4, padded = false) {
        if (!Number.isFinite(hz)) return "-";
        const scale = Math.abs(hz) >= 1000 ? 1000 : 1;
        const value = (hz / scale).toPrecision(digits);
        return (padded ? value : Number(value)) + (scale === 1 ? " Hz" : " kHz");
    }
    function frequencyDecimals(spacing) {
        return spacing > 0 ? Math.min(12, Math.max(1, Math.ceil(-Math.log10(spacing)))) : 1;
    }

    function cursorFrequency(hz, spacing) {
        return Number.isFinite(hz) ? hz.toFixed(frequencyDecimals(spacing)) + " Hz" : "-";
    }

    function spacingAt(values, i) {
        const delta = j => Math.abs(values[i] - values[j]) || Infinity;
        return Math.min(delta(i - 1), delta(i + 1));
    }
    return {prefixes, prefixFor, tick, time, frequency, frequencyDecimals, cursorFrequency, spacingAt};
})();

const CalUnits = (() => {
    const P0 = 20e-6;  // Pa, 0 dB SPL
    const DBU = -20 * Math.log10(Math.sqrt(0.6));  // dBu - dBV: 0 dBu is sqrt(0.6) V = 0.7746 V, so +2.2185 dB
    const SYSTEMS = {
        fs: {label: "Full scale (dBFS, FS)", level: "dBFS", linear: "FS"},
        dbv: {label: "Volts (dBV, V)", level: "dBV", linear: "V"},
        dbu: {label: "Volts (dBu, V)", level: "dBu", linear: "V"},
        spl: {label: "Pascals (dB SPL, Pa)", level: "dB SPL", linear: "Pa"},
    };
    let cal = null;  // the state message's `calibration`
    let wanted = "fs";  // the page's choice, kept even while the calibration in force does not allow it
    let kinds = ["input"];
    let select = null, warn = null, warnReserved = false, storeKey = null, lastOffered = "";
    const listeners = [];

    function entry(kind, ch) {
        const list = cal ? (kind === "output" ? cal.outputs : cal.inputs) : null;
        return list ? list.find(e => e.channel === ch) || null : null;
    }
    const kOf = (kind, ch) => entry(kind, ch)?.k_v_per_fs ?? null;
    const lfsOf = ch => entry("input", ch)?.fs_spl_db ?? null;

    // The systems the calibration in force allows for the page's kinds of channel.
    function offered() {
        const out = ["fs"];
        if (!cal) return out;
        const anyK = kinds.some(kind => (kind === "output" ? cal.outputs : cal.inputs).some(e => e.k_v_per_fs));
        if (anyK) out.push("dbv", "dbu");
        if (kinds.includes("input") && cal.inputs.some(e => e.fs_spl_db != null)) out.push("spl");
        return out;
    }

    function system() {
        return offered().includes(wanted) ? wanted : "fs";
    }

    // FS -> V or Pa for one channel, or null when the channel cannot be converted in the system (it stays in FS).
    function factor(ch, kind = "input", sys = system()) {
        if (sys === "fs") return 1;
        if (sys === "spl") {
            if (kind === "output") return null;
            const l = lfsOf(ch);
            return l == null ? null : Math.SQRT2 * P0 * 10 ** (l / 20);
        }
        return kOf(kind, ch) || null;  // a factor of 0 (a damaged file) converts nothing, as offset() says
    }

    // The dB added to a level in dBFS (a full-scale sine at 0 dBFS), or null when the channel cannot be converted.
    function offset(ch, kind = "input", sys = system()) {
        if (sys === "fs") return 0;
        if (sys === "spl") return kind === "output" ? null : lfsOf(ch);
        const k = kOf(kind, ch);
        if (!k) return null;
        return 20 * Math.log10(k / Math.SQRT2) + (sys === "dbu" ? DBU : 0);
    }

    // The units a channel's values are in: the system's where it converts, full scale where it does not.
    function levelUnit(ch, kind = "input", sys = system()) {
        return offset(ch, kind, sys) == null ? "dBFS" : SYSTEMS[sys].level;
    }

    function linearUnit(ch, kind = "input", sys = system()) {
        return factor(ch, kind, sys) == null ? "FS" : SYSTEMS[sys].linear;
    }

    // One unit for several channels when they share it, otherwise null (the page then names each channel's unit).
    function common(fn, chans, kind = "input") {
        const u = new Set(chans.map(c => fn(c, kind)));
        return u.size === 1 ? [...u][0] : null;
    }

    // The level offset and unit of an output tone's level, for the generator's fields: dBFS (peak, a full-scale sine
    // at 0) to dBV or dBu at the connector, and back with dbfsFromLevel; Vrms(a) = K a / sqrt 2 (Eq. 75).
    const dbfsFromLevel = (level, ch, kind = "output", sys = system()) => {
        const o = offset(ch, kind, sys);
        return o == null ? null : level - o;
    };

    // The volume warning for the kinds of channel the page converts, or "": the gateway sends each direction apart
    // (volume_input_ok, volume_input_message, volume_output_ok, volume_output_message), so that a page converting only
    // inputs does not warn of the output's volume, nor one converting only outputs of the input's; both differing on a
    // page with both kinds gives the gateway's text of both (volume_message). From a gateway without the parts, the
    // text of both whatever the kinds.
    function volumeWarning() {
        if (!cal) return "";
        if (!kinds.every(kind => typeof cal[`volume_${kind}_ok`] === "boolean"))
            return cal.volume_ok === false ? cal.volume_message || "" : "";
        const off = kinds.filter(kind => cal[`volume_${kind}_ok`] === false);
        if (off.length > 1) return cal.volume_message || off.map(kind => cal[`volume_${kind}_message`]).join("; ");
        return off.length ? cal[`volume_${off[0]}_message`] || "" : "";
    }

    function render() {
        const off = offered();
        const sys = system();
        if (select) {
            const sig = off.join(",");
            if (sig !== lastOffered) {
                select.replaceChildren(...off.map(s => new Option(SYSTEMS[s].label, s)));
                lastOffered = sig;
            }
            // written only when changed: render runs at every state, about twice a second on every page
            if (select.value !== sys) select.value = sys;
            let title = off.length > 1 ? `Calibration ${cal?.name || "(unsaved)"}` :
                "No calibration with factors yet (the Calibration page)";
            if (wanted !== sys) title += `; ${SYSTEMS[wanted].label} needs a calibration that has it`;
            if (select.title !== title) select.title = title;
        }
        if (warn) {
            const text = sys !== "fs" ? volumeWarning() : "";
            const t = text ? text + "." : "";
            if (warnReserved) { if (warn.title !== t) warn.title = t; }  // a reserved line keeps its room, cut with ellipsis
            else if (warn.hidden !== !text) warn.hidden = !text;
            if (warn.textContent !== t) warn.textContent = t;
        }
    }

    // select: a <select> the page provides; opts.kinds: ["input"], ["output"] or both; opts.warn: the page's reserved
    // line for the volume warning (one line, cut with ellipsis, the full text in its title), which keeps its room while
    // empty, so that the warning moves nothing. Without opts.warn a warning span goes after the list and shows only
    // while there is a warning.
    // The list's width, fixed in em so that it does not change when "Pascals (dB SPL, Pa)" is offered or goes
    // (ui_audit.md, SHR-4): 11 em at the list's own type size holds that longest option (8.57 em of text in Segoe UI
    // and Selawik) with the list's arrow and padding (about 1.9 em) in a font up to about 6 % wider (Noto Sans). In a
    // form's column narrower than that (the .form grids' 150 px) the column decides (max-width); every option fits
    // there since the shorter names (ui_fixes/select_fit.py measures them).
    const LIST_WIDTH = "11em";
    function attach(sel, opts = {}) {
        select = sel;
        if (sel.style) {
            sel.style.width = LIST_WIDTH;
            sel.style.maxWidth = "100%";
        }
        kinds = opts.kinds || ["input"];
        storeKey = "scm-ui:" + (location.pathname.replace(/\/+$/, "") || "/") + ":units";
        try { wanted = localStorage.getItem(storeKey) || "fs"; } catch (e) { wanted = "fs"; }
        if (!SYSTEMS[wanted]) wanted = "fs";
        warnReserved = !!opts.warn;
        if (warnReserved) {
            warn = opts.warn;
            if (!/(^| )units-warning( |$)/.test(warn.className || ""))
                warn.className = ((warn.className || "") + " units-warning").trim();
        } else {
            warn = document.createElement("span");
            warn.className = "small status-warning units-warning";
            warn.hidden = true;
            sel.after(warn);
        }
        warn.setAttribute("role", "status");
        sel.addEventListener("change", () => {
            wanted = sel.value;
            try { localStorage.setItem(storeKey, wanted); } catch (e) { /* private mode: not kept */ }
            render();
            lastKey = null;  // the next state compares with the units chosen now
            listeners.forEach(fn => fn());
        });
        render();
    }

    // What the units depend on, kept from the last state (or the user's last choice) rather than made twice at every
    // state: the listeners run when it changed.
    let lastKey = null;
    const unitsKey = () => JSON.stringify([system(), cal && cal.name, cal && cal.inputs, cal && cal.outputs]);
    function update(state) {
        if (lastKey === null) lastKey = unitsKey();
        cal = state?.calibration ?? cal;
        render();
        const key = unitsKey();
        if (key !== lastKey) listeners.forEach(fn => fn());
        lastKey = key;
    }

    function onChange(fn) { listeners.push(fn); }

    // SI prefixes for values in volts or pascals and their densities ("V", "V rms", "V/√Hz", "Pa", "Pa rms"): the
    // scale and the prefixed unit that put a magnitude in [1, 1000), as the Impedance page writes ohms. A unit without
    // prefixes (dB units, FS, ratios, Hz, °) keeps scale 1. Several values shown together (an axis, the channels of a
    // table row) take the prefix of the largest magnitude among them. A live readout passes the scale it showed last:
    // that scale is kept while the magnitude stays from 0.9 of it up to the next prefix, so that a value falling just
    // below a decade does not switch between mV and µV at every update; a value reaching the next prefix takes it at
    // once, so a number never shows four integer digits (a fixed-width box keeps its width).
    function prefix(mag, unit, lastScale) {
        // Only prefix known linear units. A squared density scales as the square of its amplitude unit.
        const squared = /^(V|Pa)²\/Hz$/.test(unit);
        if (!squared && !/^(V|Pa)(\/| |$)/.test(unit)) return {scale: 1, unit};
        const [s, pre] = Engineering.prefixFor(squared ? Math.sqrt(mag) : mag,
            squared ? Math.sqrt(lastScale) : lastScale);
        return {scale: squared ? s * s : s, unit: pre + unit};
    }

    // One value with its prefixed unit: {value, unit, scale}; null passes as null.
    function withPrefix(v, unit, lastScale) {
        const p = prefix(v === null || v === undefined ? NaN : Math.abs(v), unit, lastScale);
        return {value: v === null || v === undefined ? null : v / p.scale, unit: p.unit, scale: p.scale};
    }

    // For an export's or a label's note: the calibration's name and the system in effect.
    function describe() {
        const sys = system();
        const vol = volumeWarning().replace(/^The /, "the ");  // after a semicolon
        return sys === "fs" ? "full scale" : `${SYSTEMS[sys].label}, calibration ${cal?.name || "(unsaved)"}` +
            (vol ? `; ${vol}` : "");
    }

    return {P0, DBU, SYSTEMS, PREFIXES: Engineering.prefixes, prefix, withPrefix, attach, update, onChange, system, offered, factor, offset,
            levelUnit, linearUnit, common,
            dbfsFromLevel, describe, calibration: () => cal};
})();

// Level fields in dBFS that take only values at or under 0 (interfaces.md, Section 9.11; framework_plan.md, Section
// 124): a positive entry is taken as its negative, so that typing 20 sets -20 dBFS without the minus sign. A field
// opts in with the attribute data-negative-level, and counts only while its largest allowed value, its max, is 0 or
// less, so that a level shown in dBV or dBu whose top lies above 0 keeps a positive entry as typed. The sign is turned
// when the entry is committed, before the page reads it: on change, and on Enter, which some panels take as their Set
// before change fires. Both listen at the document in the capture phase, which runs before the field's own listeners.
// The field then shows the negative value, and an input event tells the page's listeners of the new text.
(() => {
    if (typeof document === "undefined" || typeof document.addEventListener !== "function") return;
    function turn(e) {
        const t = e && e.target;
        if (!t || t.tagName !== "INPUT" || t.type !== "number" || typeof t.hasAttribute !== "function" ||
            !t.hasAttribute("data-negative-level")) return;
        const top = parseFloat(t.max);
        if (!(Number.isFinite(top) && top <= 0)) return;
        if (t.value === "" || !(Number(t.value) > 0)) return;
        t.value = "-" + t.value;
        t.dispatchEvent(new Event("input", {bubbles: true}));
    }
    document.addEventListener("change", turn, true);
    document.addEventListener("keydown", e => { if (e && e.key === "Enter") turn(e); }, true);
})();

// SI prefixes typed into frequency, level, resistance, capacitance and inductance fields (interfaces.md, Section 9.17;
// framework_plan.md, Sections 174 and 174.7, Table 400). A number field that sets a frequency in Hz, a level in a linear
// unit (FS, V, W), a resistance, a capacitance or an inductance carries the attribute data-si-prefix. In it the keys M,
// k, m, u and n, in that case, multiply the number in the field by 1e6, 1e3, 1e-3, 1e-6 and 1e-9 at once: 1.5 then k
// shows 1500, 100 then m shows 0.1. Only these five, for now. A field whose unit carries a prefix of its own gives that
// unit's power of ten as the attribute's value, data-si-prefix="-12" for pF and "-9" for nH, so that the key's prefix
// is taken relative to it: 100 then n in a pF field shows 100000 (100 nF); an empty value is 0 (Hz, V, ohm). The field
// then holds a plain number, which the page commits, checks against its limits and sends as it does a typed one, on
// Enter or when the field loses focus; the conversion is the page's alone, and the engine's commands and the REST
// front end take plain numbers only. A pasted number with one of the prefixes after it ("1.5k", "2.2 u") replaces the
// field's text with its value; other pasted text is the browser's own paste.
const SiPrefix = (() => {
    const POWERS = {M: 6, k: 3, m: -3, u: -6, n: -9};
    const NUMBER = /^\s*([+-]?(?:\d+\.?\d*|\.\d+))(?:[eE]([+-]?\d+))?\s*$/;

    // The number in text with the prefix applied, in a field whose unit is 10^unit of the base unit (0 for Hz, V,
    // ohm; -12 for pF), or null for text that is not one number, a key that is not one of the five and a unit that is
    // not a whole number. The value is read from the decimal digits with the exponent shifted, so that 1.1 with m gives
    // 0.0011 and not 1.1 * 0.001 = 0.0011000000000000001.
    function apply(text, prefix, unit = 0) {
        const p = Object.hasOwn(POWERS, prefix) ? POWERS[prefix] : null;
        const m = p === null || !Number.isInteger(unit) ? null : NUMBER.exec(String(text));
        if (!m) return null;
        const v = Number(`${m[1]}e${(m[2] ? parseInt(m[2], 10) : 0) + p - unit}`);
        return Number.isFinite(v) ? v : null;
    }

    // A pasted text of one number and one prefix after it, spaces allowed around them; null for any other text.
    function parse(text, unit = 0) {
        const m = /^\s*(\S+?)\s*([Mkmun])\s*$/.exec(String(text));
        return m ? apply(m[1], m[2], unit) : null;
    }

    const marked = t => !!t && t.tagName === "INPUT" && t.type === "number" &&
        typeof t.hasAttribute === "function" && t.hasAttribute("data-si-prefix");
    // The power of ten of a marked field's unit: the attribute's value, empty for 0; NaN for any other text, so that
    // a mistyped attribute converts nothing rather than by the wrong factor.
    function unitOf(t) {
        const a = String(t.getAttribute("data-si-prefix") ?? "").trim();
        return a === "" ? 0 : /^[+-]?\d+$/.test(a) ? parseInt(a, 10) : NaN;
    }
    // The fields this script wrote a number into since their last change event, with the text written. A browser that
    // fires no change for a value a script wrote (Edge does fire one, on Enter and on leaving the field) gets one when
    // the field loses focus still holding that text; the browser's own change comes before focusout, so that a field
    // never hears two, and a field that the user or the page has written since is left to the browser.
    const written = new WeakMap();
    function write(t, v) {
        t.value = String(v);
        written.set(t, t.value);
        t.dispatchEvent(new Event("input", {bubbles: true}));
    }

    if (typeof document !== "undefined" && typeof document.addEventListener === "function") {
        // Capture phase at the document: before the field's own listeners and a page's keys
        document.addEventListener("keydown", e => {
            const t = e && e.target;
            if (!marked(t) || !Object.hasOwn(POWERS, e.key) || e.ctrlKey || e.altKey || e.metaKey || e.isComposing)
                return;
            e.preventDefault();  // the letter never enters the field as text
            if (e.repeat) return;  // a held key applies once
            const v = apply(t.value, e.key, unitOf(t));  // an empty field, or text not yet a number, stays
            if (v !== null) write(t, v);
        }, true);
        document.addEventListener("paste", e => {
            const t = e && e.target;
            if (!marked(t)) return;
            const v = parse(e.clipboardData ? e.clipboardData.getData("text/plain") : "", unitOf(t));
            if (v === null) return;
            e.preventDefault();
            write(t, v);
        }, true);
        document.addEventListener("change", e => { if (e && e.target) written.delete(e.target); }, true);
        document.addEventListener("focusout", e => {
            const t = e && e.target;
            if (!t || !written.has(t)) return;
            setTimeout(() => {
                const text = written.get(t);
                if (!written.delete(t) || t.value !== text) return;
                t.dispatchEvent(new Event("change", {bubbles: true}));
            }, 0);
        }, true);
    }
    return {POWERS, apply, parse, unitOf};
})();
