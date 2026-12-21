"""Plan Section 115, the 1k Norm dividing the gain only and the curve fit taking the data as shown (the user's decision
after Section 113.9): Eq. 471, Table 292 (each part before and now), Table 293 (the checks) and Figure 366; pointers in
Sections 88, 113.9 and 114.1; interfaces.md brought to it (the fra_result row of Section 8, the trace CSV's columns,
FraResultInfo, the stepped table's window, the filter's correction, Sections 13.8 and 30.6); the archive README's rows;
the record of the checks, research_records/fra_norm/gain_only_checks.txt, from the checks' outputs, the render's output
folder written OUT_DIR. Each edit of a shared file is a function of its text. The notes' edits went into main with
commit 9d962f90, which another session made from the working files while they held them; commit_fra_norm_gain_only.py
checks that main holds them and commits the rest.

Run:  python notes_fra_norm_gain_only.py FRA_CHECK_OUT FILES_CHECK_COUNT MATH_CHECK_OUT PAGE_CHECK_OUT RENDER_OUT
      RENDER_DIR
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FW = HERE.parents[1]
PLAN = FW / "framework_plan.md"
INTERFACES = FW / "interfaces.md"
README = FW / "scripts_archive" / "README.md"
RECORD = FW / "research_records" / "fra_norm" / "gain_only_checks.txt"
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


def rewrap_block(text, line_marker, old, new):
    """The paragraph or bullet holding the one line with line_marker: its text joined, old replaced by new, and
    filled again (a bullet keeps its "- " and "  ")."""
    lines = text.split("\n")
    at = [i for i, ln in enumerate(lines) if line_marker in ln]
    assert len(at) == 1, (line_marker, len(at))
    stop = ("- ", "|", "#", "$$", "*Table", "*Figure", "![")
    s = at[0]
    while s > 0 and lines[s].strip() and not lines[s].startswith("- ") and lines[s - 1].strip() and \
            not lines[s - 1].startswith(("|", "#", "$$")):
        s -= 1
        if lines[s].startswith("- "):
            break
    e = at[0] + 1
    while e < len(lines) and lines[e].strip() and not lines[e].startswith(stop):
        e += 1
    bullet = lines[s].startswith("- ")
    joined = " ".join(ln[2:] if bullet and k > 0 else (ln[2:] if bullet else ln) for k, ln in
                      enumerate(lines[s:e]))
    assert joined.count(old) == 1, (old, joined[:200])
    joined = joined.replace(old, new)
    lines[s:e] = (wrap(joined, "- ", "  ") if bullet else wrap(joined)).split("\n")
    return "\n".join(lines)


def replace_once(text, old, new):
    assert text.count(old) == 1, (text.count(old), old[:100])
    return text.replace(old, new)


# ---- the plan --------------------------------------------------------------------------------------------------------

S88_OLD = ("and not for a resonance near 1 kHz, which the page says it interpolated (Section 88.4).")
S88_NEW = ("and not for a resonance near 1 kHz, which the page says it interpolated (Section 88.4). Since Section 115 the "
           "normalization divides the gain only, in the page and in the gateway, and the phase stays as measured.")
S1139_OLD = "and the exported scripts divide the model's response by the same value as the data (Section 113.8)."
S1139_NEW = ("and the exported scripts divide the model's response by the same value as the data (Section 113.8). The "
             "user then had the 1k Norm divide the gain only, after which the fit takes the data as shown (Section 115).")
S1141_OLD = "since the switch divides by a complex value whose phase no real model can follow (Section 113.9)."
S1141_NEW = ("since the switch divides by a complex value whose phase no real model can follow (Section 113.9). Since "
             "Section 115 the switch divides the gain only, and the fit takes both as shown.")

INTRO = (
    "Section 113.9 found that the 1k Norm switch, dividing every point by the complex value at 1 kHz, turned the phase "
    "by one angle at every frequency, which no model with real coefficients follows, so the fit had to take $H_1$ as "
    "measured. The user had asked whether a fit of a normalized result should take the normalized data, as "
    "normalizing means, and decided: \"we can just change the behavior of the 1k Norm to do only the mag / no need for "
    "the tickbox\". Divided by its magnitude alone, a response keeps its phase and every root; only its gain moves, by "
    "one real factor. So the page, the gateway and the files now normalize the gain alone, and the fit takes the data "
    "as the plots show them."
)

EQ471 = "\n".join([
    "$$",
    "\\begin{aligned}",
    "H_\\mathrm{n}(f) &= \\frac{H(f)}{\\lvert H(f_0) \\rvert}, \\\\",
    "L_\\mathrm{n}(f) &= L(f) - L(f_0), \\qquad \\varphi_\\mathrm{n}(f) = \\varphi(f),",
    "\\end{aligned} \\tag{471}",
    "$$",
])

S1151_BEFORE = "The normalization at $f_0 = 1$ kHz is now"
S1151_AFTER = (
    "with $L = 20 \\log_{10} \\lvert H \\rvert$ the gain in dB and $\\varphi = \\arg H$ the phase; before, "
    "$\\varphi_\\mathrm{n}(f) = \\varphi(f) - \\varphi(f_0)$ too. $L(f_0)$ is the run's 1 kHz point or, without one, "
    "the value interpolated against $\\log f$ between the points either side (Section 88.4). For response A of Section "
    "111.3, $L(f_0) = 13.88$ dB and, with its delay of 0.25 ms taken out, $\\varphi(f_0) = -89.34^\\circ$: the switch "
    "used to turn A's phase by $+89.34^\\circ$ at every frequency (by $+179.35^\\circ$ with the delay, Table 290), and "
    "now leaves it as measured (Figure 366). Table 292 lists each part that normalizes, before and now."
)

TABLE292 = "\n".join([
    wrap("*Table 292. Where the normalization at 1 kHz is made or read, what each part did before and what it does "
         "now.*"),
    "",
    "| Part | Before | Now |",
    "|---|---|---|",
    "| The page's 1k Norm switch (`normalizeRows` in `fra_math.js`) | The gains and the phases of $H_1$ (and of $H_2$ "
    "with a reference input) less their values at 1 kHz | The gains only; the phases and the unwrapped phase as they "
    "are |",
    "| The gateway's Normalize at 1 kHz (`fra.cpp`) | $H_1$'s gain less `norm_db` and its phase less `norm_deg` of the "
    "engine's 1 kHz value | The gain less `norm_db` only |",
    "| The input filter's correction of a normalized run (`fra_unfilter` in `fra_calc.cpp`) | The filter's response "
    "divided by its complex value at 1 kHz | By its magnitude there: the gain stays 0 dB at 1 kHz, the phase is the "
    "corrected one |",
    "| The calibration's renormalization (`fra_renormalize`) | Gains and phases by the equaliser's complex value at "
    "1 kHz | Gains by its magnitude only |",
    "| A normalized result's `norm_db` and `norm_deg` | The dB and the degrees $H_1$ was divided by | `norm_deg` 0, as "
    "the phase is not divided |",
    "| A run kept in the browser from before, with its `norm_deg` | Shown as kept | Switched on, shown with `norm_deg` "
    "added back to its phase; off, as before |",
    "| A run from before the program kept the value | Shown normalized, its phase too | The same; the list calls it "
    "normalized at 1 kHz when measured, its phase too |",
    "| Where the phase unwraps from | A normalized run's 1 kHz point | The first point, normalized or not "
    "(`phaseAnchor` in `fra.js`); the 1 kHz point only for a run whose phase was divided and its value not kept |",
    "| A normalized result's CSV columns (the page's Save, the gateway's trace) | `relative_gain_db`, "
    "`relative_phase_deg` | `relative_gain_db`, `phase_deg`; `relative_phase_deg` for a run whose phase was divided |",
    "| Words | Normalized at 1 kHz, 0 dB and 0° there | Gain normalized at 1 kHz; the information texts say that the "
    "phase stays as measured |",
])

REF_DATA = (
    "The check of `fra_renormalize` compares it with values the retired Python gateway wrote "
    "(`gateway/checks/data/fra_calc.json`, case `renormalize`); the case's phase rows are now its input's "
    "(`scripts_archive/fra_norm/fra_calc_renormalize_magnitude.py`), as the reference data follow a deliberate change."
)

FIG366 = "\n".join([
    "![Figure 366](figures/framework_fra_norm_gain_only.png)",
    "",
    wrap("*Figure 366. The phase of response A of Section 111.3, its 0.25 ms delay taken out, as the 1k Norm switch "
         "showed it before, less its value at 1 kHz ($-89.34^\\circ$), and as it shows it now, as measured; the gain is "
         "divided by $\\lvert H(1\\ \\mathrm{kHz}) \\rvert$, 13.88 dB, in both "
         "(`scripts_archive/fra_norm/fig_fra_norm_gain_only.py`).*"),
])

S1152_ITEMS = [
    "A real positive factor moves no root and leaves each point's SNR as it is, so a fit of normalized data has the "
    "measured data's roots and $\\chi^2_\\nu$, with $K$ divided by $\\lvert H(f_0) \\rvert$ (Table 290, the second "
    "row). The fit therefore takes what the plots show, as the user expected of a normalized result: $H_1$'s gain as "
    "the 1k Norm switch shows it, and with a reference marked, over the reference's as shown. Section 114.1 took both "
    "as measured while the switch divided the phase too. $K$ is then for the data on the plots: A shown normalized "
    "gives $K = 202194$, A's own $999590$ divided by $10^{13.8811/20} = 4.94$.",
    "The dialog makes the data from both as measured, as before, and raises their gain by $s_\\mathrm{n}$, the dB by "
    "which the plots show the ratio's gain above its gain as measured: $s_\\mathrm{n} = \\Delta L_H - \\Delta L_R$, with "
    "$\\Delta L = L_\\mathrm{shown} - L_\\mathrm{measured}$ of each and $\\Delta L_R = 0$ without a reference. For A "
    "shown normalized, $s_\\mathrm{n} = \\Delta L_H = -13.8811$ dB.",
    "The fit keeps it as `shown_db`, and so do a table copied from it, a table refined, and a table begun empty, which "
    "takes that of the data shown then. The overlay and Add to the list take it off again and multiply by the "
    "reference as measured (`asMeasuredModel` in `fra.js`) before showing the model as the measurement is shown. With "
    "the switches as when it was fitted, the overlay is the table's own response; switched since, it follows the "
    "measurement, and the status line says \"the 1k Norm has changed since: K is for the gain 13.8811 dB below the one "
    "shown\".",
    "A fit kept from before has no `shown_db`: it was made as measured, which 0 says.",
]

S1153_PARA = (
    "Table 293 lists the checks, each run on this change: the gateway's on the release build of the change "
    "(`research_records/fra_norm/gain_only_checks.txt`), the page's in Node and in a headless Edge with the "
    "gateway's own fit (`scripts_archive/pz_fit/pzfit_dialog_render.py`, whose last step fits A shown normalized)."
)

TABLE293 = "\n".join([
    wrap("*Table 293. The checks of the gain-only normalization and of the fit of the data as shown: each check, what "
         "it reads and what it found.*"),
    "",
    "| Check | What it reads | Found |",
    "|---|---|---|",
    "| `gateway/checks/fra_check.cpp` | A normalized result from the engine's 1 kHz value of 2 dB and −20°: column 0's "
    "phase, `norm_db`, `norm_deg`; with a stand-in calibration, $H_1$ plus `norm_db` and `norm_deg` against the "
    "corrected $H_1$; `fra_renormalize` against the reference case | 192 checks pass: the phase 170° as measured, "
    "`norm_db` 2 dB, `norm_deg` 0, the corrected phase to $10^{-6}$° |",
    "| `gateway/checks/files_check.cpp` | The trace CSVs | 507 checks pass |",
    "| `frontend/checks/fra_math_check.js` | `normalizeRows` on a low-pass with its corner at 1 kHz and $H_2$ 6 dB "
    "above | $H_1$ 0 dB at 1 kHz and its phase $-45^\\circ$ there as measured; the phase rows and the unwrapped phase "
    "unchanged; undone with `norm_deg` 0 |",
    "| `frontend/checks/fra_page_check.js` | The switch on a run without a 1 kHz point; a run kept with `norm_deg` "
    "−30°; one kept without it; one the gateway normalizes now; the fit's data with the switches on | 363 checks pass: "
    "the phase as measured and unwrapped alike, the header `relative_gain_db,phase_deg`; the kept run's phase added "
    "back; the oldest unwrapped from 1 kHz, `relative_phase_deg`; `shown_db` 2 dB with the reference switched on and "
    "6 dB with the measurement too, the phase unchanged |",
    "| `pzfit_dialog_render.py` with `pzfit_check --reply` | A with 1k Norm on: the data sent, the fit, the overlay; "
    "then switched off | The data A divided by 13.8811 dB to $1.4 \\times 10^{-16}$, the phase within "
    "$2.5 \\times 10^{-14}$°; the same three poles and one zero, $\\chi^2_\\nu$ 0.82939, $K$ lower by 13.8811 dB; "
    "the overlay against the table's own response within $7.1 \\times 10^{-15}$ dB; switched off, the status line's "
    "words and the overlay within 0.233 dB of A as measured |",
])

OPEN = (
    "One thing is open. The Calibration page's From FRA (`interfaces.md`, Section 22.5) reads a run as the history "
    "keeps it and does not look at `normalized`, so a run measured normalized gives its gain normalized at 1 kHz; "
    "whether it should refuse such a run or add `norm_db` back is the user's call."
)

CLOSING = (
    "So the 1k Norm now rescales the gain alone wherever it is made, and the fit of a normalized measurement is the fit "
    "of what the plots show, with the measurement's own roots."
)


def section115():
    parts = [
        "## 115. The 1k Norm divides the gain only, and the curve fit takes the data as shown",
        wrap(INTRO),
        "### 115.1 The gain is divided by its magnitude at 1 kHz, and the phase stays as measured",
        wrap(S1151_BEFORE),
        EQ471,
        wrap(S1151_AFTER),
        TABLE292,
        wrap(REF_DATA),
        FIG366,
        "### 115.2 The fit takes the data as the plots show them",
        bullets(S1152_ITEMS),
        "### 115.3 The checks",
        wrap(S1153_PARA),
        TABLE293,
        wrap(OPEN),
        wrap(CLOSING),
    ]
    return "\n\n".join(parts)


def edit_plan(text):
    for item in ("\n## 115.", "\\tag{471}", "*Table 292.", "*Table 293.", "*Figure 366."):
        assert item not in text, item
    text = rewrap_block(text, "and not for a resonance near 1 kHz, which the page says it interpolated", S88_OLD, S88_NEW)
    text = rewrap_block(text, "So the fit and the exported model keep $H_1$ as measured", S1139_OLD, S1139_NEW)
    text = rewrap_block(text, "With another measurement marked Ref, the dialog sends the gateway $G = H_1/R_1$",
                        S1141_OLD, S1141_NEW)
    return text.rstrip("\n") + "\n\n" + section115() + "\n"


# ---- interfaces.md ---------------------------------------------------------------------------------------------------

ROW8_OLD = ("`normalized` (with `norm_db` and `norm_deg` when true: the value at 1 kHz that H1 was divided by, after the "
            "filter's and the calibration's corrections, so that H1's gain plus `norm_db` and its phase plus `norm_deg` "
            "are the corrected H1 as measured; framework_plan.md, Section 88)")
ROW8_NEW = ("`normalized` (true: H1's gain divided by its magnitude at 1 kHz, the phase as measured; with `norm_db` and "
            "`norm_deg` when true: the value at 1 kHz that H1 was divided by, after the filter's and the calibration's "
            "corrections, so that H1's gain plus `norm_db` and its phase plus `norm_deg` are the corrected H1 as "
            "measured, `norm_deg` 0 since the phase is not divided, a result kept from before carrying the phase it was "
            "divided by; framework_plan.md, Sections 88 and 115)")
TRACE_OLD = "`relative_gain_db`, `relative_phase_deg` when normalized or `gain_db`, `phase_deg` otherwise"
TRACE_NEW = ("`relative_gain_db`, `phase_deg` when normalized (the gain alone; framework_plan.md, Section 115) or "
             "`gain_db`, `phase_deg` otherwise")
INFO_OLD = "the 1 kHz value (`norm_db`, `norm_deg`) that $H_1$ is to be divided by (Section 13.2)"
INFO_NEW = ("the 1 kHz value (`norm_db`, `norm_deg`) that $H_1$ is to be normalized by, the gateway dividing its gain "
            "by the magnitude alone (Section 13.2; framework_plan.md, Section 115)")
WINDOW_OLD = "`norm_db` and `norm_deg` give the 1 kHz value, which the reader subtracts when `normalized` is 1."
WINDOW_NEW = ("`norm_db` and `norm_deg` give the 1 kHz value; when `normalized` is 1 the gateway subtracts `norm_db` "
              "from the gain, and the phase stays as measured (framework_plan.md, Section 115).")
FILTER_OLD = ("For a result normalized at 1 kHz the correction is taken relative to its value at 1 kHz, so that the "
              "1 kHz point stays at 0 dB and 0°.")
FILTER_NEW = ("For a result normalized at 1 kHz the correction is divided by its magnitude at 1 kHz, so that the 1 kHz "
              "point stays at 0 dB, and the phase is the corrected one (framework_plan.md, Section 115).")
FIT_OLD = ("the page sends $H_1$ as measured, a normalised result's `norm_db` and `norm_deg` added back (the "
           "`fra_result` row of Section 8), and with another measurement marked Ref, $H_1$ over the reference's $H_1$ "
           "taken so, the reference interpolated against $\\log f$ as the plots do it and `null` beyond its span (plan "
           "Section 114).")
FIT_NEW = ("the page sends $H_1$ as the plots show it: its gain as the 1k Norm switch shows it, which divides the gain "
           "only, and with another measurement marked Ref, over the reference's $H_1$ shown so, the reference "
           "interpolated against $\\log f$ as the plots do it and `null` beyond its span (plan Sections 114 and 115). It "
           "makes them from both as measured, a normalised result's `norm_db` and `norm_deg` added back (the "
           "`fra_result` row of Section 8), and raises the gain by the dB the plots show it above that, `shown_db`.")
KEEP_OLD1 = ("`[f_lo, f_hi]`), `signature` (the data fitted, so that a change shows) and `made_at` (ms since 1970); a fit "
             "made over a reference adds `relative_to`, `{id, no}`, the reference's entry and number.")
KEEP_NEW1 = ("`[f_lo, f_hi]`), `signature` (the data fitted, so that a change shows), `made_at` (ms since 1970) and "
             "`shown_db`, the dB the data fitted were shown above their gain as measured (plan Section 115); a fit made "
             "over a reference adds `relative_to`, `{id, no}`, the reference's entry and number.")
KEEP_OLD2 = ("hold `gain`, `delay`, `poles`, `zeros`, the marks and `region`, and `relative_to` when copied from such a "
             "fit or refined over a reference.")
KEEP_NEW2 = ("hold `gain`, `delay`, `poles`, `zeros`, the marks, `region` and `shown_db`, and `relative_to` when copied "
             "from such a fit or refined over a reference; one begun empty takes those of the data shown then.")
KEEP_OLD3 = ("the table's response at the measurement's frequencies, times the reference as measured for a table with "
             "`relative_to`, in `rows`,")
KEEP_NEW3 = ("the table's response at the measurement's frequencies, less its `shown_db` and times the reference as "
             "measured for a table with `relative_to`, in `rows`,")
SWITCH_OLD = ("normalized afterwards, H1 (and H2 with a reference input) divided by its own value at 1 kHz, the run's "
              "1 kHz point or the value between the nearest points either side, linear in dB and in degrees against "
              "$\\log f$ (`responseAt` in `web/fra_math.js`, plan Eq. 327); or, for a run normalized when measured, H1 "
              "with the result's `norm_db` and `norm_deg` added back.")
SWITCH_NEW = ("normalized afterwards, the gain of H1 (and of H2 with a reference input) divided by its own gain at 1 kHz, "
              "the run's 1 kHz point or the value between the nearest points either side, linear in dB against "
              "$\\log f$ (`responseAt` in `web/fra_math.js`, plan Eq. 327), the phase as measured (plan Section 115); or, "
              "for a run normalized when measured, H1 with the result's `norm_db` and `norm_deg` added back. A run "
              "normalized when measured before the gateway divided the gain only, its `norm_deg` not 0, is shown "
              "switched on with `norm_deg` added back to its phase.")
CHECKS_OLD = ("off with `norm_db` and `norm_deg`, refused without them, the CSV's comment line)")
CHECKS_NEW = ("off with `norm_db` and `norm_deg`, refused without them, the CSV's comment line, the phase as measured, a "
              "run kept from before with its phase added back)")


def edit_interfaces(text):
    assert "the phase is not divided" not in text
    text = replace_once(text, ROW8_OLD, ROW8_NEW)
    text = replace_once(text, TRACE_OLD, TRACE_NEW)
    text = replace_once(text, INFO_OLD, INFO_NEW)
    text = rewrap_block(text, "un-normalized, so that a column never changes once published", WINDOW_OLD, WINDOW_NEW)
    text = rewrap_block(text, "same after the calibration's equaliser, Section 22.2). For a result normalized at",
                        FILTER_OLD, FILTER_NEW)
    text = rewrap_block(text, "(Hz), `re` and `im` are lists of one length", FIT_OLD, FIT_NEW)
    text = rewrap_block(text, "**What the page keeps.**", KEEP_OLD1, KEEP_NEW1)
    text = rewrap_block(text, "**What the page keeps.**", KEEP_OLD2, KEEP_NEW2)
    text = rewrap_block(text, "**What the page keeps.**", KEEP_OLD3, KEEP_NEW3)
    text = rewrap_block(text, "**The 1k Norm switch** (framework_plan.md, Section 88).", SWITCH_OLD, SWITCH_NEW)
    text = rewrap_block(text, "`localStorage`, 1k Norm, the 1k Norm switch (on by interpolation", CHECKS_OLD, CHECKS_NEW)
    return text


# ---- the archive's README --------------------------------------------------------------------------------------------

RENDER_ROW = "| `pz_fit/pzfit_dialog_render.py` |"
RENDER_ADD = (" Then the fit of the data as shown (plan Section 115): A with its 1k Norm switch on fitted again, the data "
              "sent against A divided by its gain at 1 kHz, the table's K against A's own, the overlay; switched off, the "
              "status line and the overlay following A as measured.")
ROWS = [
    ("`fra_norm/fra_calc_renormalize_magnitude.py`",
     "The reference case `renormalize` of `gateway/checks/data/fra_calc.json` brought to the normalization that divides "
     "the gain only (plan Section 115): its phase rows made its input's, its gain rows and every other case as they "
     "were.", "Historical"),
    ("`fra_norm/fig_fra_norm_gain_only.py`",
     "Plan Figure 366: response A's phase, its delay taken out, as the 1k Norm switch showed it before and as it shows "
     "it now; the PDF to the ignored `research_records/fra_norm/local/`.", "Plan"),
    ("`fra_norm/notes_fra_norm_gain_only.py`",
     "Plan Section 115 (Eq. 471, Tables 292 and 293, Figure 366), pointers in Sections 88, 113.9 and 114.1, "
     "`interfaces.md` brought to the gain-only normalization and the fit of the data as shown, these rows, and the "
     "record `research_records/fra_norm/gain_only_checks.txt` from the checks' outputs; each edit a function of the "
     "text, which the commit applies to the committed versions.", "Historical"),
    ("`fra_norm/commit_fra_norm_gain_only.py`",
     "The commit of the gain-only normalization (the gateway, its checks and reference case, the page, its checks, the "
     "render's check), Section 115 with its figure, `interfaces.md` and these scripts through a temporary index; the "
     "shared files as their committed versions with these edits alone.", "Historical"),
]


def edit_readme(text):
    lines = text.split("\n")
    r = [i for i, ln in enumerate(lines) if ln.startswith(RENDER_ROW)]
    assert len(r) == 1 and lines[r[0]].endswith(" | Check |") and "plan Section 115" not in lines[r[0]]
    lines[r[0]] = lines[r[0]][:-len(" | Check |")] + RENDER_ADD + " | Check |"
    at = [i for i, ln in enumerate(lines) if ln.startswith("| `fra_norm/display_blocks_s88.py` |")]
    assert len(at) == 1 and not any(ln.startswith("| " + ROWS[0][0]) for ln in lines)
    lines[at[0] + 1:at[0] + 1] = [f"| {a} | {b} | {c} |" for a, b, c in ROWS]
    return "\n".join(lines)


# ---- the record ------------------------------------------------------------------------------------------------------

def write_record(fra_out, files_count, math_out, page_out, render_out, render_dir):
    fra = Path(fra_out).read_text(encoding="utf-8", errors="replace").split("\n")
    fra_lines = [ln for ln in fra if "normaliz" in ln or "norm_d" in ln or "renormalize" in ln or "phase as measured"
                 in ln or "column 0's phase" in ln or "checks," in ln]
    maths = [ln for ln in Path(math_out).read_text(encoding="utf-8").split("\n") if "normalized" in ln or "undone" in ln
             or "checks passed" in ln]
    page = Path(page_out).read_text(encoding="utf-8").split("\n")
    s = next(i for i, ln in enumerate(page) if ln.startswith("the 1k Norm switch (framework_plan.md"))
    e = next(i for i in range(s + 1, len(page)) if page[i] and not page[i].startswith(" "))
    rel = next(i for i, ln in enumerate(page) if ln.startswith("the curve fit relative to the reference"))
    render = Path(render_out).read_text(encoding="utf-8")
    for form in {str(Path(render_dir)), str(Path(render_dir)).replace("\\", "/")}:
        render = render.replace(form, "OUT_DIR")
    rlines = render.split("\n")
    rs = next(i for i, ln in enumerate(rlines) if ln.startswith("  A picked last, 1k Norm on"))
    out = ["The checks of plan Section 115, the 1k Norm dividing the gain only and the fit of the data as shown.", "",
           "1. gateway/checks/fra_check.cpp on a release build of the change (its lines on the normalization, then the "
           "count):", ""] + ["   " + ln for ln in fra_lines] + [
           "", f"2. gateway/checks/files_check.cpp on the same build: {files_count}", "",
           "3. frontend/checks/fra_math_check.js, its lines on normalizeRows:", ""] + maths + [
           "", "4. frontend/checks/fra_page_check.js, its 1k Norm block and its block on the curve fit's data:", ""] + \
        page[s:e] + page[rel:] + [
           "", "5. notes/framework/scripts_archive/pz_fit/pzfit_dialog_render.py OUT_DIR --check-exe PZFIT_CHECK, the "
           "step that fits A shown normalized:", ""] + rlines[rs:]
    RECORD.parent.mkdir(parents=True, exist_ok=True)
    RECORD.write_text("\n".join(out).rstrip("\n") + "\n", encoding="utf-8")


def edited(path, fn):
    """The file's new bytes: fn applied to its text with LF line ends, written back with the ends it had."""
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    new = fn(raw.replace("\r\n", "\n"))
    return (new.replace("\n", "\r\n") if crlf else new).encode("utf-8")


def main():
    write_record(*sys.argv[1:7])
    out = {path: edited(path, fn) for path, fn in ((PLAN, edit_plan), (INTERFACES, edit_interfaces),
                                                   (README, edit_readme))}
    for path, data in out.items():
        path.write_bytes(data)
    text = PLAN.read_bytes().decode("utf-8").replace("\r\n", "\n")
    sec = text[text.index("\n## 115."):]
    over = [ln for ln in sec.split("\n") if len(ln) > WIDTH and not ln.startswith("|")]
    print(f"Section 115 placed, the pointers, interfaces.md, the README rows and the record written; Section 115's "
          f"lines over {WIDTH} outside tables: {len(over)}")
    for ln in over:
        print("  " + ln)


if __name__ == "__main__":
    main()
