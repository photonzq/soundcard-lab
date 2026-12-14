"""Corrects the description of the unidentified part on the E2x2's board in plan Section 72.5 and in the sources' record:
a small part in a QFN-like package, its marking read as 3710 or 371D, probably part of the analog front end. Each
anchor must occur exactly once.

    python notes_slip_fe_part.py <repository root>"""
import sys
from pathlib import Path

PLAN_OLD = "and a small 16-pin part marked 3710 that we did not identify."
PLAN_NEW = ("and a small part in a QFN-like package, marked 3710 or 371D, probably part of the analog front end, that we did\n"
            "not identify.")
REC_OLD = "- A small 16-pin part marked 3710: not identified; searches for that marking on 16-pin audio parts found nothing."
REC_NEW = ("- A small part in a QFN-like package with about 16 pins, its marking read as 3710 or 371D, probably part of the\n"
           "  analog front end: not identified; searches for either marking on small QFN parts found nothing.")


def edit(path, old, new):
    text = path.read_text(encoding="utf-8")
    n = text.count(old)
    if n != 1:
        sys.exit(f"{path.name}: anchor found {n} times")
    path.write_text(text.replace(old, new), encoding="utf-8", newline="\n")


def main():
    root = Path(sys.argv[1]) / "notes" / "framework"
    edit(root / "framework_plan.md", PLAN_OLD, PLAN_NEW)
    edit(root / "research_records" / "e2x2_link" / "slip_test" / "driver_research" / "README.md", REC_OLD, REC_NEW)
    print("the front-end part's description corrected")


if __name__ == "__main__":
    main()
