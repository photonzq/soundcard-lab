"""Adds the rows of fig_radio_routes.py and edit_plan_radio.py to the framework scripts' README, keeping its line
endings. Each anchor row must occur exactly once."""
import sys
from pathlib import Path

readme = Path(sys.argv[1])
raw = readme.read_bytes()
nl = "\r\n" if b"\r\n" in raw else "\n"
lines = raw.decode("utf-8").split(nl)

FIG_ROW = ("| `fig_radio_routes.py` | Section 39, radio reception below about 100 kHz (an idea for later): one flow "
           "diagram for each receive route (direct sampling, the route that fits the program; downconversion, for "
           "stations above the converter's band) with the layout check, and the printed numbers of Eqs. (120) to "
           "(123): the highest frequency and the lowest sample rate for each station, the intermediate frequency of "
           "a downconverter, the antenna capacitance that keeps a station above the input's corner, and the clock "
           "stability of a long coherent reception, checked against its source. | Figures 105 and 106, "
           "`framework_radio_*`; `../research_records/radio_routes_numbers_output.txt` |")
EDIT_ROW = ("| `edit_plan_radio.py` | `../framework_plan.md`: Section 39, radio reception below about 100 kHz, set aside "
            "for later (Eqs. 120 to 123, Figures 105 and 106, Table 79), and the references [R1] to [R10]; "
            "`readme_radio_rows.py` added this row and the figure script's (argument: this README). | "
            "Historical |")


def insert_after(prefix, row):
    hits = [i for i, s in enumerate(lines) if s.startswith(prefix)]
    if len(hits) != 1:
        raise SystemExit(f"{prefix!r}: {len(hits)} hits")
    if any(s.startswith(row[:30]) for s in lines):
        raise SystemExit(f"row {row[:30]!r} already present")
    lines.insert(hits[0] + 1, row)


insert_after("| `fig_package.py` |", FIG_ROW)
insert_after("| `edit_plan_feedback_hw.py` |", EDIT_ROW)
readme.write_bytes(nl.join(lines).encode("utf-8"))
print("two rows added;", "CRLF" if nl == "\r\n" else "LF")
