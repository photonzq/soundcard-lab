r"""frontend/checks/genfilter_page_check.js: the editor placed right of its anchor where it fits and left of it otherwise; plots drawn with grid lines; Revert after the preview's 100 ms.
Usage: python genfilter_page_check_place.py <repository root>"""
import pathlib
import sys
p = pathlib.Path(sys.argv[1]) / "frontend/checks/genfilter_page_check.js"
t = p.read_text(encoding="utf-8")
pairs = [
("""check("placed beside the dialog it was opened from: left of it, as the right side has no room (left px)",
      parseFloat(dlg.style.left), 520 - 480 - 12, 0);
""", """check("placed to the right of the dialog it was opened from, 12 px apart (left px)", parseFloat(dlg.style.left),
      1000 + 12, 0);
check("  level with it (top px)", parseFloat(dlg.style.top), 200, 0);
GF.open("tone1", "Tone 2", {getBoundingClientRect: () => ({left: 820, top: 200, right: 1300, bottom: 600})});
check("  to its left where the window has no room on its right (left px)", parseFloat(dlg.style.left), 820 - 480 - 12, 0);
"""),
("""check("the magnitude is drawn (lineTo calls, one per point)", mag.ctx.calls.lineTo || 0, 599, 0);
yes("the phase and group delay are drawn", (byId("gf-phase").ctx.calls.lineTo || 0) === 599 &&
    (byId("gf-gd").ctx.calls.lineTo || 0) === 599);
""", """// each plot's trace joins its 600 points (599 lineTo); its grid lines add some more
yes("the magnitude is drawn (at least 599 lineTo calls)", (mag.ctx.calls.lineTo || 0) >= 599);
yes("the phase and group delay are drawn", (byId("gf-phase").ctx.calls.lineTo || 0) >= 599 &&
    (byId("gf-gd").ctx.calls.lineTo || 0) >= 599);
"""),
("""yes("Revert is offered once the blocks differ", !byId("gf-revert").disabled);
byId("gf-revert").fire("click");
""", """yes("Revert is offered once the blocks differ", !byId("gf-revert").disabled);
later();
byId("gf-revert").fire("click");
"""),
]
for old, new in pairs:
    assert t.count(old) == 1, old[:60]
    t = t.replace(old, new)
p.write_text(t, encoding="utf-8", newline="\n")
print("ok")
