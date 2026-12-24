"""Refills one bullet of a Markdown note to 120 characters: the bullet whose first line starts with the given text,
up to the next line that starts a bullet, a heading or a blank line; its continuation lines keep the bullet's indent.
Inline code and math are never broken (notes_pzfit_auto.wrap). The note keeps its own line endings.

Run:  python reflow_bullet.py NOTE.md "- **The lock-in history on disk**"
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pz_fit"))
from notes_pzfit_auto import wrap  # noqa: E402


def main():
    path, start = Path(sys.argv[1]), sys.argv[2]
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    lines = raw.replace("\r\n", "\n").split("\n")
    first = [i for i, l in enumerate(lines) if l.startswith(start)]
    if len(first) != 1:
        raise SystemExit(f"{len(first)} lines start with {start!r}: nothing changed")
    i = first[0]
    j = i + 1
    while j < len(lines) and lines[j].strip() and not lines[j].lstrip().startswith(("- ", "#")):
        j += 1
    indent = " " * (len(lines[i]) - len(lines[i].lstrip()))
    text = " ".join(l.strip() for l in lines[i:j])
    new = wrap(text[len("- "):] if text.startswith("- ") else text, indent + "- ", indent + "  ").split("\n")
    lines[i:j] = new
    out = "\n".join(lines)
    path.write_bytes((out.replace("\n", "\r\n") if crlf else out).encode("utf-8"))
    print(f"lines {i + 1} to {j}: {j - i} lines became {len(new)}")


if __name__ == "__main__":
    main()
