"""Adds the rows of this work's scripts to the index's section for scripts_archive/webgl_review/ in
scripts_archive/README.md, after its last row (readme_review_store.py), and marks the row of correctness_probe.py as run
on the code before the fixes of cases 1 and 2.

    python readme_correctness_fixes.py README H1 H2

README is the index's path (the working file, or a copy of HEAD's text for the commit); H1 and H2 the commits of
cases 1 and 2. The rows must not be there.
"""
import sys

ANCHOR = "| `webgl_review/readme_review_store.py` | These rows. Argument: this index's path. | Historical |\n"

ROWS = """| `webgl_review/edit_correctness_fixes.py` | The fixes of the review's four correctness cases that the user asked for, each with its checks: 1, the colour index clamped while a float in `PICTURE_FS` (`sgramgl.js`); 2, a disposed area's context loss not passed to the page (`sgramgl.js`); 3, the spectrogram's draw started again when `sgPrepare` goes over to 2D (`app.js`); 4, the ring's key cleared when `glAdd` skips a batch (`waterfall.js`); the checks in `sgram_gl_render_check.py` and `wf_gl_render_check.py`. Arguments: the repository root and, optionally, keys, or `--file PATH KEY` for one key of one file. | Historical |
| `webgl_review/case3_probe.py` | Correctness case 3 in a headless Edge: WebGL's textures made too small in the middle of a draw, every `drawImage` of a 2D context and every call of `drawSpectrogram` logged, and the new context's colours counted over the picture before any frame (3 on the code before the fix: no picture). `--in-check OUT` runs it in place of the render check's case-3 draw, after the check's earlier steps. Prints JSON. | Reusable |
| `webgl_review/edit_review_note_correctness.py` | The four correctness cases' statuses in the review note: each fix, its check and what the check showed on the code before the fix; the 3D window's form of case 3 noted for the user's decision. Arguments: the note's path and the four commits. | Historical |
| `webgl_review/commit_correctness_fixes.py` | Commits the four fixes one by one, each file built from the previous commit's text by `edit_correctness_fixes.py --file`, then the note, the scripts and these rows, as `webgl_review/commit_webgl_review.py` does. Arguments: `code` or `notes` (with the four commits), the repository root and the private index's path. | Historical |
| `webgl_review/readme_correctness_fixes.py` | These rows, and the row of `correctness_probe.py` marked as run on the code before the fixes. Arguments: this index's path and the commits of cases 1 and 2. | Historical |
"""

PROBE_OLD = ("| `webgl_review/correctness_probe.py` | The review's correctness cases 1 and 2 in a headless Edge: the colour at a "
             "linear Top of 10⁻⁹ FS over a tone of 0 dBFS (Direct3D 11 saturates the conversion, the colour is right), and "
             "the renderer after a switch from Automatic to WebGL (it ends in 2D); prints JSON with the WebGL renderer's "
             "name. | Reusable |\n")


def probe_new(h1, h2):
    return ("| `webgl_review/correctness_probe.py` | The review's correctness cases 1 and 2 in a headless Edge, run on the "
            f"code before their fixes (`{h1}`, `{h2}`): the colour at a linear Top of 10⁻⁹ FS over a tone of 0 dBFS "
            "(Direct3D 11 saturates the conversion, the colour is right), and the renderer after a switch from "
            "Automatic to WebGL (it ended in 2D); prints JSON with the WebGL renderer's name. The render checks hold "
            "both cases. | Historical |\n")


def main():
    path, h1, h2 = sys.argv[1], sys.argv[2][:8], sys.argv[3][:8]
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    if "webgl_review/edit_correctness_fixes.py" in t:
        sys.exit(f"{path}: the rows are there already")
    for a, b in ((ANCHOR, ANCHOR + ROWS), (PROBE_OLD, probe_new(h1, h2))):
        if t.count(a) != 1:
            sys.exit(f"{path}: not once ({t.count(a)}): {a[:70]}")
        t = t.replace(a, b)
    open(path, "w", encoding="utf-8", newline="").write(t.replace("\n", nl))
    print("edited", path)


if __name__ == "__main__":
    main()
