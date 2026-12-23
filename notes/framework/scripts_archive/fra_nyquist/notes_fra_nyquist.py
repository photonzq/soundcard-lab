"""Plan Section 144: a Nyquist pop-up for the FRA page (design and cases, nothing built). The user asked: "plan for
adding Nyquest plot for the FRA data, shoudl be simple fe only thing that can be done in a pop up dialog box"; told
that the page has one (Section 51.6), the user chose "Pop-up with more": keep the panel, add a pop-up that overlays
every measurement shown, marks frequencies along the curves and can draw the curve fit's response. Each edit of a
shared file (the plan, the archive README, .gitignore) is a function of its text, which commit_fra_nyquist.py applies
to the committed versions; the working files get the same edits right before the commit.

Run:  python notes_fra_nyquist.py --preview OUT.md   (the section alone, for the checks)
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pz_fit"))
from notes_pzfit_auto import bullets, wrap  # noqa: E402

HEAD = ("## 144. A Nyquist pop-up for the FRA page: every measurement shown, marks of frequency and the fit's response "
        "(design)")

INTRO = (
    "The user asked for a Nyquist plot of the FRA data: \"plan for adding Nyquest plot for the FRA data, shoudl be "
    "simple fe only thing that can be done in a pop up dialog box\". The FRA page already has one (Section 51.6): "
    "with the Loop plot list on Nyquist, a panel under the phase plot draws the measurement picked last. Told so, the "
    "user chose to keep that panel and add a pop-up that shows more: every measurement shown in the history, marks of "
    "frequency along the curves, and the curve fit's response. This section sets out what the panel does "
    "(Section 144.1), the pop-up as the page's own data allow it, in the front end alone (Section 144.2, Figure 422, "
    "Table 344, Figure 423), and the cases for the user (Section 144.3). Nothing is built."
)

S1_HEAD = "### 144.1 The Loop plot panel draws the measurement picked last, on a view that holds the unit circle"

S1_ITEMS = [
    "It draws H1 of the measurement picked last, and H2 beside it for a stepped run with a reference input "
    "(`drawPolar` and `loopPoints` in `frontend/web/fra.js`), its gain in the page's units (V/V with a calibration, "
    "FS/FS otherwise) with the loop margins' shift, as $\\mathrm{Re}\\,H = 10^{G/20} \\cos\\varphi$ and "
    "$\\mathrm{Im}\\,H = 10^{G/20} \\sin\\varphi$ from each point's gain $G$ in dB and phase $\\varphi$; the unit "
    "circle; the critical point, $-1$, or $+1$ when Loop margins is Unstable at 0°; the first and the last frequency "
    "at the curve's ends; the page's cursor with its real and imaginary parts; and the point nearest the critical "
    "point with the sensitivity's peak.",
    "Its Range list holds All points, ±2, ±5 and ±20. All points makes the view's half-width 1.1 times the larger of "
    "1.2 and the curve's reach, rounded up, so the view always holds the unit circle. A response far below 1 is then "
    "a dot at the origin: the E2x2's loop on the FRA page, at most 0.021 FS/FS, spans 1.4 % of the view's half-width "
    "(Figure 423a). The zoom can enlarge it, but no Range fits the view to the curve.",
    "It draws no other measurement of the history, not the curve fit, and no frequency between the curve's ends.",
]

S2_HEAD = "### 144.2 The pop-up draws what the page already holds, with no message to the gateway"

S2_A = "The pop-up would take everything from the page (Figure 422):"

S2_ITEMS = [
    "every measurement shown in the history, in its colour, H2 dashed beside H1 and the one picked last on top, as the "
    "magnitude and phase plots draw them (`FraHistory.shown()`, `historyColourVar`);",
    "each one's gain as the 1k Norm switch shows it (`shownResult`), and relative to the reference when one is "
    "marked (`relativeTo` against `refCurve`), as on the magnitude and phase plots;",
    "the curve fit's response for the measurement picked last (`fitOverlay`), dashed in the text's colour, as the "
    "magnitude and phase plots draw it;",
    "the critical point from the Loop margins list, the page's cursor and the gain's units (`gainScale`).",
]

S2_B = (
    "From each point's gain and phase it draws the real and imaginary parts, as the panel does, on equal scales with "
    "the panel's zoom rules. It would be a new file, `fra_nyquist.js`, mounted as `fra_decay.js` is (a `mount` with "
    "the page's accessors), opened by a button, in a non-modal dialog of the class `floating` with its title bar, "
    "Close and Escape (interfaces.md, Section 9.10), and a few lines of `fra.css`. The page would redraw it as it "
    "redraws the magnitude plot: when the history, a switch, the reference, the fit or the cursor changes, and while a "
    "run's partial results arrive. Table 344 lists its parts."
)

TABLE = "\n".join([
    wrap("*Table 344. The parts of the Nyquist pop-up, what each shows and where it comes from in the page as it is "
         "(`frontend/web/fra.js` unless named).*"),
    "",
    "| Part | What it shows | From | Reused or new |",
    "|---|---|---|---|",
    "| Curves | Every measurement shown, in its colour; H2 dashed beside H1; the one picked last on top | "
    "`FraHistory.shown()`, `historyColourVar`, `shownResult` | Reused, as the magnitude plot draws them |",
    "| Relative to the reference | Each measurement over the reference at its own frequencies | `relativeTo`, "
    "`refCurve` | Reused |",
    "| The fit's response | The curve fit of the measurement picked last, dashed | `fitOverlay` (`fra_fit.js`) | "
    "Reused |",
    "| Marks of frequency | A dot at each decade along each curve, labelled on the curve of the one picked last | "
    "Interpolated against log f between the two points around it | New |",
    "| View | Equal scales; a Range list with a view fitted to the curves; the zoom | The panel's rules (`Zoom` with "
    "equal scales) | New Range entry; zoom reused |",
    "| Unit circle and critical point | The circle; -1, or +1 when unstable at 0° | `criticalMark`, Loop margins | "
    "Reused |",
    "| Readout | The measurement's number, H1 or H2, the frequency, Re and Im, the gain and the phase | The page's "
    "cursor (Section 144.3) | New, from the panel's |",
    "| Opening | A button, Nyquist… | `fra.html` | New |",
])

FIG_FLOW = (
    "![Figure 422](figures/framework_fra_nyquist_flow.png)\n\n"
    + wrap("*Figure 422. What the Nyquist pop-up would draw and where each part comes from: the measurements shown in "
           "the history, each one's gain as the 1k Norm switch shows it, relative to the reference when one is "
           "marked, the curve fit's response of the one picked last, and the critical point from the loop margins. "
           "Only the real and imaginary parts and the pop-up itself are new.*")
)

S2_C = (
    "Figure 423 draws the E2x2's loop as the FRA page measured it, with its automatic fit "
    "(`frontend/examples/fra_loopback_e2x2.py`), as the panel draws it (a) and as the pop-up would (b). Two things "
    "show there. In a flat band the curve stands still, so the marks of 100 Hz, 1 kHz and 10 kHz crowd at the right of "
    "(b); there the readout gives the frequency. Where the measurement's points are sparse, as above 20 kHz, its "
    "straight segments cut across the path that the fit's response, drawn at a finer step of frequency, shows."
)

FIG_EXAMPLE = (
    "![Figure 423](figures/framework_fra_nyquist_example.png)\n\n"
    + wrap("*Figure 423. The E2x2's loop measured on the FRA page, 100 points from 1 Hz to 95 kHz, and its automatic "
           "fit. (a) As the Loop plot panel draws it with Range on All points: the view holds the unit circle and "
           "the critical point, and the loop, at most 0.021 FS/FS, is a dot at the origin. (b) As the pop-up would "
           "draw it with the view fitted to the curves: the measurement, the fit's response dashed, and a dot at each "
           "decade of frequency.*")
)

S3_HEAD = "### 144.3 The cases for the user"

S3_ITEMS = [
    "**Where it opens.** (a) A button Nyquist… in the phase plot's heading beside the Loop plot list, always there; "
    "(b) a button in the Loop plot panel's heading, there only while the Loop plot list is on.",
    "**The Range list's first choice.** (a) The view fitted to the curves, for any response; (b) the view that holds "
    "the unit circle, as the panel's All points, for an open-loop response. The list holds both, with ±2, ±5 and ±20; "
    "the choice fitted to the curves could also go into the panel's list.",
    "**The marks of frequency.** (a) Each decade; (b) 1, 2 and 5 in each decade; (c) none. In each case the curve of "
    "the measurement picked last carries the labels and the others carry dots in their colours.",
    "**Which fit.** (a) The fit of the measurement picked last, as the magnitude and phase plots draw it; (b) each "
    "measurement's own fit where it has one, which the history keeps with it, at the cost of evaluating each table.",
    "**The readout.** (a) At the page's cursor, as the panel's, a click near a curve moving the page's cursor; (b) the "
    "point nearest the pointer, on any curve.",
    "**Saving.** (a) Nothing; (b) Save CSV with the frequency, the real and the imaginary part of each curve; (c) Save "
    "PNG of the plot.",
]

S3_B = (
    "Recommendation: 1a, so that the pop-up needs no panel; 2a with both in the list, since most FRA responses are far "
    "from 1; 3a; 4a and 5a, as the plots beside it do; 6a at first. Nichols stays in the panel alone."
)


def section():
    parts = [HEAD, wrap(INTRO), S1_HEAD, bullets(S1_ITEMS), S2_HEAD, wrap(S2_A), bullets(S2_ITEMS), wrap(S2_B),
             FIG_FLOW, TABLE, wrap(S2_C), FIG_EXAMPLE, S3_HEAD, "\n".join(
                 wrap(f"{n}. {t}", "", "   ") for n, t in enumerate(S3_ITEMS, 1)), wrap(S3_B)]
    return "\n\n".join(parts)


def edit_plan(text):
    assert "\n## 144." not in text, "Section 144 is already in the plan"
    assert "\n## 143." in text
    return text.rstrip("\n") + "\n\n" + section() + "\n"


ROWS = [
    "## A Nyquist pop-up for the FRA page (`fra_nyquist/`, plan Section 144)",
    "",
    "| Script | Purpose | Output |",
    "|---|---|---|",
    "| `fra_nyquist/fig_fra_nyquist.py` | Figure 422, the pop-up's sources in the page (with `flow_style.py`'s "
    "layout check), and Figure 423, the E2x2's loop of `frontend/examples/fra_loopback_e2x2.py` as the Loop plot panel "
    "draws it and as the pop-up would, with the fit's response and a mark at each decade. | "
    "`../figures/framework_fra_nyquist_*.png`; the PDFs in `../research_records/fra_nyquist/local/` |",
    "| `fra_nyquist/notes_fra_nyquist.py` | Plan Section 144 and these rows; each edit a function of the text. "
    "`--preview OUT.md` writes the section alone. | Historical |",
    "| `fra_nyquist/commit_fra_nyquist.py` | The commit of Section 144, its figures and scripts through a temporary "
    "index: the plan, this README and `.gitignore` as main's versions with these edits alone. | Historical |",
]


def edit_readme(text):
    assert "(`fra_nyquist/`" not in text
    return text.rstrip("\n") + "\n\n" + "\n".join(ROWS) + "\n"


IGNORE = "notes/framework/research_records/fra_nyquist/local/"


def edit_gitignore(text):
    assert IGNORE not in text
    return text.rstrip("\n") + "\n" + IGNORE + "\n"


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--preview":
        Path(sys.argv[2]).write_text(section() + "\n", encoding="utf-8", newline="\n")
        print("preview written")
    else:
        print(__doc__)
