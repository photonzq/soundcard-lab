"""A shared fixed layout for tables of values (style.css, table.fixed-values; interfaces.md, Section 9.4), used by the
Generator page's output readout table (ui_audit.md, LAY-6) and the stream counters tables of the main page's engine
panel and the Generator page (LAY-7): widths set by the page in characters of the monospaced font, values fitted to
their columns (fitText of plot.js). Run from the repository's root."""
from pathlib import Path


def patch(path, pairs):
    p = Path(path); raw = p.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for o, n in pairs:
        assert s.count(o) == 1, (path, o[:60]); s = s.replace(o, n)
    p.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", path)


patch("frontend/web/style.css", [
("""table.counters th.num {
    text-align: right;
}
""",
"""table.counters th.num {
    text-align: right;
}

/* A table of values in a fixed layout (interfaces.md, Section 9.4): the page gives its columns' widths in characters of
   the monospaced font, in which the numbers are drawn, each with a character of space; names and headings in the
   system font; the values fitted to their columns (fitText), a cell clipping as the last resort, its whole text shown
   on hover (Section 9.6). */
table.fixed-values {
    table-layout: fixed;
    font-family: var(--mono);
}
table.fixed-values td, table.fixed-values th {
    padding: 0 1ch 0 0;
}
table.fixed-values th, table.fixed-values td:not(.num) {
    font-family: var(--sans);
}
table.fixed-values td.num {
    white-space: nowrap;
    overflow: hidden;
}
"""),
])

patch("frontend/web/generator.html", [
('<table class="counters" id="out-table"></table>', '<table class="counters fixed-values" id="out-table"></table>'),
('<table class="counters" id="pv-table"></table>', '<table class="counters fixed-values" id="pv-table"></table>'),
])

patch("frontend/web/generator.js", [
("""        showIn($("out-table"), Object.keys(c).map(k =>
            `<tr><td>${k.replace(/_/g, " ")}</td><td class="num">${c[k]}</td></tr>`).join("") +
            `<tr><td>measured rate (Hz)</td><td class="num">${m.output.measured_rate_hz.toFixed(2)}</td></tr>`);""",
"""        // a fixed layout (interfaces.md, Section 9.4; ui_audit.md, LAY-7): the names take the room left, each count a
        // column of 12 characters and a character of space, a longer one fitted in it (fitText)
        showIn($("out-table"), `<colgroup><col><col style="width: 13ch"></colgroup>` + Object.keys(c).map(k =>
            `<tr><td>${k.replace(/_/g, " ")}</td><td class="num">${fitText(Number(c[k]), 0, 12)}</td></tr>`).join("") +
            `<tr><td>measured rate (Hz)</td><td class="num">${fitText(m.output.measured_rate_hz, 2, 12)}</td></tr>`);"""),
("""    const head = "<tr><th></th>" + cols.map((_, c) =>
        `<th class="num" style="color: var(${TRACES[c % TRACES.length]})">Output ${c + 1}</th>`).join("") + "</tr>";
    const row = (name, f) => `<tr><td>${name}</td>` + cols.map((x, c) => `<td class="num">${f(x, c)}</td>`).join("") +
        "</tr>";""",
"""    // a fixed layout (interfaces.md, Section 9.4; ui_audit.md, LAY-6): the names 16 characters wide, wrapped; a column
    // of 10 characters and a character of space per output, each value fitted to it (fitText, its full value on hover)
    $("pv-table").style.width = `${16 + 11 * n}ch`;
    const head = `<colgroup><col style="width: 16ch">` + cols.map(() => `<col style="width: 11ch">`).join("") +
        "</colgroup><tr><th></th>" + cols.map((_, c) =>
        `<th class="num" style="color: var(${TRACES[c % TRACES.length]})">Output ${c + 1}</th>`).join("") + "</tr>";
    const cell = (v, dec) => v === null || v === undefined || !Number.isFinite(Number(v)) ? "-" :
        fitText(Number(v), dec, 10);
    const row = (name, f) => `<tr><td>${name}</td>` + cols.map((x, c) => `<td class="num">${f(x, c)}</td>`).join("") +
        "</tr>";"""),
])

patch("frontend/web/app.js", [
("""        if (rows) e += `<table class="counters">${rows}</table>`;""",
 """        // a fixed layout (interfaces.md, Section 9.4; ui_audit.md, LAY-7): each count a column of 12 characters
        if (rows) e += `<table class="counters fixed-values"><colgroup><col><col style="width: 13ch"></colgroup>` +
            `${rows}</table>`;"""),
("""            .map(([k, v]) => `<tr><td>${k.replace(/_/g, " ")}</td><td class="num">${v}</td></tr>`).join("");""",
 """            .map(([k, v]) => `<tr><td>${k.replace(/_/g, " ")}</td><td class="num">${fitText(Number(v), 0, 12)}</td></tr>`)
            .join("");"""),
])
