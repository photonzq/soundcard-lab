"""The Generator diagram's sum strip without frames around its symbols, as the user asked: a plain sigma for the sum
(no circle) and the limiter's clipped transfer characteristic as a bare curve (no box), in frontend/web/generator.js
and style.css; the page check's wording, the contract's Section 8.1 and the archive index follow.
Apply after sum_strip_symbols.py. Each old text must occur once; files keep their line ends; a part already applied
is skipped.
Run from the repository root:  python sum_strip_plain.py
"""
from pathlib import Path

CRLF, LF = "\r\n", "\n"

JS = [
    ("    // the sum strip across the buses: a circled sigma for the sum, the limiter's symbol (a box with the clipped\n"
     "    // transfer characteristic) and the clipped samples; its right edge stays put and it widens to the left",
     "    // the sum strip across the buses: a sigma for the sum, the limiter's clipped transfer characteristic and the\n"
     "    // clipped samples; its right edge stays put and it widens to the left"),
    ("    const lim = svgEl(\"svg\", {class: \"lim-sign\", width: 20, height: 14, viewBox: \"0 0 20 14\"}, sum);\n"
     "    svgEl(\"title\", {}, lim).textContent = \"Level limit on each output\";\n"
     "    svgEl(\"rect\", {x: 0.5, y: 0.5, width: 19, height: 13}, lim);\n"
     "    svgEl(\"polyline\", {points: \"3,10.5 7,10.5 13,3.5 17,3.5\"}, lim);",
     "    const lim = svgEl(\"svg\", {class: \"lim-sign\", width: 16, height: 12, viewBox: \"0 0 16 12\"}, sum);\n"
     "    svgEl(\"title\", {}, lim).textContent = \"Level limit on each output\";\n"
     "    svgEl(\"polyline\", {points: \"1,10 5,10 11,2 15,2\"}, lim);  // flat, linear, flat: the clipped characteristic"),
]

CSS = [
    (".sum-sign {  /* a circled sigma, the summing junction */\n    display: inline-flex;\n    align-items: center;\n"
     "    justify-content: center;\n    box-sizing: border-box;\n    width: 17px;\n    height: 17px;\n"
     "    border: 1px solid currentColor;\n    border-radius: 50%;\n    font-size: 11px;\n    line-height: 1;\n    flex: none;\n}\n"
     "/* a box with the clipped transfer characteristic, the limiter: in the strip's line, not placed like the wires' layer */\n"
     ".diagram .lim-sign { position: static; flex: none; }\n"
     ".lim-sign rect, .lim-sign polyline { fill: none; stroke: currentColor; stroke-width: 1; }\n",
     ".sum-sign {  /* the sum's sigma */\n    font-size: 15px;\n    line-height: 1;\n    flex: none;\n}\n"
     "/* the limiter's clipped transfer characteristic: in the strip's line, not placed like the wires' layer */\n"
     ".diagram .lim-sign { position: static; flex: none; }\n"
     ".lim-sign polyline { fill: none; stroke: currentColor; stroke-width: 1.5; stroke-linejoin: round; }\n"),
]

PAGE = [
    ("check(\"the sum strip: a circled sigma, the limiter's symbol, the clipped samples (1 = sigma, svg, '0')\",",
     "check(\"the sum strip: a sigma, the limiter's curve, the clipped samples (1 = sigma, svg, '0')\","),
]

CONTRACT = [
    ("  circled Σ for the sum, a limiter's symbol (a box with the clipped transfer characteristic, as IEC 60617 draws a\n"
     "  limiter) and the output stream's `clipped_samples`,",
     "  Σ for the sum, the limiter's clipped transfer characteristic as a bare curve (flat, rising, flat; IEC 60617 draws\n"
     "  it in a box) and the output stream's `clipped_samples`,"),
]

INDEX = [
    ("| `frontend_edits/layout_polish.py` |",
     "| `frontend_edits/sum_strip_plain.py` | The sum strip's symbols without frames: a plain sigma and the limiter's clipped characteristic as a bare curve; the page check's wording, the contract's Section 8.1 and this row. Apply after `sum_strip_symbols.py`; run from the repository root. | Historical |\n"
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
    apply(Path("notes/framework/interfaces.md"), CONTRACT)
    apply(Path("notes/framework/scripts_archive/README.md"), INDEX)


if __name__ == "__main__":
    main()
