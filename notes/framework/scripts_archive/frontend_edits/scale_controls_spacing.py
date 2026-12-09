"""Scale controls in the plot headings and the tighter spacing (interfaces.md, Section 9.2): the headings' markup on the
main and generator pages, the full 1-2-5 vertical-range lists, the wiring in app.js and generator.js, and the halved
gaps and padding in style.css, lockin.html and meters.html. The helpers in plot.js and lockin.js (steps125, scaleStep,
scaleControl, listValues, listText, setField), the lock-in strip chart's controls and drawing, and interfaces.md
Section 9.2 were edited directly, not by this script. Run once on the state before the change; it stops at the first
anchor that is not found exactly once.

    python scale_controls_spacing.py <repository root>
"""
import sys
from pathlib import Path

WEB = Path(sys.argv[1]) / "frontend" / "web"


def sub(name, a, b):
    p = WEB / name
    s = p.read_text(encoding="utf-8").replace("\r\n", "\n")
    assert s.count(a) == 1, (name, a[:70], s.count(a))
    p.write_text(s.replace(a, b), encoding="utf-8", newline="\n")


X = ('<span class="scales">'
     '<span class="scale small" title="The time span across the plot, as Time span in the side panel"><span>x</span>'
     '<button id="{p}-x-dn" title="Shorter time span: the next of 1, 2, 5 times a power of ten" aria-label="Shorter time span">&minus;</button>'
     '<span id="{p}-x-val" class="fw" style="width: 6ch"></span>'
     '<button id="{p}-x-up" title="Longer time span: the next of 1, 2, 5 times a power of ten" aria-label="Longer time span">+</button></span>'
     '<span class="scale small" title="The vertical range, as Vertical range in the side panel"><span>y</span>'
     '<button id="{p}-y-dn" title="Smaller vertical range: the next of 1, 2, 5 times a power of ten" aria-label="Smaller vertical range">&minus;</button>'
     '<span id="{p}-y-val" class="fw" style="width: 9ch"></span>'
     '<button id="{p}-y-up" title="Larger vertical range: the next of 1, 2, 5 times a power of ten" aria-label="Larger vertical range">+</button>'
     '<button id="{p}-y-auto" title="The vertical range follows the trace (Auto, min/max)">Auto</button></span></span>')

# ---- the headings and the lists
sub("index.html", 'download title="The input\'s samples of the trace shown, with the settings">Save CSV</a><span class="caption" data-panel="scope">',
    'download title="The input\'s samples of the trace shown, with the settings">Save CSV</a>' + X.format(p="scope")
    + '<span class="caption" data-panel="scope">')
sub("index.html", '''                    <option value="0.05">±0.05 FS</option>
                    <option value="0.01">±0.01 FS</option>
                    <option value="0.001">±0.001 FS</option>''',
    '''                    <option value="0.05">±0.05 FS</option>
                    <option value="0.02">±0.02 FS</option>
                    <option value="0.01">±0.01 FS</option>
                    <option value="0.005">±0.005 FS</option>
                    <option value="0.002">±0.002 FS</option>
                    <option value="0.001">±0.001 FS</option>''')
sub("generator.html", '<h2>Output in time</h2><span id="pt-info" class="small value"></span><label class="small" style="margin-left: auto"><input id="pv-fullscale" type="checkbox"> ±1 FS</label>',
    '<h2>Output in time</h2><span id="pt-info" class="small value shrink"></span>'
    + X.format(p="pv").replace("as Time span in the side panel", "as Time span in Preview settings")
    .replace("as Vertical range in the side panel", "as Vertical range in Preview settings")
    + '<label class="small"><input id="pv-fullscale" type="checkbox"> ±1 FS</label>')
sub("generator.html", '''                        <option value="0.1">±0.1 FS</option>
                        <option value="0.01">±0.01 FS</option>
                    </select>''', '''                        <option value="0.1">±0.1 FS</option>
                        <option value="0.05">±0.05 FS</option>
                        <option value="0.02">±0.02 FS</option>
                        <option value="0.01">±0.01 FS</option>
                        <option value="0.005">±0.005 FS</option>
                        <option value="0.002">±0.002 FS</option>
                        <option value="0.001">±0.001 FS</option>
                    </select>''')

# ---- the wiring
sub("app.js", "let scopeAuto = null;  // the automatic range last drawn, kept while it still fits (niceRange)\n",
    "let scopeAuto = null;  // the automatic range last drawn, kept while it still fits (niceRange)\n"
    "let refreshScopeX = () => {}, refreshScopeY = () => {};  // the scale controls in the heading, set at the end of the file\n")
sub("app.js", '''function drawScope() {
    const P = scopePlot, c = P.ctx;
    if (!P.visible) return;''', '''function drawScope() {
    const P = scopePlot, c = P.ctx;
    refreshScopeX(); refreshScopeY();  // the heading stays in step with the side panel, the plot minimized or not
    if (!P.visible) return;''')
sub("app.js", '$("vrange").addEventListener("change", requestDraw);\n', '''$("vrange").addEventListener("change", requestDraw);
// The scope's scale controls in its heading (interfaces.md, Section 9.2): they step the side panel's Time span and
// Vertical range lists through their 1-2-5 values, and those lists' own handlers send the span and redraw.
const SPAN_VALUES = listValues($("span")), VRANGE_VALUES = listValues($("vrange"));
refreshScopeX = scaleControl("scope-x", {values: () => SPAN_VALUES, get: () => parseFloat($("span").value),
    set: v => setField($("span"), v), text: v => listText($("span"), v)});
refreshScopeY = scaleControl("scope-y", {values: () => VRANGE_VALUES,
    get: () => $("vrange").value === "auto" ? "auto" : parseFloat($("vrange").value),
    set: v => setField($("vrange"), v), text: v => v === "auto" ? "Auto" : listText($("vrange"), v),
    auto: () => scopeAuto ? Math.max(Math.abs(scopeAuto.ymin), Math.abs(scopeAuto.ymax)) : null});
''')
sub("generator.js", "let previewAuto = null;\n", "let previewAuto = null;\n"
    "let refreshTimeX = () => {}, refreshTimeY = () => {};  // the scale controls in the heading, set at the end of the file\n")
sub("generator.js", '''function drawTime() {
    const P = timePlot, c = P.ctx;
    if (!P.visible) return;''', '''function drawTime() {
    const P = timePlot, c = P.ctx;
    refreshTimeX(); refreshTimeY();  // the heading stays in step with Preview settings
    if (!P.visible) return;''')
sub("generator.js", '''$("pv-vrange").addEventListener("change", () => {
    $("pv-fullscale").checked = $("pv-vrange").value === "1";
    requestDraw();
});
''', '''$("pv-vrange").addEventListener("change", () => {
    $("pv-fullscale").checked = $("pv-vrange").value === "1";
    requestDraw();
});
// The time preview's scale controls in its heading (interfaces.md, Section 9.2): they step Preview settings' Time span
// and Vertical range lists through their 1-2-5 values, and those lists' own handlers send the span, set the ±1 FS box
// and redraw.
const PV_SPAN_VALUES = listValues($("pv-span")), PV_VRANGE_VALUES = listValues($("pv-vrange"));
refreshTimeX = scaleControl("pv-x", {values: () => PV_SPAN_VALUES, get: () => parseFloat($("pv-span").value),
    set: v => setField($("pv-span"), v), text: v => listText($("pv-span"), v)});
refreshTimeY = scaleControl("pv-y", {values: () => PV_VRANGE_VALUES,
    get: () => $("pv-fullscale").checked ? 1 : $("pv-vrange").value === "auto" ? "auto" : parseFloat($("pv-vrange").value),
    set: v => setField($("pv-vrange"), v), text: v => v === "auto" ? "Auto" : listText($("pv-vrange"), v),
    auto: () => previewAuto ? Math.max(Math.abs(previewAuto.ymin), Math.abs(previewAuto.ymax)) : null});
''')

# ---- the spacing
for a, b in [
    ("    font-weight: 600;\n    margin: 0 0 8px 0;\n}", "    font-weight: 600;\n    margin: 0 0 4px 0;\n}"),
    ("    gap: 4px 16px;\n    padding: 12px 16px 8px 16px;\n}", "    gap: 2px 12px;\n    padding: 6px 8px 4px 8px;\n}"),
    ("main {\n    flex: 1;\n    min-height: 0;\n    display: flex;\n    gap: 12px;\n    padding: 0 16px 16px 16px;\n}",
     "/* The layout's spacing (interfaces.md, Section 9.2): 6 px between panels and inside them, 8 px at the window's edges. */\n"
     "main {\n    flex: 1;\n    min-height: 0;\n    display: flex;\n    gap: 6px;\n    padding: 0 8px 8px 8px;\n}"),
    ("    flex-direction: column;\n    gap: 12px;\n    overflow-y: auto;  /* plots", "    flex-direction: column;\n    gap: 6px;\n    overflow-y: auto;  /* plots"),
    ("    flex-direction: column;\n    gap: 12px;\n    overflow-y: auto;\n}", "    flex-direction: column;\n    gap: 6px;\n    overflow-y: auto;\n}"),
    ("    border: 1px solid var(--panel-stroke);\n    padding: 12px;\n}", "    border: 1px solid var(--panel-stroke);\n    padding: 6px;\n}"),
    ("/* A plot panel is never less than about 200 px tall with its padding", "/* A plot panel is never less than about 180 px tall with its padding"),
    (".plot-head {\n    display: flex;\n    align-items: baseline;\n    gap: 12px;", ".plot-head {\n    display: flex;\n    align-items: baseline;\n    gap: 6px;"),
    (".plot-head > .cursor-readout { flex: 1 1 0; min-width: 0; overflow: hidden; text-overflow: ellipsis; }\n",
     ".plot-head > .cursor-readout, .plot-head > .shrink { flex: 1 1 0; min-width: 0; overflow: hidden; text-overflow: ellipsis; }\n\n"
     "/* Scale controls in a plot's heading (interfaces.md, Section 9.2): the axis's letter, the browser's own buttons \"-\" and\n"
     "   \"+\" around the value in force in its fixed-width box, and Auto for a y axis. They sit at the right, before the window\n"
     "   buttons; the sizes are layout only, like the window buttons'. */\n"
     ".plot-head .scales {\n    margin-left: auto;\n    display: flex;\n    align-items: baseline;\n    gap: 8px;\n}\n\n"
     ".plot-head .scales + .caption { margin-left: 0; }\n\n"
     ".scale {\n    display: inline-flex;\n    align-items: baseline;\n    gap: 3px;\n}\n\n"
     ".scale button {\n    font-size: 12px;\n    line-height: 16px;\n    min-width: 24px;\n}\n"),
    ("    gap: 6px 8px;\n    align-items: center;\n    margin-bottom: 8px;", "    gap: 4px 8px;\n    align-items: center;\n    margin-bottom: 4px;"),
    ("details {\n    margin-top: 8px;\n}\n\ndetails > .form {\n    margin-top: 6px;\n}\n\n.buttons {\n    display: flex;\n    gap: 8px;\n}",
     "details {\n    margin-top: 4px;\n}\n\ndetails > .form {\n    margin-top: 4px;\n}\n\n.buttons {\n    display: flex;\n    gap: 6px;\n}"),
    ("p {\n    margin: 8px 0 0 0;\n}", "p {\n    margin: 4px 0 0 0;\n}"),
]:
    sub("style.css", a, b)
sub("lockin.html", '<div style="flex: 1; min-height: 0; display: flex; gap: 12px">',
    '<div style="flex: 1; min-height: 0; display: flex; gap: 6px">')
sub("lockin.html", 'display: flex; flex-direction: column; gap: 12px">', 'display: flex; flex-direction: column; gap: 6px">')
sub("meters.html", "minmax(210px, 1fr)); gap: 12px;", "minmax(210px, 1fr)); gap: 6px;")
print("done")
