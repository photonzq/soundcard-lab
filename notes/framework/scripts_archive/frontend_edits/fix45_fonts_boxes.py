"""Usability review 4.5 and 4.6: the monospaced font is kept for numbers (the fixed-width boxes, table number cells,
cursor readouts, meter values) and no longer given to whole sentences and text columns, which read in the system font;
missing values in the main page's measurement tables are the ASCII "-"; the Meters page's Leq seconds use a narrower
box. Argument: the frontend folder."""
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


patch("web/style.css", [
    ('''/* Every displayed value and all plot text in a fixed-width font (interfaces.md, Section 9), so that digits keep their
   places as values change; controls, field labels and headings keep the Windows font. The canvases take the same stack
   (FONT in plot.js and lockin.js). */''',
     '''/* Every displayed value and all plot text in a fixed-width font (interfaces.md, Section 9), so that digits keep their
   places as values change: the fixed-width boxes (.fw), table number cells (td.num), cursor readouts and meter values.
   Sentences, text columns, controls, field labels and headings keep the Windows font (usability review 4.5). The
   canvases take the same stack (FONT in plot.js and lockin.js). */'''),
    ('''.value, table.counters td, td.num, .cursor-readout, .meter-value {''',
     '''td.num, .cursor-readout, .meter-value {'''),
])

app = open(f"{root}/web/app.js", encoding="utf-8", newline="").read()
n = app.count("–")
app = app.replace(': "–"', ': "-"')
open(f"{root}/web/app.js", "w", encoding="utf-8", newline="").write(app)
print("app.js: en dashes replaced", n - app.count("–"), "of", n)

patch("web/meters.js", [
    ('''Leq over ${fnum(m.channels.length ? m.channels[0].leq_seconds : 0, 6, 1, false)} s''',
     '''Leq over ${fnum(m.channels.length ? m.channels[0].leq_seconds : 0, 5, 1, false)} s'''),
])
