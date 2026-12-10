"""The Generator page's inputs: in place of a bus from the top of the diagram that turns at a right angle into each
input's row, a straight line from the left edge into the row, labelled "In 1", "In 2" at its left end
(frontend/web/generator.js and style.css). Each old text must occur once; files keep their line ends; a part
already applied is skipped.
Run from the repository root:  python input_lines.py
"""
from pathlib import Path

CRLF, LF = "\r\n", "\n"
WEB = Path("frontend/web")

EDITS = {
    WEB / "generator.js": [
        ("// Geometry of the diagram in CSS pixels: a bus per input channel at the left, down to its input's row; rows of blocks,\n"
         "// each with its filter box to its right;",
         "// Geometry of the diagram in CSS pixels: an input's row fed by a line from the left edge, labelled at its left end;\n"
         "// rows of blocks, each with its filter box to its right;"),
        ("outGap: 24, outH: 64, right: 12, inBus: 40, inGap: 16};",
         "outGap: 24, outH: 64, right: 12, inLine: 34, inLeft: 64};"),
        ("const inBusX = c => 12 + c * G.inBus;  // the bus of input c\n", ""),
        ("// The rows' places from the list shown: one below the other, the Add button's row above the excitation's; the blocks\n"
         "// move right by the input buses' width when inputs' rows are shown.",
         "// The rows' places from the list shown: one below the other, the Add button's row above the excitation's; the blocks\n"
         "// move right to leave room for the inputs' labelled lines when inputs' rows are shown."),
        ("    X0 = nIn ? inBusX(Math.max(...list.map(inputOf))) + G.inGap + 12 : 0;",
         "    X0 = nIn ? G.inLeft : 0;"),
        ("    for (const i of list) {  // each input's bus, labelled at the top like the outputs'\n"
         "        const c = inputOf(i);\n"
         "        if (c < 0) continue;\n"
         "        const s = el(\"span\", \"small bus-label\", d);\n"
         "        s.textContent = `In ${c + 1}`;\n"
         "        s.style.left = inBusX(c) + \"px\";\n"
         "        s.style.top = \"2px\";\n"
         "    }",
         "    for (const i of list) {  // each input's line, labelled at its left end, level with its row\n"
         "        const c = inputOf(i);\n"
         "        if (c < 0) continue;\n"
         "        const s = el(\"span\", \"small in-label\", d);\n"
         "        s.textContent = `In ${c + 1}`;\n"
         "        s.style.left = \"2px\";\n"
         "        s.style.top = (midY(i) - 8) + \"px\";\n"
         "    }"),
        ("        if (c >= 0) {  // an input's bus runs down from its label and turns into its row's block\n"
         "            const x = inBusX(c) + 0.5;\n"
         "            line(x, G.head - 6, x, y, false);\n"
         "            line(x, y, X0, y, false);\n"
         "            if (plays(i)) live.push([inBusX(c), G.head - 6, inBusX(c), midY(i)], [inBusX(c), midY(i), X0, midY(i)]);\n"
         "        }",
         "        if (c >= 0) {  // an input's line runs from its label straight into its row's block\n"
         "            line(G.inLine, y, X0, y, false);\n"
         "            if (plays(i)) live.push([G.inLine, midY(i), X0, midY(i)]);\n"
         "        }"),
    ],
    WEB / "style.css": [
        (".bus-label {\n    position: absolute;\n    transform: translateX(-50%);\n}\n",
         ".bus-label {\n    position: absolute;\n    transform: translateX(-50%);\n}\n"
         ".in-label {  /* an input's label at the left end of its line (generator.js) */\n    position: absolute;\n    line-height: 16px;\n}\n"),
    ],
}


def main():
    for path, reps in EDITS.items():
        raw = open(path, encoding="utf-8", newline="").read()
        crlf = CRLF in raw
        t = raw.replace(CRLF, LF)
        for old, new in reps:
            if old not in t and (not new or new in t):  # applied already
                continue
            n = t.count(old)
            if n != 1:
                raise SystemExit(f"{path}: found {n} times: {old[:70]!r}")
            t = t.replace(old, new)
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(t.replace(LF, CRLF) if crlf else t)
        print("done:", path)


if __name__ == "__main__":
    main()
