r"""Copies the edit scripts of the generator filter's front end (interfaces.md, Section 25.4 to 25.6) from the working
folder into this folder under the names below, with absolute paths made into the repository-root argument and a
docstring added where a short fix had none; writes the feature's new files and these copies with CRLF line endings,
as the worktree checks text out; and adds their rows to ../README.md.
Usage: python genfilter_copy_scripts.py <working folder> <repository root>"""
import pathlib
import re
import sys

SRC, ROOT = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
DEST = ROOT / "notes/framework/scripts_archive/frontend_edits"
USAGE = "Usage: python {name} <repository root>"
# working name -> (archived name, docstring for a script that had none, what it did, for the README's row)
SCRIPTS = {
    "fix1.py": ("genfilter_gateway_apply_state.py",
                "frontend/gateway.py: Apply with no blocks is Off, a list that is not one is refused by the design, and "
                "a slot's `loaded` compares its output with the present one.",
                "`frontend/gateway.py`: Apply with no blocks is Off; a slot's `loaded` compares its output with the "
                "present one."),
    "fix2.py": ("genfilter_js_view_name.py",
                "frontend/web/genfilter.js: the view kept in view_, as the function view(m) already has the name.",
                "`frontend/web/genfilter.js`: the view kept in `view_`, as the function `view` has the name."),
    "edit_pages.py": ("genfilter_pages_lines.py", None,
                      "`frontend/web/generator.html`, `fra.html`: the filter lines of the tone and source dialogs and "
                      "of the FRA setup, and `genfilter.js` loaded before the pages' scripts."),
    "edit_pages_js.py": ("genfilter_pages_wiring.py", None,
                         "`frontend/web/generator.js`, `fra.js`: state and `genfilter_view` messages to the editor, the "
                         "filter lines, the Generator page's Edit buttons."),
    "renumber.py": ("genfilter_renumber_section25.py", None,
                    "The feature's references to the contract from Section 24 to Section 25 of `../interfaces.md`."),
    "edit_css_fra.py": ("genfilter_css_fra_bubble.py", None,
                        "`frontend/web/style.css`: the editor's layout rules; the FRA page's bubble about the "
                        "excitation filter worded for the impulse method."),
    "edit_fra_js.py": ("genfilter_fra_edit_button.py", None,
                       "`frontend/web/fra.js`: the editor's send function and the excitation filter's Edit button."),
    "edit_gen_check.py": ("genfilter_generator_check_load.py", None,
                          "`frontend/checks/generator_page_check.js`: loads `genfilter.js` and gives its document a "
                          "body."),
    "edit_gen_check2.py": ("genfilter_generator_check_lines.py", None,
                           "`frontend/checks/generator_page_check.js`: canvases for the editor's plots and checks of "
                           "the dialogs' filter lines and Edit buttons."),
    "edit_gen_check3.py": ("genfilter_generator_check_cleartimeout.py",
                           "frontend/checks/generator_page_check.js: a clearTimeout stand-in for the editor's waiting "
                           "preview.",
                           "`frontend/checks/generator_page_check.js`: a `clearTimeout` stand-in."),
    "edit_gen_check4.py": ("genfilter_generator_check_escape.py",
                           "frontend/checks/generator_page_check.js: one Escape event for every listener, as the browser "
                           "has, so that a listener sees the one before it take the key.",
                           "`frontend/checks/generator_page_check.js`: one Escape event for every listener."),
    "fix_check1.py": ("genfilter_check_tolerances.py",
                      "frontend/checks/genfilter_check.py: relative errors against SciPy (eight digits near z = 1), the "
                      "plots' six digits, the section limit's case of 10 peaking blocks, the stand-in's state.",
                      "`frontend/checks/genfilter_check.py`: relative errors against SciPy, the plots' six digits, the "
                      "section limit's case, the stand-in's state."),
    "fix_check2.py": ("genfilter_check_sections.py",
                      "frontend/checks/genfilter_check.py: an order-4 step-invariant Bessel has two parallel sections.",
                      "`frontend/checks/genfilter_check.py`: the order-4 Bessel's two parallel sections."),
    "fix_check3.py": ("genfilter_check_disconnect.py",
                      "frontend/checks/genfilter_check.py: the gateway's own output slot again after the disconnect.",
                      "`frontend/checks/genfilter_check.py`: the gateway's own output slot after the disconnect."),
    "fix_pcheck.py": ("genfilter_page_check_place.py",
                      "frontend/checks/genfilter_page_check.js: the editor placed right of its anchor where it fits and "
                      "left of it otherwise; plots drawn with grid lines; Revert after the preview's 100 ms.",
                      "`frontend/checks/genfilter_page_check.js`: placement, plots drawn, Revert's timing."),
    "edit_readme.py": ("genfilter_readme.py", None,
                       "`frontend/README.md`: the module, the editor, the message and the checks. As first run, the "
                       "Python path's `\\a` became a control character, which `genfilter_readme_backslash_fix.py` "
                       "repaired; this copy has the raw string that avoids it."),
    "fix_readme_bell.py": ("genfilter_readme_backslash_fix.py", None,
                           "`frontend/README.md`: the repair of the Python path in the check entry above."),
    "edit_interfaces_25.py": ("genfilter_interfaces_as_built.py", None,
                              "`../interfaces.md`, Sections 25.4 and 25.5: what the gateway and the pages settle that "
                              "the contract left open."),
    "edit_genfilter_layout.py": ("genfilter_editor_layout.py", None,
                                 "After the first screenshots: the plots above the scrolling block list, the dialog kept "
                                 "inside the window, 10 dB magnitude ticks, the filter lines in the normal text size."),
    "edit_focus.py": ("genfilter_editor_focus.py", None,
                      "`frontend/web/genfilter.js`: the Add list takes the focus when the editor opens, so that the "
                      "title's information icon (and its bubble) does not."),
    "edit_shots.py": ("genfilter_shots_focus_line.py",
                      "genfilter_editor_shots.py: prints which element has the focus and whether a bubble is open.",
                      "`genfilter_editor_shots.py`: prints the focus and whether a bubble is open."),
    "edit_update_canon.py": ("genfilter_editor_update_canon.py", None,
                             "`frontend/web/genfilter.js`: the gateway's copy of the blocks just applied compared by "
                             "fields, so the block list is not drawn again under the user's hands."),
    "fix_pcheck2.py": ("genfilter_page_check_canon.py", None,
                       "`frontend/checks/genfilter_page_check.js`: the gateway's copy in another field order leaves the "
                       "block list as it is."),
}
NEW_FILES = ["frontend/scm_client/genfilter.py", "frontend/web/genfilter.js", "frontend/checks/genfilter_check.py",
             "frontend/checks/genfilter_page_check.js",
             "notes/framework/scripts_archive/frontend_edits/genfilter_editor_shots.py",
             "notes/framework/scripts_archive/frontend_edits/genfilter_copy_scripts.py"]
PATH = re.compile(r'pathlib\.Path\(r"[A-Z]:\\Users\\[^\\"]+\\soundcard-worktrees\\gen-filter\\([^"]+)"\)')


def crlf(path):
    raw = path.read_bytes().decode("utf-8")
    path.write_bytes(raw.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8"))


rows = []
for src, (name, doc, what) in SCRIPTS.items():
    t = (SRC / src).read_text(encoding="utf-8").replace("\r\n", "\n")
    t, n = PATH.subn(lambda m: 'pathlib.Path(sys.argv[1]) / "' + m.group(1).replace("\\", "/") + '"', t)
    if n and "import sys" not in t:
        t = t.replace("import pathlib\n", "import pathlib\nimport sys\n", 1)
    if src == "edit_readme.py":  # keeps the Python path's backslashes
        t = t.replace('""", """runs `plot.js`, `genfilter.js` and', '""", r"""runs `plot.js`, `genfilter.js` and', 1)
    if doc and not t.lstrip().startswith(('"""', 'r"""')):
        t = f'r"""{doc}\n{USAGE.format(name=name)}"""\n' + t
    assert "Users\\" not in t and "/Users/" not in t, src
    out = DEST / name
    out.write_text(t, encoding="utf-8", newline="\n")
    crlf(out)
    rows.append(f"| `frontend_edits/{name}` | {what} Argument: the repository root. | Historical |")
    print("copied", src, "->", name)
rows.insert(0, "| `frontend_edits/genfilter_editor_shots.py` | Screenshots of the generator filter's editor on the Generator "
               "page (source 3 with a block of each main kind, a third-octave graphic equaliser on tone 2, an "
               "information bubble pinned) and on the FRA page, served by the gateway without an engine, in a headless "
               "Microsoft Edge with a fresh profile; prints the editor's place, its design line, the focus and the "
               "pages' JavaScript errors. Arguments: the repository root and the output folder. | Reusable |")
rows.insert(0, "| `frontend_edits/genfilter_copy_scripts.py` | Copied the generator filter's edit scripts below into this "
               "folder, with absolute paths made relative, wrote the feature's new files with CRLF line endings and "
               "added these rows. Arguments: the working folder and the repository root. | Historical |")
for rel in NEW_FILES:
    crlf(ROOT / rel)
readme = ROOT / "notes/framework/scripts_archive/README.md"
raw = readme.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
t = raw.replace("\r\n", "\n")
assert "genfilter_copy_scripts.py" not in t
t = t.rstrip("\n") + "\n" + "\n".join(rows) + "\n"
readme.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("rows added:", len(rows))
