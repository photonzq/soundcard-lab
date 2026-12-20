"""Brings the archive README's section on the ASIO plan up to plan Sections 110.9 and 110.10: its opening paragraph
names the new numbers, and rows follow for the new text, scripts and figure. Refuses unless each anchor occurs exactly
once. Keeps the README's line endings.

    python readme_asio_plan_2.py"""
import sys
from pathlib import Path

README = Path(__file__).resolve().parents[1] / "README.md"

OLD_INTRO = ("buffer controls: plan Section 110, Eqs. 446 and 447, Tables 267 to 270, Figures 344 to 346, references [L3] "
             "to [L5],\n[U27] and [U28]. Nothing is built. Run these from this folder.")
NEW_INTRO = ("buffer controls: plan Section 110, Eqs. 446 to 448, Tables 267 to 272, Figures 344 to 347, references [L3] "
             "to [L5],\n[U27] and [U28]; Section 110.9 records the user's decisions D1 to D7 and Section 110.10 the "
             "reasons for running\nthe fast path in the callback (D8). Nothing is built. Run these from this folder.")
LAST_ROW = "| `asio_plan/readme_asio_plan.py` | This section. | Historical |"
NEW_ROWS = "\n".join([
    "| `asio_plan/section110_9_10.md` | The text of plan Sections 110.9 (the decisions D1 to D7) and 110.10 (where the "
    "fast path runs), as inserted. | Plan |",
    "| `asio_plan/fast_path_numbers.py` | The numbers of Section 110.10: the loop's delay of Eq. (448) and the "
    "crossover of Eq. (42) for $N$ of 64, 256 and 2048 at 192 kHz with the fast path in the callback and in a thread "
    "fed by it (Table 272), and the counts of the one-period mean's and a gap's work. Prints only. | Current |",
    "| `asio_plan/fig_fast_path_timing.py` | Figure 347: the loop's timing with the fast path in the callback and in a "
    "thread fed by the callback, with a verdict badge and no numbers; the PDF goes to "
    "`../research_records/asio_plan/local/figures/`. | Current |",
    "| `asio_plan/layout_fix_timing.py` | One-off, run twice from standard input: Figure 347's time axis moved below "
    "the latency labels and the late thread's arrow rerouted. | Historical |",
    "| `asio_plan/insert_section110_9_10.py` | Appends Sections 110.9 and 110.10 and makes Sections 38.4, 110.3 "
    "(step 7) and 110.6 and Table 269's first phase agree with them, refusing unless the plan's highest section, "
    "equation, table and figure are 110, 447, 270 and 346. | Historical |",
    "| `asio_plan/readme_asio_plan_2.py` | These rows and the section's opening paragraph. | Historical |",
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
    print("README: ASIO section brought up to Sections 110.9 and 110.10")


if __name__ == "__main__":
    main()
