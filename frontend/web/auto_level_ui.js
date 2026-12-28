// The automatic level's gear on the FRA, Impedance and Sweeps pages (framework_plan.md, Section 143.7; interfaces.md,
// Sections 13.11 and 26.3). A page puts a gear button beside its level field; ScmAutoLevel.mount builds the popup that
// the gear opens, not modal (show(); Close and Escape shut it, as the pages' other floating dialogs): the tick box that
// switches the automatic level on and its settings, each with its information tip. While it is on, each level field
// shows Auto, greyed: a disabled field in its place, the field itself kept with its value (hidden), so that the page
// reads and keeps it as before. The page's markup puts each level field in a span of class auto-level-row, the gear
// beside the first, which the Auto field joins. Returns:
//   value()        the settings as the start message, the kept form and the presets carry them: {on, hold,
//                  target_dbfs, band_db, ceiling_dbfs, other_ceiling_dbfs, start_dbfs, tries}; a field left empty or
//                  out of its range gives its last valid value
//   set(s)         the gateway's settings into the popup, field by field, the one with the focus left as typed
//   valid()        whether the popup's fields hold valid values (the start at or under the stimulus ceiling); if not,
//                  the popup opens and the browser says which
//   disable(off)   the popup's fields disabled while the page's form is
//   applies(yes)   whether the page's present measurement uses it (the FRA's stepped sine): the level fields show Auto
//                  only then, the setting kept either way
//   allowHolds(v)  the inputs the page can hold now (the FRA's reference input only with two inputs); a hold chosen
//                  outside them reads as the first of them
//   close()        the popup shut
//   onChange(fn)   fn() at each change of a field of the popup
//   syncUnits()    the level fields re-expressed in the units the page gives now (mount's units; framework_plan.md,
//                  Section 173.2), as after a change of the page's units or of an input's channel
// It is loaded before the page's own script and header.js, which binds the information icons it adds. Where the
// document cannot take markup (a page check's stand-in), no popup is built and the settings keep their defaults.
"use strict";

(() => {
    // Section 143.7's defaults, the user's: off, a target of -1 dBFS, a band of +-2 dB, ceilings of -0.5 dBFS on the
    // stimulus and on the other input, a start of -15.5 dBFS (the ceiling less 15 dB, its own value), 4 measurements
    const DEFAULTS = {on: false, hold: "response", target_dbfs: -1, band_db: 2, ceiling_dbfs: -0.5,
                      other_ceiling_dbfs: -0.5, start_dbfs: -15.5, tries: 4};
    const info = (id, text) => `<button type="button" class="info" id="${id}-i" data-info="${id}" ` +
        `aria-label="Information">&#xE946;</button><span id="${id}" class="info-pop" popover="manual">${text}</span>`;
    const LEVEL = 'data-negative-level max="0" min="-200" step="0.5"';  // dBFS: a positive entry turns negative

    // prefix: the page's ("fra", "imp", "sw"); gear: the gear button; levels: the level fields that show Auto; others:
    // fields disabled while it is on (the Sweeps page's level step); holds: [value, label] of the inputs offered; hold:
    // the page's default; holdHelp: the information tip of Input held; units(hold): the popup's level fields in the
    // page's units, {target: {db, unit}, ...}, db the offset added to a level in dBFS (framework_plan.md, Section
    // 173.2), a field it leaves out, or a page without it, in dBFS
    function mount({prefix, gear, levels, others = [], holds, hold, holdHelp, units}) {
        const id = name => `${prefix}-auto-${name}`;
        let last = {...DEFAULTS, hold: hold ?? DEFAULTS.hold};  // the last valid values
        let used = true;                                       // applies()
        let allowed = holds.map(h => h[0]);                    // allowHolds()
        const listeners = [];
        const heldOf = h => (allowed.includes(h) ? h : allowed[0]);
        if (!(document.body && typeof document.body.insertAdjacentHTML === "function")) {
            return {
                value: () => ({...last, hold: heldOf(last.hold)}),
                set: s => {
                    if (!s || typeof s !== "object") return;
                    for (const k of Object.keys(DEFAULTS)) if (s[k] !== undefined && s[k] !== null) last[k] = s[k];
                },
                valid: () => true, disable() {}, applies(yes) { used = yes; }, allowHolds(v) { allowed = v; },
                close() {}, onChange: fn => listeners.push(fn), syncUnits() {},
            };
        }
        const fields = [
            ["target", "target_dbfs", "Target (dBFS)", LEVEL, DEFAULTS.target_dbfs,
             "The level held at the input: the peak of the fundamental in dBFS, or in the page's units its rms " +
             "level through the calibration of the input held. A point is measured again at the stimulus " +
             "level that brings it there (L<sub>out</sub> + L<sub>target</sub> − L<sub>in</sub>) until it lies in " +
             "the band."],
            ["band", "band_db", "Band (± dB)", 'min="0.1" max="40" step="0.1"', DEFAULTS.band_db,
             "A point whose level held lies within the target ± the band is kept. The HP 35665A and 35670A default " +
             "to ±2 dB."],
            ["ceiling", "ceiling_dbfs", "Stimulus ceiling (dBFS)", LEVEL, DEFAULTS.ceiling_dbfs,
             "The stimulus never goes above it. A point that needs more is kept at the ceiling and marked."],
            ["other", "other_ceiling_dbfs", "Other input's ceiling (dBFS)", LEVEL, DEFAULTS.other_ceiling_dbfs,
             "The stimulus is never raised past the level that puts the input not held above this level. A point it " +
             "stops is kept there and marked."],
            ["start", "start_dbfs", "Start level (dBFS)", LEVEL, DEFAULTS.start_dbfs,
             "The first point's stimulus level, at or under the ceiling; each later point starts from the level the " +
             "point before called for, as HP's analysers do."],
            ["tries", "tries", "Measurements a point", 'min="0" max="100" step="1"', DEFAULTS.tries,
             "The most measurements of one point, the first included; the last is then kept and marked. 0: no count. " +
             "A measurement in which an input reaches full scale is never kept: the stimulus is lowered at once, and " +
             "a point still overflowing at its last measurement is left out, marked clipped."],
        ];
        const numberRow = ([name, , label, attrs, value, help]) =>
            `<label for="${id(name)}"><span id="${id(name)}-label">${label}</span>` +
            `${info(id(name) + "-help", help)}</label>` +
            `<input id="${id(name)}" type="number" ${attrs} value="${value}" required>`;
        document.body.insertAdjacentHTML("beforeend",
            `<dialog id="${id("dialog")}" class="floating refine-dialog auto-level-dialog" ` +
            `aria-labelledby="${id("title")}"><h2 id="${id("title")}">Automatic level</h2>` +
            '<div class="form">' +
            `<label for="${id("on")}">On${info(id("on") + "-help",
                "Each point's stimulus level set from what the point measured, as HP's dynamic signal analysers set " +
                "their source level: one input held at the target within the band. The level field then shows Auto; " +
                "each point's stimulus level is kept with the result and drawn.")}</label>` +
            // the focus on opening (the dialog's focusing steps), not on the information icon before it, whose focus
            // would show its bubble at once
            `<input id="${id("on")}" type="checkbox" autofocus>` +
            `<label for="${id("hold")}">Input held${info(id("hold") + "-help", holdHelp ??
                "The input whose level is held at the target: the response input (the device's output) or the " +
                "reference input (its input). The other input never goes above its own ceiling.")}` +
            `</label><select id="${id("hold")}">` +
            holds.map(([v, label]) => `<option value="${v}">${label}</option>`).join("") + "</select>" +
            fields.map(numberRow).join("") +
            "</div>" +
            `<div class="buttons dialog-buttons"><button id="${id("close")}" type="button">Close</button></div>` +
            "</dialog>");
        const $ = name => document.getElementById(id(name));
        const dialog = $("dialog");
        const box = $("on"), held = $("hold");
        held.value = last.hold;

        // The level fields in the page's units (framework_plan.md, Section 173.2), as the page's level field is shown
        // (syncLevelFields in fra.js): each keeps its value in dBFS and shows it plus the offset the page gives for it,
        // its label naming the unit and its limits of -200 to 0 dBFS moved with the offset, rounded outwards to the
        // 0.01 dB shown; a change of the units or of the input held re-expresses it and never changes what is held or
        // played, and a value re-expressed and not edited is sent as it was set in dBFS.
        const BASE = {target: "Target", ceiling: "Stimulus ceiling", other: "Other input's ceiling",
                      start: "Start level"};
        const conv = Object.fromEntries(Object.keys(BASE).map(n => [n, {db: 0, unit: "dBFS",
                                                                        dbfs: Number($(n).value)}]));
        const shownOf = (c, dbfs) => Math.round(100 * (dbfs + c.db)) / 100;
        // the field's own step of 0.5 dB in dBFS while its value lies on it (counted from the minimum, -200), "any" in
        // other units or for a value set between the steps, as the level field's (syncLevelFields)
        function stepOf(name) {
            const c = conv[name], v = Number($(name).value);
            const fs = c.db === 0 && c.unit === "dBFS";
            const onGrid = $(name).value === "" || (Number.isFinite(v) && Math.abs(2 * v - Math.round(2 * v)) < 1e-6);
            const step = fs && onGrid ? "0.5" : "any";
            if ($(name).step !== step) $(name).step = step;
        }
        function dbfsOf(name) {  // NaN for a field left empty
            const c = conv[name], text = $(name).value, v = Number(text);
            if (text === "" || !Number.isFinite(v)) return NaN;
            const d = Number.isFinite(c.dbfs) && Math.abs(v - (c.dbfs + c.db)) < 0.006 ? c.dbfs : v - c.db;
            return Math.min(0, Math.max(-200, d));
        }
        for (const name of Object.keys(BASE))
            $(name).addEventListener("input", () => {
                const v = Number($(name).value);
                if ($(name).value !== "" && Number.isFinite(v)) conv[name].dbfs = v - conv[name].db;
            });
        function syncUnits() {
            const map = (typeof units === "function" ? units(heldOf(held.value)) : null) || {};
            for (const name of Object.keys(BASE)) {
                const o = map[name] && Number.isFinite(map[name].db) && map[name].unit ? map[name] :
                    {db: 0, unit: "dBFS"};
                const c = conv[name], f = $(name);
                if (o.db === c.db && o.unit === c.unit) continue;
                const dbfs = dbfsOf(name);
                if (Number.isFinite(dbfs)) c.dbfs = dbfs;
                c.db = o.db;
                c.unit = o.unit;
                const fs = c.db === 0 && c.unit === "dBFS";
                $(name + "-label").textContent = `${BASE[name]} (${c.unit})`;
                f.min = fs ? "-200" : String(Math.floor(100 * (c.db - 200)) / 100);
                f.max = fs ? "0" : String(Math.ceil(100 * c.db) / 100);
                if (Number.isFinite(c.dbfs) && document.activeElement !== f) f.value = String(shownOf(c, c.dbfs));
                stepOf(name);
            }
        }
        held.addEventListener("change", syncUnits);  // before the popup's other listeners, which read the fields
        const controls = () => [...dialog.querySelectorAll("input"), ...dialog.querySelectorAll("select")];

        // each level field's stand-in, "Auto", greyed, after it in the row the page puts the field in (a span of class
        // auto-level-row, with the gear beside the first); the class auto-level-hide hides one of the two (style.css)
        const hide = (e, on) => {
            const classes = e.className.split(/\s+/).filter(c => c && c !== "auto-level-hide");
            const next = (on ? [...classes, "auto-level-hide"] : classes).join(" ");
            if (e.className !== next) e.className = next;
        };
        const twins = levels.map(field => {
            const twin = document.createElement("input");
            twin.type = "text";
            twin.id = field.id + "-auto";
            twin.value = "Auto";
            twin.disabled = true;
            twin.title = "Set by the automatic level (the gear's settings)";
            twin.setAttribute("aria-label", "Automatic level");
            twin.className = "auto-level-hide";
            field.after(twin);
            return twin;
        });
        function show() {
            const auto = box.checked && used;
            levels.forEach((field, k) => {
                hide(field, auto);
                hide(twins[k], !auto);
            });
            for (const f of others) if (f.disabled !== auto) f.disabled = auto;
        }

        const numberOf = (name, key, whole) => {
            const f = $(name), v = Number(f.value);
            const ok = f.value !== "" && Number.isFinite(v) &&
                (typeof f.checkValidity !== "function" || f.checkValidity());
            if (ok) last[key] = BASE[name] ? (conv[name].dbfs = dbfsOf(name)) : whole ? Math.round(v) : v;
            return last[key];
        };
        // the start at or under the stimulus ceiling (the engine's rule, auto_level.h)
        function checkStart() {
            const start = dbfsOf("start"), ceiling = dbfsOf("ceiling");
            $("start").setCustomValidity?.(Number.isFinite(start) && Number.isFinite(ceiling) && start > ceiling ?
                "At most the stimulus ceiling." : "");
        }
        function value() {
            checkStart();
            const s = {on: box.checked, hold: heldOf(held.value)};
            for (const [name, key] of fields) s[key] = numberOf(name, key, key === "tries");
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
            put(held, s.hold);
            syncUnits();  // the input held may have changed the target's units
            for (const [name, key] of fields) {
                const v = s[key];
                if (!BASE[name] || v === undefined || v === null || !Number.isFinite(Number(v))) put($(name), v);
                else if (document.activeElement !== $(name)) {  // a level in dBFS, shown in the field's units
                    conv[name].dbfs = Number(v);
                    const shown = String(shownOf(conv[name], Number(v)));
                    if ($(name).value !== shown) $(name).value = shown;
                    stepOf(name);
                }
            }
            checkStart();
            show();
        }
        function valid() {
            checkStart();
            const inputs = [...dialog.querySelectorAll("input")].filter(f => f.type === "number" && !f.disabled);
            const start = dbfsOf("start"), ceiling = dbfsOf("ceiling");
            // the start's rule tested here too, where a field cannot say it (no checkValidity)
            const bad = inputs.find(f => typeof f.checkValidity === "function" && !f.checkValidity()) ??
                (start > ceiling ? $("start") : null);
            if (!bad) return true;
            if (!dialog.open) open();
            if (typeof bad.reportValidity === "function") bad.reportValidity();
            return false;
        }
        function disable(off) {
            if ((dialog.dataset.off === "1") === off) return;
            dialog.dataset.off = off ? "1" : "";
            for (const f of controls()) f.disabled = off;
        }
        function applies(yes) {
            if (used === yes) return;
            used = yes;
            show();
        }
        function allowHolds(values) {
            if (values.join() === allowed.join()) return;
            allowed = values.slice();
            for (const o of held.options) o.disabled = !allowed.includes(o.value);
            if (!allowed.includes(held.value)) held.value = allowed[0];
        }
        const changed = () => { checkStart(); show(); for (const fn of listeners) fn(); };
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
        show();
        // the units are left to the page's first syncUnits(), made once its state exists: its callback may read what
        // the page declares after mounting the popup
        return {value, set, valid, disable, applies, allowHolds, close: () => { if (dialog.open) dialog.close(); },
                onChange: fn => listeners.push(fn), syncUnits};
    }

    // The words for a point's mark (row 12 of the stepped table, a Sweeps point's auto_level_mark; auto_level.h)
    const MARKS = ["in the band", "at a ceiling", "turned back", "at the count of measurements",
                   "left out: clipped"];
    globalThis.ScmAutoLevel = {mount, DEFAULTS, MARKS};
})();
