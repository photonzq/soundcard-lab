"""The FRA page's Edit button for the excitation's filter (interfaces.md, Section 25.5). Keeps line endings.
Usage: python edit_fra_js.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "frontend/web/fra.js"
raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
t = raw.replace("\r\n", "\n")
old = "\nredraw();\nconnect();\n"
new = """
// The excitation's filter (interfaces.md, Section 25.5): the generator filter of slot "fra", in the editor shared with
// the Generator page (genfilter.js); its messages go to the gateway like the page's own.
GenFilter.init({send: obj => { if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify(obj)); }});
el("gf-edit").addEventListener("click", () => GenFilter.open("fra", "FRA excitation", form));

redraw();
connect();
"""
assert t.count(old) == 1
t = t.replace(old, new)
p.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("edited")
