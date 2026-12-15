"""Renumbers framework_plan.md's equations, tables and figures after plan Section 44 gains its subsections 44.3 and 44.4
(clock_sync_notes.py): six equations after Eq. 147 (old Eqs. 148 and up shift by 6), one table before the old Table 86
(old Tables 86 and up shift by 1) and one figure after Figure 119 (old Figures 120 and up shift by 1); and every
reference to those numbers elsewhere: the plan's own text (not its References section), the other notes where a line
names the plan (they keep numberings of their own), the code's comments (all but those citing Heinzel's paper on flat-top
windows, [H], or Ruediger and Schilling), the archive index and the figure scripts. A number in a reference to another
document (a line, or the line before it, citing [H] or [A4] (Heinzel's paper), Heinzel, an HFT window,
Ruediger, Schilling or Section D. of the paper) is left as it is, except the lines of FORCE_CHANGE, checked by eye.

Usage: python clock_sync_renumber.py <repository root> [--apply]
Without --apply it writes nothing and prints every change and every skipped match at or above the thresholds, for
review; with --apply it rewrites the files (keeping their line ends) and prints the same list.
"""
import re
import sys
from pathlib import Path

EQ_FROM, EQ_SHIFT = 148, 6
TAB_FROM, TAB_SHIFT = 86, 1
FIG_FROM, FIG_SHIFT = 120, 1

KEY = re.compile(r"(?P<tag>\\tag\{)(?P<tagn>\d+)\}"
                 r"|(?P<kw>\b(?:Eqs?\.|Equations?)\s*|\bFig(?:ures?|s?\.)\s*|\bTables?\s*)"
                 r"(?P<seq>\(?\d+\)?(?:(?:\s*(?:,|and|to|or|–|-)\s*)\(?\d+\)?)*)")
NUM = re.compile(r"\d+")
EXTERNAL = re.compile(r"\[H\]|\[H,|\[A4\]|Heinzel|Ruediger|Schilling|Section D\.\d|D\.3\.|HFT\d")
PLANNAME = re.compile(r"\bplan\b|framework_plan", re.I)

# notes that keep numberings of their own (or cite other documents' numbers): a number there is the plan's only where
# the line names the plan
OWN_NUMBERING = {"notes/framework/frontend_tests.md", "notes/framework/hp_dsa_comparison.md",
                 "notes/framework/impedance_plan.md", "notes/framework/interfaces.md", "notes/framework/recording.md",
                 "notes/Soundcard_measurement_apps_survey.md", "notes/tonebench_analysis.md",
                 "notes/framework/research_records/distortion_standards_findings.md"}
# checked by eye: lines changed although they mention another document (all their numbers are the plan's), and lines
# left as they are (the archive index's rows on earlier renumberings, and a row whose numbers were already historical)
FORCE_CHANGE = {("notes/framework/framework_plan.md", 11756), ("notes/framework/interfaces.md", 460)}
FORCE_SKIP = {("notes/framework/scripts_archive/README.md", n) for n in (82, 685, 686, 759)}


def kind_of(kw):
    if kw.startswith("Eq"):
        return "eq"
    if kw.startswith("Fig"):
        return "fig"
    return "tab"


def shifted(kind, n):
    if kind == "eq":
        return n + EQ_SHIFT if n >= EQ_FROM else n
    if kind == "fig":
        return n + FIG_SHIFT if n >= FIG_FROM else n
    return n + TAB_SHIFT if n >= TAB_FROM else n


def at_threshold(kind, n):
    return n >= {"eq": EQ_FROM, "fig": FIG_FROM, "tab": TAB_FROM}[kind]


def files(root):
    out = [root / "notes/framework/framework_plan.md"]
    for pattern in ("notes/*.md", "notes/framework/*.md", "notes/framework/research_records/*.md", "*.md",
                    "frontend/*.md", "gateway/*.md", "engine/*.md", "engine/diagnostics/*.md"):
        out += sorted(root.glob(pattern))
    for d, exts in (("engine/src", ("*.cpp", "*.h")), ("engine/diagnostics", ("*.cpp", "*.h")),
                    ("gateway/src", ("*.cpp", "*.h")), ("gateway/checks", ("*.cpp", "*.h")),
                    ("frontend/web", ("*.js", "*.html", "*.css")), ("frontend/checks", ("*.js", "*.py")),
                    ("frontend/scm_client", ("*.py",)), ("frontend/tools", ("*.py",))):
        for e in exts:
            out += sorted((root / d).glob(e))
    out.append(root / "notes/framework/scripts_archive/README.md")
    out += sorted((root / "notes/framework/scripts_archive").glob("fig_*.py"))
    seen, uniq = set(), []
    for p in out:
        if p.is_file() and p not in seen:
            seen.add(p)
            uniq.append(p)
    return uniq


def process(root, path, apply, report):
    rel = path.relative_to(root).as_posix()
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    lines = raw.replace("\r\n", "\n").split("\n")
    is_plan = rel == "notes/framework/framework_plan.md"
    in_refs = False
    changed = False
    for i, line in enumerate(lines):
        if is_plan:
            if line.startswith("## References"):
                in_refs = True
            elif line.startswith("## ") and in_refs:
                in_refs = False
        if is_plan and in_refs:
            continue

        def repl(m):
            if m.group("tag") is not None:
                n = int(m.group("tagn"))
                if not at_threshold("eq", n):
                    return m.group(0)
                if not is_plan:
                    report.append((rel, i + 1, "skip (a tag outside the plan)", m.group(0), m.group(0)))
                    return m.group(0)
                new = f"\\tag{{{shifted('eq', n)}}}"
                report.append((rel, i + 1, "change", m.group(0), new))
                return new
            kind = kind_of(m.group("kw"))
            nums = [int(x) for x in NUM.findall(m.group("seq"))]
            if not any(at_threshold(kind, n) for n in nums):
                return m.group(0)
            reason = None
            prev = lines[i - 1] if i else ""
            if (rel, i + 1) in FORCE_SKIP:
                reason = "skip (kept as written, checked)"
            elif (rel, i + 1) in FORCE_CHANGE:
                reason = None
            # another document's numbers here are its equations, all below 200 in Heinzel's paper (the plan cites up to
            # its Eq. 194); a figure, a table or an equation from 200 up beside such a citation is the plan's own
            elif kind == "eq" and max(nums) < 200 and (EXTERNAL.search(line) or EXTERNAL.search(prev)):
                reason = "skip (cites another document)"
            elif rel in OWN_NUMBERING and not PLANNAME.search(line):
                reason = "skip (this note's own numbering)"
            if reason:
                report.append((rel, i + 1, reason, m.group(0), m.group(0)))
                return m.group(0)
            spans = len(nums) > 1 and any(at_threshold(kind, n) for n in nums) and \
                not all(at_threshold(kind, n) for n in nums) and re.search(r"\bto\b|–|-", m.group("seq"))
            new = m.group("kw") + NUM.sub(lambda k: str(shifted(kind, int(k.group(0)))), m.group("seq"))
            report.append((rel, i + 1, "CHANGE, a range across the insertion" if spans else "change", m.group(0), new))
            return new

        new_line = KEY.sub(repl, line)
        if new_line != line:
            lines[i] = new_line
            changed = True
    if apply and changed:
        text = "\n".join(lines)
        path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))


def main():
    root = Path(sys.argv[1]).resolve()
    apply = "--apply" in sys.argv
    report = []
    for p in files(root):
        process(root, p, apply, report)
    for rel, n, what, old, new in report:
        print(f"{rel}:{n}: {what}: {old!r} -> {new!r}")
    counts = {}
    for _, _, what, _, _ in report:
        counts[what] = counts.get(what, 0) + 1
    print("summary:", counts, "(applied)" if apply else "(dry run)")


if __name__ == "__main__":
    main()
