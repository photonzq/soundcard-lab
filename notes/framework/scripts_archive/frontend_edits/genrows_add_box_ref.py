r"""frontend/web/generator.js: the Add button's box is held by a reference taken when the script loads, since clearing
the diagram for a new build takes it out of the document, where getElementById no longer finds it (the first
screenshots' "page script failed"; the checks' stand-in document found it anyway). Keeps line endings.
Usage: python genrows_add_box_ref.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "frontend/web/generator.js"
raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
t = raw.replace("\r\n", "\n")
pairs = [
("""let pendingOpen = null;  // the slot whose settings open once its row is shown (after Add or a change of kind)
""", """let pendingOpen = null;  // the slot whose settings open once its row is shown (after Add or a change of kind)
// The Add button's box, from the page's markup: each build of the diagram clears it out of the document and puts it
// back, so it is held here rather than looked up.
const ROW_ADD = $("row-add-box");
"""),
("""    const add = $("row-add-box");
    d.append(add);
    add.style.left = "0px";
    add.style.top = geo.addY + "px";
""", """    d.append(ROW_ADD);
    ROW_ADD.style.left = "0px";
    ROW_ADD.style.top = geo.addY + "px";
"""),
]
for old, new in pairs:
    assert t.count(old) == 1, old[:70]
    t = t.replace(old, new)
p.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("edited")
