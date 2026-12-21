"""Plan Sections 120 and 121, the user's choices of Section 118.5 as built ("let's take O1: set limit to 3e-3, O2: yes,
O3: as an option, controlled by a tickbox", then "default to on") and the examples for the exported scripts as shipped:
Section 120 (Eq. 476, Table 302, Figure 372) and Section 121 (Eqs. 477 and 478, Table 303, Figure 373); in Section 118
the citations of reference MP3 made precise (the user: citations "MUST carry more complete title or journal
infomation or DOI link", "ideally down to which equation") and 118.5's heading pointed here; Table 294's rows of
region_hz and of the MATLAB model's delay; interfaces.md Section 13.9; BUILDING.md's package; the archive README's
rows. Each edit of a shared file is a function of its text, so that the commit applies the same edits to the
committed versions; the working files get them right before the commit.

Run:  python notes_pzfit_defaults_built.py              (writes the shared files)
      python notes_pzfit_defaults_built.py --preview OUT.md   (Sections 120 and 121 alone)
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from notes_pzfit_auto import WIDTH, bullets, edited, wrap  # noqa: E402

FW = HERE.parents[1]
REPO = HERE.parents[3]
PLAN = FW / "framework_plan.md"
README = FW / "scripts_archive" / "README.md"
INTERFACES = FW / "interfaces.md"
BUILDING = REPO / "BUILDING.md"
MP3_AT = "[MP3, Section 2, after Eq. (8), p. 1053]"


def replace_once(text, old, new):
    assert text.count(old) == 1, old[:80]
    return text.replace(old, new)


# ---- Section 120 --------------------------------------------------------------------------------------------------
S120_INTRO = (
    "The user chose among Section 118.5's options: \"let's take O1: set limit to 3e-3, O2: yes, O3: as an option, "
    "controlled by a tickbox\", and for the tick box, \"default to on\". This section gives what was built, the start "
    "of the fitted delay that O2 left open, chosen by measuring the ways on the loop and on Section 111.3's responses, "
    "and the checks. With nothing set by hand, the automatic fit now gives the E2x2's loop a stable model of 8 poles "
    "and 7 zeros within 0.019 dB of every point (Figure 372)."
)

S1201_ITEMS = [
    "The floor of Eq. 459 is 0.003 by default, 0.026 dB and 0.17°: in the dialog (`DEFAULTS` in `fra_fit.js`), in the "
    "gateway (`PzSettings` in `pz_fit.h`), in the store's defaults (`state_defaults.inc`) and in the Python reference "
    "(`pzfit_reference.py`). This settles Section 111.16's question of the floor's default, at three times the value "
    "suggested there.",
    "The delay is fitted by default, from three starts (Section 120.2).",
    "Stable poles: the tick box Stable poles in the dialog's new row Stability, on by default, and the setting "
    "`stable` (true by default) in the request, the store, the presets and the reply's `settings` (interfaces.md, "
    "Section 13.8). With it on, the reweighted fit's poles in the right half-plane are moved to their mirror images, "
    f"their real parts' signs changed, as vector fitting does {MP3_AT}, and the refinement of Eq. 454 bounds every "
    "free pole's real part at 0 (`flipped` and `refine` in `pz_fit.cpp`); a Refine's start is flipped the same way, "
    "and fixed poles stay as entered.",
]

S1201_B = (
    "The flip needs doing only once, after the reweighting: a pole $p$ and its mirror image $-\\bar{p}$ lie at the "
    "same distance from every point $jf$,"
)

EQ476 = "\n".join([
    "$$",
    "\\lvert jf - p \\rvert^2 = (\\mathrm{Re}\\,p)^2 + (f - \\mathrm{Im}\\,p)^2 = \\lvert jf - (-\\bar{p}) \\rvert^2,"
    " \\tag{476}",
    "$$",
])

S1201_C = (
    "so the weights of Eq. 451, $w_m / \\lvert D(x_m) \\rvert^2$, are the same with either, and the passes run as "
    "before. The zeros are left to the refinement: fitting them again to the flipped poles first did no better on the "
    "loop and failed on response B, at its bounds with $\\chi^2_\\nu = 840$ "
    "(`scripts_archive/pz_fit/pzfit_stable_proto.py`, `research_records/pz_fit/stable_proto.txt`)."
)

S1202_A = (
    "Eq. 460 takes the delay's start from the phase's slope over the region's top octave. With the poles held "
    "stable, the start decides where the climb ends. On the loop the top octave holds the converters' edge, and its "
    "start of +14.7 µs leads the climb to 12 poles and 12 zeros. No one start serves every response (Table 302): the "
    "octave below the top serves the loop and A but leaves B and E at their bounds; 0 serves the loop, B, C and E but "
    "not A, whose 0.25 ms it cannot reach; the top octave serves A and B but leaves E at its bounds. The three starts "
    "are therefore all made, Eq. 460 over the top octave, over the octave below it, and 0, each once and each a whole "
    "fit, and Max Order's own rule picks among them: a good fit before one that is not, among the good ones the fewest "
    "free roots and then the lower score, among the others the lower score; a tie goes to the earlier start "
    "(`delay_starts` and `rank` in `pz_fit.cpp`). Over the loop and the five responses the rule keeps the right fit "
    "every time, at the price of three climbs instead of one: on the loop 32 fits instead of 10."
)

TABLE302 = "\n".join([
    wrap("*Table 302. The automatic fit with stable poles and the delay fitted from each start alone, and the fit the "
         "rule keeps: the outcome, the free poles / zeros and the delay found. The loop is Section 118's; A to E are "
         "Section 111.3's responses, whose own models are A 3/1 with a delay of 0.25 ms, B 10/9, C 8/0, D 2/0 and E "
         "20/19, all without a delay but A's. Record: `research_records/pz_fit/stable_proto_chosen.txt`, Python "
         "(`pzfit_stable_proto.py`).*"),
    "",
    "| Data, floor | Top octave (Eq. 460) | Octave below it | 0 | Kept |",
    "|---|---|---|---|---|",
    "| Loop, 0.003 | Good, 12 / 12, $-8.29$ µs | Good, 8 / 7, $-5.32$ µs | Good, 8 / 8, $-4.76$ µs | 8 / 7, the octave "
    "below |",
    "| Loop, 0 | Bounds, $\\chi^2_\\nu = 1753$ | Bounds, $\\chi^2_\\nu = 352$ | Bounds, $\\chi^2_\\nu = 358$ "
    "| The octave "
    "below, the closest |",
    "| A, 0 | Good, 3 / 1, 250 µs | Good, 3 / 1, 250 µs | Good, 13 / 13, 61.7 µs | 3 / 1, the top octave |",
    "| B, 0 | Good, 10 / 9, 0.09 µs | Bounds, $\\chi^2_\\nu = 870$ | Good, 10 / 9, 0.09 µs | 10 / 9, the top octave |",
    "| C, 0 | Good, 8 / 4, $-78$ µs | Good, 8 / 4, $-85.5$ µs | Good, 8 / 0, 0.03 µs | 8 / 0, the start 0 |",
    "| C, 0.003 | Good, 7 / 2, 72.9 µs | Good, 7 / 2, 72.9 µs | Good, 7 / 2, 72.9 µs | 7 / 2, the top octave |",
    "| D, 0 | Good, 2 / 0, $-1.47$ µs | Good, 2 / 0, $-1.47$ µs | Good, 2 / 0, $-1.47$ µs | 2 / 0, the top octave |",
    "| E, 0 | Bounds, $\\chi^2_\\nu = 1886$ | Bounds, $\\chi^2_\\nu = 3348$ | Good, 20 / 19, 0.003 µs | 20 / "
    "19, the start "
    "0 |",
])

S1202_B = (
    "C at the floor 0.003 comes out at 7 poles and 2 zeros with a delay of 72.9 µs rather than its own 8 poles: its "
    "noise lies 100 dB down, and the floor admits that model, as Section 118.5 foresaw for a measurement of high SNR "
    "whose model is exact."
)

S1203_A = (
    "With nothing set by hand the dialog sends Max Order to 20 poles and 20 zeros, the floor 0.003, the delay fitted "
    "and stable poles, and the gateway's fit ends good at 8 poles and 7 zeros, $\\chi^2_\\nu = 0.13$, "
    "$T = -5.32$ µs, every pole in the left half-plane, within 0.0189 dB and 0.166° of every point, 0.0062 dB and "
    "0.043° rms (Figure 372; `scripts_archive/fra_export/fra_example_export.py`). The poles are a double real pole at "
    "$-1.2378$ Hz and a real one at $-3.8437$ Hz, the loop's high-pass, with a real zero at $-0.308$ Hz and a pair at "
    "0.314 Hz in the right half-plane near 0 Hz, as Section 111.16 found; and pairs at 91.9 kHz ($Q$ 6.67) and "
    "95.4 kHz ($Q$ 1.28) and a real pole at $-185$ kHz, the converters' edge, with zero pairs in the right half-plane "
    "at 92.7 and 95.0 kHz. Zeros may lie on either side; only the poles decide stability. The advance of 5.32 µs, "
    "about one frame, is close to the 5 µs that Table 300 entered by hand. A double pole is what a pair gives when the "
    "refinement brings it to the real axis, where the bound of its imaginary part holds it; Section 121.3 takes it "
    "into the time-domain example."
)

FIG372 = "\n".join([
    "![Figure 372](figures/framework_pzfit_defaults.png)",
    "",
    wrap("*Figure 372. The E2x2's loop of Figure 369: each point's deviation from the automatic fit with the dialog's "
         "old defaults (the floor 0, no delay, the poles free: at the bounds, 20 poles and 20 zeros, 4 poles in the "
         "right half-plane) and with its new ones (the floor 0.003, the delay fitted from three starts, stable poles: "
         "good, 8 poles and 7 zeros, $T = -5.32$ µs, none on the right), against the point's noise "
         "$10^{-\\mathrm{SNR}/20}$ and the floor 0.003. Drawing: `scripts_archive/pz_fit/fig_pzfit_defaults.py`.*"),
])

S1204_ITEMS = [
    "`gateway/checks/pzfit_check.cpp`, 432 checks, none failed. The Python reference was made again with six runs "
    "more: the defaults on A and on C, Fixed Order from the three starts, A with 0.25 ms of advance left (its delay "
    "entered as 0.5 ms) with the poles free and held stable, C at the floor 0 from the three starts, and a Refine with "
    "stable poles from a table with poles on the right. Two rules more: with the poles free the advanced fit has 12 "
    "poles on the right, held stable none. Four runs climb through ill-conditioned fits, whose scores far above 1 "
    "differ between Python and C++ as each lands in a different flat valley of Eq. 454; for them the check judges each "
    "step's verdict, good or not, and the fit kept, and reports the scores (`strict_steps` in the reference).",
    "`fra_check` (192), `preset_check` (129: the store's new fit defaults; a preset's `stable` known to the loader), "
    "`fra_page_check.js`, `fra_fit_check.js`, `fra_export_check.js`, and the dialog's headless check "
    "(`pzfit_dialog_render.py`): the page sends the floor 0.003 and `stable` true, and the flows run as before.",
    "What the change does to settings kept earlier: the store lives with the gateway, so a gateway started anew has "
    "the new defaults. A preset saved before carries its floor and delay as saved and no `stable`, so loading it "
    "leaves the store's `stable` as it is, true by default.",
]

# ---- Section 121 --------------------------------------------------------------------------------------------------
S121_INTRO = (
    "The user asked for \"example scripts in python to use the exported python\", to \"put the examples to the release "
    "pkg\", and for an example that would \"take an actual acquisition of the loopback\". They are built: "
    "`frontend/examples/` holds two examples and the loop's acquisition with its automatic fit (Section 120.3) as the "
    "FRA page saves them, and the package installs them in its folder `examples/` beside `rest_example.py`."
)

TABLE303 = "\n".join([
    wrap("*Table 303. The examples' folder as the package installs it, and what each file gives on the bundled "
         "acquisition.*"),
    "",
    "| File | What it is | On the bundled file |",
    "|---|---|---|",
    "| `README.txt` | What the examples do, how to run them, the packages they need | |",
    "| `fra_loopback_e2x2.py` | The loop's stepped-sine acquisition, 100 points from 1 Hz to 95 kHz, with its "
    "automatic "
    "fit, written by the FRA page's Save .py (`scripts_archive/fra_export/fra_example_export.py`) | 8 poles and 7 "
    "zeros, $T = -5.32$ µs |",
    "| `fra_script_bode.py` | The data and the model in gain and phase, and the model's deviation within the band it "
    "was fitted over (`region_hz`); several files at once | Within 0.0189 dB and 0.166° (Figure 373) |",
    "| `fra_script_lti.py` | The roots with $f_0$, $Q$ and their half-plane; SciPy's response of `(z, p, k)` with the "
    "delay against `H_model`; the step response from the partial fractions, the delay as a shift and as a Padé "
    "approximant for $T \\ge 0$; python-control where it is installed | $1.2 \\times 10^{-16}$ against `H_model`; the "
    "partial fractions within $2.7 \\times 10^{-13}$ |",
    "| `rest_example.py` | The REST routes (interfaces.md, Section 39), there before | |",
])

FIG373 = "\n".join([
    "![Figure 373](figures/framework_fra_examples_bode.png)",
    "",
    wrap("*Figure 373. The bundled file as `frontend/examples/fra_script_bode.py --save` draws it: the loop's gain and "
         "phase, measured (points) and the automatic fit's model (line), and the model over the data in gain and in "
         "phase within the band it was fitted over, 1 Hz to 95 kHz (dotted).*"),
])

S1212_ITEMS = [
    "`region_hz`, the band the table was fitted over, `[lo, hi]` in MATLAB and `(lo, hi)` in Python, NaN without one "
    "(Table 294's new row).",
    "The model's delay in MATLAB goes into `sys = zpk(z, p, k, 'InputDelay', T)` only when $T \\ge 0$. A negative "
    "$T$ is an advance (Section 118.4), which no causal model holds: `sys` leaves it out and `H_model` keeps "
    "it, and the "
    "Python comment says that a Padé approximant serves $T \\ge 0$ only. Whether MATLAB's `zpk` would take a negative "
    "`InputDelay` was not checked here, since the Control System Toolbox is not installed.",
    "The comment lines name no notes of the repository, as the user asked: \"do not mention (framework_plan.md, "
    "Sections 113 and 116) in the generated code\"; \"Eq. 449 of framework_plan.md\" went with them, and "
    "`fra_export_check.js` now checks it.",
    "The data's sentence, which the user found hard to read, is now two plain sentences: \"The data: H1 as the table "
    "was fitted to it.\" and \"The gain is divided by its value at 1 kHz (the 1k Norm switch), which raises it by "
    "33.6625 dB; the phase is as measured.\" Over a reference, and for a run normalized when measured, the same in "
    "steps of their own.",
    "The setup's line names the poles' setting: \"poles held in the left half-plane\" or \"poles free in either "
    "half-plane\".",
]

S1213_A = (
    "The time-domain example took only distinct poles, and the automatic fit gives the loop a double one. Its partial "
    "fractions now take a pole $p$ of any multiplicity $m$: the terms $r_j / (s - p)^j$ for $j = 1$ to $m$, with "
    "$G(s) = H(s)\\,(s - p)^m$ and"
)

EQ477 = "\n".join([
    "$$",
    "\\begin{aligned}",
    "r_{m-n} &= \\frac{G^{(n)}(p)}{n!}, \\qquad G^{(n)} = G\\,a_n, \\qquad a_0 = 1, \\qquad",
    "a_n = \\sum_{i=1}^{n} \\binom{n-1}{i-1} L_i\\, a_{n-i}, \\\\",
    "L_i &= (-1)^{i-1} (i-1)! \\left[ \\sum_z \\frac{1}{(p - z)^i} - \\sum_q \\frac{1}{(p - q)^i} \\right],",
    "\\end{aligned} \\tag{477}",
    "$$",
])

S1213_B = (
    "the $L_i$ being the derivatives of $\\ln G$ at $p$, sums over the zeros $z$ and the other poles $q$, and $a_n$ "
    "the complete Bell polynomials of them, so that nothing passes through a polynomial's coefficients, which roots "
    "from 1 Hz to 185 kHz would make useless. The step response of each term is $r_j I_j(t)$, with"
)

EQ478 = "\n".join([
    "$$",
    "I_j(t) = \\int_0^t \\frac{\\tau^{j-1} e^{p\\tau}}{(j-1)!}\\,\\mathrm{d}\\tau, \\qquad",
    "I_1 = \\frac{e^{pt} - 1}{p}, \\qquad",
    "I_j = \\frac{1}{p} \\left[ \\frac{t^{j-1} e^{pt}}{(j-1)!} - I_{j-1} \\right], \\tag{478}",
    "$$",
])

S1213_C = (
    "by parts. Summed again at the file's frequencies, the partial fractions of the bundled file, its double pole at "
    "$-1.2378$ Hz among them, agree with SciPy's response of `(z, p, k)` within $2.7 \\times 10^{-13}$."
)

S1214_ITEMS = [
    "`CMakeLists.txt` installs `frontend/examples/` (its `.py` files and `README.txt`) as `examples/`; the package "
    "READMEs for Windows and Linux gain a part on MATLAB and Python; `package_check_windows.py` and "
    "`package_check_linux.py` look for the five files; `BUILDING.md` names the folder.",
    "`fra_export_check.js` checks `region_hz`, the MATLAB delay's two branches and that the scripts name no notes; "
    "`fra_page_check.js` the data's new sentence; both examples ran on the bundled file as Table 303 gives.",
]


def section120():
    return "\n\n".join([
        "## 120. The curve fit's new defaults as built: the floor 0.003, the delay fitted from three starts, "
        "and stable "
        "poles",
        wrap(S120_INTRO),
        "### 120.1 The floor, the delay and the stable poles",
        bullets(S1201_ITEMS),
        wrap(S1201_B),
        EQ476,
        wrap(S1201_C),
        "### 120.2 The delay fitted from three starts, the fit with the fewest roots kept",
        wrap(S1202_A),
        TABLE302,
        wrap(S1202_B),
        "### 120.3 The loop's automatic fit: 8 poles and 7 zeros, all stable, and an advance of 5.32 µs",
        wrap(S1203_A),
        FIG372,
        "### 120.4 The checks",
        bullets(S1204_ITEMS),
    ])


def section121():
    return "\n\n".join([
        "## 121. The examples for the exported scripts, shipped in the release package",
        wrap(S121_INTRO),
        "### 121.1 Two examples and the loop's acquisition with its automatic fit",
        TABLE303,
        FIG373,
        "### 121.2 What changed in the scripts the page writes",
        bullets(S1212_ITEMS),
        "### 121.3 Partial fractions with a pole of any multiplicity",
        wrap(S1213_A),
        EQ477,
        wrap(S1213_B),
        EQ478,
        wrap(S1213_C),
        "### 121.4 The package and the checks",
        bullets(S1214_ITEMS),
    ])


def rewrap_paragraph(text, start, fix):
    """The paragraph that begins with start, unwrapped, fixed by fix, and wrapped again."""
    i = text.index(start)
    j = text.index("\n\n", i)
    flat = " ".join(text[i:j].split("\n"))
    return text[:i] + wrap(fix(flat)) + text[j:]


def rewrap_bullet(text, start, fix):
    """The bullet that begins with start, unwrapped, fixed by fix, and wrapped again."""
    i = text.index(start)
    j = text.index("\n- ", i + 1)
    flat = " ".join(ln.strip() for ln in text[i + 2:j].split("\n"))
    return text[:i] + wrap(fix(flat), "- ", "  ") + text[j:]


def edit_plan_fit(text):
    """The first commit's: Section 118's citations and heading, and Section 120."""
    for item in ("\n## 120.", "\\tag{476}", "*Table 302.", "*Figure 372."):
        assert item not in text, item
    # Section 118: MP3 down to its equation, and 118.5 pointed here
    cite = lambda s: replace_once(s, "[MP3, p. 1053]", MP3_AT)  # noqa: E731
    text = rewrap_paragraph(text, "Nor does a stable model lie near any of them.", cite)
    text = rewrap_bullet(text, "- O3, stable poles only:", cite)
    text = replace_once(text, "\n### 118.5 What could change\n",
                        "\n### 118.5 What could change (O1 with the floor 0.003, O2 and O3 built, Section 120)\n")
    return text.rstrip("\n") + "\n\n" + section120() + "\n"


def edit_plan_examples(text):
    """The second commit's: Table 294's rows and Section 121."""
    for item in ("\n## 121.", "\\tag{477}", "\\tag{478}", "*Table 303.", "*Figure 373."):
        assert item not in text, item
    # Table 294: region_hz, and the MATLAB model's delay
    text = replace_once(
        text,
        "| `K_hz`, `T` | The gain $K$ of Eq. 449 and the delay $T$ (s) | Numbers | Numbers |\n",
        "| `K_hz`, `T` | The gain $K$ of Eq. 449 and the delay $T$ (s) | Numbers | Numbers |\n"
        "| `region_hz` | The band the table was fitted over (Hz), NaN without one (Section 121.2) | `[lo, hi]` | "
        "`(lo, hi)` |\n")
    text = replace_once(
        text,
        "| `sys`, `model` | The model as the tools' object | `sys = zpk(z, p, k, 'InputDelay', T)` with the Control "
        "System Toolbox |",
        "| `sys`, `model` | The model as the tools' object | `sys = zpk(z, p, k, 'InputDelay', T)` with the Control "
        "System Toolbox, `zpk(z, p, k)` when $T < 0$ (Section 121.2) |")
    return text.rstrip("\n") + "\n\n" + section121() + "\n"


# ---- interfaces.md, Section 13.9 ----------------------------------------------------------------------------------
def edit_interfaces_examples(text):
    """The second commit's: interfaces.md Section 13.9 (Section 13.8 is edit_pzfit_defaults_shared.py's)."""
    text = replace_once(
        text,
        "why. Without a table, the measurement as the list shows it, its gain as the 1k Norm switch shows it.\n",
        "why. Without a table, the measurement as the list shows it, its gain as the 1k Norm switch shows it. The "
        "comment lines\nsay so in plain sentences (plan Section 121.2).\n")
    text = replace_once(
        text,
        "in seconds; `z`, `p` and `k` in rad/s",
        "in seconds; `region_hz`, the band the table was fitted over, `[lo, hi]` or `(lo, hi)` in Hz, NaN "
        "without one;\n"
        "`z`, `p` and `k` in rad/s")
    text = replace_once(
        text,
        "`sys = zpk(z, p, k, 'InputDelay', T)` where the Control System Toolbox is there and Python's `model`,",
        "`sys = zpk(z, p, k, 'InputDelay', T)` where the Control System Toolbox is there, `zpk(z, p, k)` when "
        "$T < 0$ (an\n"
        "advance, which no causal model holds; `H_model` keeps it), and Python's `model`,")
    text = replace_once(
        text,
        "a superscript, a minus sign or a degree sign are spelt out.\n",
        "a superscript, a minus sign or a degree sign are spelt out. The scripts name no notes of the repository.\n\n"
        "**Examples.** `frontend/examples/`, installed in the package's `examples/`: `fra_script_bode.py` and\n"
        "`fra_script_lti.py` read such scripts, and `fra_loopback_e2x2.py` is one, the E2x2's loop with its automatic "
        "fit (plan\nSection 121).\n")
    return text


# ---- BUILDING.md --------------------------------------------------------------------------------------------------
def edit_building(text):
    return replace_once(
        text,
        "(`notes/framework/framework_plan.md`, Section 98), the pages in `web/`, the licences in `licenses/`, and the "
        "launcher\n",
        "(`notes/framework/framework_plan.md`, Section 98), the pages in `web/`, examples that use the scripts the FRA "
        "page saves\nin `examples/` (`notes/framework/framework_plan.md`, Section 121), the licences in "
        "`licenses/`, and "
        "the launcher\n")


# ---- CMakeLists.txt ------------------------------------------------------------------------------------------------
CMAKE_COMMENT_OLD = ("# The examples beside them (framework_plan.md, Section 118): the scripts in "
                     "frontend/examples and their README, with the")
CMAKE_COMMENT_NEW = ("# The examples beside them (framework_plan.md, Section 121): the scripts in "
                     "frontend/examples and their README, with the")


def edit_cmake(text):
    """The package's examples/ folder: its line in the layout's comment, and the install of frontend/examples."""
    text = replace_once(
        text,
        "#   web/                 the pages\n",
        "#   web/                 the pages\n"
        "#   examples/            Python programs that use the program: its REST routes, and the scripts its "
        "FRA page saves\n")
    return replace_once(
        text,
        "    install(DIRECTORY frontend/web/ DESTINATION web PATTERN \"asio-compatible-logo.png\" EXCLUDE)\nendif()\n",
        "    install(DIRECTORY frontend/web/ DESTINATION web PATTERN \"asio-compatible-logo.png\" EXCLUDE)\nendif()\n"
        + CMAKE_COMMENT_NEW + "\n"
        "# script the FRA page saved of a measured loop that the scripts' examples take by default\n"
        "install(DIRECTORY frontend/examples/ DESTINATION examples FILES_MATCHING PATTERN \"*.py\" PATTERN "
        "\"README.txt\"\n"
        "        PATTERN \"__pycache__\" EXCLUDE)\n")


# ---- the archive README -------------------------------------------------------------------------------------------
ROWS_PZ = [
    ("`pz_fit/pzfit_stable_proto.py`",
     "Plan Section 120: the ways of options O2 and O3 of Section 118.5 compared on the loop and on responses A to E, "
     "the reference fit patched: stable poles by flipping, or flipping and fitting the zeros again; the delay started "
     "from the top octave, the octave below it, 0, or all three with the best or the fewest roots kept. Arguments: the "
     "acquisition (ignored `research_records/pz_fit/local/`) and `--chosen` for the last part alone. Records: "
     "`research_records/pz_fit/stable_proto.txt` and `stable_proto_chosen.txt`.", "Check"),
    ("`pz_fit/edit_pzfit_defaults_shared.py`",
     "The edits of files other sessions also change, for the fit's new defaults and stable poles: `preset.cpp`'s fit "
     "keys, `preset_check.cpp`'s store defaults, `interfaces.md` Section 13.8 and `preset_file_format.md` Section 7.7; "
     "each a function of the text, which the commit applies to the committed versions.", "Historical"),
    ("`pz_fit/fig_pzfit_defaults.py`",
     "Plan Figure 372: each point's deviation from the automatic fit of the loop with the old defaults and the new "
     "ones, against its noise and the floor 0.003; the PDF to the ignored `research_records/pz_fit/local/`. Argument: "
     "the `pzfit_check` program.", "Plan"),
    ("`pz_fit/notes_pzfit_defaults_built.py`",
     "Plan Sections 120 and 121 (Eqs. 476 to 478, Tables 302 and 303, Figures 372 and 373), Section 118's citations "
     "of MP3 and 118.5's heading, Table 294's rows, `interfaces.md` Section 13.9, `BUILDING.md` and these rows; each "
     "edit a function of the text.", "Historical"),
    ("`pz_fit/commit_pzfit_defaults_built.py`",
     "The two commits of the fit's new defaults (`--part fit`) and of the examples (`--part examples`) through a "
     "temporary index; the shared files as their committed versions with these edits alone.", "Historical"),
]
ROWS_EXPORT = [
    ("`fra_export/fra_example_export.py`",
     "The examples' `frontend/examples/fra_loopback_e2x2.py`: the loop's acquisition given to the FRA page in a "
     "headless Edge, the dialog's Fit clicked with its defaults untouched (the fully automatic fit; options for "
     "studies), answered by `pzfit_check --reply`, and the list's Save .py saved. Arguments: the acquisition, the "
     "`pzfit_check` program, the file to write.", "Tool"),
]


def rows_after(text, anchor, rows):
    lines = text.split("\n")
    at = [i for i, ln in enumerate(lines) if ln.startswith(anchor)]
    assert len(at) == 1 and not any(ln.startswith("| " + rows[0][0]) for ln in lines), anchor
    lines[at[0] + 1:at[0] + 1] = [f"| {a} | {b} | {c} |" for a, b, c in rows]
    return "\n".join(lines)


def edit_readme_fit(text):
    return rows_after(text, "| `pz_fit/commit_pzfit_causality.py` |", ROWS_PZ)


def edit_readme_examples(text):
    return rows_after(text, "| `fra_export/commit_fra_export_built.py` |", ROWS_EXPORT)


def both(*fns):
    def apply(text):
        for fn in fns:
            text = fn(text)
        return text
    return apply


# the working files take both commits' edits; CMakeLists.txt there holds them already, its comment fixed
EDITS = {PLAN: both(edit_plan_fit, edit_plan_examples), README: both(edit_readme_fit, edit_readme_examples),
         INTERFACES: edit_interfaces_examples, BUILDING: edit_building,
         REPO / "CMakeLists.txt": lambda text: replace_once(text, CMAKE_COMMENT_OLD, CMAKE_COMMENT_NEW)}


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--preview":
        text = section120() + "\n\n" + section121() + "\n"
        Path(sys.argv[2]).write_text(text, encoding="utf-8", newline="\n")
        over = [ln for ln in text.split("\n") if len(ln) > WIDTH and not ln.startswith("|")]
        print(f"Sections 120 and 121 previewed; lines over {WIDTH} outside tables: {len(over)}")
        for ln in over:
            print("  " + ln)
        return
    out = {path: edited(path, fn) for path, fn in EDITS.items()}
    for path, data in out.items():
        path.write_bytes(data)
    plan = PLAN.read_bytes().decode("utf-8").replace("\r\n", "\n")
    sec = plan[plan.index("\n## 118."):]
    over = [ln for ln in sec.split("\n") if len(ln) > WIDTH and not ln.startswith("|") and not ln.startswith("#")]
    print(f"Sections 120 and 121 placed, the shared files written; lines over {WIDTH} from Section 118 on: {len(over)}")
    for ln in over:
        print("  " + ln)


if __name__ == "__main__":
    main()
