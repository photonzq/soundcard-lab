"""Design A as the user chose its cases (plan Section 173.4): on the FRA page the popup's start level in the output's
units, as the page's level field (case A1, the two ceilings in dBFS); on the Sweeps page the target in the units of the
input held (case A2), its start level in dBFS as the page's own level fields are; the popup leaves its first
re-expression to the page, whose callback may read the page's state, declared after the popup is mounted. Exact
replacements found once; the files keep their CRLF line ends.

    python edit_auto_level_units_2.py REPOSITORY_ROOT
"""
import sys
from pathlib import Path

WEB = Path(sys.argv[1]) / "frontend" / "web"

FRA = [
    ("""// The automatic level's target in the page's units (framework_plan.md, Section 173.2, design A): the offset from dBFS
// and the unit of the input held, its factor K for dBV and dBu (Eq. 76) or its L_FS for dB SPL (Eq. 79), and dBFS
// for an input without them; the popup keeps the target in dBFS and sends it so (Eq. 570).
function heldUnits(hold) {
    const ch = Number(el(hold === "reference" ? "reference" : "response").value);
    const db = Number.isInteger(ch) && ch >= 0 ? CalUnits.offset(ch, "input") : null;
    return {target: db === null || db === undefined ? {db: 0, unit: "dBFS"} :
        {db, unit: CalUnits.levelUnit(ch, "input")}};
}""",
     """// The automatic level's levels in the page's units (framework_plan.md, Sections 173.2 and 173.4, design A): the
// target by the offset from dBFS and the unit of the input held, its factor K for dBV and dBu (Eq. 76) or its L_FS for
// dB SPL (Eq. 79), dBFS for an input without them; the start level by the first output ticked, as the level field
// (case A1); the two ceilings stay in dBFS. The popup keeps them in dBFS and sends them so (Eq. 570).
function heldUnits(hold) {
    const ch = Number(el(hold === "reference" ? "reference" : "response").value);
    const db = Number.isInteger(ch) && ch >= 0 ? CalUnits.offset(ch, "input") : null;
    const mask = outputMask() || (deviceState?.fra_out?.outputs >>> 0) || 0;
    return {target: db === null || db === undefined ? {db: 0, unit: "dBFS"} :
                {db, unit: CalUnits.levelUnit(ch, "input")},
            start: levelAxisOffsets(CalUnits.system(), mask ? lowestOutput(mask) : null, null, CalUnits.offset).output};
}"""),
]

SWEEPS = [
    ("""const autoUi = ScmAutoLevel.mount({prefix: "sw", gear: $("sw-auto-gear"), levels: [$("sw-lstart"), $("sw-lstop")],
                                   others: [$("sw-lstep")],
                                   holds: [["response", "Response"], ["reference", "Reference"]],
                                   hold: "response"});""",
     """const autoUi = ScmAutoLevel.mount({prefix: "sw", gear: $("sw-auto-gear"), levels: [$("sw-lstart"), $("sw-lstop")],
                                   others: [$("sw-lstep")],
                                   holds: [["response", "Response"], ["reference", "Reference"]],
                                   hold: "response", units: hold => heldUnits(hold)});
// The automatic level's target in the page's units, through the calibration of the input held (framework_plan.md,
// Sections 173.2 and 173.4, case A2): its factor K for dBV and dBu (Eq. 76), its L_FS for dB SPL (Eq. 79), dBFS for an
// input without them or no reference input; the start level and the ceilings stay in dBFS, as the page's own level
// fields are. The popup keeps the target in dBFS and sends it so (Eq. 570).
function heldUnits(hold) {
    const v = $(hold === "reference" ? "sw-reference" : "sw-response").value, ch = Number(v);
    const db = v !== "" && Number.isInteger(ch) && ch >= 0 ? CalUnits.offset(ch, "input") : null;
    return {target: db === null || db === undefined ? {db: 0, unit: "dBFS"} :
        {db, unit: CalUnits.levelUnit(ch, "input")}};
}"""),
    ("""    autoUi.allowHolds($("sw-reference").value === "" ? ["response"] : ["response", "reference"]);""",
     """    autoUi.allowHolds($("sw-reference").value === "" ? ["response"] : ["response", "reference"]);
    autoUi.syncUnits();  // the target in the units of the input held, after its channel lists (Section 173.4)"""),
    ("""CalUnits.onChange(redraw);""",
     """CalUnits.onChange(() => { autoUi.syncUnits(); redraw(); });  // the target's units follow the list's (Section 173)"""),
    ("""for (const id of ["sw-response", "sw-reference"]) $(id).addEventListener("change", fieldCheck);  // SWP-17""",
     """for (const id of ["sw-response", "sw-reference"]) $(id).addEventListener("change", fieldCheck);  // SWP-17
for (const id of ["sw-response", "sw-reference"]) $(id).addEventListener("change", () => autoUi.syncUnits());"""),
]


POPUP = [
    ("""        show();
        syncUnits();
        return {value, set, valid, disable, applies, allowHolds, close: () => { if (dialog.open) dialog.close(); },""",
     """        show();
        // the units are left to the page's first syncUnits(), made once its state exists: its callback may read what
        // the page declares after mounting the popup
        return {value, set, valid, disable, applies, allowHolds, close: () => { if (dialog.open) dialog.close(); },"""),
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
apply(WEB / "sweeps.js", SWEEPS)
