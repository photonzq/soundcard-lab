"""Plan Section 113 placed (planned): the curve fit and its measurement exported for MATLAB and Python, with what the
tools take, five formats, where the file is made (Figures 363 and 364, fig_pzfit_export.py), what it holds, Table 289's
decisions and the checks; Section 111.15's sentence on Add to the list taking the 1k Norm switch of its measurement;
the archive README's rows. Each edit is a function of the text, so that commit_pzfit_export_plan.py applies the same
edits to the committed versions of these shared files. Refuses unless the plan's highest equation, table and figure
are 469, 288 and 362 and Section 112 is its last.

Run:  python notes_pzfit_export_plan.py
"""
import re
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


def numbered(items):
    return "\n".join(wrap(i, f"{n}. ", "   ") for n, i in enumerate(items, 1))


# ---- Section 111.15: Add to the list and the 1k Norm switch ---------------------------------------------------------
ADD_OLD = ("which can be the reference, be saved (its CSV names the table in a comment line) and be kept.")
ADD_NEW = ("which can be the reference, be saved (its CSV names the table in a comment line) and be kept. It takes the "
           "1k Norm switch of that measurement as the list shows it when it is added, so that the fit of a measurement "
           "shown normalized at 1 kHz is shown normalized too, as the user asked (where the normalization can apply to "
           "the new entry; `scripts_archive/pz_fit/pzfit_dialog_render.py` checks both states).")

# ---- Section 113 ----------------------------------------------------------------------------------------------------
S113 = "\n\n".join([
    "## 113. The curve fit and its measurement exported for MATLAB and Python (planned)",
    wrap("The user asked that the curve fit and the measurement it was made from can be exported to common formats, "
         "for use in MATLAB and in Python's control-system packages. The page saves a measurement as CSV (gain in dB "
         "and phase in degrees, `interfaces.md`, Section 8.2) and keeps a fit in the browser only, as its table "
         "(Section 111.15). Neither gives a control-system tool its model or its data without work by hand: the roots "
         "are in hertz where the tools take radians per second, a complex pair is listed once where the tools list "
         "both roots, and the gain changes with the variable. This section sets out what the tools take, the formats, "
         "where the file is made, what it holds, and the decisions for the user (Table 289)."),
    "### 113.1 What the tools take",
    bullets([
        "MATLAB's Control System Toolbox builds a model from zeros, poles and gain with `zpk(z, p, k)`, meaning "
        "$H(s) = k \\prod_i (s - z_i) / \\prod_k (s - p_k)$ with $s$ in radians per second and every complex root listed "
        "with its conjugate; a delay is exact, as the property `InputDelay` in seconds. Measured data become "
        "`frd(H, f, 'FrequencyUnit', 'Hz')`, one complex value per frequency; the System Identification Toolbox's "
        "`idfrd` takes the same data in rad/s.",
        "Python's `control` package (python-control) builds `control.zpk(z, p, k)` and `control.frd(H, omega)` in "
        "rad/s. It has no exact delay, only a Padé approximant (`control.pade`). SciPy's `scipy.signal.ZerosPolesGain` "
        "takes the same roots, and `scipy.io.loadmat` reads MATLAB's MAT-files of version 5, not those of version 7.3, "
        "which are HDF5 files.",
        "The fit's model (Eq. 449) has its roots in hertz: $H(f) = K \\prod_i (jf - z_i) / \\prod_k (jf - p_k)\\, "
        "e^{-j 2\\pi f T}$. With $s = j 2\\pi f$, each factor $(jf - r)$ is $(s - 2\\pi r)/(2\\pi)$, so in rad/s each root "
        "is $2\\pi$ times its value in hertz and the gain is $k = K (2\\pi)^{P-Z}$, with $P$ and $Z$ the numbers of "
        "poles and zeros, a pair counted as two and the fixed roots included. The delay $T$ stays in seconds and "
        "becomes `InputDelay` as it is. The dialog shows the roots this way already with the frequency scale 0.159155 "
        "(Section 111.15)."]),
    "### 113.2 Five formats",
    numbered([
        "**A MATLAB script (`.m`).** The numbers written into a script that builds "
        "`sys = zpk(z, p, k, 'InputDelay', T)` and `meas = frd(H, f, 'FrequencyUnit', 'Hz')` where the Control "
        "System Toolbox is there, and leaves the arrays otherwise. Each number has 17 significant digits, so every "
        "double comes back exactly. It runs as it is and can be read; 1800 points make some 150 kB of text.",
        "**A Python script (`.py`).** The same numbers as lists, the model built with `control.zpk` and "
        "`control.frd` where python-control can be imported, else with SciPy's `ZerosPolesGain`. The delay is a "
        "number beside the model (Section 113.4).",
        "**A MAT-file (`.mat`, version 5).** One binary file with the arrays (the frequencies, H as complex numbers, "
        "each point's SNR, the roots in hertz and in rad/s, both gains, the delay) and text fields for the units and "
        "the source, read by MATLAB's `load`, SciPy's `loadmat`, Octave and Julia. The doubles are exact, but nothing "
        "is built: the user writes `zpk(z, p, k, 'InputDelay', T)`. A writer of version 5 is about 150 lines, a "
        "header and one element per array.",
        "**JSON (`.json`).** The same arrays as text, read by MATLAB's `jsondecode(fileread(name))` and by Python's "
        "`json.load`, complex values as pairs. Every tool reads it; nothing is built.",
        "**CSV.** The measurement's CSV exists (Save); the roots would go in a second CSV, one root to a line with its "
        "real and imaginary parts in hertz and in rad/s. Two files, and the reader must know the conventions."]),
    wrap("The suggestion is 1, 2 and 3: the two scripts give each tool its model and its data in one step, and the "
         "MAT-file is the exact binary that both read; JSON and CSV add little beside them."),
    "### 113.3 Where the file is made",
    bullets([
        "**In the page (suggested, Figure 363).** The dialog writes the file from what the page holds, the table "
        "shown and the measurement it was fitted to, and the browser saves it, as Save does with a CSV. No message and "
        "nothing in the gateway; it works on any device that has the page open, and the file lands where the user is. "
        "The writers are pure functions, checked in Node, and the download in headless Edge.",
        "**In the gateway (limited, Figure 364).** The page sends the table and the measurement, and the gateway "
        "writes the file into the recordings folder, where the Files page lists it. It takes a new message and a C++ "
        "writer for each format, and the file lands on the computer that runs the gateway, not on the device the user "
        "is at. The gateway's HDF5 could write a MAT-file of version 7.3, which SciPy's `loadmat` does not read."]),
    "![Figure 363](figures/framework_pzfit_export_page.png)",
    wrap("*Figure 363. The export made in the page (suggested): the measurement as the fit took it and the table shown, "
         "the roots in rad/s with each pair listed twice, written as a MATLAB script, a Python script or a MAT-file, "
         "and saved by the browser on the device the user is at; the writers checked in Node, the download in headless "
         "Edge. Drawing: `scripts_archive/pz_fit/fig_pzfit_export.py`.*"),
    "![Figure 364](figures/framework_pzfit_export_gateway.png)",
    wrap("*Figure 364. The export made in the gateway (limited): a new message, a writer in C++ for each format, and "
         "the file in the recordings folder of the computer that runs the gateway, listed by the Files page; a MAT-file "
         "of version 7.3 through the gateway's HDF5 would not load in SciPy. Drawing: "
         "`scripts_archive/pz_fit/fig_pzfit_export.py`.*"),
    "### 113.4 What the file holds",
    bullets([
        "**The model:** the table shown (the measurement's own fit, table 1 or table 2) with its fixed roots marked; the "
        "roots in hertz and in rad/s under names that say so (`z_hz`, `p_hz`, `K_hz` and `z`, `p`, `k`), every pair "
        "listed twice, and the delay $T$ in seconds. For the measurement's own fit also its outcome, $\\chi^2_\\nu$, the "
        "region and the settings.",
        "**The measurement:** $H_1$ as the fit took it, a run normalized when measured with its 1 kHz value added "
        "back, at its frequencies in hertz, with each point's SNR in dB (suggested); or as the list shows it, with "
        "the 1k Norm switch. The fit describes the first; the switch is a view, which the tool can apply by dividing "
        "by the value at 1 kHz.",
        "**The delay in Python:** a number beside the model, with the response at $\\omega$ multiplied by "
        "$e^{-j\\omega T}$ in one line of the script (suggested); or a Padé approximant of an order the user sets, "
        "which adds poles and zeros that the fit does not have.",
        "**The source:** the measurement's number and time, its run, inputs, output and level, and the program's "
        "version, as the CSV's comment lines give them."]),
    "### 113.5 Where it is in the page",
    bullets([
        "In the curve-fit dialog, an Export control beside Add to the list: a list of the formats and a button, for "
        "the table shown with its measurement.",
        "In the measurements' list, the same formats for a measurement alone, without a fit, beside Save: a "
        "measurement without a fit is data for those tools as well. The suggestion is both."]),
    "### 113.6 The decisions",
    wrap("*Table 289. The export's decisions, their cases and the suggestion; the suggestion is a suggestion only.*"),
    "\n".join([
        "| Decision | Cases | Suggestion |",
        "|---|---|---|",
        "| D1 The formats | MATLAB script; Python script; MAT-file of version 5; JSON; CSV | MATLAB script, Python "
        "script and MAT-file |",
        "| D2 Where the file is made | In the page, saved by the browser (Figure 363); in the gateway, in the "
        "recordings folder (Figure 364) | In the page |",
        "| D3 The measurement written | As the fit took it ($H_1$ as measured); as the list shows it (the 1k Norm "
        "switch) | As the fit took it |",
        "| D4 The delay in Python | A number beside the model, applied as $e^{-j\\omega T}$; a Padé approximant of a "
        "set order | A number beside the model |",
        "| D5 Where it is in the page | The dialog only; the dialog and the measurements' list | The dialog and the "
        "list |",
        "| D6 The units of the model | rad/s with the values in hertz beside them; hertz only | rad/s with hertz "
        "beside |"]),
    "### 113.7 The checks once it is built",
    bullets([
        "In Node: each writer's output read back, the scripts' numbers parsed and compared to 17 digits, the MAT-file "
        "decoded by a reader in the check; every pair listed twice and the gain converted as in Section 113.1.",
        "In Python: the `.py` run, its model's response compared with the page's synthesis at the measurement's "
        "frequencies, and the MAT-file loaded with SciPy.",
        "In MATLAB, which runs on the Windows computer: the `.m` run, its model's `freqresp` compared with the same "
        "synthesis, and the MAT-file loaded.",
        "In headless Edge: the dialog's Export and the list's export each give a download of the expected name and "
        "content."]),
])

DIALOG_ROW_OLD = "the reply shown, then a fit of Fixed Order 6/6 with Cancel pairs copied to table 1, a pair of zeros deleted and Refine clicked, its reply replacing table 1."
DIALOG_ROW_NEW = ("the reply shown, then a fit of Fixed Order 6/6 with Cancel pairs copied to table 1, a pair of zeros "
                  "deleted and Refine clicked, its reply replacing table 1; Add to the list clicked with response A shown "
                  "as measured and with its 1k Norm switch on, each new entry taking A's switch.")
ROWS = [
    ("`pz_fit/fig_pzfit_export.py`",
     "Plan Figures 363 and 364: an export of the curve fit and its measurement made in the page (suggested) or in "
     "the gateway (limited), as flow diagrams (flow_style.py, its layout check passing); the PDFs to the ignored "
     "`research_records/pz_fit/local/`.", "Plan"),
    ("`pz_fit/notes_pzfit_export_plan.py`",
     "Plan Section 113, the exports for MATLAB and Python (planned: what the tools take, five formats, where the file "
     "is made, what it holds, Table 289's decisions, the checks), Section 111.15's sentence on Add to the list and the "
     "1k Norm switch, these rows; each edit a function of the text, which the commit applies to the committed "
     "versions.", "Historical"),
    ("`pz_fit/commit_pzfit_export_plan.py`",
     "The commit of Add to the list's 1k Norm (`fra.js`, `fra_fit.js`, the render's check), Section 113 with its "
     "figures and these scripts through a temporary index; the plan and this README as their committed versions with "
     "these edits alone.", "Historical"),
]


def edit_plan(text):
    for pat, top in ((r"\\tag\{(\d+)\}", 469), (r"\n\*Table (\d+)\.", 288), (r"\n\*Figure (\d+)\.", 362)):
        hi = max(int(x) for x in re.findall(pat, text))
        assert hi == top, (pat, hi)
    assert "\n## 113." not in text and text.rindex("\n## ") == text.index("\n## 112.")
    blocks = text.split("\n\n")
    hits = [i for i, b in enumerate(blocks) if ADD_OLD in " ".join(b.split("\n"))]
    assert len(hits) == 1, len(hits)
    flat = " ".join(blocks[hits[0]].split("\n"))
    assert flat.count(ADD_OLD) == 1
    blocks[hits[0]] = wrap(flat.replace(ADD_OLD, ADD_NEW))
    text = "\n\n".join(blocks).rstrip("\n")
    return text + "\n\n" + S113 + "\n"


def edit_readme(text):
    assert text.count(DIALOG_ROW_OLD) == 1
    text = text.replace(DIALOG_ROW_OLD, DIALOG_ROW_NEW)
    lines = text.split("\n")
    at = [i for i, ln in enumerate(lines) if ln.startswith("| `pz_fit/commit_pzfit_loopback.py` |")]
    assert len(at) == 1 and not any(ln.startswith(ROWS[0][0]) for ln in lines)
    lines[at[0] + 1:at[0] + 1] = [f"| {a} | {b} | {c} |" for a, b, c in ROWS]
    return "\n".join(lines)


def apply(path, fn):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    new = fn(raw.replace("\r\n", "\n"))
    path.write_bytes((new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))


def main():
    apply(PLAN, edit_plan)
    apply(README, edit_readme)
    text = PLAN.read_bytes().decode("utf-8").replace("\r\n", "\n")
    sec = text[text.index("\n## 113."):]
    over = [ln for ln in sec.split("\n") if len(ln) > WIDTH and not ln.startswith(("|", "#"))]
    print(f"Section 113 placed, 111.15's sentence and the README rows written; its lines over {WIDTH}: {len(over)}")


if __name__ == "__main__":
    main()
