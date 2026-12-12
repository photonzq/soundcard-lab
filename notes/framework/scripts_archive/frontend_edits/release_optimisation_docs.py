"""Section 43 of ../framework_plan.md: Table 83's caption names the package as built (from 43f1b85 with uncommitted
changes, as its name says); and this archive's README gains the rows of the section's scripts.

    python release_optimisation_docs.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs, append=None, after_row=None):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        assert s.count(old) == 1, (rel, old[:60])
        s = s.replace(old, new)
    if after_row:
        anchor_start, row = after_row
        i = s.index(anchor_start)
        j = s.index("\n", i) + 1
        s = s[:j] + row + s[j:]
    if append:
        s = s.rstrip("\n") + "\n" + append
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


edit("notes/framework/framework_plan.md", [(
    "*Table 83. The Windows package of the commit 43f1b85 (built with the preset `package-windows`), by part: the size\n"
    "unpacked and the compressed size of the part's entries in the zip.*",
    "*Table 83. The Windows package built with the preset `package-windows` from the commit 43f1b85 with changes not yet\n"
    "committed (its name ends in `dirty`), by part: the size unpacked and the compressed size of the part's entries in the\n"
    "zip.*")])

ROW = ("| `web_release_numbers.py` | Optimising the release package, Section 43: per page, the bytes it loads raw, gzipped, "
       "with the scripts' comments and indentation taken out by a tokenizer (every result checked with `node --check`), "
       "and both. Argument: the repository root. | Printed; "
       "`../research_records/release_optimisation_numbers_output.txt` |\n"
       "| `web_parse_time.js` | Section 43: V8's compile time of the 27 scripts as they are and stripped, the median of "
       "20 compilations (`node web_parse_time.js <frontend/web> <stripped folder>`). | Printed; the same record |\n"
       "| `release_archive_numbers.py` | Section 43: a package zip by part (Table 83), and the same files repacked as a "
       "tar compressed by gzip and by xz. Argument: the zip. | Printed; the same record |\n"
       "| `fig_release_web.py` | Section 43: the bytes each page loads, four ways (Figure 116). Argument: the "
       "repository root. | Figure 116, `framework_release_web` |\n")
edit("notes/framework/scripts_archive/README.md", [], after_row=("| `fig_measured_polezero.py` |", ROW),
     append=("| `frontend_edits/insert_release_optimisation_section.py` | Inserts Section 43 of `../framework_plan.md` "
             "(optimising the release package) before the References from a drafted file, with two corrections of the "
             "draft. Arguments: the repository root and the drafted section. | Historical |\n"
             "| `frontend_edits/release_optimisation_docs.py` | Table 83's caption names the package as built, and these "
             "rows. Argument: the repository root. | Historical |\n"))
print("ok")
