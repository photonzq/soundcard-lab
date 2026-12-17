"""Search a text dump of a PDF, split into pages by lines "=== PAGE n ===", for keywords with all white space
removed, since the dump of Thesycon's TUSBAudio user manual (v5.0.0, a third party's public copy) spaces its letters
unevenly. Prints the page and some context of each hit. Used to check the sources of the frame-drops note's
Section 10 (e2x2_frame_drops.md); the dump itself is not kept in the repository.

    python search_text_pages.py DUMP.txt KEYWORD [KEYWORD ...]"""
import re
import sys


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    text = open(sys.argv[1], encoding="utf-8", errors="replace").read()
    parts = re.split(r"=== PAGE (\d+) ===", text)
    for i in range(1, len(parts), 2):
        page, flat = parts[i], re.sub(r"\s+", "", parts[i + 1]).lower()
        for kw in sys.argv[2:]:
            for m in re.finditer(re.escape(kw.lower().replace(" ", "")), flat):
                print(f"page {page}, {kw}: ...{flat[max(0, m.start() - 300):m.start() + 300]}...\n")


if __name__ == "__main__":
    main()
