r"""frontend/web/generator.js: a refused change of kind or removal is said once, by the gateway's message of the row
(under the diagram and in the dialog's state line), so the page only puts its Kind list back; a refused Add, which no
row's message carries, goes under the diagram. indexOf renamed rowOf (a slot's row number), which reads plainer beside
the arrays' own indexOf. Keeps line endings. Usage: python genrows_reply_note.py <repository root>"""
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1])
p = ROOT / "frontend/web/generator.js"
raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
t = raw.replace("\r\n", "\n")
pairs = [
("""    } else if (!m.ok) {
        note = m.message ? m.message[0].toUpperCase() + m.message.slice(1) + "." : "";
        if (m.action === "convert") {  // the row stays what it was: its Kind list says so again
            const i = indexOf(m.from);
            if (i !== null && i > 0 && i <= SOURCES && state) {
                $("d-kind").value = state.sources[i - 1].kind;
                delete $("d-kind").dataset.edited;
                kindFields();
            }
            $("t-kind").value = "sine";
            for (const id of ["d-msg", "t-msg"]) {
                $(id).textContent = note;
                $(id).className = "small status-error";
            }
        }
    }
""", """    } else if (!m.ok) {
        // a refused change of kind or removal is the row's message in the state (under the diagram and in its
        // dialog); a refused Add belongs to no row, so it goes under the diagram here
        if (m.action === "add") note = m.message ? m.message[0].toUpperCase() + m.message.slice(1) + "." : "";
        if (m.action === "convert") {  // the row stays what it was: its Kind list says so again
            const i = rowOf(m.from);
            if (i !== null && i > 0 && i <= SOURCES && state) {
                $("d-kind").value = state.sources[i - 1].kind;
                delete $("d-kind").dataset.edited;
                kindFields();
            }
            $("t-kind").value = "sine";
        }
    }
"""),
]
for old, new in pairs:
    assert t.count(old) == 1, old[:70]
    t = t.replace(old, new)
n = t.count("indexOf(")
t = t.replace("function indexOf(slot)", "function rowOf(slot)").replace("g.rows.map(indexOf)", "g.rows.map(rowOf)")
t = t.replace("pendingOpen = indexOf(m.slot);", "pendingOpen = rowOf(m.slot);")
assert "indexOf(" not in t.replace(".indexOf(", ""), "an indexOf call left"
p.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("edited", n)
