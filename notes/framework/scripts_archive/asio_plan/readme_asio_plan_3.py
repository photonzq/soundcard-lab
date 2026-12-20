"""Brings the archive README's section on the ASIO plan up to plan Section 110.11: its opening paragraph names the new
numbers and references, and rows follow for the new text, scripts and figure. Refuses unless each anchor occurs
exactly once. Keeps the README's line endings.

    python readme_asio_plan_3.py"""
import sys
from pathlib import Path

README = Path(__file__).resolve().parents[1] / "README.md"

OLD_INTRO = ("buffer controls: plan Section 110, Eqs. 446 to 448, Tables 267 to 272, Figures 344 to 347, references [L3] "
             "to [L5],\n[U27] and [U28]; Section 110.9 records the user's decisions D1 to D7 and Section 110.10 the "
             "reasons for running\nthe fast path in the callback (D8). Nothing is built. Run these from this folder.")
NEW_INTRO = ("buffer controls: plan Section 110, Eqs. 446 to 448, Tables 267 to 273, Figures 344 to 348, references [L3] "
             "to [L10],\n[U27], [U28], [W22] and [LX5] to [LX8]; Section 110.9 records the user's decisions D1 to D7, "
             "Section 110.10 the\nreasons for running the fast path in the callback (D8), and Section 110.11 what a "
             "short loop needs without ASIO\n(D9). Nothing is built. Run these from this folder.")
LAST_ROW = "| `asio_plan/readme_asio_plan_2.py` | These rows and the section's opening paragraph. | Historical |"
NEW_ROWS = "\n".join([
    "| `asio_plan/section110_11.md` | The text of plan Section 110.11 (a short loop without ASIO: WASAPI, ALSA, JACK "
    "and PipeWire, the portable libraries, wrapping ASIO drivers; decision D9), as inserted. | Plan |",
    "| `asio_plan/fig_duplex_thread.py` | Figure 348: option B of D9, a duplex thread serving the capture and render "
    "endpoints of one device, as a flow diagram with a verdict badge; the PDF goes to "
    "`../research_records/asio_plan/local/figures/`. | Current |",
    "| `asio_plan/layout_fix_duplex.py` | One-off, run from standard input: Figure 348's endpoint boxes narrowed and "
    "three labels moved off the borders. | Historical |",
    "| `asio_plan/insert_section110_11.py` | Appends Section 110.11 and inserts [W22], [L6] to [L10] and [LX5] to "
    "[LX8], refusing unless the plan's highest section, equation, table and figure are 110, 448, 272 and 347. "
    "| Historical |",
    "| `asio_plan/readme_asio_plan_3.py` | These rows and the section's opening paragraph again. | Historical |",
])


def main():
    raw = README.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    for anchor in (OLD_INTRO, LAST_ROW):
        if text.count(anchor) != 1:
            sys.exit(f"{anchor[:50]!r} occurs {text.count(anchor)} times: nothing written")
    text = text.replace(OLD_INTRO, NEW_INTRO).replace(LAST_ROW, LAST_ROW + "\n" + NEW_ROWS)
    README.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print("README: ASIO section brought up to Section 110.11")


if __name__ == "__main__":
    main()
