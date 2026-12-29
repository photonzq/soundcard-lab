# The manual's sources

This folder holds the user manual of soundcardlab: its plan (`manual_outline.md`, whose Section 8 records the user's
choices), the chapters as they are written, the bibliography and the source map. The manual describes the program as
it is; the history of each feature, the designs not chosen and the checks stay in the design log
(`../framework/framework_plan.md`).

## The files

- `manual_outline.md`: the outline, the table of contents and the user's choices M1 to M12.
- `chNN_name.md`: one file per chapter, named by its number in the outline's table of contents, so that the files sort
  in the book's order. Chapter 5 (the main page) and its theory chapters, 19 (the spectrum) and 21 (distortion and
  noise), are the first written (choice M11a); Chapter 8 (the Lock-in page) and its theory chapter, 22 (the lock-in),
  follow, then Chapter 9 (the FRA page) with its theory chapters, 23 (the frequency response), 24 (the curve fit of
  poles and zeros) and 25 (room acoustics and speech intelligibility).
- `references.bib`: the sources the chapters cite, in BibTeX.
- `source_map.md`: Appendix E, each manual section against the design log's sections and equations, the interface
  note's sections and the information bubbles it was compiled from, so that a change to a note shows which section of
  the manual to update.
- `figures/`: the screenshots of the pages (Parts I and II), taken live in a headless Edge by the scripts in
  `../framework/scripts_archive/manual_chapters/` (Chapter 5's by `ch05_screenshots.py`, Chapter 8's by
  `ch08_screenshots.py`, Chapter 9's impulse and gate by `ch09_screenshots.py` and its other pictures by
  `fra_pictures.py`, a real measurement on another computer reached by SSH), which retake them after a page changes.
  The drawn figures of Part III are the design log's own PNGs, referenced from `../framework/figures/`.

## How the chapters are written

The chapters are pandoc Markdown (choice M1c), built into one book of four parts (M2a).

- Mathematics is `$…$` inline and `$$…$$` displayed. A displayed equation that the text refers to carries a label,
  `$$ … $$ {#eq:name}`, and is cited as `[@eq:name]`. Figures carry `{#fig:name}` and tables `{#tbl:name}` in the same
  way, and chapters and sections `{#sec:name}`.
- Headings carry no numbers. The build numbers the chapters and sections, and pandoc-crossref numbers the equations,
  figures and tables in one sequence through the book (M3b), so that a chapter written or moved later renumbers
  nothing by hand.
- Sources are cited as `[@key]` from `references.bib`, to the figure, equation or page, for example
  `[@harris1978, Table 1]`. The design log and the interface note are not cited in the text: they go into the source
  map.
- Where Windows, Linux and Android differ, a paragraph says so, opening with **On Windows.**, **On Linux.** or
  **On Android.** in bold (M7a).
- Every quantity is defined beside its use; each equation is given with its inputs, the defaults substituted and the
  result, as the notes do.
- Lines of prose are at most 120 characters, as in the notes; a command keeps its one line.
- A feature that changes a page also changes that page's chapter, its information bubble and the source map, in the same
  commit (M9a).

## Building the manual

The build needs pandoc with the pandoc-crossref filter built for the same version of pandoc (`pandoc-crossref --version`
names it; the chapters are built with pandoc 3.15 and pandoc-crossref 0.3.27) and, for the PDF, a TeX distribution with
XeLaTeX. `metadata.yaml` holds the book's title, "User's Manual for soundcardlab", and the filter's settings, so that
references read "Eq. 22", "Figure 17", "Table 29" and "Section 20", as in the notes. The output goes to `build/`,
which git ignores (M10): this repository holds only the sources, and the HTML is to be published from a separate
repository.

The commands below are for PowerShell, run in this folder. PowerShell passes `ch*.md` to pandoc unexpanded, and pandoc
does not expand it either, so the chapters are listed with `Get-ChildItem`, which gives them in the book's order; in a
POSIX shell `ch*.md` expands by itself. pandoc does not create a missing output folder, so `build/` is made first.

```powershell
New-Item -ItemType Directory -Force build | Out-Null
```

```powershell
pandoc (Get-ChildItem ch*.md).Name --from markdown --metadata-file=metadata.yaml --filter pandoc-crossref --citeproc --bibliography references.bib --math-method=mathml --number-sections --standalone --output build/manual.html
```

```powershell
pandoc (Get-ChildItem ch*.md).Name --from markdown --metadata-file=metadata.yaml --filter pandoc-crossref --citeproc --bibliography references.bib --number-sections --top-level-division=chapter --pdf-engine=xelatex --output build/manual.pdf
```
