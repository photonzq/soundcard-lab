"""impedance_plan.md Section 9.6 from section9_6.md, inserted after Section 9.5; interfaces.md: impedance_result's
partial form; and this folder's rows in scripts_archive/README.md. Each replacement must find its text exactly once;
refuses to run twice. Run from the repository root.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
NOTES = Path("notes/framework")

EDITS = [
    ("| `impedance_result` | after a sweep of the device, a change of a setting or of a step, and to a page that newly "
     "shows the `impedance` view |",
     "| `impedance_result` | after a sweep of the device, a change of a setting or of a step, and to a page that newly "
     "shows the `impedance` view; while the device's sweep measures, after each partial stepped result, with "
     "`partial`: true and the points so far, stored nowhere (impedance_plan.md, Section 9.6) |"),
]

README_ROWS = (
    "| `impedance_custom_type/edit_live_sweep.py` | The device's sweep drawn as it measures: the FRA part passes partial "
    "results of the Impedance page's runs on (`fra.cpp`), one function builds `impedance_result` for a complete sweep and "
    "for the points so far (`impedance.cpp`, `impedance_on_fra_partial`), the page draws a partial sweep on the band set "
    "with Save, ZMA, Clear and T/S waiting, and the checks (`impedance_check.cpp` part 7, `impedance_page_check.js`); "
    "`impedance_plan.md` Section 9.6. Run from the repository root. | Historical |\n"
    "| `impedance_custom_type/section9_6.md` | The text of `impedance_plan.md` Section 9.6, as inserted. | Plan |\n"
    "| `impedance_custom_type/notes_live_sweep.py` | Inserts Section 9.6, the row of `interfaces.md` and these rows. Run "
    "from the repository root. | Historical |\n"
)


def read(p):
    raw = p.read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" if "\r\n" in raw else "\n"


def write(p, t, nl):
    p.write_bytes(t.replace("\n", nl).encode("utf-8"))


def main():
    plan_p = NOTES / "impedance_plan.md"
    plan, pnl = read(plan_p)
    if "### 9.6 " in plan:
        raise SystemExit("Section 9.6 is there already: nothing written")
    iface_p = NOTES / "interfaces.md"
    iface, inl = read(iface_p)
    for old, new in EDITS:
        if iface.count(old) != 1:
            raise SystemExit(f"interfaces.md: the text occurs {iface.count(old)} times, expected 1; nothing written:\n{old}")
        iface = iface.replace(old, new)
    at = plan.index("\n## 10. Decisions")
    section = (HERE / "section9_6.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n")
    plan = plan[:at].rstrip("\n") + "\n\n" + section + "\n" + plan[at:]
    readme_p = NOTES / "scripts_archive" / "README.md"
    readme, rnl = read(readme_p)
    anchor = "| `impedance_custom_type/notes_spot_fold_clear.py` |"
    i = readme.index(anchor)
    j = readme.index("\n", i) + 1
    readme = readme[:j] + README_ROWS + readme[j:]
    write(iface_p, iface, inl)
    write(plan_p, plan, pnl)
    write(readme_p, readme, rnl)
    print("impedance_plan.md Section 9.6, interfaces.md row and README rows written")


if __name__ == "__main__":
    main()
