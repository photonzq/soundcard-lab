r"""frontend/checks/genfilter_check.py: an order-4 step-invariant Bessel has two parallel sections.
Usage: python genfilter_check_sections.py <repository root>"""
import pathlib
import sys
p = pathlib.Path(sys.argv[1]) / "frontend/checks/genfilter_check.py"
t = p.read_text(encoding="utf-8")
pairs = [
('    check("  sections", s3.get("sections", -1), 4, 0)\n',
 '    check("  sections: the peaking and the order-4 Bessel\'s two parallel terms", s3.get("sections", -1), 3, 0)\n'),
('    check_true("  the previous filter stays (sections 4) and the reply names the block",\n               st["sections"] == 4 and',
 '    check_true("  the previous filter stays (sections 3) and the reply names the block",\n               st["sections"] == 3 and'),
('               st["sections"] == 4 and st["taps"] == 31 and "a streaming source plays"',
 '               st["sections"] == 3 and st["taps"] == 31 and "a streaming source plays"'),
('    check("  code 95 iargs: S, load, P, L (1 = (4, load, 2, 31))",',
 '    check("  code 95 iargs: S, load, P, L (1 = (3, load, 2, 31))",'),
("""    check_true("  an engine with an output: loaded (code 95 to slot 4)", [s[1] for s in eng2.sent if s[0] == 95] ==
               [4] and json.loads(gw2._state_message())["generator"]["filters"]["source0"]["loaded"])
""", """    check_true("  an engine with an output: loaded (code 95 to slot 4)", [s[1] for s in eng2.sent if s[0] == 95] ==
               [4] and filters(gw2)["source0"]["loaded"])
"""),
]
for old, new in pairs:
    assert t.count(old) == 1, old[:80]
    t = t.replace(old, new)
p.write_text(t, encoding="utf-8", newline="\n")
print("ok")
