"""Appends the index's section for scripts_archive/webgl_review/ (the review of the WebGL drawing checked, its speedups
built and measured) at the end of scripts_archive/README.md.

    python readme_webgl_review.py README

README is the index's path (the working file, or a copy of HEAD's text for the commit). The section must not be there.
"""
import sys

SECTION = """
## The WebGL drawing review checked, its speedups built and measured (`webgl_review/`, `webgl_drawing_review.md`)

| Script | What it did | Status |
|---|---|---|
| `webgl_review/edit_webgl_review_speedups.py` | The review's speedups that the user asked to have built where they make sense, as three fixes after its items: 1, linear Auto from each row's largest level kept with its slot, and a new high leaving `sg.key` alone (`app.js`); 2, the levels keyed by the frequency columns alone, and WebGL's rebuild reduced straight into the texture's store (`app.js`); 3, the waterfall's one-second timer asking for a frame only when the frame changes (`waterfall.js`); with their checks in `page_logic_check.js` and `waterfall_page_check.js`. Arguments: the repository root, or `--file PATH KEY` for one fix of one file. | Historical |
| `webgl_review/webgl_review_bench.py` | The three fixes before and after in a headless Edge, with the graphics processor and with `--disable-gpu`, from two copies of `frontend/web` served statically: the spectrogram's redraw, a new high, the time axis alone (the scope's panel minimized), the whole rebuild as a control, the stream's processor time and the idle waterfall's frames; before and after in turn over `--rounds`. About 6 min for two rounds; the JSON in the git-ignored `../research_records/waterfall_webgl/local/`. | Reusable |
| `webgl_review/resize_probe.py` | Whether a height set on the spectrogram canvas, or the scope's panel minimized, changes the plot's height and the keys that `sgPrepare` compares, before and after the fixes: the panel's flex layout sets the canvas's height, so only the second does. | Historical |
| `webgl_review/correctness_probe.py` | The review's correctness cases 1 and 2 in a headless Edge: the colour at a linear Top of 10⁻⁹ FS over a tone of 0 dBFS (Direct3D 11 saturates the conversion, the colour is right), and the renderer after a switch from Automatic to WebGL (it ends in 2D); prints JSON with the WebGL renderer's name. | Reusable |
| `webgl_review/fig_webgl_review_bench.py` | Figures 1 and 2 of `webgl_drawing_review.md` from the benchmark's JSON: the draws' median times before and after, and the stream's processor time; the PNGs into `../figures/`, the PDFs into the git-ignored local folder. | Reusable |
| `webgl_review/edit_review_note.py` | The review note's statuses and measurements, as the user asked: a section with every finding's verdict and status, a status paragraph at each finding, and the measured effect of the adopted changes with Figures 1 and 2. Arguments: the note's path and the three fixes' commits. | Historical |
| `webgl_review/commit_webgl_review.py` | Commits the three fixes one by one, each file built from the previous commit's text by `edit_webgl_review_speedups.py --file`, then the note, the figures, the scripts and these rows, through a private index as `scope_interp/commit_case_e_155.py` does. Arguments: `code` or `notes` (with the three commits), the repository root and the private index's path. | Historical |
| `webgl_review/readme_webgl_review.py` | These rows. Argument: this index's path. | Historical |
"""


def main():
    path = sys.argv[1]
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    if "(`webgl_review/`," in t:
        sys.exit(f"{path}: the section is there already")
    t = t.rstrip("\n") + "\n" + SECTION
    open(path, "w", encoding="utf-8", newline="").write(t.replace("\n", nl))
    print("appended to", path)


if __name__ == "__main__":
    main()
