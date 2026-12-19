"""Appends this work's section to the scripts archive's index (scripts_archive/README.md): the review of the
cross-spectrum (plan Section 101). Argument: the path of README.md.
"""
import sys

SECTION = """
## A review of the cross-spectrum: the correlation's normalisation, the count with overlap, the phase transform (`cross_review/`, plan Section 101, interfaces.md Sections 11.2 and 30.1)

| Script | What it did | Status |
|---|---|---|
| `cross_review/overlap_numbers.py` | Plan Section 101.2's numbers: the squared overlap correlation $\\rho_j$ of the windows the page offers, what 100 frames of equal weight are worth, $5\\log_{10} m_\\mathrm{eq}$ from Eq. (403), beside a Monte Carlo of two independent Gaussian noises averaged as the engine averages (Table 239, Figure 279), and the exponential average's steady state (Table 240). With a folder given, `overlap_numbers.json` there, the git-ignored `../research_records/cross_review/local/` for the figure. | Historical |
| `cross_review/phat_numbers.py` | Plan Section 101.3's numbers: how often the phase transform's peak falls on the true delay in 200 trials, divided by the window's circular correlation $c_w$ and not, for Hann and HFT144D, at delays of 0, 60, 120 and 170 frames (the peak sought within 179 lags, as the gateway seeks it), with 4 and 64 frames averaged; and the clean peak's height at the delay (Tables 241 and 242, Figure 282). With a folder given, `phat_numbers.json` there (the same git-ignored folder). | Historical |
| `fig_cross_review.py` | Plan Figures 277 to 286: the flow diagrams of the normalisation as it was and as built (277, 278), of the equivalent count as it was and as built (280, 281) and of the four cases for the phase transform (283 to 286, flow_style.py, the layout check passing); the plots of what 100 frames are worth against the overlap (279) and of the phase transform's right lag (282), from the two numbers scripts' JSON. Arguments: optionally the figures' names. | Figures 277 to 286 |
| `cross_review/edit_spectrum_review.py` | `spectrum.h` and `spectrum.cpp`: the plain correlation normalised by each cross channel's segment energy averaged with the products' own weights in every mode, in place of the displayed power rows (Section 101.1); the equivalent count with overlapping segments, $1/q$ kept as each segment enters, without overlap the old closed form exactly (Section 101.2). Argument: the folder of the two files. | Historical |
| `cross_review/edit_spectrum_corr_hann.py` | `spectrum.h` and `spectrum.cpp`, case C of Section 101.3 as the user chose it: the correlation forms' products and frame energies from transforms of their own with Hann whatever the spectrum's window, the plain form divided by Hann's circular correlation, the phase transform not divided. Runs after the script above. Argument: the folder of the two files. | Historical |
| `cross_review/edit_extras_checks.py` | `spectrum_extras_checks.cpp`, groups 6 to 8: one signal on both channels reads 1 at lag 0 in every averaging mode at an even and an odd length; the equivalent count against the double sum written out, with a hold and with the vector average's triggered segments; two independent noises' coherence times the count near 1. Argument: the file's path. | Historical |
| `cross_review/edit_extras_checks_hann.py` | `spectrum_extras_checks.cpp`, group 9: a clean delay of 170 frames reads 1 in both forms with HFT144D and with Hann as the spectrum's window, and the right lag in at least 190 of 200 noisy trials with HFT144D at delays 0 and 170. Runs after the script above. Argument: the file's path. | Historical |
| `cross_review/edit_core_checks.py` | `core_checks.cpp`: the live spectrum's equivalent count for 19 segments of Hann at 50 % overlap, 18.05 with the overlap counted, the derivation in a comment. Argument: the file's path. | Historical |
| `cross_review/fix_long_lines.py` | The seven lines that the edits above made longer than 120 characters wrapped, two comments in `spectrum.cpp` and five statements in `spectrum_extras_checks.cpp`; the checks' output unchanged. Argument: the repository root. | Historical |
| `cross_review/edit_page_texts.py` | The main page: the line under the cross-spectrum's lists and its title name what the average is worth in independent FFT frames; the Averaging and Cross-spectrum information give the count's formula with the overlap correlation; `page_logic_check.js` checks the new wording. Argument: the repository root. | Historical |
| `cross_review/edit_bubble_corr_hann.py` | `index.html`: the Cross-spectrum information on case C, the correlation forms' Hann frames whatever the Window list says, the phase transform without the division and why. Argument: the repository root. | Historical |
| `cross_review/edit_interfaces_layout.py` | `interfaces.md` Section 11.2 (the equivalent count with overlap) and Section 30.1 (the correlation forms' Hann frames, the plain form's normalisation, the phase transform not divided); the comment on `equivalent_segments` in `results_layout.h`. Argument: the repository root. | Historical |
| `cross_review/xspec_build.cmd` | Builds the engine and its spectrum checks (release, Ninja) from a folder of the sources into `%LOCALAPPDATA%\\soundcard-engine-build\\xspec2-engine`. Argument: the sources' root. | Reusable |
| `cross_review/cross_line_shots.py` | The main page's Cross-spectrum box and the Averaging and Cross-spectrum information in headless Edge with a plain file server (no gateway, no engine): whether the line's new text overflows its two reserved lines at 96.875 % and without overlap, and screenshots of the information. Arguments: the repository root and an output folder. | Reusable |
| `cross_review/section_101.md` | The text of plan Section 101 as inserted. | Historical |
| `cross_review/reflow_section.py` | Rewraps a Markdown section's prose at 120 characters with every inline formula kept whole on its line; headings, tables, display blocks and figure lines left as they are. Argument: the file, rewritten in place. | Reusable |
| `cross_review/plan_101.py` | Appends plan Section 101 (`section_101.md`) after Section 100; refuses when the plan's last section is not 100. Argument: the plan's path. | Historical |
| `cross_review/commit_cross_review.py` | Commits this work on main in two commits, code and notes, through a private index, as `cal_files/commit_cal_files.py` does: each blob through git's own conversion, checked against an ordinary read of the file and for NUL bytes; the plan and this index built from HEAD's text by `plan_101.py` and `readme_cross_review.py`, the part they add checked to stand word for word in the working file; main moved only from the HEAD read at the start; the shared index given the new blobs for these paths alone. Arguments: the repository root and the private index's path. | Historical |
| `cross_review/readme_cross_review.py` | This section. Argument: this index's path. | Historical |
"""


def main():
    path = sys.argv[1]
    t = open(path, encoding="utf-8", newline="").read()
    if "(`cross_review/`, plan Section 101" in t:
        sys.exit("the section is there already")
    nl = "\r\n" if "\r\n" in t else "\n"
    t = t.rstrip("\r\n") + nl + SECTION.replace("\n", nl)
    open(path, "w", encoding="utf-8", newline="").write(t)
    print("index section appended")


if __name__ == "__main__":
    main()
