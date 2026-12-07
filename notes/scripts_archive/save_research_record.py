"""Save a research report as a record file, with its temporary local paths rewritten to project paths.

The research for this survey produced its findings as text and kept its downloads in a temporary
folder. This script copies one report into research_records/ and rewrites every local path that starts with a
given prefix, so that the record points at the copies kept in sources/ and scripts_archive/.

Usage:
    python save_research_record.py <report.txt> <record.md> <old_prefix>=<new_prefix> [<old>=<new> ...]

Pairs are applied in the order given, so list the longer (more specific) prefixes first. Each old prefix is matched
in backslash and forward-slash spelling, and the rest of each matched path is rewritten with forward slashes.
"""

import re
import sys
from pathlib import Path

PATH_TAIL = r"([^\s`'\"<>|,;)\]]*)"


def rewrite(text, old, new):
    count = 0
    for variant in {old, old.replace("\\", "/"), old.replace("/", "\\")}:
        pattern = re.compile(re.escape(variant) + PATH_TAIL)
        text, n = pattern.subn(lambda m: new + m.group(1).replace("\\", "/"), text)
        count += n
    return text, count


def main(argv):
    if len(argv) < 4:
        raise SystemExit(__doc__)
    src, dst = Path(argv[1]), Path(argv[2])
    text = src.read_text(encoding="utf-8")
    for pair in argv[3:]:
        old, new = pair.split("=", 1)
        text, n = rewrite(text, old, new)
        print(f"{n:4d} paths: {old} -> {new}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(text, encoding="utf-8")
    print(f"wrote {dst} ({len(text)} characters)")


if __name__ == "__main__":
    main(sys.argv)
