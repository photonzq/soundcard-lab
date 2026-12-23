"""The automatic level in the FRA, Sweeps and Impedance pages' scripts (framework_plan.md, Section 143.7): each page
mounts auto_level_ui.js's gear and popup, sends the settings in its start message (FRA, Sweeps) or as its settings
(Impedance), keeps them in the gateway's kept form and follows them back. The FRA page draws each point's drive (row 11
of the stepped table) in a Drive level panel with the points the automatic level kept outside the band ringed in the
warning colour and those it left out in the error colour, names the mark at the cursor, says "the automatic level" with
the drives' range in the result bar, and writes the drive and the mark into its CSV. The Sweeps page counts one level
while it is on, names the inner sweep "Automatic level", draws the drive as a quantity (Drive level) shown for a sweep
made with it, rings the marked points there, names the mark at the cursor, and writes the mark into its CSV. Exact text
replacements, each checked to occur once; a second run changes nothing. Line ends kept.

Usage: python edit_auto_level_scripts.py <repository root>
"""
import pathlib
import sys

FRA = [
    # the gear and its popup
    ('const refineUi = ScmRefine.mount({prefix: "fra", box: el("refine"), gear: el("refine-gear"), sweeps: false});\n',
     'const refineUi = ScmRefine.mount({prefix: "fra", box: el("refine"), gear: el("refine-gear"), sweeps: false});\n'
     "// The automatic level's gear beside the level field (auto_level_ui.js; framework_plan.md, Section 143.7): a stepped\n"
     "// run's drive set point by point, the level field showing Auto; its settings travel in the start message, from\n"
     "// which the gateway sends code 22, and in the kept form.\n"
     'const autoUi = ScmAutoLevel.mount({prefix: "fra", gear: el("auto-gear"), levels: [el("level")],\n'
     '                                   holds: [["response", "Response"], ["reference", "Reference"]],\n'
     '                                   hold: "response"});\n'),
    # held with the form; the stepped sine's alone; the reference input only with two inputs
    ('    refineUi.disable(!available || active || pending);\n    put(start, "disabled"',
     '    refineUi.disable(!available || active || pending);\n'
     '    autoUi.disable(!available || active || pending);\n'
     '    autoUi.applies(!swept);  // the stepped sine\'s alone: the other methods\' level field shows its value\n'
     '    autoUi.allowHolds(paired ? ["response", "reference"] : ["response"]);\n'
     '    put(start, "disabled"'),
    ('    if (method.value === "stepped" && el("refine").checked && !refineUi.valid()) return;\n',
     '    if (method.value === "stepped" && el("refine").checked && !refineUi.valid()) return;\n'
     '    if (method.value === "stepped" && autoUi.value().on && !autoUi.valid()) return;\n'),
    ("        refine: refineUi.value(),  // a stepped run's automatic refinement (interfaces.md, Section 13.7)\n",
     "        refine: refineUi.value(),  // a stepped run's automatic refinement (interfaces.md, Section 13.7)\n"
     "        auto_level: autoUi.value(),  // a stepped run's automatic level (interfaces.md, Section 13.11)\n"),
    ("    s.refine = refineUi.value();\n    s.fit = fitUi.value();\n",
     "    s.refine = refineUi.value();\n    s.auto_level = autoUi.value();\n    s.fit = fitUi.value();\n"),
    ("refineUi.onChange(() => sendSettings());  // the popup lies outside the form\n",
     "refineUi.onChange(() => sendSettings());  // the popup lies outside the form\n"
     "autoUi.onChange(() => sendSettings());    // so does the automatic level's\n"),
    ('        if (key === "refine") {\n            refineUi.set(v);\n            return;\n        }\n',
     '        if (key === "refine") {\n            refineUi.set(v);\n            return;\n        }\n'
     '        if (key === "auto_level") {\n            autoUi.set(v);\n            return;\n        }\n'),
    # the Drive level plot
    ('    {id: "snr", unit: "dB", rows: [10]},\n',
     '    {id: "snr", unit: "dB", rows: [10]},\n'
     "    // the drive each point of a stepped run was measured at, set by the automatic level (framework_plan.md,\n"
     "    // Section 143.7): row 11, with the marks of row 12 drawn over it\n"
     '    {id: "drive", unit: "dBFS", rows: [11]},\n'),
    ("// The secondary plots fold to their heading (Coherence, SNR, Distortion, Room acoustics), each remembered in this\n"
     "// browser, as the main page's plots are (app.js): the minimize button's glyph and title say what a click does.\n",
     "// The secondary plots fold to their heading (Coherence, SNR, Drive level, Distortion, Room acoustics), each remembered\n"
     "// in this browser, as the main page's plots are (app.js): the minimize button's glyph and title say what a click\n"
     "// does.\n"),
    ('const FOLDABLE = ["coherence", "snr", "distortion", "room", "sti"];',
     'const FOLDABLE = ["coherence", "snr", "drive", "distortion", "room", "sti"];'),
    ("const snrValues = data => (data ? (data.method === \"impulse\" ? data.snr_db : data.rows[10]) ?? null : null);\n",
     "const snrValues = data => (data ? (data.method === \"impulse\" ? data.snr_db : data.rows[10]) ?? null : null);\n"
     "// The automatic level's marks of a stepped result, one per point (row 12; auto_level.h's AutoLevelMark: 0 in the\n"
     "// band, 1 at a ceiling, 2 turned back, 3 at the count of measurements, 4 left out), or null for a run without it\n"
     "// (framework_plan.md, Section 143.7).\n"
     "const autoMarks = data => (data && data.method !== \"impulse\" && Array.isArray(data.rows?.[12]) &&\n"
     "                           data.rows[12].some(Number.isFinite) ? data.rows[12] : null);\n"),
    ('    put(el("snr-panel"), "hidden", !(snrValues(data) ?? []).some(Number.isFinite));\n',
     '    put(el("snr-panel"), "hidden", !(snrValues(data) ?? []).some(Number.isFinite));\n'
     '    put(el("drive-panel"), "hidden", !autoMarks(data));\n'),
    # the result bar: the drives' range in place of one level
    ("        const level = periodic && Number.isFinite(data.rms_dbfs)\n",
     "        const drives = autoMarks(data) ? data.rows[11].filter(Number.isFinite) : [];\n"
     "        const level = drives.length ? \"the automatic level, \" + Math.min(...drives).toFixed(2) + \" to \" +\n"
     "            Math.max(...drives).toFixed(2) + \" dBFS\" : periodic && Number.isFinite(data.rms_dbfs)\n"),
    # the plot's series: the drive in the measurement's colour, the marks over it
    ('            const own = (item.id === "snr" || item.id === "coherence") && last ? cssVar(historyColourVar(last.id)) : null;\n',
     '            const own = (item.id === "snr" || item.id === "coherence" || item.id === "drive") && last ?\n'
     '                cssVar(historyColourVar(last.id)) : null;\n'),
    ('                label: item.labels ? item.labels[i] : (dual && rowIndices.length > 1 ? "H" + (i + 1) + " " : ""),\n'
     '            }));\n',
     '                label: item.labels ? item.labels[i] : (dual && rowIndices.length > 1 ? "H" + (i + 1) + " " : ""),\n'
     '            }));\n'
     '            if (item.id === "drive") {\n'
     "                // the automatic level's marks (Section 143.7): a ring in the warning colour where a point was kept\n"
     "                // outside the band, a dot in the error colour where it was left out, its input still clipped; each\n"
     "                // a series of its one point, drawn as its marker with no line to the next\n"
     "                const marks = autoMarks(result) ?? [], drive = rows[11] ?? [];\n"
     "                for (const [n, m] of marks.entries())\n"
     "                    if (m >= 1 && m <= 4 && Number.isFinite(drive[n]))\n"
     '                        series.push({f: [frequencies[n]], v: [drive[n]],\n'
     '                                     colour: cssVar(m === 4 ? "--error" : "--warning"), dash: false,\n'
     '                                     hollow: m !== 4, swept, label: ""});\n'
     "            }\n"),
    # the readout: the drive, then the mark in words
    ('            if (noise) val.push("noise " + fnum(Number.isFinite(noise[at]) ? noise[at] : null, 4, 2, true));\n',
     '            if (noise) val.push("noise " + fnum(Number.isFinite(noise[at]) ? noise[at] : null, 4, 2, true));\n'
     "            // the drive with its unit, then how the automatic level ended the point (the marks' series repeat it)\n"
     '            if (item.id === "drive") {\n'
     "                val.length = 1;\n"
     '                val[0] += " " + item.unit;\n'
     "                const mark = autoMarks(result)?.[at];\n"
     "                if (Number.isFinite(mark)) val.push(ScmAutoLevel.MARKS[mark] ?? \"\");\n"
     "            }\n"),
    ('                    ", " + val.join(", ") + " " + item.unit);\n',
     '                    ", " + val.join(", ") + (item.id === "drive" ? "" : " " + item.unit));\n'),
    # the CSV
    ('        headers += ",snr_db";\n        rows.push(snr);\n    }\n',
     '        headers += ",snr_db";\n        rows.push(snr);\n    }\n'
     "    const marks = autoMarks(result);  // the automatic level's drive and marks (framework_plan.md, Section 143.7)\n"
     "    if (marks) {\n"
     '        headers += ",drive_dbfs,auto_level_mark";\n'
     "        rows.push(result.rows[11], marks);\n"
     "    }\n"),
]

SWEEPS = [
    ('const refineUi = ScmRefine.mount({prefix: "sw", box: $("sw-refine"), gear: $("sw-refine-gear"), sweeps: true});\n',
     'const refineUi = ScmRefine.mount({prefix: "sw", box: $("sw-refine"), gear: $("sw-refine-gear"), sweeps: true});\n'
     "// The automatic level's gear beside Start level (auto_level_ui.js; framework_plan.md, Section 143.7): a sweep of\n"
     "// frequency at one level, each point's drive set from what it measured; both level fields show Auto, the step is\n"
     "// greyed; its settings travel in the start message and the kept form.\n"
     'const autoUi = ScmAutoLevel.mount({prefix: "sw", gear: $("sw-auto-gear"), levels: [$("sw-lstart"), $("sw-lstop")],\n'
     '                                   others: [$("sw-lstep")],\n'
     '                                   holds: [["response", "Response"], ["reference", "Reference"]],\n'
     '                                   hold: "response"});\n'),
    ('          names: ["IMD ", "d2 ", "d3 "]},\n};\n',
     '          names: ["IMD ", "d2 ", "d3 "]},\n'
     "    // the drive each point was measured at, under the automatic level only (its points carry a mark; Section 143.7)\n"
     "    drive: {series: (p, u) => [Number.isInteger(p.auto_level_mark) ? p.level_dbfs + u.output.db : null],\n"
     "            unit: u => u.output.unit, names: [\"\"]},\n"
     "};\n"),
    ("function levelCount() {\n    const a = num(\"sw-lstart\")",
     "function levelCount() {\n"
     "    if (autoUi.value().on) return 1;  // one level, the automatic level's (Section 143.7)\n"
     "    const a = num(\"sw-lstart\")"),
    ("        refine: refineUi.value(),\n    };\n}\n",
     "        refine: refineUi.value(),\n        auto_level: autoUi.value(),\n    };\n}\n"),
    ('    if ($("sw-refine").checked && !refineUi.valid()) return;\n',
     '    if ($("sw-refine").checked && !refineUi.valid()) return;\n'
     "    if (autoUi.value().on && !autoUi.valid()) return;\n"),
    ("    const levels = Array.from({length: nl}, (_, i) => m.levels.start_dbfs + i * m.levels.step_db);\n",
     "    const levels = m.auto_level?.on ? [m.auto_level.start_dbfs] :\n"
     "        Array.from({length: nl}, (_, i) => m.levels.start_dbfs + i * m.levels.step_db);\n"),
    ("    refineUi.disable(active || pending);\n",
     "    refineUi.disable(active || pending);\n"
     "    autoUi.disable(active || pending);\n"
     '    autoUi.allowHolds($("sw-reference").value === "" ? ["response"] : ["response", "reference"]);\n'),
    ('harmonics: n("sw-harmonics"), thdn_target_pct: n("sw-target"), stops, refine: refineUi.value()};',
     'harmonics: n("sw-harmonics"), thdn_target_pct: n("sw-target"), stops, refine: refineUi.value(),\n'
     "            auto_level: autoUi.value()};"),
    ('            refineUi.set(v);\n        } else if (key === "outputs"',
     '            refineUi.set(v);\n        } else if (key === "auto_level" && v) {\n            autoUi.set(v);\n'
     '        } else if (key === "outputs"'),
    ("refineUi.onChange(sendSetup);  // its tick box and the popup's fields\n",
     "refineUi.onChange(sendSetup);  // its tick box and the popup's fields\n"
     "autoUi.onChange(() => { sendSetup(); showFields(); });  // the popup's fields; the count of steps follows\n"),
    # the ring of a marked point on the Drive level plot, and the mark at the cursor
    ("        // a dot per point, the curve's dots in one path filled once, series by series; a ring where the point clipped\n"
     "        // or a stop rule acted, over the dots before it, as when each dot was filled on its own\n",
     "        // a dot per point, the curve's dots in one path filled once, series by series; a ring where the point clipped\n"
     "        // or a stop rule acted, or, on the Drive level plot, where the automatic level kept it outside the band,\n"
     "        // over the dots before it, as when each dot was filled on its own\n"),
    ("                if (!line.pts[i].clipped && !line.pts[i].stopped_by) continue;\n",
     "                const pt = line.pts[i];\n"
     "                if (!pt.clipped && !pt.stopped_by && !(item.q === \"drive\" && pt.auto_level_mark >= 1)) continue;\n"),
    ("            (q.stopped_by ? `, stopped (${STOP_WORDS[q.stopped_by]})` : \"\"));\n",
     "            (q.stopped_by ? `, stopped (${STOP_WORDS[q.stopped_by]})` : \"\") +\n"
     "            (item.q !== \"drive\" || !(q.auto_level_mark >= 1) ? \"\" :\n"
     "                q.auto_level_mark === 4 ? \", left out\" : \", \" + ScmAutoLevel.MARKS[q.auto_level_mark]));\n"),
    # the inner sweep's name, the Drive level panel shown only for a sweep made with the automatic level
    ('    if (s.order === "freqs_inner") {\n        const lv = (s.levels_dbfs || [])[outer];\n',
     '    if (s.order === "freqs_inner") {\n'
     '        if (s.auto_level?.on) return "Automatic level";  // each point at its own drive (Section 143.7)\n'
     "        const lv = (s.levels_dbfs || [])[outer];\n"),
    ('    for (const box of document.querySelectorAll("[data-q]")) put($("sw-p-" + box.dataset.q), "hidden", !box.checked);\n'
     "    markPlots();\n}\n",
     '    for (const box of document.querySelectorAll("[data-q]")) put($("sw-p-" + box.dataset.q), "hidden", !box.checked);\n'
     "    showDrivePanel();\n"
     "    markPlots();\n}\n"
     "// The Drive level plot, ticked in Plots, only for a sweep made with the automatic level, whose points carry their\n"
     "// marks (framework_plan.md, Section 143.7).\n"
     "function showDrivePanel() {\n"
     "    const r = shown();\n"
     '    put($("sw-p-drive"), "hidden",\n'
     '        !$("sw-q-drive").checked || !r?.points?.some(p => Number.isInteger(p.auto_level_mark)));\n'
     "}\n"),
    ("function redraw() {\n    if (hiddenNow()) return;\n    showState();\n    markPlots();\n",
     "function redraw() {\n    if (hiddenNow()) return;\n    showState();\n    showDrivePanel();\n    markPlots();\n"),
    # the CSV: the mark after stopped_by, for a sweep made with the automatic level
    ('    const head = ["index", "outer", "level_dbfs",',
     "    const marked = r.points.some(p => Number.isInteger(p.auto_level_mark));  // the automatic level (Section 143.7)\n"
     '    const head = ["index", "outer", "level_dbfs",'),
    ('"clipped", "break", "stopped_by", ...extra.map(([h]) => h),',
     '"clipped", "break", "stopped_by", ...(marked ? ["auto_level_mark"] : []), ...extra.map(([h]) => h),'),
    ("p.clipped, p.break === true, p.stopped_by, ...extra.map(([, f]) => f(p))].map(v).join(\",\")",
     "p.clipped, p.break === true, p.stopped_by, ...(marked ? [p.auto_level_mark] : []),\n"
     "                    ...extra.map(([, f]) => f(p))].map(v).join(\",\")"),
]

IMPEDANCE = [
    ('function settings(m) { send({action: "settings", ...m}); }\n',
     'function settings(m) { send({action: "settings", ...m}); }\n'
     "// The automatic level's gear beside the level field (auto_level_ui.js; framework_plan.md, Section 143.7): each\n"
     "// sweep's drive set point by point, the current through the device held by default (U1 - U2, the voltage across\n"
     "// R), so that the impedance is measured at a constant current; its settings go to the gateway as the page's others.\n"
     'const autoUi = ScmAutoLevel.mount({prefix: "imp", gear: $("auto-gear"), levels: [$("level")],\n'
     '    holds: [["difference", "Current"], ["response", "U2"], ["reference", "U1"]], hold: "difference",\n'
     '    holdHelp: "What is held at the target: the current through the device, as U1 − U2, the voltage across the " +\n'
     '        "reference resistor R, which is the current times R, so that the impedance is measured at a constant " +\n'
     '        "current; U2, the voltage across the device; or U1, the drive at the resistor\'s top. The inputs not held " +\n'
     '        "never go above their ceiling."});\n'
     "autoUi.onChange(() => { if (autoUi.valid()) settings({auto_level: autoUi.value()}); });\n"),
    ('    setVal($("level"), c.dbfs);\n',
     '    setVal($("level"), c.dbfs);\n'
     "    autoUi.set(c.auto_level);  // the automatic level's settings (Section 143.7)\n"),
]

# the page checks load auto_level_ui.js where the pages do, before the page's own script; the FRA page's check of the
# Drive level panel, the result bar and the CSV, and of the setting sent and kept
FRA_CHECK = [
    ('                 "refine_ui.js", "polezero.js",', '                 "refine_ui.js", "auto_level_ui.js",\n                 "polezero.js",'),
    ("{\n    // The magnitude's automatic range may shrink to +-0.1 dB (the user's choice: flat interfaces): a curve within\n",
     "// The Drive level panel (framework_plan.md, Section 143.7): hidden for a stepped run without the automatic level\n"
     "// (its row 12 missing), shown with it; the result bar gives the drives' range, the CSV the drive and the marks.\n"
     "deliver({...steppedRes, rows: [...steppedRes.rows, [42.5, 61.25], [-20, -20], [null, null]]});\n"
     'check("Drive level: a stepped run without the automatic level hides the panel (1 = hidden)",\n'
     '      $("drive-panel").hidden ? 1 : 0, 1, 0);\n'
     "deliver({...steppedRes, rows: [...steppedRes.rows, [42.5, 61.25], [-12.5, -0.5], [0, 1]]});\n"
     'check("Drive level: a run with the automatic level shows the panel (1 = shown)", $("drive-panel").hidden ? 0 : 1,\n'
     "      1, 0);\n"
     'check("Drive level: the result bar gives the drives\' range (1 = yes)",\n'
     '      $("result-info").textContent.includes("at the automatic level, -12.50 to -0.50 dBFS") ? 1 : 0, 1, 0);\n'
     "{\n"
     "    let blob = null;\n"
     "    const kept = [sandbox.Blob, sandbox.URL];\n"
     "    sandbox.Blob = class { constructor(parts) { this.text = parts.join(\"\"); } };\n"
     "    sandbox.URL = {createObjectURL: b => { blob = b; return \"blob:fra\"; }, revokeObjectURL() {}};\n"
     '    vm.runInContext("saveResultCsv(result, 7)", sandbox);\n'
     "    [sandbox.Blob, sandbox.URL] = kept;\n"
     "    const lines = blob ? csvSplit(blob.text).rest : [];\n"
     '    checkText("Drive level: the CSV\'s header ends in the drive and the mark", lines[0] || "",\n'
     '              "frequency_hz,gain_db,phase_deg,thd_dbc,hd2_dbc,hd3_dbc,hd4_dbc,snr_db,drive_dbfs,auto_level_mark");\n'
     '    checkText("Drive level: the 1 kHz line, at the ceiling (mark 1)", lines[2] || "",\n'
     '              "1000,0,0,-80,-85,-90,-95,61.25,-0.5,1");\n'
     "}\n"
     "{\n    // The magnitude's automatic range may shrink to +-0.1 dB (the user's choice: flat interfaces): a curve within\n"),
    ('              on.phase === true && on.phase_deg === 45 && on.trend === false ? 1 : 0, 1, 0);\n'
     "        vm.runInContext(\"pending = false; status = {run: 0, phase: 'idle', done: 0, total: 0}\", sandbox);\n",
     '              on.phase === true && on.phase_deg === 45 && on.trend === false ? 1 : 0, 1, 0);\n'
     "        vm.runInContext(\"pending = false; status = {run: 0, phase: 'idle', done: 0, total: 0}\", sandbox);\n"
     "        // the automatic level (framework_plan.md, Section 143.7): Run sends it with the start, off with the user's\n"
     "        // defaults until the gateway's kept setting turns it on, then as kept; with one input it holds the response\n"
     "        const al = lastStart()?.auto_level;\n"
     '        check("Run sends the automatic level off with the user\'s defaults (1 = off, the response input, -1 dBFS, " +\n'
     '              "2 dB, ceilings -0.5 dBFS, start -15.5 dBFS, 4 measurements)", al && al.on === false &&\n'
     '              al.hold === "response" && al.target_dbfs === -1 && al.band_db === 2 && al.ceiling_dbfs === -0.5 &&\n'
     "              al.other_ceiling_dbfs === -0.5 && al.start_dbfs === -15.5 && al.tries === 4 ? 1 : 0, 1, 0);\n"
     '        deliver(Object.assign(stateMsg(), {fra_settings: {method: "stepped", auto_level: {on: true,\n'
     '            hold: "reference", target_dbfs: -3, band_db: 1, ceiling_dbfs: -1, other_ceiling_dbfs: -2,\n'
     "            start_dbfs: -20, tries: 6}}}));\n"
     '        $("start").click();\n'
     "        const alOn = lastStart()?.auto_level;\n"
     '        check("  and Run sends it as kept, the reference input read as the response with one input (1 = yes)",\n'
     '              alOn && alOn.on === true && alOn.hold === ($("mode").value === "pair" ? "reference" : "response") &&\n'
     "              alOn.target_dbfs === -3 && alOn.band_db === 1 && alOn.ceiling_dbfs === -1 &&\n"
     "              alOn.other_ceiling_dbfs === -2 && alOn.start_dbfs === -20 && alOn.tries === 6 ? 1 : 0, 1, 0);\n"
     "        vm.runInContext(\"pending = false; status = {run: 0, phase: 'idle', done: 0, total: 0}\", sandbox);\n"
     '        deliver(Object.assign(stateMsg(), {fra_settings: {auto_level: {on: false, hold: "response",\n'
     '            target_dbfs: -1, band_db: 2, ceiling_dbfs: -0.5, other_ceiling_dbfs: -0.5, start_dbfs: -15.5,\n'
     '            tries: 4}}}));\n'),
]
IMPEDANCE_CHECK = [('"units.js", "impedance_equations.js", "impedance.js", "save.js"])',
                    '"units.js", "impedance_equations.js",\n'
                    '                 "auto_level_ui.js", "impedance.js", "save.js"])')]
SWEEPS_CHECK = [
    ('"fra_math.js", "refine_ui.js",\n                 "sweeps.js"]',
     '"fra_math.js", "refine_ui.js",\n                 "auto_level_ui.js", "sweeps.js"]'),
    ('\nconsole.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : `${passed} of ${passed} checks pass`);\n',
     "\n// ---- the automatic level (framework_plan.md, Section 143.7; interfaces.md, Section 26.3) ---------------------------\n"
     "// The gear beside Start level, the popup beside the page (not modal; Close and Escape shut it); switched on, both\n"
     "// level fields show Auto, greyed, the step is greyed, the reference input is held only when one is chosen, and the\n"
     "// settings go to the gateway's form and the start message; the gateway's form into the popup; a result made with\n"
     "// it: the inner sweep named Automatic level, the Drive level plot shown, the marks in the CSV.\n"
     "{\n"
     "    const R = openPage({});\n"
     "    R.deliver(state());\n"
     '    const dlg = R.byId("sw-auto-dialog");\n'
     '    const hidden = id => R.byId(id).className.split(" ").includes("auto-level-hide");\n'
     '    yes("auto level: the gear beside Start level, the popup built floating beside the page",\n'
     '        !!R.byId("sw-auto-gear") && !!dlg && dlg.className.split(" ").includes("floating"));\n'
     '    R.click("sw-auto-gear");\n'
     '    yes("  the gear opens the popup, not modal", dlg.open && !dlg.modal);\n'
     '    R.key("Escape");\n'
     '    yes("  Escape shuts it", !dlg.open);\n'
     '    R.click("sw-auto-gear");\n'
     '    R.click("sw-auto-close");\n'
     '    yes("  Close shuts it", !dlg.open);\n'
     '    const icons = dlg.querySelectorAll("button.info");\n'
     '    yes(`  its settings explained behind information icons (${icons.length})`,\n'
     '        icons.length >= 8 && icons.every(b => R.byId(b.dataset.info)?.attrs.popover === "manual"));\n'
     '    yes("  off: the level fields show their values", !hidden("sw-lstart") && hidden("sw-lstart-auto") &&\n'
     '        !hidden("sw-lstop") && hidden("sw-lstop-auto") && !R.byId("sw-lstep").disabled);\n'
     '    yes("  the dBFS fields turn a positive entry negative (data-negative-level, max 0)",\n'
     '        ["target", "ceiling", "other", "start"].every(n => R.byId("sw-auto-" + n).hasAttribute("data-negative-level") &&\n'
     '                                                         R.byId("sw-auto-" + n).attrs.max === "0"));\n'
     '    R.set("sw-auto-on", true);\n'
     '    yes("  on: both level fields show Auto, greyed, and the step is greyed",\n'
     '        hidden("sw-lstart") && !hidden("sw-lstart-auto") && R.byId("sw-lstart-auto").disabled &&\n'
     '        R.byId("sw-lstart-auto").value === "Auto" && hidden("sw-lstop") && !hidden("sw-lstop-auto") &&\n'
     '        R.byId("sw-lstep").disabled);\n'
     '    yes("  the level fields keep their values", R.byId("sw-lstart").value !== "" && R.byId("sw-lstop").value !== "");\n'
     '    yes("  the reference input offered only when one is chosen", R.byId("sw-reference").value !== "" ||\n'
     '        R.byId("sw-auto-hold").options.find(o => o.value === "reference")?.disabled === true);\n'
     '    R.set("sw-auto-target", "-3");\n'
     '    const kept = R.sent.filter(m => m.type === "sweep" && m.action === "settings").at(-1)?.settings;\n'
     '    yes("  switched on and a target of -3 dBFS go to the gateway\'s form",\n'
     '        kept?.auto_level?.on === true && kept.auto_level.target_dbfs === -3);\n'
     '    R.set("sw-auto-start", "-0.2");\n'
     '    R.click("sw-start");\n'
     '    yes("  a start above the drive\'s ceiling: no start, the popup opens on it",\n'
     '        !R.sent.some(x => x.type === "sweep" && x.action === "start") && dlg.open);\n'
     '    R.set("sw-auto-start", "-15.5");\n'
     '    R.click("sw-start");\n'
     '    const m = R.sent.filter(x => x.type === "sweep" && x.action === "start").at(-1);\n'
     '    yes("  the start message carries its settings: on, the response input, -3 dBFS, 2 dB, -0.5 and -0.5 dBFS, " +\n'
     '        "-15.5 dBFS, 4 measurements",\n'
     '        m?.auto_level?.on === true && m.auto_level.hold === "response" && m.auto_level.target_dbfs === -3 &&\n'
     '        m.auto_level.band_db === 2 && m.auto_level.ceiling_dbfs === -0.5 && m.auto_level.other_ceiling_dbfs === -0.5 &&\n'
     '        m.auto_level.start_dbfs === -15.5 && m.auto_level.tries === 4);\n'
     '    R.deliver({type: "sweep_reply", action: "start", ok: false, message: "x", run: null, total: null, warning: ""});\n'
     '    R.deliver(state({sweep_settings: {auto_level: {on: false, hold: "response", target_dbfs: -6, band_db: 1,\n'
     '                                                   ceiling_dbfs: -2, other_ceiling_dbfs: -3, start_dbfs: -30,\n'
     '                                                   tries: 0}}}));\n'
     '    yes("  the gateway\'s form into the popup, and off: the level fields back",\n'
     '        !R.byId("sw-auto-on").checked && R.byId("sw-auto-target").value === "-6" &&\n'
     '        R.byId("sw-auto-band").value === "1" && R.byId("sw-auto-ceiling").value === "-2" &&\n'
     '        R.byId("sw-auto-other").value === "-3" && R.byId("sw-auto-start").value === "-30" &&\n'
     '        R.byId("sw-auto-tries").value === "0" && !hidden("sw-lstart") && !R.byId("sw-lstep").disabled);\n'
     "    // a sweep of frequency made with the automatic level: the 1 kHz point kept at the ceiling, the 10 kHz point left\n"
     "    // out (no values, clipped)\n"
     '    const aset = Object.assign({}, settings, {order: "freqs_inner", levels_dbfs: [-15.5], freqs_hz: [100, 1000, 10000],\n'
     '                                              auto_level: {on: true, hold: "response"}});\n'
     "    const ap = [point(0, 0, -1, 100), point(1, 0, -0.5, 1000), point(2, 0, -6, 10000)];\n"
     "    ap[0].auto_level_mark = 0;\n"
     "    ap[1].auto_level_mark = 1;\n"
     "    Object.assign(ap[2], {auto_level_mark: 4, clipped: true, gain_db: null, input_dbfs: null});\n"
     "    R.deliver(resultMsg({run: 12, settings: aset, total: 3, points: ap, readings: []}));\n"
     '    yes("  a result made with it: the Drive level plot shown", !R.byId("sw-p-drive").hidden);\n'
     '    yes("  the inner sweep named Automatic level", R.byId("sw-key-chips").text.includes("Automatic level"));\n'
     '    R.click("sw-export");\n'
     "    const csv = csvSplit(R.blobs.at(-1).text).rest;\n"
     '    const head = csv[0].split(","), col = head.indexOf("auto_level_mark");\n'
     '    yes("  the CSV\'s mark column after stopped_by", col === head.indexOf("stopped_by") + 1);\n'
     '    yes(`  the marks 0, 1, 4 (${csv.slice(1, 4).map(l => l.split(",")[col]).join(", ")})`,\n'
     '        csv.slice(1, 4).map(l => l.split(",")[col]).join(",") === "0,1,4");\n'
     '    R.deliver(resultMsg({run: 13, settings: Object.assign({}, settings, {order: "freqs_inner", levels_dbfs: [-20],\n'
     '        freqs_hz: [100, 1000]}), total: 2, points: [point(0, 0, -20, 100), point(1, 0, -20, 1000)], readings: []}));\n'
     '    yes("  a sweep made without it: the Drive level plot hidden", R.byId("sw-p-drive").hidden);\n'
     "}\n"
     '\nconsole.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : `${passed} of ${passed} checks pass`);\n'),
]

FILES = {"frontend/web/fra.js": FRA, "frontend/web/sweeps.js": SWEEPS, "frontend/web/impedance.js": IMPEDANCE,
         "frontend/checks/fra_page_check.js": FRA_CHECK, "frontend/checks/impedance_page_check.js": IMPEDANCE_CHECK,
         "frontend/checks/sweeps_page_check.js": SWEEPS_CHECK}


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    root = pathlib.Path(sys.argv[1])
    for rel, edits in FILES.items():
        p = root / rel
        raw = p.read_bytes().decode("utf-8")
        crlf = "\r\n" in raw
        text = raw.replace("\r\n", "\n")
        n = 0
        for old, new in edits:
            if new in text and old not in text.replace(new, ""):
                continue
            if text.count(old) != 1:
                sys.exit(f"{rel}: the text to replace occurs {text.count(old)} times: {old[:90]!r}")
            text = text.replace(old, new)
            n += 1
        p.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
        print(rel, n, "edits")


if __name__ == "__main__":
    main()
