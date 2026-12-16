// Filter coefficients designed by other tools, read from pasted text or a text file (interfaces.md, Section 32;
// framework_plan.md, Section 64), and the fields that edit them, shared by the generator filter's "coefficients"
// block (filterblocks.js) and the Filters page's imported part (filters.js). The gateway checks the numbers again and
// makes the filter from them (gateway/src/coeff_import.cpp); the page only turns text into numbers.
//
// A text holds rows of numbers. Rows end at a new line, or at a semicolon as in MATLAB ("[1 2 3; 4 5 6]"), or between
// the inner lists of a Python list ("[[1, 2], [3, 4]]"); when every one of several lines holds a semicolon, the
// semicolons separate columns instead, as in a CSV file written with them. Within a row, numbers are separated by
// spaces, tabs or commas. An assignment's start ("b = "), brackets, parentheses, NumPy's array(...) and dtype=...,
// comments after %, # or //, and rows of words alone (a heading such as "Numerator:") are skipped. A complex number is written 0.5+0.2j, 0.5-0.2i or, as
// MATLAB shows it, 0.5000 - 0.2000i (spaces on both sides of the sign). In second-order sections, the rows after a line
// "Scale Values:" (MATLAB's exported files) are the scale values, whose product becomes the gain.
"use strict";

const CoeffParse = (() => {
    const FORMS = [["sos", "Second-order sections"], ["zpk", "Zeros, poles and gain"], ["fir", "FIR taps"]];
    const MAX = {sos: 48, roots: 96, taps: 4095};  // what the gateway reads at most (coeff_import.h)
    const NUM = "[+-]?(?:\\d+\\.?\\d*|\\.\\d+)(?:[eE][+-]?\\d+)?";
    const REAL = new RegExp(`^${NUM}$`);
    const IMAG = new RegExp(`^(${NUM}|[+-])?\\*?[ijIJ]$`);
    const CPLX = new RegExp(`^(${NUM})([+-](?:\\d+\\.?\\d*|\\.\\d+)(?:[eE][+-]?\\d+)?)\\*?[ijIJ]$`);

    // One token as a number: {re, im}, or null.
    function number(tok) {
        let m;
        if (REAL.test(tok)) return {re: Number(tok), im: 0};
        if ((m = CPLX.exec(tok))) return {re: Number(m[1]), im: Number(m[2])};
        if ((m = IMAG.exec(tok))) {
            const s = m[1] === undefined ? "1" : m[1];
            return {re: 0, im: Number(s === "+" || s === "-" ? s + "1" : s)};
        }
        return null;
    }

    // The rows of a text: {rows: [{line, nums}], scale: [numbers after "Scale Values:"], words: [the word rows]} or
    // {error}.
    function rows(text) {
        let t = String(text || "").replace(/\r/g, "");
        t = t.split("\n").map(l => l.replace(/(%|#|\/\/).*$/, "")).join("\n");
        t = t.replace(/array\s*\(/gi, "(").replace(/,?\s*dtype\s*=\s*[\w.]+/gi, "");
        t = t.replace(/^\s*[A-Za-z_][\w.]*\s*=\s*/gm, "");  // "b = [...]" as MATLAB and Python write it
        t = t.replace(/\]\s*,?\s*\[/g, "\n");
        t = t.replace(/([0-9.])\s+([+-])\s+(?=(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?\*?[ijIJ](?![A-Za-z]))/g, "$1$2");
        t = t.replace(/[[\]{}()]/g, " ");
        const lines = t.split("\n");
        const filled = lines.filter(l => l.trim() !== "");
        const semiColumns = filled.length > 1 && filled.every(l => l.includes(";"));
        const out = {rows: [], scale: [], words: []};
        let inScale = false;
        for (let i = 0; i < lines.length; i++) {
            const segments = semiColumns ? [lines[i]] : lines[i].split(";");
            for (const seg of segments) {
                const toks = seg.split(/[\s,;]+/).filter(s => s !== "");
                if (!toks.length) continue;
                const nums = toks.map(number);
                if (nums.every(v => v === null)) {  // a heading
                    const words = toks.join(" ").toLowerCase();
                    out.words.push(words);
                    inScale = /^scale\s*values:?$/.test(words);
                    continue;
                }
                const bad = nums.findIndex(v => v === null || !isFinite(v.re) || !isFinite(v.im));
                if (bad >= 0) return {error: `line ${i + 1}: "${toks[bad]}" is not a number`};
                if (inScale) out.scale.push(...nums);
                else out.rows.push({line: i + 1, nums});
            }
        }
        return out;
    }

    const real = v => v.im === 0;

    // The coefficients of one form in a text. form "fir": {values}; "sos": {rows, scale (the product, or null)};
    // "roots" (zeros or poles): {roots: [[re, im]]}; "gain": {value} (the product, 1 for none). Or {error}.
    function parse(form, text) {
        const r = rows(text);
        if (r.error) return r;
        const flat = r.rows.flatMap(x => x.nums);
        if (form === "gain") {
            if (flat.some(v => !real(v))) return {error: "the gain is complex"};
            return {value: flat.reduce((p, v) => p * v.re, 1)};
        }
        if (form === "roots") {
            if (flat.length > MAX.roots) return {error: `${flat.length} roots, more than ${MAX.roots}`};
            return {roots: flat.map(v => [v.re, v.im])};
        }
        if (flat.some(v => !real(v))) return {error: "a coefficient is complex"};
        if (form === "fir") {
            if (r.words.some(w => w.includes("denominator")))
                return {error: "the text holds a denominator: give the filter as sections or as zeros and poles"};
            if (!flat.length) return {error: "no taps"};
            if (flat.length > MAX.taps) return {error: `${flat.length} taps, more than ${MAX.taps}`};
            return {values: flat.map(v => v.re)};
        }
        // second-order sections
        let list = r.rows.map(x => ({line: x.line, nums: x.nums.map(v => v.re)}));
        if (list.length === 1 && list[0].nums.length > 6 && list[0].nums.length % 6 === 0) {
            const one = list[0];
            list = [];
            for (let k = 0; k < one.nums.length; k += 6) list.push({line: one.line, nums: one.nums.slice(k, k + 6)});
        }
        if (!list.length) return {error: "no sections"};
        const wrong = list.find(x => x.nums.length !== 6);
        if (wrong) return {error: `line ${wrong.line} has ${wrong.nums.length} numbers; a section has six: b0 b1 b2 a0 a1 a2`};
        if (list.length > MAX.sos) return {error: `${list.length} sections, more than ${MAX.sos}`};
        if (r.scale.some(v => !real(v))) return {error: "a scale value is complex"};
        return {rows: list.map(x => x.nums), scale: r.scale.length ? r.scale.reduce((p, v) => p * v.re, 1) : null};
    }

    // The numbers as text again: a tap per line, a section per line, a root per line.
    function format(form, data) {
        const n = v => String(v);
        if (form === "fir") return (data || []).map(n).join("\n");
        if (form === "sos") return (data || []).map(r => r.map(n).join(" ")).join("\n");
        return (data || []).map(([re, im]) => im === 0 ? n(re) : `${n(re)}${im < 0 ? "-" : "+"}${n(Math.abs(im))}j`)
            .join("\n");
    }

    // What a set holds, in a few words: "6 sections", "64 taps", "5 zeros and 5 poles".
    function summary(c) {
        const pl = (k, one, many) => `${k} ${k === 1 ? one : many}`;
        if (c.form === "sos") return pl((c.sos || []).length, "section", "sections");
        if (c.form === "zpk") return `${pl((c.zeros || []).length, "zero", "zeros")} and ${pl((c.poles || []).length, "pole", "poles")}`;
        return pl((c.fir || []).length, "tap", "taps");
    }

    const ABOUT = "Coefficients designed with another tool (pyfda, SciPy, MATLAB, Octave) at the sample rate typed " +
        "under Designed at (Hz); at any other stream rate they are refused, since the same numbers would move every " +
        "frequency. Form chooses how they are given. Second-order sections: a section per line, b0 b1 b2 a0 a1 a2, " +
        "the section being (b0 + b1 z⁻¹ + b2 z⁻²)/(a0 + a1 z⁻¹ + a2 z⁻²), as SciPy's sos and MATLAB's SOS matrix " +
        "give them; each row is divided by its a0. Zeros, poles and gain: the roots of the numerator (Zeros) and of " +
        "the denominator (Poles) in the z-plane, complex ones as 0.5+0.2j or 0.5 - 0.2i and in conjugate pairs, " +
        "paired into sections as SciPy's zpk2sos pairs them. FIR taps: the numerator alone, h[0] h[1] …, of any " +
        "length, symmetric or not. Gain multiplies the whole filter: SciPy's k, or MATLAB's scale values (several " +
        "numbers are multiplied; in a file they may follow a line Scale Values:). A pole on or outside the unit " +
        "circle is refused. Numbers are separated by spaces, commas, tabs or new lines; a semicolon starts a row as " +
        "in MATLAB; brackets, NumPy's array( ), headings and comments after %, # or // are skipped. Load file… " +
        "reads a .csv, .txt, .tsv, .dat or .fcf file into its box. Text that cannot be read is named on the line " +
        "below the boxes, and the coefficients read last stay in use.";

    function node(tag, props, parent) {
        const e = document.createElement(tag);
        for (const [k, v] of Object.entries(props || {})) e[k] = v;
        if (parent) parent.append(e);
        return e;
    }

    // An information icon and its bubble (interfaces.md, Section 9.3), given their behaviour by header.js.
    function infoIcon(id, text, parent) {
        const b = node("button", {type: "button", className: "info", id: id + "-i", textContent: ""}, parent);
        b.dataset.info = id;
        b.setAttribute("aria-label", "Information");
        const p = node("span", {className: "info-pop", id, textContent: text}, parent);
        p.setAttribute("popover", "manual");
        return b;
    }

    // The fields that edit the set `c` (form, fs_hz, gain, label, and the form's own sos, zeros and poles, or fir) in a
    // .form grid: the form, the design rate, the gain, a box per list with a Load file button, and a reserved line for
    // what was read. options: prefix (of the ids), changed() after the set changes, limits (a sentence for the
    // bubble). Returns {setDisabled(bool), load(set)}.
    function editor(form, c, options) {
        const o = Object.assign({prefix: "co", changed: () => {}, limits: ""}, options);
        let disabled = false;
        const errors = {};
        const parts = [];  // every element made, for setDisabled
        const keep = e => (parts.push(e), e);
        const field = (label, input, about) => {
            input.id = `${o.prefix}-${label.toLowerCase().replace(/[^a-z]+/g, "-").replace(/-+$/, "")}`;
            const lab = node("label", {textContent: label, htmlFor: input.id}, form);
            if (about) infoIcon(`${o.prefix}-about`, about, lab);
            form.append(keep(input));
            return input;
        };
        const formSel = field("Form", node("select", {}), ABOUT + (o.limits ? " " + o.limits : ""));
        for (const [v, t] of FORMS) formSel.add(new Option(t, v));
        const fsIn = field("Designed at (Hz)", node("input", {type: "number", min: "1", step: "any"}));
        const gainIn = field("Gain", node("input", {type: "text"}));
        gainIn.title = "One number, or several (MATLAB's scale values) that are multiplied";
        const boxes = node("div", {className: "span-2 coeff-boxes"}, form);
        const status = node("p", {className: "small msg-line span-2 coeff-status"}, form);

        function show() {
            const err = Object.values(errors).find(Boolean);
            const text = err ? `Not read: ${err}; the coefficients read last stay in use.`
                             : summary(c) + (c.label ? ` from ${c.label}` : "");
            status.textContent = text;
            status.title = text;
            status.className = "small msg-line span-2 coeff-status" + (err ? " status-warning" : "");
        }

        // The form's own fields only, so that the set compares equal with the one the gateway keeps.
        function onlyForm() {
            for (const k of ["sos", "zeros", "poles", "fir"]) {
                const mine = c.form === "sos" ? k === "sos" : c.form === "zpk" ? k === "zeros" || k === "poles" : k === "fir";
                if (!mine) delete c[k];
                else if (!Array.isArray(c[k])) c[k] = k === "fir" ? [1] : [];
            }
        }

        function box(key, label) {
            const head = node("div", {className: "coeff-head"}, boxes);
            const area = keep(node("textarea", {id: `${o.prefix}-${key}`, rows: 5, spellcheck: false,
                                                className: "coeff-text", value: format(key === "sos" ? "sos" :
                                                    key === "fir" ? "fir" : "roots", c[key])}));
            node("label", {htmlFor: area.id, textContent: label}, head);
            const file = node("input", {type: "file", accept: ".csv,.txt,.tsv,.dat,.fcf,text/plain", hidden: true}, head);
            const btn = keep(node("button", {type: "button", textContent: "Load file…"}, head));
            btn.setAttribute("aria-label", `Load ${label.toLowerCase()} from a file`);
            boxes.append(area);
            const read = () => {
                const got = parse(key === "sos" ? "sos" : key === "fir" ? "fir" : "roots", area.value);
                errors[key] = got.error || "";
                if (!got.error) {
                    if (key === "sos") {
                        c.sos = got.rows;
                        if (got.scale !== null) {
                            c.gain = got.scale;
                            gainIn.value = String(c.gain);
                            errors.gain = "";
                        }
                    } else if (key === "fir") c.fir = got.values;
                    else c[key] = got.roots;
                }
                show();
                if (!got.error) o.changed();
            };
            area.addEventListener("input", read);
            btn.addEventListener("click", () => file.click());
            file.addEventListener("change", () => {
                const f = file.files && file.files[0];
                if (!f) return;
                const reader = new FileReader();
                reader.onload = () => {
                    area.value = String(reader.result);
                    c.label = f.name.slice(0, 120);
                    read();
                };
                reader.readAsText(f);
                file.value = "";
            });
        }

        function boxesFor() {
            boxes.replaceChildren();
            for (const k of ["sos", "zeros", "poles", "fir"]) delete errors[k];
            parts.splice(3);  // the form, the rate and the gain stay
            if (c.form === "sos") box("sos", "Sections: b0 b1 b2 a0 a1 a2 per line");
            else if (c.form === "zpk") {
                box("zeros", "Zeros");
                box("poles", "Poles");
            } else box("fir", "Taps");
            for (const e of parts) e.disabled = disabled;
            show();
        }

        function load(set) {
            for (const k of ["form", "fs_hz", "gain", "label", "sos", "zeros", "poles", "fir"]) {
                if (k in set) c[k] = JSON.parse(JSON.stringify(set[k]));
            }
            if (!FORMS.some(f => f[0] === c.form)) c.form = "fir";
            onlyForm();
            formSel.value = c.form;
            fsIn.value = c.fs_hz > 0 ? String(c.fs_hz) : "";
            gainIn.value = String(c.gain ?? 1);
            errors.gain = "";
            boxesFor();
        }

        formSel.addEventListener("change", () => {
            c.form = formSel.value;
            onlyForm();
            boxesFor();
            o.changed();
        });
        fsIn.addEventListener("input", () => { c.fs_hz = parseFloat(fsIn.value); o.changed(); });
        gainIn.addEventListener("input", () => {
            const got = parse("gain", gainIn.value);
            errors.gain = got.error ? got.error : "";
            if (!got.error) c.gain = got.value;
            show();
            if (!got.error) o.changed();
        });
        load(c);
        return {
            setDisabled(on) {
                disabled = on;
                for (const e of parts) e.disabled = on;
            },
            load,
        };
    }

    return {FORMS, MAX, number, rows, parse, format, summary, editor, ABOUT};
})();
