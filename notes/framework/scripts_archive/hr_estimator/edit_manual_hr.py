"""The manual's text for H_r as built (framework_plan.md, Section 175.8): Chapter 9 says how the plots draw the three
estimators (and no longer that the result bar's legend names them: the page has never shown that legend), which
columns Save writes for H_r and that the physical units include it; Chapter 23's subsection on the ratio of the mean
amplitudes gains what the program computes, the whole-window form, whose noise for white noise is that of the mean of
the segments' fits, so that its bias is the same; the source map's note says it is built. Each anchor must be found
exactly once; a second run stops at the first anchor already replaced. Lines keep within 120 characters.

Run from the repository's root:
    python notes/framework/scripts_archive/hr_estimator/edit_manual_hr.py
"""
from pathlib import Path

CH09 = Path("notes/manual/ch09_fra_page.md")
CH23 = Path("notes/manual/ch23_frequency_response.md")
MAP = Path("notes/manual/source_map.md")

EDITS = [
    (CH09,
     "and **Time response**. With two inputs, the result bar's legend names the estimators H1 and H2. Coherence, SNR, "
     "Stimulus\n",
     "and **Time response**. With two inputs the Magnitude, Phase and Group delay plots draw $H_1$ solid, $H_2$ dashed\n"
     "and $H_\\mathrm{r}$ dotted, which the cursor's readout names. Coherence, SNR, Stimulus\n"),
    (CH09,
     "`relative_gain_db`), with two inputs `h1_db,h1_phase_deg,h2_db,h2_phase_deg,coherence`, then the distortion, the\n"
     "`snr_db`, the automatic level's drive and mark, and, under volts or pascals, the gain in dB re 1 V/V or 1 Pa/V with\n"
     "the calibration's name, for $H_1$ and $H_2$ with two inputs and not for a normalised gain.\n",
     "`relative_gain_db`), with two inputs `h1_db,h1_phase_deg,h2_db,h2_phase_deg,coherence` and, for a run that has\n"
     "$H_\\mathrm{r}$, `hr_db,hr_phase_deg`, then the distortion, the `snr_db`, the automatic level's drive and mark, and,\n"
     "under volts or pascals, the gain in dB re 1 V/V or 1 Pa/V with the calibration's name, for $H_1$, $H_2$ and\n"
     "$H_\\mathrm{r}$ with two inputs and not for a normalised gain.\n"),
    (CH09,
     "is drawn in its colour, the one picked last on top: the stepped sine with dots, its $H_2$ hollow and dashed with "
     "two\ninputs, and the impulse methods as lines. The automatic range shrinks to 0.2 dB when a response is that flat, "
     "so that\n",
     "is drawn in its colour, the one picked last on top: the stepped sine with dots, with two inputs its $H_2$ dashed "
     "with\nhollow dots and its $H_\\mathrm{r}$ dotted with hollow squares ([@sec:fr-stepped-two]), and the impulse "
     "methods as\nlines. The automatic range shrinks to 0.2 dB when a response is that flat, so that\n"),
    (CH23,
     "scatter; $\\hat H_2$ then reads high by $\\Delta G_2$, and $\\hat H_1/\\hat H_2 = \\gamma^2$ measures the "
     "response's noise.\n\n## The dwell for each point {#sec:fr-dwell}\n",
     "scatter; $\\hat H_2$ then reads high by $\\Delta G_2$, and $\\hat H_1/\\hat H_2 = \\gamma^2$ measures the "
     "response's noise.\n\n"
     "**What the program computes.** The program computes $\\hat H_\\mathrm{r}$ in a whole-window form: one\n"
     "least-squares fit over the whole window of both inputs at once, with the model the response's distortion is read\n"
     "with, a constant and harmonics 1 to 10 of the step's frequency below 0.49 times the sample rate, under the Hann\n"
     "window and against the step's phase, and the ratio of the two fundamentals,\n"
     "$\\hat H_\\mathrm{r} = Y_\\mathrm{W}/X_\\mathrm{W}$. A fit's noise power falls in proportion to the frames it "
     "spans,\n"
     "so with white noise the whole window's fit has the noise of the mean of the $M_\\gamma$ segments' fits, and\n"
     "[@eq:fr-ratio-bias] and [@eq:fr-ratio-db] hold for it with the same $M_\\gamma S_x$: at 0 dB per segment it reads\n"
     "0.16 dB low where $\\hat H_1$ reads 6.0 dB low ([@tbl:fr-ratio]). A harmonic or an offset on either input is fitted\n"
     "out of its fundamental alike. The FRA page draws $\\hat H_\\mathrm{r}$ dotted beside $\\hat H_1$ and $\\hat H_2$, "
     "names\n"
     "it Hr at the cursor and writes it to the CSV as `hr_db` and `hr_phase_deg`; its other uses of the response are as\n"
     "before.\n\n## The dwell for each point {#sec:fr-dwell}\n"),
    (MAP,
     "  named Hr (P175.7), not built yet. When it is built, the chapter's subsection, which analyses the four segments'\n"
     "  sums, gains the whole-window form.\n",
     "  named Hr (P175.7), built as P175.8 records: the chapter's subsection, which analyses the four segments' sums,\n"
     "  adds the whole-window form the program computes, whose noise for white noise is that of the mean of the\n"
     "  segments' fits, so that its bias is the same; Chapter 9 says how the plots draw it and which columns Save "
     "writes.\n"),
]

for path, old, new in EDITS:
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    if text.count(old) != 1:
        raise SystemExit(f"{path}: anchor found {text.count(old)} times: {old[:60]!r}")
    text = text.replace(old, new)
    long_lines = [n for n, line in enumerate(new.split("\n"), 1) if len(line) > 120]
    if long_lines:
        raise SystemExit(f"{path}: new lines over 120 characters: {long_lines}")
    path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
print("edited ch09, ch23 and the source map")
