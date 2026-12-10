"""The Generator page's diagram, as the user asked: the outputs at the top as speaker symbols with their numbers, a slim
"Sum and level limit" block between them and the routing tick boxes, the buses running up from the rows through it,
the inputs as microphone symbols with their numbers at the left end of their lines, and the output device's name and
format in the strip at the top left instead of a block at the bottom (frontend/web/generator.js and style.css).
Apply after input_lines.py. Each old text must occur once; files keep their line ends; a part already applied is
skipped.
Run from the repository root:  python io_symbols_top_sum.py
"""
from pathlib import Path

CRLF, LF = "\r\n", "\n"
WEB = Path("frontend/web")

JS = [
    # geometry constants: the outputs' symbols, the slim sum block, then the rows
    ("// Geometry of the diagram in CSS pixels: an input's row fed by a line from the left edge, labelled at its left end;\n"
     "// rows of blocks, each with its filter box to its right; a bus per output channel to their right running down through the sum block\n"
     "// to the output device; and the Add button's row between the last row and the excitation's.",
     "// Geometry of the diagram in CSS pixels: at the top the outputs' symbols, with the output device's name and format to\n"
     "// their left, and below them a slim sum block; then the rows of blocks, each with its filter box to its right and fed,\n"
     "// for an input's row, by a line from the input's symbol at the left edge; a bus per output channel to their right\n"
     "// running up from the rows through the sum block to its output; and the Add button's row above the excitation's."),
    ("const G = {head: 26, row: 62, bw: 230, bh: 54, fgap: 20, fw: 200, gap: 40, bus: 52, addH: 40, sumGap: 22, sumH: 62,\n"
     "           outGap: 24, outH: 64, right: 12, inLine: 34, inLeft: 64};",
     "const G = {row: 62, bw: 230, bh: 54, fgap: 20, fw: 200, gap: 40, bus: 52, addH: 40, symH: 22, sumTop: 28, sumH: 26,\n"
     "           sumW: 250, rowGap: 12, right: 12, inLine: 34, inLeft: 64};\n"
     "G.head = G.sumTop + G.sumH + G.rowGap;  // the first row's top\n"
     "const SPEAKER = \"\\uE767\", MICROPHONE = \"\\uE720\";  // glyphs of the Windows icon font, as in the header"),
    ("let svg = null, sumLines = null, outLines = null, geo = null;",
     "let svg = null, sumBox = null, sumLines = null, outLines = null, geo = null;"),
    # the slim sum block centred over the buses, 250 px at least so that its title and a long count fit on one line;
    # over one or two buses it reaches left over the filter boxes' column, above the first row
    ("    const sumX = FX + G.fw + G.gap - 16;\n"
     "    const lastBus = C > 0 ? busX(C - 1) : sumX;\n"
     "    const sumW = Math.max(lastBus + 16 - sumX, 180);\n"
     "    const ySum = y.get(FRA_ROW) + G.bh + G.sumGap;\n"
     "    const yOut = ySum + G.sumH + G.outGap;\n"
     "    const W = sumX + sumW + G.right;\n"
     "    return {y, addY: y.get(FRA_ROW) - G.addH, sumX, sumW, ySum, yOut, W, H: yOut + G.outH + 4, lastBus};",
     "    const firstBus = C > 0 ? busX(0) : FX + G.fw + G.gap + 12;\n"
     "    const lastBus = C > 0 ? busX(C - 1) : firstBus;\n"
     "    const sumW = Math.max(lastBus - firstBus + 32, G.sumW);  // centred over the buses\n"
     "    const sumX = Math.round((firstBus + lastBus - sumW) / 2);\n"
     "    const W = Math.max(sumX + sumW, lastBus + 16) + G.right;\n"
     "    const yLast = y.get(FRA_ROW) + G.bh / 2;  // the buses end at the lowest row's wire\n"
     "    return {y, addY: y.get(FRA_ROW) - G.addH, sumX, sumW, ySum: G.sumTop, yLast, W, H: y.get(FRA_ROW) + G.bh + 4,\n"
     "            lastBus};"),
    # the outputs' and the inputs' symbols
    ("    for (let j = 0; j < C; j++) {\n"
     "        const s = el(\"span\", \"small bus-label\", d);\n"
     "        s.textContent = `Out ${j + 1}`;\n"
     "        s.style.left = busX(j) + \"px\";\n"
     "        s.style.top = \"2px\";\n"
     "    }",
     "    for (let j = 0; j < C; j++) {  // each output's symbol at the top of its bus\n"
     "        const s = el(\"span\", \"small bus-label io-symbol\", d);\n"
     "        el(\"span\", \"io-glyph\", s).textContent = SPEAKER;\n"
     "        s.append(String(j + 1));\n"
     "        s.title = `Output ${j + 1}`;\n"
     "        s.setAttribute(\"aria-label\", s.title);\n"
     "        s.style.left = busX(j) + \"px\";\n"
     "        s.style.top = \"0px\";\n"
     "    }"),
    ("    for (const i of list) {  // each input's line, labelled at its left end, level with its row",
     "    for (const i of list) {  // each input's symbol at the left end of its line, level with its row"),
    ("        const s = el(\"span\", \"small in-label\", d);\n"
     "        s.textContent = `In ${c + 1}`;\n"
     "        s.style.left = \"2px\";\n"
     "        s.style.top = (midY(i) - 8) + \"px\";",
     "        const s = el(\"span\", \"small in-label io-symbol\", d);\n"
     "        el(\"span\", \"io-glyph\", s).textContent = MICROPHONE;\n"
     "        s.append(String(c + 1));\n"
     "        s.title = `Input ${c + 1}`;\n"
     "        s.setAttribute(\"aria-label\", s.title);\n"
     "        s.style.left = \"2px\";\n"
     "        s.style.top = (midY(i) - 9) + \"px\";"),
    # the slim sum block at the top and the output device's lines in the top-left strip
    ("    const sum = el(\"div\", \"block\", d);\n"
     "    place(sum, geo.sumX, geo.ySum, geo.sumW, G.sumH);\n"
     "    el(\"div\", \"block-title\", sum).textContent = \"Sum and level limit\";\n"
     "    sumLines = [el(\"div\", \"small block-text\", sum), el(\"div\", \"small block-text\", sum)];\n"
     "    const out = el(\"div\", \"block\", d);\n"
     "    place(out, 0, geo.yOut, geo.W - G.right, G.outH);\n"
     "    el(\"div\", \"block-title\", out).textContent = \"Output device\";\n"
     "    outLines = [el(\"div\", \"small block-text\", out), el(\"div\", \"small block-text\", out)];",
     "    const sum = el(\"div\", \"block sum-block\", d);  // slim: its title and the clipped samples on one line\n"
     "    place(sum, geo.sumX, geo.ySum, geo.sumW, G.sumH);\n"
     "    el(\"span\", \"block-title\", sum).textContent = \"Sum and level limit\";\n"
     "    sumBox = sum;\n"
     "    sumLines = [el(\"span\", \"small sum-clipped\", sum)];\n"
     "    const out = el(\"div\", \"out-device\", d);  // the output device's name and format, left of the outputs' symbols\n"
     "    place(out, 0, 0, Math.max(geo.sumX - 12, 0), G.sumTop + G.sumH);\n"
     "    outLines = [el(\"div\", \"small block-text\", out), el(\"div\", \"small block-text\", out)];"),
    # the wires: the buses run up from their lowest playing row through the sum block to their outputs
    ("    const busTop = Array(C).fill(null);  // the topmost playing row on each bus",
     "    const busLow = Array(C).fill(null);  // the lowest playing row on each bus"),
    ("        for (let j = 0; j < C; j++) if (mask >> j & 1) { last = j; if (busTop[j] === null) busTop[j] = i; }",
     "        for (let j = 0; j < C; j++) if (mask >> j & 1) { last = j; busLow[j] = i; }"),
    ("        line(x, G.head - 6, x, geo.ySum, false);\n"
     "        line(x, geo.ySum + G.sumH, x, geo.yOut, false);\n"
     "        if (busTop[j] !== null) {\n"
     "            live.push([busX(j), midY(busTop[j]), busX(j), geo.ySum]);\n"
     "            live.push([busX(j), geo.ySum + G.sumH, busX(j), geo.yOut]);\n"
     "        }",
     "        line(x, G.symH, x, geo.ySum, false);\n"
     "        line(x, geo.ySum + G.sumH, x, geo.yLast, false);\n"
     "        if (busLow[j] !== null) {\n"
     "            live.push([busX(j), midY(busLow[j]), busX(j), geo.ySum + G.sumH]);\n"
     "            live.push([busX(j), geo.ySum, busX(j), G.symH]);\n"
     "        }"),
    # the sum block's line and tooltip; the output device's lines are unchanged
    ("        sumLines[0].innerHTML = `Clipped samples: ${fnum(clipped, 9, 0, false)}`;\n"
     "        sumLines[0].className = \"small block-text\" + (clipped > 0 ? \" status-warning\" : \"\");\n"
     "        sumLines[1].textContent = \"Limit: set at engine start\";  // fits the narrower sum block",
     "        sumLines[0].textContent = `clipped ${clipped}`;\n"
     "        sumLines[0].className = \"small sum-clipped\" + (clipped > 0 ? \" status-warning\" : \"\");\n"
     "        sumBox.title = `Clipped samples since the stream opened: ${clipped}; the level limit is set ` +\n"
     "            \"when the engine starts\";"),
    ("        sumLines[0].textContent = \"No output stream\";\n"
     "        sumLines[0].className = \"small block-text\";\n"
     "        sumLines[1].textContent = \"\";",
     "        sumLines[0].textContent = \"no output\";\n"
     "        sumLines[0].className = \"small sum-clipped\";\n"
     "        sumBox.title = \"No output stream\";"),
]

CSS = [
    (".in-label {  /* an input's label at the left end of its line (generator.js) */\n    position: absolute;\n    line-height: 16px;\n}\n",
     ".in-label {  /* an input's symbol at the left end of its line (generator.js) */\n    position: absolute;\n    line-height: 18px;\n}\n"
     "/* The Generator diagram's inputs and outputs: a glyph of the Windows icon font (microphone, speaker) and the number. */\n"
     ".io-symbol { white-space: nowrap; }\n"
     ".io-glyph {\n    font-family: \"Segoe Fluent Icons\", \"Segoe MDL2 Assets\";\n    font-size: 15px;\n    vertical-align: -3px;\n"
     "    margin-right: 2px;\n}\n"
     "/* The slim sum block at the top of the buses: its title and the clipped samples on one line. */\n"
     ".sum-block {\n    display: flex;\n    align-items: center;\n    justify-content: space-between;\n    gap: 8px;\n"
     "    padding-top: 0;\n    padding-bottom: 0;\n}\n"
     ".sum-block .block-title { white-space: nowrap; }\n"
     ".sum-clipped { white-space: nowrap; }\n"
     "/* The output device's name and format in the strip at the top left of the diagram. */\n"
     ".out-device {\n    position: absolute;\n    overflow: hidden;\n}\n"
     ".out-device .block-text { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }\n"),
]


def apply(path, reps):
    raw = open(path, encoding="utf-8", newline="").read()
    crlf = CRLF in raw
    t = raw.replace(CRLF, LF)
    for old, new in reps:
        if old not in t and new in t:
            continue
        n = t.count(old)
        if n != 1:
            raise SystemExit(f"{path}: found {n} times: {old[:80]!r}")
        t = t.replace(old, new)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(t.replace(LF, CRLF) if crlf else t)
    print("done:", path)


def main():
    apply(WEB / "generator.js", JS)
    apply(WEB / "style.css", CSS)


if __name__ == "__main__":
    main()
