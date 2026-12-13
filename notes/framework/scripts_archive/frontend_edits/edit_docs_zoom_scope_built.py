"""interfaces.md Section 9.8, frontend/README.md and the script archive: the scope and the spectrum as built.
Usage: python edit_docs_zoom_scope_built.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        assert n == 1, f"{rel}: {n} matches for: {old[:80]!r}"
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{rel} edited;", "CRLF" if crlf else "LF")


edit("notes/framework/interfaces.md", [
    ("""strip chart, and the lock-in's strip chart, X-Y plot and phasor diagram. Next, at the user's request: the scope and the
spectrum.""",
     """strip chart, and the lock-in's strip chart, X-Y plot and phasor diagram; then, at the user's request, the scope and the
spectrum as "The scope and the spectrum" above describes. A zoomed scope's grid has a 1-2-5 step over the view on both
axes (time labelled on every other line, as at home); its points asked for are `scopePixels()`."""),
    ("""main, Meters, Impedance (strip chart) and lock-in pages made-up data, drags rectangles over their canvases with the
mouse, checks each view against its rectangle within 1 px, the shared x, the equal scales, the second axis, time that
holds still while zoomed and follows at Home, the views dropped and the page gestures kept out, and saves a screenshot
of each stage (`--pages` runs some of them).""",
     """main (the scope, the spectrum, the correlation and the slices), Meters, Impedance (strip chart) and lock-in pages
made-up data, drags rectangles over their canvases with the mouse, checks each view against its rectangle within 1 px,
the shared x, the equal scales, the second axis, time that holds still while zoomed and follows at Home, the scope's
points asked for, the axes its cursor, trigger and persistence picture read, the views dropped and the page gestures
kept out, and saves a screenshot of each stage (`--pages` runs some of them)."""),
])

edit("frontend/README.md", [
    ("""gives the FRA, Filters, Impedance, Calibration and Sweeps pages, the generator's filter editor, and the main page's
correlation and slices,""",
     """gives the FRA, Filters, Impedance, Calibration and Sweeps pages, the generator's filter editor, and the main page's
scope, spectrum, correlation and slices,"""),
])

arch = root / "notes" / "framework" / "scripts_archive"
NEW = [
    ("edit_docs_zoom_scope_design.py", "`../interfaces.md` Section 9.8: the design of the zoom on the scope and the "
     "spectrum, with the user's two choices (more points while the scope's time is zoomed; persistence sharp in level, "
     "cropped in time). Argument: the repository root."),
    ("edit_scope_spectrum_zoom.py", "`frontend/web/plot.js` (the mark right of a mini legend) and `app.js`: zoom on the "
     "scope and the spectrum, `scopePixels` while zoomed, the cursor, trigger and persistence on the axes as drawn, the "
     "scale controls dropping their axis's view. Argument: the frontend/web folder."),
    ("render_scope_section.py", "`frontend/checks/zoom_render_check.py`: the scope and spectrum section. Argument: the "
     "path of the check."),
    ("edit_docs_zoom_scope_built.py", "`../interfaces.md` Section 9.8 and `frontend/README.md`: the scope and the spectrum "
     "as built; these scripts in the copier's list and their rows here. Argument: the repository root."),
]
edit("notes/framework/scripts_archive/frontend_edits/copy_scratch_scripts.py", [
    ('''         "edit_archive_zoom_streams_rows.py"]''',
     '''         "edit_archive_zoom_streams_rows.py", "edit_docs_zoom_scope_design.py", "edit_scope_spectrum_zoom.py",
         "render_scope_section.py", "edit_docs_zoom_scope_built.py"]'''),
])
anchor = ("| `edit_archive_zoom_streams_rows.py` | This archive: these scripts in the copier's list and their rows here. "
          "Argument: the repository root. | Historical |\n")
edit("notes/framework/scripts_archive/README.md",
     [(anchor, anchor + "".join(f"| `{n}` | {d} | Historical |\n" for n, d in NEW))])
