"""U2's type Custom in the notes: impedance_plan.md Section 9.2 from section9_2.md (Eq. 31, Figure 14), inserted after
Section 9.1; interfaces.md's impedance message (`input_type` custom, `input_ohm`); calibration_file_format.md's cfg and
settings tables and the paragraph on what is compared; preset_file_format.md's impedance table; and this folder's rows
in scripts_archive/README.md. Each replacement must find its text exactly once; refuses to run twice.
Run from the repository root.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
NOTES = Path("notes/framework")

EDITS = [
    ("interfaces.md",
     "`input_type` (`mic`, `line` or `instrument`), `outputs` (mask)",
     "`input_type` (`mic`, `line`, `instrument` or `custom`), `input_ohm` (the resistance in ohms that `custom` stands "
     "in with, a number above 0; written into the state once entered; impedance_plan.md, Section 9.2), `outputs` (mask)"),
    ("calibration_file_format.md",
     "| `input_type` | string | $U_2$'s input type, whose nominal input impedance the correction uses: `mic` (3 kΩ), "
     "`line` (60 kΩ), `instrument` (1 MΩ) (`kImpInputOhm`) | One of the three; else unchanged |\n",
     "| `input_type` | string | $U_2$'s input type, whose nominal input impedance the correction uses: `mic` (3 kΩ), "
     "`line` (60 kΩ), `instrument` (1 MΩ) (`kImpInputOhm`), or `custom`, the resistance `input_ohm` "
     "(`impedance_plan.md`, Section 9.2) | One of the four; else unchanged |\n"
     "| `input_ohm` | real, Ω | The real resistance `custom` stands in with; written once a value has been entered, "
     "absent before | A number above 0; else unchanged. Custom chosen with none entered starts at the resistance of the "
     "type before it |\n"),
    ("calibration_file_format.md",
     "| `mode`, `u1`, `u2`, `input_type`, `outputs`, `dbfs`, `r` | as in Table 3 | The page's settings at the time |\n",
     "| `mode`, `u1`, `u2`, `input_type`, `outputs`, `dbfs`, `r` | as in Table 3 | The page's settings at the time |\n"
     "| `input_ohm` | as in Table 3 | Only while `input_type` is `custom`: the resistance it stood in with |\n"),
    ("calibration_file_format.md",
     "`u1`, `u2` and `input_type`, which belong to the interface;",
     "`u1`, `u2` and `input_type` (the type alone: Custom's `input_ohm` is not compared), which belong to the interface;"),
    ("preset_file_format.md",
     "| `input_type` | `\"mic\"`, `\"line\"` or `\"instrument\"` |\n",
     "| `input_type` | `\"mic\"`, `\"line\"`, `\"instrument\"` or `\"custom\"` |\n"
     "| `input_ohm` | The resistance in Ω that `\"custom\"` stands in with, a number above 0; saved once entered "
     "(`impedance_plan.md`, Section 9.2) |\n"),
]

README = """
## U2's type Custom on the Impedance page (`impedance_custom_type/`, impedance_plan.md Section 9.2)

| Script | What it did | Status |
|---|---|---|
| `impedance_custom_type/edit_custom_type.py` | The gateway's type `custom` with the setting `input_ohm` (the stand-in, the open's check, the state, a set's `cfg`, a measurement's settings, the CSV header, the trace, Custom starting at the type before it), presets saving and loading `input_ohm`, and part 5 of `impedance_check.cpp`. Run from the repository root. | Historical |
| `impedance_custom_type/page_custom_type.py` | The Impedance page's Custom with its resistance beside the list (`impedance.html`, `impedance.css`, `impedance.js`), the checks in `impedance_page_check.js`, and the Fixture tip's text in `frontend_edits/info_tips_texts_impedance.py`, then written by `info_tips_apply.py --only imp-fixture-help`. Run from the repository root. | Historical |
| `impedance_custom_type/render_type_row.py` | Figure 14 of `impedance_plan.md`: the Fixture form with Mic and with Custom, rendered by headless Edge from the page's markup and style sheets and cropped. Argument: a scratch folder outside the repository. | `impedance_custom_type` |
| `impedance_custom_type/section9_2.md` | The text of `impedance_plan.md` Section 9.2, as inserted. | Plan |
| `impedance_custom_type/notes_custom_type.py` | Inserts Section 9.2, the rows of `interfaces.md`, `calibration_file_format.md` and `preset_file_format.md`, and these rows. Run from the repository root. | Historical |
"""


def read(p):
    raw = p.read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" if "\r\n" in raw else "\n"


def write(p, t, nl):
    p.write_bytes(t.replace("\n", nl).encode("utf-8"))


def main():
    plan_p = NOTES / "impedance_plan.md"
    plan, pnl = read(plan_p)
    if "### 9.2 " in plan:
        raise SystemExit("Section 9.2 is there already: nothing written")
    texts = {}
    for name, old, new in EDITS:
        p = NOTES / name
        if p not in texts:
            texts[p] = list(read(p))
        if texts[p][0].count(old) != 1:
            raise SystemExit(f"{name}: the text occurs {texts[p][0].count(old)} times, expected 1; nothing written:\n{old}")
        texts[p][0] = texts[p][0].replace(old, new)
    at = plan.index("\n## 10. Decisions")
    section = (HERE / "section9_2.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n")
    plan = plan[:at].rstrip("\n") + "\n\n" + section + "\n" + plan[at:]
    readme_p = NOTES / "scripts_archive" / "README.md"
    readme, rnl = read(readme_p)
    if "`impedance_custom_type/" in readme:
        raise SystemExit("the README rows are there already: nothing written")
    readme = readme.rstrip("\n") + "\n" + README
    for p, (t, nl) in texts.items():
        write(p, t, nl)
    write(plan_p, plan, pnl)
    write(readme_p, readme, rnl)
    print("impedance_plan.md Section 9.2, the format rows and the README rows written")


if __name__ == "__main__":
    main()
