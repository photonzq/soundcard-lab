"""Layout rules for the generator filter's editor in style.css, and a correction of the FRA page's bubble about the
excitation's filter (interfaces.md, Section 25.5). Keeps line endings. Usage: python edit_css_fra.py <repository root>"""
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1])


def edit(rel, pairs, append=None):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    for old, new in pairs:
        assert t.count(old) == 1, (rel, old[:70])
        t = t.replace(old, new)
    if append:
        t = t.rstrip("\n") + "\n" + append
    p.write_bytes(t.replace("\n", nl).encode("utf-8"))
    print("edited", rel)


edit("frontend/web/style.css", [], append="""
/* The filter editor of a generator slot (genfilter.js; interfaces.md, Section 25.5): layout only. It floats like the
   generator's dialogs and scrolls when its blocks do not fit the window. */
dialog.gf-dialog {
    width: 580px;
    max-height: calc(100vh - 16px);
    overflow-y: auto;
    box-sizing: border-box;
}

dialog.gf-dialog .form {
    grid-template-columns: auto 220px;
}

.gf-block {
    margin-bottom: 8px;
}

.gf-block-head {
    display: flex;
    align-items: center;
    gap: 6px;
    margin-bottom: 4px;
}

.gf-block-head .block-name {
    margin-right: auto;
}

.gf-bands {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(56px, 1fr));
    gap: 2px 4px;
    margin-bottom: 4px;
}

.gf-band {
    display: flex;
    flex-direction: column;
}

.gf-band input {
    width: 100%;
    box-sizing: border-box;
}

.gf-add {
    align-items: center;
    margin: 4px 0 8px;
}

.gf-plot {
    display: flex;
    flex-direction: column;
}

.gf-plot canvas {
    flex: none;
    height: 130px;
}
""")

edit("frontend/web/fra.html", [
    ("the stepped sine and the impulse methods' sweeps and noises play through it",
     "the stepped sine and the impulse method's sweep, periodic noise or sequence play through it"),
])
