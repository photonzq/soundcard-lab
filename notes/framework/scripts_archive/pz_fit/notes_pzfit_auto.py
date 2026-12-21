"""Plan Section 118, the automatic curve fit on a measured analog loop (the user: "let's do a full automatic pole
fitting, if it fails, we should consider our model needs improvement (or larger tolerance)", and "isn't 0.04 dB
already very good, or it can still be refined with the same number of pz (not overfitting)"): the defaults' fit against
the noise and at the floor of 1e-3 (Table 297, Figure 369), refinement, near-cancelling pairs and points held out
(Table 298), the floors with and without the delay (Table 299), the right-half-plane poles as an advance (Eq. 474,
Figure 370, Table 300), and the options for the user; the archive README's rows. Records: auto_loopback.txt,
auto_refine.txt and auto_advance.txt in research_records/pz_fit/. Each edit of a shared file is a function of its
text, so that commit_pzfit_auto.py applies the same edits to the committed versions; the working files get them right
before the commit.

Run:  python notes_pzfit_auto.py
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
FW = HERE.parents[1]
PLAN = FW / "framework_plan.md"
README = FW / "scripts_archive" / "README.md"
WIDTH = 120


def wrap(text, first="", cont=""):
    """Fill to WIDTH characters, never breaking inside inline math or code."""
    tokens, cur, math, code = [], "", False, False
    for c in text:
        if c == "`" and not math:
            code = not code
        elif c == "$" and not code:
            math = not math
        if c == " " and not math and not code:
            if cur:
                tokens.append(cur)
            cur = ""
        else:
            cur += c
    if cur:
        tokens.append(cur)
    lines, line, prefix = [], "", first
    for t in tokens:
        if not line:
            line = prefix + t
        elif len(line) + 1 + len(t) <= WIDTH:
            line += " " + t
        else:
            lines.append(line)
            prefix = cont
            line = prefix + t
    lines.append(line)
    return "\n".join(lines)


def bullets(items):
    return "\n".join(wrap(i, "- ", "  ") for i in items)


INTRO = (
    "The examples for the exported scripts of Section 116 were to carry a real acquisition of the E2x2's analog loop "
    "and its curve fit. A first draft fitted it with a band, a floor and a delay chosen by hand, and the user stopped "
    "it: \"no, let's do a full automatic pole fitting, if it fails, we should consider our model needs improvement (or "
    "larger tolerance), not do a hand crafted thing for this\". The automatic fit fails on this simple loop in two "
    "separate ways, measured in this section: with the floor of Eq. 459 at 0 it climbs to its bounds, and every fit "
    "that passes keeps a pole in the right half-plane, so that its model is not stable as a causal system. On the "
    "first, the user asked: \"i would say isn't 0.04 dB already very good, or it can still be refined with the same "
    "number of pz (not overfitting)\"; Section 118.2 answers it. Section 118.5 sets out what could change. Nothing is "
    "built, and the examples wait for the choice."
)

S1181_A = (
    "`scripts_archive/pz_fit/pzfit_loopback_live.py` measured the loop through the release package's engine and "
    "gateway, as in Section 111.16: line output 1 cabled to line input 1, exclusive mode at 192 kHz, a stepped sine "
    "of 100 points from 1 Hz to 95 kHz at $-10$ dBFS, with the engine's ring at 40 s for the lowest point's dwell. "
    "The points' SNR runs from 61.8 to 107.5 dB, so their relative noise $10^{-\\mathrm{SNR}/20}$ runs from "
    "$4.2 \\times 10^{-6}$ to $8.1 \\times 10^{-4}$, $3.7 \\times 10^{-5}$ to 0.007 dB. The result is kept in the "
    "ignored `research_records/pz_fit/local/`."
)

S1181_B = (
    "`scripts_archive/pz_fit/pzfit_auto_loopback.py` fits it as the dialog's Fit does with its defaults, by the "
    "gateway's own code (`pzfit_check --reply`): Max Order to 20 poles and 20 zeros, the test of Eq. 456 with "
    "$k = 3$, weights from each point's SNR, the floor 0, no delay, all points "
    "(`research_records/pz_fit/auto_loopback.txt`). The climb ends at its bounds, 20 poles and 20 zeros with "
    "$\\chi^2_\\nu = 82.33$, and four of the poles lie in the right half-plane. The closest fit misses no point by more "
    "than 0.036 dB and 0.222°, and no point above 20 Hz by more than 0.007 dB; but every band holds points that it "
    "misses by 10 to 24 times their noise (Table 297, Figure 369). The weights of Eq. 454 make the highest-SNR points "
    "count $10^{(107.5 - 61.8)/10} = 3.7 \\times 10^{4}$ times as much as the lowest, so the fit follows the middle of "
    "the band to 0.001 dB and leaves its lowest points 0.036 dB off."
)

TABLE297 = "\n".join([
    wrap("*Table 297. The automatic fit with the floor of Eq. 459 at 0, the dialog's default, and at $10^{-3}$, per "
         "band: the points, their median noise $10^{-\\mathrm{SNR}/20}$, and each fit's largest deviation from the "
         "points in gain and in phase, with the largest $\\lvert H_\\mathrm{fit}/H - 1 \\rvert$ over the point's noise. "
         "Both are Max Order to 20 poles and 20 zeros, no delay, all points. Records: `auto_loopback.txt` and "
         "`auto_refine.txt` in `research_records/pz_fit/`.*"),
    "",
    "| Band | Points | Median noise | Floor 0: at the bounds, 20 poles and 20 zeros | Floor $10^{-3}$: good, 8 poles "
    "and 8 zeros |",
    "|---|---|---|---|---|",
    "| 1 to 20 Hz | 26 | $5.5 \\times 10^{-4}$ | 0.036 dB, 0.222°; 11.3 times the noise | 0.0134 dB, 0.060°; 38 "
    "times |",
    "| 20 Hz to 2 kHz | 40 | $8.9 \\times 10^{-6}$ | 0.0019 dB, 0.0089°; 10.2 times | 0.0112 dB, 0.044°; 92 times |",
    "| 2 to 20 kHz | 20 | $5.6 \\times 10^{-6}$ | 0.00085 dB, 0.0058°; 18.4 times | 0.0079 dB, 0.057°; 268 times |",
    "| 20 to 40 kHz | 6 | $6.6 \\times 10^{-6}$ | 0.0012 dB, 0.0050°; 23.6 times | 0.0069 dB, 0.073°; 182 times |",
    "| 40 to 95 kHz | 8 | $3.0 \\times 10^{-5}$ | 0.0066 dB, 0.0133°; 18.1 times | 0.0124 dB, 0.104°; 164 times |",
    "| All points | 100 | | $\\chi^2_\\nu = 82.33$ | $\\chi^2_\\nu = 0.923$ against the floor, 8735 against the noise "
    "alone |",
])

FIG369 = "\n".join([
    "![Figure 369](figures/framework_pzfit_auto_loopback.png)",
    "",
    wrap("*Figure 369. The E2x2's analog loop (line output 1 to line input 1, 192 kHz), 100 points from 1 Hz to 95 kHz: "
         "each point's deviation from the automatic fit, $\\lvert H_\\mathrm{fit}/H - 1 \\rvert$, with the floor of "
         "Eq. 459 at 0, the dialog's default (at the bounds, 20 poles and 20 zeros), and at $10^{-3}$ (good, 8 poles "
         "and 8 zeros), against the point's noise $10^{-\\mathrm{SNR}/20}$ and the floor $10^{-3}$. Drawing: "
         "`scripts_archive/pz_fit/fig_pzfit_auto_loopback.py`.*"),
])

S1182_A = (
    "`scripts_archive/pz_fit/pzfit_auto_refine.py` measures the three parts of the question "
    "(`research_records/pz_fit/auto_refine.txt`)."
)

S1182_ITEMS = [
    "A fit within 0.036 dB of every point is a very good fit by itself. The test of Eq. 456 fails it because it "
    "measures the fit against each "
    "point's noise, and at an SNR of 100 dB that noise is $10^{-5}$, 0.0001 dB. Even at twenty poles the closest fit "
    "leaves departures of 0.001 to 0.04 dB across the band, which the measurement resolves and the SNR does not "
    "count; Section 111.5 gave Eq. 459 its floor for such errors, a converter's ripple "
    "among them.",
    "It cannot be refined at its own orders. Refined three times as the dialog's Refine does it, at 20 poles and 20 "
    "zeros, its $\\chi^2_\\nu$ falls from 82.33 to 81.99, by 0.4 %, and a fourth Refine changes nothing; its largest "
    "deviations stay 0.036 dB and 0.222° below 20 Hz. The climb's own refinement (Eq. 454, with its second start, "
    "Section 111.15) had already reached the minimum within these orders.",
    "Its extra roots overfit. Nine of its twenty poles have a zero within 1 % of them: a real pole and zero at 92 Hz, "
    "and pole pairs beside zero pairs at 12.1, 20.6, 30.5 and 40.0 kHz, each doublet worth at most 0.010 to 0.037 dB "
    "in the band by Eq. 473; the one at 40.0 kHz lies in the right half-plane, its zeros 0.0025 % from its poles. "
    "Made again on the 50 even-numbered points alone, the same automatic fit passes the test at 19 poles and 18 "
    "zeros, with $\\chi^2_\\nu = 1.11$ on its points below 50 kHz; on the points between them that it never saw, "
    "$\\chi^2_\\nu$ is 542, and from 2 to 40 kHz it misses them by up to 0.0033 dB, 35 to 101 times their noise, "
    "where it misses the points it was given by 0.00005 dB at most, about twice theirs (Table 298). It follows the "
    "points it is given, not the response between them.",
    "The floor makes the test accept such a fit, with fewer roots. At the floor $10^{-3}$, 0.0087 dB and 0.057°, the "
    "automatic fit "
    "ends good at 8 poles and 8 zeros with $\\chi^2_\\nu = 0.923$ against the floor and no doublet. It misses no "
    "point by more than 0.0134 dB and 0.104°, against the defaults' 0.036 dB and 0.222°, because the floor makes "
    "every point count the same and the lowest points count again (Table 297, Figure 369). Made on the "
    "even-numbered points it passes at 7 poles and 6 zeros, and it misses the points it never saw as it misses those "
    "it was fitted to: below 50 kHz $\\chi^2_\\nu$ against the noise alone is $1.39 \\times 10^{4}$ on the first and "
    "$1.70 \\times 10^{4}$ on the second, the median deviation $9.1 \\times 10^{-4}$ and $8.6 \\times 10^{-4}$ (Table "
    "298). At twenty roots each no refinement does better; at eight each, with the floor, the fit is better where the "
    "defaults' was worst, and it holds between the points.",
    "Both fits miss the point at 75.4 kHz, when it is held out, by 0.086 and 0.118 dB: the points step by 12 % in "
    "frequency there, where the converters' edge begins, too coarsely for any model to know the response between "
    "67.1 and 84.6 kHz.",
]

TABLE298 = "\n".join([
    wrap("*Table 298. Overfitting tested directly: the automatic fit made on the 50 even-numbered points alone and "
         "judged on the 49 odd-numbered points between them, which it never saw (the point at 95 kHz lies beyond "
         "the highest one fitted and is left out), with the floor 0 and $10^{-3}$. $\\chi^2_\\nu$ is Eq. 455 against "
         "the points' own noise, with $\\nu = 2M$ for the points held out; the deviations are the largest in gain, "
         "on the points fitted and on the points held out, with the largest $\\lvert H_\\mathrm{fit}/H - 1 \\rvert$ "
         "over the noise in brackets. Record: `research_records/pz_fit/auto_refine.txt`.*"),
    "",
    "| | Floor 0: good at 19 poles and 18 zeros | Floor $10^{-3}$: good at 7 poles and 6 zeros |",
    "|---|---|---|",
    "| $\\chi^2_\\nu$ below 50 kHz, fitted / held out | 1.11 / 542 | $1.70 \\times 10^{4}$ / $1.39 \\times 10^{4}$ |",
    "| Median $\\lvert H_\\mathrm{fit}/H - 1 \\rvert$, fitted / held out | $8.0 \\times 10^{-6}$ / $1.1 \\times "
    "10^{-5}$ | $8.6 \\times 10^{-4}$ / $9.1 \\times 10^{-4}$ |",
    "| 1 Hz to 2 kHz, fitted / held out | 0.00078 / 0.00064 dB (1.9 / 1.3) | 0.0143 / 0.0140 dB (80 / 82) |",
    "| 2 to 20 kHz, fitted / held out | 0.000050 / 0.00088 dB (2.1 / 35) | 0.0108 / 0.0111 dB (308 / 349) |",
    "| 20 to 40 kHz, fitted / held out | 0.0000042 / 0.0033 dB (0.21 / 101) | 0.0161 / 0.0171 dB (334 / 306) |",
    "| From 40 kHz, fitted to 84.6 kHz / held out to 75.4 kHz | 0.0000069 / 0.086 dB (0.13 / 227) | 0.026 / 0.118 "
    "dB (192 / 331) |",
])

S1183_A = (
    "`pzfit_auto_loopback.py` repeats the automatic fit with the floor from $10^{-4}$ to $10^{-2}$, without the delay "
    "and with it fitted from Eq. 460's start (Table 299). At $10^{-4}$ it still ends at its bounds. From "
    "$3 \\times 10^{-4}$ it passes, at 6 to 12 poles; at $10^{-3}$ with 8 poles and 8 zeros and "
    "$\\chi^2_\\nu = 0.923$. Every one of these fits has one to six poles in the right half-plane, their moduli from "
    "40 to 131 kHz, at the band's top and above it, where the converters' edge lies; the defaults' fit has four, two "
    "pairs at 40.0 and 102 kHz. The fitted delay does not help: it comes out at 7.2 to 14.7 µs, and among the passing "
    "fits it brings two to six such poles where no delay leaves one or two."
)

S1183_B = (
    "Nor does a stable model lie near any of them. With each pole moved to the left half-plane, its real part's sign "
    "changed as vector fitting does with an unstable pole [MP3, p. 1053], and the table refined as the dialog's "
    "Refine does it, the refinement either takes poles back to the right half-plane (five of the eight passing fits, "
    "$\\chi^2_\\nu$ from 1.5 to $1.1 \\times 10^{6}$) or stays stable and fails (three, $\\chi^2_\\nu$ from 94 to "
    "$4.3 \\times 10^{5}$)."
)

TABLE299 = "\n".join([
    wrap("*Table 299. The automatic fit (Max Order to 20 poles and 20 zeros, all points) with the floor of Eq. 459 "
         "raised, without the delay and with it fitted from Eq. 460's start: the outcome, the poles and zeros, "
         "$\\chi^2_\\nu$ against the floor, the delay found, and the poles in the right half-plane, a pair by its "
         "modulus. Record: `research_records/pz_fit/auto_loopback.txt`.*"),
    "",
    "| Floor | Delay | Outcome | Poles / zeros | $\\chi^2_\\nu$ | $T$ | Poles in the right half-plane |",
    "|---|---|---|---|---|---|---|",
    "| 0, the default | None, the default | Bounds | 20 / 20 | 82.33 | 0 | 4: pairs at 40.0 kHz ($\\lvert Q \\rvert$ "
    "29) and 102 kHz |",
    "| $10^{-4}$ | None | Bounds | 18 / 18 | 1.43 | 0 | 5: pairs at 43.5 and 49.8 kHz, one at 72.2 kHz |",
    "| $10^{-4}$ | Fitted | Bounds | 20 / 20 | 1.36 | 14.7 µs | 5: one at 42.4 kHz, pairs at 51.9 and 72.9 kHz |",
    "| $3 \\times 10^{-4}$ | None | Good | 10 / 9 | 1.20 | 0 | 2: a pair at 131 kHz |",
    "| $3 \\times 10^{-4}$ | Fitted | Good | 12 / 12 | 0.895 | 14.2 µs | 6: pairs at 54.5, 70.6 and 83.9 kHz |",
    "| $10^{-3}$ | None | Good | 8 / 8 | 0.923 | 0 | 1: at 92.1 kHz |",
    "| $10^{-3}$ | Fitted | Good | 9 / 8 | 1.14 | 13.5 µs | 4: pairs at 50.6 and 68.8 kHz |",
    "| $3 \\times 10^{-3}$ | None | Good | 8 / 8 | 0.103 | 0 | 1: at 92.1 kHz |",
    "| $3 \\times 10^{-3}$ | Fitted | Good | 9 / 8 | 0.127 | 13.5 µs | 4: pairs at 50.6 and 68.8 kHz |",
    "| $10^{-2}$ | None | Good | 7 / 6 | 1.23 | 0 | 1: at 64.5 kHz |",
    "| $10^{-2}$ | Fitted | Good | 6 / 6 | 0.986 | 7.2 µs | 2: a pair at 53.7 kHz |",
])

S1184_A = (
    "Up to 42 kHz the loop's gain droops while its phase, as aligned, leads: relative to 1 kHz the gain is "
    "$-0.063$ dB at 16.7 kHz and $-0.432$ dB at 42.2 kHz, while the phase is $+10.0^\\circ$ and $+18.0^\\circ$. "
    "Beyond 42 kHz the converters' "
    "edge turns the phase down, through 0° at 67.1 kHz to $-64.3^\\circ$ at 84.6 kHz and $-232.7^\\circ$ at 95 kHz, "
    "where the gain is $-12.7$ dB (Figure 370). Section 111.16 saw the same lead in the earlier sessions' points. Of "
    "the four first-order factors a model is made of, only a pole in the right half-plane gives a falling gain a "
    "leading phase: a pole on the left lags as the gain falls, a zero on the left leads as the gain rises, and a zero "
    "on the right lags as the gain rises. For $a > 0$ a pole at $-a$ and its mirror image at $+a$, each factor "
    "normalized to 1 at $f = 0$, have the same gain and opposite phases,"
)

EQ474 = "\n".join([
    "$$",
    "\\left\\lvert \\frac{a}{a \\pm jf} \\right\\rvert = \\frac{1}{\\sqrt{1 + (f/a)^2}}, \\qquad",
    "\\arg \\frac{a}{a \\pm jf} = \\mp \\arctan\\frac{f}{a}, \\tag{474}",
    "$$",
])

S1184_B = (
    "the upper sign for the pole at $-a$, the lower for its mirror image. The droop at $f = 42243.8$ Hz, "
    "$-0.4322$ dB, is that of one pole with $10 \\log_{10}\\!\\left(1 + (f/a)^2\\right) = 0.4322$, so "
    "$(f/a)^2 = 10^{0.04322} - 1 = 0.10464$, $f/a = 0.32348$ and $a = 42243.8\\ \\mathrm{Hz}/0.32348 = 130.59$ kHz, "
    "whose phase there is $\\mp \\arctan 0.32348 = \\mp 17.93^\\circ$; the point's phase is $+18.01^\\circ$. From 5.3 "
    "to 47.4 kHz the points follow the mirror image's phase within 3.2° and its gain within 0.021 dB. For "
    "$f \\ll a$ the lead $\\arctan(f/a) \\approx f/a = 2\\pi f \\cdot 1/(2\\pi a)$ is that of an advance of "
    "$1/(2\\pi a)$ in time: the single pole in the right half-plane of the fit at the floor $10^{-3}$, at 92.13 kHz, "
    "stands at low frequencies for $1/(2\\pi \\times 92132\\ \\mathrm{Hz}) = 1.73$ µs."
)

FIG370 = "\n".join([
    "![Figure 370](figures/framework_pzfit_auto_advance.png)",
    "",
    wrap("*Figure 370. The E2x2's loop of Figure 369 from 5 to 85 kHz, its gain relative to 1 kHz and its phase as "
         "aligned, against one pole whose gain at 42.2 kHz equals the measured droop, $a = 130.59$ kHz (Eq. 474): at "
         "$-a$, stable, it lags; mirrored to $+a$ it leads as the points do up to 47 kHz. Beyond 42 kHz the "
         "converters' edge turns the phase down; the point at 95 kHz, $-12.7$ dB and $-232.7^\\circ$, lies outside the "
         "axes. Drawing: `scripts_archive/pz_fit/fig_pzfit_auto_advance.py`.*"),
])

S1184_C = (
    "Entered as a negative delay, an advance takes that pole's place (Table 300; "
    "`scripts_archive/pz_fit/pzfit_auto_advance.py`, `research_records/pz_fit/auto_advance.txt`). At the floor "
    "$10^{-3}$ the fit's pole in the right half-plane moves up as the advance grows, from 92.1 kHz with none to 107, "
    "130, 133 and 344 kHz with 1 to 4 µs, and with 5 µs, 0.96 frames at 192 kHz, the automatic fit is good at 8 "
    "poles and 7 zeros with $\\chi^2_\\nu = 1.21$, every pole in the left half-plane, within 0.026 dB and 0.142° of "
    "every point. At the floor 0 no advance helps: from 0 to 5 µs the climb ends at its bounds with two to five such "
    "poles."
)

S1184_D = (
    "The delay that the dialog fits starts from Eq. 460, the phase's slope over the region's top octave: here 53.3 to "
    "95 kHz, six points on the converters' edge, over which the unwrapped phase falls from $-344.9^\\circ$ to "
    "$-592.7^\\circ$. The start is $+14.7$ µs, 2.83 frames, of the wrong sign, and the refinement ends near it, at 7.2 "
    "to 14.7 µs (Table 299), with more poles in the right half-plane to make up the lead. Section 111.6 foresaw such "
    "a bias for a device whose phase still turns over the top octave."
)

S1184_E = (
    "Where the advance comes from, the fit cannot say. The phase is measured against the delay that the pilot found "
    "(Section 89.2), 907.36 frames or 4.73 ms in this run, which the alignment removes as the loop's latency; a "
    "response whose impulse response spreads on both sides of that instant, as a linear-phase filter's does about "
    "its centre, starts in part before $t = 0$ in this frame, which is an advance. For the curve fit only the sign "
    "matters: as aligned, the loop's response is that of no causal model without an advance."
)

TABLE300 = "\n".join([
    wrap("*Table 300. The automatic fit (Max Order to 20 poles and 20 zeros, all points) with an advance entered as "
         "a negative delay $T$, at the floor $10^{-3}$ and at the default floor 0: the outcome, the poles and zeros, "
         "$\\chi^2_\\nu$, the poles in the right half-plane, and the largest deviation from the points in gain and "
         "phase. Record: `research_records/pz_fit/auto_advance.txt`.*"),
    "",
    "| Floor | $T$ entered | Outcome | Poles / zeros | $\\chi^2_\\nu$ | Poles in the right half-plane | Largest "
    "deviation |",
    "|---|---|---|---|---|---|---|",
    "| $10^{-3}$ | 0 | Good | 8 / 8 | 0.923 | 1, at 92.1 kHz | 0.0134 dB, 0.104° |",
    "| $10^{-3}$ | $-1$ µs | Good | 8 / 8 | 0.776 | 1, at 107 kHz | 0.0134 dB, 0.060° |",
    "| $10^{-3}$ | $-2$ µs | Good | 8 / 8 | 0.870 | 1, at 130 kHz | 0.0134 dB, 0.091° |",
    "| $10^{-3}$ | $-3$ µs | Good | 8 / 7 | 1.13 | 1, at 133 kHz | 0.0146 dB, 0.119° |",
    "| $10^{-3}$ | $-4$ µs | Good | 8 / 7 | 1.21 | 1, at 344 kHz | 0.0268 dB, 0.144° |",
    "| $10^{-3}$ | $-5$ µs | Good | 8 / 7 | 1.21 | None | 0.0257 dB, 0.142° |",
    "| 0 | 0 to $-5$ µs | Bounds | 19 or 20 / 19 or 20 | 75 to 105 | 2 to 5 | 0.033 to 0.036 dB, 0.21 to 0.22° |",
])

S1185_INTRO = (
    "For this loop the automatic fit needs two changes to give a stable model that passes: a tolerance, and a way to "
    "the advance. They are the user's to choose, as cases; none is built. The examples for the exported scripts, not "
    "yet committed, carry this acquisition and will carry its automatic fit as chosen."
)

S1185_ITEMS = [
    "O1, the tolerance: the floor's default raised from 0, Section 111.16's case (2), its value a case: "
    "$3 \\times 10^{-4}$ (0.0026 dB and 0.017°; here good at 10 poles and 9 zeros, two poles on the right), "
    "$10^{-3}$ (0.0087 dB and 0.057°; good at 8 and 8, one pole on the right, within 0.013 dB of every point) or "
    "$10^{-2}$ (0.086 dB and 0.57°; good at 7 and 6, one pole on the right). The climb then stops where the user's "
    "question would: at a model good to about the floor, with no doublets, that holds between the points (Table "
    "298). A measurement whose noise lies above the floor does not feel it (Section 111.16). A measurement of high "
    "SNR whose model is exact, as Section 111.3's response C with its noise 100 dB down, is then fitted only to the "
    "floor, and its order may come out lower. $\\chi^2_\\nu$ then measures the fit against the floor where the floor "
    "exceeds the noise, which the status line would say. Alone, O1 leaves the pole on the right: the exported model "
    "is then unstable as a causal system, its step response grows without bound, and the time-domain example could "
    "show only its warning.",
    "O2, the advance: the delay fitted by default, from a start that the converters' edge does not bias. The start "
    "as a case: (a) Eq. 460's slope over the octave below the top octave; (b) the excess phase of De Tommasi and "
    "Gustavsen, the measured phase less the minimum phase computed from the gain [MP13, Eqs. (13) and (14)], which "
    "needs the gain beyond the band; (c) several starts, 0, Eq. 460's and a negative one, the best fit kept. Table "
    "300 shows that a stable fit near $-5$ µs exists at the floor $10^{-3}$; whether the refinement of Eq. 454 ends "
    "there from such a start is to be tried, in the Python reference first. The delay found is then negative for "
    "this loop, an advance against the alignment. The scripts of Section 116 pass $T$ to MATLAB's `zpk` as "
    "`InputDelay` and offer a Padé approximant in Python, both made for a delay, so they would have to treat a "
    "negative $T$ as the advance it is; whether `zpk` takes a negative `InputDelay` was not checked here, since the "
    "Control System Toolbox is not installed.",
    "O3, stable poles only: each reweighting pass moves a pole that comes out in the right half-plane to its mirror "
    "image, as vector fitting does [MP3, p. 1053], and the refinement keeps every pole's real part at or below 0. "
    "Every model is then stable. Without O2 the fit can then no longer make this loop's lead: the flipped and "
    "refined fits of Section 118.3 stayed stable only at $\\chi^2_\\nu$ from 94 to $4.3 \\times 10^{5}$, so the climb "
    "would end at its bounds or in more roots; with O2 it may pass. A loop gain measured by injection (Section 28), "
    "whose open-loop response may have poles on the right while the closed loop is stable, could no longer be "
    "fitted as it is, so O3 would be a setting.",
    "O4, a hint: the status line names the poles in the right half-plane and what they may stand for, an advance or "
    "a delay left unfitted, a band that holds a converter's edge, as Section 34.4 listed them. It changes no fit.",
]

S1185_END = (
    "The suggestion is O1 at $10^{-3}$, O2 tried in the Python reference first, O3 only as a setting off by default if "
    "O2 is not enough, and O4 in any case. With O1 and O2 the automatic fit would give this loop the stable model of "
    "Table 300's row at $-5$ µs if the refinement finds it from the new start; that it does is to be measured."
)


def section118():
    parts = [
        "## 118. The automatic curve fit on a measured loop needs a tolerance, and an advance in place of its "
        "unstable poles",
        wrap(INTRO),
        "### 118.1 With the dialog's defaults the fit ends at its bounds, 0.036 dB from the points but 10 to 24 "
        "times their noise",
        wrap(S1181_A),
        wrap(S1181_B),
        TABLE297,
        FIG369,
        "### 118.2 The closest fit cannot be refined at its own orders, and its extra roots follow the points, not the "
        "response",
        wrap(S1182_A),
        bullets(S1182_ITEMS),
        TABLE298,
        "### 118.3 With the tolerance raised the fit passes, but every passing fit keeps poles in the right half-plane",
        wrap(S1183_A),
        wrap(S1183_B),
        TABLE299,
        "### 118.4 The right-half-plane poles stand for an advance of about a frame, which the fitted delay's start "
        "misses",
        wrap(S1184_A),
        EQ474,
        wrap(S1184_B),
        FIG370,
        wrap(S1184_C),
        TABLE300,
        wrap(S1184_D),
        wrap(S1184_E),
        "### 118.5 What could change",
        wrap(S1185_INTRO),
        bullets(S1185_ITEMS),
        wrap(S1185_END),
    ]
    return "\n\n".join(parts)


def edit_plan(text):
    for item in ("\n## 118.", "\\tag{474}", "*Table 297.", "*Table 300.", "*Figure 369.", "*Figure 370."):
        assert item not in text, item
    return text.rstrip("\n") + "\n\n" + section118() + "\n"


ROWS = [
    ("`pz_fit/pzfit_auto_loopback.py`",
     "Plan Section 118: the automatic fit of the E2x2's loop measured from 1 Hz to 95 kHz, with the dialog's defaults "
     "and its deviation per band against the noise, then with the floor from 1e-4 to 1e-2 without and with the delay "
     "fitted (the poles in the right half-plane located), then each passing fit flipped to the left half-plane and "
     "refined; by `pzfit_check --reply`. Arguments: the acquisition (ignored `research_records/pz_fit/local/`) and "
     "the `pzfit_check` program.", "Check"),
    ("`pz_fit/pzfit_auto_refine.py`",
     "Plan Section 118.2, the user's question whether 0.04 dB is good and the fit refinable at its orders: the "
     "defaults' fit refined until it stops, its near-cancelling pairs, the fit at the floor 1e-3 judged against the "
     "noise, and both made on the even-numbered points and judged on the odd-numbered ones; chi2/nu checked against "
     "the gateway's. Arguments as above.", "Check"),
    ("`pz_fit/pzfit_auto_advance.py`",
     "Plan Section 118.4: Eq. 460's start over the top octave, and the automatic fit with an advance entered as a "
     "negative delay from 0 to -5 us at the floors 1e-3 and 0. Arguments as above.", "Check"),
    ("`pz_fit/fig_pzfit_auto_loopback.py`",
     "Plan Figure 369: each point's deviation from the automatic fit at the floors 0 and 1e-3 against its noise and "
     "the floor; the PDF to the ignored `research_records/pz_fit/local/`. Argument: the `pzfit_check` program.",
     "Plan"),
    ("`pz_fit/fig_pzfit_auto_advance.py`",
     "Plan Figure 370: the loop's gain and phase from 5 to 85 kHz against one pole at -a and its mirror image at +a "
     "(Eq. 474); the PDF to the ignored `research_records/pz_fit/local/`.", "Plan"),
    ("`pz_fit/notes_pzfit_auto.py`",
     "Plan Section 118 (Eq. 474, Tables 297 to 300, Figures 369 and 370) and these rows; each edit a function of the "
     "text, which the commit applies to the committed versions.", "Historical"),
    ("`pz_fit/commit_pzfit_auto.py`",
     "The commit of Section 118, its scripts, records and figures through a temporary index; the plan and this README "
     "as their committed versions with these edits alone.", "Historical"),
]


def edit_readme(text):
    lines = text.split("\n")
    at = [i for i, ln in enumerate(lines) if ln.startswith("| `pz_fit/commit_pzfit_delete_audit.py` |")]
    assert len(at) == 1 and not any(ln.startswith("| " + ROWS[0][0]) for ln in lines)
    lines[at[0] + 1:at[0] + 1] = [f"| {a} | {b} | {c} |" for a, b, c in ROWS]
    return "\n".join(lines)


def edited(path, fn):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    new = fn(raw.replace("\r\n", "\n"))
    return (new.replace("\n", "\r\n") if crlf else new).encode("utf-8")


def preview(out_path):
    """The section alone, for the checks, without touching the shared files."""
    Path(out_path).write_text(section118() + "\n", encoding="utf-8", newline="\n")


def main():
    import sys
    if len(sys.argv) > 2 and sys.argv[1] == "--preview":
        preview(sys.argv[2])
        text = section118()
        over = [ln for ln in text.split("\n") if len(ln) > WIDTH and not ln.startswith("|")]
        print(f"Section 118 previewed; lines over {WIDTH} outside tables: {len(over)}")
        for ln in over:
            print("  " + ln)
        return
    out = {path: edited(path, fn) for path, fn in ((PLAN, edit_plan), (README, edit_readme))}
    for path, data in out.items():
        path.write_bytes(data)
    text = PLAN.read_bytes().decode("utf-8").replace("\r\n", "\n")
    sec = text[text.index("\n## 118."):]
    over = [ln for ln in sec.split("\n") if len(ln) > WIDTH and not ln.startswith("|")]
    print(f"Section 118 placed and the README rows written; lines over {WIDTH} outside tables: {len(over)}")
    for ln in over:
        print("  " + ln)


if __name__ == "__main__":
    main()
