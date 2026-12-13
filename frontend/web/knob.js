// A frequency, a level or a phase stepped digit by digit, as with a knob (notes/framework/interfaces.md, Section 8.8):
// a small button beside the field opens this dialog, which shows the field's value digit by digit in the field's unit
// (down to 1 mHz for a frequency, 0.01 dB for a level in dB, 1 uV for a level in volts, 0.001 degree for a phase, which
// goes round at its bounds instead of stopping there). A digit is
// chosen with a click, with the arrow keys Left and Right, or under the mouse wheel; + and -, the arrow keys Up and
// Down, or the wheel step it, carrying into the next digit, and the value stops at the field's bounds. Each step writes
// the field and calls the page's apply(value), which retunes at once where that can be done live (the lock-in's fixed
// oscillators, a tone that plays) and otherwise leaves the change pending for the panel's button, as typing does. The
// dialog's markup is in each page (id "knob-dialog"); this file fills and runs it. It is opened with show(), never as a
// modal dialog; Close or Escape shuts it.
"use strict";

const Knob = (() => {
    const $ = id => document.getElementById(id);
    const HOLD_MS = 1500;  // the page's state does not overwrite a field for this long after a step (holds)
    let cfg = null;        // the target while the dialog is open (open())
    let place = 0;         // the chosen digit's power of ten: 0 the hertz, -3 the millihertz
    let limitNote = "";    // "At the largest value" and the like, until the next step or choice
    const stepped = new Map();  // field id -> time of the knob's last step there (ms)
    const otherForm = new Map();  // field id -> true while its level is stepped in its other form (dB or absolute)

    // A level's other form, which the dialog's Unit list offers (the user's choice: on every level knob): a level in dB
    // stepped as its absolute value, 10^(L/20) of the field's own quantity in FS, or in V rms from dBV and dBu
    // (0 dBu = sqrt(0.6) V), to 1 uFS or 1 uV; and a level in volts stepped in dBV, to 0.01 dB. to() takes the field's
    // number to the form's, from() back; the field is written with fieldDecimals.
    function dbAlt(dbUnit) {
        const ref = {dBFS: [1, "FS"], dBV: [1, "V rms"], dBu: [Math.sqrt(0.6), "V rms"]}[dbUnit];
        if (!ref) return null;
        return {unit: ref[1], decimals: 6, place: -3, fieldDecimals: 6,
                to: L => ref[0] * 10 ** (L / 20), from: x => 20 * Math.log10(x / ref[0])};
    }
    const voltsAlt = () => ({unit: "dBV", decimals: 2, place: 0, fieldDecimals: 9,
                             to: x => 20 * Math.log10(x), from: L => 10 ** (L / 20)});
    const altOf = () => (cfg ? (typeof cfg.alt === "function" ? cfg.alt() : cfg.alt) || null : null);
    const form = () => { const a = altOf(); return a && otherForm.get(cfg.input.id) ? a : null; };

    const decimals = () => {
        const f = form();
        if (f) return f.decimals;
        return cfg && Number.isInteger(cfg.decimals) ? cfg.decimals : 3;
    };
    const baseUnit = () => (cfg && (typeof cfg.unit === "function" ? cfg.unit() : cfg.unit)) || "Hz";
    const unit = () => { const f = form(); return f ? f.unit : baseUnit(); };
    const scale = () => 10 ** decimals();
    // The field's number in the form stepped (its own, or the other form's).
    const inForm = v => { const f = form(); return f ? f.to(v) : v; };
    // The value as a whole number of the finest digit, within the bounds (both forms rise with the level).
    const lo = () => Math.ceil(inForm(cfg.min()) * scale() - 1e-6);
    const hi = () => Math.floor(inForm(cfg.max()) * scale() + 1e-6);
    // A quantity that goes round (cfg.wrap, a phase from -180 to 180 degrees): a whole number taken into (lo, hi] by
    // whole turns of hi - lo, so that 180.001 degrees reads -179.999 and -180 reads 180.
    const wrapped = n => { const turn = hi() - lo(); return hi() - (((hi() - n) % turn) + turn) % turn; };
    function count() {
        const v = inForm(parseFloat(cfg.input.value));
        const n = Number.isFinite(v) ? Math.round(v * scale()) : lo();
        return cfg.wrap ? wrapped(n) : Math.min(Math.max(n, lo()), hi());
    }
    // The digits shown above the point: as many as the bound of larger magnitude has, at least one; a sign before them
    // where the range reaches below 0.
    const intDigits = () => String(Math.max(1, Math.floor(Math.max(Math.abs(hi()), Math.abs(lo())) / scale()))).length;
    const signed = () => lo() < 0;
    const text = n => (n / scale()).toFixed(decimals());

    // The step of the chosen digit in words: 1 kHz, 100 Hz, 10 mHz for a frequency; 1 V, 1 mV, 10 uV for volts; and in
    // the unit itself otherwise: 10 dBFS, 0.01 dBV.
    function stepText(p) {
        const u = unit();
        if (u === "Hz") {
            if (p >= 3) return `${10 ** (p - 3)} kHz`;
            if (p >= 0) return `${10 ** p} Hz`;
            return `${10 ** (p + 3)} mHz`;
        }
        if (u[0] === "V") {
            if (p >= 0) return `${10 ** p} V`;
            if (p >= -3) return `${10 ** (p + 3)} mV`;
            return `${10 ** (p + 6)} µV`;
        }
        return `${p >= 0 ? 10 ** p : (10 ** p).toFixed(-p)}${u === "°" ? "" : " "}${u}`;  // 0.001°, as written
    }

    // A property or an attribute of an element written only when it differs: refresh() renders at every state message
    // of the page while the dialog is open, and a write of the same text or class still makes the browser work out the
    // element's style again.
    const put = (el, prop, v) => { if (el[prop] !== v) el[prop] = v; };
    const putAttr = (el, name, v) => {
        if (v === null) {
            if (el.getAttribute(name) !== null) el.removeAttribute(name);
        } else if (el.getAttribute(name) !== v) el.setAttribute(name, v);
    };

    // The digit row as built (render): its layout, a sign or none and the digits above and below the point, and its
    // elements, the sign's and a button per digit from the highest. While the layout stays, and the row still holds
    // those elements (its first), render() writes only the text and attributes that changed in these same elements, so
    // that the digit that has the keyboard's focus keeps it; another layout builds the row anew.
    let row = null;  // {layout, first, sign, buttons}

    // The digits: one button each, grouped by three above the point; leading zeros grey; the chosen one marked.
    function render() {
        if (!cfg) return;
        const d = decimals(), n = intDigits();
        place = Math.min(Math.max(place, -d), n - 1);
        const c = count(), digits = String(Math.abs(c)).padStart(n + d, "0");
        const sign = signed() ? (c < 0 ? "−" : c > 0 ? "+" : "\u2007") : null;
        const cells = [];
        let lead = true;
        for (let i = 0; i < n + d; ++i) {
            const p = n - 1 - i, ch = digits[i];
            if (ch !== "0" || p <= 0) lead = false;
            cells.push({p, ch, cls: "knob-digit" + (p === place ? " chosen" : "") + (lead ? " lead" : ""),
                        label: `${stepText(p)} digit, ${ch}`});
        }
        const box = $("knob-digits"), layout = `${sign !== null} ${n} ${d}`;
        if (row && row.layout === layout && box.firstChild === row.first) {
            if (row.sign) put(row.sign, "textContent", sign);
            cells.forEach((x, i) => {
                const b = row.buttons[i];
                put(b, "textContent", x.ch);
                put(b, "className", x.cls);
                putAttr(b, "tabindex", x.p === place ? "0" : "-1");
                putAttr(b, "aria-current", x.p === place ? "true" : null);
                putAttr(b, "aria-label", x.label);
            });
        } else {
            let html = sign !== null ? `<span class="knob-sign">${sign}</span>` : "";
            cells.forEach((x, i) => {
                if (x.p === -1) html += '<span class="knob-point">.</span>';
                else if (i > 0 && x.p >= 0 && (x.p + 1) % 3 === 0) html += '<span class="knob-gap"></span>';
                html += `<button type="button" class="${x.cls}" data-p="${x.p}" tabindex="${x.p === place ? 0 : -1}"` +
                        `${x.p === place ? ' aria-current="true"' : ""} aria-label="${x.label}">${x.ch}</button>`;
            });
            box.innerHTML = html;
            // the elements just built, where the document gives them (a check's stand-in may not): kept for the next
            // render; without them the next render builds the row again
            const kids = Array.from(box.children || []);
            const buttons = kids.filter(k => k.dataset && k.dataset.p !== undefined);
            const signEl = kids.find(k => k.classList && k.classList.contains("knob-sign")) || null;
            row = buttons.length === cells.length && (sign === null) === (signEl === null) ?
                {layout, first: box.firstChild, sign: signEl, buttons} : null;
        }
        put($("knob-unit"), "textContent", unit());
        // a level offers its other form in the Unit list in place of the unit's text
        const a = altOf(), sel = $("knob-form");
        put($("knob-unit"), "hidden", !!a);
        put(sel, "hidden", !a);
        if (a) {
            const names = [baseUnit(), a.unit];
            if (sel.dataset.names !== names.join("|")) {
                sel.innerHTML = names.map((u, i) => `<option value="${i}">${u}</option>`).join("");
                sel.dataset.names = names.join("|");
            }
            put(sel, "value", form() ? "1" : "0");
        }
        put($("knob-title"), "textContent", typeof cfg.title === "function" ? cfg.title() : cfg.title);
        put($("knob-step"), "textContent", `Step ${stepText(place)}`);
        const note = limitNote || (cfg.status ? cfg.status() : "");
        put($("knob-note"), "textContent", note);
        put($("knob-note"), "title", note);
    }

    function focusChosen() {
        const b = document.querySelector && document.querySelector("#knob-digits .knob-digit.chosen");
        if (b && b.focus) b.focus();
    }

    function choose(p) {
        place = p;
        limitNote = "";
        render();
        focusChosen();
    }

    // One step of the chosen digit up (+1) or down (-1), carried into the next digit, stopped at the bounds.
    function step(sign) {
        if (!cfg || cfg.input.disabled) return;
        const n0 = count();
        let n = n0 + sign * 10 ** (place + decimals());
        limitNote = "";
        if (cfg.wrap) {
            n = wrapped(n);  // a phase goes round: no bound to stop at
        } else if (n > hi()) {
            n = hi();
            limitNote = `At the largest value, ${text(n)} ${unit()}.`;
        } else if (n < lo()) {
            n = lo();
            limitNote = `At the smallest value, ${text(n)} ${unit()}.`;
        }
        if (n !== n0) {
            const f = form();
            // in the other form the field is written in its own unit, with digits enough to hold the step
            const v = f ? +f.from(n / scale()).toFixed(f.fieldDecimals) : n / scale();
            cfg.input.value = f ? String(v) : text(n);
            stepped.set(cfg.input.id, Date.now());
            cfg.apply(v);
        }
        render();
        focusChosen();
    }

    // Opens the dialog for one target beside the panel (or dialog) that holds the field, inside the window, so that the
    // field and its panel stay in view. c: {title, input (the field), min (), max () (the bounds, in the field's unit),
    // decimals (the finest digit: 3 for 1 mHz, 2 for 0.01 dB, 6 for 1 uV), unit (text, or a function giving it), apply
    // (value) (the page's: send, retune or leave pending), status () (the line under the digits: what a step does now),
    // wrap (true: a step past one bound goes on from the other, as a phase does)}.
    function open(c, anchor) {
        const fresh = cfg !== c;
        cfg = c;
        if (fresh) place = form() ? form().place : 0;
        limitNote = "";
        render();
        const dlg = $("knob-dialog");
        if (!dlg.open) dlg.show();
        if (anchor && anchor.getBoundingClientRect && dlg.getBoundingClientRect) {
            const box = (anchor.closest && (anchor.closest(".panel") || anchor.closest("dialog"))) || anchor;
            const a = anchor.getBoundingClientRect(), p = box.getBoundingClientRect(), r = dlg.getBoundingClientRect();
            let left = p.left - r.width - 12;
            if (left < 8) left = p.right + 12;  // no room on the left: on the right of the panel
            dlg.style.left = Math.round(Math.max(8, Math.min(left, window.innerWidth - r.width - 8))) + "px";
            dlg.style.top = Math.round(Math.max(8, Math.min(a.top - 40, window.innerHeight - r.height - 8))) + "px";
        }
        focusChosen();
    }

    // The page calls this when the field, its bounds or what a step does may have changed (the state followed).
    function refresh() {
        if (cfg && $("knob-dialog") && $("knob-dialog").open) render();
    }

    // Whether the page's state should leave the field alone: the knob stepped it within the last HOLD_MS, so that the
    // field does not jump back to the value before a step whose answer has not come yet.
    const holds = el => !!el && stepped.has(el.id) && Date.now() - stepped.get(el.id) < HOLD_MS;

    // At most one call of fn per ms: the first at once, the latest of those in between when the time is up, so that a
    // quick run of steps sends its last value without sending each.
    function throttle(fn, ms) {
        let last = -Infinity, waiting = false, pending;
        return v => {
            pending = v;
            const t = Date.now();
            if (waiting) return;
            if (t - last >= ms) {
                last = t;
                fn(v);
                return;
            }
            waiting = true;
            setTimeout(() => {
                waiting = false;
                last = Date.now();
                fn(pending);
            }, ms - (t - last));
        };
    }

    const isOpen = () => !!($("knob-dialog") && $("knob-dialog").open);
    const target = () => cfg;
    const chosen = () => place;

    // The dialog's own controls, wired once.
    if ($("knob-dialog")) {
        $("knob-digits").addEventListener("click", e => {
            const b = e.target && e.target.closest ? e.target.closest("[data-p]") : e.target;
            if (b && b.dataset && b.dataset.p !== undefined) choose(parseInt(b.dataset.p, 10));
        });
        // the wheel over a digit chooses it and steps it: up raises the value
        $("knob-digits").addEventListener("wheel", e => {
            const b = e.target && e.target.closest ? e.target.closest("[data-p]") : e.target;
            if (!b || !b.dataset || b.dataset.p === undefined || !e.deltaY) return;
            e.preventDefault();
            place = parseInt(b.dataset.p, 10);
            step(e.deltaY < 0 ? 1 : -1);
        }, {passive: false});
        $("knob-plus").addEventListener("click", () => step(1));
        // the Unit list: the level in its own unit or in its other form; the finest useful digit chosen for it
        $("knob-form").addEventListener("change", () => {
            if (!cfg || !altOf()) return;
            otherForm.set(cfg.input.id, $("knob-form").value === "1");
            place = form() ? form().place : 0;
            limitNote = "";
            render();
        });
        $("knob-minus").addEventListener("click", () => step(-1));
        $("knob-close").addEventListener("click", () => $("knob-dialog").close());
        // Left and Right choose the digit, Up and Down step it, while the focus is in the dialog
        $("knob-dialog").addEventListener("keydown", e => {
            if (!cfg) return;
            const n = intDigits();
            if (e.key === "ArrowLeft") choose(Math.min(place + 1, n - 1));
            else if (e.key === "ArrowRight") choose(Math.max(place - 1, -decimals()));
            else if (e.key === "ArrowUp") step(1);
            else if (e.key === "ArrowDown") step(-1);
            else return;
            e.preventDefault();
        });
        // A dialog that is not modal has no Escape of its own: Escape anywhere on the page shuts it, unless a field or
        // a dropdown list used it first.
        if (document.addEventListener)
            document.addEventListener("keydown", e => {
                if (e.key !== "Escape" || e.defaultPrevented) return;
                if ($("knob-dialog").open) $("knob-dialog").close();
            });
    }

    const inOtherForm = () => !!form();
    return {open, refresh, step, choose, holds, throttle, isOpen, target, chosen, stepText, dbAlt, voltsAlt, inOtherForm};
})();
