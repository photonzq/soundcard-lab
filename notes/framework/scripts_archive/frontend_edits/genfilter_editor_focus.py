r"""The editor's first focus on the Add list instead of the dialog (Chromium's dialog does not take autofocus itself):
the list sits in the row that stays in view, so focusing it scrolls nothing, and the icon by the title is not focused.
Keeps line endings. Usage: python edit_focus.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "frontend/web/genfilter.js"
raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
t = raw.replace("\r\n", "\n")
pairs = [
("""    // The dialog takes the focus itself when it opens (autofocus, tabIndex -1): the first focusable element inside it
    // would otherwise be the information icon by the title, and header.js shows an icon's bubble on focus.
    const dlg = node("dialog", {id: "gf-dialog", className: "floating gf-dialog", tabIndex: -1, autofocus: true});
""", """    const dlg = node("dialog", {id: "gf-dialog", className: "floating gf-dialog"});
"""),
("""    const kindSel = node("select", {id: "gf-kind"}, addRow);
    kindSel.setAttribute("aria-label", "Kind of block");
""", """    // The list takes the focus when the dialog opens (autofocus): the first focusable element would otherwise be the
    // information icon by the title, whose bubble header.js shows on focus. The list's row stays in view.
    const kindSel = node("select", {id: "gf-kind", autofocus: true}, addRow);
    kindSel.setAttribute("aria-label", "Kind of block");
"""),
]
for old, new in pairs:
    assert t.count(old) == 1, old[:60]
    t = t.replace(old, new)
p.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("edited")
