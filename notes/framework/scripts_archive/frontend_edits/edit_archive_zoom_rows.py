"""The script archive (notes/framework/scripts_archive): the zoom's edit scripts in the copier's list
(frontend_edits/copy_scratch_scripts.py) and a row each in the archive's README, after edit_docs_zoom_decisions.py.
Usage: python edit_archive_zoom_rows.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "scripts_archive"
NEW = [
    ("zoom_code.js", "The zoom section appended to `frontend/web/plot.js` at first (Zoom, ZoomGroup, zoomButtons, the grids "
     "of any range), as `../interfaces.md` Section 9.8 designs it; the file has since grown in place."),
    ("edit_icon_font_zoom.py", "`frontend/tools/make_icon_font.py` (Zoom U+E71E, Undo U+E7A7, Home U+E80F and their Segoe "
     "boxes), `frontend/web/style.css`'s `unicode-range`, `../interfaces.md` Section 9 and `frontend/README.md`: twelve "
     "code points in the fallback icon font. Argument: the repository root."),
    ("fix_style_join.py", "`frontend/web/style.css`: removed a stray line a mis-escaped append left before the zoom "
     "styles, and gave every line CRLF. Argument: the path of style.css."),
    ("edit_plot_zoom_pages.py", "`frontend/web/plot.js`: `view()` says which axes are zoomed, `zoomButtons()` finds the "
     "heading through the panel and goes before the window buttons, `zoomFrequencyTicks()`. Argument: the path of plot.js."),
    ("edit_fra_zoom.py", "`frontend/web/fra.js`: zoom on the six plots over frequency (one group), the impulse (the gate's "
     "drag kept out, Full record drops the view), the room decay and the loop plot. Argument: the path of fra.js."),
    ("edit_style_zoom_caption.py", "`frontend/web/style.css`: the zoom buttons keep 8 px from scale controls or window "
     "buttons after them. Argument: the path of style.css."),
    ("edit_fra_impulse_columns.py", "`frontend/web/fra.js`: the impulse trace's pixel columns joined, each drawn from one "
     "extreme to the other in the order they come. Argument: the path of fra.js."),
    ("edit_filters_zoom.py", "`frontend/web/filters.js`: zoom on magnitude, phase and group delay (one group; the delay's "
     "log grid), the impulse and the step apart (the samples axis follows), the cursor and the corner drag on the range "
     "drawn. Argument: the path of filters.js."),
    ("edit_genfilter_zoom.py", "`frontend/web/plot.js` (the heading beside the canvas first), `genfilter.js` (zoom on the "
     "editor's plots, the map's plane drops its view) and `polezero.js` (the map drawn over the view, clipped). "
     "Argument: the frontend/web folder."),
    ("edit_plot_zoom_peers.py", "`frontend/web/plot.js`: the click after a rectangle kept from the page; `zoomButtons()` "
     "with a list of Zooms under one heading. Argument: the path of plot.js."),
    ("edit_impedance_zoom.py", "`frontend/web/impedance.js`: zoom on |Z|, phase, primary and secondary (one group) and the "
     "complex plane; the axis functions split into home ranges and grids; the cursor on the range drawn; the "
     "representation drops the primary's and secondary's y views. Argument: the path of impedance.js."),
    ("edit_calibration_zoom.py", "`frontend/web/calibration.js`: zoom on the gain and the phase, one group and one set of "
     "buttons in their one heading. Argument: the path of calibration.js."),
    ("edit_sweeps_zoom.py", "`frontend/web/sweeps.js`: its `logTicks` renamed `decadeTicks`; zoom on every plot (one "
     "group) with the view taken in `plotGeometry` and part of its cache key; the axis and units drop views; the cursor "
     "searches the plot area only. Argument: the path of sweeps.js."),
    ("edit_docs_zoom_built.py", "`../interfaces.md` Section 9.8 as built for the plots of results (the table corrected, "
     "ids, shared buttons, Escape, the click, the mark at the top left, the resets, the grid under a zoom, gestures, "
     "code, checks), `BUILDING.md` and `frontend/README.md`. Argument: the repository root."),
    ("edit_archive_zoom_rows.py", "This archive: the zoom's scripts in the copier's list and their rows here. Argument: "
     "the repository root."),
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
     '''         "edit_docs_ring_correction.py", "edit_docs_zoom.py", "edit_docs_zoom_decisions.py"]''',
     '''         "edit_docs_ring_correction.py", "edit_docs_zoom.py", "edit_docs_zoom_decisions.py",
         "zoom_code.js", "edit_icon_font_zoom.py", "fix_style_join.py", "edit_plot_zoom_pages.py", "edit_fra_zoom.py",
         "edit_style_zoom_caption.py", "edit_fra_impulse_columns.py", "edit_filters_zoom.py", "edit_genfilter_zoom.py",
         "edit_plot_zoom_peers.py", "edit_impedance_zoom.py", "edit_calibration_zoom.py", "edit_sweeps_zoom.py",
         "edit_docs_zoom_built.py", "edit_archive_zoom_rows.py"]''')

anchor = ("| `edit_docs_zoom_decisions.py` | `../interfaces.md` Section 9.8: the user's four decisions (buttons per plot, shared x, "
          "Zoom off after each rectangle, result plots first). Argument: the repository root. | Historical |\n")
rows = "".join(f"| `{n}` | {d} | Historical |\n" for n, d in NEW)
edit(root / "README.md", anchor, anchor + rows)
