"""Plan Section 129.4, the fix for amplitude modulation of a wave as built (Table 323, Figures 389 and 390), on the
branch am-fold: section129_4.md after Figure 388's caption, filled to 120 characters (a $...$ or `...` span never
split; headings, tables and images as they are); Section 129's opening sentence on what is changed; a last column of
Table 322 marking the user's choices; and the archive index's rows for am_fold/. Each edit replaces text that must
occur exactly once; nothing is written if one does not. Run from the repository root.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from edit_notes_am_fold import fill, tokens  # noqa: E402

PLAN = Path("notes/framework/framework_plan.md")
README = Path("notes/framework/scripts_archive/README.md")

# Table 322's rows in order, with the user's choice marked (plan Section 129.4)
CHOSEN = ["Yes", "", "", "", "", "Yes", "", "", "", "Yes, half of $0.45 f_s$ when none is stated", "", "Yes"]


def filled(md):
    out = []
    for line in md.split("\n"):
        if not line.strip() or line.startswith(("#", "|", "!")):
            out.append(line)
        else:
            out.extend(fill("", "", tokens(line.strip())))
    return "\n".join(out)


def chosen_column(text):
    head = "| Decision | Cases | What follows |\n|---|---|---|\n"
    start = text.index("*Table 322.")
    at = text.index(head, start)
    rows_start = at + len(head)
    end = text.index("\n\n", rows_start)
    rows = text[rows_start:end].split("\n")
    if len(rows) != len(CHOSEN):
        sys.exit(f"Table 322 has {len(rows)} rows, expected {len(CHOSEN)}")
    new_rows = [r + f" {c} |" if c else r + " |" for r, c in zip(rows, CHOSEN)]
    new_head = "| Decision | Cases | What follows | Chosen by the user |\n|---|---|---|---|\n"
    return text[:at] + new_head + "\n".join(new_rows) + text[end:]


PLAN_EDITS = [
    ("keep, and gives the cases for the fix. Nothing in the program is changed yet.",
     "keep, and gives the cases for the fix; Section 129.4 records the fix the user chose, as built."),
]

README_EDITS = [
    ("| `am_fold/am_fold_probe.cpp` | The real `gen_add_wave`, `gen_mod_set` and `gen_render`: a 997 Hz square at 48 kHz "
     "modulated 100 % by a sine of 1 to 10 kHz, one second of each written as float32. Argument: the output folder. |",
     "| `am_fold/am_fold_probe.cpp` | The real `gen_add_wave`, `gen_mod_set` and `gen_render`: a 997 Hz square at 48 kHz "
     "modulated 100 % by a sine of 1 to 10 kHz, one second of each written as float32. Arguments: the output folder, "
     "and `harmonic` to build the wave as a harmonic table first, as code 88 does since the fix (Section 129.4). |"),
    ("| `am_fold/probe_am_windows.cmd` | Builds `engine_core` into a folder of its own and a probe against it with "
     "Visual Studio's tools, then runs it. Arguments: the repository root, the build folder, the probe's name, the "
     "output folder. |",
     "| `am_fold/probe_am_windows.cmd` | Builds `engine_core` into a folder of its own and a probe against it with "
     "Visual Studio's tools, then runs it. Arguments: the repository root, the build folder, the probe's name, the "
     "output folder, and an argument for the probe. |"),
    ("| `am_fold/am_fold_lines.py` | Table 321: the largest folded line of each probe file, overall and below 20 kHz, "
     "beside the prediction. Argument: the probe's output folder. |",
     "| `am_fold/am_fold_lines.py` | Tables 321 and 323: the largest folded line of each probe file, overall and below "
     "20 kHz, beside the prediction, or with `harmonic` for the fixed path's files the highest harmonic kept. "
     "Arguments: the probe's output folder, and `harmonic`. |"),
    ("| `am_fold/fig_am_fold.py` | Figures 387 (the lines at 5003 Hz) and 388 (the proposed fix, a flow diagram with "
     "its layout check). Argument: the probe's output folder. |",
     "| `am_fold/fig_am_fold.py` | Figures 387 (the lines at 5003 Hz) and 388 (the proposed fix, a flow diagram with "
     "its layout check); with `built`, Figures 389 (the fix as built, a flow diagram) and 390 (the lines before the "
     "fix and as built). Arguments: the probe's output folder, and `built`. |"),
    ("| `am_fold/insert_section129.py` | Section 129 at the plan's end, the git-ignore line and these rows. Run from "
     "the repository root. | Historical |\n",
     "| `am_fold/insert_section129.py` | Section 129 at the plan's end, the git-ignore line and these rows. Run from "
     "the repository root. | Historical |\n"
     "| `am_fold/check_am_fold_windows.cmd` | Builds and runs on this computer, each in a build folder of its own, the "
     "engine's `mod_checks`, `dsp_checks` and `command_checks` and the gateway's `genmod_check`, `preset_check` and "
     "`gen_check`, a log each. Arguments: the repository root, the engine's and the gateway's build folders, the log "
     "folder. | Current |\n"
     "| `am_fold/edit_notes_am_fold.py` | The fix in `interfaces.md` (Section 42 and the message table) and "
     "`preset_file_format.md` (`band_hz`), the paragraphs touched filled again to 120 characters. Argument: the "
     "`notes/framework` folder. | Historical |\n"
     "| `am_fold/section129_4.md` | The text of plan Section 129.4 as inserted, before it was filled. | Historical |\n"
     "| `am_fold/insert_section129_4.py` | Section 129.4 after Figure 388, the opening sentence of Section 129, Table "
     "322's last column and these rows. Run from the repository root. | Historical |\n"),
]


def apply(text, edits, name):
    for old, new in edits:
        n = text.count(old)
        if n != 1:
            sys.exit(f"{name}: {n} matches for: {old[:80]!r}")
        text = text.replace(old, new)
    return text


def main():
    raw = PLAN.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    plan = raw.replace("\r\n", "\n")
    plan = apply(plan, PLAN_EDITS, "plan")
    plan = chosen_column(plan)
    anchor = ("*Figure 388. The proposed fix: the gateway finds the modulator's top line, and the wave plays from its "
              "harmonics below\nthe band less that line before the product, so that no line folds back.*\n")
    if plan.count(anchor) != 1:
        sys.exit("plan: Figure 388's caption not found once")
    section = filled((HERE / "section129_4.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n"))
    plan = plan.replace(anchor, anchor + "\n" + section + "\n")
    raw_r = README.read_bytes().decode("utf-8")
    crlf_r = "\r\n" in raw_r
    readme = apply(raw_r.replace("\r\n", "\n"), README_EDITS, "README")
    PLAN.write_bytes((plan.replace("\n", "\r\n") if crlf else plan).encode("utf-8"))
    README.write_bytes((readme.replace("\n", "\r\n") if crlf_r else readme).encode("utf-8"))
    print("plan and README written")


if __name__ == "__main__":
    main()
