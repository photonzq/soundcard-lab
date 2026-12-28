"""Corrections to section171.md found when its claims were checked against the code and the sources (plan Section 171):
the count of the scripts that make bubbles, the calls of at() and hasOwn(), the Safari kept by macOS 11 Big Sur, what
capture_check.py tests of the copy, where MDN's data and WebKit's post give the promise form, the line heights, the
number of features newer than Safari 17 and a shorter heading. Each replacement must match once.

usage: python -I fix_section171.py, then --reflow, then --late
"""
from pathlib import Path

P = Path(__file__).resolve().parent / "section171.md"

EDITS = [
    ("the picture's menu), `fra.js`, and the bubbles that eight scripts make",
     "the picture's menu), `fra.js`, and the bubbles that six scripts make"),
    ("`calibration.js`, `fra.js`, `impedance.js`, `units.js`, `meters.js` (12 calls)",
     "`calibration.js`, `fra.js`, `impedance.js`, `units.js`, `meters.js` (about a dozen calls)"),
    ("Safari 27 for macOS 27, 26 and Sequoia; Safari 16.6, the last for macOS 11 Big Sur, for Big Sur, Monterey and Ventura\n",
     "Safari 27 for macOS 27, 26 and Sequoia; and Safari 16.6 for macOS 11 Big Sur, Monterey and Ventura\n"),
    ("In Safari 16.4 to 16.6, the last Safari of macOS 11 Big Sur, the pages run",
     "In Safari 16.4 to 16.6, the Safari that macOS 11 Big Sur keeps, the pages run"),
    ("`NotAllowedError`, and Save picture and Save to the data folder still work. Chrome and Firefox accept the write shortly\n"
     "after the click, which is why the checks in headless Edge pass. The W3C",
     "`NotAllowedError`, and Save picture and Save to the data folder still work. Whether Chrome and Firefox accept the write\n"
     "after the wait was not checked either: `capture_check.py` tests only that Copy picture is offered. The W3C"),
    ("`navigator.clipboard.write([new ClipboardItem({\"image/png\": toPng(pic.canvas)})])`, while the PNG is made. MDN's data\n"
     "gives that form from Safari 13.1, Chrome 98 and Firefox 127.",
     "`navigator.clipboard.write([new ClipboardItem({\"image/png\": toPng(pic.canvas)})])`, while the PNG is made. Chrome\n"
     "takes a promise of a `Blob` there from version 98 and Firefox from 127 (MDN's data), Safari from 13.1 (WebKit's post)."),
    ("$0.34$ px higher in its line. The pages set the line's height wherever there is text, and the controls inherit the\n"
     "body's (`font: inherit`), so nothing moves or is cut.",
     "$0.34$ px higher in its line. The body sets the line's height and the controls inherit it (`font: inherit`), so the\n"
     "lines keep their height and only the glyphs move."),
    ("From Safari 17 every function works; the four features newer than Safari 17 change only",
     "From Safari 17 every function works; the five features newer than Safari 17 change only"),
    ("### 171.3 In Safari 17 and later, a picture's copy may be refused, the stored history may be deleted, and the text sits a little higher",
     "### 171.3 In Safari 17 and later, the picture's copy may be refused and the stored history deleted"),
    ("| `scrollbar-gutter` | `style.css` (a scrolling panel) |",
     "| `scrollbar-gutter` | `style.css` (a side panel of 320 px that scrolls) |"),
]

# Applied after the reflow, with --late.
LATE = [
    ("clipboard must be triggered during a user gesture\", and that a call outside one, such as a click handler, is rejected at\nonce",
     "clipboard must be triggered during a user gesture\", which a click or a touch handler gives, and that a call outside\none is rejected at once"),
    ("Safari from 13.1 (WebKit's post). Copy picture is offered only in a secure context, as before. `http://localhost` and",
     "Safari from 13.1 (WebKit's post). Copy picture is offered only in a secure context: `http://localhost` and"),
]


def main(edits=None):
    s = P.read_text(encoding="utf-8")
    for old, new in (EDITS if edits is None else edits):
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{n} matches for: {old[:70]!r}")
        s = s.replace(old, new)
    P.write_text(s, encoding="utf-8", newline="\n")
    print("applied", len(EDITS if edits is None else edits), "edits")


def reflow(start):
    """Wrap the paragraph that starts with `start` at 120 characters again (after the edits lengthened two lines)."""
    import textwrap
    s = P.read_text(encoding="utf-8")
    i = s.index(start)
    j = s.index("\n\n", i)
    words = " ".join(s[i:j].split())
    s = s[:i] + textwrap.fill(words, 120, break_long_words=False, break_on_hyphens=False) + s[j:]
    P.write_text(s, encoding="utf-8", newline="\n")


if __import__("sys").argv[1:] == ["--late"]:  # after the reflow: two sentences corrected
    main(LATE)
    reflow("*The copy of a plot's picture.*")
elif __import__("sys").argv[1:] == ["--reflow"]:  # after main(): the clipboard paragraph wrapped again
    reflow("*The copy of a plot's picture.*")
else:
    main()
