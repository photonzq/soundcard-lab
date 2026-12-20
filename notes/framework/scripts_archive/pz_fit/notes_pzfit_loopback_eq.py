"""Eq. 468 of plan Section 111.16 set over two lines with `aligned`, so that its tag clears the equation in a narrow
preview, and Eq. 467's source line kept within 120 characters; keeps section111.md equal to the plan's Section 111
and adds this script's row to the archive README.

Run:  python notes_pzfit_loopback_eq.py
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
FW = HERE.parents[1]
PLAN = FW / "framework_plan.md"
SECTION = HERE / "section111.md"
README = FW / "scripts_archive" / "README.md"

EDITS = [
    ("H_\\mathrm{HP}(f) = \\prod_{i=1}^{4} \\frac{jf}{jf + p_i}, \\qquad p_i = 0.269,\\ 0.762,\\ 1.608,\\ "
     "3.795\\ \\mathrm{Hz}, \\tag{467}",
     "H_\\mathrm{HP}(f) = \\prod_{i=1}^{4} \\frac{jf}{jf + p_i}, \\qquad\n"
     "p_i = 0.269,\\ 0.762,\\ 1.608,\\ 3.795\\ \\mathrm{Hz}, \\tag{467}"),
    ("\\lvert H_\\mathrm{HP}(f) \\rvert^2 = \\prod_{i=1}^{4} \\frac{f^2}{f^2 + p_i^2} = 0.99644 \\times "
     "0.97214 \\times 0.88671 \\times 0.58425 = 0.50183, \\tag{468}",
     "\\begin{aligned}\n"
     "\\lvert H_\\mathrm{HP}(f) \\rvert^2 &= \\prod_{i=1}^{4} \\frac{f^2}{f^2 + p_i^2} \\\\\n"
     "&= 0.99644 \\times 0.97214 \\times 0.88671 \\times 0.58425 = 0.50183,\n"
     "\\end{aligned} \\tag{468}"),
]
ROW = ("| `pz_fit/notes_pzfit_loopback_eq.py` | Eq. 468 set over two lines with `aligned` and Eq. 467's source line "
       "kept within 120 characters, after `notes_pzfit_loopback.py`; keeps section111.md equal to the plan's Section "
       "111. | Historical |")


def main():
    text = PLAN.read_bytes().decode("utf-8")
    for old, new in EDITS:
        assert text.count(old) == 1, old[:50]
        text = text.replace(old, new)
    PLAN.write_bytes(text.encode("utf-8"))
    sec = text[text.index("## 111. A curve fit"):]
    SECTION.write_bytes(sec.replace("\n", "\r\n").encode("utf-8"))
    rd = README.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in rd else "\n"
    anchor = "| `pz_fit/notes_pzfit_loopback.py` |"
    lines = rd.split(nl)
    at = [i for i, ln in enumerate(lines) if ln.startswith(anchor)]
    assert len(at) == 1 and not any(ln.startswith(ROW[:40]) for ln in lines)
    lines.insert(at[0] + 1, ROW)
    README.write_bytes(nl.join(lines).encode("utf-8"))
    print("Eqs. 467 and 468 split; section111.md equal; README row added")


if __name__ == "__main__":
    main()
