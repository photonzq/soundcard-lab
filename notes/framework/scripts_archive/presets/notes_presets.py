"""Inserts plan Section 86 (presets: the settings saved to a file and loaded back, for one tool or for all) from
section86.md at the end of framework_plan.md, after Section 85, and adds these scripts' rows under a heading of their
own at the end of scripts_archive/README.md. Both files keep their CRLF line ends. Refuses to run twice: it stops if
the plan already has a Section 86 or the README the heading.

Run:  python notes_presets.py REPOSITORY_ROOT
"""
import sys
from pathlib import Path

ROWS = """
## Presets: the settings saved to a file and loaded back (`presets/`, plan Section 86)

| Script | What it did | Status |
|---|---|---|
| `fig_presets.py` | Figures 216 to 224 of plan Section 86: where each tool keeps its settings (a chart from Table 194), what each tool's settings refer to in other tools, and one flow diagram for each way weighed: the gateway replaying the saved settings as page messages (good), each page loading its own tool (limited), the gateway writing its store (bad), the pages' part written into the browser's storage (good) or kept by the gateway (limited), presets exported and imported (good) or kept in the data folder (good). The diagrams pass `flow_style`'s layout check. Argument: figure names, all without one. | Plan |
| `presets/section86.md` | The text of plan Section 86, as inserted. | Plan |
| `presets/notes_presets.py` | Inserts plan Section 86 from `section86.md` and these rows. Argument: the repository root. | Historical |
"""


def main():
    root = Path(sys.argv[1])
    here = Path(__file__).resolve().parent
    plan = root / "notes" / "framework" / "framework_plan.md"
    readme = root / "notes" / "framework" / "scripts_archive" / "README.md"
    section = (here / "section86.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n")

    text = plan.read_bytes().decode("utf-8")
    if "\n## 86." in text:
        raise SystemExit("the plan already has a Section 86")
    if "\n## 85. " not in text:
        raise SystemExit("the plan has no Section 85 to follow")
    if not text.endswith("\r\n"):
        raise SystemExit("the plan does not end with CRLF")
    text += "\r\n" + section.replace("\n", "\r\n") + "\r\n"
    plan.write_bytes(text.encode("utf-8"))

    r = readme.read_bytes().decode("utf-8")
    heading = "## Presets: the settings saved to a file and loaded back"
    if heading in r:
        raise SystemExit("the README already has the presets heading")
    if not r.endswith("\r\n"):
        raise SystemExit("the README does not end with CRLF")
    r += ROWS.replace("\n", "\r\n")
    readme.write_bytes(r.encode("utf-8"))
    print("Section 86 inserted:", section.count("\n") + 1, "lines; README rows added")


if __name__ == "__main__":
    main()
