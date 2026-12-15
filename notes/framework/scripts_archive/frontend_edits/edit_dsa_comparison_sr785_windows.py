"""notes/framework/hp_dsa_comparison.md after reading the SR785's manual: Table 3's rows of the windows and of the
time-domain measurements corrected (the Kaiser window is one window of beta = 12; the time-limited windows are
correlation windows), the two paragraphs after Figure 2 to match, a Section 8 on what the Kaiser window, the correlation
windows and an orbit display would take (Table 4, Figure 3), the source SR3, and the figure script's row in
scripts_archive/README.md. Each anchor must occur exactly once.

    python edit_dsa_comparison_sr785_windows.py <path to notes/framework>"""
import sys
from pathlib import Path

root = Path(sys.argv[1])

OLD_WINDOWS = ("| Spectrum | Windows: Hanning, Blackman-Harris, flat top, Kaiser, force and exponential, user-defined, "
               "time-limited (±T/2, ±T/4, T/2), uniform | SR1 p. 5 | Partly | Rectangular, Hann, Blackman–Harris of 4 "
               "and 7 terms and four flat tops (Section 63); no Kaiser, force, exponential, user-defined or "
               "time-limited window |")
NEW_WINDOWS = ("| Spectrum | Windows: uniform, Hanning, Blackman-Harris, flat top, Kaiser ($\\beta = 12$), force and "
               "exponential, user-defined; for the correlations only, $[-T/2..T/2]$, $[0..T/2]$ and $[-T/4..T/4]$, which "
               "zero half of channel 1's record against wrap-around | SR1 p. 5; SR3 pp. 2-14, 2-38 to 2-39, 5-78 | "
               "Partly | Rectangular, Hann, Blackman–Harris of 4 and 7 terms and four flat tops (Section 63); the "
               "Kaiser window of $\\beta = 12$ matches the 4-term Blackman–Harris (Section 8); no force, exponential or "
               "user-defined window; the correlation's windows are missing (Section 8) |")
OLD_TIME = ("| Spectrum | Time record, cross- and autocorrelation, orbit (one input against the other) | SR1 p. 5 | "
            "Partly | Scope; cross-correlation against lag (Section 51.1); no autocorrelation and no orbit display |")
NEW_TIME = ("| Spectrum | Time record, cross- and autocorrelation, orbit (channel 2's time record against channel 1's) | "
            "SR1 p. 5; SR3 pp. 2-38 to 2-39, 2-57 | Partly | Scope; cross-correlation against lag (Section 51.1); no "
            "autocorrelation and no orbit display (Section 8) |")
OLD_BEYOND = ("statistics over a section of a trace, a frequency and damping marker, Kaiser and time-limited windows, an orbit "
              "display,")
NEW_BEYOND = ("statistics over a section of a trace, a frequency and damping marker, a force and exponential window for impact\n"
              "tests, correlation windows that keep the correlation from wrapping around, an orbit display,")
OLD_GAPS = ("marker, and the Kaiser, force, exponential, user-defined and time-limited windows (marked \"Partly\" in the "
            "windows' row).")
NEW_GAPS = ("marker, the force, exponential and user-defined windows, and the correlation's windows (marked \"Partly\" in "
            "the windows' row).")
OLD_SMALL = ("statistics over a section of a plotted trace; a Kaiser window\nbeside the others; and a linear spacing of the "
             "stepped sine's points.")
NEW_SMALL = ("statistics over a section of a plotted trace; and a linear spacing\nof the stepped sine's points. Section 8 "
             "works out three of them.")

SECTION8 = r"""## 8. What a Kaiser window, the correlation's windows and an orbit display would take

Three of the SR785's additions looked small enough to build next. Its manual (SR3) says what each is, and the program's
code on main at dd6ad4c2 shows what each would take. In order of the work: the orbit needs the main page alone, the
Kaiser window a dozen small edits that pay only with $\beta$ as a setting, and the correlation's windows a change in
the engine's cross row.

**A Kaiser window at the SR785's setting adds nothing.** The SR785's Kaiser window is

$$
w_i = \frac{I_0\!\left(\beta\sqrt{1 - \left(\frac{i - N/2}{N/2}\right)^2}\right)}{I_0(\beta)} , \qquad
\beta = \pi\alpha = 0.1\,R = 12 , \tag{1}
$$

for $i = 0, \ldots, N - 1$, with $I_0$ the modified Bessel function of the first kind of order zero, $N$ the record's
length and $R = 120$, a fixed constant of the analyser (SR3 p. 2-14). Table 4 gives its figures beside the program's
windows, computed from their definitions, and Figure 3 their responses. Its noise bandwidth, first zero, highest
sidelobe and scalloping loss are those of the 4-term Blackman–Harris the program already has, within 0.3 %, 0.05 bins,
2.1 dB and 0.01 dB; the scalloping loss of 0.82 dB is the manual's "about 0.8 dB". A Kaiser window earns its place only
with $\beta$ as a setting, which trades the sidelobes against the main lobe's width continuously: $\beta = 9$ gives
$-66$ dB sidelobes in a main lobe of 3.03 bins. Which values to offer is the user's choice. As one more fixed window it
is a small change in about a dozen files that list the windows: the engine's window table (`engine/src/spectrum.cpp`,
with a series for $I_0$, since every window there is a cosine sum), the gateway's copy for its reference path and its
table of main-lobe widths for the measurements (`gateway/src/processing.cpp`, `measure.cpp`), the page's table of noise
bandwidths (`frontend/web/fftdialog.js`), the windows' lists on the pages, in the files and in the Python reference
(`frontend/scm_client`), and the checks that recompute each window's noise bandwidth. With $\beta$ as a setting, it
must also travel with the spectrum's settings to the engine, and the noise bandwidth and the main-lobe width must be
computed rather than looked up.

*Table 4. The SR785's Kaiser window beside the program's windows, at $N = 4096$: the noise bandwidth
$N\sum w_i^2/(\sum w_i)^2$, the first zero and the highest sidelobe of the transform zero-padded 64 times, and the
scalloping loss half a bin from a tone (`scripts_archive/fig_window_kaiser.py`).*

| Window | Noise bandwidth (bins) | First zero (bins) | Highest sidelobe (dB) | Scalloping loss (dB) |
|---|---|---|---|---|
| Kaiser, $\beta = 12$ (the SR785's) | 2.009 | 3.95 | $-89.9$ | $-0.82$ |
| Kaiser, $\beta = 9$ | 1.758 | 3.03 | $-66.3$ | $-1.07$ |
| Blackman–Harris, 4 terms | 2.004 | 4.00 | $-92.0$ | $-0.83$ |
| Blackman–Harris, 7 terms | 2.632 | 7.00 | $-180.1$ | $-0.48$ |
| HFT144D | 4.539 | 7.00 | $-144.0$ | $-0.00$ |

![Figure 3](figures/sr785_kaiser_window.png)

*Figure 3. The responses of the windows of Table 4 against the distance from a tone in bins. The SR785's Kaiser window
lies on the 4-term Blackman–Harris through the main lobe. Drawing: `scripts_archive/fig_window_kaiser.py`.*

**The time-limited windows belong to the correlation.** The SR785 offers $[-T/2..T/2]$, $[0..T/2]$ and $[-T/4..T/4]$
only for its correlation measurements (SR3 p. 5-78). An FFT treats a record as periodic, so a correlation computed
through it wraps around beyond half the record. The SR785 therefore applies one of these windows to channel 1's record
and none to channel 2's, $\mathrm{invFFT}(\mathrm{FFTu}_2 \cdot \mathrm{FFT}_1^{*})$: $[0..T/2]$ zeroes the record's
second half, $[-T/4..T/4]$ its first and last quarters, and $[-T/2..T/2]$ is uniform, for signals that last less than
half the record (SR3 pp. 2-38 to 2-39). The program's correlation transforms back the averaged cross-spectrum of two
segments windowed alike, a circular correlation shown from $-N/4$ to $N/4$ frames, whose window lowers the peak at
large lags and pulls a broad peak towards lag zero (`framework_plan.md`, Section 51.1). The SR785's form removes both.
In the program it would be a choice in the engine's cross row (`engine/src/spectrum.cpp`): channel $a$'s segment with
half of it set to zero and channel $b$'s without a window. Its check would be a delayed noise whose correlation peak
keeps its height out to the largest lag. That is a change to the engine's averaging, with a setting and a check, not
one more window in the lists.

**The orbit is a change to the main page.** The SR785's orbit is channel 2's time record plotted against channel 1's
(SR3 p. 2-57), the X–Y display of an oscilloscope. The program's scope sends every frame of a trace when the trace has
no more than twice as many frames as the plot has pixels, and pairs of minima and maxima otherwise
(`engine/src/live.cpp`). The page sets the pixel count, and the gateway takes up to 65 536
(`gateway/src/main_page.cpp`). An orbit plot can therefore ask for as many points as the trace has frames, and draw one
input against another, for traces of up to 131 072 frames per channel: 2.7 s at 48 kHz, 0.68 s at 192 kHz. Longer
traces come as minima and maxima, which an orbit cannot use; for them the engine would send every $k$-th frame
instead, a small change in the same function. Each trace is then at most 512 KiB per channel (131 072 values of
32 bits), sent with every new trace.

"""

SOURCE3 = ("- SR3: Stanford Research Systems, SR785 Dynamic Signal Analyzer, Operating Manual and Programming Reference, "
           "Revision 1.6\n  (September 2023), https://www.thinksrs.com/downloads/pdfs/manuals/SR785m.pdf\n")

README_ROW = ("| `fig_window_kaiser.py` | Table 4 and Figure 3 of `../hp_dsa_comparison.md`: the SR785's Kaiser window "
              "(beta = 12, its manual's definition) and beta = 9 beside the program's 4- and 7-term Blackman-Harris and "
              "HFT144D: noise bandwidth, first zero, highest sidelobe and scalloping loss at N = 4096, and the responses. "
              "| Printed table; `../figures/sr785_kaiser_window.png` and `.pdf` |")


def patch(path, pairs):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{path.name}: anchor found {n} times: {old[:80]!r}")
        s = s.replace(old, new)
    out = s.replace("\n", "\r\n") if crlf else s
    path.write_bytes(out.encode("utf-8"))
    print(f"{path}: {len(raw)} -> {len(out)} characters")


SR2_LINE = "  read 14 December 2026\n"
patch(root / "hp_dsa_comparison.md", [
    (OLD_WINDOWS, NEW_WINDOWS), (OLD_TIME, NEW_TIME), (OLD_BEYOND, NEW_BEYOND), (OLD_GAPS, NEW_GAPS),
    (OLD_SMALL, NEW_SMALL), ("\n## Sources\n", "\n" + SECTION8 + "## Sources\n"), (SR2_LINE, SR2_LINE + SOURCE3)])

readme = root / "scripts_archive" / "README.md"
lines = readme.read_bytes().decode("utf-8").replace("\r\n", "\n").split("\n")
anchor = next(line for line in lines if line.startswith("| `fig_sr785_gaps.py` |"))
patch(readme, [(anchor + "\n", anchor + "\n" + README_ROW + "\n")])
