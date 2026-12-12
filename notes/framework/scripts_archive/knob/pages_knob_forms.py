"""The level knobs' other form (the user's request and choice: every level knob switches between its dB unit and its
absolute unit; a full-scale level as 10^(L/20) of the field's own quantity in FS, to 1e-6 FS):

- the three pages' knob dialog: a Unit list (knob-form, hidden for a frequency) beside the digits, in place of the
  unit's text;
- app.js: the main page's tone level offers FS beside dBFS; generator.js: the tone and source dialogs' dB fields offer
  FS (dBFS) or V rms (dBV, dBu), their fields in volts dBV;
- the level fields take any value (step "any" in index.html's level, generator.html's t-level and d-level, and the
  dBFS conversion's step in generator.js): with step 0.5 a browser counts -19.99 dB as invalid, and the pages' field
  checks (checkValidity) would refuse a step of 0.01 dB or one from the absolute form. Their spin arrows now move by 1.

Argument: the repository root.
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
WEB = "frontend/web/"


def patch(rel, pairs):
    p = ROOT / rel
    s = p.read_text(encoding="utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in pairs:
        old, new = old.replace("\n", nl), new.replace("\n", nl)
        if s.count(old) != 1:
            sys.exit(f"{rel}: not found once: {old[:90]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="")
    print("patched", rel)


UNIT = '<span id="knob-unit" class="knob-unit">Hz</span></div>'
UNIT_NEW = ('<span id="knob-unit" class="knob-unit">Hz</span>'
            '<select id="knob-form" aria-label="Unit" hidden></select></div>')
for page in ("index.html", "generator.html", "lockin.html"):
    patch(WEB + page, [(UNIT, UNIT_NEW)])

patch(WEB + "index.html", [
    ('<input id="level" type="number" max="0" step="0.5" value="-20">',
     '<input id="level" type="number" max="0" step="any" value="-20">'),
])
patch(WEB + "generator.html", [
    ('<input id="t-level" type="number" max="0" step="0.5" value="-20">',
     '<input id="t-level" type="number" max="0" step="any" value="-20">'),
    ('<input id="d-level" data-kind="wave white pink sweep periodic multitone mls" type="number" max="0" step="0.5"',
     '<input id="d-level" data-kind="wave white pink sweep periodic multitone mls" type="number" max="0" step="any"'),
])
patch(WEB + "app.js", [
    ('    title: "Tone 1: peak level", input: $("level"), unit: "dBFS", decimals: 2, min: () => -160, max: () => 0,',
     '    title: "Tone 1: peak level", input: $("level"), unit: "dBFS", decimals: 2, min: () => -160, max: () => 0,\n'
     '    alt: () => Knob.dbAlt("dBFS"),  // its absolute form, 10^(L/20) FS'),
])
patch(WEB + "generator.js", [
    ('    if (!u.volts) return {key: "dBFS", show: L => L, back: v => v, text: String, min: "", max: "0", step: "0.5"};',
     '    if (!u.volts) return {key: "dBFS", show: L => L, back: v => v, text: String, min: "", max: "0", step: "any"};'),
    ("""            min: () => (volts ? 1e-6 : top() - 160), max: top, apply, status};""",
     """            min: () => (volts ? 1e-6 : top() - 160), max: top, apply, status,
            // the other form in the dialog's Unit list: dBV for a field in volts; FS or V rms for one in dB
            alt: () => (volts ? Knob.voltsAlt() : Knob.dbAlt(unitOfLabel(labId, "dBFS")))};"""),
])
patch(WEB + "style.css", [
    (".knob-unit { font-size: 16px; }",
     ".knob-unit { font-size: 16px; }\n#knob-form { width: auto; }"),
])
