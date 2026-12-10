"""frontend/checks/generator_page_check.js after the inputs' straight lines (input_lines.py): the inputs' labels at the
left end of their lines, level with their rows; the blocks at one left edge whatever the number of inputs; one segment
per input line. Each old text must occur once; the file keeps its line ends; a part already applied is skipped.
Run from the repository root:  python input_lines_checks.py
"""
from pathlib import Path

CRLF, LF = "\r\n", "\n"
PATH = Path("frontend/checks/generator_page_check.js")

REPS = [
    ('const inLabels = () => dg().filter(e => e.className === "small bus-label" && /^In /.test(e.textContent));\n'
     'check("a bus label per input, In 1 left of In 2 (1 = yes)",\n'
     '      inLabels().map(e => e.textContent).join("|") === "In 1|In 2" &&\n'
     '      parseFloat(inLabels()[0].style.left) < parseFloat(inLabels()[1].style.left) ? 1 : 0, 1, 0);',
     'const inLabels = () => dg().filter(e => e.className === "small in-label" && /^In /.test(e.textContent));\n'
     'check("a label per input at the left edge, In 1 above In 2 (1 = yes)",\n'
     '      inLabels().map(e => e.textContent).join("|") === "In 1|In 2" &&\n'
     '      inLabels().every(e => e.style.left === "2px") &&\n'
     '      parseFloat(inLabels()[0].style.top) < parseFloat(inLabels()[1].style.top) ? 1 : 0, 1, 0);'),
    ('// the blocks start right of the input buses: input 2\'s bus at 12 + 40 px, then a gap of 16 px and 12 px\n'
     'check("the rows\' blocks moved right of the input buses (left edge in px, 12 + 40 + 16 + 12)",\n'
     '      parseFloat(rowBlocks()[0].style.left), 80, 0);',
     '// the blocks start right of the inputs\' labelled lines (G.inLeft)\n'
     'check("the rows\' blocks moved right of the inputs\' lines (left edge in px)",\n'
     '      parseFloat(rowBlocks()[0].style.left), 64, 0);'),
    ('// idle: 5 rows\' wires, 2 segments on each of the 2 output buses, and per input a bus down and a turn into its block\n'
     'check("idle wires with nothing playing: 5 rows + 2 x 2 output segments + 2 x 2 input segments",\n'
     '      svgLines().length, 5 + 4 + 4, 0);',
     '// idle: 5 rows\' wires, 2 segments on each of the 2 output buses, and per input one straight line into its block\n'
     'check("idle wires with nothing playing: 5 rows + 2 x 2 output segments + 2 input lines",\n'
     '      svgLines().length, 5 + 4 + 2, 0);'),
    ('// Input 1 plays on output 1: its input\'s bus and turn, its row\'s wire, and output 1\'s two segments\n'
     'check("Input 1 playing on output 1: wires in the accent colour (input 2 + row 1 + output 2)",\n'
     '      svgLines().filter(e => e.attrs.class === "wire live").length, 5, 0);',
     '// Input 1 plays on output 1: its input\'s line, its row\'s wire, and output 1\'s two segments\n'
     'check("Input 1 playing on output 1: wires in the accent colour (input 1 + row 1 + output 2)",\n'
     '      svgLines().filter(e => e.attrs.class === "wire live").length, 4, 0);'),
    ('check("an input stream of one channel: Input 1 only, and its bus alone (1 = yes)",',
     'check("an input stream of one channel: Input 1 only, and its line alone (1 = yes)",'),
    ('check("with one input bus the blocks start nearer the edge (px, 12 + 16 + 12)", parseFloat(rowBlocks()[0].style.left), 40, 0);',
     'check("with one input the blocks keep the same left edge (px)", parseFloat(rowBlocks()[0].style.left), 64, 0);'),
]


def main():
    raw = open(PATH, encoding="utf-8", newline="").read()
    crlf = CRLF in raw
    t = raw.replace(CRLF, LF)
    for old, new in REPS:
        if old not in t and new in t:
            continue
        n = t.count(old)
        if n != 1:
            raise SystemExit(f"found {n} times: {old[:70]!r}")
        t = t.replace(old, new)
    with open(PATH, "w", encoding="utf-8", newline="") as f:
        f.write(t.replace(LF, CRLF) if crlf else t)
    print("done:", PATH)


if __name__ == "__main__":
    main()
