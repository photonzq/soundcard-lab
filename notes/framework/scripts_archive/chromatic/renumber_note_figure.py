"""The Note figure of plan Section 93.10 renumbered from 238 to 260: Section 92.5 (the PLL's frequency on the strip chart)
had taken Figure 238 on a branch that reached main after this section's numbers were checked, so the plan held two
Figures 238. 260 is the next number free (Sections 95 to 98 took 239 to 259); the figure is now also cited in the
section's text, as every figure of the plan is. The archive's README rows and render_meters_note.py's docstring name
the new number. Each edit replaces text that must occur exactly once; nothing is written unless every edit applies.
Run from the repository's root.
"""
from pathlib import Path

EDITS = {
"notes/framework/framework_plan.md": [
("""notes, the settings, the trace keys and the CSV units; Section 18's readout lists `rate`.

![Figure 238](figures/meters_note.png)

*Figure 238. Note panels and the frequency readings in the new units""",
"""notes, the settings, the trace keys and the CSV units; Section 18's readout lists `rate`. Figure 260 shows Note
panels, the two frequency readings in the new units and the trend with a Note trace.

![Figure 260](figures/meters_note.png)

*Figure 260. Note panels and the frequency readings in the new units"""),
],
"notes/framework/scripts_archive/README.md": [
("composes the plan's Figure 238 (`figures/meters_note.png`)", "composes the plan's Figure 260 (`figures/meters_note.png`)"),
("93.8's crossings corrected, Section 93.10 with Figure 238; these rows. | Historical |",
 "93.8's crossings corrected, Section 93.10 with its figure (numbered 238 then, 260 since `renumber_note_figure.py`); these rows. | Historical |\n"
 "| `chromatic/renumber_note_figure.py` | Plan Section 93.10's Note figure renumbered from 238 to 260, Section 92.5 having taken 238 on a branch merged after the number was checked, and cited in the section's text; the README rows and `render_meters_note.py` naming it. | Historical |"),
],
"notes/framework/scripts_archive/chromatic/render_meters_note.py": [
("the panels above the trend, the plan's Figure 238.", "the panels above the trend, the plan's Figure 260."),
],
}


def main():
    out = {}
    for name, edits in EDITS.items():
        raw = Path(name).read_bytes().decode("utf-8")
        text = raw.replace("\r\n", "\n")
        for old, new in edits:
            n = text.count(old)
            if n != 1:
                raise SystemExit(f"{name}: an anchor occurs {n} times, nothing written: {old[:70]!r}")
            text = text.replace(old, new)
        out[name] = text.replace("\n", "\r\n") if "\r\n" in raw else text
    for name, text in out.items():
        Path(name).write_bytes(text.encode("utf-8"))
        print("edited", name)


if __name__ == "__main__":
    main()
