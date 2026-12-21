"""Level fields in dBFS that take only values at or under 0 turn a positive entry into its negative (framework_plan.md,
Section 124; interfaces.md, Section 9.11): the shared listener at the end of frontend/web/units.js, which every page
with such a field loads, and the attribute data-negative-level on the ten fields of Table 310 (the main page's tone and
source levels, the Generator's tone and source dialogs' levels, the FRA's and the Impedance page's stimulus peaks, the
Sweeps page's start and stop levels, the lock-in's burst level, and the Calibration page's output tone levels, which
calibration.js makes). Each edit is anchored on text that must be there once; the files keep their line endings.

Usage: python edit_negative_levels.py <repository root>"""
import sys
from pathlib import Path

root = Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            raise SystemExit(f"{rel}: anchor found {s.count(old)} times: {old[:70]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{rel}: {len(pairs)} edits")


def mark(field_id):
    return (f'<input id="{field_id}" ', f'<input id="{field_id}" data-negative-level ')


LISTENER = r"""
// Level fields in dBFS that take only values at or under 0 (interfaces.md, Section 9.11; framework_plan.md, Section
// 124): a positive entry is taken as its negative, so that typing 20 sets -20 dBFS without the minus sign. A field
// opts in with the attribute data-negative-level, and counts only while its largest allowed value, its max, is 0 or
// less, so that a level shown in dBV or dBu whose top lies above 0 keeps a positive entry as typed. The sign is turned
// when the entry is committed, before the page reads it: on change, and on Enter, which some panels take as their Set
// before change fires. Both listen at the document in the capture phase, which runs before the field's own listeners.
// The field then shows the negative value, and an input event tells the page's listeners of the new text.
(() => {
    if (typeof document === "undefined" || typeof document.addEventListener !== "function") return;
    function turn(e) {
        const t = e && e.target;
        if (!t || t.tagName !== "INPUT" || t.type !== "number" || typeof t.hasAttribute !== "function" ||
            !t.hasAttribute("data-negative-level")) return;
        const top = parseFloat(t.max);
        if (!(Number.isFinite(top) && top <= 0)) return;
        if (t.value === "" || !(Number(t.value) > 0)) return;
        t.value = "-" + t.value;
        t.dispatchEvent(new Event("input", {bubbles: true}));
    }
    document.addEventListener("change", turn, true);
    document.addEventListener("keydown", e => { if (e && e.key === "Enter") turn(e); }, true);
})();
"""

p = root / "frontend/web/units.js"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
if "data-negative-level" in s:
    raise SystemExit("units.js has the listener already")
s = s.rstrip("\n") + "\n" + LISTENER
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("frontend/web/units.js: the listener appended")

edit("frontend/web/index.html", [mark("level"), mark("src-level")])
edit("frontend/web/generator.html", [mark("t-level"), mark("d-level")])
edit("frontend/web/fra.html", [mark("fra-level")])
edit("frontend/web/impedance.html", [mark("imp-level")])
edit("frontend/web/sweeps.html", [mark("sw-lstart"), mark("sw-lstop")])
edit("frontend/web/lockin.html", [mark("li-d-level")])
edit("frontend/web/calibration.js", [(
    '        const lvl = input("number", {min: -60, max: 0, step: "any", value: -10, id: `cal-out-lvl-${c}`});\n',
    '        const lvl = input("number", {min: -60, max: 0, step: "any", value: -10, id: `cal-out-lvl-${c}`});\n'
    '        lvl.dataset.negativeLevel = "";  // a positive entry is taken as its negative (units.js; interfaces.md, Section 9.11)\n')])
