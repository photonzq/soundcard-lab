"""impedance_plan.md Section 9.3 from section9_3.md (the Sweep panel's messages take room only while they show), inserted
after Section 9.2; a note under ui_audit.md's IMP-15; a sentence in framework_plan.md Section 85.6 that presets now save
`invert`; and this folder's new rows in scripts_archive/README.md. Each replacement must find its text exactly once;
refuses to run twice. Run from the repository root.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
NOTES = Path("notes/framework")

EDITS = [
    ("ui_audit.md",
     "  **Fixed** in 2b13fe7. The device's other settings in the Sweep panel; the skipped-steps line keeps its room.\n",
     "  **Fixed** in 2b13fe7. The device's other settings in the Sweep panel; the skipped-steps line keeps its room.\n"
     "  **Changed** at the user's request: the Sweep panel's reply and the device's other settings keep no room under the\n"
     "  progress line, hidden while empty and as long as their text when shown (impedance_plan.md, Section 9.3).\n"),
    ("framework_plan.md",
     "spectrum and correlation traces carry the key `\"second_input\": \"inverted\"` while it is set.\n",
     "spectrum and correlation traces carry the key `\"second_input\": \"inverted\"` while it is set. Presets, built after\n"
     "this, save and load `invert` with the spectrum's other settings (`preset_file_format.md`, Section 7).\n"),
    ("scripts_archive/README.md",
     "| `impedance_custom_type/notes_custom_type.py` |",
     "| `impedance_custom_type/edit_preset_keys.py` | Presets: `input_ohm` in the format checker's impedance list "
     "(`presets/check_preset_format_examples.py`), and the spectrum's `invert` (plan Section 85.6) in `preset.cpp`'s "
     "spectrum section, in `preset_file_format.md` and in the checker. Run from the repository root. | Historical |\n"
     "| `impedance_custom_type/edit_sweep_messages.py` | The Impedance page's Sweep panel: its reply and the device's other "
     "settings keep no room under the progress line (`impedance.html`, `impedance.css`, `impedance.js`), with the two "
     "page checks that held the reserved lines changed (`impedance_page_check.js`; `impedance_plan.md` Section 9.3). "
     "Run from the repository root. | Historical |\n"
     "| `impedance_custom_type/render_sweep_messages.py` | A look by eye at the Sweep panel idle, measuring, and measuring "
     "with a long refusal and the device's other settings, rendered by headless Edge into a scratch folder. Argument: a "
     "scratch folder outside the repository. | Reusable |\n"
     "| `impedance_custom_type/section9_3.md` | The text of `impedance_plan.md` Section 9.3, as inserted. | Plan |\n"
     "| `impedance_custom_type/notes_sweep_messages.py` | Inserts Section 9.3, the note under `ui_audit.md` IMP-15, the "
     "sentence in plan Section 85.6 and these rows. Run from the repository root. | Historical |\n"
     "| `impedance_custom_type/notes_custom_type.py` |"),
]


def read(p):
    raw = p.read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" if "\r\n" in raw else "\n"


def write(p, t, nl):
    p.write_bytes(t.replace("\n", nl).encode("utf-8"))


def main():
    plan_p = NOTES / "impedance_plan.md"
    plan, pnl = read(plan_p)
    if "### 9.3 " in plan:
        raise SystemExit("Section 9.3 is there already: nothing written")
    texts = {}
    for name, old, new in EDITS:
        p = NOTES / name
        if p not in texts:
            texts[p] = list(read(p))
        if texts[p][0].count(old) != 1:
            raise SystemExit(f"{name}: the text occurs {texts[p][0].count(old)} times, expected 1; nothing written:\n{old}")
        texts[p][0] = texts[p][0].replace(old, new)
    at = plan.index("\n## 10. Decisions")
    section = (HERE / "section9_3.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n")
    plan = plan[:at].rstrip("\n") + "\n\n" + section + "\n" + plan[at:]
    for p, (t, nl) in texts.items():
        write(p, t, nl)
    write(plan_p, plan, pnl)
    print("impedance_plan.md Section 9.3, ui_audit.md IMP-15, plan Section 85.6 and the README rows written")


if __name__ == "__main__":
    main()
