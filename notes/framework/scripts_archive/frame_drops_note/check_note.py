"""Checks of the frame-drops note (e2x2_frame_drops.md) after the move, printed as value, reference and result, without
asserts: the equation tags, tables and figures are numbered 1, 2, ... in reading order; every figure's image exists in
figures/; every equation, table, figure and section the note cites by number exists in the note (references after
`framework_plan.md`, another note's name or inside a citation's brackets are skipped); and every citation key in
brackets has an entry under the note's "## References".

    python check_note.py NOTE.md [FIGURES_DIR]"""
import re
import sys
from pathlib import Path


def main():
    note = Path(sys.argv[1])
    figdir = Path(sys.argv[2]) if len(sys.argv) > 2 else note.parent / "figures"
    text = note.read_text(encoding="utf-8").replace("\r\n", "\n")
    body, _, refs = text.partition("\n## References\n")
    problems = 0

    def report(name, value, ref, ok):
        nonlocal problems
        problems += 0 if ok else 1
        print(f"{'ok  ' if ok else 'FAIL'} {name}: {value} (expected {ref})")

    tags = [int(x) for x in re.findall(r"\\tag\{(\d+)\}", body)]
    report("equation tags in order", tags[:3] + ["..."] + tags[-3:], "1 to N without gaps", tags == list(range(1, len(tags) + 1)))
    tabs = [int(x) for x in re.findall(r"(?m)^\*Table (\d+)\.", body)]
    report("table captions in order", f"{len(tabs)} tables", "1 to N", tabs == list(range(1, len(tabs) + 1)))
    figs = [int(x) for x in re.findall(r"(?m)^!\[Figure (\d+)\]", body)]
    report("figure images in order", f"{len(figs)} figures", "1 to N", figs == list(range(1, len(figs) + 1)))
    caps = [int(x) for x in re.findall(r"(?m)^\*Figure (\d+)\.", body)]
    report("figure captions match images", caps == figs, True, caps == figs)
    for m in re.finditer(r"(?m)^!\[Figure \d+\]\((figures/[^)]+)\)", body):
        p = figdir / Path(m.group(1)).name
        report(f"image {p.name}", p.exists(), True, p.exists())

    # first citation of each table and figure in reading order (a caption counts as a citation)
    for kind, nums in (("Table", tabs), ("Figure", figs)):
        first = []
        for m in re.finditer(rf"{kind}s? (\d+)", body):
            pre = body[max(0, m.start() - 40):m.start()]
            if "framework_plan.md" in pre or "plan's" in pre:
                continue
            n = int(m.group(1))
            if n not in first:
                first.append(n)
        local = [n for n in first if n in nums]
        report(f"{kind.lower()}s first cited in reading order", local == sorted(local), "ascending", local == sorted(local))

    # references by number to the note's own items
    secs = set(re.findall(r"(?m)^#{2,3} (\d+(?:\.\d+)?)\.? ", body))
    eqs, tabset, figset = set(tags), set(tabs), set(figs)
    bad = []
    for m in re.finditer(r"(Sections?|Eqs?\.|Tables?|Figures?)\s*\(?(\d+(?:\.\d+)?)\)?((?:\s*(?:,|and|to)\s*\(?\d+(?:\.\d+)?\)?)*)", body):
        pre = body[max(0, m.start() - 70):m.start()]
        if re.search(r"(framework_plan\.md`?,?|plan's|plan|interfaces\.md`?,?|gain_stability\.md`?,?|"
                     r"impedance_plan\.md`?,?|calibration_file_format\.md`?,?|preset_file_format\.md`?,?)\s*$", pre):
            continue
        o, c = body.rfind("[", 0, m.start()), body.rfind("]", 0, m.start())
        if o > c and re.match(r"\[[A-Z]{1,3}\d", body[o:]):
            continue
        nums = [m.group(2)] + re.findall(r"\d+(?:\.\d+)?", m.group(3) or "")
        word = m.group(1)
        for n in nums:
            if word.startswith("Section"):
                ok = n in secs
            elif word.startswith("Eq"):
                ok = "." not in n and int(n) in eqs
            elif word.startswith("Table"):
                ok = "." not in n and int(n) in tabset
            else:
                ok = "." not in n and int(n) in figset
            if not ok:
                bad.append(f"{word} {n}: ...{body[max(0, m.start() - 50):m.end()]!r}")
    report("references by number that resolve in the note", f"{len(bad)} not found", 0, not bad)
    for b in bad[:40]:
        print("     ", b)

    cited = set()
    for m in re.finditer(r"\[([A-Z]{1,3}\d{1,3}[a-z]?(?:[^\]]*))\]", body):
        cited.update(re.findall(r"\b([A-Z]{1,3}\d{1,3}[a-z]?)\b", m.group(1)))
    entries = set(re.findall(r"(?m)^- \[([A-Z]{1,3}\d{1,3}[a-z]?)\]", refs))
    missing = sorted(cited - entries)
    unused = sorted(entries - cited)
    report("citation keys with an entry", f"{len(cited)} cited, missing {missing}", "none missing", not missing)
    report("reference entries cited", f"{len(entries)} entries, uncited {unused}", "none uncited", not unused)
    print(f"{problems} problems")


if __name__ == "__main__":
    main()
