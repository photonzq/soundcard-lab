"""Usability review Section 7: the main page's live readouts are written through showIn (plot.js), which leaves a
readout alone while text is selected in it and otherwise writes only what changed.

Each statement `$("id").innerHTML = <expression>;` of the listed readouts becomes `showIn($("id"), <expression>);`.
A statement ends at the first line ending in ";" whose next line is indented no deeper than the statement's first
line. Run once from anywhere: python readouts_keep_selection.py <path to frontend/web/app.js>
"""
import re
import sys

IDS = ["tone-state", "engine", "events", "peaks", "scope-info", "avg-state", "cross-info", "m-wave", "m-spec"]


def indent(line):
    return len(line) - len(line.lstrip(" "))


def main(path):
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    lines = raw.split(nl)
    for ident in IDS:
        # an emptying (`= "";`, where the data stopped coming) stays as it is
        start = [i for i, l in enumerate(lines) if f'$("{ident}").innerHTML = ' in l and not l.rstrip().endswith('= "";')]
        if len(start) != 1:
            raise SystemExit(f"{ident}: {len(start)} statements found, expected 1")
        i = start[0]
        lines[i] = lines[i].replace(f'$("{ident}").innerHTML = ', f'showIn($("{ident}"), ', 1)
        base = indent(lines[i])
        j = i
        while not (lines[j].rstrip().endswith(";") and (j + 1 >= len(lines) or indent(lines[j + 1]) <= base
                                                         or not lines[j + 1].strip())):
            j += 1
        lines[j] = re.sub(r";\s*$", ");", lines[j].rstrip())
        print(f"{ident}: lines {i + 1} to {j + 1}")
    open(path, "w", encoding="utf-8", newline="").write(nl.join(lines))


if __name__ == "__main__":
    main(sys.argv[1])
