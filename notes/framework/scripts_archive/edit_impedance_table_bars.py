r"""In the table rows of impedance_plan.md, writes absolute values inside mathematics as \lvert ... \rvert, so that no
'|' inside a formula is read as a table column by a Markdown previewer (check_previewer_rules.py).

Run once: python edit_impedance_table_bars.py <path to impedance_plan.md>
"""
import re
import sys
from pathlib import Path


def fix_math(span):
    return re.sub(r"\|([^|$]+)\|", r"\\lvert \1\\rvert", span)


def main(path):
    p = Path(path)
    raw = p.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    out = []
    n = 0
    for line in raw.split(nl):
        if line.startswith("|"):
            new = re.sub(r"\$[^$]+\$", lambda m: fix_math(m.group(0)), line)
            n += new != line
            line = new
        out.append(line)
    p.write_bytes(nl.join(out).encode("utf-8"))
    print(f"{n} table rows changed")


if __name__ == "__main__":
    main(sys.argv[1])
