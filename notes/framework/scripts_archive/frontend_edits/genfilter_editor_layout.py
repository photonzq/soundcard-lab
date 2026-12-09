r"""After the first screenshots of the generator filter's editor: the plots above the block list, which scrolls inside the
dialog, so that the response stays in view while blocks are edited; the dialog kept inside the window as it grows; the
dialog itself takes the focus when it opens, so that the first information icon does not (header.js would show its
bubble); magnitude ticks on 10 dB and fewer ticks on the small plots; the pages' filter lines in the normal text size,
so that their Edit button does not look disabled. Keeps line endings. Usage: python edit_genfilter_layout.py <root>"""
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    for old, new in pairs:
        assert t.count(old) == 1, (rel, old[:70])
        t = t.replace(old, new)
    p.write_bytes(t.replace("\n", nl).encode("utf-8"))
    print("edited", rel)


edit("frontend/web/genfilter.js", [
    ("""    const dlg = node("dialog", {id: "gf-dialog", className: "floating gf-dialog"});
    dlg.setAttribute("aria-labelledby", "gf-title");
    const head = node("h2", {}, dlg);
    const titleEl = node("span", {id: "gf-title", textContent: "Filter"}, head);
    infoIcon("gf-about", ABOUT, head);
    const appliedEl = node("p", {id: "gf-applied", className: "small value"}, dlg);
    const blocksEl = node("div", {id: "gf-blocks", className: "gf-blocks"}, dlg);
    const addRow = node("div", {className: "buttons gf-add"}, dlg);
    const kindSel = node("select", {id: "gf-kind"}, addRow);
    kindSel.setAttribute("aria-label", "Kind of block");
    for (const k of KINDS) kindSel.add(new Option(KIND_NAMES[k], k));
    const addBtn = node("button", {type: "button", id: "gf-add", textContent: "Add"}, addRow);
    infoIcon("gf-kinds", KINDS_ABOUT, addRow);
    const plotsEl = node("div", {className: "gf-plots"}, dlg);
""", """    // The dialog takes the focus itself when it opens (autofocus, tabIndex -1): the first focusable element inside it
    // would otherwise be the information icon by the title, and header.js shows an icon's bubble on focus.
    const dlg = node("dialog", {id: "gf-dialog", className: "floating gf-dialog", tabIndex: -1, autofocus: true});
    dlg.setAttribute("aria-labelledby", "gf-title");
    const head = node("h2", {}, dlg);
    const titleEl = node("span", {id: "gf-title", textContent: "Filter"}, head);
    infoIcon("gf-about", ABOUT, head);
    const appliedEl = node("p", {id: "gf-applied", className: "small value"}, dlg);
    // The plots first, then the block list, which scrolls within the dialog, so that the response stays in view while
    // the blocks are edited.
    const plotsEl = node("div", {className: "gf-plots"}, dlg);
"""),
    ("""    const designEl = node("p", {id: "gf-design", className: "small value"}, dlg);
    const problemsEl = node("p", {id: "gf-problems", className: "small status-warning", hidden: true}, dlg);
    const noteEl = node("p", {id: "gf-note", className: "small status-warning", hidden: true}, dlg);
""", """    const designEl = node("p", {id: "gf-design", className: "small value"}, dlg);
    const problemsEl = node("p", {id: "gf-problems", className: "small status-warning", hidden: true}, dlg);
    const blocksEl = node("div", {id: "gf-blocks", className: "gf-blocks"}, dlg);
    const addRow = node("div", {className: "buttons gf-add"}, dlg);
    const kindSel = node("select", {id: "gf-kind"}, addRow);
    kindSel.setAttribute("aria-label", "Kind of block");
    for (const k of KINDS) kindSel.add(new Option(KIND_NAMES[k], k));
    const addBtn = node("button", {type: "button", id: "gf-add", textContent: "Add"}, addRow);
    infoIcon("gf-kinds", KINDS_ABOUT, addRow);
    const noteEl = node("p", {id: "gf-note", className: "small status-warning", hidden: true}, dlg);
"""),
    ("""    function render() {
        blocksEl.replaceChildren();
        const list = blocks();
        if (!list.length) node("p", {className: "small", textContent: "No blocks."}, blocksEl);
        list.forEach((b, i) => blocksEl.append(blockRow(b, i, list.length)));
    }
""", """    function render() {
        blocksEl.replaceChildren();
        const list = blocks();
        if (!list.length) node("p", {className: "small", textContent: "No blocks."}, blocksEl);
        list.forEach((b, i) => blocksEl.append(blockRow(b, i, list.length)));
        keepInside();
    }
"""),
    ("""        mag_db: v => {
            const lo = v.length ? Math.min(...v, 0) : -24, hi = v.length ? Math.max(...v, 0) : 6;
            const top = 6 * Math.ceil((hi + 1) / 6), bottom = Math.max(-120, 6 * Math.floor((lo - 1) / 6));
            return {lo: Math.min(bottom, top - 12), hi: top};
        },
""", """        mag_db: v => {
            const lo = v.length ? Math.min(...v, 0) : -20, hi = v.length ? Math.max(...v, 0) : 10;
            const top = 10 * Math.ceil((hi + 1) / 10), bottom = Math.max(-120, 10 * Math.floor((lo - 1) / 10));
            return {lo: Math.min(bottom, top - 20), hi: top};
        },
"""),
    ("""        for (const t of linTicks(r, 5)) Pl.gridY(Y(t.v), t.label);
""", """        for (const t of linTicks(r, key === "mag_db" ? 4 : 3)) Pl.gridY(Y(t.v), t.label);
"""),
    ("""        dlg.style.left = Math.round(Math.max(8, Math.min(left, W - w - 8))) + "px";
        dlg.style.top = Math.round(Math.max(8, Math.min(r ? r.top : 8, H - h - 8))) + "px";
    }
""", """        dlg.style.left = Math.round(Math.max(8, Math.min(left, W - w - 8))) + "px";
        dlg.style.top = Math.round(Math.max(8, Math.min(r ? r.top : 8, H - h - 8))) + "px";
    }

    // A dialog that has grown past the bottom of the window (blocks added) moves up, as far as the window's top.
    function keepInside() {
        if (!dlg.open) return;
        const r = dlg.getBoundingClientRect(), H = window.innerHeight || 800;
        if (r.bottom > H - 8) dlg.style.top = Math.round(Math.max(8, H - r.height - 8)) + "px";
    }
"""),
])

edit("frontend/web/style.css", [
    ("""dialog.gf-dialog {
    width: 580px;
    max-height: calc(100vh - 16px);
    overflow-y: auto;
    box-sizing: border-box;
}
""", """dialog.gf-dialog {
    width: 580px;
    max-height: calc(100vh - 16px);
    overflow-y: auto;
    box-sizing: border-box;
}

/* Open, a column whose block list takes the height left and scrolls; the plots and the buttons stay in view. */
dialog.gf-dialog[open] {
    display: flex;
    flex-direction: column;
}

dialog.gf-dialog > * {
    flex: none;
}

dialog.gf-dialog > .gf-blocks {
    flex: 1 1 auto;
    min-height: 120px;
    overflow-y: auto;
}
"""),
    (""".gf-plot canvas {
    flex: none;
    height: 130px;
}
""", """.gf-plot canvas {
    flex: none;
    height: 110px;
}
"""),
])

edit("frontend/web/generator.html", [
    ('    <p class="small">Filter: <span id="d-filter" class="value">none</span> ',
     '    <p>Filter: <span id="d-filter" class="value">none</span> '),
    ('    <p class="small">Filter: <span id="t-filter" class="value">none</span> ',
     '    <p>Filter: <span id="t-filter" class="value">none</span> '),
])

edit("frontend/web/fra.html", [
    ('                <p class="small">Excitation filter: <span id="fra-gf-sum" class="value">none</span> ',
     '                <p>Excitation filter: <span id="fra-gf-sum" class="value">none</span> '),
])
