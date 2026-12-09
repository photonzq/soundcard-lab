r"""genfilter_page_check.js: the gateway's copy of the blocks just applied, with its fields in another order, leaves the
block list as it is (not drawn again). Usage: python fix_pcheck2.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "frontend/checks/genfilter_page_check.js"
t = p.read_text(encoding="utf-8")
pairs = [
("""const applied = JSON.parse(JSON.stringify(m.blocks));
""", """// the gateway's copy of the blocks: the same fields in its own order
const applied = m.blocks.map(b => Object.fromEntries(Object.entries(b).reverse()));
const rowBefore = rows()[0];
"""),
("""yes("the applied line shows the state's summary", byId("gf-applied").textContent ===""",
 """yes("the gateway's copy of the blocks just applied leaves the block list as it is (not drawn again)",
    rows()[0] === rowBefore);
yes("the applied line shows the state's summary", byId("gf-applied").textContent ==="""),
]
for old, new in pairs:
    assert t.count(old) == 1, old[:60]
    t = t.replace(old, new)
p.write_text(t, encoding="utf-8", newline="\n")
print("ok")
