"""Points the other notes to calibration_file_format.md and indexes its scripts: a sentence in interfaces.md,
Section 13.1 (the fixture calibration sets) and a paragraph after Section 22.3 (the calibration file); impedance_plan.md,
item 10.6, which said that the set's format lacked a written specification; the rows of this folder's scripts in
scripts_archive/README.md. Each passage must be found exactly once, in the line ends the file uses there (the notes mix
CRLF and LF), and every new line is kept within 120 characters.

    python notes_calibration_format.py <repository root>
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
FW = ROOT / "notes" / "framework"


def replace_once(path, old_lines, new_lines):
    """Replace the lines old_lines (joined by the file's own line end at that place) by new_lines."""
    data = path.read_bytes().decode("utf-8")
    hits = [(nl, data.count(nl.join(old_lines))) for nl in ("\r\n", "\n")]
    found = [(nl, n) for nl, n in hits if n]
    if len(found) != 1 or found[0][1] != 1:
        raise SystemExit(f"{path.name}: passage found {hits} times, expected once: {old_lines[0][:60]!r}")
    nl = found[0][0]
    for ln in new_lines:
        if len(ln) > 120:
            raise SystemExit(f"{path.name}: line over 120 characters: {ln!r}")
    data = data.replace(nl.join(old_lines), nl.join(new_lines))
    path.write_bytes(data.encode("utf-8"))
    print(f"{path.name}: replaced {len(old_lines)} lines by {len(new_lines)} ({'CRLF' if nl == chr(13) + chr(10) else 'LF'})")


# interfaces.md, Section 13.1: the fixture calibration sets
replace_once(FW / "interfaces.md", [
    "  letters, digits, spaces, dots, dashes and underscores, up to 60 characters.",
    "- **Routes.** `GET /impedance` (the page), `/impedance/result.csv` (the corrected sweep with every quantity of Eq. 27,",
], [
    "  letters, digits, spaces, dots, dashes and underscores, up to 60 characters. `calibration_file_format.md`, Section 3,",
    "  specifies the format, version 1, field by field: the units and types, what Load, Import and Save do with each field,",
    "  and the rules for a later version.",
    "- **Routes.** `GET /impedance` (the page), `/impedance/result.csv` (the corrected sweep with every quantity of Eq. 27,",
])

# interfaces.md, Section 22.3: the calibration file
replace_once(FW / "interfaces.md", [
    "`GET /calibration/{part}.csv` (`outputs`, `inputs`, `spl`, `curve-<channel>`) and `GET /calibration/file/{name}.json`",
    "download them.",
    "",
    "### 22.4 The gateway's messages",
], [
    "`GET /calibration/{part}.csv` (`outputs`, `inputs`, `spl`, `curve-<channel>`) and `GET /calibration/file/{name}.json`",
    "download them.",
    "",
    "`calibration_file_format.md`, Section 4, specifies the file, `scm-calibration-1`, field by field: the units and types,",
    "the curve's `sensitivity_dbfs`, `sens_factor_db` and `fs`, which the list above leaves out, how the gateway reads each",
    "field and what it keeps on Save, and the rules for a later version.",
    "",
    "### 22.4 The gateway's messages",
])

# impedance_plan.md, item 10.6
replace_once(FW / "impedance_plan.md", [
    "   `interfaces.md`, Section 13.1) is already the export and import format, and the gateway already refuses a file of a",
    "   newer version. What it lacks is a written specification: the units and types of each field (frequencies in Hz, the",
    "   measured ratio $H$ as real and imaginary parts, times in seconds since 1970), which fields are required, and how a",
    "   later version may extend it. Whether the sets should stay in one place when the data folder changes is open as well.",
], [
    "   `interfaces.md`, Section 13.1) is already the export and import format. `calibration_file_format.md` now specifies",
    "   it as built, together with the Calibration page's file: the units and types of each field (frequencies in Hz, the",
    "   measured ratio $H$ as real and imaginary parts, times in seconds since 1970), how Load, Import and Save read and",
    "   write it (Load refuses a newer version, while Import checks only the format and keeps the file), and how a later",
    "   version may extend it. Whether the sets should stay in one place when the data folder changes is open as well.",
])

# scripts_archive/README.md: this folder's rows, after the last row
ROWS = [
    "| `calibration_format/make_examples.py` | The two example files of `../calibration_file_format.md`, written as the "
    "gateway writes them: a fixture calibration set shortened from the gateway check's reference data "
    "(`gateway/checks/data/impedance_service.json`, event 12, 3 of 21 frequencies), and a calibration file built with "
    "`frontend/scm_client/calibration.py` from made-up readings (an output's and an input's factor from a multimeter, a "
    "microphone input with its offset from the sensitivity and a six-point curve with its equaliser at 48 kHz); plain "
    "checks of the two factors and the offset against their equations. Run from this folder. | "
    "`../research_records/calibration_format/example_impedance_set.json`, `example_calibration.json` |",
    "| `calibration_format/check_calibration_files.py` | Checks files of either calibration format against "
    "`../calibration_file_format.md` as the gateway reads them, printing each error (refused, stopped or misread) and "
    "warning (read, but not as the program writes it) with its reason. Without arguments: the two examples and every set "
    "and calibration file in the gateway checks' reference data; `--self-test`: 21 broken copies of the examples, each "
    "with the errors and warnings it must give. Arguments: the files. | Printed |",
    "| `calibration_format/render_examples_compact.py` | The two examples with each list on one line, as quoted in "
    "Sections 3.6 and 4.6 of the document. Argument: `../research_records/calibration_format`. | Printed |",
    "| `calibration_format/check_doc_examples.py` | That the two JSON blocks quoted in the document equal the example "
    "files. Argument: the document's folder (`..`). | Printed |",
    "| `calibration_format/renumber_equations.py` | Put the document's equations into reading order after the example's "
    "equation was added (its Eq. 11 became Eq. 3, Eqs. 3 to 10 became 4 to 11). The run that wrote the note used two "
    "passes, which moved the first number of the two ranges twice; those were set right by hand and the script now "
    "uses one pass. | Historical |",
    "| `calibration_format/apply_wording_fixes.py` | Corrections to the document's first draft after a second reading of "
    "the gateway's code. Argument: the document. | Historical |",
    "| `calibration_format/notes_calibration_format.py` | Points `../interfaces.md` (Sections 13.1 and 22.3) and "
    "`../impedance_plan.md` (item 10.6) to the document and adds these rows. Argument: the repository root. | Historical |",
]
readme = FW / "scripts_archive" / "README.md"
text = readme.read_bytes().decode("utf-8")
if "`calibration_format/make_examples.py`" in text:
    raise SystemExit("README.md: the rows are there already")
nl = "\r\n" if text.endswith("\r\n") else "\n"
if not text.endswith(nl):
    text += nl
text += nl.join(ROWS) + nl
readme.write_bytes(text.encode("utf-8"))
print(f"README.md: {len(ROWS)} rows added")
