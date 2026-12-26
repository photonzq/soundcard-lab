"""The plan's numbering at a commit of the repository: the headings from a given section on, each equation, table and
figure number defined once with none missing among the last fifteen and those fifteen in reading order, and every
image whose alt text names another figure than the caption below it. A table or figure is defined by its caption, an
italic line that starts with "*Table N." or "*Figure N."; a line of prose that wraps to start with "Table N." is a
citation, not a definition. An equation is defined by its LaTeX tag.

Reading order is checked among the last fifteen numbers of each kind, where a new mistake shows: a late subsection of
an earlier section that takes the next free number puts it before lower ones. Older parts of the plan break the order
in that way (Eq. 432 in Section 44.7, Table 111 and Figure 154 in Section 47, each before lower numbers), so a check of
the whole plan would list them at every run. Among the fifteen, the numbers out of order are those left out of the
longest run that rises in reading order, so that a misplaced number shows alone, with the two numbers around it.

Run:  python plan_numbers_check.py <repository root> <commit> <first section>
      e.g. python plan_numbers_check.py ../../../.. HEAD 125
"""
import collections
import re
import subprocess
import sys

HEADING = re.compile(r"^(##|###) +(\d+)(\.\d+)?[. ]")


def sections(lines):
    """The number of the section or subsection in force at each line ('156.13', '157'), for the reports."""
    out, current = [], ""
    for line in lines:
        m = HEADING.match(line)
        if m:
            current = m.group(2) + (m.group(3) or "")
        out.append(current)
    return out


def rising(items):
    """The longest run of (number, line) items, in reading order, whose numbers rise. Of several such runs, the one
    that ends on the lowest number, so that of two numbers in each other's place the higher is reported: the usual
    mistake is a late subsection that took the next free number."""
    best = [[item] for item in items]
    for i in range(len(items)):
        for j in range(i):
            if items[j][0] < items[i][0] and len(best[j]) + 1 > len(best[i]):
                best[i] = best[j] + [items[i]]
    if not best:
        return []
    longest = max(len(run) for run in best)
    return min((run for run in best if len(run) == longest), key=lambda run: run[-1][0])


def out_of_order(found, low, high):
    """The numbers from low to high that stand out of reading order, each with the kept numbers before and after it.
    found: (number, line) for every definition in reading order; a number defined twice counts at its first line."""
    first = {}
    for n, line_no in found:
        if low <= n <= high and n not in first:
            first[n] = line_no
    items = sorted(first.items(), key=lambda item: item[1])
    keep = rising(items)
    report = []
    for n, line_no in items:
        if (n, line_no) in keep:
            continue
        before = [k for k in keep if k[1] < line_no]
        after = [k for k in keep if k[1] > line_no]
        report.append(((n, line_no), before[-1] if before else None, after[0] if after else None))
    return report


def main():
    repo, commit, first = sys.argv[1], sys.argv[2], int(sys.argv[3])
    text = subprocess.run(["git", "-C", repo, "show", f"{commit}:notes/framework/framework_plan.md"],
                          capture_output=True, check=True).stdout.decode("utf-8")
    lines = text.splitlines()
    section = sections(lines)

    print(f"Headings from Section {first} on:")
    for i, line in enumerate(lines):
        m = HEADING.match(line)
        if m and int(m.group(2)) >= first:
            print(f"  line {i + 1}: {line[:100]}")

    found = {"Eq.": [], "Table": [], "Figure": []}
    caption = re.compile(r"^\s*[*_]{1,2}(Table|Figure) (\d+)\.")
    for i, line in enumerate(lines):
        for m in re.finditer(r"\\tag\{(\d+)\}", line):
            found["Eq."].append((int(m.group(1)), i + 1))
        m = caption.match(line)
        if m:
            found[m.group(1)].append((int(m.group(2)), i + 1))
    for kind, defs in found.items():
        c = collections.Counter(n for n, _ in defs)
        top = max(c)
        twice = [n for n in sorted(c) if c[n] > 1]
        missing = [n for n in range(top - 14, top + 1) if n not in c]
        disorder = out_of_order(defs, top - 14, top)
        print(f"{kind}: highest {top}; defined more than once {twice or 'none'}; "
              f"missing among {top - 14} to {top}: {missing or 'none'}; "
              f"out of reading order among them: {[item[0][0] for item in disorder] or 'none'}")
        for n in twice:
            print(f"  {kind} {n} at lines {[line_no for m, line_no in defs if m == n]}")
        for (n, line_no), before, after in disorder:
            around = [f"after {kind} {b[0]} (line {b[1]}, Section {section[b[1] - 1]})" for b in [before] if b]
            around += [f"before {kind} {a[0]} (line {a[1]}, Section {section[a[1] - 1]})" for a in [after] if a]
            print(f"  {kind} {n} at line {line_no} (Section {section[line_no - 1]}) stands {' and '.join(around)}")

    images = 0
    unlike = []
    for i, line in enumerate(lines):
        m = re.match(r"^!\[Figure (\d+)\]\(([^)]*)\)", line)
        if not m:
            continue
        images += 1
        for j in range(i + 1, min(i + 4, len(lines))):
            c = caption.match(lines[j])
            if c and c.group(1) == "Figure":
                if c.group(2) != m.group(1):
                    unlike.append((i + 1, m.group(1), c.group(2), m.group(2)))
                break
    print(f"Images with alt text 'Figure N': {images}; alt text unlike the caption below: {len(unlike) or 'none'}")
    for line_no, alt, cap, path in unlike:
        print(f"  line {line_no}: alt text Figure {alt}, caption Figure {cap} ({path})")


if __name__ == "__main__":
    main()
