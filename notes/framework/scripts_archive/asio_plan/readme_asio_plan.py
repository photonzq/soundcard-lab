"""Appends the archive README's section for plan Section 110 (ASIO in the engine): this folder's files. Refuses if the
section exists already. Keeps the README's line endings.

    python readme_asio_plan.py"""
import sys
from pathlib import Path

README = Path(__file__).resolve().parent.parent / "README.md"
HEADING = "## ASIO in the engine (`asio_plan/`, plan Section 110)"
SECTION = HEADING + """

The plan for an ASIO stream in the engine under the ASIO SDK's GPLv3 licence, with the Settings dialog's driver and
buffer controls: plan Section 110, Eqs. 446 and 447, Tables 267 to 270, Figures 344 to 346, references [L3] to [L5],
[U27] and [U28]. Nothing is built. Run these from this folder.

| Script | What it did | Status |
|---|---|---|
| `asio_plan/section110.md` | The text of plan Section 110, as inserted. | Plan |
| `asio_plan/fig_asio_plan.py` | Figures 344 to 346: the ASIO stream's structure, its states, and the Settings dialog's flow, as flow diagrams with a verdict badge; the PDFs go to `../research_records/asio_plan/local/figures/`. | Current |
| `asio_plan/layout_fix_fig.py` | One-off: wider gaps and shorter labels in the three diagrams after the first renders. | Historical |
| `asio_plan/insert_section110.py` | Inserts Section 110 at the plan's end and its references, refusing unless the plan's highest section, equation, table and figure are 109, 445, 266 and 343. | Historical |
| `asio_plan/readme_asio_plan.py` | This section. | Historical |
"""


def main():
    raw = README.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if HEADING in text:
        sys.exit("the section exists already: nothing written")
    text = text.rstrip("\n") + "\n\n" + SECTION
    README.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print("section written")


if __name__ == "__main__":
    main()
