"""Copied the helper scripts of the HP analyser research into the project's archive, without the line that added the
user's site-packages folder to sys.path, and indexed them and that turn's scripts in the archive's README. The working
folder's absolute path is replaced here by a placeholder; run from the repository root with SCRATCH set to the folder
that held the helpers."""
import pathlib
import re

SCRATCH = pathlib.Path("<working folder>")
ARCH = pathlib.Path(r"notes\framework\scripts_archive")

STRIP = [
    re.compile(r"^\s*sys\.path\.append\(r?['\"][^'\"]*site-packages['\"]\)\s*\n", re.M),
    re.compile(r"_s\.path\.append\(['\"][^'\"]*site-packages['\"]\);\s*"),
]
FORBIDDEN = ("Users", "AppData", "scratchpad", "My Drive")


def copy(src_dir, dst_dir):
    dst_dir.mkdir(parents=True, exist_ok=True)
    for f in sorted(src_dir.glob("*.py")):
        t = f.read_text(encoding="utf-8")
        for rx in STRIP:
            t = rx.sub("", t)
        for w in FORBIDDEN:
            assert w not in t, (f.name, w)
        (dst_dir / f.name).write_text(t, encoding="utf-8")
        print("archived", dst_dir.name, f.name)


copy(SCRATCH / "hp_dsa_scripts", ARCH / "research_helpers" / "hp_dsa")
copy(SCRATCH / "scripts", ARCH / "research_helpers" / "dsa_rows")

edit = (SCRATCH / "edit_plan_dsa.py").read_text(encoding="utf-8")
for w in FORBIDDEN:
    assert w not in edit, w
(ARCH / "frontend_edits" / "edit_plan_dsa.py").write_text(edit, encoding="utf-8")
print("archived frontend_edits edit_plan_dsa.py")

readme = ARCH / "README.md"
raw = readme.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")


def after(anchor, row):
    global s
    assert s.count(anchor) == 1, anchor
    i = s.index(anchor)
    j = s.index("\n", i) + 1
    s = s[:j] + row + s[j:]


old = ("| `parity_data.py` | The marks of the feature matrix: 59 features, 16 programs and this program's state, with the "
       "research record behind each group of programs; run alone it prints the counts quoted in Section 20. |")
new = ("| `parity_data.py` | The marks of the feature matrix: 67 features, 16 programs, HP's dynamic signal analysers in "
       "one column, and this program's state, with the research record behind each group; run alone it prints the "
       "counts quoted in Sections 20 and 25 and ranks the missing features. |")
assert s.count(old) == 1, "parity_data row"
s = s.replace(old, new)
after("| `fig_meters.py` |",
      "| `fig_dsa.py` | Distortion and noise below full scale, and input noise density, for the HP 3562A, the HP 35670A "
      "and the Scarlett 2i2 4th gen, with Eqs. (47) to (49) computed and printed. | Figure 47 of Section 25, "
      "`framework_dsa_comparison` |\n")
after("| `research_helpers/distortion/` |",
      "| `research_helpers/hp_dsa/`, `research_helpers/dsa_rows/` | Helpers of the research on HP's dynamic signal "
      "analysers and on the eight rows they added: PDF page rendering, text location, page numbers, hashes and HTML to "
      "text. | `../research_records/hp_dsa_findings.md`, `dsa_rows_findings.md` |\n")
after("| `edit_meters_render_wait.py` |",
      "| `edit_plan_dsa.py` | `../framework_plan.md`: HP's analysers in Section 20 (Figure 17's caption, the status "
      "paragraph, the ranking, eight rows of Table 29, [M1]), the new Section 25 and the references [H1]–[H11] and "
      "[S1]–[S3]. | Historical |\n")
if crlf:
    s = s.replace("\n", "\r\n")
readme.write_bytes(s.encode("utf-8"))
print("README updated")
