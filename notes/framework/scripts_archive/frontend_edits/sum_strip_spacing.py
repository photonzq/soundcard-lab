"""The Generator diagram's sum strip respaced, as the user asked: more room after the sigma (12 px) and the limiter's
curve close to the clipped count (3 px), in place of one 6 px gap between all three (frontend/web/style.css), and
this script's row in the archive index.
Apply after sum_strip_plain.py. Each old text must occur once; files keep their line ends; a part already applied
is skipped.
Run from the repository root:  python sum_strip_spacing.py
"""
from pathlib import Path

CRLF, LF = "\r\n", "\n"

CSS = [
    ("    justify-content: center;\n    gap: 6px;\n    padding: 0 6px;\n    white-space: nowrap;\n}\n"
     ".sum-sign {  /* the sum's sigma */\n    font-size: 15px;\n",
     "    justify-content: center;\n    padding: 0 6px;\n    white-space: nowrap;\n}\n"
     ".sum-sign {  /* the sum's sigma, set apart from the limiter's curve and its count */\n    font-size: 15px;\n"
     "    margin-right: 12px;\n"),
    (".diagram .lim-sign { position: static; flex: none; }\n",
     ".diagram .lim-sign { position: static; flex: none; margin-right: 3px; }  /* close to the clipped count */\n"),
]

INDEX = [
    ("| `frontend_edits/layout_polish.py` |",
     "| `frontend_edits/sum_strip_spacing.py` | The sum strip respaced: 12 px after the sigma, 3 px between the limiter's curve and the clipped count; and this row. Apply after `sum_strip_plain.py`; run from the repository root. | Historical |\n"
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
    apply(Path("frontend/web/style.css"), CSS)
    apply(Path("notes/framework/scripts_archive/README.md"), INDEX)


if __name__ == "__main__":
    main()
