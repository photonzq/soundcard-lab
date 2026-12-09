r"""generator_page_check.js: the check of tone 2's Edit button also reads the editor's title, as its name says, and
../README.md gets this script's row; the script is written with CRLF line endings. Keeps the files' line endings.
Usage: python genfilter_generator_check_title.py <repository root>"""
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1])
p = ROOT / "frontend/checks/generator_page_check.js"
raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
t = raw.replace("\r\n", "\n")
old = """      gfm && gfm.slot === "tone1" && run("GenFilter.debug().slot") === "tone1" ? 1 : 0, 1, 0);
"""
new = """      gfm && gfm.slot === "tone1" && run("GenFilter.debug().slot") === "tone1" &&
      descendants(run("GenFilter.dialog")).find(e => e.id === "gf-title").textContent === "Filter: Tone 2" ? 1 : 0, 1, 0);
"""
assert t.count(old) == 1
t = t.replace(old, new)
p.write_bytes(t.replace("\n", nl).encode("utf-8"))

me = ROOT / "notes/framework/scripts_archive/frontend_edits/genfilter_generator_check_title.py"
me.write_bytes(me.read_bytes().decode("utf-8").replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8"))
readme = ROOT / "notes/framework/scripts_archive/README.md"
raw = readme.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
t = raw.replace("\r\n", "\n")
assert "genfilter_generator_check_title.py" not in t
t = t.rstrip("\n") + "\n" + ("| `frontend_edits/genfilter_generator_check_title.py` | `frontend/checks/generator_page_check.js`: "
                             "the check of tone 2's Edit button reads the editor's title as well. Argument: the "
                             "repository root. | Historical |") + "\n"
readme.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("edited")
