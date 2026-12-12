"""Adds the math font rule to frontend/web/style.css after the monospaced rule (ui_audit.md, LCK-19, GEN-24, IMP-23,
SHR-11, MAIN-17e): math { font-family: "Cambria Math", "STIX Two Math", "Latin Modern Math", "Noto Sans Math", math; }.
No math font is shipped (the user's choice); engine/README.md suggests one for Linux (ui_fixes/readme_math_font.py).
Skips when the rule is there. Run from the repository root:

    python notes/framework/scripts_archive/ui_fixes/math_font_rule.py
"""

PATH = "frontend/web/style.css"
LINES = [
    "/* Formulas (MathML) in a math font, one with an OpenType MATH table for the taller brackets, braces and radicals: the",
    "   first installed of these, Cambria Math on Windows, else the browser's own choice (interfaces.md, Section 9). No math",
    "   font is shipped (the user's choice); on Linux one is suggested (engine/README.md). With Noto Sans Math alone the",
    "   formulas are drawn in one font but their brackets do not stretch (ui_audit.md, LCK-19, IMP-23, SHR-11). */",
    "math {",
    "    font-family: \"Cambria Math\", \"STIX Two Math\", \"Latin Modern Math\", \"Noto Sans Math\", math;",
    "}",
    "",
]


def main():
    t = open(PATH, encoding="utf-8", newline="").read()
    if '"Latin Modern Math"' in t:
        print("already there")
        return
    eol = "\r\n" if "\r\n" in t else "\n"
    old = "td.num, .cursor-readout, .meter-value {" + eol + "    font-family: var(--mono);" + eol + "}" + eol
    assert t.count(old) == 1, t.count(old)
    open(PATH, "w", encoding="utf-8", newline="").write(t.replace(old, old + eol + eol.join(LINES)))
    print("written")


if __name__ == "__main__":
    main()
