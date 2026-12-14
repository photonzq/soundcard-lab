"""The lock-in strip chart's Clear button the size of the other buttons in its heading, as the user asked ("the Clear
button is larger than others"): a button placed directly among a plot heading's scale controls (.plot-head .scales)
took the page's 14 px text and line height, 26 px tall against the 22 px of the scale and zoom buttons beside it; it now
takes their 12 px text and 16 px line (frontend/web/style.css), and the archive index's rows.
Each old text must occur once; files keep their line ends; a part whose new text is already there is skipped.
Run from the repository root:  python heading_button_size.py
"""
from pathlib import Path

CRLF, LF = "\r\n", "\n"

CSS = [
    (".scale button {\n    font-size: 12px;\n    line-height: 16px;\n    min-width: 24px;\n}\n",
     ".scale button {\n    font-size: 12px;\n    line-height: 16px;\n    min-width: 24px;\n}\n"
     "/* A button placed directly among the scale controls (the lock-in strip chart's Clear) is the size of the scale and\n"
     "   zoom buttons beside it, not the page's larger text. */\n"
     ".plot-head .scales > button {\n    font-size: 12px;\n    line-height: 16px;\n}\n"),
]

INDEX = [
    ("| `frontend_edits/layout_polish.py` |",
     "| `frontend_edits/heading_button_size.py` | A button directly among a plot heading's scale controls (the lock-in strip chart's Clear) takes the 12 px text and 16 px line of the scale and zoom buttons beside it (style.css). Run from the repository root. | Historical |\n"
     "| `frontend_edits/heading_buttons_shot.py` | The buttons of a page's plot headings measured (text, height, width, font size) and the page shot in a headless Edge, its files served as they are with no gateway or engine. Arguments: the repository root, the output folder, the page's name. | Reusable |\n"
     "| `frontend_edits/layout_polish.py` |"),
]


def apply(path, reps):
    raw = open(path, encoding="utf-8", newline="").read()
    crlf = CRLF in raw
    t = raw.replace(CRLF, LF)
    for old, new in reps:
        if new in t:  # already applied (a new text may contain its old one)
            continue
        n = t.count(old)
        if n != 1:
            raise SystemExit(f"{path}: found {n} times: {old[:80]!r}")
        t = t.replace(old, new)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(t.replace(LF, CRLF) if crlf else t)
    print("done:", path)


def main():
    apply(Path("frontend/web/style.css"), CSS)
    apply(Path("notes/framework/scripts_archive/README.md"), INDEX)


if __name__ == "__main__":
    main()
