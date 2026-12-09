r"""The FRA page without the excitation filter's line (its filter is set from its box on the Generator page,
interfaces.md Section 25.5): frontend/web/fra.html loses the line, its information icon and genfilter.js, and
frontend/web/fra.js the editor's wiring. frontend/web/style.css: layout rules for the rows' buttons, the filter boxes
(with "No filter" dimmed) and the Add button. Keeps line endings. Usage: python genrows_fra_css.py <repository root>"""
import pathlib
import re
import sys

ROOT = pathlib.Path(sys.argv[1])


def edit(rel, pairs, append=None):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    for old, new in pairs:
        if isinstance(old, re.Pattern):
            t, n = old.subn(new, t)
            assert n == 1, (rel, old.pattern[:60])
        else:
            assert t.count(old) == 1, (rel, old[:70])
            t = t.replace(old, new)
    if append:
        t = t.rstrip("\n") + "\n" + append
    p.write_bytes(t.replace("\n", nl).encode("utf-8"))
    print("edited", rel)


edit("frontend/web/fra.html", [
    (re.compile(r'                <p>Excitation filter: <span id="fra-gf-sum".*?</span></p>\n'), ''),
    ('<script src="/static/genfilter.js"></script>\n', ''),
])
edit("frontend/web/fra.js", [
    ("""            GenFilter.update(m);  // the excitation's filter (interfaces.md, Section 25.5)
            GenFilter.line(el("gf-sum"), "fra");
""", ""),
    ("""        else if (m.type === "genfilter_view") GenFilter.view(m);
""", ""),
    ("""// The excitation's filter (interfaces.md, Section 25.5): the generator filter of slot "fra", in the editor shared with
// the Generator page (genfilter.js); its messages go to the gateway like the page's own.
GenFilter.init({send: obj => { if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify(obj)); }});
el("gf-edit").addEventListener("click", () => GenFilter.open("fra", "FRA excitation", form));

""", ""),
])
edit("frontend/web/style.css", [], append="""
/* The Generator page's rows (interfaces.md, Section 25.5): a row's Settings and remove buttons side by side; its filter
   box, a button over the row's wire, with its two lines of text at the left and "No filter" dimmed; the Add button's
   row below the others. Layout only, but for the dimmed text in the theme's disabled colour. */
.block-buttons {
    display: flex;
    gap: 4px;
}

.filter-box {
    text-align: left;
}

.filter-text {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.filter-box .none {
    color: var(--text-disabled);
}

.row-add {
    position: absolute;
    display: flex;
    align-items: center;
    gap: 4px;
}
""")
