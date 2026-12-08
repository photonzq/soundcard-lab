"""Docs for the fixed-width numbers and the page optimisations: the scripts archive index, interfaces.md (Sections 9 and
16) and frontend/README.md (the lock-in history check). Argument: the repository root."""
import sys

root = sys.argv[1]


def patch(rel, reps, append=None):
    path = f"{root}/{rel}"
    s = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in reps:
        old = old.replace("\n", nl)
        new = new.replace("\n", nl)
        if s.count(old) != 1:
            raise SystemExit(f"{rel}: anchor found {s.count(old)} times: {old[:70]!r}")
        s = s.replace(old, new)
    if append:
        s = s.rstrip("\r\n") + nl + append.replace("\n", nl) + nl
    open(path, "w", encoding="utf-8", newline="").write(s)
    print("patched", rel)


ROWS = """| `patch_cursors.py` | `frontend/web/app.js`: the cursor readouts of the scope, spectrum and spectrogram in fixed-width boxes, frequencies always in hertz, fields separated by commas. Argument: the file. The page's other fixed-width readouts, the stand-in DOMs of the page checks and the trigger fields were short snippets run once, not kept. | Historical |
| `patch_generator_fw.py` | `frontend/web/generator.js`: clipped samples, missed and averaged frames in boxes; the preview's automatic axis in nice steps with hysteresis. Argument: the file. | Historical |
| `patch_lockin_fw.py` | `frontend/web/lockin.js`: the readout table in fixed formats (scientific notation for R, X, Y), the PLL, fast-demodulator and controller lines in boxes, automatic strip, X-Y and phasor ranges with hysteresis. Argument: the file. | Historical |
| `patch_cssvar_cache.py` | `frontend/web/plot.js` and `lockin.js`: the theme colours read once each instead of on every use. Arguments: the files. | Historical |
| `patch_lockin_ring.py` | `frontend/web/lockin.js`: the plots' history as a ring buffer of typed arrays, with a binary search for the first frame of the span. Argument: the file. | Historical |
| `patch_dirty_plots.py` | `frontend/web/app.js` and `lockin.js`: each plot drawn only when its data or view changed. Argument: the web folder. | Historical |
| `fix_history_cut.py` | `frontend/checks/lockin_history_check.js`: the lines that cut the page's history code from its source. Argument: the file. | Historical |
| `edit_docs_page_performance.py` | This index, `../interfaces.md` (Sections 9 and 16) and `frontend/README.md`: the page optimisations and the lock-in history check. Argument: the repository root. | Historical |"""

patch("notes/framework/scripts_archive/README.md", [], append=ROWS)

patch("notes/framework/interfaces.md", [
    ('''  under the same rule. Clear on the lock-in page starts the strip and X-Y ranges afresh.
''',
     '''  under the same rule. Clear on the lock-in page starts the strip and X-Y ranges afresh.

Three rules keep the pages' drawing cheap; a new page or plot follows them too.

- **Colours are read once.** `cssVar(name)` in `plot.js` and `lockin.js` reads a theme variable with
  `getComputedStyle` the first time and keeps it, since reading styles on every use would make the browser recompute
  them in the middle of drawing whenever the page had just changed. The colours do not change while a page is open:
  `style.css` has no light or dark variant, and `/theme.css` is written by the gateway when it starts. The cache is
  emptied when the system's light or dark setting changes; code that changes a theme variable at run time must empty
  it as well (`cssCache.clear()`).
- **A plot is drawn only when its data or view changed.** `requestDraw(which)` on the main page and the lock-in page
  takes a plot's name or a list of names and draws them in the next animation frame. A new trace marks only the scope,
  a spectrum only the spectrum, spectrogram rows only the spectrogram, a pointer move only the plot under it and the one
  it left; on the lock-in page new frames mark the strip chart and the X-Y plot, a snapshot the phasor diagram (all
  three when the set of demodulators that are on changed). A call without a name, as settings, state and resizing
  make it, marks all plots.
- **Long histories live in typed arrays.** The lock-in page keeps its plots' history (Section 16) in a ring buffer: one
  array of times and one of values, written at a moving head, so that a new frame allocates nothing and the oldest
  frames are dropped without moving the rest; the first frame of the span is found by a binary search.
'''),
    ('''a strip chart of the time span set (30 s at first; at most 100 000 frames are kept)''',
     '''a strip chart of the time span set (30 s at first; at most 100 000 frames are kept, in a ring buffer of typed arrays,
Section 9)'''),
])

patch("frontend/README.md", [
    ('''`meters_page_check.js`, `meters_page_render_check.py` |''',
     '''`meters_page_check.js`, `meters_page_render_check.py`, `lockin_history_check.js` |'''),
    ('''node frontend\\checks\\meters_page_check.js
```
''',
     '''node frontend\\checks\\lockin_history_check.js
```

runs the lock-in page's history code (its ring buffer and `addFrames`, cut from `lockin.js`) in Node on synthetic
frames and checks that the frames come back in order with their values, that the history is trimmed to what the plots
need, that the buffer grows and wraps around, that a new stream, another rate and Clear start it afresh, and that Hold
takes no frames.

```powershell
node frontend\\checks\\meters_page_check.js
```
'''),
])
