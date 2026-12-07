"""Structure checks for the survey note: references, figures, tables and equations.

Usage: python check_note_structure.py <note.md>

Prints one line per check with the value found, the expected value and ok/FAIL:
  1. every reference key cited in the text ([M3], [V8–V11], [A5, p. 6; A4]) is defined in the reference list,
     and every defined key is cited at least once outside the reference list;
  2. the figures appear as ![Figure N] in the order 1, 2, 3, ... and the text cites each one before or at
     the place where it appears, with first citations in the same order;
  3. the table captions (*Table N.) run 1, 2, 3, ... and the first citation of each comes in order;
  4. the equation tags run 1, 2, 3, ... and no "Eq." reference points past the last tag;
  5. each figure file named in an image link exists.
"""

import re
import sys
from pathlib import Path


def report(name, value, expected, ok):
    print(f"{'ok  ' if ok else 'FAIL'} {name}: found {value}; expected {expected}")
    return ok


def expand_keys(group):
    """'V8–V11' -> V8..V11; 'A5' -> A5; strips locators after a comma."""
    keys = []
    for part in group.split(";"):
        token = part.strip().split(",")[0].strip()
        m = re.fullmatch(r"([A-Z]{1,2})(\d+)[–-]([A-Z]{1,2})?(\d+)", token)
        if m:
            keys += [f"{m.group(1)}{i}" for i in range(int(m.group(2)), int(m.group(4)) + 1)]
        elif re.fullmatch(r"[A-Z]{1,2}\d+", token):
            keys.append(token)
    return keys


def main(path):
    text = Path(path).read_text(encoding="utf-8")
    body, _, refs = text.partition("\n## References")
    defined = re.findall(r"^- \[([A-Z]{1,2}\d+)\]", refs, flags=re.M)
    cited = set()
    for group in re.findall(r"\[([A-Z]{1,2}\d+[^\]]*)\]", body):
        cited.update(expand_keys(group))
    all_ok = True
    missing = sorted(cited - set(defined))
    unused = sorted(set(defined) - cited)
    all_ok &= report("cited keys without a reference entry", missing or "none", "none", not missing)
    all_ok &= report("reference entries never cited", unused or "none", "none", not unused)
    dupes = sorted({k for k in defined if defined.count(k) > 1})
    all_ok &= report("duplicate reference keys", dupes or "none", "none", not dupes)

    figs = [int(n) for n in re.findall(r"^!\[Figure (\d+)\]", body, flags=re.M)]
    all_ok &= report("figure order", figs, list(range(1, len(figs) + 1)), figs == list(range(1, len(figs) + 1)))
    first_fig = []
    for m in re.finditer(r"(?<!\[)Figures? (\d+)", body):
        n = int(m.group(1))
        if n not in first_fig:
            first_fig.append(n)
    all_ok &= report("first citations of figures", first_fig, sorted(first_fig), first_fig == sorted(first_fig))
    for n in figs:
        img = re.search(rf"^!\[Figure {n}\]", body, flags=re.M).start()
        cite = re.search(rf"(?<!\[)Figure {n}\b(?!\])", body)
        all_ok &= report(f"Figure {n} cited before its image", cite.start() if cite else None, f"< {img}",
                         bool(cite) and cite.start() < img)
        link = re.search(rf"^!\[Figure {n}\]\(([^)]+)\)", body, flags=re.M).group(1)
        exists = (Path(path).parent / link).exists()
        all_ok &= report(f"Figure {n} file {link}", "exists" if exists else "missing", "exists", exists)

    tables = [int(n) for n in re.findall(r"^\*Table (\d+)\.", body, flags=re.M)]
    all_ok &= report("table order", tables, list(range(1, len(tables) + 1)),
                     tables == list(range(1, len(tables) + 1)))
    first_tab = []
    for m in re.finditer(r"(?<!\*)Table (\d+)\b", body):
        n = int(m.group(1))
        if n not in first_tab:
            first_tab.append(n)
    all_ok &= report("first citations of tables", first_tab, sorted(first_tab), first_tab == sorted(first_tab))

    tags = [int(n) for n in re.findall(r"\\tag\{(\d+)\}", body)]
    all_ok &= report("equation tags", tags, list(range(1, len(tags) + 1)), tags == list(range(1, len(tags) + 1)))
    eq_refs = [int(n) for n in re.findall(r"Eqs?\.\s*\(?(\d+)", body)]
    eq_refs += [int(n) for n in re.findall(r"Eqs?\.\s*\(?\d+\)?[–-](\d+)", body)]
    worst = max(eq_refs) if eq_refs else 0
    all_ok &= report("highest equation referenced", worst, f"<= {max(tags) if tags else 0}",
                     worst <= (max(tags) if tags else 0))
    print("all checks passed" if all_ok else "SOME CHECKS FAILED")


if __name__ == "__main__":
    main(sys.argv[1])
