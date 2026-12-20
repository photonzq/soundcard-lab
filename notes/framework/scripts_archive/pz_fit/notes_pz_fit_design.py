"""Plan Section 111, a curve fit of poles and zeros to a measured response in the 35670A's and the SR785's style.

Appends section111.md after Section 110, refusing unless the plan's highest section, equation, table and figure are
110, 448, 273 and 348 (the numbers the section was written after); adds references [H15] to [H18] after [H14] and
[MP4] to [MP13] after [MP3]; notes in [MP1] to [MP3] that the papers were read for Section 111 and adds the curve-fit
pages to [H12]; names Section 111 in Table 29's row, in Section 32.6 and at the head of Section 34; corrects and
updates hp_dsa_comparison.md's curve-fit rows and its item 3; adds the README's rows and the ignored PDF folder. Checks
that the section's numbers were free, that each is used once as a caption or tag, and its tables' cell counts.
Every file is written back with its own line endings.

Run once:  python notes_pz_fit_design.py      (with --dry-run: every change made in memory, nothing written)
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NOTES = HERE.parent.parent
REPO = NOTES.parent.parent
PLAN = NOTES / "framework_plan.md"
COMPARE = NOTES / "hp_dsa_comparison.md"
README = HERE.parent / "README.md"
GITIGNORE = REPO / ".gitignore"
SECTION = HERE / "section111.md"

EXPECTED_HIGHEST = (110, 448, 273, 348)
TABLES = range(274, 283)
FIGURES = range(349, 356)
EQUATIONS = range(449, 465)


def read(path):
    raw = path.read_bytes()
    return raw.decode("utf-8").replace("\r\n", "\n"), b"\r\n" in raw


DRY = "--dry-run" in sys.argv


def write(path, text, crlf):
    if DRY:
        print(f"   (dry run) {path.name}: {len(text)} characters not written")
        return
    path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))


def replace_once(text, old, new, what):
    n = text.count(old)
    if n != 1:
        sys.exit(f"{what}: found {n} times, expected once")
    return text.replace(old, new)


def block(text, key):
    """The reference entry starting '- [key]' up to the next entry (both from line starts)."""
    i = text.index("\n- [" + key + "]") + 1
    j = text.index("\n- [", i + 2) + 1
    return text[i:j]


def highest(text):
    secs = [int(x) for x in re.findall(r"^## (\d+)\.", text, re.M)]
    eqs = [int(x) for x in re.findall(r"\\tag\{(\d+)\}", text)]
    tabs = [int(x) for x in re.findall(r"^\*Table (\d+)\.", text, re.M)]
    figs = [int(x) for x in re.findall(r"^\*Figure (\d+)\.", text, re.M)]
    return max(secs), max(eqs), max(tabs), max(figs)


def check_section(sec):
    for n in TABLES:
        if len(re.findall(rf"^\*Table {n}\.", sec, re.M)) != 1:
            sys.exit(f"Table {n}: caption not found once")
    for n in FIGURES:
        if len(re.findall(rf"^\*Figure {n}\.", sec, re.M)) != 1 or sec.count(f"![Figure {n}]") != 1:
            sys.exit(f"Figure {n}: caption or image not found once")
    for n in EQUATIONS:
        if sec.count(f"\\tag{{{n}}}") != 1:
            sys.exit(f"Eq. {n}: tag not found once")
    tags = [int(x) for x in re.findall(r"\\tag\{(\d+)\}", sec)]
    if tags != sorted(tags):
        sys.exit(f"equation tags out of order: {tags}")
    for m in re.finditer(r"(?:^\|.*\|\n)+", sec, re.M):
        rows = m.group(0).strip("\n").split("\n")
        cells = [len(re.findall(r"(?<!\\)\|", r)) for r in rows]
        if len(set(cells)) != 1:
            sys.exit(f"a table's rows have {sorted(set(cells))} bars: {rows[0][:60]}")
    for img in re.findall(r"\]\((figures/[^)]+)\)", sec):
        if not (NOTES / img).exists():
            sys.exit(f"missing figure file {img}")
    print(f"section: {len(TABLES)} tables, {len(FIGURES)} figures, {len(EQUATIONS)} equations checked")


H12_NEW = """- [H12] Stanford Research Systems, SR785 Dynamic Signal Analyzer, Operating Manual and Programming Reference, Revision
  1.6 (September 2023): the waterfall display, pp. 2-30 to 2-31, and the Waterfall menu, pp. 4-137 to 4-141; order
  analysis, pp. 2-55 to 2-57, with the orbit display, channel 2's time record against channel 1's, p. 2-57; the curve
  fit and the synthesis, pp. 2-75 to 2-77, and the Curve Fit menu, pp. 4-149 and 4-161 to 4-166.
  https://www.thinksrs.com/downloads/pdfs/manuals/SR785m.pdf
"""

H_NEW = """- [H15] Agilent Technologies, Agilent 35670A Operator's Guide, 35670-90053, October 2000: chapter 15, "Synthesis
  Option 1D3", pp. 15-2 to 15-34, and chapter 16, "Curve Fit Option 1D3", pp. 16-2 to 16-29.
  https://xdevs.com/doc/HP_Agilent_Keysight/HP%2035670A%20Operator.pdf
{H16}- [H17] Stanford Research Systems, SR785 Dynamic Signal Analyzer, data sheet (7 pages, undated), p. 7, "Curve Fit".
  https://www.thinksrs.com/downloads/pdfs/catalog/SR785c.pdf
- [H18] J. L. Adcock, "Noise corrected pole and zero analyzer", US Patent 4,654,809, filed 23 August 1984, issued
  31 March 1987, assigned to Hewlett-Packard; the specification is the same as R. W. Potter's US Patent 4,658,367 of
  the same title and filing date. https://patentimages.storage.googleapis.com/62/41/8f/271872adaca892/US4654809.pdf
"""

H16 = """- [H16] Hewlett-Packard, HP 3563A Control Systems Analyzer Operating Manual, Volume II, 03563-90000, February
  1990, chapter 16, "Curve Fit", and chapter 17, "Synthesis", read from a scanned copy.
  https://docs.ampnuts.ru/eevblog.docs/HP_Agilent_Keysight/03563-90000%203563A%20Operating%20V2%20Feb90.pdf
"""

MP123_NEW = """- [MP1] E. C. Levy, "Complex-curve fitting", IRE Transactions on Automatic Control AC-4(1), 37–43 (1959).
  https://doi.org/10.1109/TAC.1959.6429401 (read for Section 111 in the Internet Archive's scan of the issue,
  https://archive.org/download/ieee-transactions-on-automatic-control_1959-05_ac-4_1/ieee-transactions-on-automatic-control_1959-05_ac-4_1.pdf).
- [MP2] C. K. Sanathanan, J. Koerner, "Transfer function synthesis as a ratio of two complex polynomials", IEEE
  Transactions on Automatic Control 8(1), 56–58 (1963). https://doi.org/10.1109/TAC.1963.1105517 (the journal's text was
  not read; the authors' report of the same title, Argonne National Laboratory ANL-6716, May 1963, was read for
  Section 111, pp. 5–15: https://web.archive.org/web/20240702191424id_/https://inldigitallibrary.inl.gov/Reports/ANL-6716.pdf).
- [MP3] B. Gustavsen, A. Semlyen, "Rational approximation of frequency domain responses by vector fitting", IEEE
  Transactions on Power Delivery 14(3), 1052–1061 (1999). https://doi.org/10.1109/61.772353 (read for Section 111 in
  the copy at https://www.sintef.no/globalassets/project/vectfit/vector_fitting_1999.pdf).
- [MP4] M. H. Richardson, D. L. Formenti, "Parameter estimation from frequency response measurements using rational
  fraction polynomials", 1st International Modal Analysis Conference (IMAC), Orlando, November 1982; read in Vibrant
  Technology's re-typeset copy of 15 pages, whose page numbers are used here.
  https://www.vibetech.com/resources/technical-papers/
- [MP5] B. Gustavsen, "Improving the pole relocating properties of vector fitting", IEEE Transactions on Power Delivery
  21(3), 1587–1592 (2006). https://doi.org/10.1109/TPWRD.2005.860281 (read in the copy at
  https://www.sintef.no/globalassets/project/vectfit/relaxed_vf.pdf).
- [MP6] Y. Nakatsukasa, O. Sète, L. N. Trefethen, "The AAA algorithm for rational approximation", SIAM Journal on
  Scientific Computing 40(3), A1494–A1522 (2018). https://doi.org/10.1137/16M1106122 (read as arXiv:1612.00337v2,
  whose page numbers are used here).
- [MP7] I. V. Gosea, S. Güttel, "Algorithms for the rational approximation of matrix-valued functions", SIAM Journal on
  Scientific Computing 43(5), A3033–A3054 (2021). https://doi.org/10.1137/20M1324727 (read as arXiv:2003.06410v2,
  whose page numbers are used here).
- [MP8] J. Schoukens, R. Pintelon, J. Renneboog, "Maximum likelihood estimation of the parameters of linear systems",
  Periodica Polytechnica Electrical Engineering 33(4), 165–182 (1989).
  https://pp.bme.hu/ee/article/download/4596/3701/8354
- [MP9] T. McKelvey, "Frequency domain identification", 12th IFAC Symposium on System Identification (SYSID 2000),
  Santa Barbara; IFAC Proceedings Volumes 33(15), 7–18 (2000). https://doi.org/10.1016/S1474-6670(17)39719-7 (read in
  the author's version, https://publications.lib.chalmers.se/records/fulltext/14942/local_14942.pdf).
- [MP10] R. Pintelon, D. Peumans, G. Vandersteen, J. Lataire, "Frequency response function measurements via local
  rational modeling, revisited", IEEE Transactions on Instrumentation and Measurement 70, 6501016 (2021).
  https://doi.org/10.1109/TIM.2020.3020601 (read in the accepted manuscript, pp. 1 and 4 to 6,
  https://biblio.vub.ac.be/vubirfiles/109084993/TIM_LocalRatModProofreadJohn20200713.pdf).
- [MP11] J. Schoukens, M. Vaes, R. Pintelon, "Linear system identification in a nonlinear setting: nonparametric
  analysis of the nonlinear distortions and their impact on the best linear approximation", IEEE Control Systems
  Magazine 36(3), 38–69 (2016). https://doi.org/10.1109/MCS.2016.2535918 (read as arXiv:1804.09587, pp. 34 and 35,
  whose page numbers are used here).
- [MP12] D. L. Formenti, M. H. Richardson, "Parameter estimation from frequency response measurements using rational
  fraction polynomials (twenty years of progress)", 20th International Modal Analysis Conference (IMAC XX), January
  2002. https://www.vibetech.com/resources/technical-papers/
- [MP13] L. De Tommasi, B. Gustavsen, "Accurate transmission line modeling through optimal time delay identification",
  International Conference on Power Systems Transients (IPST'07), Lyon, June 2007, paper 07IPST025.
  https://www.ipstconf.org/papers/Proc_IPST2007/07IPST025.pdf
"""

SECTION34_NOTE = ("Section 111 replaces this section's design with the curve fit of the 35670A and the SR785 and a fitter "
                  "compared on\nresponses of known poles and zeros; what follows is kept as it was planned.\n\n")

README_ROWS = """
## A curve fit of poles and zeros, as on the 35670A and the SR785 (`pz_fit/`, plan Section 111)

| Script | What it did | Status |
|---|---|---|
| `pz_fit/pz_fit_candidates.py` | Plan Section 111's numbers (about 8 s): five responses of known roots fitted by Levy's problem in powers and in orthonormal polynomials, single pass and reweighted, by relaxed vector fitting, and refined by maximum likelihood (Table 275); the bias at an SNR of 20 dB over 50 draws with a start from the largest peak (Table 276); how often the chi-square test of Eq. 456 fails a right model at each response's degrees of freedom; the 35670A's Max Order with the chi-square test and the patent's test (Table 277); Fixed Order and three cancellation rules (Table 278); three weightings (Table 279); the default grid against the automatic refinement (Table 280); the delay ignored, entered and fitted (Table 281); the numbers of Figure 350. Output in `../research_records/pz_fit/pz_fit_candidates.txt`. | Plan |
| `pz_fit/fig_pz_fit.py` | Plan Figures 349 to 355: the procedure, the fit in the gateway and in the page (flow diagrams with the layout check, verdict badges, no numbers), the condition number against the order, twenty poles fitted in powers and in orthonormal polynomials, the climb, and the default grid against the refinement; PDFs to the ignored `research_records/pz_fit/local/`. | Plan |
| `pz_fit/section111.md` | The text of plan Section 111 as inserted. | Plan |
| `pz_fit/timings_from_record.py` | Writes the run times of `pz_fit_candidates.py`'s record into Tables 275 and 277 of the section's text, so that the text and the record agree (the times vary from run to run; the noise is seeded, so the other numbers do not). | Plan |
| `pz_fit/rewrap_section111.py` | Refills the section's prose to lines of at most 120 characters, as the plan's other sections are wrapped, leaving tables, headings, display math and images alone and breaking no line inside inline math or code. | Historical |
| `pz_fit/renumber_section111.py` | Shifts the section's table, figure and equation numbers in its text and in the two scripts' titles when another session takes numbers first (used once: tables and figures moved up by one after Section 110.11 took Table 273 and Figure 348). | Historical |
| `pz_fit/notes_pz_fit_design.py` | Appends plan Section 111, references [H15], [H17], [H18] and [MP4] to [MP13], the reading notes of [MP1] to [MP3] and [H12]'s curve-fit pages; Section 111 named in Table 29's row, in Section 32.6 and at the head of Section 34; hp_dsa_comparison.md's curve-fit rows and item 3; these rows and the ignored PDF folder; checks the numbers were free and the tables' cell counts. | Historical |
| `pz_fit/commit_section111.py` | The commit of the section, its figures, its output and these scripts through a temporary index, the shared files as the committed versions with these changes alone. | Historical |
"""


def main():
    plan, plan_crlf = read(PLAN)
    sec = SECTION.read_text(encoding="utf-8")
    if "[3563A:" in sec and not DRY:
        sys.exit("section111.md still holds the 3563A placeholder")
    got = highest(plan)
    if got != EXPECTED_HIGHEST:
        sys.exit(f"the plan's highest section, equation, table and figure are {got}, not {EXPECTED_HIGHEST}: renumber")
    for key in ["[H15]", "[H16]", "[H17]", "[H18]", "[MP4]", "[MP13]", "## 111."]:
        if key in plan:
            sys.exit(f"{key} already in the plan")
    check_section(sec)

    # the section, after Section 110 at the end of the file
    if not plan.endswith("\n"):
        plan += "\n"
    plan = plan + "\n" + sec if sec.endswith("\n") else plan + "\n" + sec + "\n"

    # references
    plan = plan.replace(block(plan, "H12"), H12_NEW, 1)
    b14 = block(plan, "H14")
    plan = plan.replace(b14, b14 + H_NEW.replace("{H16}", H16 if "[H16" in sec else ""), 1)
    mp = block(plan, "MP1") + block(plan, "MP2") + block(plan, "MP3")
    plan = replace_once(plan, mp, MP123_NEW, "the entries [MP1] to [MP3]")

    # pointers to Section 111
    plan = replace_once(plan, "the fit of a model to a measured response to build |",
                        "the fit of a model to a measured response planned in Section 111 |", "Table 29's row")
    plan = replace_once(plan, "response, as Tonebench draws it, needs the fit and belongs to the FRA page; Section 34 "
                              "plans it.\n",
                        "response, as Tonebench draws it, needs the fit and belongs to the FRA page; Section 111 plans "
                        "it, in place of\nSection 34.\n", "Section 32.6's sentence")
    plan = replace_once(plan, "## 34. A map of poles and zeros for measured responses\n\n",
                        "## 34. A map of poles and zeros for measured responses\n\n" + SECTION34_NOTE,
                        "Section 34's heading")
    write(PLAN, plan, plan_crlf)
    print("framework_plan.md: section, references and pointers written")

    # the comparison note
    cmp_text, cmp_crlf = read(COMPARE)
    cmp_text = replace_once(
        cmp_text,
        "| 3562A (D11 pp. 16-2 to 16-3, chapter 17); 35670A option 1D3 (TO p. 14) | Missing | The filter editor designs "
        "from poles and zeros; a fit of a measured response is planned (Section 34) |",
        "| 3562A (D9 p. 6); 3563A (D11 pp. 16-2 to 16-3, chapter 17); 35670A option 1D3, with 20 poles and 20 zeros "
        "(TO p. 14) | Missing | The filter editor designs from poles and zeros; a fit of a measured response in the "
        "35670A's and the SR785's style is planned (framework_plan.md, Section 111) |",
        "comparison row of the 3562A's curve fit")
    cmp_text = replace_once(
        cmp_text,
        "The 3562A's best-known feature: poles and zeros fitted to a measured\n   response, weighted by its coherence (D11 "
        "pp. 16-2 to 16-3). The filter editor already has the pole-zero\n   machinery for synthesis; Section 34 plans "
        "the fit.",
        "The 3562A's best-known feature (D9 pp. 33–36), kept in the 3563A (D11\n   pp. 16-2 to 16-3): poles and zeros "
        "fitted to a measured response, weighted by its coherence. The filter editor\n   already has the pole-zero "
        "machinery for synthesis; framework_plan.md Section 111 plans the fit in the 35670A's\n   and the SR785's "
        "style.",
        "comparison item 3")
    cmp_text = replace_once(
        cmp_text,
        "| SR1 pp. 4, 7 | Missing | As Table 1: the filter editor synthesises from poles and zeros; the fit is planned "
        "(Section 34) |",
        "| SR1 pp. 4, 7 | Missing | As Table 1: the filter editor synthesises from poles and zeros; the fit is planned "
        "(framework_plan.md, Section 111) |",
        "comparison row of the SR785's curve fit")
    write(COMPARE, cmp_text, cmp_crlf)
    print("hp_dsa_comparison.md: rows and item 3 written")

    # README rows and the ignored folder
    rd, rd_crlf = read(README)
    if "(`pz_fit/`, plan Section 111)" in rd:
        sys.exit("README already has the section's rows")
    write(README, rd.rstrip("\n") + "\n" + README_ROWS, rd_crlf)
    gi, gi_crlf = read(GITIGNORE)
    gi = replace_once(gi, "notes/framework/research_records/asio_plan/local/\n",
                      "notes/framework/research_records/asio_plan/local/\n"
                      "notes/framework/research_records/pz_fit/local/\n", ".gitignore's PDF folders")
    write(GITIGNORE, gi, gi_crlf)
    print("README.md and .gitignore written")


if __name__ == "__main__":
    main()
