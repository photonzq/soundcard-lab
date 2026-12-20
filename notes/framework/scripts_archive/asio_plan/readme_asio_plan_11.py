"""Adds the archive README's rows for the slip test through ASIO: in the section of `e2x2_rate/`, the comparison, the
numbers, the figure, the note's Section 12 and its insertion, and the records folder `windows_asio/`, with a sentence
in `slip_playback_first.py`'s row on the Windows records it now reads; in the section of the ASIO plan, the trial's
levels, plan Section 110.18, its insertion and edits, and these rows. Refuses unless every anchor occurs exactly once.
Keeps the README's line endings.

    python readme_asio_plan_11.py"""
import sys
from pathlib import Path

README = Path(__file__).resolve().parents[1] / "README.md"

E2X2_ANCHOR = "| `../research_records/e2x2_link/slip_test/windows/` |"
E2X2_ROWS = "\n".join([
    "| `e2x2_rate/slip_asio_compare.py` | The slip test's openings through ASIO under Windows against the openings of "
    "500 s under Linux without and with the playback-first flag and the openings of 100 s through WASAPI's shared mode "
    "(`../e2x2_frame_drops.md`, Section 12.3), with `slip_playback_first.py`'s reading of each opening and run, "
    "imported: Fisher's exact test of the share that slipped, against the Windows run over the first 100 s only, and the "
    "conditional binomial test of the rate (the note's Eq. 17). Arguments: `ASIO=FILE BASE500=FILE FLAG=FILE "
    "WINDOWS=FILE[,FILE...]`, `--json OUT`. | `../research_records/e2x2_link/slip_test/windows_asio/compare.txt` and "
    "`compare.json` |",
    "| `e2x2_rate/slip_asio_numbers.py` | The numbers of the note's Section 12: each event's zero run in packets and "
    "milliseconds, the silences' lengths modulo the tone's period against the steps after them (Eq. 33), the chance of "
    "the coincidences in time (Eq. 34), the capture-path events' rate against Linux's and WASAPI's, and the playback "
    "slips alone against the openings of 500 s. Argument: the results file. | "
    "`../research_records/e2x2_link/slip_test/windows_asio/numbers.txt` |",
    "| `e2x2_rate/fig_slip_asio.py` | Figure 16 of `../e2x2_frame_drops.md`, Section 12.3: the share of the openings "
    "that had slipped by each time, through ASIO, under Linux without and with the flag, and through WASAPI's shared mode "
    "over its 100 s, with `fig_slip_playback_first.py`'s reading, style and palette imported. Arguments: the four "
    "results files (the Windows ones joined by commas) and `slip_asio_compare.py`'s JSON. | "
    "`../figures/framework_e2x2_slip_asio.png` |",
    "| `e2x2_rate/section12_asio.md` | The text of the note's Section 12 (the slip test through ASIO under Windows), as "
    "inserted. | Note |",
    "| `e2x2_rate/insert_section12_asio.py` | Inserts the note's Section 12 before its references, with pointers in the "
    "introduction, the summary and Section 10.7, refusing unless the note's highest section, equation, table and figure "
    "are 11, 32, 26 and 15. | Historical |",
    "| `../research_records/e2x2_link/slip_test/windows_asio/` | The slip test's ten openings of 500 s through ASIO "
    "under Windows (`../e2x2_frame_drops.md`, Section 12): `slip_results_asio_256.jsonl` as run with "
    "`loopback_slip_test.py --asio \"TOPPING Pro USB Audio Device\" --asio-size 256 --rate 192000 --outputs 1,2,3 "
    "--inputs 1,2,3 --openings 10 --seconds 500`, the test's log `run_asio_256.log` without its status lines, "
    "`event_paths.txt` from `slip_event_paths.py --all`, `compare.txt` and `compare.json` from `slip_asio_compare.py`, "
    "and `numbers.txt` from `slip_asio_numbers.py`. | Data |",
])

PLAYBACK_FIRST_OLD = "Arguments: `FLAG=FILE BASE500=FILE BASE1200=FILE`, `--json OUT`. |"
PLAYBACK_FIRST_NEW = ("Arguments: `FLAG=FILE BASE500=FILE BASE1200=FILE`, `--json OUT`. It reads Windows records as well, "
                      "whose kernel field is empty, for `slip_asio_compare.py`, which imports it. |")

ASIO_ANCHOR = "| `asio_plan/readme_asio_plan_10.py` | These rows. | Historical |"
ASIO_ROWS = "\n".join([
    "| `asio_plan/slip_asio_trial_levels.py` | Prints what one opening of the slip test on the ASIO engine recorded: the "
    "devices and rates, where the recording began, the frames lost in reading, the driver and its buffer size, and per "
    "channel the tone's level, events and runs of exact zeros, with the engine's counters (the trial of plan Section "
    "110.18). Arguments: the results file and a line number. | Current |",
    "| `asio_plan/section110_18.md` | The text of plan Section 110.18 (the engine runs both streams on one ASIO driver "
    "with `--asio`, the slip test's `--asio`, and what its ten openings of 500 s showed), as inserted. | Plan |",
    "| `asio_plan/section110_18_edits.py` | The one-off edits around it: the draft's results paragraph filled in, and "
    "the insertion's guard moved to the plan's highest numbers after another session's Section 111.15. | Historical |",
    "| `asio_plan/insert_section110_18.py` | Inserts Section 110.18 before Section 111 without numbered items, refusing "
    "unless the plan's highest section, equation, table and figure are 111, 466, 285 and 357. | Historical |",
    "| `asio_plan/readme_asio_plan_11.py` | These rows. | Historical |",
])


def main():
    raw = README.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    for anchor in (E2X2_ANCHOR, PLAYBACK_FIRST_OLD, ASIO_ANCHOR):
        if text.count(anchor) != 1:
            sys.exit(f"an anchor occurs {text.count(anchor)} times: nothing written\n{anchor[:80]}")
    # the e2x2_rate rows after the whole row of the Windows records folder
    start = text.index(E2X2_ANCHOR)
    end = text.index("\n", start)
    text = text[:end] + "\n" + E2X2_ROWS + text[end:]
    text = text.replace(PLAYBACK_FIRST_OLD, PLAYBACK_FIRST_NEW)
    text = text.replace(ASIO_ANCHOR, ASIO_ANCHOR + "\n" + ASIO_ROWS)
    README.write_bytes(text.replace("\n", nl).encode("utf-8"))
    print("README: rows for the slip test through ASIO added")


if __name__ == "__main__":
    main()
