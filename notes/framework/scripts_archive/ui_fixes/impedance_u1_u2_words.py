"""The Impedance page's definitions name the roles U1 and U2, not "input 1" and "input 2" (ui_audit.md, IMP-25, the
user's choice): the same exact replacements in the generator frontend/tools/make_impedance_equations.js and in its
output frontend/web/impedance_equations.js, so that the two stay in step without KaTeX (the definitions are plain text
in both). Prints each replacement's count per file and stops, writing nothing, if a count differs between the files or
is zero. Argument: the repository root.
"""
import sys
from pathlib import Path

PAIRS = [
    ("the measured ratio of input 2 to input 1 at this frequency", "the measured ratio of U2 to U1 at this frequency"),
    ("input 2's probe on input 1's node", "U2's probe on U1's node"),
    ("beside the device: input 2 with its ", "beside the device: U2's input with its "),  # split in the generator
    ("the stated resistance of input 2's type", "the stated resistance of U2's input type"),
    ("in parallel with input 2 and its cable", "in parallel with U2's input and its cable"),
    ("the low clip and input 2's sense point", "the low clip and U2's sense point"),
    ("Input 2's cable capacitance", "The cable capacitance of U2's input"),
]


def main():
    root = Path(sys.argv[1])
    files = [root / "frontend/tools/make_impedance_equations.js", root / "frontend/web/impedance_equations.js"]
    texts = [f.read_text(encoding="utf-8") for f in files]
    for old, new in PAIRS:
        counts = [t.count(old) for t in texts]
        print(f"{counts[0]:2d} {counts[1]:2d}  {old}")
        if counts[0] == 0 or counts[0] != counts[1]:
            sys.exit("a count is zero or differs between the files; nothing written")
        texts = [t.replace(old, new) for t in texts]
    for f, t in zip(files, texts):
        with open(f, "w", encoding="utf-8", newline="") as h:
            h.write(t)
    print("written")


if __name__ == "__main__":
    main()
