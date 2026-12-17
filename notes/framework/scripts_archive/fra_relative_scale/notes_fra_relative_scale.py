"""The notes of the FRA page's Relative to Ref list removed: a paragraph closing framework_plan.md Section 51.7, the FRA
page's paragraphs of interfaces.md Section 30 brought to the page as it is (the magnitude's scale, the history's form
and its note line, the 1k Norm switch's list of readers), and this folder's rows in scripts_archive/README.md.
Each replacement finds its sentence once whatever its line breaks; refuses to run twice. Run from the repository root.
"""
import re
from pathlib import Path

NOTES = Path("notes/framework")

PLAN_ADD = """**The Relative to Ref list, later removed.** The list offered Off, Difference and Ratio. On the magnitude, Difference
and Ratio drew one quantity, $\\lvert H \\rvert / \\lvert H_s \\rvert$, in dB by Eq. (206) and linear as
$10^{\\Delta G/20}$, while the Magnitude plot's Scale (dB or Linear) already chose between dB and linear for the
response itself. With the list on Ratio, Scale on dB did nothing. The user asked that the list go. The measurements are
now drawn relative to the reference whenever one is marked Ref, and Ref again on the reference unmarks it. The magnitude
relative to it follows Scale, dB re Ref with Scale on dB and × Ref with Scale on Linear, and the phase is drawn as
$\\Delta\\varphi$ either way. The page's check keeps its values: the next response, 1 dB higher and 5° later than the
reference, reads 1.00 dB re Ref and $-5.00°$ re Ref, and $1.12$ × Ref with Scale on Linear, while with Ref unmarked it
reads 1.00 dB as measured (`scripts_archive/fra_relative_scale/edit_fra_relative_scale.py`).

"""

IFACE = [
    ("`difference` and `ratio` keep their own units (dB re stored, × stored), and the gain margin is written in dB.",
     "Relative to a marked reference the magnitude follows the scale as well, dB re Ref or × Ref on the linear scale (the "
     "Relative to Ref list that chose between them is gone; framework_plan.md, Section 51.7), and the gain margin is "
     "written in dB."),
    ("the Relative to Ref list beside it in place of Store and Overlay;",
     "the Relative to Ref list beside it in place of Store and Overlay (later removed: a marked reference turns the "
     "relative view on; framework_plan.md, Section 51.7);"),
    ("`#fra-compare` (Relative to Ref: `off`, `difference`, `ratio`), kept, is disabled while no measurement is the "
     "reference, and Off then applies.",
     "While a measurement is marked Ref, the magnitude, the phase and the group delay are drawn relative to it, the "
     "magnitude in dB re Ref or, with `#fra-mag-scale` on `lin`, as × Ref; `#fra-hist-ref` again on the reference unmarks "
     "it (framework_plan.md, Section 51.7)."),
    ("While Relative to Ref is on and a measurement shown reaches below",
     "While a reference is marked and a measurement shown reaches below"),
    ("the result line (\"normalized at 1 kHz (interpolated)\"), Relative to Ref, the loop plots",
     "the result line (\"normalized at 1 kHz (interpolated)\"), the plots relative to the reference, the loop plots"),
]

README = """
## The FRA page's Relative to Ref list removed (`fra_relative_scale/`, plan Section 51.7)

| Script | What it did | Status |
|---|---|---|
| `fra_relative_scale/edit_fra_relative_scale.py` | The list Relative to Ref removed from the FRA page (`fra.html`, `fra.css`, `fra.js`): a marked Ref turns the relative view on, the magnitude's Scale chooses dB re Ref or × Ref; the Measurements, Limits and Group delay tips in `frontend_edits/info_tips_texts_fra.py`, then written by `info_tips_apply.py --only`; the checks in `fra_page_check.js` rewritten for the mark and Scale with their values kept. Run from the repository root. | Historical |
| `fra_relative_scale/notes_fra_relative_scale.py` | The paragraph closing plan Section 51.7, the FRA page's paragraphs of `interfaces.md` Section 30, and these rows. Run from the repository root. | Historical |
"""


def ws_pattern(sentence):
    return re.compile(r"\s+".join(re.escape(w) for w in sentence.split()))


def read(p):
    raw = p.read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" if "\r\n" in raw else "\n"


def write(p, t, nl):
    p.write_bytes(t.replace("\n", nl).encode("utf-8"))


def main():
    plan_p, iface_p, readme_p = NOTES / "framework_plan.md", NOTES / "interfaces.md", NOTES / "scripts_archive" / "README.md"
    plan, pnl = read(plan_p)
    if "**The Relative to Ref list, later removed.**" in plan:
        raise SystemExit("the paragraph is there already: nothing written")
    anchor = "\n### 51.8 What was checked"
    if plan.count(anchor) != 1:
        raise SystemExit("plan: Section 51.8's heading not found once; nothing written")
    plan = plan.replace(anchor, "\n" + PLAN_ADD.rstrip("\n") + "\n" + anchor, 1)
    iface, inl = read(iface_p)
    for old, new in IFACE:
        found = ws_pattern(old).findall(iface)
        if len(found) != 1:
            raise SystemExit(f"interfaces.md: the sentence occurs {len(found)} times, expected 1; nothing written:\n{old}")
        iface = ws_pattern(old).sub(lambda _: new, iface, count=1)
    readme, rnl = read(readme_p)
    if "`fra_relative_scale/" in readme:
        raise SystemExit("the README rows are there already: nothing written")
    readme = readme.rstrip("\n") + "\n" + README
    write(plan_p, plan, pnl)
    write(iface_p, iface, inl)
    write(readme_p, readme, rnl)
    print("plan Section 51.7's paragraph, interfaces.md Section 30's paragraphs and the README rows written")


if __name__ == "__main__":
    main()
