"""Design A of plan Section 173.2, the automatic level's target in the page's units: auto_level_ui.js gains the mount
option units(hold) and the method syncUnits(), its level fields keeping their values in dBFS and shown in the units the
page gives for each (the target's information tip saying so), and fra.js gives the target the offset and unit of the
input held through CalUnits, re-expressed with the level fields and when the response or reference input changes.
Exact replacements found once; the files keep their CRLF line ends.

    python edit_auto_level_units.py REPOSITORY_ROOT
"""
import sys
from pathlib import Path

WEB = Path(sys.argv[1]) / "frontend" / "web"

POPUP = [
    # the header's list of what mount returns
    ("""//   close()        the popup shut
//   onChange(fn)   fn() at each change of a field of the popup""",
     """//   close()        the popup shut
//   onChange(fn)   fn() at each change of a field of the popup
//   syncUnits()    the level fields re-expressed in the units the page gives now (mount's units; framework_plan.md,
//                  Section 173.2), as after a change of the page's units or of an input's channel"""),
    ("""    // prefix: the page's ("fra", "imp", "sw"); gear: the gear button; levels: the level fields that show Auto; others:
    // fields disabled while it is on (the Sweeps page's level step); holds: [value, label] of the inputs offered; hold:
    // the page's default; holdHelp: the information tip of Input held
    function mount({prefix, gear, levels, others = [], holds, hold, holdHelp}) {""",
     """    // prefix: the page's ("fra", "imp", "sw"); gear: the gear button; levels: the level fields that show Auto; others:
    // fields disabled while it is on (the Sweeps page's level step); holds: [value, label] of the inputs offered; hold:
    // the page's default; holdHelp: the information tip of Input held; units(hold): the popup's level fields in the
    // page's units, {target: {db, unit}, ...}, db the offset added to a level in dBFS (framework_plan.md, Section
    // 173.2), a field it leaves out, or a page without it, in dBFS
    function mount({prefix, gear, levels, others = [], holds, hold, holdHelp, units}) {"""),
    ("""                valid: () => true, disable() {}, applies(yes) { used = yes; }, allowHolds(v) { allowed = v; },
                close() {}, onChange: fn => listeners.push(fn),""",
     """                valid: () => true, disable() {}, applies(yes) { used = yes; }, allowHolds(v) { allowed = v; },
                close() {}, onChange: fn => listeners.push(fn), syncUnits() {},"""),
    ("""             "The level held at the input, the peak of the fundamental. A point is measured again at the stimulus " +""",
     """             "The level held at the input: the peak of the fundamental in dBFS, or in the page's units its rms " +
             "level through the calibration of the input held. A point is measured again at the stimulus " +"""),
    ("""            `<label for="${id(name)}">${label}${info(id(name) + "-help", help)}</label>` +""",
     """            `<label for="${id(name)}"><span id="${id(name)}-label">${label}</span>` +
            `${info(id(name) + "-help", help)}</label>` +"""),
    ("""        const box = $("on"), held = $("hold");
        held.value = last.hold;""",
     """        const box = $("on"), held = $("hold");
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
        held.addEventListener("change", syncUnits);  // before the popup's other listeners, which read the fields"""),
    # value(): the level fields in dBFS
    ("""    const numberOf = (name, key, whole) => {
            const f = $(name), v = Number(f.value);
            const ok = f.value !== "" && Number.isFinite(v) &&
                (typeof f.checkValidity !== "function" || f.checkValidity());
            if (ok) last[key] = whole ? Math.round(v) : v;
            return last[key];
        };""",
     """    const numberOf = (name, key, whole) => {
            const f = $(name), v = Number(f.value);
            const ok = f.value !== "" && Number.isFinite(v) &&
                (typeof f.checkValidity !== "function" || f.checkValidity());
            if (ok) last[key] = BASE[name] ? (conv[name].dbfs = dbfsOf(name)) : whole ? Math.round(v) : v;
            return last[key];
        };"""),
    ("""        function checkStart() {
            const start = Number($("start").value), ceiling = Number($("ceiling").value);""",
     """        function checkStart() {
            const start = dbfsOf("start"), ceiling = dbfsOf("ceiling");"""),
    ("""            put(box, s.on);
            put(held, s.hold);
            for (const [name, key] of fields) put($(name), s[key]);""",
     """            put(box, s.on);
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
            }"""),
    ("""            const inputs = [...dialog.querySelectorAll("input")].filter(f => f.type === "number" && !f.disabled);
            const start = Number($("start").value), ceiling = Number($("ceiling").value);""",
     """            const inputs = [...dialog.querySelectorAll("input")].filter(f => f.type === "number" && !f.disabled);
            const start = dbfsOf("start"), ceiling = dbfsOf("ceiling");"""),
    ("""        show();
        return {value, set, valid, disable, applies, allowHolds, close: () => { if (dialog.open) dialog.close(); },
                onChange: fn => listeners.push(fn)};""",
     """        show();
        syncUnits();
        return {value, set, valid, disable, applies, allowHolds, close: () => { if (dialog.open) dialog.close(); },
                onChange: fn => listeners.push(fn), syncUnits};"""),
]

FRA = [
    ("""const autoUi = ScmAutoLevel.mount({prefix: "fra", gear: el("auto-gear"), levels: [el("level")],
                                   holds: [["response", "Response"], ["reference", "Reference"]],
                                   hold: "response"});""",
     """const autoUi = ScmAutoLevel.mount({prefix: "fra", gear: el("auto-gear"), levels: [el("level")],
                                   holds: [["response", "Response"], ["reference", "Reference"]],
                                   hold: "response", units: hold => heldUnits(hold)});
// The automatic level's target in the page's units (framework_plan.md, Section 173.2, design A): the offset from dBFS
// and the unit of the input held, its factor K for dBV and dBu (Eq. 76) or its L_FS for dB SPL (Eq. 79), and dBFS
// for an input without them; the popup keeps the target in dBFS and sends it so (Eq. 570).
function heldUnits(hold) {
    const ch = Number(el(hold === "reference" ? "reference" : "response").value);
    const db = Number.isInteger(ch) && ch >= 0 ? CalUnits.offset(ch, "input") : null;
    return {target: db === null || db === undefined ? {db: 0, unit: "dBFS"} :
        {db, unit: CalUnits.levelUnit(ch, "input")}};
}
for (const id of ["response", "reference"]) el(id).addEventListener("change", () => autoUi.syncUnits());"""),
    ("""        if (shown !== null) f.input.value = String(shown);
    }
}""",
     """        if (shown !== null) f.input.value = String(shown);
    }
    autoUi.syncUnits();  // the automatic level's target in the units of the input held (Section 173.2)
}"""),
]


def apply(path, edits):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in edits:
        n = s.count(old)
        if n != 1:
            sys.exit(f"{path.name}: found {n} times: {old[:70]!r}")
        s = s.replace(old, new)
    path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", path.name)


apply(WEB / "auto_level_ui.js", POPUP)
apply(WEB / "fra.js", FRA)
