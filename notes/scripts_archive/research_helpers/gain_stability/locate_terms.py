"""Locate pages in datasheet PDFs that mention gain-stability terms.

Usage: python -I locate_terms.py <pdf> [<pdf> ...]
Prints, per PDF, the 0-based page index and the matching lines (text
extraction is used only to locate pages; the pages are then rendered and read).
"""
import re
import site
import sys

sys.path.append(site.getusersitepackages())
import pymupdf  # noqa: E402

TERMS = re.compile(
    r"(gain drift|gain error|gain mismatch|gain temp|ppm|drift|"
    r"full[- ]scale|reference|bandgap|band-gap|VREF|VCOM|VQ|"
    r"power supply rejection|PSRR|interchannel|inter-channel|"
    r"temperature coefficient|tempco)",
    re.IGNORECASE,
)


def main(paths):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    for path in paths:
        doc = pymupdf.open(path)
        print(f"=== {path}  pages={doc.page_count}")
        for i, page in enumerate(doc):
            hits = []
            for line in page.get_text().splitlines():
                if TERMS.search(line):
                    hits.append(line.strip()[:110])
            if hits:
                print(f"  [idx {i}] " + " | ".join(hits[:12]))


if __name__ == "__main__":
    main(sys.argv[1:])
