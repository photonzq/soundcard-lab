# Plan Section 126.8 (section126_8.md) after the peer's 126.7, before Section 127; Table 316 gains the column of the case
# the user chose, over all five rows; and the scripts index's rows of this work after insert_section126_6.py's row. Each
# edit is a function of the text, so that a commit can apply it to HEAD's. Run from the repository root.
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
CHOSEN = {
    "| Duty 0 % and 100 % on the Generator page |": "(c) Both",
    "| The main page's floor of 1 % |": "Opened to 0 to 100",
    "| A pulse set by its width |": "A width field in samples or microseconds, kept by the gateway",
    "| The edges' overshoot |": "Said in the level's note, digital and analog clipping told apart",
    "| An edge on a frame (Section 126.6) |": "Fixed",
}
ROWS = (
    "| `pulse_check/fix_gen_mod_edges.py` | `gen_mod.cpp`'s modulating shapes take their edges' times from the exact "
    "64-bit difference (`since_until`), their level from the phase's top 53 bits. Run from the repository root. | "
    "Historical |\n"
    "| `pulse_check/pages_pulse_level.py` | Both dialogs' markup: the level's information note, the Pulse width row, and "
    "the main page's duty from 0 to 100. Run from the repository root. | Historical |\n"
    "| `pulse_check/scripts_pulse.py` | `plot.js`'s `pulseDuty` and `dutyProblem`; both dialogs follow, send and check the "
    "width, show the duty it gives and refuse the duty's ends. Run from the repository root. | Historical |\n"
    "| `pulse_check/checks_pulse.py` | The page checks of the duty's ends and the pulse width (`page_logic_check.js`, "
    "`generator_page_check.js`). Run from the repository root. | Historical |\n"
    "| `pulse_check/mod_check_carrier.py` | `mod_checks`' section 13 on a carrier tone, which the modulation acts on, in "
    "place of a row of DC, which it leaves alone; the comparison from the second period on, after the fade-in. Run "
    "from the repository root. | Historical |\n"
    "| `pulse_check/mod_check_on_old.cmd` | The new `mod_checks` built on a commit's modulation code (an engine export "
    "with the gateway's yyjson) and run: it fails there, by 0.5 FS, and passes on the fixed code. Arguments: the "
    "repository root, the commit, a scratch folder. | Current |\n"
    "| `pulse_check/fig_pulse_width_flow.py` | Figure 384, the pulse width as built, with `flow_style.py`. No arguments. "
    "| Current |\n"
    "| `pulse_check/render_pulse_dialog.py` | The Generator page's source dialog with the Pulse width row and the level's "
    "note open, in a headless Edge on free ports: whether the note scrolls, the duty field. Arguments: the repository "
    "root, an output folder. | Current |\n"
    "| `pulse_check/notes_interfaces_pulse.py` | `interfaces.md` (code 40's duty, the source's `pulse_width` and "
    "`pulse_unit`) and `preset_file_format.md` (Table 9). Run from the repository root. | Historical |\n"
    "| `pulse_check/section126_8.md` | The text of plan Section 126.8 as inserted. | Historical |\n"
    "| `pulse_check/insert_section126_8.py` | Section 126.8 at the plan's end, Table 316's chosen cases and these rows. "
    "Run from the repository root. | Historical |\n")


def plan(s):
    if "\n### 126.8 " in s:
        return s
    a = s.index("*Table 316.")
    b = s.index("\n\n", s.index("|---|", a))
    table = s[a:b]
    t = table.replace("the cases of each item and what follows.*", "the cases of each item, what follows, and the case "
                      "the user chose (Section 126.8).*")
    t = t.replace("| Item | Cases | What follows |\n|---|---|---|", "| Item | Cases | What follows | Chosen |\n"
                  "|---|---|---|---|")
    lines = t.split("\n")
    for i, line in enumerate(lines):
        for start, chosen in CHOSEN.items():
            if line.startswith(start):
                lines[i] = line + f" {chosen} |"
    t = "\n".join(lines)
    if t.count(" | Chosen |") != 1 or sum(t.count(c + " |") for c in CHOSEN.values()) != 5:
        raise SystemExit("Table 316 is not as expected")
    s = s[:a] + t + s[b:]
    if "\n### 126.7 " not in s:
        raise SystemExit("the peer's 126.7 is not there")
    # after 126.7, before the next section (127 and 128 came after it), so that Figure 384 reads in order
    i = s.index("\n## ", s.index("\n### 126.7 ")) + 1
    return s[:i] + (HERE / "section126_8.md").read_text(encoding="utf-8") + "\n" + s[i:]


def readme(s):
    if "pulse_check/insert_section126_8.py" in s:
        return s
    rows = [l for l in s.splitlines(keepends=True) if l.startswith("| `pulse_check/insert_section126_6.py`")]
    if len(rows) != 1:
        raise SystemExit("the README anchor row is not there once")
    return s.replace(rows[0], rows[0] + ROWS)


EDITS = {"notes/framework/framework_plan.md": plan, "notes/framework/scripts_archive/README.md": readme}

if __name__ == "__main__":
    for name, fn in EDITS.items():
        p = pathlib.Path(name)
        p.write_text(fn(p.read_text(encoding="utf-8")), encoding="utf-8", newline="")
        print(name, "written")
