# Plan Section 127 (section127.md), the engine's band-limited steps against the elliptic BLEP, at the plan's end; and
# the scripts index's rows of this work after insert_section126_7_why.py's row. Each edit is a function of the text, so
# that a commit can apply it to HEAD's text. Run from the repository root to edit the working files.
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
ROWS = (
    "| `pulse_check/compare_elliptic_blep.py` | Plan Section 127: the elliptic BLEP's filter built from its design "
    "script's values, its passband, attenuation and group delay; the engine's kernel at 44.1 and 48 kHz; the largest "
    "folded line of a 50 % square at 997 Hz for both; the estimate of the elliptic BLEP's placement error. "
    "`--json <path>` writes the responses. | Current |\n"
    "| `pulse_check/fig_compare_elliptic_blep.py` | Figure 385: the two magnitude responses at 44.1 kHz. No arguments. "
    "| Current |\n"
    "| `pulse_check/section127.md` | The text of plan Section 127 as inserted. | Historical |\n"
    "| `pulse_check/insert_section127.py` | Section 127 at the plan's end and these rows. Run from the repository "
    "root. | Historical |\n")


def plan(s):
    if "\n## 127. " in s:
        return s
    if "\n## 126. " not in s:
        raise SystemExit("Section 126 is not there")
    return s.rstrip("\n") + "\n\n" + (HERE / "section127.md").read_text(encoding="utf-8")


def readme(s):
    if "pulse_check/compare_elliptic_blep.py" in s:
        return s
    rows = [l for l in s.splitlines(keepends=True) if l.startswith("| `pulse_check/insert_section126_7_why.py`")]
    if len(rows) != 1:
        raise SystemExit("the README anchor row is not there once")
    return s.replace(rows[0], rows[0] + ROWS)


EDITS = {"notes/framework/framework_plan.md": plan, "notes/framework/scripts_archive/README.md": readme}

if __name__ == "__main__":
    for name, fn in EDITS.items():
        p = pathlib.Path(name)
        p.write_text(fn(p.read_text(encoding="utf-8")), encoding="utf-8", newline="")
        print(name, "written")
# The heading, 132 characters as first written, was shortened by hand to 108 in section127.md and the plan alike ("The
# engine's band-limited steps beside the elliptic BLEP: linear phase for a known future, or causal").
