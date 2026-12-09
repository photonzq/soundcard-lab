r"""genfilter_editor_shots.py: prints which element has the focus and whether a bubble is open.
Usage: python genfilter_shots_focus_line.py <repository root>"""
import pathlib
import sys
p = pathlib.Path(sys.argv[1]) / "notes/framework/scripts_archive/frontend_edits/genfilter_editor_shots.py"
t = p.read_text(encoding="utf-8")
old = """        print("  editor:", await cdp.js("(function(){const d=document.getElementById('gf-dialog').getBoundingClientRect();"
                                       "return [d.left, d.top, d.width, d.height, document.getElementById('gf-design')"
                                       ".textContent, document.getElementById('gf-problems').textContent];})()"))
"""
new = """        print("  editor (left, top, width, height, design line, problems, focus, a bubble open):", await cdp.js(
            "(function(){const d=document.getElementById('gf-dialog').getBoundingClientRect();"
            "return [d.left, d.top, d.width, d.height, document.getElementById('gf-design').textContent,"
            " document.getElementById('gf-problems').textContent, document.activeElement.id,"
            " !!document.querySelector('.info-pop:popover-open')];})()"))
"""
assert t.count(old) == 1
t = t.replace(old, new)
p.write_text(t, encoding="utf-8", newline="\n")
print("ok")
