"""Report the line numbers at which anchor phrases occur in the converted
text files, so that claims can be cited by file and line.

Usage: python -I locate_anchors.py <text_dir> <anchors_file>
The anchors file has one entry per line: <id>|<file.txt>|<phrase>
Matching is case-sensitive on whitespace-normalised lines; a phrase may
span two consecutive lines. Standard library only.
"""
import os
import sys


def norm(s):
    return " ".join(s.split())


def find(path, phrase):
    with open(path, encoding="utf-8", errors="replace") as f:
        lines = [norm(l) for l in f]
    p = norm(phrase)
    for i, line in enumerate(lines):
        if p in line:
            return f"{i + 1}"
    for i, line in enumerate(lines[:-1]):
        if p in (line + " " + lines[i + 1]):
            return f"{i + 1}-{i + 2}"
    return "NOT FOUND"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    text_dir, anchors = sys.argv[1], sys.argv[2]
    with open(anchors, encoding="utf-8") as f:
        for raw in f:
            raw = raw.rstrip("\n")
            if not raw.strip() or raw.startswith("#"):
                continue
            aid, fname, phrase = raw.split("|", 2)
            print(f"{aid}\t{fname}\t{find(os.path.join(text_dir, fname), phrase)}")
