"""The inline edits of the pages and their checks during the build of the external mode (framework_plan.md, Section
176.11), first run as heredocs in this order and kept here as they ran. Historical: each replacement matched exactly
once in the file as it stood then (in step 5, where it was found); every file keeps its own line endings. The larger
edits have scripts of their own: edit_fra_page_external.py, edit_fra_js_external.py, edit_fra_fit_window.py,
edit_fra_delay_id.py, edit_fra_progress_value.py and edit_fra_page_check_external.py.
"""
from pathlib import Path


def edit(path, pairs, each_once=True):
    p = Path(path)
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = t.count(old)
        if each_once:
            assert n == 1, (path, n, old[:80])
        if n == 1:
            t = t.replace(old, new)
    if crlf:
        t = t.replace("\n", "\r\n")
    p.write_bytes(t.encode("utf-8"))
    print("edited", path)


# 1. the generator page lets the FRA stimulus's last output be unticked; the no-output line's margin
edit("frontend/web/generator.js", [(
    """// A crossing's box routes a block to an output or takes it off. A tone or a source may be left with no output and stay
// on, to modulate another row (framework_plan.md, Section 119); the FRA stimulus keeps at least one output, since the
// measurement plays it.
function route(i, j, cb) {
    if (!state || heldBySweep(i)) return;
    const next = maskOf(record(i)) ^ (1 << j);
    if (next === 0 && i === FRA_ROW) {
        cb.checked = true;
        note = `${rowName(i)} keeps at least one output.`;
        showDiagLines();
        return;
    }
    note = "";
""",
    """// A crossing's box routes a block to an output or takes it off. A tone or a source may be left with no output and stay
// on, to modulate another row (framework_plan.md, Section 119); the FRA stimulus may be left with none as well, which
// is the FRA's external mode, its Stepped sine then playing nothing and averaging the two inputs (framework_plan.md,
// Sections 176.8 to 176.10).
function route(i, j, cb) {
    if (!state || heldBySweep(i)) return;
    const next = maskOf(record(i)) ^ (1 << j);
    note = "";
""")])
edit("frontend/web/fra.css", [(
    """.fra-hr""",
    """/* the line that says no output is ticked, a row of the setup's grid of its own (framework_plan.md, Section 176.8) */
.form > .fra-no-output { margin: 0; }
.fra-hr""")])

# 2. the generator page's check: the FRA row's last output unticked sends mask 0; the page's refusal now a refused Add
edit("frontend/checks/generator_page_check.js", [(
    """// The FRA stimulus (row 12) keeps at least one output: the measurement plays it.
n0 = sent.length;
junc(12, 0).checked = false;
fire(junc(12, 0), "change");
check("unticking the FRA stimulus's last output: refused, box ticked again, no message (1 = yes)",
      sent.length === n0 && junc(12, 0).checked && elements["diag-refusals"].textContent ===
      "FRA stimulus keeps at least one output." ? 1 : 0, 1, 0);
check("the page's refusal on the refusals line, not on the line of what plays (1 = yes)",
      elements["diag-refusals"].title === elements["diag-refusals"].textContent &&
      elements["diag-playing"].textContent === "Playing: Source 3, Source 5." ? 1 : 0, 1, 0);
// GEN-3: the page's own refusal goes at the next action on the page, a press of the pointer or of a key anywhere.
(docListeners.pointerdown || []).forEach(fn => fn({type: "pointerdown"}));
check("a pointer pressed anywhere on the page clears the page's refusal, the line keeps its place (1 = yes)",
      elements["diag-refusals"].textContent === "" && !elements["diag-refusals"].hidden ? 1 : 0, 1, 0);
junc(12, 0).checked = false;
fire(junc(12, 0), "change");
(docListeners.keydown || []).forEach(fn => fn({key: "Tab", defaultPrevented: false}));
check("a key pressed clears it too (1 = yes)", elements["diag-refusals"].textContent === "" ? 1 : 0, 1, 0);
""",
    """// The FRA stimulus (row 12) may be left with no output: the FRA's external mode, its Stepped sine playing nothing
// (framework_plan.md, Sections 176.8 to 176.10). Unticking its last output sends the mask 0, refused by nothing.
n0 = sent.length;
junc(12, 0).checked = false;
fire(junc(12, 0), "change");
m = sent[sent.length - 1];
check("unticking the FRA stimulus's last output: fra_outputs with mask 0, no refusal (1 = yes)",
      sent.length === n0 + 1 && m.type === "fra_outputs" && m.mask === 0 &&
      elements["diag-refusals"].textContent === "" ? 1 : 0, 1, 0);
// The page's own refusal, here a refused Add (rowsReply), on the refusals line, not on the line of what plays.
deliver(JSON.stringify({type: "generator_rows_reply", action: "add", ok: false, message: "no free source slot"}));
check("the page's refusal on the refusals line, not on the line of what plays (1 = yes)",
      elements["diag-refusals"].textContent === "No free source slot." &&
      elements["diag-refusals"].title === elements["diag-refusals"].textContent &&
      elements["diag-playing"].textContent === "Playing: Source 3, Source 5." ? 1 : 0, 1, 0);
// GEN-3: the page's own refusal goes at the next action on the page, a press of the pointer or of a key anywhere.
(docListeners.pointerdown || []).forEach(fn => fn({type: "pointerdown"}));
check("a pointer pressed anywhere on the page clears the page's refusal, the line keeps its place (1 = yes)",
      elements["diag-refusals"].textContent === "" && !elements["diag-refusals"].hidden ? 1 : 0, 1, 0);
deliver(JSON.stringify({type: "generator_rows_reply", action: "add", ok: false, message: "no free source slot"}));
(docListeners.keydown || []).forEach(fn => fn({key: "Tab", defaultPrevented: false}));
check("a key pressed clears it too (1 = yes)", elements["diag-refusals"].textContent === "" ? 1 : 0, 1, 0);
""")])

# 3. a variable of the fit's table renamed, `out` being the table's list of nodes already (and in its edit script)
for path in ["frontend/web/fra_fit.js", "notes/framework/scripts_archive/external_mode/edit_fra_fit_window.py"]:
    edit(path, [("const out = back > 0 ? natural([r[0] + back, r[1]]).q : null;",
                 "const qOut = back > 0 ? natural([r[0] + back, r[1]]).q : null;"),
                ('[out === null ? "real" : num6(out)]', '[qOut === null ? "real" : num6(qOut)]')])

# 4. a check's label saying what it checks (and in its edit script)
for path in ["frontend/checks/fra_page_check.js",
             "notes/framework/scripts_archive/external_mode/edit_fra_page_check_external.py"]:
    edit(path, [('check("  drawn as lines, no marker at each bin (1 = the result\'s series swept)",',
                 'check("  kept with its counts under external, which draws it as lines without markers (1 = yes)",')])

# 5. lines over 120 characters wrapped, where each was found
wraps = [
    ('        check("  the Delay field shown and enabled (1 = yes)", !$("x-delay").hidden && !$("x-delay").disabled ? 1 : 0, 1,\n'
     '              0);',
     '        check("  the Delay field shown and enabled (1 = yes)",\n'
     '              !$("x-delay").hidden && !$("x-delay").disabled ? 1 : 0, 1, 0);'),
    ('        check("  no output ticked: Run not held back by it (1 = no reason given)", $("reference-warn").hidden ? 1 : 0, 1,\n'
     '              0);',
     '        check("  no output ticked: Run not held back by it (1 = no reason given)",\n'
     '              $("reference-warn").hidden ? 1 : 0, 1, 0);'),
    ('    if (freeMode() && !(get("x-delay") >= 0)) return {key: "x-delay", text: "Delay: from 0 to below a segment\'s length."};',
     '    if (freeMode() && !(get("x-delay") >= 0))\n'
     '        return {key: "x-delay", text: "Delay: from 0 to below a segment\'s length."};'),
]
for path in ["frontend/checks/fra_page_check.js",
             "notes/framework/scripts_archive/external_mode/edit_fra_page_check_external.py", "frontend/web/fra.js"]:
    edit(path, wraps, each_once=False)
