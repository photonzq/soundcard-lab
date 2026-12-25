"""One-off edits of section_155.md (beside this script) before it goes into the plan: the equations and tables renumbered
into reading order (the half-band count becomes Eq. 551, the costs per trace and per second Eqs. 552 and 553; the
column maxima Table 366, the closed forms Table 367, the filters Table 368), the trace rule's section in
interfaces.md, the peak summary's block of two frames, lead-ins as statements, the bullets as sentences, and the
standard's wording paraphrased but for one short quotation. Each old text must occur exactly once.

Run:  python edit_section_155.py
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
P = HERE / "section_155.md"

# Tables first, through placeholders, so that no renumbered table is renumbered twice.
TABLES = [("Table 366", "@T368@"), ("Table 367", "@T366@"), ("Table 368", "@T367@")]
EQS = [(r"\tag{553}", r"\tag{@E551@}"), (r"\tag{551}", r"\tag{@E552@}"), (r"\tag{552}", r"\tag{@E553@}"),
       ("(Eq. 553)", "(Eq. @E551@)"), ("by Eqs. (551) and (552)", "by Eqs. (@E552@) and (@E553@)")]

EDITS = [
    # 155.1: no early citation of the filters' table
    (r"0.038 dB up to $0.45\,f_\mathrm{s}$ (@T368@), which suits",
     r"0.038 dB up to $0.45\,f_\mathrm{s}$ (Section 155.3), which suits"),
    # 155.2: one quotation kept, the rest paraphrased
    ("The same problem has a standard treatment for peak meters.",
     "The same problem has a standard treatment for peak meters."),
    # 155.3: the amplitude bound
    (r"An error $e$ moves the amplitude by at most $20\log_{10}(1 + e)$ dB, 0.019 dB for $e = 2.1 \times 10^{-3}$.",
     r"An error $e$ changes the amplitude by at most $-20\log_{10}(1 - e)$ dB: 0.019 dB for $e = 2.13 \times 10^{-3}$ "
     r"and 0.038 dB for $4.37 \times 10^{-3}$."),
    (r"With $H = 12$ it costs a quarter less and stays within 0.093 and 0.15 dB;",
     r"With $H = 12$ it costs a quarter less and stays within 0.093 and 0.16 dB;"),
    ("The 48-tap FIR that BS.1770-4 prints as \"one set of filter coefficients ... that would satisfy the requirements\" "
     "(Annex 2, p. 17) puts",
     "The 48-tap FIR that BS.1770-4 prints as one set of coefficients that meets its requirements (Annex 2, p. 17) "
     "puts"),
    ("It is a filter for a display, as the Recommendation intends (p. 20: a meter \"probably\" does not need the "
     "precision of a converter).",
     "It is a filter for a display, as the Recommendation intends: a meter that drives a reading or a bar graph "
     "probably needs less precision than a converter (p. 20)."),
    ("Vaidyanathan and Nguyen's construction [A19], Eq. (373) of Section 99.4;",
     "Vaidyanathan and Nguyen's construction [A19], Eq. (373) of Section 99.4;"),
    # 155.4: the trace rule's section
    ("every frame belongs to at most one trace (`interfaces.md` Section 24),",
     "every frame belongs to at most one trace (`interfaces.md` Section 24.1),"),
    # 155.5: the summary's block
    ("keeps beside the input the extremes of the 4× reconstruction refined by Eq. (549), for each short block of "
     "frames, eight for instance, as the frames arrive (Figure 460). A long span's column then takes the extremes of "
     "the blocks it covers, its edges rounded to whole blocks: an error of at most one block's time in where a column "
     "starts, which at long spans is a fraction of a pixel.",
     "keeps beside the input the extremes of the 4× reconstruction refined by Eq. (549), for each block of two "
     "frames, as the frames arrive (Figure 460). A long span's column then takes the extremes of the blocks it covers, "
     "its edges rounded to whole blocks, so that a column starts at most one frame early or late, under half a pixel "
     "above two frames per pixel."),
    ("**When the reconstruction takes over.** The page knows $F$ and $W$, so the rule can be stated in frames per "
     "pixel. Two cases for the threshold of an automatic setting:",
     "**The reconstruction can take over by the frames per pixel.** The page knows $F$ and $W$, so the rule for an "
     "automatic setting can be stated in frames per pixel, with two cases for its threshold:"),
    (r"- Below one frame per pixel ($s < 1$, spans under 25 ms at 48 kHz on 1200 px): the reconstruction is drawn where "
     r"the straight lines show as a polygon; from one to two frames per pixel the lines are kept, and the beat of "
     r"Eq. (546) still shows there for tones near $f_\mathrm{s}/2$.",
     r"- The reconstruction takes over below one frame per pixel ($s < 1$, spans under 25 ms at 48 kHz on 1200 px), "
     r"where the straight lines show as a polygon. From one to two frames per pixel the lines stay, and the beat of "
     r"Eq. (546) still shows there for tones near $f_\mathrm{s}/2$."),
    (r"- Whenever the page has the samples ($s \le 2$, spans up to 50 ms): the reconstruction also removes that beat, "
     r"at the same cost per drawn frame.",
     r"- The reconstruction takes over whenever the page has the samples ($s \le 2$, spans up to 50 ms), which also "
     r"removes that beat, at the same cost per drawn frame."),
    ("**The page's list.** The Scope panel's Draw list (Lines, the default, and Dots) would gain the reconstruction. "
     "One way:",
     "**The Draw list would gain the reconstruction.** The Scope panel's list now offers Lines, the default, and Dots. "
     "One way to extend it:"),
    # 155.6: the anomalies paraphrased
    ("Tones near integer factors of the sampling frequency under-read, and their reading beats.",
     "Tones near integer factors of the sampling frequency under-read, and their reading beats."),
    (r"Eq. (547) and @T366@ bound the under-read of a tone at $f_\mathrm{s}/m$, and @T367@'s first row that of a "
     r"transient.",
     r"Eq. (547) and @T366@ bound the under-read of a tone at $f_\mathrm{s}/m$, and @T367@'s first row that of a "
     r"transient."),
    # 155.7
    ("A parabola on its points does not help, since its phases' gains differ by 2.9 %.",
     "A parabola on its points narrows the under-read but widens the over-read, since its phases' gains differ by "
     "2.9 %."),
    ("The Recommendation calls these coefficients one set that satisfies its requirements, not the only one, so a "
     "meter that follows its procedure may use a better filter;",
     "The Recommendation gives these coefficients as one set that meets its requirements, not the only one, so a "
     "meter that follows its procedure may use a better filter;"),
    ("**The rate.** BS.1770-4 oversamples", "**Four points per frame at every rate keep the accuracy.** BS.1770-4 "
     "oversamples"),
    ("**What the oversampler changes beyond the reading.** It needs",
     "**The oversampler also brings a lag, a restart after a break, and DC.** It needs"),
    # 155.8
    ("and a flag for an interval whose true peak exceeds full scale while no sample reaches it, the \"unexpected "
     "overload\" of p. 18.",
     "and a flag for an interval whose true peak exceeds full scale while no sample reaches it, the overload between "
     "samples that p. 18 warns of."),
    # 155.9
    ("9. The filter: $H = 16$ with $\\beta = 5$ (recommended), $H = 12$ (a quarter cheaper, within 0.15 dB), or "
     "$H = 24$ (half as dear again, within 0.003 dB).",
     "9. The filter: $H = 16$ with $\\beta = 5$ (recommended), $H = 12$ (a quarter cheaper, within 0.16 dB), or "
     "$H = 24$ (half as dear again, within 0.003 dB)."),
]


def main():
    t = P.read_text(encoding="utf-8")
    for a, b in TABLES:
        n = t.count(a)
        if n == 0:
            raise SystemExit(f"missing: {a}")
        t = t.replace(a, b)
    for a, b in EQS:
        if t.count(a) != 1:
            raise SystemExit(f"not once: {a} ({t.count(a)})")
        t = t.replace(a, b)
    for a, b in EDITS:
        if t.count(a) != 1:
            raise SystemExit(f"not once ({t.count(a)}): {a[:70]}")
        t = t.replace(a, b)
    for k in (366, 367, 368):
        t = t.replace(f"@T{k}@", f"Table {k}")
    for k in (551, 552, 553):
        t = t.replace(f"@E{k}@", str(k))
    if "@" in t:
        raise SystemExit("a placeholder is left")
    P.write_text(t, encoding="utf-8", newline="\n")
    print("edited")


if __name__ == "__main__":
    main()
