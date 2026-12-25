"""Adds the rows of plan Section 154.5's scripts (case B2 as built) to the scripts archive's index
(scripts_archive/README.md), at the end of the section on `tone_continuity/`. Argument: the path of README.md.
"""
import sys

ROWS = """| `tone_continuity/tonecont_build.cmd` | Builds the engine with its command checks and the gateway with its check programs (release, Ninja) from a folder of the sources into `%LOCALAPPDATA%\\soundcard-engine-build\\tonecont-engine` and `tonecont-gateway`. Argument: the sources' root. | Reusable |
| `tone_continuity/edit_engine_tone_step.py` | Case B2 in the engine (Section 154.5): `TONE_SET`'s mark `iargs[1]` bit 0, `tone_set`'s branch for a marked step and the mark kept within a batch, `gen_retune_now`, code 77's kind 4, the opening comment of `gen_commands.h`. Argument: the repository root. | Historical |
| `tone_continuity/edit_gateway_tone_step.py` | `gateway/src/generator.cpp`: the mark sent for a tone message with `"continuous": true` while the tone plays, no phase taken from it, and `phase_readback`, the phase from frame 0 read with code 77's kind 4 and kept as `phase_deg`, its task counted in `gen_tasks`. Argument: the repository root. | Historical |
| `tone_continuity/edit_pages_tone_step.py` | The Generator page's tone dialog and the main page's tone generator send their frequency knobs' steps marked continuous, the Generator page's without the phase; the knobs' line. Argument: the repository root. | Historical |
| `tone_continuity/edit_checks_tone_step.py` | `command_checks.cpp`'s `check_knob_step`, `gen_check.cpp`'s group 12, and the two page checks' knob messages and line. Argument: the repository root. | Historical |
| `tone_continuity/edit_docs_tone_step.py` | `interfaces.md` Sections 6, 8.6 and 8.8 and the rows of codes 20 and 77 for case B2. Argument: the repository root. | Historical |
| `tone_continuity/section_154_5.md` | The text of plan Section 154.5 as inserted. | Historical |
| `tone_continuity/plan_154_5.py` | Inserts plan Section 154.5 at the end of Section 154. Argument: the plan's path. | Historical |
| `tone_continuity/commit_tone_step.py` | Commits case B2 on main in two commits, code and notes, through a private index: every changed file built from HEAD's text by this work's edit scripts in a copy of HEAD's files, each changed block checked to stand in the working file too; the new scripts from their files, checked against an ordinary read and for NUL bytes; main moved only from the HEAD read at the start; the shared index given the new blobs for these paths alone. Arguments: the repository root and the private index's path. | Historical |
| `tone_continuity/readme_tone_step.py` | These rows. Argument: this index's path. | Historical |
"""

ANCHOR = "| `tone_continuity/readme_tone_continuity.py` | This section. Argument: this index's path. | Historical |"


def main():
    path = sys.argv[1]
    t = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in t else "\n"
    if "`tone_continuity/readme_tone_step.py`" in t:
        sys.exit("the rows are there already")
    if t.count(ANCHOR) != 1:
        sys.exit("the section's last row is not there once")
    t = t.replace(ANCHOR, ANCHOR + nl + ROWS.rstrip("\n").replace("\n", nl))
    open(path, "w", encoding="utf-8", newline="").write(t)
    print("rows added")


if __name__ == "__main__":
    main()
