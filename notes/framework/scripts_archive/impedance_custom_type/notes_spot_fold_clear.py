"""impedance_plan.md Section 9.5 from section9_5.md, inserted after Section 9.4; interfaces.md: code 65's mask
(iargs[1]) and the impedance message's spot_clear; and this folder's rows in scripts_archive/README.md.
Each replacement must find its text exactly once; refuses to run twice. Run from the repository root.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
NOTES = Path("notes/framework")

EDITS = [
    ("| 65 | `LOCKIN_STATS` | 0 (all demodulators) | `args[0]` statistics window (s; 0 keeps it); `iargs[0]` bit 0: start "
     "the statistics again | none |",
     "| 65 | `LOCKIN_STATS` | 0 (all demodulators) | `args[0]` statistics window (s; 0 keeps it); `iargs[0]` bit 0: start "
     "the statistics again; `iargs[1]`: the demodulators whose statistics start again, bit $j$ demodulator $j$, 0 every one "
     "(impedance_plan.md, Section 9.5) | none |"),
    ("`spot_start` (with the settings) and `spot_stop`;",
     "`spot_start` (with the settings) and `spot_stop`; `spot_clear` (the Spot reading's ×: code 65 starts the statistics "
     "of the spot's two demodulators again while the spot runs; impedance_plan.md, Section 9.5);"),
]

README_ROWS = (
    "| `impedance_custom_type/edit_spot_fold_clear.py` | The Spot reading's fold button and × (`impedance.html`, `.css`, "
    "`.js`), the gateway's `spot_clear`, code 65's mask of demodulators (`lockin_set_stats`, `engine_main.cpp`), and the "
    "checks in `dsp_checks.cpp`, `impedance_check.cpp` (part 6) and `impedance_page_check.js` (`impedance_plan.md` "
    "Section 9.5). Run from the repository root. | Historical |\n"
    "| `impedance_custom_type/render_spot_fold.py` | A look by eye at the Spot reading's heading open and folded, rendered "
    "by headless Edge into a scratch folder. Argument: a scratch folder outside the repository. | Reusable |\n"
    "| `impedance_custom_type/section9_5.md` | The text of `impedance_plan.md` Section 9.5, as inserted. | Plan |\n"
    "| `impedance_custom_type/notes_spot_fold_clear.py` | Inserts Section 9.5, the rows of `interfaces.md` and these rows. "
    "Run from the repository root. | Historical |\n"
)


def read(p):
    raw = p.read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" if "\r\n" in raw else "\n"


def write(p, t, nl):
    p.write_bytes(t.replace("\n", nl).encode("utf-8"))


def main():
    plan_p = NOTES / "impedance_plan.md"
    plan, pnl = read(plan_p)
    if "### 9.5 " in plan:
        raise SystemExit("Section 9.5 is there already: nothing written")
    iface_p = NOTES / "interfaces.md"
    iface, inl = read(iface_p)
    for old, new in EDITS:
        if iface.count(old) != 1:
            raise SystemExit(f"interfaces.md: the text occurs {iface.count(old)} times, expected 1; nothing written:\n{old}")
        iface = iface.replace(old, new)
    at = plan.index("\n## 10. Decisions")
    section = (HERE / "section9_5.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n")
    plan = plan[:at].rstrip("\n") + "\n\n" + section + "\n" + plan[at:]
    readme_p = NOTES / "scripts_archive" / "README.md"
    readme, rnl = read(readme_p)
    anchor = "| `impedance_custom_type/split_eq32.py` |"
    i = readme.index(anchor)
    j = readme.index("\n", i) + 1
    readme = readme[:j] + README_ROWS + readme[j:]
    write(iface_p, iface, inl)
    write(plan_p, plan, pnl)
    write(readme_p, readme, rnl)
    print("impedance_plan.md Section 9.5, interfaces.md rows and README rows written")


if __name__ == "__main__":
    main()
