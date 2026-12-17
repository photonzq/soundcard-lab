"""Inserts plan Sections 86.8 to 86.16 (the presets' design the user chose: the file, what it leaves out, saving,
loading with its checks and report, the gear's dialogs, the changes needed first, the steps and the smaller points)
from section86_design.md at the end of Section 86 in framework_plan.md, names them in Section 86's opening paragraph
(in the plan and in section86.md), and updates scripts_archive/README.md: fig_presets.py's row for Figures 225 and 226,
and rows for these files. Checks first that the example preset in the text is valid JSON. The plan and the README keep
their CRLF line ends. Refuses to run twice.

Run:  python notes_presets_design.py REPOSITORY_ROOT
"""
import json
import re
import sys
from pathlib import Path

INTRO_OLD = ("files (Section 86.5), what presets need besides a loader (Section 86.6), and the choices left to the user (Section\n"
             "86.7). Nothing is built.")
INTRO_NEW = ("files (Section 86.5), what presets need besides a loader (Section 86.6), and the choices left to the user (Section\n"
             "86.7); Sections 86.8 to 86.16 then set out the design the user chose from them. Nothing is built.")

FIG_OLD = "| `fig_presets.py` | Figures 216 to 224 of plan Section 86: "
FIG_NEW = ("| `fig_presets.py` | Figures 216 to 226 of plan Section 86 (Figures 225 and 226: a save and a load in the design "
           "the user chose, Sections 86.11 and 86.12): ")

ROWS_AFTER = "| `presets/fix_trigger_channel_notes.py` |"
ROWS = ("| `presets/section86_design.md` | The text of plan Sections 86.8 to 86.16, the design the user chose, as inserted. "
        "| Plan |\r\n"
        "| `presets/notes_presets_design.py` | Inserts plan Sections 86.8 to 86.16 from `section86_design.md`, after "
        "checking that its example preset is valid JSON, names them in Section 86's opening, and adds these rows. "
        "Argument: the repository root. | Historical |\r\n")


def edit_once(text, old, new, what):
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"{what}: {n} matches")
    return text.replace(old, new)


def main():
    root = Path(sys.argv[1])
    here = Path(__file__).resolve().parent
    plan = root / "notes" / "framework" / "framework_plan.md"
    readme = root / "notes" / "framework" / "scripts_archive" / "README.md"
    design = (here / "section86_design.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n")

    blocks = re.findall(r"```json\n(.*?)\n```", design, flags=re.S)
    if len(blocks) != 1:
        raise SystemExit(f"expected one JSON example, found {len(blocks)}")
    example = json.loads(blocks[0])
    demods = example["sections"]["lockin"]["demods"]
    print("example preset parses:", len(demods), "demodulators, harmonics",
          [d["harmonic"] for d in demods])

    text = plan.read_bytes().decode("utf-8").replace("\r\n", "\n")
    if "\n### 86.8 " in text:
        raise SystemExit("the plan already has Section 86.8")
    start = text.index("\n## 86. ")
    if "\n## " in text[start + 1:]:
        raise SystemExit("Section 86 is not the plan's last section")
    if not text.endswith("\n"):
        raise SystemExit("the plan does not end with a line end")
    text = edit_once(text, INTRO_OLD, INTRO_NEW, "Section 86's opening")
    text += "\n" + design + "\n"
    plan.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))

    s86 = here / "section86.md"
    s = s86.read_text(encoding="utf-8")
    s86.write_text(edit_once(s, INTRO_OLD, INTRO_NEW, "section86.md's opening"), encoding="utf-8")

    r = readme.read_bytes().decode("utf-8")
    if "presets/section86_design.md" in r:
        raise SystemExit("the README already has the design's rows")
    r = edit_once(r, FIG_OLD, FIG_NEW, "fig_presets.py's row")
    i = r.index(ROWS_AFTER)
    j = r.index("\r\n", i) + 2
    r = r[:j] + ROWS + r[j:]
    readme.write_bytes(r.encode("utf-8"))
    print("Sections 86.8 to 86.16 inserted:", design.count("\n") + 1, "lines; opening and README updated")


if __name__ == "__main__":
    main()
