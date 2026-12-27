// The automatic refinement's tick box and gear on the FRA and Sweeps pages (framework_plan.md, Sections 108.7, 108.9
// and 108.10; interfaces.md, Sections 13.7 and 26.3). A page puts the tick box "Automatic refinement" and a gear button
// beside it in its setup form; ScmRefine.mount builds the popup of the rule's settings that the gear opens, not modal
// (show(); Close and Escape shut it, as the pages' other floating dialogs), each setting with its information tip, and
// returns:
//   value()       the settings as the start message and the kept form carry them: {on, threshold_db, finest, k, cap,
//                 phase, phase_deg, trend} and, on the Sweeps page, quantity; a field left empty or out of its range
//                 gives its last valid value
//   set(s)        the gateway's settings into the box and the popup, field by field, the one with the focus left as typed
//   valid()       whether the popup's fields hold valid values; if not, the popup opens and the browser says which
//   disable(off)  the popup's fields disabled while the page's form is (the box and the gear, inside the form, follow
//                 its fieldset and the page's own rules)
//   close()       the popup shut
//   onChange(fn)  fn() at each change of the box or a field of the popup
// It is loaded before the page's own script and header.js, which binds the information icons it adds. Where the
// document cannot take markup (a page check's stand-in), no popup is built and the settings keep their defaults.
"use strict";

(() => {
    const DEFAULTS = {on: false, threshold_db: 2, finest: 200, k: 3, cap: 200, phase: false, phase_deg: 30,
                      trend: false, quantity: "auto"};
    const info = (id, text) => `<button type="button" class="info" id="${id}-i" data-info="${id}" ` +
        `aria-label="Information">&#xE946;</button><span id="${id}" class="info-pop" popover="manual">${text}</span>`;

    // prefix: the page's ("fra", "sw"); box: the tick box; gear: the gear button; sweeps: the Sweeps page (the quantity
    // compared, the cap counted per inner sweep)
    function mount({prefix, box, gear, sweeps}) {
        const id = name => `${prefix}-refine-${name}`;
        let last = {...DEFAULTS};  // the last valid values
        const listeners = [];
        if (!(document.body && typeof document.body.insertAdjacentHTML === "function")) {
            if (box) box.addEventListener("change", () => { for (const fn of listeners) fn(); });
            return {
                value: () => {
                    const s = {...last, on: !!(box && box.checked)};
                    if (!sweeps) delete s.quantity;
                    return s;
                },
                set: s => {
                    if (!s || typeof s !== "object") return;
                    for (const k of Object.keys(DEFAULTS)) if (s[k] !== undefined && s[k] !== null) last[k] = s[k];
                    if (box && s.on !== undefined && document.activeElement !== box) box.checked = s.on === true;
                },
                valid: () => true, disable() {}, close() {}, onChange: fn => listeners.push(fn),
            };
        }
        const fields = [
            ["threshold", "threshold_db", "Threshold (dB)", 'min="0.1" step="0.1"', DEFAULTS.threshold_db,
             "An interval whose two points differ by more than the threshold is split: ⌈change / threshold⌉ − 1 " +
             "points, evenly on a logarithmic axis. The HP 3563A splits at 2 dB."],
            ["finest", "finest", "Finest spacing, 1 / n", 'min="1" max="1000000" step="1"', DEFAULTS.finest,
             "No interval is split into parts closer than 1/n of the grid's spacing: the narrowest feature resolved. " +
             "The 3563A refines up to 100 times its set resolution."],
            ["k", "k", "Noise margin (σ)", 'min="0" step="0.5"', DEFAULTS.k,
             "A change splits an interval only beyond k standard deviations of the two points' scatter, which " +
             "each point's SNR gives, so that noise splits nothing. 0 leaves the threshold alone."],
            ["cap", "cap", sweeps ? "Points added per inner sweep" : "Points added at most", 'min="0" step="1"',
             DEFAULTS.cap,
             (sweeps ? "The most points the refinement adds to each inner sweep" :
                       "The most points the refinement adds to a run") + "; 0 for no limit."],
        ];
        const numberRow = ([name, , label, attrs, value, help]) =>
            `<label for="${id(name)}">${label}${info(id(name) + "-help", help)}</label>` +
            `<input id="${id(name)}" type="number" ${attrs} value="${value}" required>`;
        const quantityRow = !sweeps ? "" :
            `<label for="${id("quantity")}">Compared${info(id("quantity") + "-help",
                "What the rule compares: Automatic takes the gain on a sweep of frequency and the THD+N on a sweep " +
                "of level; Phase compares the phase alone, with the phase step below.")}</label>` +
            `<select id="${id("quantity")}"><option value="auto" selected>Automatic</option>` +
            '<option value="gain">Gain</option><option value="phase">Phase</option>' +
            '<option value="thdn">THD+N</option></select>';
        document.body.insertAdjacentHTML("beforeend",
            `<dialog id="${id("dialog")}" class="floating refine-dialog" aria-labelledby="${id("title")}">` +
            // the title takes the focus when the dialog opens (autofocus), not the information icon after it, whose
            // bubble header.js shows on focus (ui_audit.md, the bubble that opened with seven dialogs)
            `<h2><span id="${id("title")}" tabindex="-1" autofocus>Automatic refinement</span></h2>` +
            '<div class="form">' + fields.map(numberRow).join("") + quantityRow +
            `<label for="${id("phase")}">Phase test${info(id("phase") + "-help",
                "Also splits an interval whose phase turns by more than the phase step, as for a delay or a feature " +
                "of the phase alone.")}</label><input id="${id("phase")}" type="checkbox">` +
            `<label for="${id("phase-deg")}">Phase step (°)</label>` +
            `<input id="${id("phase-deg")}" type="number" min="1" max="180" step="1" value="${DEFAULTS.phase_deg}" required>` +
            `<label for="${id("trend")}">Trend test${info(id("trend") + "-help",
                "Compares each point with the value the slope of the interval before it predicts, in place of its " +
                "neighbour's, so that a steady slope adds no points.")}</label><input id="${id("trend")}" type="checkbox">` +
            "</div>" +
            `<div class="buttons dialog-buttons"><button id="${id("close")}" type="button">Close</button></div>` +
            "</dialog>");
        const $ = name => document.getElementById(id(name));
        const dialog = $("dialog");
        const controls = () => [...dialog.querySelectorAll("input"), ...dialog.querySelectorAll("select")];
        const numberOf = (name, key, whole) => {
            const f = $(name), v = Number(f.value);
            const ok = f.value !== "" && Number.isFinite(v) && (typeof f.checkValidity !== "function" || f.checkValidity());
            if (ok) last[key] = whole ? Math.round(v) : v;
            return last[key];
        };
        function value() {
            const s = {on: box.checked};
            for (const [name, key] of fields) s[key] = numberOf(name, key, key === "cap" || key === "finest");
            s.phase = $("phase").checked;
            s.phase_deg = numberOf("phase-deg", "phase_deg", false);
            s.trend = $("trend").checked;
            if (sweeps) s.quantity = $("quantity").value;
            return s;
        }
        function set(s) {
            if (!s || typeof s !== "object") return;
            const put = (f, v) => {
                if (v === undefined || v === null || document.activeElement === f) return;
                if (f.type === "checkbox") f.checked = v === true;
                else if (f.tagName === "SELECT") {
                    if ([...f.options].some(o => o.value === String(v))) f.value = String(v);
                } else if (String(v) !== f.value) f.value = String(v);
            };
            put(box, s.on);
            for (const [name, key] of fields) put($(name), s[key]);
            put($("phase"), s.phase);
            put($("phase-deg"), s.phase_deg);
            put($("trend"), s.trend);
            if (sweeps) put($("quantity"), s.quantity);
            showPhase();
        }
        function valid() {
            const inputs = [...dialog.querySelectorAll("input")].filter(f => f.type === "number" && !f.disabled);
            const bad = inputs.find(f => typeof f.checkValidity === "function" && !f.checkValidity());
            if (!bad) return true;
            if (!dialog.open) open();
            if (typeof bad.reportValidity === "function") bad.reportValidity();
            return false;
        }
        // the phase step only with the phase test, or with the phase compared
        function showPhase() {
            const used = $("phase").checked || (sweeps && $("quantity").value === "phase");
            $("phase-deg").disabled = !used || dialog.dataset.off === "1";
        }
        function disable(off) {
            if ((dialog.dataset.off === "1") === off) return;
            dialog.dataset.off = off ? "1" : "";
            for (const f of controls()) f.disabled = off;
            if (!off) showPhase();
        }
        const changed = () => { showPhase(); for (const fn of listeners) fn(); };
        box.addEventListener("change", changed);
        for (const f of controls()) f.addEventListener("change", changed);
        // below the gear, from its left edge rightwards, over the plots rather than the form, inside the window
        function open() {
            const r = gear.getBoundingClientRect();
            dialog.show();
            const w = dialog.offsetWidth || 300;
            const width = globalThis.innerWidth || 1280;
            dialog.style.left = `${Math.max(8, Math.min(r.left, width - w - 8))}px`;
            dialog.style.top = `${r.bottom + 4}px`;
        }
        gear.addEventListener("click", () => { if (dialog.open) dialog.close(); else open(); });
        $("close").addEventListener("click", () => dialog.close());
        document.addEventListener("keydown", e => {
            if (e.key !== "Escape" || e.defaultPrevented) return;
            if (dialog.open) dialog.close();
        });
        showPhase();
        return {value, set, valid, disable, close: () => { if (dialog.open) dialog.close(); },
                onChange: fn => listeners.push(fn)};
    }

    globalThis.ScmRefine = {mount, DEFAULTS};
})();
