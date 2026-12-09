"""interfaces.md (Section 9) and usability_review.md after the fixes of the review's Section 4. Argument: the
repository root."""
import sys

root = sys.argv[1]


def patch(rel, reps):
    path = f"{root}/{rel}"
    s = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in reps:
        old = old.replace("\n", nl)
        new = new.replace("\n", nl)
        if s.count(old) != 1:
            raise SystemExit(f"{rel}: anchor found {s.count(old)} times: {old[:70]!r}")
        s = s.replace(old, new)
    open(path, "w", encoding="utf-8", newline="").write(s)
    print("patched", rel)


patch("notes/framework/interfaces.md", [
    ('''comes with Windows 11, Consolas the older one). The list is the variable `--mono` of `style.css`; the class `value`
gives it to an element, and readout-table cells (`table.counters td`, `td.num`), cursor readouts and the meters'
values have it already. The canvases take the same list (`FONT` in `plot.js` and `lockin.js`). Controls, field labels,
headings and explanations keep the system font. A new page or readout follows the same rule: a value goes in an
element of class `value` (or a readout table), and canvas text uses `FONT`.''',
     '''comes with Windows 11, Consolas the older one). The list is the variable `--mono` of `style.css`; the fixed-width
boxes (`.fw`) and the table cells that hold numbers (`td.num`) take it, as do the cursor readouts and the meters'
values. The canvases take the same list (`FONT` in `plot.js` and `lockin.js`). Sentences, text columns, controls,
field labels, headings and explanations keep the system font, also where a sentence holds a boxed number (usability
review 4.5): the class `value` no longer sets the font. A new page or readout follows the same rule: a live number
goes in a box (`fnum`, `fsci`) or a `td.num` cell, and canvas text uses `FONT`.

The layout keeps its parts usable in a 1280 × 720 window (usability review, Section 4). A plot panel is at least about
200 px tall with its padding, and the column of plots scrolls when they do not fit, so that a plot never shrinks to a
sliver; three plots still fit a 720 px window. The plot helpers thin their grid labels: a y label is drawn only 16 px
or more from the last one, an x label only where it clears the last by 6 px; the grid lines stay. A plot's heading
stays on one line, a cursor readout that does not fit being cut with an ellipsis rather than pushing a second line, and
the main page sends the scope's settings on a resize only when the scope's width changes. The header wraps whole items.
The Files page never breaks a recording's or snapshot's name. The device lists and the Input and Output summaries carry
the endpoint's full name as a tooltip. A lock-in plot with nothing to show draws no scale, and the statistics table
appears only when a demodulator is on.'''),
])

patch("notes/framework/usability_review.md", [
    ('''## 4. Layout faults, mostly at 1280 × 720
''',
     '''## 4. Layout faults, mostly at 1280 × 720

All eight items are fixed and were looked at in renders at 1280 × 720 and 1600 × 1000; the rules are written in
`interfaces.md` Section 9. What was done for each item:

- **4.1:** a plot panel is at least about 200 px tall, and the column scrolls when the plots do not fit (the main
  page's three plots still fit 720 px). Grid labels are thinned (16 px for y, clear by 6 px for x); on the generator
  at 1280 × 720 the dBFS axis now reads 0, -40, -80, -120, -160.
- **4.2:** a plot heading stays on one line, with an ellipsis for a long cursor readout. A resize sends the scope's
  settings only when its width changes.
- **4.3:** the header wraps whole items.
- **4.4:** recording and snapshot names are not broken.
- **4.5:** sentences and text columns are in the system font, and numbers stay monospaced in their boxes and number
  cells.
- **4.6:** the Leq seconds use a narrower box.
- **4.7:** device lists and summaries carry the full endpoint name as a tooltip.
- **4.8:** an empty phasor diagram draws no scale, and the statistics table hides while no demodulator is on.

The main page's measurement tables also lost their en dashes for missing values (ASCII "-", from Section 9).
'''),
])
