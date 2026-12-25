"""Appends this work's section to the scripts archive's index (scripts_archive/README.md): the tones' knob steps and
what phase-continuous steps would take (plan Section 154). Argument: the path of README.md.
"""
import sys

SECTION = """
## The tones' knob steps: a cross-fade now, and what phase-continuous steps would take (`tone_continuity/`, plan Section 154)

| Script | What it did | Status |
|---|---|---|
| `tone_continuity/tone_step_numbers.py` | Plan Section 154's numbers, the engine's 64-bit grids and ramps mirrored in integers: the cross-fade's deepest dip for 4000 steps of each knob digit at random output indices against Eq. (541) (Table 361); the phase-continuous step as a frame-0 tone with the phase of Eq. (542), checked in all 64 bits in 100000 random cases, and that phase's round trip through degrees; the glide's largest offset (Eq. 543, Table 363); the wait for the two grids to agree and the phase left (Eq. 544, Table 364). Prints only; a few seconds. | Historical |
| `fig_tone_continuity.py` | Plan Figures 446 to 453: the flow diagrams of case A as now (446), of cases B, B2, C and D (449 to 452) and of the add-on E (453), with flow_style.py and its layout check passing; the plots of a knob turned for one second through the cross-fades and through phase-continuous steps (447) and of the share of steps dipping by a given depth against Eq. (541) (448). The PNGs to `figures/`, the PDFs to the git-ignored `../research_records/tone_continuity/local/`. Arguments: optionally the figures' names. | Figures 446 to 453 |
| `tone_continuity/section_154.md` | The text of plan Section 154 as inserted, reflowed by `cross_review/reflow_section.py`. | Historical |
| `tone_continuity/renumber_figures.py` | The section's Figures 445 to 452 moved to 446 to 453, since Section 153.5 took Figure 445 while the section was written. | Historical |
| `tone_continuity/plan_154.py` | Appends plan Section 154 after Section 153; refuses when its numbers are defined in the plan already. Argument: the plan's path. | Historical |
| `tone_continuity/gitignore_tone_continuity.py` | The `.gitignore` line for `research_records/tone_continuity/local/`. Argument: the file's path. | Historical |
| `tone_continuity/commit_tone_continuity.py` | Commits this work on main through a private index, as `cross_review/commit_cross_review.py` does: the plan, this index and `.gitignore` built from HEAD's text by this work's scripts, the part they add checked to stand word for word in the working file; every other blob through git's own conversion, checked against an ordinary read of the file and for NUL bytes; main moved only from the HEAD read at the start; the shared index given the new blobs for these paths alone. Arguments: the repository root and the private index's path. | Historical |
| `tone_continuity/readme_tone_continuity.py` | This section. Argument: this index's path. | Historical |
"""


def main():
    path = sys.argv[1]
    t = open(path, encoding="utf-8", newline="").read()
    if "(`tone_continuity/`, plan Section 154)" in t:
        sys.exit("the section is there already")
    nl = "\r\n" if "\r\n" in t else "\n"
    t = t.rstrip("\r\n") + nl + SECTION.replace("\n", nl)
    open(path, "w", encoding="utf-8", newline="").write(t)
    print("index section appended")


if __name__ == "__main__":
    main()
