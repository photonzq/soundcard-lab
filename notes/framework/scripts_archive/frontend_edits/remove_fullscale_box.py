"""Removes the generator preview's "±1 FS" tick box (pv-fullscale), which the y scale buttons in the heading replace
(interfaces.md, Section 9.2): generator.html, generator.js, the stand-in check generator_page_check.js and
interfaces.md. Run once; it stops at the first anchor that is not found exactly once.

    python remove_fullscale_box.py <repository root>
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])


def sub(rel, a, b):
    p = ROOT / rel
    s = p.read_text(encoding="utf-8").replace("\r\n", "\n")
    assert s.count(a) == 1, (rel, a[:70], s.count(a))
    p.write_text(s.replace(a, b), encoding="utf-8", newline="\n")


sub("frontend/web/generator.html", '<label class="small"><input id="pv-fullscale" type="checkbox"> ±1 FS</label>', "")

sub("frontend/web/generator.js", '''function previewYBounds(frame) {
    if ($("pv-fullscale").checked) { previewAuto = null; return {ymin: -1, ymax: 1}; }
    const mode''', '''function previewYBounds(frame) {
    const mode''')
sub("frontend/web/generator.js", '''$("pv-fullscale").addEventListener("change", () => {
    $("pv-vrange").value = $("pv-fullscale").checked ? "1" : "auto";
    requestDraw();
});
$("pv-vrange").addEventListener("change", () => {
    $("pv-fullscale").checked = $("pv-vrange").value === "1";
    requestDraw();
});
// The time preview's scale controls in its heading (interfaces.md, Section 9.2): they step Preview settings' Time span
// and Vertical range lists through their 1-2-5 values, and those lists' own handlers send the span, set the ±1 FS box
// and redraw.''', '''$("pv-vrange").addEventListener("change", requestDraw);
// The time preview's scale controls in its heading (interfaces.md, Section 9.2): they step Preview settings' Time span
// and Vertical range lists through their 1-2-5 values, and those lists' own handlers send the span and redraw.''')
sub("frontend/web/generator.js",
    '''    get: () => $("pv-fullscale").checked ? 1 : $("pv-vrange").value === "auto" ? "auto" : parseFloat($("pv-vrange").value),''',
    '''    get: () => $("pv-vrange").value === "auto" ? "auto" : parseFloat($("pv-vrange").value),''')

sub("frontend/checks/generator_page_check.js", '''// ---- preview auto-zoom by default with ±1 FS tickbox -----------------------------------------------------------------
check("preview defaults to auto-zoom (pv-fullscale unticked, pv-vrange auto) (1 = yes)",
      !elements["pv-fullscale"].checked && elements["pv-vrange"].value === "auto" ? 1 : 0, 1, 0);''',
    '''// ---- preview auto-zoom by default; ±1 FS from the vertical range (the heading's y buttons step that list) ------------
check("preview defaults to auto-zoom (pv-vrange auto) (1 = yes)", elements["pv-vrange"].value === "auto" ? 1 : 0, 1, 0);''')
sub("frontend/checks/generator_page_check.js", '''elements["pv-fullscale"].checked = true;
fire(elements["pv-fullscale"], "change");
const bFs = run("previewYBounds({data: new Float32Array([-0.1, 0.1])})");
check("ticking ±1 FS sets range to [-1, 1] (1 = yes)", bFs.ymin === -1 && bFs.ymax === 1 && elements["pv-vrange"].value === "1" ? 1 : 0, 1, 0);
elements["pv-fullscale"].checked = false;
fire(elements["pv-fullscale"], "change");
check("unticking ±1 FS returns pv-vrange to auto (1 = yes)", elements["pv-vrange"].value === "auto" ? 1 : 0, 1, 0);''',
    '''elements["pv-vrange"].value = "1";
fire(elements["pv-vrange"], "change");
const bFs = run("previewYBounds({data: new Float32Array([-0.1, 0.1])})");
check("vertical range ±1 FS sets range to [-1, 1] (1 = yes)", bFs.ymin === -1 && bFs.ymax === 1 ? 1 : 0, 1, 0);
elements["pv-vrange"].value = "auto";
fire(elements["pv-vrange"], "change");
const bBack = run("previewYBounds({data: new Float32Array([-0.1, 0.1])})");
check("vertical range back to Auto zooms again, ymax", bBack.ymax, 0.2, 1e-6);''')

sub("notes/framework/interfaces.md", "the rest: send the span to the gateway, set the ±1 FS box, redraw.",
    "the rest: send the span to the gateway and redraw. The generator preview's former \"±1 FS\" tick box is gone: ±1 FS\n"
    "   is a value of the vertical range, one press of + from ±0.5 FS.")
print("done")
