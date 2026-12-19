"""The archive's rows for the scripts of the modulation's build (scripts_archive/README.md, the section "Modulation in
the generator", after the row of commit_section100_11.py), and splitter/README.md's row for splitter_check.py, which
now also checks the Generator page's separator across the page. Run with the merge of the build's code into main, before
plan Section 105 goes in (notes_modulation_built.py, which waits for Section 104); the numbers it names, Table 245 and
Figure 306, are Section 105's (renumbered by commit_renumber_section105.py).

Each edit must find its anchor exactly once, and a row already there stops the script; line endings are kept.

Run:  python archive_rows_modulation.py <repository root>
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[4]

ROWS = (
    "| `modulation/integrator_coefficients.py` | Writes `engine/src/gen_mod_coeffs.h`: the 32 taps of the symmetric FIR "
    "after the running sum, fitted by least squares to $2\\sin(\\omega/2)/\\omega$ from 0 to $0.30\\,f_s$; prints its "
    "largest error up to 0.10, 0.20, 0.30 and 0.40 fs and its delay, 15 frames (plan Section 105, Table 245). Argument: "
    "the repository root. | Current |\n"
    "| `modulation/update_gen_messages.py` | Maintains `gateway/checks/data/gen_messages.json` for the state's "
    "`generator.modulation` and `modulation_messages`. Argument: the repository root. | Historical |\n"
    "| `modulation/update_preview_reference.py` | Maintains `gateway/checks/data/preview_messages.json` and "
    "`preview_monitor.json` for the preview's `gen_part` and spans up to 10 s. Argument: the repository root. | "
    "Historical |\n"
    "| `modulation/notes_modulation_interfaces.py` | `interfaces.md`: Section 42 and the modulation's entries in Sections "
    "5, 8, 8.1, 8.10 and 9.5; `preset_file_format.md`, Section 7.4's `modulation`. Argument: the repository root. | "
    "Historical |\n"
    "| `modulation/rename_to_section105.py` | Every citation of the as-built text in the build's code comments, checks, "
    "pages, `interfaces.md` and these scripts changed from Section 100.12 to Section 105; the text's file renamed to "
    "`section105.md`. Argument: the repository root. | Historical |\n"
    "| `modulation/merge_history_section104.py` | The merge of main's plan Section 104 (the preview's scope history with a "
    "slack of a quarter of its length) into the build's branch: main's history taken, `history_reserve` kept on its "
    "layout, `monitor_close` emptying the history whole, `check_history` testing `w` within `room`. Argument: the "
    "repository root. | Historical |\n"
    "| `modulation/archive_rows_modulation.py` | These rows, and `splitter/README.md`'s row for `splitter_check.py`. "
    "Argument: the repository root. | Historical |\n"
    "| `modulation/section105.md` | The text of plan Section 105, its equation, table and figure numbers as "
    "placeholders (first written as Section 100.12, moved to the plan's end so that the numbers run in reading order). "
    "| Plan |\n"
    "| `modulation/notes_modulation_built.py` | Appends plan Section 105 at the plan's end after Section 104 with the next "
    "free numbers, and a sentence at the end of Section 100.11 that points to it; corrects the integrator's delay to "
    "$L/2 - 1$ frames in Sections 100.10 and 100.11, Tables 237 and 238, `modulation_design_numbers.py` and its output; "
    "the cost of a harmonic in Section 100.5; names code 88 in Section 100.9; copies Figure 306's picture. `python "
    "notes_modulation_built.py <root> --figure <png> [--also <another plan>] [--eq-from N] [--table-from N] "
    "[--figure-from N] [--allow-gap]` | Plan |\n"
)


def edit(path, fn):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    text = fn(raw.replace("\r\n", "\n"))
    path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print("written", path.name)


def readme(text):
    anchor = "| `modulation/commit_section100_11.py` |"
    if text.count(anchor) != 1:
        raise SystemExit("README: the row of commit_section100_11.py not found once")
    if "| `modulation/integrator_coefficients.py` |" in text:
        raise SystemExit("README: the rows are there already")
    k = text.find(anchor)
    end = text.find("\n", k) + 1
    return text[:end] + ROWS + text[end:]


def splitter(text):
    old = "| `splitter_check.py` | Checks the movable separators on five pages:"
    if text.count(old) != 1:
        raise SystemExit("splitter README: the row of splitter_check.py not found once")
    return text.replace(old, "| `splitter_check.py` | Checks the movable separators on five pages, and the Generator "
                             "page's separator across the page (framework_plan.md, Section 105):")


def main():
    arch = ROOT / "notes" / "framework" / "scripts_archive"
    edit(arch / "README.md", readme)
    edit(arch / "splitter" / "README.md", splitter)


if __name__ == "__main__":
    main()
