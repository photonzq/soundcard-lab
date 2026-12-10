"""The Generator diagram's sum and level limit as the user chose: one compact strip that spans only the output buses
(from 16 px left of the first to 16 px right of the last), holding a circled sigma for the sum, a limiter symbol (a
box with the clipped transfer characteristic, the IEC 60617 way of drawing a limiter) and the clipped-sample count;
its right edge is fixed and it widens to the left if the count needs room. The words "Sum and level limit" move into
its tooltip and accessible name. Changes frontend/web/generator.js and style.css, both page checks, the contract's
description (interfaces.md Section 8.1) and the archive index.
Apply after input_lines_shorter.py. Each old text must occur once; files keep their line ends; a part already
applied is skipped.
Run from the repository root:  python sum_strip_symbols.py
"""
from pathlib import Path

CRLF, LF = "\r\n", "\n"

JS = [
    ("// their left, and below them a slim sum block; then the rows of blocks,",
     "// their left, and below them a narrow strip with the sum's and the limiter's symbols; then the rows of blocks,"),
    ("           sumW: 250, rowGap: 12, right: 12, inLine: 30, inLeft: 42};",
     "           sumGrow: 64, rowGap: 12, right: 12, inLine: 30, inLeft: 42};"),
    ("    const sumW = Math.max(lastBus - firstBus + 32, G.sumW);  // centred over the buses\n"
     "    const sumX = Math.round((firstBus + lastBus - sumW) / 2);\n"
     "    const W = Math.max(sumX + sumW, lastBus + 16) + G.right;\n",
     "    const sumRight = lastBus + 16;  // the sum strip's right edge; it spans the buses and widens to the left if its\n"
     "    const sumMinW = lastBus - firstBus + 32;  // count needs room\n"
     "    const W = sumRight + G.right;\n"),
    ("    return {y, addY: y.get(FRA_ROW) - G.addH, sumX, sumW, ySum: G.sumTop, yLast, W, H: y.get(FRA_ROW) + G.bh + 4,\n"
     "            lastBus};",
     "    return {y, addY: y.get(FRA_ROW) - G.addH, sumRight, sumMinW, ySum: G.sumTop, yLast, W,\n"
     "            H: y.get(FRA_ROW) + G.bh + 4, lastBus};"),
    ("    const sum = el(\"div\", \"block sum-block\", d);  // slim: its title and the clipped samples on one line\n"
     "    place(sum, geo.sumX, geo.ySum, geo.sumW, G.sumH);\n"
     "    el(\"span\", \"block-title\", sum).textContent = \"Sum and level limit\";\n"
     "    sumBox = sum;\n"
     "    sumLines = [el(\"span\", \"small sum-clipped\", sum)];\n"
     "    const out = el(\"div\", \"out-device\", d);  // the output device's name and format, left of the outputs' symbols\n"
     "    place(out, 0, 0, Math.max(geo.sumX - 12, 0), G.sumTop + G.sumH);",
     "    // the sum strip across the buses: a circled sigma for the sum, the limiter's symbol (a box with the clipped\n"
     "    // transfer characteristic) and the clipped samples; its right edge stays put and it widens to the left\n"
     "    const sum = el(\"div\", \"block sum-block\", d);\n"
     "    sum.style.top = geo.ySum + \"px\";\n"
     "    sum.style.height = G.sumH + \"px\";\n"
     "    sum.style.right = (geo.W - geo.sumRight) + \"px\";\n"
     "    sum.style.minWidth = geo.sumMinW + \"px\";\n"
     "    sum.setAttribute(\"aria-label\", \"Sum and level limit\");\n"
     "    const sigma = el(\"span\", \"sum-sign\", sum);\n"
     "    sigma.textContent = \"\\u03A3\";\n"
     "    sigma.title = \"Sum of the rows routed to each output\";\n"
     "    const lim = svgEl(\"svg\", {class: \"lim-sign\", width: 20, height: 14, viewBox: \"0 0 20 14\"}, sum);\n"
     "    svgEl(\"title\", {}, lim).textContent = \"Level limit on each output\";\n"
     "    svgEl(\"rect\", {x: 0.5, y: 0.5, width: 19, height: 13}, lim);\n"
     "    svgEl(\"polyline\", {points: \"3,10.5 7,10.5 13,3.5 17,3.5\"}, lim);\n"
     "    sumBox = sum;\n"
     "    sumLines = [el(\"span\", \"small sum-clipped\", sum)];\n"
     "    // the output device's name and format, left of the sum strip with room for it to widen by G.sumGrow\n"
     "    const out = el(\"div\", \"out-device\", d);\n"
     "    place(out, 0, 0, Math.max(geo.sumRight - geo.sumMinW - G.sumGrow - 12, 0), G.sumTop + G.sumH);"),
    ("        sumLines[0].textContent = `clipped ${clipped}`;\n",
     "        sumLines[0].textContent = String(clipped);\n"),
    ("        sumBox.title = `Clipped samples since the stream opened: ${clipped}; the level limit is set ` +\n"
     "            \"when the engine starts\";",
     "        sumBox.title = `Sum and level limit. Clipped samples since the stream opened: ${clipped}; the level limit ` +\n"
     "            \"is set when the engine starts\";"),
]

CSS = [
    ("/* The slim sum block at the top of the buses: its title and the clipped samples on one line. */\n"
     ".sum-block {\n    display: flex;\n    align-items: center;\n    justify-content: space-between;\n    gap: 8px;\n"
     "    padding-top: 0;\n    padding-bottom: 0;\n}\n"
     ".sum-block .block-title { white-space: nowrap; }\n"
     ".sum-clipped { white-space: nowrap; }\n",
     "/* The sum strip across the output buses: the sum's and the limiter's symbols and the clipped samples on one line;\n"
     "   positioned by its right edge, so that it widens to the left. */\n"
     ".sum-block {\n    display: flex;\n    align-items: center;\n    justify-content: center;\n    gap: 6px;\n"
     "    padding: 0 6px;\n    white-space: nowrap;\n}\n"
     ".sum-sign {  /* a circled sigma, the summing junction */\n    display: inline-flex;\n    align-items: center;\n"
     "    justify-content: center;\n    box-sizing: border-box;\n    width: 17px;\n    height: 17px;\n"
     "    border: 1px solid currentColor;\n    border-radius: 50%;\n    font-size: 11px;\n    line-height: 1;\n    flex: none;\n}\n"
     "/* a box with the clipped transfer characteristic, the limiter: in the strip's line, not placed like the wires' layer */\n"
     ".diagram .lim-sign { position: static; flex: none; }\n"
     ".lim-sign rect, .lim-sign polyline { fill: none; stroke: currentColor; stroke-width: 1; }\n"
     ".sum-clipped { white-space: nowrap; }\n"),
]

PAGE = [
    ("                     e.children[1].textContent === \"no output\") ? 1 : 0, 1, 0);",
     "                     e.children.some(k => /sum-clipped/.test(k.className) && k.textContent === \"no output\")) ?\n"
     "      1 : 0, 1, 0);"),
    ("check(\"the sum block's line reads the clipped samples (1 = 'clipped 0')\",\n"
     "      sumBlock.children[1].textContent.replace(/\\s+/g, \" \").trim() === \"clipped 0\" ? 1 : 0, 1, 0);",
     "check(\"the sum strip: a circled sigma, the limiter's symbol, the clipped samples (1 = sigma, svg, '0')\",\n"
     "      sumBlock.children[0].textContent === \"\\u03A3\" && sumBlock.children[1].tagName === \"SVG\" &&\n"
     "      sumBlock.children[2].textContent === \"0\" && sumBlock.attrs[\"aria-label\"] === \"Sum and level limit\" ? 1 : 0,\n"
     "      1, 0);\n"
     "// its right edge 16 px right of output 2's bus (busX(1) = 42 + 230 + 20 + 200 + 40 + 52 + 12 = 596), its least width\n"
     "// the two buses' spacing plus 2 x 16 px\n"
     "const diagramW = parseFloat(elements.diagram.style.width);\n"
     "check(\"the sum strip's right edge (px from the diagram's left)\", diagramW - parseFloat(sumBlock.style.right), 596 + 16, 0);\n"
     "check(\"the sum strip's least width (px)\", parseFloat(sumBlock.style.minWidth), 52 + 32, 0);"),
    ("      parseFloat(outDev.style.width) <= parseFloat(sumBlock.style.left) && outDev.children.length === 2 ? 1 : 0, 1, 0);",
     "      parseFloat(outDev.style.width) <= diagramW - parseFloat(sumBlock.style.right) - parseFloat(sumBlock.style.minWidth) &&\n"
     "      outDev.children.length === 2 ? 1 : 0, 1, 0);"),
]

RENDER = [
    ("        check(\"the output device's lines end left of the sum block\", top[\"devRight\"] <= top[\"sum\"][0],\n"
     "              f\"{top['devRight']:.0f} vs {top['sum'][0]:.0f}\")",
     "        check(\"the output device's lines end left of the sum block\", top[\"devRight\"] <= top[\"sum\"][0],\n"
     "              f\"{top['devRight']:.0f} vs {top['sum'][0]:.0f}\")\n"
     "        # The sum strip spans only the buses: 16 px past the first and the last, its count being short.\n"
     "        edge = max(abs(top[\"sum\"][0] - (top[\"buses\"][0] - 16)),\n"
     "                   abs(top[\"sum\"][0] + top[\"sum\"][2] - (top[\"buses\"][-1] + 16))) if top[\"buses\"] else 99\n"
     "        check(\"the sum strip spans only the buses, 16 px past the first and the last (largest offset, px)\",\n"
     "              edge <= 1.0, f\"{edge:.2f}, strip {top['sum'][0]:.0f}+{top['sum'][2]:.0f}\")"),
]

CONTRACT = [
    ("- **Sum and output.** Above the first row the buses pass through a slim block for the sum and the level limit, one\n"
     "  line that shows the output stream's `clipped_samples`, to their outputs' symbols;",
     "- **Sum and output.** Above the first row the buses pass through a narrow strip that spans only the buses: a\n"
     "  circled Σ for the sum, a limiter's symbol (a box with the clipped transfer characteristic, as IEC 60617 draws a\n"
     "  limiter) and the output stream's `clipped_samples`, with \"Sum and level limit\" in its tooltip; it widens to the\n"
     "  left if the count needs room. Above it are the outputs' symbols;"),
]

INDEX = [
    ("| `frontend_edits/layout_polish.py` |",
     "| `frontend_edits/sum_strip_symbols.py` | The Generator diagram's sum and level limit as one compact strip across the output buses only: a circled sigma, a limiter symbol (a box with the clipped transfer characteristic) and the clipped count, widening to the left; both page checks, the contract's Section 8.1 and this row. Apply after `input_lines_shorter.py`; run from the repository root. | Historical |\n"
     "| `frontend_edits/layout_polish.py` |"),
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
    apply(Path("frontend/web/generator.js"), JS)
    apply(Path("frontend/web/style.css"), CSS)
    apply(Path("frontend/checks/generator_page_check.js"), PAGE)
    apply(Path("frontend/checks/generator_render_check.py"), RENDER)
    apply(Path("notes/framework/interfaces.md"), CONTRACT)
    apply(Path("notes/framework/scripts_archive/README.md"), INDEX)


if __name__ == "__main__":
    main()
