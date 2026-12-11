"""Mark findings of the UI audit (notes/framework/ui_audit.md) as fixed or partly fixed, and recount the table.

Each line of the list file is  ID|F|commits|text  (F fixed, P partly fixed, O open with a note; text optional for F).
A finding's status line, the last lines of its bullet from "**Fixed**", "**Partly fixed**" or "**Open.**" on, is
replaced or added; then the table of the section "Where the fixes stand" is counted again from the status lines.
Run from the repository root:  python notes/framework/scripts_archive/ui_fixes/mark_audit_fixes.py <list file>
"""
import re
import sys
import textwrap

PATH = "notes/framework/ui_audit.md"
PAGES = {"SWP": "Sweeps", "FLT": "Filters", "CAL": "Calibration", "MTR": "Meters", "FIL": "Files and Record",
         "LCK": "Lock-in", "GEN": "Generator", "FRA": "FRA", "IMP": "Impedance", "MAIN": "Main",
         "SHR": "Shared parts"}
MARK = re.compile(r"^  \*\*(Fixed|Partly fixed|Open\.)\*\*")
ID = re.compile(r"^- \*\*([A-Z]+-\d+)\b")


def status_lines(kind, shas, text):
    if kind == "F":
        s = f"**Fixed** in {shas}." + (f" {text}" if text else "")
    elif kind == "P":
        s = f"**Partly fixed** in {shas}. {text}"
    else:
        s = f"**Open.** {text}"
    return textwrap.wrap(s, width=118, initial_indent="  ", subsequent_indent="  ",
                         break_long_words=False, break_on_hyphens=False)


def main():
    rows = {}
    with open(sys.argv[1], encoding="utf-8") as f:
        for line in f:
            if line.strip():
                fid, kind, shas, text = line.rstrip("\n").split("|", 3)
                rows[fid] = (kind, shas, text.strip())
    with open(PATH, encoding="utf-8", newline="") as f:
        src = f.read()
    eol = "\r\n" if "\r\n" in src else "\n"
    lines = src.split(eol)
    out, i, seen = [], 0, set()
    counts = {p: {"F": 0, "P": 0, "O": 0} for p in PAGES}
    while i < len(lines):
        m = ID.match(lines[i])
        if not m:
            out.append(lines[i]); i += 1; continue
        fid = m.group(1)
        body = [lines[i]]; i += 1
        while i < len(lines) and lines[i].startswith("  "):
            body.append(lines[i]); i += 1
        k = next((j for j, l in enumerate(body) if j > 0 and MARK.match(l)), None)
        old = body[k:] if k is not None else []
        if k is not None:
            body = body[:k]
        if fid in rows:
            seen.add(fid)
            new = status_lines(*rows[fid])
        else:
            new = old
        out.extend(body + new)
        st = new[0] if new else ""
        kind = "F" if "**Fixed**" in st else "P" if "**Partly fixed**" in st else "O"
        counts[fid.split("-")[0]][kind] += 1
    missing = set(rows) - seen
    if missing:
        sys.exit(f"not found in the audit: {sorted(missing)}")
    text = eol.join(out)
    tot = {"F": 0, "P": 0, "O": 0}
    table = ["| Page | Fixed | Partly fixed | Open |", "|---|---|---|---|"]
    for p, n in PAGES.items():
        c = counts[p]
        for k in tot:
            tot[k] += c[k]
        table.append(f"| {n} | {c['F']} | {c['P']} | {c['O']} |")
    table.append(f"| All | {tot['F']} | {tot['P']} | {tot['O']} |")
    start = text.index("| Page | Fixed | Partly fixed | Open |")
    end = text.index("| All |", start)
    end = text.index(eol, end)
    text = text[:start] + eol.join(table) + text[end:]
    with open(PATH, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    print(tot, sum(tot.values()))


if __name__ == "__main__":
    main()
