"""Inserts gain_stability.md, Section 8 (the second record with the room's temperature), from
gain_stability_section8.md before the note's References, and adds the archive's rows for the scripts of that section
and for two scripts of calibration_format/ that had been run without being kept. Refuses to run when Section 8 exists
or the rows are there.

    python note_section_8.py   (from this folder)
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE.parent
NOTE = ARCHIVE.parent / "gain_stability.md"

note = NOTE.read_bytes().decode("utf-8")
if "\n## 8. " in note:
    raise SystemExit("gain_stability.md already has a Section 8")
nl = "\r\n" if "\r\n" in note else "\n"
section = (HERE / "gain_stability_section8.md").read_text(encoding="utf-8").replace("\r\n", "\n")
for ln in section.split("\n"):
    if len(ln) > 120 and not ln.startswith(("|", "![")):
        raise SystemExit(f"line over 120 characters: {ln[:60]!r}")
anchor = nl + "## References" + nl
if note.count(anchor) != 1:
    raise SystemExit("the References heading was not found once")
note = note.replace(anchor, nl + section.rstrip("\n").replace("\n", nl) + nl + anchor)
NOTE.write_bytes(note.encode("utf-8"))
print("gain_stability.md: Section 8 inserted before the References")

ROWS = [
    "| `lockin_temperature.py` | The lock-in's levels and phases against a temperature log (`../gain_stability.md`, "
    "Section 8): the lock-in's means over the logger's interval, the temperature's moving average, the zero-lag "
    "correlation and slope, the fit of Eq. (18) (a straight drift plus the temperature through the first-order lag of "
    "Eq. 19) for every lag from 0 to 180 min, the lag with the smallest rms residual and the range of the coefficient, "
    "and the phase coefficients as a quadrature signal (Eq. 20). Reads any number of demodulators and a LogEt 5 THE "
    "report or a plain CSV of time and temperature; the clock from the lock-in file's name or `--end`; options "
    "`--suffix`, `--labels`, `--setup`, `--shift-s`, `--avg-min`, `--max-lag-min`. Without arguments it analyses the "
    "note's second record in `../research_records/lockin_stability/local/` (kept out of the repository). | "
    "Figures 6 to 8 of `../gain_stability.md` (`framework_lockin_temp_record_`, `_lag_`, `_xy_e2x2_temp`, PNG); the "
    "PDFs and the printed output `lockin_temperature_output_e2x2_temp.txt` in "
    "`../research_records/lockin_stability/local/` (out of git) |",
    "| `lockin_temperature/explore_minute_means.py` | The first look at the second record: minute means against the "
    "temperature, a plain shift as the lag, the ratio as $R_2/R_1$; kept as run. Arguments: the two records. | Printed |",
    "| `lockin_temperature/explore_lag_fit.py` | The second look: the drift plus lagged temperature on a coarse grid of "
    "lags, which `lockin_temperature.py` then took over; kept as run. Arguments: the two records. | Printed |",
    "| `lockin_temperature/patch_mask_labels.py` | First change to `lockin_temperature.py`: the model drawn only where "
    "the lock-in has means, ASCII printed text, shorter x labels in the X-Y figure. | Historical |",
    "| `lockin_temperature/patch_lag_figure_and_outputs.py` | Second change to `lockin_temperature.py`: the lag figure "
    "(Figure 7), and the PDFs and printed output moved to the git-ignored `local/` folder. | Historical |",
    "| `lockin_temperature/window_step.py` | The change of each lock-in quantity and of the temperature between two "
    "clock-time windows: the warming at 19:00 and the shared step at 20:20 of Sections 8.2 and 8.5. Arguments: "
    "optionally the two records, then two windows `HH:MM-HH:MM`. | Printed |",
    "| `lockin_temperature/gain_stability_section8.md` | The text of `../gain_stability.md`, Section 8, as inserted. | "
    "Note |",
    "| `lockin_temperature/fix_section8_numbers.py` | Corrected that text against the logger's table before the "
    "insertion. | Historical |",
    "| `lockin_temperature/note_section_8.py` | Inserts Section 8 before the note's References and adds these rows. | "
    "Historical |",
    "| `calibration_format/patch_checker_loader_rules.py` | The change to `check_calibration_files.py` after a second "
    "reading of the gateway's loaders (integer channels, numeric text, values read as 0, six more self-test cases); "
    "run once and then written back here. | Historical |",
    "| `calibration_format/example_set_raw_impedance.py` | The raw impedances of the example set quoted in "
    "`../calibration_file_format.md`, Section 3.6 (its Eq. 3). | Printed |",
]
readme = ARCHIVE / "README.md"
text = readme.read_bytes().decode("utf-8")
if "`lockin_temperature.py`" in text:
    raise SystemExit("README.md: the rows are there already")
rnl = "\r\n" if text.endswith("\r\n") else "\n"
if not text.endswith(rnl):
    text += rnl
readme.write_bytes((text + rnl.join(ROWS) + rnl).encode("utf-8"))
print(f"README.md: {len(ROWS)} rows added")
