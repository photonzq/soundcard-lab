# Plan Section 128 (section128.md), band-limiting beyond the edges, at the plan's end; and the scripts index's rows of
# this work after insert_section127.py's row. Each edit is a function of the text, so that a commit can apply it to
# HEAD's text. Run from the repository root to edit the working files.
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
ROWS = (
    "| `pulse_check/other_waveforms.py` | Plan Section 128: the folded level by the order of the derivative that jumps "
    "(Eq. 496) against the exact series of the square, triangle and parabolic wave; the folded sidebands of a 1 kHz "
    "square amplitude-modulated by a sine; the envelope lines of bursts with raised-cosine ramps. No arguments. "
    "| Current |\n"
    "| `pulse_check/fig_alias_order.py` | Figure 386: Eq. 496 against the fundamental at 48 kHz for $n$ = 0 to 4. No "
    "arguments. | Current |\n"
    "| `pulse_check/section128.md` | The text of plan Section 128 as inserted. | Historical |\n"
    "| `pulse_check/insert_section128.py` | Section 128 at the plan's end and these rows. Run from the repository "
    "root. | Historical |\n"
    "| `pulse_check/reflow_section128.py` | After the insert: the paragraph of 128.1 whose formula was split "
    "across two lines reflowed at 120 characters. Run from the repository root. | Historical |\n")


def plan(s):
    if "\n## 128. " in s:
        return s
    if "\n## 127. " not in s:
        raise SystemExit("Section 127 is not there")
    return s.rstrip("\n") + "\n\n" + (HERE / "section128.md").read_text(encoding="utf-8")


def readme(s):
    if "pulse_check/other_waveforms.py" in s:
        return s
    rows = [l for l in s.splitlines(keepends=True) if l.startswith("| `pulse_check/insert_section127.py`")]
    if len(rows) != 1:
        raise SystemExit("the README anchor row is not there once")
    return s.replace(rows[0], rows[0] + ROWS)


EDITS = {"notes/framework/framework_plan.md": plan, "notes/framework/scripts_archive/README.md": readme}

if __name__ == "__main__":
    for name, fn in EDITS.items():
        p = pathlib.Path(name)
        p.write_text(fn(p.read_text(encoding="utf-8")), encoding="utf-8", newline="")
        print(name, "written")
