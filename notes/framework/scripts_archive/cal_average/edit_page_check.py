"""One-off edit of frontend/checks/calibration_page_check.js for plan Section 95: nine panels with an information
icon, the Amplitude (V pp) column, the refusals naming V rms or V pp, and checks of the averages and the V pp field.

Argument: the repository root.
"""
import os
import sys

path = os.path.join(sys.argv[1], "frontend", "checks", "calibration_page_check.js")
t = open(path, encoding="utf-8", newline="").read()
crlf = "\r\n" in t
t = t.replace("\r\n", "\n")


def sub(old, new, count=1):
    global t
    n = t.count(old)
    if n != count:
        sys.exit(f"expected {count} of {old[:70]!r}, found {n}")
    t = t.replace(old, new)


sub('''check("an information icon in each of the eight panels' headings",
      [...html.matchAll(/<h2>[^<]*<button type="button" class="info" id="cal-[\\w-]+-about-i"/g)].length, 8, 0);''',
    '''check("an information icon in each of the nine panels' headings",
      [...html.matchAll(/<h2>[^<]*<button type="button" class="info" id="cal-[\\w-]+-about-i"/g)].length, 9, 0);''')
sub('''headers("cal-inputs").join("|") === "Input||Reading|DMM (V rms)||Factor|Full-scale sine" ? 1 : 0, 1, 0);''',
    '''headers("cal-inputs").join("|") === "Input||Reading|DMM (V rms)|Amplitude (V pp)||Factor|Full-scale sine" ? 1 : 0,
          1, 0);
    check(`plan Section 95.6: the Outputs table's DMM value in V rms or V pp (${headers("cal-outputs").join(" | ")}) ` +
          "(1 = yes)", headers("cal-outputs").join("|") ===
          "Output|Tone (dBFS peak)||DMM (V rms)|Amplitude (V pp)||Factor|Full-scale sine" ? 1 : 0, 1, 0);''')
sub('''"enter output 1's DMM reading, above 0 V rms");''', '''"enter output 1's DMM reading, above 0 V rms or V pp");''')
sub('''"enter input 1's DMM reading, above 0 V rms");''', '''"enter input 1's DMM reading, above 0 V rms or V pp");''')

# The averages and the V pp field, after the reading and the factor of input 2.
sub('''check("set_input on input 2 sends input 2's reading (x_rms_fs)", last().x_rms_fs, 0.1678, 0);
''', '''check("set_input on input 2 sends input 2's reading (x_rms_fs)", last().x_rms_fs, 0.1678, 0);

// Plan Section 95: the reading averaged over the newest N seconds, N from the Input reading panel, kept in the browser
console.log("4a. The averages of a reading and the DMM's value in V pp (plan Section 95)");
check("the averages start at 1 (the field's value)", Number(getById("cal-avg").value), 1, 0);
buttonIn(in1, "Read").fire("click");
check("Read sends averages 1 and seconds 1", last().action === "read" && last().seconds === 1 ? last().averages : NaN,
      1, 0);
getById("cal-avg").value = "5";
getById("cal-avg").fire("change");
buttonIn(in1, "Read").fire("click");
check("Read sends the averages typed (5)", last().action === "read" ? last().averages : NaN, 5, 0);
check(`the averages kept in the browser (${page.stored["scm-ui:calibration:averages"]}) (1 = "5")`,
      page.stored["scm-ui:calibration:averages"] === "5" ? 1 : 0, 1, 0);
for (const bad of ["11", "2.5", "0", ""]) {
    getById("cal-avg").value = bad;
    const n = page.sent.length;
    buttonIn(in1, "Read").fire("click");
    check(`averages "${bad}": nothing sent, refused under the Inputs panel (1 = yes)`,
          page.sent.length === n && line("inputs").text ===
          "refused here: enter the Averages (s) under Input reading, a whole number from 1 to 10" && line("inputs").error
          ? 1 : 0, 1, 0);
}
getById("cal-avg").value = "1";
deliver(state(Object.assign({}, CAL, {reading: Object.assign({}, CAL.reading, {averages: 5})})));
check(`an averaged reading's title names its seconds ("${getById("cal-in-read-1").title}") (1 = yes)`,
      getById("cal-in-read-1").title === "-12.500 dBFS, 0.167800 FS rms, the mean of 5 readings of 1 s" &&
      getById("cal-in-read-1").textContent === "-12.500 dBFS" ? 1 : 0, 1, 0);
deliver(state(CAL));
// The DMM's value in V pp (Eq. 359 of the plan): each field fills the other as it is typed; Set K takes the one typed
// last, converted exactly.
{
    const vr = fieldIn(in1, 0), vp = fieldIn(in1, 1);
    vr.value = "1";
    vr.fire("input");
    check(`1 V rms writes ${vp.value} V pp (1 = "2.82843")`, vp.value === "2.82843" ? 1 : 0, 1, 0);
    vp.value = "1";
    vp.fire("input");
    check(`1 V pp writes ${vr.value} V rms (1 = "0.353553")`, vr.value === "0.353553" ? 1 : 0, 1, 0);
    buttonIn(in1, "Set K").fire("click");
    check("Set K after V pp was typed sends 1/(2\u221a2) V rms, not the field's rounded value",
          last().action === "set_input" ? last().v_dmm : NaN, 1 / (2 * Math.SQRT2), 1e-15);
    vr.value = "0.2";
    vr.fire("input");
    buttonIn(in1, "Set K").fire("click");
    check("Set K after V rms was typed again sends it as typed", last().action === "set_input" ? last().v_dmm : NaN,
          0.2, 0);
    vp.value = "";
    vp.fire("input");
    check("clearing V pp clears V rms (1 = yes)", vr.value === "" ? 1 : 0, 1, 0);
    const o1 = rowsOf("cal-outputs")[0], or = fieldIn(o1, 1), op = fieldIn(o1, 2);
    op.value = "2";
    op.fire("input");
    buttonIn(o1, "Set K").fire("click");
    check(`an output's 2 V pp writes ${or.value} V rms and Set K sends 2/(2\u221a2)`,
          last().action === "set_output" && or.value === "0.707107" ? last().v_dmm : NaN, Math.SQRT1_2, 1e-15);
    vr.value = "0.2";
    vr.fire("input");
}
''')

if crlf:
    t = t.replace("\n", "\r\n")
open(path, "w", encoding="utf-8", newline="").write(t)
print("calibration_page_check.js edited")
