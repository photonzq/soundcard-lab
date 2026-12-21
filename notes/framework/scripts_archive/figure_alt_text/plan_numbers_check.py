"""The plan's numbering at a commit of the repository: the headings from a given section on, each equation, table and
figure number defined once with none missing among the last fifteen, and every image whose alt text names another
figure than the caption below it. A table or figure is defined by its caption, an italic line that starts with
"*Table N." or "*Figure N."; a line of prose that wraps to start with "Table N." is a citation, not a definition.

Run:  python plan_numbers_check.py <repository root> <commit> <first section>
      e.g. python plan_numbers_check.py ../../../.. HEAD 125
"""
import collections
import re
import subprocess
import sys


def main():
    repo, commit, first = sys.argv[1], sys.argv[2], int(sys.argv[3])
    text = subprocess.run(["git", "-C", repo, "show", f"{commit}:notes/framework/framework_plan.md"],
                          capture_output=True, check=True).stdout.decode("utf-8")
    lines = text.splitlines()

    print(f"Headings from Section {first} on:")
    for i, line in enumerate(lines):
        m = re.match(r"^(##|###) +(\d+)(\.\d+)?[. ]", line)
        if m and int(m.group(2)) >= first:
            print(f"  line {i + 1}: {line[:100]}")

    counts = {"Eq.": collections.Counter(int(n) for n in re.findall(r"\\tag\{(\d+)\}", text)),
              "Table": collections.Counter(), "Figure": collections.Counter()}
    where = collections.defaultdict(list)
    caption = re.compile(r"^\s*[*_]{1,2}(Table|Figure) (\d+)\.")
    for i, line in enumerate(lines):
        m = caption.match(line)
        if m:
            counts[m.group(1)][int(m.group(2))] += 1
            where[(m.group(1), int(m.group(2)))].append(i + 1)
    for kind, c in counts.items():
        top = max(c)
        twice = [n for n in sorted(c) if c[n] > 1]
        missing = [n for n in range(top - 14, top + 1) if n not in c]
        print(f"{kind}: highest {top}; defined more than once {twice or 'none'}; "
              f"missing among {top - 14} to {top}: {missing or 'none'}")
        for n in twice:
            print(f"  {kind} {n} at lines {where.get((kind, n)) or 'of its tags'}")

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
