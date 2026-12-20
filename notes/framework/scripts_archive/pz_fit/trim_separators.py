"""Cuts the section separator comments ("// ---- name ----..." and "# ---- name ----...") of the curve fit's files to 120
characters, the repository's line length, leaving every other line alone.

Run from the repository's root:  python notes/framework/scripts_archive/pz_fit/trim_separators.py
"""
import re
from pathlib import Path

FILES = ["gateway/src/pz_fit.cpp", "gateway/checks/pzfit_check.cpp",
         "notes/framework/scripts_archive/pz_fit/pzfit_reference.py"]


def main():
    for name in FILES:
        p = Path(name)
        lines = p.read_text(encoding="utf-8").split("\n")
        n = 0
        for i, s in enumerate(lines):
            if len(s) > 120 and re.match(r"^\s*(//|#) ---- .*-$", s):
                lines[i] = s[:120]
                n += 1
        p.write_text("\n".join(lines), encoding="utf-8", newline="\n")
        print(name, n, "separators trimmed")


if __name__ == "__main__":
    main()
