"""Tones 2 to 4 are now played from the generator page (interfaces.md Section 8.5), so the texts written for usability
review 6.2 that left them to other programs are corrected: the scope's generator-trigger list (index.html), the
Lock-in page's tone tooltips (lockin.html) and the review's note on 6.2.

Every replacement must match exactly once. Run once: python tones_2_to_4_names.py <repository root>
"""
import sys
from pathlib import Path

OLD_TITLE = ("tones 2 to 4 are left for other programs that drive the engine")
NEW_TITLE = ("tones 2 to 4 are set on the generator page")

INDEX = [
    ("title=\"The engine's tones: tone 1 is the tone generator of these pages; " + OLD_TITLE + "\"",
     "title=\"Tone 1 is the tone generator of the main and generator pages; " + NEW_TITLE + "\""),
    ('<option value="1">Tone 2 (other programs)</option>', '<option value="1">Tone 2 (generator page)</option>'),
    ('<option value="2">Tone 3 (other programs)</option>', '<option value="2">Tone 3 (generator page)</option>'),
    ('<option value="3">Tone 4 (other programs)</option>', '<option value="3">Tone 4 (generator page)</option>'),
]

LOCKIN = [
    ("<label for=\"li-refn\" id=\"li-refn-label\" title=\"Tone 1 is the tone generator of the main and generator pages; "
     + OLD_TITLE + "\">",
     "<label for=\"li-refn\" id=\"li-refn-label\" title=\"Tone 1 is the tone generator of the main and generator pages; "
     + NEW_TITLE + "\">"),
    ("<label for=\"li-f-tone\" title=\"Tone 1 is the tone generator of the main and generator pages; " + OLD_TITLE
     + "\">",
     "<label for=\"li-f-tone\" title=\"Tone 1 is the tone generator of the main and generator pages; " + NEW_TITLE
     + "\">"),
]

REVIEW = [
    ("where a number is asked for (tones 2 to 4 are left for other programs).",
     "where a number is asked for; tones 2 to 4, played from the generator page since (`interfaces.md` 8.5), keep their "
     "numbers."),
]


def apply(path, pairs):
    raw = path.read_bytes().decode("utf-8")  # as stored: read_text would turn CRLF into LF unseen
    nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{path.name}: {n} matches for {old[:80]!r}")
        s = s.replace(old, new)
    path.write_bytes(s.replace("\n", nl).encode("utf-8"))
    print(f"{path.name}: {len(pairs)} replacements")


if __name__ == "__main__":
    root = Path(sys.argv[1])
    apply(root / "frontend" / "web" / "index.html", INDEX)
    apply(root / "frontend" / "web" / "lockin.html", LOCKIN)
    apply(root / "notes" / "framework" / "usability_review.md", REVIEW)
