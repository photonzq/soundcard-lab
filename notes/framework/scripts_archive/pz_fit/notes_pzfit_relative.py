"""Plan Section 114, the curve fit relative to the reference marked (the user's request: with another measurement
marked Ref the dialog fits the measurement over it): what the dialog sends, each point's SNR from both (Eq. 470), what
the table, the overlay and the list keep, and the checks (Table 291, Figure 365). Section 111.15's sentence on what the
dialog fits points to it; interfaces.md Section 13.8 says what the page sends with a reference marked and what it
keeps; the archive README's rows. The record of the checks, research_records/pz_fit/relative_fit_checks.txt, is made
from the outputs of pzfit_dialog_render.py and frontend/checks/fra_page_check.js, the render's output folder written
OUT_DIR. Each edit of a shared file is a function of its text, so that commit_pzfit_relative.py applies the same edits
to the committed versions.

Run:  python notes_pzfit_relative.py RENDER_OUTPUT PAGE_CHECK_OUTPUT RENDER_DIR
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FW = HERE.parents[1]
PLAN = FW / "framework_plan.md"
INTERFACES = FW / "interfaces.md"
README = FW / "scripts_archive" / "README.md"
RECORD = FW / "research_records" / "pz_fit" / "relative_fit_checks.txt"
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


def rewrap_from(text, start_marker, line_marker, old, new):
    """In the paragraph that begins with start_marker, the lines from the one holding line_marker to the paragraph's
    end joined, old replaced by new, and filled again; the lines before are kept as they are."""
    lines = text.split("\n")
    s = [i for i, ln in enumerate(lines) if ln.startswith(start_marker)]
    assert len(s) == 1, start_marker
    e = s[0]
    while e < len(lines) and lines[e].strip():
        e += 1
    k = [i for i in range(s[0], e) if line_marker in lines[i]]
    assert len(k) == 1, line_marker
    joined = " ".join(lines[k[0]:e])
    assert joined.count(old) == 1, old
    lines[k[0]:e] = wrap(joined.replace(old, new)).split("\n")
    return "\n".join(lines)


# ---- the plan --------------------------------------------------------------------------------------------------------

S111_OLD = "with each point's SNR. Its setup"
S111_NEW = ("with each point's SNR, or, with another measurement marked Ref, $H_1$ relative to it (Section 114). "
            "Its setup")

INTRO = (
    "With a measurement marked Ref, the FRA page draws every other measurement relative to it, "
    "$H_1/H_{1,\\mathrm{ref}}$ (Section 51.7), and Save norm. saves that ratio. The curve fit took $H_1$ itself "
    "(Section 111.15), so with a fixture, a cable or the loop without the device measured as the reference, its table "
    "held the reference's roots beside the device's while the plots showed the device alone. The user asked for the "
    "ratio: \"when another trace is used as reference, the fit shall be carried out with normalized result, this shall "
    "be fixed first\". The dialog now fits the ratio the plots show, which removes the reference's roots as the plots "
    "remove its curve."
)

S1141_ITEMS = [
    "With another measurement marked Ref, the dialog sends the gateway $G = H_1/R_1$ at the measurement's own "
    "frequencies, $R_1$ the reference's $H_1$ (`fitMeasurement` in `fra.js`). Both are taken as measured, a run "
    "normalized when measured with its 1 kHz value added back, as the fit has always taken $H_1$; the 1k Norm switches "
    "do not enter, since the switch divides by a complex value whose phase no real model can follow (Section 113.9).",
    "The reference is interpolated as the plots interpolate it (`relativeTo` in `fra.js`): its gain in dB and its "
    "unwrapped phase, each linear in $\\log f$ between its two points around the frequency. A point outside the "
    "reference's span has no value; it is sent as `null`, which the gateway leaves out (`interfaces.md`, Section 13.8).",
    "Each point's SNR comes from both (Eq. 470).",
    "With the measurement itself marked Ref, or none marked, the dialog fits $H_1$ as before.",
    "The dialog's line names the reference, \"relative to Ref #4\", and, as it did for the measurement alone, says "
    "when either of the two was normalized when measured before the program kept the value it was divided by.",
]

SNR_PARA = (
    "The SNR of a point is $\\mathrm{SNR} = \\lvert H \\rvert^2 / \\mathrm{E}\\,\\lvert \\Delta H \\rvert^2$ (Eq. 154), "
    "the inverse of the relative noise power $\\epsilon_H = \\mathrm{E}\\,\\lvert \\Delta H \\rvert^2 / \\lvert H "
    "\\rvert^2$. For the ratio $G = H/R$ of two measurements whose errors $\\Delta H$ and $\\Delta R$ are small and "
    "independent, to first order $\\Delta G/G = \\Delta H/H - \\Delta R/R$, so the relative noise powers add, "
    "$\\epsilon_G = \\epsilon_H + \\epsilon_R$. In SNRs, and in the decibels of the SNR row, "
    "$s = 10 \\log_{10} \\mathrm{SNR}$:"
)

EQ470 = "\n".join([
    "$$",
    "\\begin{aligned}",
    "\\frac{1}{\\mathrm{SNR}_G} &= \\frac{1}{\\mathrm{SNR}_H} + \\frac{1}{\\mathrm{SNR}_R}, \\\\",
    "s_G &= -10 \\log_{10}\\!\\left(10^{-s_H/10} + 10^{-s_R/10}\\right)\\ \\mathrm{dB},",
    "\\end{aligned} \\tag{470}",
    "$$",
])

AFTER_EQ = (
    "with $s_H$ and $s_R$ the two measurements' SNRs in dB at the frequency. A measurement at $s_H = 43$ dB over a "
    "reference at $s_R = 35$ dB gives $10^{-4.3} + 10^{-3.5} = 5.01 \\times 10^{-5} + 3.16 \\times 10^{-4} = 3.66 "
    "\\times 10^{-4}$, so $s_G = -10 \\log_{10}(3.66 \\times 10^{-4}) = 34.36$ dB: the poorer of the two "
    "sets the ratio's noise. A reference 40 dB above the measurement costs $10 \\log_{10}(1 + 10^{-4}) = 4.3 \\times "
    "10^{-4}$ dB. A reference without an SNR, such as a stored response or a fit added to the list, counts as free of "
    "noise, $s_G = s_H$."
)

INTERP_PARA = (
    "Between the reference's points the interpolated value is a weighted mean of two noisy points, whose noise differs "
    "from what the interpolated SNR says (it is half as large at the middle when the two are alike) and is shared by "
    "the measurement's points between the same two; Eq. 470 and the test of Eq. 456, which takes each point's noise as "
    "its own, then hold only approximately. A reference measured at the measurement's own frequencies, as two runs of "
    "one setup are, avoids it, and Eq. 470 then holds point by point."
)

S1142_ITEMS = [
    "The fit kept with the measurement records the reference as `relative_to`, `{id, no}`: its entry in the browser's "
    "history and its number (`interfaces.md`, Section 13.8). Copy to table 1 or 2 keeps it, and so does Refine of a "
    "free table while a reference is marked; a free table refined with none marked is a fit of $H_1$ and loses it. "
    "The table shown says \"Relative to #4\" above its roots.",
    "The overlay multiplies the table's response by the reference as measured (`timesBasis` in `fra.js`) and is then "
    "drawn as the measurement is drawn. With the same reference marked, the plots divide by it again with the same "
    "interpolation, so the two cancel and the overlay is the table's own response over the relative data. With the "
    "reference unmarked the overlay is a model of the measurement itself, and with another reference marked it is "
    "drawn relative to that one, as the measurement is.",
    "Add to the list adds the table's response times the reference as measured, at the measurement's frequencies: a "
    "model of the measurement itself, as every entry of the list is a measurement as measured, which the list then "
    "shows relative to whichever reference is marked. Its name says so, \"fit of #5 relative to #4, times #4\", and "
    "the entry keeps `relative_to` with its table.",
    "The status line adds \"fitted relative to #4\" while the reference marked is another or none, and \"which is "
    "gone: no overlay\" once the reference is deleted. The table's line then reads \"Relative to #4, which is gone: no "
    "overlay\" in the caution colour, there is no overlay, and Add to the list refuses with \"#4, the reference this "
    "table was fitted against, is gone: not added\".",
]

S1143_PARA = (
    "The headless check of the dialog (`scripts_archive/pz_fit/pzfit_dialog_render.py` with the gateway's "
    "`pzfit_check --reply`; `research_records/pz_fit/relative_fit_checks.txt`) puts response A of Section 111.3 times a "
    "known response $L$ into the list as the measurement $H$, at A's 128 frequencies and with A's SNR, and $L$ itself, "
    "with an SNR of 80 dB at each point, marked Ref. $L$ is a high-pass at 50 Hz times a low-pass of second order at "
    "5 kHz with $Q = 0.8$, in the roots of Eq. 449 with $f$ in Hz: "
    "$L(f) = \\frac{jf}{jf + 50} \\cdot \\frac{5000^2}{(jf)^2 + jf \\cdot 5000/0.8 + 5000^2}$. The page must send "
    "$H/L$, which is A, so the gateway's fit must be A's own, with the delay entered as A's 0.25 ms as in Table 290. "
    "Table 291 gives what the check read, and Figure 365 shows the page."
)

PAGE_CHECK_PARA = (
    "The page's own check, `frontend/checks/fra_page_check.js`, adds 15 checks on the data the dialog takes: a "
    "measurement over a reference with fewer points and a narrower span gives $H/R$ to $1.1 \\times 10^{-16}$, nothing "
    "beyond the reference's span, and each point's SNR by Eq. 470 to $1.4 \\times 10^{-14}$ dB; the reference's 1k Norm "
    "switch changes nothing; `timesBasis` multiplies the reference back, its phase within ±180° and unwrapped, nothing "
    "beyond its span, and gives null once the reference is gone; and with the measurement itself or nothing marked Ref "
    "the dialog takes $H_1$ alone. The fit's own check, `fra_fit_check.js`, passes unchanged."
)

TABLE291 = "\n".join([
    wrap("*Table 291. The fit relative to the reference in the headless check: $H$ = A × $L$ with $L$ marked Ref, Max "
         "Order with SNR weights, the test of Eq. 456 with $k = 3$ and the delay entered as 0.25 ms; each quantity "
         "read, its value and what it is compared with.*"),
    "",
    "| Quantity read | Value | Compared with |",
    "|---|---|---|",
    "| The data sent, $H/L$, against A | $2.0 \\times 10^{-15}$ relative, at most | Rounding |",
    "| Each point's SNR sent | At most $4.5 \\times 10^{-4}$ dB below A's | Eq. 470 with $L$'s 80 dB |",
    "| The fit | Good: 3 poles and 1 zero, $\\chi^2_\\nu$ 0.82931; poles at −19.978 Hz and at 999.83 Hz with $Q$ 4.998, "
    "a zero at 0.0834 Hz | A's own fit (the reference data of Section 111.15): the same roots, $\\chi^2_\\nu$ 0.82939 |",
    "| The two fits' responses at A's frequencies | $1.1 \\times 10^{-8}$ relative, at most | Small, not 0: the "
    "SNRs sent are lower by Eq. 470, and the fit weights each point by its SNR |",
    "| The overlay drawn relative to $L$, 600 points, against the table's own response | $7.1 \\times 10^{-15}$ dB and "
    "$1.0 \\times 10^{-12}$° at most | 0: the two interpolations of $L$ cancel |",
    "| The entry Add to the list made, relative to $L$, against the table's own gain | $7.1 \\times 10^{-15}$ dB at "
    "most | 0 |",
    "| The same entry against $H$ as measured | 0.157 dB at most | The fit's deviation from A's noisy points |",
    "| $L$ unmarked: the overlay against $H$ as measured, $H$ interpolated | 0.233 dB at most | The fit's deviation, "
    "and $H$ interpolated between its points |",
    "| $L$ deleted | No overlay; the status line and the table say so; Add to the list refuses | As designed |",
])

FIG365 = "\n".join([
    "![Figure 365](figures/framework_pzfit_relative.png)",
    "",
    wrap("*Figure 365. The FRA page, rendered without engine or gateway "
         "(`scripts_archive/pz_fit/pzfit_dialog_render.py`; cropped by `fig_pzfit_relative.py`): the measurement #5, "
         "response A times $L$, drawn relative to $L$, which is marked Ref as #4, in dB re Ref, and its fit relative to "
         "$L$ dashed over it in black, A's own three poles and one zero. The dialog's line names the reference and the "
         "table says \"Relative to #4\"; the entries of the check's earlier steps are drawn relative to $L$ too.*"),
])

CLOSING = (
    "So the fit relative to a reference finds the device's roots without the reference's, and the table, its overlay "
    "and its entry in the list stay consistent with the plots whichever reference is marked afterwards."
)


def section114():
    parts = [
        "## 114. The curve fit relative to the reference marked",
        wrap(INTRO),
        "### 114.1 The dialog fits the measurement over the reference, both as measured",
        bullets(S1141_ITEMS),
        wrap(SNR_PARA),
        EQ470,
        wrap(AFTER_EQ),
        wrap(INTERP_PARA),
        "### 114.2 The table, the overlay and the list keep the reference the fit was made against",
        bullets(S1142_ITEMS),
        "### 114.3 Response A times a known response, with that response as the reference, gives A's own fit",
        wrap(S1143_PARA),
        TABLE291,
        FIG365,
        wrap(PAGE_CHECK_PARA),
        wrap(CLOSING),
    ]
    return "\n\n".join(parts)


def edit_plan(text):
    assert "\n## 114." not in text and "\\tag{470}" not in text and "*Table 291." not in text
    assert "*Figure 365." not in text
    text = rewrap_from(text, "**The FRA page's dialog.**", "It fits the measurement picked last", S111_OLD, S111_NEW)
    return text.rstrip("\n") + "\n\n" + section114() + "\n"


# ---- interfaces.md ---------------------------------------------------------------------------------------------------

REQ_OLD = ("the page sends $H_1$ as measured, a normalised result's `norm_db` and `norm_deg` added back (the "
           "`fra_result` row of Section 8). `snr_db`, each point's SNR in dB with `null` for a point without one, is "
           "as long, or `null` when the measurement has none.")
REQ_NEW = ("the page sends $H_1$ as measured, a normalised result's `norm_db` and `norm_deg` added back (the "
           "`fra_result` row of Section 8), and with another measurement marked Ref, $H_1$ over the reference's $H_1$ "
           "taken so, the reference interpolated against $\\log f$ as the plots do it and `null` beyond its span (plan "
           "Section 114). `snr_db`, each point's SNR in dB with `null` for a point without one, is as long, or `null` "
           "when the measurement has none; over a reference, each point's SNR comes from both by Eq. 470 of the plan.")

KEPT = (
    "**What the page keeps.** The FRA page keeps a measurement's fit with it, as its history entry's `fit` (Section "
    "30.6): the reply's `gain`, `delay`, `poles`, `zeros`, `pole_fixed`, `zero_fixed`, `why`, `steps`, `cancelled`, "
    "`free_poles`, `free_zeros`, `chi2_nu`, `score`, `es_db`, `ns_db`, `points` and `settings`, with `region` "
    "(`[f_lo, f_hi]`), `signature` (the data fitted, so that a change shows) and `made_at` (ms since 1970); a fit made "
    "over a reference adds `relative_to`, `{id, no}`, the reference's entry and number. The two free tables, in "
    "`localStorage` under `scm-ui:/fra:fit-tables`, hold `gain`, `delay`, `poles`, `zeros`, the marks and `region`, and "
    "`relative_to` when copied from such a fit or refined over a reference. Add to the list makes an entry whose "
    "`result` is a stepped `fra_result` with `stored_only` true: the table's response at the measurement's frequencies, "
    "times the reference as measured for a table with `relative_to`, in `rows`, and `synthesized`, "
    "`{name, from, table, relative_to}`."
)


def edit_interfaces(text):
    assert "**What the page keeps.**" not in text
    text = rewrap_from(text, "**The request.** `{type: \"fra\", action: \"fit\"",
                       "(Hz), `re` and `im` are lists of one length", REQ_OLD, REQ_NEW)
    marker = "**The kept form and the presets.** The store's `fra_settings.fit`"
    assert text.count(marker) == 1
    return text.replace(marker, wrap(KEPT) + "\n\n" + marker)


# ---- the archive's README --------------------------------------------------------------------------------------------

RENDER_ROW = "| `pz_fit/pzfit_dialog_render.py` |"
RENDER_ADD = (" Last, the fit relative to the reference marked (plan Section 114): response A times a known response L as "
              "the measurement with L marked Ref; the data the page sends against A, the fit against A's own, the overlay "
              "drawn relative to L against the table's own response, Add to the list, L unmarked and deleted.")
ROWS = [
    ("`pz_fit/fig_pzfit_relative.py`",
     "Plan Figure 365: the FRA page with a measurement drawn relative to the reference marked and its fit relative to "
     "it, cropped from `pzfit_dialog_render.py`'s screenshot `fit_relative.png`.", "Plan"),
    ("`pz_fit/notes_pzfit_relative.py`",
     "Plan Section 114, the curve fit relative to the reference marked, with Eq. 470, Table 291 and Figure 365; "
     "Section 111.15's sentence on what the dialog fits; `interfaces.md` Section 13.8 on what the page sends and keeps; "
     "the record `research_records/pz_fit/relative_fit_checks.txt` from the two checks' outputs, the render's folder "
     "written OUT_DIR; these rows; each edit a function of the text, which the commit applies to the committed "
     "versions.", "Historical"),
    ("`pz_fit/commit_pzfit_relative.py`",
     "The commit of the fit relative to the reference (`fra.js`, `fra_fit.js`, `fra_page_check.js`, the render's "
     "check), Section 114 with its figure, `interfaces.md` and these scripts through a temporary index; the shared "
     "files as their committed versions with these edits alone.", "Historical"),
]


def edit_readme(text):
    lines = text.split("\n")
    r = [i for i, ln in enumerate(lines) if ln.startswith(RENDER_ROW)]
    assert len(r) == 1 and lines[r[0]].endswith(" | Check |") and "plan Section 114" not in lines[r[0]]
    lines[r[0]] = lines[r[0]][:-len(" | Check |")] + RENDER_ADD + " | Check |"
    at = [i for i, ln in enumerate(lines) if ln.startswith("| `pz_fit/commit_pzfit_norm_finding.py` |")]
    assert len(at) == 1 and not any(ln.startswith("| " + ROWS[0][0]) for ln in lines)
    lines[at[0] + 1:at[0] + 1] = [f"| {a} | {b} | {c} |" for a, b, c in ROWS]
    return "\n".join(lines)


# ---- the record ------------------------------------------------------------------------------------------------------

def write_record(render_out, page_out, render_dir):
    render = Path(render_out).read_text(encoding="utf-8")
    for form in {str(Path(render_dir)), str(Path(render_dir)).replace("\\", "/")}:
        render = render.replace(form, "OUT_DIR")
    page = Path(page_out).read_text(encoding="utf-8").split("\n")
    s = next(i for i, ln in enumerate(page) if ln.startswith("the curve fit relative to the reference (Section 114)"))
    block = page[s:]
    head = [
        "The checks of plan Section 114, the curve fit relative to the reference marked.",
        "",
        "1. frontend/checks/fra_page_check.js, its block on the data the dialog takes (the lines from that block on):",
        "",
    ]
    mid = [
        "",
        "2. notes/framework/scripts_archive/pz_fit/pzfit_dialog_render.py OUT_DIR --check-exe PZFIT_CHECK, the program",
        "   pzfit_check of a release build of the gateway's fit as committed in 5ed3177f (unchanged since); its whole",
        "   output, the fit relative to the reference from \"H is #5\" on:",
        "",
    ]
    RECORD.write_text("\n".join(head + block + mid) + render.rstrip("\n") + "\n", encoding="utf-8")


def edited(path, fn):
    """The file's new bytes: fn applied to its text with LF line ends, written back with the ends it had."""
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    new = fn(raw.replace("\r\n", "\n"))
    return (new.replace("\n", "\r\n") if crlf else new).encode("utf-8")


def main():
    write_record(*sys.argv[1:4])
    # every edit made before any file is written, so that a failed one leaves all three as they were
    out = {path: edited(path, fn) for path, fn in ((PLAN, edit_plan), (INTERFACES, edit_interfaces),
                                                   (README, edit_readme))}
    for path, data in out.items():
        path.write_bytes(data)
    text = PLAN.read_bytes().decode("utf-8").replace("\r\n", "\n")
    sec = text[text.index("\n## 114."):]
    over = [ln for ln in sec.split("\n") if len(ln) > WIDTH and not ln.startswith("|")]
    print(f"Section 114 placed, 111.15's sentence, interfaces 13.8, README rows and the record written; "
          f"Section 114's lines over {WIDTH} outside tables: {len(over)}")
    for ln in over:
        print("  " + ln)


if __name__ == "__main__":
    main()
