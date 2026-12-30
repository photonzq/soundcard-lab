"""Plan Section 170.14, the stale line in a picture (the user asked whether it could stand above the frame in a picture
alone, and chose to leave it as it needs a redraw), put after 170.13 before Section 171, and its row at the end of
scripts_archive/README.md. Exact replacements found once; the files keep their line ends.

    python edit_stale_line_note.py REPOSITORY_ROOT
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])

SECTION = """### 170.14 The line "no data since" stays where the page draws it, in a picture too

The user asked whether a picture could carry the stale line ("no data since 22:47:40: the gateway is not reachable")
above the plot's frame rather than over the plot, the page's own drawing left as it is, and to leave it if that needed a
redraw. It does. Both plot classes draw the line last in a frame onto the plot's own canvas, over a box in the plot
area's colour that paints over the trace beneath it (`stale()` in `frontend/web/plot.js` and `lockin.js`), and the
capture copies the canvases as they are (170.3), so the pixels under the box are gone. A picture without the box needs
the plot drawn once more with the line left out, through each page's own scheduler, while the cursor of a right-click
in the plot area stays. Keeping the pixels under the box instead would copy them in every frame that draws the line,
and a plot area that WebGL draws has no such pixels to keep. The user chose to leave it: a picture keeps the line where
the page draws it.

"""

ROW = ("| `wf_picture/edit_stale_line_note.py` | Plan Section 170.14 (the stale line stays in a picture, as the user "
       "chose) and this row. Argument: the repository root. | Historical |\n")


def apply(path, old, new):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    if s.count(old) != 1:
        sys.exit(f"{path.name}: found {s.count(old)} times: {old[:70]!r}")
    s = s.replace(old, new)
    path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", path)


apply(ROOT / "notes" / "framework" / "framework_plan.md", "## 171. The pages in Safari", SECTION + "## 171. The pages in Safari")
readme = ROOT / "notes" / "framework" / "scripts_archive" / "README.md"
anchor = ("| `wf_picture/label_zoom.py` | A label cropped from a picture and from the screenshot of `wf_capture_check.py`, "
          "enlarged one above the other, as the coloured fringes of text on the picture's opaque canvas were seen. "
          "Arguments: the check's output folder. | A PNG beside them |\n")
apply(readme, anchor, anchor + ROW)
