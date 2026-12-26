"""Plan Section 156.16, the WebGL code reviewed for speed: what each frame does, where the extra time measured in
Section 156.9 most likely goes, and what can be cut, as cases for the user; put after 156.15 (before Section 157),
adding no numbered item; and this script's row under the folder's README block. Committed through a temporary index
from HEAD's blobs, main moved with the old HEAD as guard, the working plan and README then written as committed.

    python notes_section156_16.py MESSAGE_FILE        (from the repository's root)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"

TEXT = r"""### 156.16 The WebGL code read again for speed: the margins painted at every frame are the likeliest cost

The user asked for a fresh look at the WebGL code, the spectrogram's (`sgramgl.js`, `app.js`) and the 3D window's
(`wf3dgl.js`, Sections 156.11 to 156.13), for anything, the arithmetic included, that can be made faster. Section 156.9
measured the spectrogram with WebGL level with the 2D canvas at a pixel ratio of 1 in the smaller window and a fifth to
a quarter dearer in the others, the extra in the browser's GPU process, and the page's own script 1.2 to 1.4 ms a draw
against 0.7 to 1.0 ms; the 3D window by WebGL has not been timed. This subsection reads the code against those figures.
Nothing below was measured beyond them; each item says what it would change and what it rests on.

**What one frame of the spectrogram does with WebGL.** In the page: `Plot.begin()` paints the four margins' canvases
again whole, the backdrop and the plot colour, and the frame, the units, the grid's labels and the colour bar with its
labels are drawn into them again (`plot.js`, `frame`, `gridX`, `gridY`; `app.js`, `drawColourBar`), each call made on
all four tiles through `fanContext`, a proxy that calls the same method on each; the plot area's recorder takes the
grid's lines and the marks, a few dozen segments; `flush` then makes one upload of their triangles, one or two
`texSubImage2D` for the rows that came, about twenty uniform and binding calls, and three draws. In the browser: five
canvases change in every frame, the WebGL canvas and the four margins, where the 2D canvas at a pixel ratio of 1 changes
one, and the compositor takes each again. On the graphics processor: for each pixel of the plot area the picture's
shader reads about $\mathrm{cap}/h$ texels (4.8 at the defaults), with an integer remainder for each, and one colour.

**What can be cut, most likely first.**

- **A. The margins painted only when they change.** While rows stream, nothing in the margins changes: the labels, the
  units, the frame and the colour bar change with the axes, the plot's size and the colour scale only. Section 152's
  kept margins (`keepAxes`, interfaces.md, Section 9.9) paint them again only when what they hold changed, but the
  spectrogram's plot does not use them, nor does the 3D window's (`waterfall.js`). With them, a frame would change the
  WebGL canvas alone, and the four fan-out calls of each label would go. The colour bar and its labels, drawn into the
  margins at every frame now (`drawColourBar`), would have to become part of what the kept margins hold, their key (the
  colour map, the scale, the size) in the margins' signature. This is the likeliest part of both the GPU process's extra
  time (four canvases taken again each frame) and the script's extra half millisecond (each margin call made four
  times); it would help the 2D canvas too, which repaints its whole canvas each frame now, and the 3D window. It rests
  on reading the code, not on a measurement of the parts.
- **B. The recorder without allocations.** Each draw makes, for a few dozen segments, a new array for every subpath and
  point (`moveTo`, `lineTo`), a filtered copy of the dash pattern and a closure for every segment (`segment`), a colour
  array for every stroke and fill (`colourOf`), and a copy of the 2D state for every `save`. A flat path reused from
  draw to draw, the dash pattern read once when it is set, colours kept by their text and opacity and the state copied
  field by field would leave the arithmetic only: a few tenths of a millisecond a draw at most, by the count of calls,
  not measured.
- **C. The picture shader's arithmetic.** For each texel read the slot is found with an integer remainder,
  `(head - 1 - j + 2 cap) % cap`, a division on most graphics processors; the first slot once and then one step back
  with a wrap (`s -= 1; if (s < 0) s += cap`) does the same with a subtraction and a comparison. Each fragment also
  divides by `tileScale` three times and by the area's width or height twice; the reciprocals as uniforms make them
  products. This is time on the graphics processor, not the processor's: small on the Iris Xe, more on a Pi's V3D,
  where the reads per pixel count most ($\mathrm{cap}/h$: about 40 with 4096 rows over a plot area 100 pixels high).
- **D. Fewer calls to the GPU process.** Each draw sets about twenty uniforms and the attribute pointers again, though
  most change only with the colour scale or the plot's size; every call is a command the GPU process decodes. Vertex
  array objects for the picture's rectangle and the solid triangles, and uniforms set only when their values change,
  would leave the uploads, a few uniforms and the draws: a small part of the GPU process's time, not measured.
- **E. One copy less a row.** `sgReduce` writes a row into `sg.glRow`, which `row()` copies into the texture's mirror;
  reducing straight into the mirror's slot saves a copy of $F$ floats a row (about 8 kB): small.
- **F. The context's attributes.** `desynchronized: true` asks for a canvas that the browser may show without the
  compositor's usual copy, and `powerPreference: "low-power"` keeps a laptop on its integrated graphics processor; what
  either does here is unknown, a variant to measure.
- **G. The 3D window's vertices.** Each line segment's six vertices read both of the segment's levels from the texture
  and find the slot with a remainder, twelve reads for two values; at $M = 2000$ columns and 200 slices that is about
  2.4 million vertices a frame. A segment drawn as four vertices of an instanced quad, the slot passed once a slice,
  or the heights computed once a column into a texture of their own would cut the vertex work by a factor of two to
  six. On the Iris Xe this is the graphics processor's time; on a Pi it may set the frame rate.

**Cases for the user.**

- **1. A to E together, measured.** The kept margins for the spectrogram's plot and the 3D window's, with the colour
  bar among them, and the four small changes; `sgram_gl_bench.py` before and after, the 2D canvas included, and the
  render checks as they are.
- **2. A measurement first.** The GPU process's time per frame split by a trace, or the stream timed once with the
  margins left unpainted, so that A's share is known before anything is changed.
- **3. G as well**, for the 3D window, best measured on a Pi with a display; with 1 or later.
- **F** is a variant for either case: the stream timed with each attribute.

The 3D window's renderer and its page are another session's work (Sections 156.11 to 156.15); A and G touch them and
would be agreed with that session first.
"""

README_ROW = """| `webgl2d_prototype/notes_section156_16.py` | Plan Section 156.16, the WebGL code read again for speed, and its commit through a temporary index. | Historical |
"""


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=inp)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def plan_edit(text):
    if "\n### 156.16 " in text:
        sys.exit("plan: a 156.16 is there already")
    anchor = "\n## 157. "
    if text.count(anchor) != 1 or text.count("\n### 156.15 ") != 1:
        sys.exit("plan: Section 157 or 156.15 not found once")
    i = text.index(anchor)
    return text[:i].rstrip("\n") + "\n\n" + TEXT.rstrip("\n") + "\n" + text[i:]


def readme_edit(text):
    anchor = "| `webgl2d_prototype/commit_inside_frame.py` |"
    if text.count(anchor) != 1:
        sys.exit("README: the anchor row not found once")
    j = text.index("\n", text.index(anchor)) + 1
    return text[:j] + README_ROW + text[j:]


def main():
    msg = Path(sys.argv[1]).read_text(encoding="utf-8")
    head = git("rev-parse", "HEAD").decode().strip()
    blobs = {PLAN: plan_edit(git("show", f"{head}:{PLAN}").decode("utf-8")).encode("utf-8"),
             README: readme_edit(git("show", f"{head}:{README}").decode("utf-8")).encode("utf-8")}
    me = "notes/framework/scripts_archive/webgl2d_prototype/notes_section156_16.py"
    blobs[me] = Path(me).read_bytes().replace(b"\r\n", b"\n")
    fd, idx = tempfile.mkstemp(prefix="scm-index-")
    os.close(fd)
    os.remove(idx)
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    git("read-tree", head, env=env)
    for f, data in blobs.items():
        mode = (git("ls-tree", head, "--", f).decode().split() or ["100644"])[0]
        sha = git("hash-object", "-w", "--stdin", f"--path={f}", inp=data).decode().strip()
        git("update-index", "--add", "--cacheinfo", f"{mode},{sha},{f}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    c = git("commit-tree", tree, "-p", head, "-F", "-", inp=msg.encode()).decode().strip()
    os.remove(idx)
    git("update-ref", "-m", "commit: plan Section 156.16", "refs/heads/main", c, head)
    for f in (PLAN, README):
        p = Path(f)
        crlf = b"\r\n" in p.read_bytes()
        p.write_bytes(blobs[f].replace(b"\n", b"\r\n") if crlf else blobs[f])
    git("reset", "-q", "--", *blobs.keys())
    print(head[:8], "->", c[:8])
    print(git("diff", "--stat", head, c).decode())


if __name__ == "__main__":
    main()
