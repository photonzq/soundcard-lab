r"""Archives the scripts of the Generator page's rows and filter boxes (interfaces.md, Section 25.5): copies the two
revisions of check scripts made in the working folder before those scripts ran, with absolute paths made into the
repository-root argument; writes every genrows_ script with CRLF line endings, as the worktree checks text out; and
adds their rows to ../README.md. Usage: python genrows_archive.py <working folder> <repository root>"""
import pathlib
import re
import sys

SRC, ROOT = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
HERE = ROOT / "notes/framework/scripts_archive/frontend_edits"
PATH = re.compile(r'pathlib\.Path\(r"[A-Z]:\\Users\\[^\\"]+\\soundcard-worktrees\\gen-filter\\([^"]+)"\)')
COPIES = {
    "fix_rowcheck.py": ("genrows_generator_check_revise.py",
                        "genrows_generator_check.py, before it ran: the refusal of a change of kind is checked in the "
                        "dialog's state line and under the diagram, from the row's message in the state."),
    "fix_rowcheck2.py": ("genrows_genfilter_check_revise.py",
                         "genrows_genfilter_check.py, before it ran: the check of the converted row's place made "
                         "plain (tone1, tone3, tone2)."),
}
ROWS = [
    ("genrows_gateway.py", "`frontend/gateway.py`: the rows the user added, the rows shown (`generator.rows`, with "
     "`added` and `engine_slots`), and the message `generator_rows` (add, remove, convert) with its reply to the asking "
     "page.", "Historical"),
    ("genrows_gateway_bits.py", "`frontend/gateway.py`: the slots' bits of code 43 follow the filter commands the "
     "engine accepted until the next status.", "Historical"),
    ("genrows_generator_js.py", "`frontend/web/generator.js`: the rows from the state, a filter box per row opening the "
     "editor, Add, the remove buttons, the tone dialog's Kind list and Sine in the source dialog's, the dialogs without "
     "filter lines.", "Historical"),
    ("genrows_generator_html.py", "`frontend/web/generator.html`: no filter lines in the dialogs, Sine in the source "
     "Kind list, the tone dialog's Kind list with its icon, the Add button with the icon of its reason.", "Historical"),
    ("genrows_genfilter_js.py", "`frontend/web/genfilter.js`: `box(slot)`, the two lines of a row's filter box, "
     "instead of a dialog's line.", "Historical"),
    ("genrows_fra_css.py", "`frontend/web/fra.html`, `fra.js`: the excitation filter's line and the editor taken off "
     "the FRA page; `style.css`: layout of the rows' buttons, the filter boxes and the Add button.", "Historical"),
    ("genrows_generator_check.py", "`frontend/checks/generator_page_check.js`: every row in the stand-in states, "
     "Settings buttons by their text, and checks of the rows and filter boxes instead of the dialogs' filter lines.",
     "Historical"),
    ("genrows_generator_check_revise.py", "The revision of `genrows_generator_check.py` described in its docstring.",
     "Historical"),
    ("genrows_reply_note.py", "`frontend/web/generator.js`: a refused change of kind said once, by the row's message; "
     "`indexOf` renamed `rowOf`.", "Historical"),
    ("genrows_generator_check_html.py", "`frontend/checks/generator_page_check.js`: the page's markup read once.",
     "Historical"),
    ("genrows_genfilter_check.py", "`frontend/checks/genfilter_check.py`: part 8, the rows through the stand-in for the "
     "engine.", "Historical"),
    ("genrows_genfilter_check_revise.py", "The revision of `genrows_genfilter_check.py` described in its docstring.",
     "Historical"),
    ("genrows_genfilter_page_check.py", "`frontend/checks/genfilter_page_check.js`: the filter boxes' text and the "
     "pages without filter lines.", "Historical"),
    ("genrows_genfilter_page_check_text.py", "`frontend/checks/genfilter_page_check.js`: the expected box text after "
     "the blocks the check left applied.", "Historical"),
    ("genrows_genfilter_page_check_text2.py", "`frontend/checks/genfilter_page_check.js`: the comment the script above "
     "put inside a check moved above it.", "Historical"),
    ("genrows_add_box_ref.py", "`frontend/web/generator.js`: the Add button's box held by a reference, since a build of "
     "the diagram takes it out of the document.", "Historical"),
    ("genrows_box_width.py", "`frontend/web/generator.js`: filter boxes 230 px wide.", "Historical"),
    ("genrows_render_check.py", "`frontend/checks/generator_render_check.py`: every row in its stand-in state, Settings "
     "of source 3 found by its name.", "Historical"),
    ("genrows_interfaces.py", "`../interfaces.md`: a sentence in Section 8.1, the rows' message and state in "
     "Section 25.4, the filter boxes and the rows in Section 25.5.", "Historical"),
    ("genrows_readme.py", "`frontend/README.md`: the rows, the filter boxes, the rows' message, the FRA page and the "
     "checks.", "Historical"),
    ("genrows_shots.py", "Screenshots of the Generator page (one row; a sine, a white noise with a filter and a square "
     "wave added; the editor opened from a filter box) and of the FRA page, in a headless Microsoft Edge with a fresh "
     "profile, against the gateway's own code with a stand-in for the engine (an output of two channels, every command "
     "accepted, nothing played). Arguments: the repository root and the output folder.", "Reusable"),
    ("genrows_archive.py", "Copied the two revisions above from the working folder, wrote the genrows_ scripts with CRLF "
     "line endings and added these rows. Arguments: the working folder and the repository root.", "Historical"),
]

for src, (name, doc) in COPIES.items():
    t = (SRC / src).read_text(encoding="utf-8").replace("\r\n", "\n")
    t = PATH.sub(lambda m: 'pathlib.Path(sys.argv[1]) / "' + m.group(1).replace("\\", "/") + '"', t)
    if "import sys" not in t:
        t = t.replace("import pathlib\n", "import pathlib\nimport sys\n", 1)
    t = f'r"""{doc}\nUsage: python {name} <repository root>"""\n' + t
    assert "Users\\" not in t and "/Users/" not in t, src
    (HERE / name).write_text(t, encoding="utf-8", newline="\n")
for f in sorted(HERE.glob("genrows_*.py")):
    raw = f.read_bytes().decode("utf-8")
    f.write_bytes(raw.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8"))
missing = [n for n, _, _ in ROWS if not (HERE / n).exists()]
assert not missing, missing
readme = ROOT / "notes/framework/scripts_archive/README.md"
raw = readme.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
t = raw.replace("\r\n", "\n")
assert "genrows_archive.py" not in t
lines = [f"| `frontend_edits/{n}` | {w}{'' if w.endswith('folder.') or 'Arguments' in w else ' Argument: the repository root.'} | {s} |"
         for n, w, s in ROWS]
t = t.rstrip("\n") + "\n" + "\n".join(lines) + "\n"
readme.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("archived", len(COPIES), "copies; rows added:", len(lines))
