"""The script archive: the scripts of the zoom on the plots that stream in the copier's list
(frontend_edits/copy_scratch_scripts.py) and a row each in the archive's README, after edit_archive_zoom_rows.py.
Usage: python edit_archive_zoom_streams_rows.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "scripts_archive"
NEW = [
    ("edit_plot_zoom_y2.py", "`frontend/web/plot.js`: a Zoom with a second y axis (`home.y2`, `yView2`), taken from the "
     "same rows of pixels, in Undo and Home. Argument: the path of plot.js."),
    ("edit_main_zoom.py", "`frontend/web/index.html`, `style.css`, `plot.js` (`zoomFrequencyGrid`) and `app.js`: zoom on "
     "the cross box's correlation and the spectrogram's two slices, each under a heading of its own; the bin slice's time "
     "in absolute time (`sg.total`). Argument: the frontend/web folder."),
    ("edit_meters_strip_zoom.py", "`frontend/web/meters.html`, `meters.js` (the trend: its time in absolute time, "
     "`traceStrokes` with an end time, the second axis), `histogram.js` and `impedance.js` (the strip chart). Argument: "
     "the frontend/web folder."),
    ("edit_plot_zoom_section.py", "`frontend/web/plot.js`: the zoom section's end marker, the frequency grids after it, "
     "and the buttons before a heading's first `.scale`. Argument: the path of plot.js."),
    ("edit_lockin_zoom.py", "`frontend/web/lockin.js`: the zoom section of plot.js copied in verbatim, `zoomedMark` on its "
     "own Plot, zoom on the strip chart (its time frozen while zoomed), the X-Y plot and the phasor diagram (equal "
     "scales in their squares). Argument: the frontend/web folder."),
    ("edit_zoom_check_copies.py", "`frontend/checks/zoom_logic_check.js`: the checks on both copies of the zoom code, the "
     "copies compared, and the parts for a second y axis and an x axis that streams. Argument: the path of the check."),
    ("render_streams_sections.py", "`frontend/checks/zoom_render_check.py`: the sections for the main page, the Meters "
     "page, the Impedance strip chart and the lock-in page, and `--pages`. Argument: the path of the check."),
    ("edit_docs_zoom_streams.py", "`../interfaces.md` Section 9.8: the plots that stream as built, time in absolute time, "
     "the second y axis, the lock-in's copy, what drops a view, and the scope and spectrum next; `BUILDING.md` and "
     "`frontend/README.md`. Argument: the repository root."),
    ("edit_archive_zoom_streams_rows.py", "This archive: these scripts in the copier's list and their rows here. "
     "Argument: the repository root."),
]


def edit(p, old, new):
    raw = p.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    s = raw.decode("utf-8").replace("\r\n", "\n")
    assert s.count(old) == 1, f"{p.name}: {s.count(old)} matches"
    s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{p.name} edited")


edit(root / "frontend_edits" / "copy_scratch_scripts.py",
     '''         "edit_docs_zoom_built.py", "edit_archive_zoom_rows.py"]''',
     '''         "edit_docs_zoom_built.py", "edit_archive_zoom_rows.py",
         "edit_plot_zoom_y2.py", "edit_main_zoom.py", "edit_meters_strip_zoom.py", "edit_plot_zoom_section.py",
         "edit_lockin_zoom.py", "edit_zoom_check_copies.py", "render_streams_sections.py", "edit_docs_zoom_streams.py",
         "edit_archive_zoom_streams_rows.py"]''')
anchor = ("| `edit_archive_zoom_rows.py` | This archive: the zoom's scripts in the copier's list and their rows here. "
          "Argument: the repository root. | Historical |\n")
edit(root / "README.md", anchor, anchor + "".join(f"| `{n}` | {d} | Historical |\n" for n, d in NEW))
