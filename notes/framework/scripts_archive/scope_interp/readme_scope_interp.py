"""Appends this work's section to the scripts archive's index (scripts_archive/README.md): the scope's trace between and
around its samples and the Meters page's true peaks (plan Section 155). Argument: the path of README.md.
"""
import sys

SECTION = """
## The scope's trace between its samples and the Meters page's true peaks (`scope_interp/`, plan Section 155)

| Script | What it did | Status |
|---|---|---|
| `scope_interp/scope_interp_numbers.py` | Plan Section 155's numbers for the scope: the reconstruction filters' largest error $\\lvert G - 1 \\rvert$ up to 0.40 and 0.45 of the sample rate and their multiply-adds per point, per frame and per second, from straight lines to Kaiser-windowed sincs of 64 taps and BS.1770-4's printed 48-tap FIR at its four places (Table 368); the true peak missed with and without the parabola, by search and by Eq. (550); the beat of raw column extremes near half the rate and the column maxima's shortfall by width (Table 366); the cost per trace and per second by span (Table 369). Prints only, about ten seconds; its output kept in the git-ignored `../research_records/scope_interp/local/`. | Historical |
| `scope_interp/meter_peak_numbers.py` | Plan Section 155's numbers for the Meters page: BS.1770-4's printed FIR's phases (gains at 0 Hz, places); the closed forms of Eqs. (548) and (550) (Table 367); the second half-band step's short sinc (part 4); a single peak read by eight methods with the filters themselves, the samples, a parabola through them, 2 and 4 points a frame with and without the parabola, two half-band steps and the printed FIR (Table 371); and each method's cost. Prints only, a few seconds; its output kept beside the other's. | Historical |
| `fig_scope_interp.py` | Plan Figures 454 to 466: the flow diagrams of the scope's cases A to E (454, 458 to 461) and of the Meters page's cases P-a to P-d (462 to 464, 466), with flow_style.py and its layout check passing; the plots of a short trace drawn as lines and reconstructed (455), of the moiré of raw column extremes against the reconstruction's (456), of the true peak missed by points and by the parabola (457) and of a single peak's reading by the Meters page's oversamplers (465, with the reading of `scope_interp/meter_peak_numbers.py`). The PNGs to `figures/`, the PDFs to the git-ignored `../research_records/scope_interp/local/`. Arguments: optionally the figures' names. | Figures 454 to 466 |
| `scope_interp/section_155.md` | The text of plan Section 155 as inserted, reflowed by `cross_review/reflow_section.py`. | Historical |
| `scope_interp/edit_section_155.py` | Edits of the section's draft: its equations and tables renumbered into reading order, the trace rule's section, the peak summary's block, lead-ins and bullets as sentences, the standard's wording paraphrased. | Historical |
| `scope_interp/split_equations_155.py` | Eqs. (545), (546) and (550) split over two lines, so that their tags stay clear in a narrow preview. | Historical |
| `scope_interp/edit_section_155b.py` | Further edits of the reflowed draft, matched across line breaks: the taps that 0.1 dB needs, BS.1770-4's procedure with the 32-tap sinc, the drifting tones, a term without quotation marks. | Historical |
| `scope_interp/plan_155.py` | Inserts the reference [A21] (ITU-R BS.1770-4) after [A20] and appends plan Section 155 after Section 154; refuses when its numbers or [A21] are defined in the plan already. Argument: the plan's path. | Historical |
| `scope_interp/gitignore_scope_interp.py` | The `.gitignore` line for `research_records/scope_interp/local/`. Argument: the file's path. | Historical |
| `scope_interp/commit_scope_interp.py` | Commits this work on main through a private index, as `tone_continuity/commit_tone_continuity.py` does: the plan, this index and `.gitignore` built from HEAD's text by this work's scripts, the part they add checked to stand word for word in the working file; every other blob through git's own conversion, checked against an ordinary read of the file and for NUL bytes; main moved only from the HEAD read at the start; the shared index given the new blobs for these paths alone. Arguments: the repository root and the private index's path. | Historical |
| `scope_interp/readme_scope_interp.py` | This section. Argument: this index's path. | Historical |
"""


def main():
    path = sys.argv[1]
    t = open(path, encoding="utf-8", newline="").read()
    if "(`scope_interp/`, plan Section 155)" in t:
        sys.exit("the section is there already")
    nl = "\r\n" if "\r\n" in t else "\n"
    t = t.rstrip("\r\n") + nl + SECTION.replace("\n", nl)
    open(path, "w", encoding="utf-8", newline="").write(t)
    print("index section appended")


if __name__ == "__main__":
    main()
