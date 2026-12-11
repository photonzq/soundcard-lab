"""Sets each page's <h1> heading and <title> to its link's name in the shared header (ui_audit.md, SHR-16; the user
took the proposal): "Scope and spectrum", "Generator", "Lock-in", "FRA", "Sweeps", "Impedance", "Meters", "Files",
"Filters", "Calibration". Prints the pages it changed. Argument: the frontend/web folder.
"""
import re
import sys
from pathlib import Path

NAMES = {"index": "Scope and spectrum", "generator": "Generator", "lockin": "Lock-in", "fra": "FRA", "sweeps": "Sweeps",
         "impedance": "Impedance", "meters": "Meters", "files": "Files", "filters": "Filters",
         "calibration": "Calibration"}


def main():
    web = Path(sys.argv[1])
    for page, name in NAMES.items():
        p = web / f"{page}.html"
        s = p.read_text(encoding="utf-8")
        t = re.sub(r"<title>[^<]*</title>", f"<title>{name}</title>", s, count=1)
        t = re.sub(r"<h1>[^<]*</h1>", f"<h1>{name}</h1>", t, count=1)
        if t != s:
            with open(p, "w", encoding="utf-8", newline="") as f:
                f.write(t)
            print("changed", page)


if __name__ == "__main__":
    main()
