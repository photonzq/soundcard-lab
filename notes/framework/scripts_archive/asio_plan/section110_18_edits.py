"""The one-off edits around plan Section 110.18, as they ran: (1) the draft section110_18.md got its results paragraph
in place of the marker RESULTS_PARAGRAPH once the ten openings of 500 s were analysed; (2) insert_section110_18.py's
guard was moved from the plan's highest numbers (111, 464, 284, 355) to (111, 466, 285, 357) after another session's
Section 111.15 came first. Both refused unless their anchors occurred exactly once.

    python section110_18_edits.py 1|2"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

PARAGRAPH = (
    "**Ten openings of 500 s through ASIO: the frame drops remain, below the driver's callbacks.** With buffers of 256\n"
    "frames at 192 kHz, the slip test's ten openings of 500 s ran without a jump of the ASIO position, a gap, an underrun\n"
    "or a frame lost in reading, but five of them had an event that the test counts as a slip. Three were silences of 26\n"
    "to 41 packets in the playback, which lengthen the loop by their length as Linux's slips of two packets do; three were\n"
    "packets of zeros in the capture that shorten the loop by one packet, a kind that Linux showed once in all its runs.\n"
    "None came in the first minute. The drops therefore lie below the driver's callbacks, as `e2x2_frame_drops.md`,\n"
    "Section 10.7, expected, and that note's Section 12 analyses them (Table 27, Figure 16).")


def replace_once(path, pairs):
    s = path.read_text(encoding="utf-8")
    for a, b in pairs:
        if s.count(a) != 1:
            sys.exit(f"{path.name}: an anchor occurs {s.count(a)} times: nothing written")
        s = s.replace(a, b)
    path.write_text(s, encoding="utf-8", newline="\n")


def main():
    if sys.argv[1] == "1":
        replace_once(HERE / "section110_18.md", [("RESULTS_PARAGRAPH", PARAGRAPH)])
    else:
        replace_once(HERE / "insert_section110_18.py", [
            ("reading order. Refuses unless the plan's highest section, equation, table and figure are 111, 464, 284 and 355,\n",
             "reading order. Refuses unless the plan's highest section, equation, table and figure are 111, 466, 285 and 357\n"
             "(another session's Section 111.15 came first, with Eqs. 465 and 466, Table 285 and Figures 356 and 357),\n"),
            ("    if got != (111, 464, 284, 355):\n        sys.exit(f\"the plan's highest numbers are {got}, not (111, 464, 284, "
             "355): nothing written\")",
             "    if got != (111, 466, 285, 357):\n        sys.exit(f\"the plan's highest numbers are {got}, not (111, 466, 285, "
             "357): nothing written\")"),
        ])
    print("done")


if __name__ == "__main__":
    main()
