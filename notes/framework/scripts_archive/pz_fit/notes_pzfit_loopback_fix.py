"""Proofreading of plan Section 111.16 after notes_pzfit_loopback.py: Table 286's chi-square of the Fixed Order 3/0 row
written as 3903 rather than in a program's shorthand, the closest fit at the bounds given its deviation (within 0.051 dB
and 0.09 degrees of every point), and the right-half-plane roots said to act much as all-pass sections, their zeros
lying near, not at, their mirror images. Keeps section111.md equal to the plan's Section 111 and adds this row.

Run:  python notes_pzfit_loopback_fix.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from notes_pzfit_loopback import edit_block  # noqa: E402

HERE = Path(__file__).resolve().parent
FW = HERE.parents[1]
PLAN = FW / "framework_plan.md"
SECTION = HERE / "section111.md"
README = FW / "scripts_archive" / "README.md"

TABLE_EDIT = ("| Fixed Order | 1 | 3 / 0 | 3.9e+03 |", "| Fixed Order | 1 | 3 / 0 | 3903 |")
PARA_EDITS = [
    ("**At a floor of 0 the fit follows departures of thousandths of a dB.**",
     "closest fit, 20 poles and 20 zeros with $\\chi^2_\\nu = 67.9$, made in the gateway in 1.1 s (Table 286).",
     "closest fit, 20 poles and 20 zeros with $\\chi^2_\\nu = 67.9$, made in the gateway in 1.1 s and within 0.051 dB "
     "and 0.09° of every point (Table 286)."),
    ("**The edge takes pairs of high $Q$ near the Nyquist frequency.**",
     "The fits take that with roots in the right half-plane, which with zeros mirrored about the imaginary axis act as "
     "all-pass sections,",
     "The fits take that with roots in the right half-plane, which, with zeros near their mirror images about the "
     "imaginary axis, act much as all-pass sections,"),
]
ROW = ("| `pz_fit/notes_pzfit_loopback_fix.py` | Proofreading of Section 111.16: Table 286's chi-square of 3903 written "
       "out, the closest fit at the bounds given its deviation, the right-half-plane roots said to act much as "
       "all-pass sections; keeps section111.md equal to the plan's Section 111. | Historical |")


def main():
    text = PLAN.read_bytes().decode("utf-8")
    assert text.count(TABLE_EDIT[0]) == 1
    text = text.replace(*TABLE_EDIT)
    blocks = text.split("\n\n")
    for anchor, old, new in PARA_EDITS:
        edit_block(blocks, anchor, [(old, new)])
    text = "\n\n".join(blocks)
    PLAN.write_bytes(text.encode("utf-8"))
    sec = text[text.index("## 111. A curve fit"):]
    SECTION.write_bytes(sec.replace("\n", "\r\n").encode("utf-8"))
    rd = README.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in rd else "\n"
    lines = rd.split(nl)
    at = [i for i, ln in enumerate(lines) if ln.startswith("| `pz_fit/notes_pzfit_loopback_eq.py` |")]
    assert len(at) == 1 and not any(ln.startswith(ROW[:40]) for ln in lines)
    lines.insert(at[0] + 1, ROW)
    README.write_bytes(nl.join(lines).encode("utf-8"))
    over = [ln for ln in sec.split("\n") if len(ln) > 120 and not ln.startswith(("|", "#"))
            and "\\frac" not in ln]
    print(f"done; prose lines over 120 characters in Section 111: {len(over)}")


if __name__ == "__main__":
    main()
