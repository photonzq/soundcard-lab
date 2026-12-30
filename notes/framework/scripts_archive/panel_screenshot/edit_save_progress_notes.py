"""The notes of the picture menu's indicator (plan Section 170.11, case B, the bar after about 300 ms, as the user
chose): the manual's Chapter 5 (a paragraph after the right-click's), the source map's row sec:main-page-plots
(P170.12), interfaces.md Section 9.15 (the menu while an item works) and the plan (170.11's status, and 170.12, the
choice as built with its checks).

Each edit replaces a text found exactly once in HEAD's version of its file (git show HEAD:<path>), so that the result
is HEAD's text plus these hunks alone; written to the working file with the line endings it has there (the notes are
LF). Every new line outside a table is at most 120 characters.

Usage, from anywhere:
    python edit_save_progress_notes.py <repository root> [--check]
--check writes nothing and says, for each file, whether the working file already holds HEAD's text with the edits.
commit_save_progress.py imports expected() to rebuild the same texts.
"""
import subprocess
import sys
from pathlib import Path

CH5 = "notes/manual/ch05_main_page.md"
MAP = "notes/manual/source_map.md"
INTERFACES = "notes/framework/interfaces.md"
PLAN = "notes/framework/framework_plan.md"

SECTION = r"""### 170.12 The user's choice, the bar after about 300 ms, as built

The user chose case B of 170.11, the menu's line with the browser's progress bar under it, and the bar's delay of
about 300 ms, so that a fast save shows the text alone. As built in `frontend/web/capture.js` and `style.css`:

- A click on an item calls `working`, which disables every item, writes "Saving the picture…", "Copying the
  picture…" or "Saving to the data folder…" on the line, sets `aria-busy="true"` on the menu, to which `style.css`
  gives the waiting cursor, and starts a timer of `PROGRESS_DELAY_MS`, 300 ms, that shows the bar. `working` changes
  the page and waits for nothing, so that the copy's write still starts in the click (171.3).
- The bar is a `progress` element without a value, the browser's own, in a row under the line that the menu always
  keeps: hidden with `visibility` while nothing works and never removed, so that the menu's height stays the same,
  142 pixels in the check.
- The outcome goes through `done`, which writes it, stops the timer, hides the bar and enables the items, but only
  while the menu's counter (`ticket`) is the one the click read. A right-click meanwhile moves the counter on and
  clears the bar (`open` calls `idle`), so that the earlier work ends unseen, as it does when the menu is closed. A
  click on an item while a save works is refused, the items being disabled and `busy` set.

`frontend/checks/capture_check.py` slows the browser's PNG encoder in the page by 1.2 s, wrapping `toBlob` for this
check alone, and checks five things, all passing: at rest the bar is hidden and its row kept; at the click the line
reads "Saving the picture…" with every item disabled, the menu busy and no bar yet; the bar shows 0.31 s after the
click's answer, the menu's height unchanged; the outcome then replaces the text, with the bar hidden and the items
enabled; and a right-click during a slow save keeps the new picture's name on the line. Served from a copy of the
frontend on the local disk, the whole check passes, 50 checks for this change and 45 for HEAD's code. Run in the
Drive checkout itself, two earlier checks fail for this change: the header's input after the socket's close, and
through it the PNG's text keys, which then hold a Source. HEAD's code was not run there, so whether the Drive alone
causes this is not settled. `capture_png_text_check.js` passes its 27 checks. The manual's Chapter 5 and
interfaces.md Section 9.15 describe the indicator. Nothing was tried on a weak computer.

"""

EDITS = {
    CH5: [
        (r"""way from the page of [@fig:main-page].
""",
         r"""way from the page of [@fig:main-page].

While one of the menu's items works, which on a slow computer can take seconds, its line says so ("Saving the
picture…", "Copying the picture…" or "Saving to the data folder…") and the items wait; once the work has taken 300 ms,
a moving bar under the line shows that it goes on. The line then says what was done, as "Sent to the browser's
downloads as" and the file's name. Closing the menu or a right-click on a plot meanwhile does not stop the work, which
then ends unseen.
"""),
    ],
    MAP: [
        (r"""| `sec:main-page-plots`, the plots and what they share | P170.6, P170.7 | I9.8, I9.15 |""",
         r"""| `sec:main-page-plots`, the plots and what they share | P170.6, P170.7, P170.12 | I9.8, I9.15 |"""),
    ],
    INTERFACES: [
        (r"""Escape, a click elsewhere or leaving the window closes it. On a touch screen a long press gives the same event.
""",
         r"""While an item works (framework_plan.md, Section 170.12), its line says so, "Saving the picture…", "Copying the
picture…" or "Saving to the data folder…", every item is disabled and the menu carries `aria-busy="true"`, which gives
the waiting cursor. Once the work has taken `PROGRESS_DELAY_MS`, 300 ms, the browser's progress bar without a value
(`.capture-progress`) shows in a row under the line that the menu keeps while idle, so that its height never changes.
The outcome is written only while the menu shows the same picture: a right-click meanwhile starts a new one, and the
earlier work ends unseen, as it does when the menu is closed.

Escape, a click elsewhere or leaving the window closes it. On a touch screen a long press gives the same event.
"""),
    ],
    PLAN: [
        (r"""Status: for the user to choose a case, and with B or C the bar's delay; nothing is built yet.
""",
         r"""Status: the user chose B with the bar after about 300 ms, built as 170.12 records.
"""),
    ],
}


def head_text(root, path):
    out = subprocess.run(["git", "--no-optional-locks", "-C", str(root), "show", "HEAD:" + path],
                         capture_output=True, check=True).stdout
    return out.decode("utf-8")


def apply(text, path):
    for old, new in EDITS[path]:
        count = text.count(old)
        if count != 1:
            raise SystemExit(f"{path}: the text to replace occurs {count} times: {old[:70]!r}")
        long = [line for line in new.split("\n") if not line.startswith("|") and len(line) > 120]
        if long:
            raise SystemExit(f"{path}: new lines over 120 characters: {long}")
        text = text.replace(old, new)
    if path == PLAN:
        long = [line for line in SECTION.split("\n") if len(line) > 120]
        if long:
            raise SystemExit(f"170.12: lines over 120 characters: {long}")
        if "### 170.12 " in text or text.count("\n## 171. ") != 1:
            raise SystemExit("the plan holds a 170.12 already, or its '## 171.' is not found once")
        at = text.index("\n## 171. ") + 1
        text = text[:at] + SECTION + text[at:]
    return text


def expected(root):
    """HEAD's text of each changed file with these edits (LF), by path."""
    return {path: apply(head_text(root, path), path) for path in EDITS}


def on_disk(text, target):
    """The text with the line endings the working file has (CRLF where it holds any)."""
    crlf = target.exists() and b"\r\n" in target.read_bytes()
    return (text.replace("\n", "\r\n") if crlf else text).encode("utf-8")


def main():
    root = Path(sys.argv[1])
    check = "--check" in sys.argv[2:]
    for path, text in expected(root).items():
        target = root / path
        data = on_disk(text, target)
        if check:
            same = target.read_bytes() == data
            print(f"{path}: {'holds the edits' if same else 'DIFFERS from HEAD with the edits'}")
        else:
            target.write_bytes(data)
            lines = data.count(b"\n")
            print(f"{path}: written, {lines} lines")


if __name__ == "__main__":
    main()
