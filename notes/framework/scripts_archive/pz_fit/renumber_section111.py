"""Shift the table, figure and equation numbers of plan Section 111 (section111.md and the two scripts' printed titles)
when another session has taken numbers first. The ranges are the section's own: every number in them is moved by the
offset given, the highest first so that no number is moved twice.

Run:  python renumber_section111.py TABLE_FROM TABLE_TO FIGURE_FROM FIGURE_TO EQ_FROM EQ_TO OFFSET_T OFFSET_F OFFSET_E
e.g.  python renumber_section111.py 273 281 348 354 449 464 1 1 0
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = [HERE / "section111.md", HERE / "pz_fit_candidates.py", HERE / "fig_pz_fit.py"]


def shift(text, word, lo, hi, off):
    if off == 0:
        return text
    for n in range(hi, lo - 1, -1):
        text = re.sub(rf"(?<![0-9]){word}(\s+){n}(?![0-9])", lambda m, n=n: f"{word}{m.group(1)}{n + off}", text)
    return text


def shift_plural(text, word, lo, hi, off):
    """'Tables 274 to 280', 'Figures 353 and 354', 'Eqs. 450 to 453': every number after the plural word in the range."""
    if off == 0:
        return text

    def fix(m):
        return re.sub(r"(?<![0-9])(\d+)(?![0-9])", lambda k: str(int(k.group(1)) + off)
                      if lo <= int(k.group(1)) <= hi else k.group(1), m.group(0))

    return re.sub(rf"{word}\s+\d+(?:(?:,|\s+to|\s+and|,\s+and)\s+\d+)*", fix, text)


def main():
    t_lo, t_hi, f_lo, f_hi, e_lo, e_hi, t_off, f_off, e_off = (int(x) for x in sys.argv[1:10])
    for path in FILES:
        text = path.read_text(encoding="utf-8")
        before = text
        text = shift(text, "Table", t_lo, t_hi, t_off)
        text = shift_plural(text, "Tables", t_lo, t_hi, t_off)
        text = shift(text, "Figure", f_lo, f_hi, f_off)
        text = shift_plural(text, "Figures", f_lo, f_hi, f_off)
        if e_off:
            text = shift(text, "Eq.", e_lo, e_hi, e_off)
            text = shift_plural(text, "Eqs.", e_lo, e_hi, e_off)
            for n in range(e_hi, e_lo - 1, -1):
                text = text.replace(f"\\tag{{{n}}}", f"\\tag{{{n + e_off}}}")
        if text != before:
            path.write_text(text, encoding="utf-8")
            print(f"{path.name}: renumbered")
        else:
            print(f"{path.name}: unchanged")


if __name__ == "__main__":
    main()
