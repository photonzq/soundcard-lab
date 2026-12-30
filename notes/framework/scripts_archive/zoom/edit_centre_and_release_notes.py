"""The notes of the zoom window's two fixes (plan Sections 99.19 and 99.20): interfaces.md (Section 8's `lockin` row
gains `by`; Section 40.3 the demodulators the zoom switched on, switched off when it leaves them; Section 40.5 the
Centre from the demodulator and Start's mark), the manual's Chapter 8 (the Zoom spectrum link's paragraph) and its
source map's row `sec:lockin-page-demod` (P99.20), and the plan's 99.20, the user's choice as built with its checks.

Each edit replaces a text found exactly once in HEAD's version of its file (git show HEAD:<path>), so that the result
is HEAD's text plus these hunks alone; written to the working file with the line endings it has there (the notes are
LF). It writes only over a working file that holds HEAD's text or this text already, never over another session's
uncommitted edits. Every new line outside a table is at most 120 characters.

Usage, from anywhere:
    python edit_centre_and_release_notes.py <repository root> [--check]
commit_centre_and_release.py imports expected() to rebuild the same texts.
"""
import subprocess
import sys
from pathlib import Path

INTERFACES = "notes/framework/interfaces.md"
CH8 = "notes/manual/ch08_lockin_page.md"
MAP = "notes/manual/source_map.md"
PLAN = "notes/framework/framework_plan.md"

SECTION = r"""### 99.20 The Centre and the zoom's demodulators as built

The user chose case F1 of 99.19 for the demodulators the zoom switches on, and asked that both fixes be built and
pushed before the builds were made again. As built:

- *The Centre* (`frontend/web/zoomspectrum.js`). `followDemod` runs when the Demodulator changes, by its list's
  change, by the address's demodulator through it, and by the state's `zoom.demod` while the zoom runs, and once at
  the window's first state. A demodulator that is on with an oscillator gives the box its `freq_hz` times its
  harmonic, to 12 significant digits. At every state `showCentreRef` empties and disables the box, with "Tone 3" or
  "PLL 2" as its placeholder, while the chosen demodulator is on with a tone or a PLL, and gives the box back its own
  value when that ends. Start with Typed and the box so disabled sends the demodulator's own reference, as the Tone or
  PLL centre would. The box is written without its change event, so that the window keeps in the browser the last
  value typed.
- *Case F1* (`gateway/src/lockin.cpp`, `lockin.h` and `zoom.cpp`). The window's `lockin` messages carry
  `by: "zoom"`. A `set` so marked that switches an off demodulator on marks it as the zoom's (`g_zoom_owned`); a
  message for that demodulator without the mark, from the Lock-in page, a preset's load or the Impedance page's spot
  mode, unmarks it. `lockin_zoom_release` switches the marked demodulators off with code 51, their settings kept and
  the Lock-in panel's line saying "off: the zoom that switched it on has left it": every one but the new demodulator
  after the zoom's `set` or `single`, and all of them at `off` and at a single acquisition's end. The marks are not
  kept across a restart of the gateway.

`frontend/checks/zoomspectrum_page_check.js` passes its 130 checks, 13 of them new: the first state takes demodulator
1's 1000 Hz over a kept 4321; demodulator 3, on an oscillator at 1250 Hz with harmonic 2, gives 2500; PLL 2 and tone 3
are named in the disabled box and Start keeps them, marked `by: "zoom"`; an off demodulator gives the box back its
value; the state's demodulator moves the box; and a later state leaves a typed centre alone.
`gateway/checks/zoom_check.cpp` passes its 128 checks, 10 of them new: the zoom's set switches demodulator 2 on;
moving the zoom to demodulator 1 switches 2 off with one code 51 and keeps its 1500 Hz, while 1, on before, stays on;
Off leaves 1 on; a demodulator set from elsewhere meanwhile stays on after Off; and one the zoom switched on goes off
at Off. The gateway's other lock-in checks pass, `lockin_check` 675, `impedance_check` 2204, `preset_check` 183,
`replies_check` 266 and `files_check` 528, all built without a warning. A single acquisition's end, which calls the
same release, was not checked. Nothing was tried with a sound card, and the packages were not built again, as the user
asked.

"""

EDITS = {
    INTERFACES: [
        (r"""(0 to 7; codes 50 to 53), `pll_set`""",
         r"""(0 to 7; codes 50 to 53), `by` (`zoom` from the zoom window, Section 40.5: a `set` so marked that switches a demodulator on makes it the zoom's, switched off again when the zoom leaves it, Section 40.3; any other message for it makes it the user's; framework_plan.md, Section 99.20), `pll_set`"""),
        (r"""| `off` | none | Code 86; the zoom is off in the state |
""",
         r"""| `off` | none | Code 86; the zoom is off in the state; then the demodulators the zoom switched on are switched off (below) |
"""),
        (r"""
**The state.** The field `zoom`: `on`, `demod`, `stages`, `points`, `window`, `count`, `rate`, `generation` (the
""",
         r"""
**The demodulators the zoom switched on** (framework_plan.md, Section 99.20, the user's case F1). A `lockin` `set`
marked `by: "zoom"` (Section 8) that switches an off demodulator on makes it the zoom's; any other `lockin` message for
that demodulator, from the Lock-in page, a preset's load or the Impedance page's spot mode, makes it the user's. The
gateway switches the zoom's demodulators off again with code 51, their settings kept as an Off keeps them and the
Lock-in panel's line saying "off: the zoom that switched it on has left it", when the zoom leaves them: after a `set`
or `single` for another demodulator, at `off`, and at a single acquisition's end. One that was on before the zoom's
`set` stays on. The marks are not kept across a restart of the gateway.

**The state.** The field `zoom`: `on`, `demod`, `stages`, `points`, `window`, `count`, `rate`, `generation` (the
"""),
        (r"""Start sends with the zoom's action `single` (Section 40.3), and is disabled while the state's `zoom.single` is true.
""",
         r"""Start sends with the zoom's action `single` (Section 40.3), and is disabled while the state's `zoom.single` is true.

**The Centre from the demodulator** (framework_plan.md, Sections 99.19 and 99.20, as the user chose). When the
Demodulator changes, by the list, the address or the state while the zoom runs, and once when the window's first state
arrives, a demodulator that is on (`lockin.demods[J].on`) gives Centre (Hz) its centre: for an oscillator `freq_hz`
times $h$, typed in the box. For a tone or a PLL, which has no fixed frequency, the box is emptied and disabled with
`Tone T` or `PLL P` as its placeholder while the demodulator is on with it, and Start with Typed sends that tone's or
PLL's `set` as the Tone or PLL centre would. A demodulator that is off leaves the box as it is, and nothing is changed
while the box has the focus. Start's `lockin` message carries `by: "zoom"`, so that a demodulator it switches on is
switched off again when the zoom leaves it (Section 40.3).
"""),
    ],
    CH8: [
        (r"""window of 1200 by 820 pixels; a middle click leaves it to the browser.
""",
         r"""window of 1200 by 820 pixels; a middle click leaves it to the browser. When the demodulator is on, the window's Centre
takes its frequency times its harmonic, or names its tone or PLL; a demodulator that the window switches on is switched
off again when the zoom ends or moves to another one, unless it was set on this page meanwhile.
"""),
    ],
    MAP: [
        (r"""| `sec:lockin-page-demod`, setting a demodulator | P22, P145.17 | I16.1, I16.4, I40.5 |""",
         r"""| `sec:lockin-page-demod`, setting a demodulator | P22, P145.17, P99.20 | I16.1, I16.4, I40.3, I40.5 |"""),
    ],
}


def head_bytes(root, path):
    return subprocess.run(["git", "--no-optional-locks", "-C", str(root), "show", "HEAD:" + path],
                          capture_output=True, check=True).stdout


def apply(text, path):
    head_lines = set(text.split("\n"))
    for old, new in EDITS.get(path, []):
        count = text.count(old)
        if count != 1:
            raise SystemExit(f"{path}: the text to replace occurs {count} times: {old[:70]!r}")
        text = text.replace(old, new)
    # the lines these edits made, outside the tables (a table's row is one line, however long)
    long = [line for line in text.split("\n") if line not in head_lines and not line.startswith("|") and len(line) > 120]
    if long:
        raise SystemExit(f"{path}: new lines over 120 characters: {long}")
    if path == PLAN:
        long = [line for line in SECTION.split("\n") if len(line) > 120]
        if long:
            raise SystemExit(f"99.20: lines over 120 characters: {long}")
        if "### 99.20 " in text or text.count("\n## 100. ") != 1:
            raise SystemExit("the plan holds a 99.20 already, or its '## 100.' is not found once")
        at = text.index("\n## 100. ") + 1
        text = text[:at] + SECTION + text[at:]
    return text


def expected(root):
    """HEAD's text of each changed file with these edits (LF), by path."""
    return {path: apply(head_bytes(root, path).decode("utf-8"), path) for path in (INTERFACES, CH8, MAP, PLAN)}


def main():
    root = Path(sys.argv[1])
    check = "--check" in sys.argv[2:]
    texts = expected(root)
    if not check:
        for path, text in texts.items():  # never over another session's uncommitted edits
            working = (root / path).read_bytes().replace(b"\r\n", b"\n")
            if working not in (head_bytes(root, path), text.encode("utf-8")):
                raise SystemExit(f"{path}: the working file holds changes that are not HEAD's; nothing written")
    for path, text in texts.items():
        target = root / path
        crlf = b"\r\n" in target.read_bytes()
        data = (text.replace("\n", "\r\n") if crlf else text).encode("utf-8")
        if check:
            same = target.read_bytes() == data
            print(f"{path}: {'holds the edits' if same else 'DIFFERS from HEAD with the edits'}")
        else:
            target.write_bytes(data)
            lines = data.count(b"\n")
            print(f"{path}: written, {lines} lines")


if __name__ == "__main__":
    main()
