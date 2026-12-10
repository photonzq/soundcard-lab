"""The Generator page's checks for its diagram's new top (io_symbols_top_sum.py): the inputs and outputs as symbols with
their numbers, the slim sum block between the outputs' symbols and the rows, and the output device's lines at the top
left (frontend/checks/generator_page_check.js and generator_render_check.py).
Each old text must occur once; files keep their line ends; a part already applied is skipped.
Run from the repository root:  python io_symbols_checks.py
"""
from pathlib import Path

CRLF, LF = "\r\n", "\n"
CHECKS = Path("frontend/checks")

PAGE = [
    ("// Live: the wires of rows 3 and 5, and on each bus a segment from its topmost playing row to the sum and one from the\n"
     "// sum to the output device: 2 + 2 x 2.",
     "// Live: the wires of rows 3 and 5, and on each bus a segment from its lowest playing row up to the sum block and one\n"
     "// from the sum block up to the output's symbol: 2 + 2 x 2."),
    ("const inLabels = () => dg().filter(e => e.className === \"small in-label\" && /^In /.test(e.textContent));\n"
     "check(\"a label per input at the left edge, In 1 above In 2 (1 = yes)\",\n"
     "      inLabels().map(e => e.textContent).join(\"|\") === \"In 1|In 2\" &&",
     "const inLabels = () => dg().filter(e => e.className.split(\" \").includes(\"in-label\"));\n"
     "check(\"a microphone symbol and number per input at the left edge, input 1 above input 2 (1 = yes)\",\n"
     "      inLabels().map(e => e.title + \":\" + e.textContent).join(\"|\") === \"Input 1:\\uE7201|Input 2:\\uE7202\" &&"),
    ("const outBlock = dg().find(e => e.className === \"block\" && (e.children || []).some(k => k.textContent === \"Output device\"));\n"
     "check(\"the output device still spans from the left edge (px)\", parseFloat(outBlock.style.left), 0, 0);",
     "const outSyms = dg().filter(e => e.className.split(\" \").includes(\"bus-label\"));\n"
     "check(\"a speaker symbol and number per output at the top of its bus (1 = yes)\",\n"
     "      outSyms.map(e => e.title + \":\" + e.textContent).join(\"|\") === \"Output 1:\\uE7671|Output 2:\\uE7672\" &&\n"
     "      outSyms.every(e => e.style.top === \"0px\") ? 1 : 0, 1, 0);\n"
     "const sumBlock = dg().find(e => e.className === \"block sum-block\");\n"
     "check(\"the slim sum block between the outputs' symbols and the first row (1 = yes)\",\n"
     "      sumBlock && parseFloat(sumBlock.style.top) + parseFloat(sumBlock.style.height) <\n"
     "      parseFloat(rowBlocks()[0].style.top) && parseFloat(sumBlock.style.top) > 0 ? 1 : 0, 1, 0);\n"
     "check(\"the sum block's line reads the clipped samples (1 = 'clipped 0')\",\n"
     "      sumBlock.children[1].textContent.replace(/\\s+/g, \" \").trim() === \"clipped 0\" ? 1 : 0, 1, 0);\n"
     "const outDev = dg().find(e => e.className === \"out-device\");\n"
     "check(\"the output device's name and format in the strip at the top left (1 = yes)\",\n"
     "      outDev && outDev.style.left === \"0px\" && outDev.style.top === \"0px\" &&\n"
     "      parseFloat(outDev.style.width) <= parseFloat(sumBlock.style.left) && outDev.children.length === 2 ? 1 : 0, 1, 0);\n"
     "check(\"no block at the bottom for the output device (count)\",\n"
     "      dg().filter(e => (e.children || []).some(k => k.textContent === \"Output device\")).length, 0, 0);"),
    # with no output stream the slim sum block reads "no output" and its tooltip says why
    ("check(\"no output stream: the sum block says so (1 = yes)\",\n"
     "      all2.some(e => e.textContent === \"No output stream\") ? 1 : 0, 1, 0);",
     "check(\"no output stream: the sum block says so (1 = 'no output', tooltip 'No output stream')\",\n"
     "      all2.some(e => e.className === \"block sum-block\" && e.title === \"No output stream\" &&\n"
     "                     e.children[1].textContent === \"no output\") ? 1 : 0, 1, 0);"),
    # the first row now starts below the outputs' symbols and the sum block: 28 + 26 + 12 = 66 px
    ("check(\"Add sits between the last row and the excitation's (top px: 26 + 62)\",\n"
     "      parseFloat(elements[\"row-add-box\"].style.top), 26 + 62, 0);",
     "check(\"Add sits between the last row and the excitation's (top px: first row at 66, + 62)\",\n"
     "      parseFloat(elements[\"row-add-box\"].style.top), 66 + 62, 0);"),
    ("check(\"Add moved below the new row (top px: 26 + 3 x 62)\", parseFloat(elements[\"row-add-box\"].style.top), 26 + 3 * 62, 0);",
     "check(\"Add moved below the new row (top px: 66 + 3 x 62)\", parseFloat(elements[\"row-add-box\"].style.top), 66 + 3 * 62, 0);"),
    ("      inLabels().map(e => e.textContent).join(\"|\") === \"In 1\" ? 1 : 0, 1, 0);",
     "      inLabels().map(e => e.title).join(\"|\") === \"Input 1\" ? 1 : 0, 1, 0);"),
]

RENDER = [
    ("        ins = await cdp.js(\"[...document.querySelectorAll('#diagram .in-label')].filter(e => /^In /.test(\"\n"
     "                           \"e.textContent)).map(e => e.getBoundingClientRect().right)\")",
     "        ins = await cdp.js(\"[...document.querySelectorAll('#diagram .in-label')].filter(e => /^Input /.test(\"\n"
     "                           \"e.title)).map(e => e.getBoundingClientRect().right)\")"),
    ("        check(\"two input labels, both left of the rows' blocks\",",
     "        check(\"two inputs' symbols, both left of the rows' blocks\","),
    ("        # sources 3 and 5 and input 1: three row wires, two segments on each output bus, and input 1's bus and turn\n"
     "        check(\"wires of what plays drawn in the accent colour (9 segments)\", live == 9, f\"{live}\")",
     "        # sources 3 and 5 and input 1: three row wires, two segments on each output bus, and input 1's line\n"
     "        check(\"wires of what plays drawn in the accent colour (8 segments)\", live == 8, f\"{live}\")\n"
     "        # The top: the outputs' symbols centred on their buses, above the slim sum block, which sits above the first\n"
     "        # row; the output device's lines left of the sum block.\n"
     "        top = await cdp.js(TOP)\n"
     "        off = max(abs(c - x) for c, x in zip(top[\"syms\"], top[\"buses\"])) if top[\"syms\"] else 99\n"
     "        check(\"two outputs' symbols, each centred on its bus (largest offset, px)\",\n"
     "              len(top[\"syms\"]) == 2 and off <= 1.5, f\"{len(top['syms'])} symbols, {off:.2f}\")\n"
     "        check(\"the symbols above the sum block, the sum block above the first row\",\n"
     "              top[\"symBottom\"] <= top[\"sum\"][1] and top[\"sum\"][1] + top[\"sum\"][3] < top[\"firstRow\"],\n"
     "              f\"symbols end {top['symBottom']:.0f}, sum {top['sum'][1]:.0f}+{top['sum'][3]:.0f}, \"\n"
     "              f\"row at {top['firstRow']:.0f}\")\n"
     "        check(\"the output device's lines end left of the sum block\", top[\"devRight\"] <= top[\"sum\"][0],\n"
     "              f\"{top['devRight']:.0f} vs {top['sum'][0]:.0f}\")"),
    ("async def run(args, out, received):",
     "# The diagram's top: the outputs' symbols' centres and bottom, the buses' x, the sum block, the first row and the\n"
     "# right edge of the output device's text.\n"
     "TOP = \"\"\"(function () {\n"
     "  const d = document.getElementById('diagram').getBoundingClientRect();\n"
     "  const rel = r => [r.left - d.left, r.top - d.top, r.width, r.height];\n"
     "  const syms = [...document.querySelectorAll('#diagram .bus-label')].map(e => e.getBoundingClientRect());\n"
     "  const buses = [...document.querySelectorAll('#diagram .junction')].slice(0, syms.length).map(b => {\n"
     "    const r = b.getBoundingClientRect(); return r.left + r.width / 2 - d.left; });\n"
     "  const sum = rel(document.querySelector('#diagram .sum-block').getBoundingClientRect());\n"
     "  const firstRow = Math.min(...[...document.querySelectorAll('#diagram .block-head')].map(e =>\n"
     "    e.parentNode.getBoundingClientRect().top - d.top));\n"
     "  const dev = [...document.querySelectorAll('#diagram .out-device .block-text')].map(e => {\n"
     "    const r = document.createRange(); r.selectNodeContents(e); return r.getBoundingClientRect().right - d.left; });\n"
     "  return {syms: syms.map(r => r.left + r.width / 2 - d.left), symBottom: Math.max(...syms.map(r => r.bottom - d.top)),\n"
     "          buses, sum, firstRow, devRight: Math.max(...dev, 0)};\n"
     "})()\"\"\"\n"
     "\n"
     "\n"
     "async def run(args, out, received):"),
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
    apply(CHECKS / "generator_page_check.js", PAGE)
    apply(CHECKS / "generator_render_check.py", RENDER)


if __name__ == "__main__":
    main()
