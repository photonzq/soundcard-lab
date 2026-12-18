"""The Note panel's three side lines in two columns (frontend/web/meters.js, NOTE_VALUE; frontend/web/meters.html): the
numbers right-aligned in one, the units left-aligned in the other, so that the numbers' last digits and the units line
up although the three boxes differ in width (8, 5 and 7 characters); the first render showed them staggered
(render_meters_note.py). Each edit replaces text that must occur exactly once. Run from the repository's root.
"""
from pathlib import Path

EDITS = {
"frontend/web/meters.js": [
("""// A Note panel's value (renderNote): the note and its octave, then its three lines, each number in a box.
const NOTE_VALUE = '<div class="meter-value meter-note"><span class="num"><span class="note-name">-</span>' +
    '<sub class="note-oct"></sub></span><span class="note-side"><span><span class="fw">-</span> Hz</span>' +
    '<span><span class="fw">-</span> ¢</span><span class="note-hz"><span class="fw">-</span> Hz</span></span></div>';
""",
"""// A Note panel's value (renderNote): the note and its octave, then its three lines, each a number in a box and its
// unit, in the two columns of a grid (meters.html), so that the numbers end and the units start at one place.
const NOTE_VALUE = '<div class="meter-value meter-note"><span class="num"><span class="note-name">-</span>' +
    '<sub class="note-oct"></sub></span><span class="note-side"><span class="fw">-</span><span>Hz</span>' +
    '<span class="fw">-</span><span>¢</span><span class="fw note-hz">-</span><span class="note-hz">Hz</span></span></div>';
"""),
],
"frontend/web/meters.html": [
(""".meter-note .note-side { display: flex; flex-direction: column; line-height: 13px; }
""",
""".meter-note .note-side { display: grid; grid-template-columns: auto auto; column-gap: 0.4em; align-items: baseline;
    line-height: 13px; }
.meter-note .note-side .fw { justify-self: end; }  /* the numbers right-aligned in their column, the units after */
"""),
],
}


def main():
    out = {}
    for name, edits in EDITS.items():
        raw = Path(name).read_bytes().decode("utf-8")
        text = raw.replace("\r\n", "\n")
        for old, new in edits:
            n = text.count(old)
            if n != 1:
                raise SystemExit(f"{name}: an anchor occurs {n} times, nothing written: {old[:70]!r}")
            text = text.replace(old, new)
        out[name] = text.replace("\n", "\r\n") if "\r\n" in raw else text
    for name, text in out.items():
        Path(name).write_bytes(text.encode("utf-8"))
        print("edited", name)


if __name__ == "__main__":
    main()
