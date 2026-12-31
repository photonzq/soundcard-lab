"""The short edits run inline while the shared 3D-view module (wf3dview.js; framework_plan.md, Section 181.6) was built,
kept here as the archive keeps every script. Each was run once from the worktree's root on the branch wf3dview; they
are recorded, not meant to run again (the files have moved on). Paths are the repository's own.

1. waterfall.js, after cut_waterfall_glue.py: the 2D picture's flag and the start-up choice moved to the window's view,
   with sed:
       sed -i 's/repaintDue = true;/wfView.repaint();/; s|^glApply();  // the drawing the display settings choose
       (Section 156.11)$|wfView.apply();  // the drawing the display settings choose (Sections 156.11 and 181.6)|'
       frontend/web/waterfall.js
   (one line; the seven repaintDue lines each took the first form).
2. waterfall.html: the setting's new name in the two information bubbles and the module loaded after wf3dgl.js:
       sed -i 's|Settings, 3D waterfall drawing|Settings, 3D drawing|g; s|^<script src="/static/wf3dgl.js"></script>$|
       <script src="/static/wf3dgl.js"></script>\\n<script src="/static/wf3dview.js"></script>|'
       frontend/web/waterfall.html
3. adapt_waterfall_checks.py: its counts of run("pic") and run("spare") corrected from 25 and 5 to the 22 and 4 found,
   and the joined check name given a "+" (JavaScript does not join two string literals), both with sed on that script.
4. fra.html and fra_page_check.js: the module's three scripts loaded after wf3d.js, by fra_html_scripts() below.
5. fra_decay_render_check.py: the details of the new checks of check_drawing given as text, as its check() takes them,
   by check_details_text() below.
"""
from pathlib import Path


def rewrite(path, edit):
    raw = Path(path).read_bytes()
    crlf = b"\r\n" in raw
    text = edit(raw.decode("utf-8").replace("\r\n", "\n"))
    Path(path).write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))


def fra_html_scripts():
    def page(t):
        old = '<script src="/static/wf3d.js"></script>\n'
        assert t.count(old) == 1, t.count(old)
        return t.replace(old, old + '<script src="/static/sgramgl.js"></script>\n'
                         '<script src="/static/wf3dgl.js"></script>\n<script src="/static/wf3dview.js"></script>\n')

    def check(t):
        old = '"fra_export.js", "wf3d.js", "fra_decay.js",'
        assert t.count(old) == 1, t.count(old)
        return t.replace(old, '"fra_export.js", "wf3d.js", "sgramgl.js",\n'
                         '                 "wf3dgl.js", "wf3dview.js", "fra_decay.js",')
    rewrite("frontend/web/fra.html", page)
    rewrite("frontend/checks/fra_page_check.js", check)


def check_details_text():
    def edit(t):
        a, b = t.index("async def check_drawing(cdp, out):"), t.index("async def shot(cdp, path):")
        body = t[a:b]
        for old, new, n in [("px > 5000, px)", "px > 5000, str(px))", 2),
                            ("len(labels) > 0, labels)", "len(labels) > 0, json.dumps(labels))", 1),
                            ('any(t.endswith(" periods") for t in labels), labels)',
                             'any(t.endswith(" periods") for t in labels), json.dumps(labels))', 1),
                            ("kept[1] is None, kept)", "kept[1] is None, json.dumps(kept))", 1),
                            ('kept == {"az": 30, "el": 25, "zoom": 1}, kept)',
                             'kept == {"az": 30, "el": 25, "zoom": 1}, json.dumps(kept))', 1)]:
            assert body.count(old) == n, (old, body.count(old))
            body = body.replace(old, new)
        return t[:a] + body + t[b:]
    rewrite("frontend/checks/fra_decay_render_check.py", edit)
