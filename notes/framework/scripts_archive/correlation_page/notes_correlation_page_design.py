r"""Plan Section 145 (design, nothing built): a correlation page of its own, the cross-correlation taken out of the main
page's Cross-spectrum box and the autocorrelation of single inputs added. What there is now and what its tie to the
spectrum costs, the autocorrelation and the window it can use (Eq. 526), three designs (Figures 425 to 427), two
estimators and how far their lags reach (Eq. 527, Figure 428), the work by layer (Table 345), the settings as cases
with the user's direction of peak identification, and the questions (Table 346). Appended after Section 144; the file
keeps its line endings. The numbers come from correlation_numbers.py and fig_correlation_estimators.py.

Usage: python notes_correlation_page_design.py <repository root>"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "decay_views"))
from md_wrap import wrap_md  # noqa: E402


def bullet(text):
    lines = wrap_md(text, width=118).split("\n")
    return "\n".join(["- " + lines[0]] + ["  " + line for line in lines[1:]])


def para(text):
    return wrap_md(text)


root = Path(sys.argv[1])
p = root / "notes" / "framework" / "framework_plan.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
plan = raw.replace("\r\n", "\n")
if "\n## 145. " in plan:
    raise SystemExit("Section 145 is there already")
if "\n### 144.7 " not in plan:
    raise SystemExit("Section 144.7 is missing")

S = []
S.append("## 145. A correlation page of its own: the cross-correlation out of the main page, and the autocorrelation of "
         "single inputs (design)")
S.append(para(
    "The user asked to take the cross-correlation out of the main page, Scope and spectrum, and give it a page of its "
    "own together with the autocorrelation of single inputs, and what that would take. This section sets out what there "
    "is now and what its tie to the spectrum costs (Section 145.1), what an autocorrelation shows and which window it "
    "can use (Section 145.2, Eq. 526), three ways to compute the page's correlations (Section 145.3, Figures 425 to "
    "427), two estimators and how far their lags reach (Section 145.4, Eq. 527, Figure 428), the work by layer "
    "(Section 145.5, Table 345), and the settings as cases with the questions (Section 145.6, Table 346). Nothing is "
    "built. The numbers come from `scripts_archive/correlation_page/correlation_numbers.py` and "
    "`fig_correlation_estimators.py`."))

S.append("### 145.1 The correlation now lives in the spectrum's cross row")
S.append(para(
    "The correlation is a form of the main page's cross-spectrum (Section 51.1, Table 100). At each published spectrum "
    "the engine computes the plain correlation of one pair, Eq. 190, or its phase transform, Eq. 193, from the "
    "spectrum's average, and writes it into the spectrum result's cross row at the lags $-N/4$ to $+N/4$; when the "
    "spectrum's window is not Hann it transforms the pair a second time with Hann for it (Section 101.3). The gateway "
    "finds the peak within $0.7\\,N/4$ with the parabola of Eq. 194 (Section 91) and gives it in the readout as "
    "`correlation`. The Files page and the REST route `/api/v1/traces/correlation` serve the row as the trace "
    "`correlation`, and a preset's spectrum section carries the form in `cross`, with `pair` and `invert`. The main "
    "page's Cross-spectrum box draws it on a side plot of fixed height, with a list of lag ranges and two lines of "
    "readout (interfaces.md, Section 30.1)."))
S.append(para("Being a form of the spectrum's cross row, it carries five ties:"))
S.append("\n".join(bullet(b) for b in [
    "**One cross row.** The box shows either the cross-spectrum or the correlation, never both.",
    "**Its lags follow the spectrum's FFT length.** The search reaches $0.7\\,N/4 = 0.175\\,N$ frames: 1433.6 frames, "
    "29.87 ms, at the default 8192 points at 48 kHz, and 1.911 s at the longest, 524 288 points, whose single record "
    "lasts 10.92 s. A longer delay is seen only with a longer spectrum, which changes the main page's spectrum and how "
    "often it is published.",
    "**Its average is the spectrum's:** the mode, the count, Hold and the trigger.",
    "**One pair, and no input's autocorrelation.**",
    "**A side plot** beside the spectrum, of fixed height.",
]))

S.append("### 145.2 The autocorrelation of one input, and the window it can use")
S.append(para(
    "The autocorrelation of input $a$ is Eq. 190 with $b = a$: the inverse transform of the input's averaged power "
    "spectrum over its mean segment energy, divided by the window's own correlation,"))
S.append("$$\n\\rho_{aa}(\\tau) = \\frac{\\dfrac{1}{N} \\displaystyle\\sum_{k=0}^{N-1} \\bar P_{a,k}\\, e^{\\,i 2\\pi k \\tau / N}}"
         "{c_w(\\tau)\\, \\bar P_a} .\n$$")
S.append(para(
    "It reads exactly 1 at lag 0, where $c_w(0) = 1$ and the inverse transform at $\\tau = 0$ is the mean of the "
    "power, $\\bar P_a$ (Eq. 191), and it is even in $\\tau$, so a page draws it from lag 0. It shows what one input "
    "holds over time. Noise gives a peak at lag 0 about as wide as the inverse of its bandwidth. A periodic part gives an "
    "oscillation at its period that does not die away: in Figure 428 a 250 Hz sine of amplitude 1 on noise of unit "
    "variance, of total variance $1 + 1/2 = 3/2$, gives peaks of $(0.9^{192} + 1/2)/(3/2) = 0.333$ every 4 ms (192 "
    "frames). An echo of gain $g$ at the delay $d$ on a white signal of variance $\\sigma^2$ gives a side peak at $d$: "
    "the autocorrelation there is $g\\sigma^2$ and at lag 0 $(1 + g^2)\\sigma^2$, so its height is $g/(1 + g^2)$, 0.40 "
    "for $g = 0.5$. The phase transform has no autocorrelation: $\\bar P_{a,k}/\\lvert \\bar P_{a,k}\\rvert$ is 1 in "
    "every bin with power, and its inverse transform is a single peak at lag 0, so an autocorrelation has the plain "
    "form only."))
S.append(para(
    "The division by $c_w(\\tau)$ decides which window the autocorrelation can use. The window lowers the correlation "
    "of the windowed records more the larger the lag, and Eq. 190 undoes that by dividing by the window's own "
    "correlation. The engine's windows are periodic cosine sums, $w_n = \\sum_k (-1)^k a_k \\cos(2\\pi k n/N)$, whose "
    "circular autocorrelation has a closed form: over a period the products of terms of different $k$ sum to zero, and "
    "each term's own product leaves $N a_k^2/2$ times $\\cos(2\\pi k \\tau/N)$ (and $N a_0^2$ for $k = 0$), so"))
S.append("$$\nc_w(\\tau) = \\frac{a_0^2 + \\tfrac{1}{2} \\sum_{k \\ge 1} a_k^2 \\cos(2\\pi k \\tau / N)}"
         "{a_0^2 + \\tfrac{1}{2} \\sum_{k \\ge 1} a_k^2} .\n\\tag{526}\n$$")
S.append(para(
    "Hann, $a_0 = a_1 = 1/2$, gives $c_w = (2 + \\cos(2\\pi\\tau/N))/3$, never below 1/3 and 0.818 at the edge of the "
    "search, $\\tau = 0.175\\,N$. The main page's default window, the flat top HFT144D (the coefficients of "
    "`engine/src/spectrum.cpp`), gives the denominator 4.5386, $c_w = 0.179$ at $0.175\\,N$, zero at $0.2239\\,N$ "
    "(1834 frames of 8192) and $-0.049$ at $N/4$; Eq. 526 agrees with the direct sum to $1.1 \\times 10^{-16}$. "
    "Dividing by it multiplies the noise at the edge of the search by $1/0.179 = 5.6$, and near $0.224\\,N$ without "
    "bound. This is why the correlation forms transform the pair again with Hann (Section 101.3), and it bears on one "
    "design below: an autocorrelation can come from the spectrum's own power averages only while the spectrum's window "
    "is Hann; with another window, the default included, each input shown needs a Hann transform of its own for every "
    "segment."))

S.append("### 145.3 Three ways to compute the page's correlations")
S.append(para(
    "**Design A, from the spectrum's average (Figure 425).** The engine goes on computing the correlations from the "
    "main spectrum's segments at each published spectrum, as now, adds the autocorrelation of each input shown, and "
    "publishes them into a slot of their own or into rows of the spectrum result, which the correlation page draws. The "
    "Cross-spectrum box could keep its cross-spectrum at the same time if the pair's products were kept twice, once "
    "with the spectrum's window and once with Hann. The page's record, average and lags stay those of the main page's "
    "spectrum, so the ties of Section 145.1 remain but the first and the last. It costs one inverse transform per row "
    "at each published spectrum and, with a spectrum window other than Hann, one Hann transform per input shown for "
    "every segment, as much as one more channel of the spectrum."))
S.append(para(
    "**Design B, an averager of its own (Figure 426).** The engine's live analysis keeps a second averager beside the "
    "spectrum's, built from the same Welch code (`engine/src/spectrum.cpp`) with settings of its own: the record "
    "length, the overlap, the average, the inputs whose autocorrelation is shown, the pair or pairs, and the form; it "
    "always uses Hann. It publishes into a slot of its own, slot 13, which takes the results mapping from 13 slots "
    "(`kMaxResultSlots`) to 14 and its layout to version 14, and it takes its settings by a new command, as the zoom "
    "spectrum does with slot 12 (Section 99). The main page's spectrum and cross-spectrum stay as they are. By Eq. 509 "
    "with the transform costs of Section 132 (FFTW on the Linux test computer), it takes 0.075 % of a core for one "
    "pair at 48 kHz at 8192 points and 50 % overlap, 0.151 % for four inputs, and 0.119 % for the pair at 524 288 "
    "points; at the extreme the pages allow, eight inputs at 192 kHz at the highest overlap, 19.3 %, as much as the "
    "spectrum itself with the same settings (Table 330)."))
S.append(para(
    "**Design C, in the gateway from the input's ring (Figure 427).** At each refresh the gateway reads the latest "
    "frames of the chosen inputs from the stream's ring, as the Sweeps runner does (`stream_copy_range`), transforms "
    "them off its lock and averages the records it read. The engine does not change, but the average holds only what "
    "the ring holds, 10 s by default (the engine's `--ring-seconds`) less the reader's margin, it is worked out again "
    "from the start at every refresh, on the computer that also serves the pages, and the filtered input needs the "
    "filtered ring as well."))
S.append("![Figure 425](figures/framework_corr_page_shared.png)")
S.append(para(
    "*Figure 425. Design A: the correlations computed from the main page's spectrum, whose record, window and average "
    "they keep, and drawn on a page of their own. Limited. Script: "
    "`scripts_archive/correlation_page/fig_correlation_designs.py`.*"))
S.append("![Figure 426](figures/framework_corr_page_own.png)")
S.append(para(
    "*Figure 426. Design B: an averager of its own in the engine, its records, average, inputs and pairs set by the "
    "page through a command, published in a slot of its own. Suggested.*"))
S.append("![Figure 427](figures/framework_corr_page_ring.png)")
S.append(para(
    "*Figure 427. Design C: the gateway reads the latest frames from the input's ring and computes the correlations at "
    "each refresh. Limited by what the ring holds and by the work repeated.*"))

S.append("### 145.4 Two estimators, and how far their lags reach")
S.append(para(
    "The correlation now is circular and windowed: each record is windowed, the products are averaged in frequency, "
    "and the inverse transform gives the circular correlation of the windowed records, divided by $c_w(\\tau)$. Lags "
    "beyond $N/4$ would wrap around, and the search stops at $0.7\\,N/4$ (Section 91). A correlation page could also "
    "offer the linear correlation of the records as they are, without a window. Each record of $N$ frames is padded "
    "with $N$ zeros, so that the inverse transform of the averaged products over $2N$ bins gives the linear "
    "correlation at every lag from $-(N - 1)$ to $N - 1$ without wrapping. The sum at lag $\\tau$ holds $N - "
    "\\lvert\\tau\\rvert$ products; dividing by that count makes it unbiased, and dividing by the values at lag 0 "
    "makes it a coefficient:"))
S.append("$$\n\\rho_{ab}(\\tau) = \\frac{r_{ab}(\\tau)}{\\sqrt{r_{aa}(0)\\, r_{bb}(0)}} , \\qquad "
         "r_{ab}(\\tau) = \\frac{1}{N - \\lvert\\tau\\rvert} \\left\\langle \\sum_{n} x_a[n]\\, x_b[n + \\tau] "
         "\\right\\rangle ,\n\\tag{527}\n$$")
S.append(para(
    "the angle brackets being the average over the records and $n$ running over the frames where both samples lie in "
    "the record. At the same record length it reaches $N - 1$ frames instead of $0.175\\,N$, 5.71 times as far: "
    "170.6 ms instead of 29.87 ms at 8192 points and 48 kHz. Its noise grows towards the ends of the lags, where fewer "
    "products enter each sum, and its transforms have $2N$ points, about 2.15 times the cost of $N$ points at 8192 by "
    "the $N \\log N$ scaling of a transform (a scaling, not timed). Figure 428 shows both on a made-up pair. They agree "
    "where both reach: the pair's peak lies at 480 frames (10 ms) with 0.706 by both, against $1.5/\\sqrt{1.5 \\times "
    "3} = 1/\\sqrt{2} = 0.707$ for input $b$ holding input $a$ (variance 1.5) plus noise of the same variance; the "
    "autocorrelation at the sine's period is 0.323 (circular) and 0.327 (linear) against 0.333. The linear form goes "
    "on past $\\pm 21.3$ ms, where the circular one stops."))
S.append("![Figure 428](figures/framework_corr_page_estimators.png)")
S.append(para(
    "*Figure 428. The autocorrelation of input $a$ (low-passed noise of unit variance and a 250 Hz sine of amplitude "
    "1) and the correlation of input $b$ (input $a$ 10 ms later plus noise of its power) with it, by the circular, "
    "windowed estimator the main page uses now (Eq. 190, Hann) and by the linear, zero-padded, unbiased one (Eq. 527); "
    "$N = 4096$ at 48 kHz, 40 records at 50 % overlap, computed in numpy with the engine's definitions. Shaded: the "
    "circular form's lags beyond $0.7\\,N/4$, which the page does not search. Script: "
    "`scripts_archive/correlation_page/fig_correlation_estimators.py`.*"))

S.append("### 145.5 What it takes, by layer")
S.append(para(
    "Table 345 lists the work for design B, the most complete. Design A leaves out the engine's second averager but "
    "keeps a slot or rows for the autocorrelations; design C leaves the engine as it is; both keep the rows of the "
    "gateway, the pages, the checks and the notes. The zoom spectrum, the nearest precedent with an engine module, a "
    "slot, a command and a page of its own (Section 99), counts 955 lines in the engine (`zoom.h`, `zoom.cpp`), 371 in "
    "the gateway (`zoom.cpp`), 1168 in its page (`zoomspectrum.html`, `zoomspectrum.js`) and 3681 in its checks. A "
    "correlation averager would reuse the spectrum's Welch code (`welch_feed`, `welch_correlation`), where the zoom "
    "spectrum has a decimation chain of its own."))
S.append("*Table 345. Where the correlation lives now, and the work a page of its own takes in design B.*")
S.append("\n".join([
    "| Layer | Now | With a correlation page (design B) |",
    "|---|---|---|",
    "| Engine | The cross row's forms 3 and 4: `welch_correlation`, `publish_spectrum` in `live.cpp`, command 37 | A "
    "second averager in `live.cpp` from the Welch code, the autocorrelations from its power averages, one or more "
    "pairs; slot 13, `correlation` (`kMaxResultSlots` from 13 to 14, layout version 14); a new command for its "
    "settings; command 37's forms 3 and 4 kept or refused (Table 346) |",
    "| Gateway | The readout's `correlation` and `meas_correlation_peak` (`main_page.cpp`, `measure.cpp`); the trace "
    "`correlation` (`files.cpp`); the correlation values of `spectrum.cross` (`processing.cpp`); the presets' `cross`, "
    "`pair` and `invert` | A module of its own: the settings and the kept form, the slot read into a message for the "
    "page, the peaks of every row (`meas_correlation_peak` kept), the traces for the Files page, Snapshot and the REST "
    "route, a preset section, the CSV |",
    "| Pages | The Cross-spectrum box's two correlation forms, its lag range, side plot and readout (`drawCorrelation`, "
    "`showCorrelation` in `app.js`; `index.html`) | A page of its own (an HTML file and a script, as the zoom "
    "spectrum's), a link in the lists of the 13 pages that carry them, its information icons; the main page's box "
    "keeps the magnitude, the real part and the signed real part |",
    "| Checks | `spectrum_extras_checks` (engine), `main_check`'s readout and `files_check`'s trace with their "
    "reference data, `page_logic_check`, `zoom_render_check`'s zoom of the side plot | The averager and the slot "
    "(engine), the module (gateway), the page's logic and render checks; the main page's checks without the "
    "correlation; the reference data maintained |",
    "| Notes | interfaces.md Section 30.1; plan Sections 51.1, 91 and 101 | A section of interfaces.md for the slot, "
    "the command, the message, the traces and the page; Section 30.1 shortened; the plan as built |",
]))

S.append("### 145.6 The settings and the choices, as cases")
S.append(para(
    "The user's direction is that **peak identification is the most useful readout**: for a pair the largest peak "
    "gives the delay, as now, and the next peaks give other paths; for one input the peaks after lag 0 give the delays "
    "of echoes and the periods of periodic parts. Its settings decide what it lists, and Figure 428 shows why they "
    "matter: a periodic part puts peaks of its own around the pair's main one, there $(0.9^{192} + 1/2)/\\sqrt{1.5 "
    "\\times 3} = 0.236$ every 4 ms beside the main 0.707, and the autocorrelation's peak at lag 0 has a skirt that "
    "would list as peaks of its own without a rule for it. Table 346 gives these settings and the other choices as "
    "cases; none is chosen here."))
S.append("*Table 346. The choices for a correlation page, as cases (the user's to make).*")
S.append("\n".join([
    "| Choice | Cases |",
    "|---|---|",
    "| Where it is computed | A, from the spectrum's average; B, an averager of its own (suggested); C, in the gateway "
    "from the ring (Section 145.3) |",
    "| Estimator and lags | Circular and windowed, as now, lags to $\\pm 0.7\\,N/4$; linear and zero-padded, Eq. 527, "
    "lags to $\\pm (N - 1)$; both, chosen on the page (Section 145.4) |",
    "| Record and average | The spectrum's (A); its own record length, from the spectrum's list (1024 to 524 288 "
    "points) or longer, overlap, average mode and count (B; C within the ring's 10 s) |",
    "| Inputs and pairs | The autocorrelation of each input ticked; for pairs, one pair as now, each input against one "
    "reference input, or every pair |",
    "| Forms | The plain form for every row; the phase transform for pairs only (Section 145.2) |",
    "| Peak identification | How many peaks a row lists (1, 3 or 5); the least height (for example 0.1); the least "
    "spacing between two peaks listed (in frames, or as the main peak's width); for an autocorrelation, peaks sought "
    "only past the first zero crossing after lag 0; each peak's lag refined by Eq. 194 and given in ms and frames, "
    "with its height |",
    "| Display | One plot with every row in its colour, or a plot per row; an autocorrelation from lag 0, a pair over "
    "negative and positive lags |",
    "| The main page afterwards | The Cross-spectrum box without the correlation forms; a link to the page beside the "
    "spectrum, as the zoom spectrum's; or nothing |",
    "| Older presets and programs | A preset's `cross: correlation` moved to the page's settings with a note, or "
    "refused with a note; command 37's forms 3 and 4 and the readout's `correlation` kept for programs, or refused "
    "with the reason by name |",
    "| An inverted input | Invert second moves to the page with its pair |",
]))
S.append(para("The questions for the user:"))
S.append("\n".join(f"{i}. {q}" for i, q in enumerate([
    "**Where the page's correlations are computed:** design A, B or C (Section 145.3; B suggested).",
    "**The estimator:** circular as now, linear (Eq. 527), or both on the page (Section 145.4).",
    "**The inputs and pairs** the page holds (Table 346).",
    "**The peak identification's settings:** how many peaks, the least height and the least spacing (Table 346).",
    "**The main page afterwards,** and **older presets and programs** that ask the spectrum for a correlation "
    "(Table 346).",
], start=1)))

section = "\n\n".join(S) + "\n"
plan = plan.rstrip("\n") + "\n\n" + section
p.write_bytes((plan.replace("\n", "\r\n") if crlf else plan).encode("utf-8"))
print("plan Section 145 written")
