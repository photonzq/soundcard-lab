"""Plan Section 116, the MATLAB and Python scripts as built (Tables 294 and 295, Figure 367), Section 113's heading
pointing to it, interfaces.md Section 13.9, the archive README's rows, and the record of the checks,
research_records/fra_export/scripts_checks.txt, from the checks' outputs, the render's output folder written OUT_DIR.
Each edit of a shared file is a function of its text, so that commit_fra_export_built.py applies the same edits to the
committed versions.

Run:  python notes_fra_export_built.py EXPORT_CHECK_OUT MATLAB_OUT PAGE_CHECK_OUT RENDER_OUT RENDER_DIR
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FW = HERE.parents[1]
PLAN = FW / "framework_plan.md"
INTERFACES = FW / "interfaces.md"
README = FW / "scripts_archive" / "README.md"
RECORD = FW / "research_records" / "fra_export" / "scripts_checks.txt"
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


# ---- the plan --------------------------------------------------------------------------------------------------------

H113_OLD = "## 113. The curve fit and its measurement exported for MATLAB and Python (decided)"
H113_NEW = "## 113. The curve fit and its measurement exported for MATLAB and Python (decided; built, Section 116)"

INTRO = (
    "Section 113 planned the export, and the user chose the MATLAB script and the Python script, made in the page and "
    "offered in the curve-fit dialog and among the measurements' list's save buttons, the model in rad/s with hertz "
    "beside it and the delay shown in use (Section 113.8). For the page the user added: \"in the UI they shall be "
    "separate buttons\". Since then the fit is made relative to the reference marked (Section 114) and of the data as "
    "the plots show them (Section 115), so each script pairs a model with the data it was fitted to. It is built: "
    "`frontend/web/fra_export.js` writes the scripts, `fra.js` gathers what they hold and saves them, and `fra_fit.js` "
    "has the dialog's buttons."
)

S1161_ITEMS = [
    "The measurements' list has Save .m and Save .py after Save norm., for the measurement picked last with its own "
    "fit where it has one: `fra_5.m` and `fra_5.py` for measurement 5. Without a fit the file holds the measurement "
    "alone, as the list shows it, its gain as the 1k Norm switch shows it.",
    "The curve-fit dialog has Save .m and Save .py beside Add to the list, for the table shown: `fra_5_fit`, "
    "`fra_5_table1` or `fra_5_table2`, with `.m` or `.py`. Its line under the table says \"Saved fra_5_fit.m\", or why "
    "not. An information icon beside the buttons says what the scripts hold (Figure 367).",
    "The names hold letters, digits and underscores only, so that MATLAB can run a script by its name and Python can "
    "import it; the CSVs' names, `fra-5.csv`, keep their hyphen.",
    "The data are those the table was fitted to: $H_1$ as measured, over the table's reference as measured where it has "
    "one (Eq. 470 for each point's SNR), the gain raised by the table's `shown_db` (Section 115.2). So model and data "
    "agree even after the 1k Norm switches or the reference marked change; while nothing has changed since the fit, "
    "they are the measurement as the list and the plots show it, as decision D3 asked. A table whose reference is gone "
    "is refused in the dialog; the list writes the measurement as it shows it, without the model, and a comment line "
    "says why.",
    "Comment lines open each file: the measurement's number, the list's words, its run, method, inputs, output and "
    "level; how its data were taken; the model's source, with a measurement's own fit's outcome, region and setup; "
    "and the time it was written, as the CSVs give it (`interfaces.md`, Section 37). The page knows no version of the "
    "program to write.",
    "Each number is written as the shortest decimal text that reads back as the same double, JavaScript's `String`, "
    "which MATLAB and Python both read exactly; Section 113.2 had 17 significant digits, which reach the same with "
    "longer text. A missing value is `NaN` in MATLAB and `nan` in Python. The files are ASCII: the page's words with "
    "$\\chi$, $\\nu$, a superscript, a minus sign or a degree sign are spelt out.",
    "The delay, as the user asked, is shown in use. MATLAB's model takes it as `InputDelay`; both scripts compute "
    "`H_model`, the model's response at the measurement's frequencies, with $e^{-j\\omega T}$ written out. Python's "
    "model is python-control's `zpk` where it is installed, else SciPy's `ZerosPolesGain`, with $T$ beside it; a comment "
    "names `control.pade(T, n)` for a Pade approximant.",
]

TABLE294 = "\n".join([
    wrap("*Table 294. The variables each script leaves: the measurement's data, and with a table the model in hertz "
         "(Eq. 449) and in rad/s (Section 113.1), its response and the tools' objects.*"),
    "",
    "| Variable | Content | MATLAB | Python |",
    "|---|---|---|---|",
    "| `f_hz` | The measurement's frequencies (Hz) | Column | Array |",
    "| `H` | The data at each frequency, NaN where a point has no value | Complex column | Complex array |",
    "| `snr_db` | Each point's SNR (dB), NaN where it has none | Column | Array |",
    "| `z_hz`, `p_hz` | The zeros and the poles in hertz, each pair listed twice | Complex columns | Complex arrays |",
    "| `z_fixed`, `p_fixed` | The roots entered as fixed | `logical` | `bool` arrays |",
    "| `K_hz`, `T` | The gain $K$ of Eq. 449 and the delay $T$ (s) | Numbers | Numbers |",
    "| `z`, `p`, `k` | The model in rad/s: $2\\pi z_\\mathrm{Hz}$, $2\\pi p_\\mathrm{Hz}$, $K (2\\pi)^{P - Z}$ | Computed "
    "in the script | Computed in the script |",
    "| `H_model` | $k \\prod (s - z) / \\prod (s - p)\\, e^{-j\\omega T}$ at `f_hz`, $s = j\\omega$ | Column | Array |",
    "| `sys`, `model` | The model as the tools' object | `sys = zpk(z, p, k, 'InputDelay', T)` with the Control System "
    "Toolbox | `model = control.zpk(z, p, k)`, else `scipy.signal.ZerosPolesGain(z, p, k)` |",
    "| `meas` | The data as frequency-response data | `frd(H, f_hz, 'FrequencyUnit', 'Hz')` with the toolbox, the "
    "points with a value | `control.frd(H, 2 pi f_hz)` with python-control, else `None` |",
])

FIG367 = "\n".join([
    "![Figure 367](figures/framework_fra_export_buttons.png)",
    "",
    wrap("*Figure 367. The scripts' buttons, rendered without engine or gateway "
         "(`scripts_archive/pz_fit/pzfit_dialog_render.py`; cropped by "
         "`scripts_archive/fra_export/fig_fra_export_buttons.py`): Save .m and Save .py in the measurements' list after "
         "Save norm., and in the curve-fit dialog beside Add to the list with their information icon; response A picked "
         "last, shown with its 1k Norm switch on, and the fit made of it so.*"),
])

S1162_PARA = (
    "Table 295 lists the checks (`research_records/fra_export/scripts_checks.txt`). The writers are checked in Node "
    "with the Python script run, the MATLAB script in MATLAB, the list's buttons in the page check, and both buttons of "
    "each place in a headless Edge, whose downloads are run in Python and one in MATLAB."
)

TABLE295 = "\n".join([
    wrap("*Table 295. The checks of the scripts: each check, what it reads and what it found.*"),
    "",
    "| Check | What it reads | Found |",
    "|---|---|---|",
    "| `frontend/checks/fra_export_check.js` | Both scripts of a table with a fixed pole, a pair and a delay, and of "
    "data with a missing point and awkward numbers ($10^{-300}$, $5 \\times 10^{300}$, $-0$); the Python script run "
    "with `runpy` | 31 checks pass: every number read back as the same double, NaN where missing, ASCII; the Python "
    "script's `H` exact, `H_model` within $1.2 \\times 10^{-15}$ of `fra_fit.js`'s synthesis with the delay, `k` exact, "
    "its model SciPy's `ZerosPolesGainContinuous`; a measurement without model or SNR, a model without roots |",
    "| `scripts_archive/fra_export/fra_export_matlab_check.m` in MATLAB | The same MATLAB script run | `H_model` within "
    "$1.19 \\times 10^{-15}$ of the synthesis, the data the same doubles and the missing point NaN, `k` exact; no "
    "Control System Toolbox there, so `zpk` and `frd` not built |",
    "| `frontend/checks/fra_page_check.js` | The list's buttons on a measurement of three points | 10 checks pass: "
    "the names, no model without a fit, $H$ at 1 kHz as measured and of magnitude 1 at $-45^\\circ$ with 1k Norm on, "
    "the own fit's model and words, no model and the reason when its reference is gone |",
    "| `pzfit_dialog_render.py` | The four buttons clicked with A shown normalized and its fit made so; the downloads "
    "run in Python, one in MATLAB | `fra_1_fit.m`, `fra_1_fit.py`, `fra_1.m`, `fra_1.py`; the dialog's line \"Saved "
    "fra_1_fit.m\"; the data A times 0.202277 ($-13.8811$ dB) within $8.1 \\times 10^{-16}$, `K_hz` the fit's, "
    "`H_model` within 0.157 dB and 0.87° of the data, the same in MATLAB |",
])

OPEN = (
    "Two branches have not run here: python-control is not installed beside SciPy, so the Python scripts built SciPy's "
    "model and left `meas` empty, and the MATLAB has no Control System Toolbox, so `zpk` and `frd` were not built. "
    "Both follow the tools' documented calls of Section 113.1."
)


def section116():
    parts = [
        "## 116. The scripts for MATLAB and Python as built",
        wrap(INTRO),
        "### 116.1 Separate buttons in the list and in the dialog, each script with the data its model was fitted to",
        bullets(S1161_ITEMS),
        TABLE294,
        FIG367,
        "### 116.2 The checks",
        wrap(S1162_PARA),
        TABLE295,
        wrap(OPEN),
    ]
    return "\n\n".join(parts)


def edit_plan(text):
    for item in ("\n## 116.", "*Table 294.", "*Table 295.", "*Figure 367."):
        assert item not in text, item
    assert text.count(H113_OLD) == 1
    text = text.replace(H113_OLD, H113_NEW)
    return text.rstrip("\n") + "\n\n" + section116() + "\n"


# ---- interfaces.md ---------------------------------------------------------------------------------------------------

S139 = [
    "### 13.9 The measurement and the curve fit as MATLAB and Python scripts",
    wrap("The FRA page writes a measurement, with a table of the curve fit, as a script for MATLAB or for Python, and the "
         "browser saves it (`framework_plan.md`, Sections 113 and 116; `web/fra_export.js`). No message goes to the "
         "gateway."),
    wrap("**Where.** The measurements' list's `#fra-hist-save-m` (Save .m) and `#fra-hist-save-py` (Save .py), after "
         "Save norm., write the measurement picked last with its own fit where it has one, as `fra_N.m` or `fra_N.py`, "
         "N its number. The curve-fit dialog's `#fra-fit-save-m` and `#fra-fit-save-py`, beside Add to the list, write "
         "the table shown with the measurement as `fra_N_fit`, `fra_N_table1` or `fra_N_table2` with `.m` or `.py`; its "
         "line, `#fra-fit-table-note`, says \"Saved fra_5_fit.m\" or why not. The names hold letters, digits and "
         "underscores only, so that MATLAB runs a script by its name and Python imports it."),
    wrap("**The data.** With a table, the measurement as the table was fitted to it: $H_1$ as measured, over its "
         "reference's $H_1$ as measured when the table has `relative_to` (the reference interpolated against $\\log f$, "
         "NaN beyond its span, each point's SNR from both by the plan's Eq. 470), the gain raised by the table's "
         "`shown_db` (Section 13.8). The dialog refuses a table whose reference is gone; the list then writes the "
         "measurement without the model, and a comment line says why. Without a table, the measurement as the list "
         "shows it, its gain as the 1k Norm switch shows it."),
    wrap("**The variables** (the plan's Table 294). `f_hz`; `H`, complex, NaN where a point has no value; `snr_db`, NaN "
         "where a point has none. With a table: `z_hz` and `p_hz`, complex, each pair listed twice; `z_fixed` and "
         "`p_fixed`; `K_hz`; `T` in seconds; `z`, `p` and `k` in rad/s ($z = 2\\pi z_\\mathrm{Hz}$, "
         "$p = 2\\pi p_\\mathrm{Hz}$, $k = K (2\\pi)^{P-Z}$); `H_model`, the model at `f_hz` with $e^{-j\\omega T}$; the "
         "model as an object, MATLAB's `sys = zpk(z, p, k, 'InputDelay', T)` where the Control System Toolbox is there "
         "and Python's `model`, python-control's `zpk` or else SciPy's `ZerosPolesGain`. Last `meas`, the data as "
         "frequency-response data: MATLAB's `frd` in hertz, the points with a value, or python-control's `frd` in "
         "rad/s, else `None`."),
    wrap("**The text.** Comment lines first: the measurement (its number, the list's words, run, method, inputs, output "
         "and level), how its data were taken, the model's source with a fit's outcome, region and setup, and the time "
         "written as `written:` and `written_unix:` (Section 37). Each number is the shortest decimal text that reads "
         "back as the same double; a missing one is `NaN` in MATLAB and `nan` in Python. The files are ASCII: the "
         "page's words with $\\chi$, $\\nu$, a superscript, a minus sign or a degree sign are spelt out."),
    wrap("**Checks.** `frontend/checks/fra_export_check.js` (the writers, the Python script run; `--write DIR` for "
         "MATLAB), `notes/framework/scripts_archive/fra_export/fra_export_matlab_check.m`, `fra_page_check.js` (the "
         "list's buttons) and `notes/framework/scripts_archive/pz_fit/pzfit_dialog_render.py` (the buttons in a "
         "headless Edge, the downloads run)."),
]


def edit_interfaces(text):
    assert "### 13.9 " not in text
    marker = "\n## 14. Requests from the front end to the engine"
    assert text.count(marker) == 1
    return text.replace(marker, "\n" + "\n\n".join(S139) + "\n" + marker)


# ---- the archive's README --------------------------------------------------------------------------------------------

RENDER_ROW = "| `pz_fit/pzfit_dialog_render.py` |"
RENDER_ADD = (" Last, the scripts (plan Section 116): the dialog's and the list's Save .m and Save .py clicked, the "
              "downloads caught in OUT_DIR/downloads, and the Python ones run: their data against A divided by its gain "
              "at 1 kHz, their K_hz against the fit's, their model's response against their data.")
ROWS = [
    ("`fra_export/fra_export_matlab_check.m`",
     "Runs in MATLAB the script that `frontend/checks/fra_export_check.js --write DIR` writes and compares its data and "
     "its model's response with the synthesis written beside it; with the Control System Toolbox also `zpk` with its "
     "delay through `freqresp`, and `frd`. Set `export_dir` first.", "Check"),
    ("`fra_export/fig_fra_export_buttons.py`",
     "Plan Figure 367: the list's and the dialog's Save .m and Save .py, cropped from `pzfit_dialog_render.py`'s "
     "screenshot `fit_norm_on.png` and set side by side.", "Plan"),
    ("`fra_export/notes_fra_export_built.py`",
     "Plan Section 116 (Tables 294 and 295, Figure 367), Section 113's heading, `interfaces.md` Section 13.9, these rows "
     "and the record `research_records/fra_export/scripts_checks.txt`; each edit a function of the text, which the "
     "commit applies to the committed versions.", "Historical"),
    ("`fra_export/commit_fra_export_built.py`",
     "The commit of the scripts (`fra_export.js`, `fra.js`, `fra_fit.js`, `fra.html`, the checks), Section 116 with its "
     "figure and record, `interfaces.md` and these scripts through a temporary index; the shared files as their "
     "committed versions with these edits alone.", "Historical"),
]


def edit_readme(text):
    lines = text.split("\n")
    r = [i for i, ln in enumerate(lines) if ln.startswith(RENDER_ROW)]
    assert len(r) == 1 and lines[r[0]].endswith(" | Check |") and "plan Section 116" not in lines[r[0]]
    lines[r[0]] = lines[r[0]][:-len(" | Check |")] + RENDER_ADD + " | Check |"
    at = [i for i, ln in enumerate(lines) if ln.startswith("| `fra_norm/commit_fra_norm_gain_only.py` |")]
    assert len(at) == 1 and not any(ln.startswith("| " + ROWS[0][0]) for ln in lines)
    lines[at[0] + 1:at[0] + 1] = [f"| {a} | {b} | {c} |" for a, b, c in ROWS]
    return "\n".join(lines)


# ---- the record ------------------------------------------------------------------------------------------------------

def write_record(export_out, matlab_out, page_out, render_out, render_dir):
    page = Path(page_out).read_text(encoding="utf-8").split("\n")
    s = next(i for i, ln in enumerate(page) if ln.startswith("the list's Save .m and Save .py"))
    render = Path(render_out).read_text(encoding="utf-8")
    for form in {str(Path(render_dir)), str(Path(render_dir)).replace("\\", "/")}:
        render = render.replace(form, "OUT_DIR")
    rl = render.split("\n")
    rs = next(i for i, ln in enumerate(rl) if ln.startswith("  the dialog's line after Save .m"))
    out = (["The checks of plan Section 116, the MATLAB and Python scripts.", "",
            "1. node frontend/checks/fra_export_check.js --python PYTHON (anaconda's Python with NumPy and SciPy, no "
            "python-control):", ""] + Path(export_out).read_text(encoding="utf-8").rstrip("\n").split("\n") +
           ["", "2. MATLAB (without the Control System Toolbox):", ""] +
           Path(matlab_out).read_text(encoding="utf-8").rstrip("\n").split("\n") +
           ["", "3. node frontend/checks/fra_page_check.js, its block on the list's buttons:", ""] + page[s:] +
           ["", "4. notes/framework/scripts_archive/pz_fit/pzfit_dialog_render.py OUT_DIR --check-exe PZFIT_CHECK, its "
            "step on the scripts:", ""] + rl[rs:])
    RECORD.parent.mkdir(parents=True, exist_ok=True)
    RECORD.write_text("\n".join(out).rstrip("\n") + "\n", encoding="utf-8")


def edited(path, fn):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    new = fn(raw.replace("\r\n", "\n"))
    return (new.replace("\n", "\r\n") if crlf else new).encode("utf-8")


def main():
    write_record(*sys.argv[1:6])
    out = {path: edited(path, fn) for path, fn in ((PLAN, edit_plan), (INTERFACES, edit_interfaces),
                                                   (README, edit_readme))}
    for path, data in out.items():
        path.write_bytes(data)
    text = PLAN.read_bytes().decode("utf-8").replace("\r\n", "\n")
    sec = text[text.index("\n## 116."):]
    over = [ln for ln in sec.split("\n") if len(ln) > WIDTH and not ln.startswith("|")]
    print(f"Section 116 placed, 113's heading, interfaces 13.9, the README rows and the record written; Section 116's "
          f"lines over {WIDTH} outside tables: {len(over)}")
    for ln in over:
        print("  " + ln)


if __name__ == "__main__":
    main()
