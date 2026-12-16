"""Checks framework_plan.md's Section 80 on its own, since check_note_structure.py counts only what lies before the
References heading and Section 80 lies after it: each of Eqs. 295 to 302 tagged once and referred to in the section,
each of Tables 178 to 181 captioned once and named in its text before the caption, each of Figures 203 to 211 placed
once, named before its image and its file present (a PNG and a PDF, the screenshots of Figures 209 to 211 a PNG
alone), every key the section cites defined once in the references, and [A18] and [WB1] to [WB3] cited. Prints each
check with what it found and what was expected. Run from this folder."""
import re
from pathlib import Path

PLAN = Path(__file__).resolve().parent.parent / "framework_plan.md"


def report(name, found, expected, ok):
    print(f"{'ok  ' if ok else 'FAIL'} {name}: found {found}; expected {expected}")
    return ok


def main():
    text = PLAN.read_text(encoding="utf-8").replace("\r\n", "\n")
    start = text.index("\n## 80. ")
    end = text.find("\n## ", start + 1)
    sec = text[start:] if end < 0 else text[start:end]
    ok = True
    for n in range(295, 303):
        tags = len(re.findall(r"\\tag\{" + str(n) + r"\}", text))
        ok &= report(f"Eq. {n} tagged", tags, 1, tags == 1)
        refs = len(re.findall(r"Eqs?\. \((?:\d+\) and \()?" + str(n) + r"\)", sec))
        ok &= report(f"Eq. {n} referred to in Section 80", refs, ">= 1", refs >= 1)
    for n in range(178, 182):
        caps = [m.start() for m in re.finditer(r"\n\*Table " + str(n) + r"\.", text)]
        ok &= report(f"Table {n} captioned", len(caps), 1, len(caps) == 1)
        named = [m.start() for m in re.finditer(r"(?<!\*)Table " + str(n) + r"\b", sec)]
        first = start + named[0] if named else None
        ok &= report(f"Table {n} named before its caption", first, f"< {caps[0] if caps else None}",
                     bool(named and caps and first < caps[0]))
    for n in range(203, 212):
        imgs = [m for m in re.finditer(r"\n!\[Figure " + str(n) + r"\]\(([^)]+)\)", text)]
        ok &= report(f"Figure {n} placed", len(imgs), 1, len(imgs) == 1)
        if imgs:
            link = imgs[0].group(1)
            pdf = n not in (209, 210, 211)  # Figures 209 to 211 are screenshots, a PNG alone
            there = (PLAN.parent / link).exists() and (not pdf or (PLAN.parent / link).with_suffix(".pdf").exists())
            what = f"Figure {n} files {link}" + (" and its PDF" if pdf else "")
            ok &= report(what, "present" if there else "missing", "present", there)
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
    ok &= report("keys cited in Section 80 defined once", missing or "all", "all", not missing)
    absent = [k for k in ("A18", "WB1", "WB2", "WB3") if k not in cited]
    ok &= report("[A18] and [WB1] to [WB3] cited in Section 80", absent or "all", "all", not absent)
    print(f"cited in Section 80: {sorted(cited)}")
    print("all checks passed" if ok else "SOME CHECKS FAILED")


if __name__ == "__main__":
    main()
