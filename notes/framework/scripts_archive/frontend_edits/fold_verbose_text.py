"""Explanations folded into information icons (interfaces.md, Section 9.3), at the user's request to check every page
for text that is too verbose. Visible text keeps labels, values, short states and warnings; the explanations move
into bubbles:

- Impedance: the notes under the reference resistor and the load standard into icons on their labels; a step not
  measured says only that (the stand-in rule joins the Calibration bubble); the symbols' definitions show their names,
  the whole definitions in a bubble; the skipped steps' consequences become one warning line with the details behind
  its icon (the list keeps its id, imp-warnings); a shorter cursor hint.
- Lock-in: the note that the lock-in reads the unfiltered input appended to the Demodulators bubble; the feedback
  loop's line shorter, its provenance in its bubble.
- Scope and spectrum: the measurements' source line shortened to who computed them and their band (the units are in
  the Display summary and the Units list).
- page_logic_check.js: the source check case-blind, the calibration's name read from the Units list's tooltip.

Written after main 2c8a5ae (definitions in bubbles, another session), whose extended bubbles (li-d-about,
imp-fixture-help, the loop margins', imp-coherence-help) are left as they are.

Each anchor must occur once. Run from the repository root: python fold_verbose_text.py ."""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) / "frontend"


def icon(name, text="", hidden=False):
    return (f'<button type="button" class="info" id="{name}-i" data-info="{name}" aria-label="Information"'
            f'{" hidden" if hidden else ""}>&#xE946;</button><span id="{name}" class="info-pop" popover="manual">'
            f'{text}</span>')


EDITS = {
    "web/impedance.html": [
        ('<td id="imp-r-label">Reference resistor R</td>',
         '<td><span id="imp-r-label">Reference resistor R</span>' + icon(
             "imp-r-help", "The resistor's value as entered is used only when the load step is skipped; with the load "
             "measured, the effective reference is solved from the load standard instead.") + '</td>'),
        ('            <p class="small">R is used as such only when the load step is skipped.</p>\n', ''),
        ('<td id="imp-std-label">Load standard Z_std</td>',
         '<td><span id="imp-std-label">Load standard Z_std</span>' + icon(
             "imp-std-help", "The load standard's measured value, with its C or L when given: every corrected result "
             "is scaled to it.") + '</td>'),
        ('            <p class="small">The standard\'s measured value: every corrected result is scaled to it.</p>\n', ''),
        ('a stand-in takes its place, and a warning says what the result does not account for.',
         'a stand-in takes its place, and a warning says what the result does not account for. Until a step is '
         'measured, its stand-in takes its place in the same way.'),
        ('            <table id="imp-defs" class="imp-defs"></table>\n'
         '            <ul id="imp-warnings" class="imp-warnings"></ul>\n',
         '            <p class="small imp-defs-head"><span id="imp-defs-at">where (values at the cursor)</span>' +
         icon("imp-defs-help", hidden=True) + '</p>\n'
         '            <table id="imp-defs" class="imp-defs"></table>\n'
         '            <p class="small status-warning" id="imp-warn-line" hidden><span id="imp-warn-text"></span>' +
         '<button type="button" class="info" id="imp-warn-help-i" data-info="imp-warn-help" aria-label="Information" '
         'hidden>&#xE946;</button><span id="imp-warn-help" class="info-pop" popover="manual"><ul id="imp-warnings" '
         'class="imp-warnings"></ul></span></p>\n'
         '            <p class="small status-warning" id="imp-device-differs" hidden></p>\n'),
    ],
    "web/impedance.js": [
        ('            `<div class="status-warning">not measured: its stand-in is used until it is</div>`);',
         '            `<div class="status-warning">not measured</div>`);  // the stand-in rule is in the Calibration bubble'),
        ('''    const warns = [];
    for (const s of STEPS) {
        if (used.includes(s)) continue;
        const why = imp.steps[s].skipped ? "" : "Not measured yet. ";
        warns.push(`<li>${why}${IMPEDANCE_MATH.warn[mode][s]}</li>`);
    }
    if (imp.device?.differs?.length)
        warns.push(`<li>The device's sweep was measured with other settings: ${imp.device.differs.join("; ")}.</li>`);
    const html = warns.join("");
    if ($("warnings").innerHTML !== html) $("warnings").innerHTML = html;''',
         '''    // One warning line names the steps not used; what each leaves in the result is in its bubble (interfaces.md,
    // Section 9.3), the list keeping its id.
    const notUsed = STEPS.filter(s => !used.includes(s));
    const html = notUsed.map(s => `<li>${imp.steps[s].skipped ? "" : "Not measured yet. "}` +
        `${IMPEDANCE_MATH.warn[mode][s]}</li>`).join("");
    if ($("warnings").innerHTML !== html) $("warnings").innerHTML = html;
    const line = notUsed.length ? `Not used: ${notUsed.join(", ")}; their errors stay in the result.` : "";
    if ($("warn-text").textContent !== line) $("warn-text").textContent = line;
    $("warn-line").hidden = $("warn-help-i").hidden = !notUsed.length;
    const differs = imp.device?.differs?.length ?
        `The device's sweep was measured with other settings: ${imp.device.differs.join("; ")}.` : "";
    if ($("device-differs").textContent !== differs) $("device-differs").textContent = differs;
    $("device-differs").hidden = !differs;'''),
        ('''function showDefinitions(mode, used) {
    const rows = IMPEDANCE_MATH.defs[mode].map(d => {''',
         '''// A definition's name: its text before the first ": " outside the markup (the whole one is in the symbols' bubble).
function shortWhat(html) {
    let depth = 0;
    for (let i = 0; i + 1 < html.length; i++) {
        const c = html[i];
        if (c === "<") depth++;
        else if (c === ">") depth--;
        else if (depth === 0 && c === ":" && html[i + 1] === " ") return html.slice(0, i);
    }
    return html;
}

function showDefinitions(mode, used) {
    const full = IMPEDANCE_MATH.defs[mode].map(d => `<div>${d.sym} ${d.what}</div>`).join("");
    if ($("defs-help").innerHTML !== full) $("defs-help").innerHTML = full;
    $("defs-help-i").hidden = false;
    const rows = IMPEDANCE_MATH.defs[mode].map(d => {'''),
        ('''        return `<tr${skipped ? ' class="imp-skipped"' : ""}><td class="imp-sym">${d.sym}</td><td>${d.what}</td>` +''',
         '''        return `<tr${skipped ? ' class="imp-skipped"' : ""}><td class="imp-sym">${d.sym}</td><td>${shortWhat(d.what)}</td>` +'''),
        ('''    const html = `<caption class="small">where${at}</caption>` + rows.join("");
    if ($("defs").innerHTML !== html) $("defs").innerHTML = html;''',
         '''    if ($("defs-at").textContent !== "where" + at) $("defs-at").textContent = "where" + at;
    const html = rows.join("");
    if ($("defs").innerHTML !== html) $("defs").innerHTML = html;'''),
        ('const html = `<tr><td class="small">Move the pointer over a plot to read every quantity at a frequency.</td></tr>`;',
         'const html = `<tr><td class="small">Move the pointer over a plot.</td></tr>`;'),
    ],
    "web/lockin.html": [
        ('            <p class="small">The lock-in reads the unfiltered input: the input filter of the Filters page does not act here.</p>\n',
         ''),
        ('since the demodulator was set or started again.</div>',
         'since the demodulator was set or started again. The lock-in reads the unfiltered input: the input filter of '
         'the Filters page does not act here.</div>'),
    ],
    "web/lockin.js": [
        ('''        `Last offset measurement: loop about ${delta.loop_ms.toFixed(1)} ms, a crossover of about ` +
        `${g(delta.crossover_hz, 2)} Hz at a 45° margin.` :
        "Measure the offset to see the loop through the interface and the crossover it allows.";
    $("li-fb-loop-about").textContent = loop ? "The crossover is the highest frequency a loop with this delay can " +
        "follow at a 45° phase margin (Eq. 42 of the plan)." : "";''',
         '''        `Loop about ${delta.loop_ms.toFixed(1)} ms, crossover about ${g(delta.crossover_hz, 2)} Hz.` :
        "Loop: measure the offset first.";
    $("li-fb-loop-about").textContent = loop ? "From the last measurement of the output-to-input offset: the loop " +
        "through the interface, and the crossover, the highest frequency a loop with this delay can follow at a 45° " +
        "phase margin (Eq. 42 of the plan)." : "";'''),
    ],
    "web/app.js": [
        ('''    $("m-source").textContent = (m.source === "engine" ? "From the engine's trace and spectrum" :
        "From the gateway's own trace and spectrum") + (band ? `; band ${band[0].toFixed(1)} to ${band[1].toFixed(1)} Hz.` : ".") +
        (CalUnits.system() !== "fs" ? ` Units: ${CalUnits.SYSTEMS[CalUnits.system()].label}, calibration ` +
            `${(CalUnits.calibration() || {}).name || "(unsaved)"}.` : "");  // the volume warning sits by the list''',
         '''    // Kept short: who computed the tables and their band. The units are in the Display summary and the Units list,
    // whose tooltip names the calibration; the definitions are in the Measurements bubble.
    $("m-source").textContent = (m.source === "engine" ? "By the engine" : "By the gateway") +
        (band ? `; band ${band[0].toFixed(1)} to ${band[1].toFixed(1)} Hz` : "");'''),
    ],
    "checks/page_logic_check.js": [
        ('elements["m-source"].textContent.includes("engine") ? 1 : 0',
         '/engine/i.test(elements["m-source"].textContent) ? 1 : 0'),
        ('check("dBV: the measurements name the calibration (1 = yes)",\n'
         '      elements["m-source"].textContent.includes("calibration bench") ? 1 : 0, 1, 0);',
         'check("dBV: the Units list names the calibration in its tooltip (1 = yes)",\n'
         '      (elements["units"].title || "").includes("bench") ? 1 : 0, 1, 0);'),
    ],
}

out = {}  # every anchor in every file is checked before any file is written
for rel, edits in EDITS.items():
    t = (ROOT / rel).read_text(encoding="utf-8")
    for old, new in edits:
        n = t.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: anchor found {n} times: {old[:80]!r}; nothing written")
        t = t.replace(old, new)
    out[rel] = t
for rel, t in out.items():
    (ROOT / rel).write_text(t, encoding="utf-8", newline="\n")
    print(f"{rel}: {len(EDITS[rel])} edits")
