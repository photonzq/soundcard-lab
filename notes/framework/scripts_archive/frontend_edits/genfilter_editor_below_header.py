r"""After the last screenshots: the generator filter's editor stays below the page's header, so that it never covers
Stop output, and its height is limited to the window below the header (genfilter.js); ../README.md gets this
script's row; the script is written with CRLF line endings. Keeps the files' line endings.
Usage: python genfilter_editor_below_header.py <repository root>"""
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1])
p = ROOT / "frontend/web/genfilter.js"
raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
t = raw.replace("\r\n", "\n")
pairs = [
("""    function place(anchor) {
        const w = dlg.getBoundingClientRect().width, h = dlg.getBoundingClientRect().height;
        const W = window.innerWidth || 1280, H = window.innerHeight || 800;
        const r = anchor && anchor.getBoundingClientRect ? anchor.getBoundingClientRect() : null;
        let left = r ? r.right + 12 : (W - w) / 2;
        if (left + w > W - 8) left = r ? r.left - w - 12 : W - w - 8;
        dlg.style.left = Math.round(Math.max(8, Math.min(left, W - w - 8))) + "px";
        dlg.style.top = Math.round(Math.max(8, Math.min(r ? r.top : 8, H - h - 8))) + "px";
    }
""", """    // The editor stays below the page's header, so that it never covers Stop output there, and no taller than the
    // window below it.
    function topLimit() {
        const hd = typeof document.querySelector === "function" ? document.querySelector("header") : null;
        return hd && hd.getBoundingClientRect ? Math.round(hd.getBoundingClientRect().bottom) + 8 : 8;
    }

    function place(anchor) {
        const W = window.innerWidth || 1280, H = window.innerHeight || 800, top0 = topLimit();
        dlg.style.maxHeight = Math.max(200, H - top0 - 8) + "px";
        const w = dlg.getBoundingClientRect().width, h = dlg.getBoundingClientRect().height;
        const r = anchor && anchor.getBoundingClientRect ? anchor.getBoundingClientRect() : null;
        let left = r ? r.right + 12 : (W - w) / 2;
        if (left + w > W - 8) left = r ? r.left - w - 12 : W - w - 8;
        dlg.style.left = Math.round(Math.max(8, Math.min(left, W - w - 8))) + "px";
        dlg.style.top = Math.round(Math.max(top0, Math.min(r ? r.top : top0, H - h - 8))) + "px";
    }
"""),
("""        const r = dlg.getBoundingClientRect(), H = window.innerHeight || 800;
        if (r.bottom > H - 8) dlg.style.top = Math.round(Math.max(8, H - r.height - 8)) + "px";
""", """        const r = dlg.getBoundingClientRect(), H = window.innerHeight || 800;
        if (r.bottom > H - 8) dlg.style.top = Math.round(Math.max(topLimit(), H - r.height - 8)) + "px";
"""),
]
for old, new in pairs:
    assert t.count(old) == 1, old[:60]
    t = t.replace(old, new)
p.write_bytes(t.replace("\n", nl).encode("utf-8"))

me = ROOT / "notes/framework/scripts_archive/frontend_edits/genfilter_editor_below_header.py"
me.write_bytes(me.read_bytes().decode("utf-8").replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8"))
readme = ROOT / "notes/framework/scripts_archive/README.md"
raw = readme.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"
t = raw.replace("\r\n", "\n")
assert "genfilter_editor_below_header.py" not in t
t = t.rstrip("\n") + "\n" + ("| `frontend_edits/genfilter_editor_below_header.py` | `frontend/web/genfilter.js`: the editor stays "
                             "below the page's header (Stop output stays in view), no taller than the window below it. "
                             "Argument: the repository root. | Historical |") + "\n"
readme.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("edited")
