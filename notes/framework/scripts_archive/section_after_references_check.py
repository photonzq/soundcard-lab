"""Checks one section of framework_plan.md that lies after the References heading, which check_note_structure.py does
not read (it counts only what comes before that heading): each equation of a range tagged once in the plan and referred
to in the section, each table of a range captioned once and named in the section before its caption, each figure of a
range placed once, named before its image and its files present (a PNG and a PDF, or a PNG alone for the figures
given as screenshots), every key the section cites defined once in the references, and the keys given cited. The same
checks as waterfall_section_check.py, which is fixed to Section 80, with the section and its numbers as arguments.
Prints each check with what it found and what was expected.

Usage: python section_after_references_check.py SECTION EQ_FIRST EQ_LAST TABLE_FIRST TABLE_LAST FIG_FIRST FIG_LAST
       [--screenshots N,N,...] [--keys KEY,KEY,...]
e.g.   python section_after_references_check.py 82 304 312 184 187 212 212 --keys M21
"""
import argparse
import re
from pathlib import Path

PLAN = Path(__file__).resolve().parent.parent / "framework_plan.md"


def report(name, found, expected, ok):
    print(f"{'ok  ' if ok else 'FAIL'} {name}: found {found}; expected {expected}")
    return ok


def main():
    p = argparse.ArgumentParser()
    for name in ("section", "eq_first", "eq_last", "table_first", "table_last", "fig_first", "fig_last"):
        p.add_argument(name, type=int)
    p.add_argument("--screenshots", default="")
    p.add_argument("--keys", default="")
    a = p.parse_args()
    shots = {int(s) for s in a.screenshots.split(",") if s}
    keys = [k for k in a.keys.split(",") if k]

    text = PLAN.read_text(encoding="utf-8").replace("\r\n", "\n")
    start = text.index(f"\n## {a.section}. ")
    end = text.find("\n## ", start + 1)
    sec = text[start:] if end < 0 else text[start:end]
    ok = True
    for n in range(a.eq_first, a.eq_last + 1):
        tags = len(re.findall(r"\\tag\{" + str(n) + r"\}", text))
        ok &= report(f"Eq. {n} tagged", tags, 1, tags == 1)
        refs = len(re.findall(r"Eqs?\. \((?:\d+\) and \()?" + str(n) + r"\)|Eq\. " + str(n) + r"\b", sec))
        ok &= report(f"Eq. {n} referred to in Section {a.section}", refs, ">= 1", refs >= 1)
    for n in range(a.table_first, a.table_last + 1):
        caps = [m.start() for m in re.finditer(r"\n\*Table " + str(n) + r"\.", text)]
        ok &= report(f"Table {n} captioned", len(caps), 1, len(caps) == 1)
        named = [m.start() for m in re.finditer(r"(?<!\*)Table\s+" + str(n) + r"\b", sec)]
        first = start + named[0] if named else None
        ok &= report(f"Table {n} named before its caption", first, f"< {caps[0] if caps else None}",
                     bool(named and caps and first < caps[0]))
    for n in range(a.fig_first, a.fig_last + 1):
        imgs = list(re.finditer(r"\n!\[Figure " + str(n) + r"\]\(([^)]+)\)", text))
        ok &= report(f"Figure {n} placed", len(imgs), 1, len(imgs) == 1)
        if imgs:
            link = imgs[0].group(1)
            pdf = n not in shots
            there = (PLAN.parent / link).exists() and (not pdf or (PLAN.parent / link).with_suffix(".pdf").exists())
            ok &= report(f"Figure {n} files {link}" + (" and its PDF" if pdf else ""),
                         "present" if there else "missing", "present", there)
            named = [m.start() for m in re.finditer(r"(?<![\[*])Figures? (?:\d+ (?:to|and) )?" + str(n) + r"\b", sec)]
            first = start + named[0] if named else None
            ok &= report(f"Figure {n} named before its image", first, f"< {imgs[0].start()}",
                         bool(named and first < imgs[0].start()))
    refs_part = text[text.index("\n## References"):]
    defined = re.findall(r"^- \[([A-Z]{1,2}\d+)\]", refs_part, flags=re.M)
    cited = set()
    for group in re.findall(r"\[([A-Z]{1,2}\d+(?:[,;][^\]]*)?)\]", sec):
        cited.update(re.findall(r"(?:^|; )([A-Z]{1,2}\d+)", group))
    missing = sorted(k for k in cited if defined.count(k) != 1)
    ok &= report(f"keys cited in Section {a.section} defined once", missing or "all", "all", not missing)
    absent = [k for k in keys if k not in cited]
    ok &= report(f"{keys} cited in Section {a.section}", absent or "all", "all", not absent)
    print(f"cited in Section {a.section}: {sorted(cited)}")
    print("all checks passed" if ok else "SOME CHECKS FAILED")


if __name__ == "__main__":
    main()
