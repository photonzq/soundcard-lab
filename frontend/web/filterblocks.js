// A filter's block list, shared by the filter editors (framework_plan.md, Sections 31 and 32.5; interfaces.md,
// Section 25.5): the kinds of block, what each starts with, their short texts, and the list itself, in which a block of
// any kind has its fields, is bypassed, moved up or down and removed. An editor makes a list with make(container,
// options), where options give the blocks being edited (blocks(), a live array the list changes in place), what to do
// after a change (changed()) and after the list is drawn again (rendered()), and the prefix of the fields' ids. The
// generator's filter editor (genfilter.js) uses it, and the Filters page can, with the same kinds. A block of kind
// "coefficients" holds coefficients designed by another tool, edited with CoeffParse.editor (coeffparse.js, loaded
// before this file; interfaces.md, Section 32).
"use strict";

const FilterBlocks = (() => {
    const KINDS = ["highpass", "lowpass", "peaking", "notch", "lowshelf", "highshelf", "graphic", "response",
                   "coefficients"];
    const KIND_NAMES = {highpass: "High-pass", lowpass: "Low-pass", peaking: "Peaking", notch: "Notch",
                        lowshelf: "Low shelf", highshelf: "High shelf", graphic: "Graphic equaliser",
                        response: "FIR from a response", coefficients: "Coefficients (imported)"};
    // The input filter's families (scm_client/input_filter.py, TYPES and SIDE_TYPES): the step-invariant Bessel and the
    // Gaussian FIR are low-pass only.
    const TYPES = {butterworth: "Butterworth", bessel: "Bessel (bilinear)", bessel_step: "Bessel (step-invariant)",
                   gaussian: "Gaussian FIR"};
    const SIDE_TYPES = {highpass: ["butterworth", "bessel"], lowpass: ["butterworth", "bessel", "bessel_step", "gaussian"]};
    const MAX_ORDER = 8;
    // The graphic equaliser's bands by their nominal centres (IEC 61260-1): 10 octave bands, 31 third-octave bands.
    const BANDS = {
        1: ["31.5", "63", "125", "250", "500", "1k", "2k", "4k", "8k", "16k"],
        3: ["20", "25", "31.5", "40", "50", "63", "80", "100", "125", "160", "200", "250", "315", "400", "500", "630",
            "800", "1k", "1.25k", "1.6k", "2k", "2.5k", "3.15k", "4k", "5k", "6.3k", "8k", "10k", "12.5k", "16k", "20k"],
    };
    // What a block starts with when it is added (the gateway fills a missing field with the same values).
    const DEFAULTS = {
        highpass: {type: "butterworth", order: 2, corner_hz: 20},
        lowpass: {type: "butterworth", order: 4, corner_hz: 10000},
        peaking: {freq_hz: 1000, q: 1, gain_db: 6},
        notch: {freq_hz: 1000, q: 10},
        lowshelf: {freq_hz: 100, q: 0.7071, gain_db: 6},
        highshelf: {freq_hz: 10000, q: 0.7071, gain_db: -6},
        graphic: {bands_per_octave: 1, gains_db: Array(10).fill(0)},
        response: {points: [[20, 0], [20000, 0]], taps: 255},
        coefficients: {form: "fir", fs_hz: 48000, gain: 1, label: "", fir: [1]},
    };

    const copy = x => JSON.parse(JSON.stringify(x));

    function node(tag, props, parent) {
        const e = document.createElement(tag);
        for (const [k, v] of Object.entries(props || {})) e[k] = v;
        if (parent) parent.append(e);
        return e;
    }

    // A new block of a kind, with its defaults; a coefficients block designed at options.fs when given.
    const create = (kind, options) => {
        const b = Object.assign({kind, bypass: false}, copy(DEFAULTS[kind]));
        if (kind === "coefficients" && options && options.fs > 0) b.fs_hz = options.fs;
        return b;
    };

    // The active blocks in a few words each, for a filter box: "High-pass 20 Hz, peaking 1 kHz +6 dB".
    const hzText = f => !isFinite(f) ? "?" : f >= 1000 ? `${+(f / 1000).toPrecision(3)} kHz` : `${+f.toPrecision(3)} Hz`;
    const dbText = g => !isFinite(g) ? "?" : `${g > 0 ? "+" : g < 0 ? "-" : ""}${+Math.abs(g).toPrecision(3)} dB`;
    const SHORT = {
        highpass: b => `high-pass ${hzText(b.corner_hz)}`,
        lowpass: b => `low-pass ${hzText(b.corner_hz)}`,
        peaking: b => `peaking ${hzText(b.freq_hz)} ${dbText(b.gain_db)}`,
        notch: b => `notch ${hzText(b.freq_hz)}`,
        lowshelf: b => `low shelf ${hzText(b.freq_hz)} ${dbText(b.gain_db)}`,
        highshelf: b => `high shelf ${hzText(b.freq_hz)} ${dbText(b.gain_db)}`,
        graphic: b => `${Number(b.bands_per_octave) === 3 ? "third-octave" : "octave"} equaliser`,
        response: b => `FIR from ${(b.points || []).length} point${(b.points || []).length === 1 ? "" : "s"}`,
        coefficients: b => `coefficients${b.label ? " from " + b.label : ""}`,
    };
    function short(list) {
        const text = (list || []).filter(b => !b.bypass && SHORT[b.kind]).map(b => SHORT[b.kind](b)).join(", ");
        return text ? text[0].toUpperCase() + text.slice(1) : "";
    }

    const pointsText = pts => pts.map(p => `${p[0]} ${p[1]}`).join(", ");
    // "20 0, 1000 -3, 20000 -6": pairs of frequency and level, separated by commas, semicolons or new lines. A pair that
    // is not two numbers goes as it is, and the gateway names the block it refuses.
    const parsePoints = text => text.split(/[,;\n]+/).map(s => s.trim()).filter(s => s)
        .map(s => s.split(/\s+/).map(Number));

    // The list in `container`: options.blocks() gives the live array of blocks, options.changed() is called after a
    // field or the order changes, options.rendered() after the list is drawn again, options.prefix starts the fields'
    // ids ("gf-f" gives gf-f0, gf-f1, ...). Returns {render}.
    function make(container, options) {
        const o = Object.assign({changed: () => {}, rendered: () => {}, prefix: "fb-f"}, options);
        let uid = 0;

        function field(form, label, input) {
            input.id = `${o.prefix}${uid++}`;
            node("label", {textContent: label, htmlFor: input.id}, form);
            form.append(input);
            return input;
        }

        function numField(form, b, key, label, attrs) {
            const inp = field(form, label, node("input", Object.assign({type: "number", step: "any",
                                                                        value: String(b[key])}, attrs || {})));
            // a frequency (a key in Hz) takes the SI prefixes M, k, m, u and n (units.js; interfaces.md, Section 9.17)
            if (/_hz$/.test(key)) inp.dataset.siPrefix = "";
            inp.addEventListener("input", () => { b[key] = parseFloat(inp.value); o.changed(); });
            return inp;
        }

        function selField(form, b, key, label, options_, after) {
            const sel = field(form, label, node("select", {}));
            for (const [v, t] of options_) sel.add(new Option(t, String(v)));
            sel.value = String(b[key]);
            sel.addEventListener("change", () => {
                b[key] = typeof b[key] === "number" ? Number(sel.value) : sel.value;
                if (after) after();
                o.changed();
            });
            return sel;
        }

        function blockRow(b, i, n) {
            const row = node("div", {className: "gf-block"});
            const bh = node("div", {className: "gf-block-head"}, row);
            node("span", {className: "block-name", textContent: `${i + 1}. ${KIND_NAMES[b.kind]}`}, bh);
            const lab = node("label", {className: "small"}, bh);
            const bp = node("input", {type: "checkbox", checked: !!b.bypass}, lab);
            lab.append(" Bypass");
            bp.addEventListener("change", () => { b.bypass = bp.checked; o.changed(); });
            const move = (to, text, aria) => {
                const btn = node("button", {type: "button", textContent: text, disabled: to < 0 || to >= n}, bh);
                btn.setAttribute("aria-label", `${aria} block ${i + 1}`);
                btn.addEventListener("click", () => {
                    const list = o.blocks();
                    [list[i], list[to]] = [list[to], list[i]];
                    render();
                    o.changed();
                });
            };
            move(i - 1, "Up", "Move up");
            move(i + 1, "Down", "Move down");
            const rm = node("button", {type: "button", textContent: "\u00d7", title: `Remove block ${i + 1}`}, bh);
            rm.setAttribute("aria-label", `Remove block ${i + 1}`);
            rm.addEventListener("click", () => { o.blocks().splice(i, 1); render(); o.changed(); });
            const form = node("div", {className: "form gf-fields"}, row);
            if (b.kind === "highpass" || b.kind === "lowpass") {
                let order = null;
                const gaussian = () => { if (order) order.disabled = b.type === "gaussian"; };
                selField(form, b, "type", "Type", SIDE_TYPES[b.kind].map(t => [t, TYPES[t]]), gaussian);
                order = selField(form, b, "order", "Order",
                                 Array.from({length: MAX_ORDER}, (_, k) => [k + 1, String(k + 1)]));
                gaussian();
                numField(form, b, "corner_hz", "Corner, -3 dB (Hz)", {min: "0.1"});
            } else if (b.kind === "graphic") {
                selField(form, b, "bands_per_octave", "Bands", [[1, "Octave"], [3, "Third-octave"]], () => {
                    b.gains_db = Array(BANDS[b.bands_per_octave].length).fill(0);
                    render();
                });
                const grid = node("div", {className: "gf-bands"}, row);
                BANDS[b.bands_per_octave].forEach((name, k) => {
                    const cell = node("label", {className: "small gf-band"}, grid);
                    cell.append(name);
                    const inp = node("input", {type: "number", min: "-18", max: "18", step: "0.5",
                                               value: String(b.gains_db[k] ?? 0)}, cell);
                    inp.setAttribute("aria-label", `Gain at ${name} Hz (dB)`);
                    inp.addEventListener("input", () => { b.gains_db[k] = parseFloat(inp.value); o.changed(); });
                });
            } else if (b.kind === "response") {
                const inp = field(form, "Points (Hz dB, …)", node("input", {type: "text", value: pointsText(b.points)}));
                inp.addEventListener("input", () => { b.points = parsePoints(inp.value); o.changed(); });
                numField(form, b, "taps", "Taps", {min: "15", max: "4095", step: "2"});
            } else if (b.kind === "coefficients") {
                CoeffParse.editor(form, b, {prefix: `${o.prefix}${uid++}`, changed: o.changed,
                    limits: "A filter holds at most 48 sections and 4095 taps; white and pink noise, sweeps, the " +
                        "inputs' pass-through, control outputs and file playback take at most 1023 taps."});
            } else {
                numField(form, b, "freq_hz", "Frequency (Hz)", {min: "0.1"});
                numField(form, b, "q", "Q", {min: "0.1", max: "100"});
                if (b.kind !== "notch") numField(form, b, "gain_db", "Gain (dB)");
            }
            return row;
        }

        function render() {
            container.replaceChildren();
            const list = o.blocks();
            if (!list.length) node("p", {className: "small", textContent: "No blocks."}, container);
            list.forEach((b, i) => container.append(blockRow(b, i, list.length)));
            o.rendered();
        }

        return {render};
    }

    return {KINDS, KIND_NAMES, TYPES, SIDE_TYPES, MAX_ORDER, BANDS, DEFAULTS, create, short, hzText, dbText, make};
})();
