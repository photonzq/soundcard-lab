"""The notes of the triggered averages: plan Section 52 and interfaces Section 31 (from section52.md and
section31_interfaces.md beside this script), inserted before each note's References; the HP comparison's row on time
averaging; and the archive index's rows for this folder.

Each step is skipped when its text is in place already: a second run changes nothing. The files keep their line ends.

Usage: python notes_triggered_average.py <repository root>
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

HP_OLD = ("| Spectrum | Time (vector) averaging of triggered records, overload reject, preview and accept | 35670A (DS15 pp. 2–3) "
          "| Partly | Clipped FFT frames can be left out of the spectrum average and counted (Section 51.2); no vector "
          "averaging of triggered time records or preview and accept |")
HP_NEW = ("| Spectrum | Time (vector) averaging of triggered records, overload reject, preview and accept | 35670A (DS15 pp. 2–3) "
          "| Partly | The scope's triggered average of time records and the spectrum's vector average of triggered frames "
          "(Section 52), clipped FFT frames left out and counted (Section 51.2); no preview and accept of single records |")

ROWS = """| `triggered_average/engine_vector_spectrum.py` | The spectrum's vector average in the Welch average: `WelchConfig.vector`, the complex accumulator and the rotation of each frame by its fraction of a frame from the trigger (`welch_set_shift`). | Historical |
| `triggered_average/engine_scope_average_wiring.py` | Results layout 5 with slot 9 (`scope_average`, kind 10), `ScopeResultInfo` at byte 152, `RESF_AVERAGED`; the live processor's fields and functions; the host's slot size. | Historical |
| `triggered_average/engine_live_average.py` | The scope's average in `live.cpp`: the trigger queue, records copied, resampled and added, the average published in slots 0 and 9, Single with a count, the triggered spectrum's shift. | Historical |
| `triggered_average/engine_commands_average.py` | Code 48 `SCOPE_AVERAGE` and bit 18 of code 33 in the engine executable; slot 9 attached after a reopen. | Historical |
| `triggered_average/gateway_average.py` | The gateway's `scope_average` state and message, code 48, the readout's count, the measurements and the scope CSV from slot 9, and the spectrum's `vector`. | Historical |
| `triggered_average/reference_vector_key.py` | The reference data of `main_check` and `files_check` with the spectrum's new `vector` key (maintained, not frozen). Argument: `gateway/checks/data`. | Reference data |
| `triggered_average/page_average.py` | The main page: the Scope panel's Averaging, its buttons and heading count, the spectrum's vector modes, both bubbles. Argument: `frontend/web`. | Historical |
| `triggered_average/fig_triggered_average.py` | Figures 144 to 146 of plan Section 52: the chosen and rejected designs (flow diagrams, layout check) and the alignment's gain, Eqs. (206) and (207), with the values printed. | `framework_tavg_*` |
| `triggered_average/render_triggered_average.py` | Screenshots of the main page with the scope's average and the spectrum's vector average running, the tone through the air (reuses `ui_audit_render/render_active.py`); stops its own Edge. | Table 103 |
| `triggered_average/notes_triggered_average.py` | Inserts plan Section 52 and interfaces Section 31 from the two markdown files beside it, the HP comparison's row and these rows. | Historical |
| `triggered_average/section52.md`, `section31_interfaces.md` | The text of plan Section 52 and interfaces Section 31, as inserted. | Plan, interfaces |
| `engine_diagnostics/triggered_average_checks.cpp` | The checks of plan Section 52: the interpolation, the scope's average, the vector spectrum, and both through the live processor on a synthetic stream (28 checks). | Table 103 |
"""


def edit_text(path, fn):
    raw = path.read_text(encoding="utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    new = fn(s)
    if new != s:
        path.write_text(new.replace("\n", "\r\n") if crlf else new, encoding="utf-8", newline="")
        print(f"{path.name}: edited")
    else:
        print(f"{path.name}: already edited")


def insert_before_references(section_file, marker):
    text = (HERE / section_file).read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n") + "\n\n"

    def fn(s):
        if marker in s:
            return s
        assert s.count("\n## References\n") == 1
        return s.replace("\n## References\n", "\n" + text + "## References\n")
    return fn


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    notes = Path(sys.argv[1]) / "notes/framework"
    edit_text(notes / "framework_plan.md",
              insert_before_references("section52.md", "## 52. Triggered averaging of the scope and the spectrum"))
    edit_text(notes / "interfaces.md",
              insert_before_references("section31_interfaces.md", "## 31. The scope's triggered average"))

    def hp(s):
        if HP_NEW in s:
            return s
        assert s.count(HP_OLD) == 1
        return s.replace(HP_OLD, HP_NEW)
    edit_text(notes / "hp_dsa_comparison.md", hp)

    def readme(s):
        if "`triggered_average/engine_vector_spectrum.py`" in s:
            return s
        anchor = s.index("| `low_hanging/fig_low_hanging.py`")
        end = s.index("\n", anchor) + 1
        return s[:end] + ROWS + s[end:]
    edit_text(notes / "scripts_archive/README.md", readme)


if __name__ == "__main__":
    main()
