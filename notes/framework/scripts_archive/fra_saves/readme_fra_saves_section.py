"""The scripts archive's index: the rows of fra_saves/ (the FRA page's Save harm. and Save room beside Save) out of the
race fixes' table, where they had been appended, into a section of their own after it, with this script's row. Works
on the index's text wherever the two rows stand in that table. Run from the repository's root."""
import pathlib

NAMES = ("| `fra_saves/fra_saves_together.py` |", "| `fra_saves/render_fra_saves.py` |")
NEXT = "\n## The built-in devices' formats (`device_formats/`, plan Section 16, after Table 19)\n"
HEAD = ("## The FRA page's Save harm. and Save room beside Save (`fra_saves/`, interfaces.md Sections 13.3 and 13.4)\n\n"
        "| Script | What it did | Status |\n|---|---|---|\n")
OWN = ("| `fra_saves/readme_fra_saves_section.py` | These rows moved out of the race fixes' table into this section. Run "
       "from the repository root. | Historical |\n")


def regroup(text):
    if "fra_saves/readme_fra_saves_section.py" in text:
        raise SystemExit("the section is there already")
    lines = text.split("\n")
    rows = [l for l in lines if l.startswith(NAMES)]
    if len(rows) != 2 or text.count(NEXT) != 1:
        raise SystemExit("the rows or the next section's heading not found as expected")
    rows.sort(key=lambda l: NAMES.index(next(n for n in NAMES if l.startswith(n))))
    text = "\n".join(l for l in lines if not l.startswith(NAMES))
    block = "\n" + HEAD + "\n".join(rows) + "\n" + OWN
    return text.replace(NEXT, block + NEXT)


if __name__ == "__main__":
    p = pathlib.Path("notes/framework/scripts_archive/README.md")
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    t = regroup(raw.decode("utf-8").replace("\r\n", "\n"))
    p.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print("fra_saves rows in a section of their own")
