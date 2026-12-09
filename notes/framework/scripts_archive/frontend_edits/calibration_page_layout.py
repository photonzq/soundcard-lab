"""The Calibration page moved to the shared layout of the other pages (the plots column on the left, the aside on the
right) so that its tables scroll instead of being clipped. Run: python calibration_page_layout.py <calibration.html>"""
import sys
p = sys.argv[1]
t = open(p, encoding="utf-8").read()
old_style = t[t.index("<style>"):t.index("</style>") + len("</style>")]
new_style = """<style>
/* Layout only (notes/framework/interfaces.md, Section 22.5). */
.cal-tables { overflow-x: auto; }
.cal-table { border-collapse: collapse; }
.cal-table th, .cal-table td { padding: 2px 6px; text-align: left; vertical-align: middle; white-space: nowrap; }
.cal-table input[type=number] { width: 7em; }
.cal-row { display: flex; flex-wrap: wrap; gap: 4px 8px; align-items: center; margin: 3px 0; }
</style>"""
t = t.replace(old_style, new_style)
main = t[t.index('<main class="cal-main">'):t.index("</main>") + len("</main>")]
aside = main[main.index("    <aside>"):main.index("    </aside>") + len("    </aside>")]
right = main[main.index('    <section class="cal-right">'):main.index("    </section>\n</main>") + len("    </section>")]
right = right.replace('<section class="cal-right">', '<section class="plots">', 1)
for h in ("Outputs: volts per full scale", "Inputs: volts per full scale and sound pressure", "Response curves"):
    pass
right = right.replace('<table class="cal-table">', '<div class="cal-tables"><table class="cal-table">')
right = right.replace("</table>", "</table></div>")
right = right.replace('<canvas id="cal-plot" class="cal-plot"', '<canvas id="cal-plot"')
new_main = "<main>\n" + right + "\n" + aside + "\n</main>"
t = t.replace(main, new_main)
open(p, "w", encoding="utf-8", newline="\n").write(t)
