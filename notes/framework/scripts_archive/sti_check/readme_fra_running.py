# The scripts index's rows for the fix of the STI's levels refused after any FRA run: notes_fra_running.py and this
# script, after stipa_wrap_fix.py's row. edit(text) returns the README's text with them; run from the repository root
# it rewrites the README in place.
import pathlib

ROWS = (
    "| `sti_check/notes_fra_running.py` | The STI's levels refused after any FRA run, as the user found: plan Section "
    "106.10's paragraph on a run that has ended (its phase complete, cancelled or failed, kept until the next start) and "
    "the phases that refuse in interfaces.md's `sti` `measure` row. Run from the repository root. |\n"
    "| `sti_check/readme_fra_running.py` | These two rows. Run from the repository root. |\n")


def edit(s):
    lines = s.splitlines(keepends=True)
    anchor = [l for l in lines if l.startswith("| `sti_check/stipa_wrap_fix.py`")]
    if len(anchor) != 1:
        raise SystemExit("the anchor row is not there once")
    if "sti_check/notes_fra_running.py" in s:
        return s
    return s.replace(anchor[0], anchor[0] + ROWS)


if __name__ == "__main__":
    p = pathlib.Path("notes/framework/scripts_archive/README.md")
    p.write_text(edit(p.read_text(encoding="utf-8")), encoding="utf-8", newline="")
    print("README written")
