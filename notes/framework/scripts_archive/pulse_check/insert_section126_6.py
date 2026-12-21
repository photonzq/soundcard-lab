# Plan Section 126.6 (section126_6.md) after Table 316, at the plan's end; Table 316 gains the row of the edge on a
# frame; and the scripts index's rows of this work after reflow_section126.py's row. Each edit is a function of the
# text. Run from the repository root.
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
ROW_ANCHOR = ("| The edges' overshoot | Left as it is; said in the level's information note with the headroom it needs | "
              "Clipping found only afterwards; the user knows beforehand to stay 1.4 dB, or 7.4 dB for a short pulse, "
              "under full scale |\n")
ROW = ("| An edge on a frame (Section 126.6) | Left as it is; the frames to the next edge from the exact 64-bit "
       "difference (`blep_sum` in `generator.cpp`, `since` in `gen_mod.cpp`) | A full step on one or two samples in "
       "the first periods at some frequencies $f_s / N$; none |\n")
ROWS = (
    "| `pulse_check/pulse_noncommensurate.py` | Plan Section 126.6: the engine's square replicated with its 64-bit phase "
    "and tables, each period's samples at 997 and 1000 Hz (Table 317), the agreement with the Fourier series "
    "(Eq. 494), and the spectra of the band-limited and the naive pulse. `--json <path>` writes the numbers. | Current |\n"
    "| `pulse_check/fig_pulse_noncommensurate.py` | Figure 382: twelve periods' samples at 997 Hz on the band-limited "
    "pulse, and the 1000 Hz samples off it. No arguments. | Current |\n"
    "| `pulse_check/edge_on_sample_probe.cpp` | The probe of the real `gen_add_wave` and `gen_render` at the frequencies "
    "$f_s / N$: the samples around the first edges at 1000 Hz, and the periods that differ for $N$ = 8 to 400. | "
    "Current |\n"
    "| `pulse_check/probe_windows.cmd` | Builds `engine_core` into a folder of its own and the probe against it with "
    "Visual Studio's tools, then runs it. Arguments: the repository root, the build folder. | Current |\n"
    "| `pulse_check/section126_6.md` | The text of plan Section 126.6 as inserted. | Historical |\n"
    "| `pulse_check/insert_section126_6.py` | Section 126.6 after Table 316, the table's new row and these rows. Run "
    "from the repository root. | Historical |\n")


def plan(s):
    if "\n### 126.6 " in s:
        return s
    if s.count(ROW_ANCHOR) != 1:
        raise SystemExit("Table 316's last row is not there once")
    s = s.replace(ROW_ANCHOR, ROW_ANCHOR + ROW)
    return s.rstrip("\n") + "\n\n" + (HERE / "section126_6.md").read_text(encoding="utf-8")


def readme(s):
    if "pulse_check/pulse_noncommensurate.py" in s:
        return s
    rows = [l for l in s.splitlines(keepends=True) if l.startswith("| `pulse_check/reflow_section126.py`")]
    if len(rows) != 1:
        raise SystemExit("the README anchor row is not there once")
    return s.replace(rows[0], rows[0] + ROWS)


EDITS = {"notes/framework/framework_plan.md": plan, "notes/framework/scripts_archive/README.md": readme}

if __name__ == "__main__":
    for name, fn in EDITS.items():
        p = pathlib.Path(name)
        p.write_text(fn(p.read_text(encoding="utf-8")), encoding="utf-8", newline="")
        print(name, "written")
# The heading of 126.6, 152 characters as first written, was then shortened by hand to 116 in section126_6.md and the
# plan alike ("Sub-frame pulses come from exact edge times, and a fractional period changes the samples, not the
# waveform").
