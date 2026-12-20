"""Plan Section 113 brought to the user's answers and to the user's question on normalized results: Table 289 given a
column of the answers and the heading "decided"; Section 113.8, the decisions as answered and what they mean for the
build; Section 113.9 with Table 290, why the fit and the exported model take H1 as measured and not as the 1k Norm
switch shows it (pzfit_norm_question.py, research_records/pz_fit/norm_question.txt); the archive README's rows. Each
edit is a function of the text, so that commit_pzfit_norm_finding.py applies the same edits to the committed versions.

Run:  python notes_pzfit_norm_finding.py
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


HEAD_OLD = "## 113. The curve fit and its measurement exported for MATLAB and Python (planned)"
HEAD_NEW = "## 113. The curve fit and its measurement exported for MATLAB and Python (decided)"
CAPTION_OLD = "*Table 289. The export's decisions, their cases and the suggestion; the suggestion is a suggestion only.*"
CAPTION_NEW = "*Table 289. The export's decisions, their cases, the suggestion and the user's answer (Section 113.8).*"
DECIDED = {
    "| Decision | Cases | Suggestion |": "| Decision | Cases | Suggestion | Decided |",
    "|---|---|---|": "|---|---|---|---|",
    "D1 The formats": "MATLAB script and Python script",
    "D2 Where the file is made": "In the page",
    "D3 The measurement written": "As the list shows it, and among the list's Save buttons",
    "D4 The delay in Python": "A number beside the model, the scripts showing its use",
    "D5 Where it is in the page": "The dialog and the list",
    "D6 The units of the model": "rad/s with hertz beside",
}

S1138 = "\n\n".join([
    "### 113.8 The decisions as the user answered them",
    wrap("The user answered each decision of Table 289, its last column:"),
    bullets([
        "D1: the MATLAB script and the Python script; no MAT-file and no JSON.",
        "D2 and D5: the file made in the page and saved by the browser, from the curve-fit dialog (the table shown "
        "with its measurement) and from the measurements' list (a measurement, with its own fit when it has one).",
        "D3: the measurement as the list shows it, the 1k Norm switch applied when it is on; \"also in UI, show it "
        "among the save buttons\": the list's export stands with Save and Save norm. The model written stays the fit "
        "of $H_1$ as measured (Section 113.9). When the measurement is shown normalized, the scripts also carry the "
        "complex value at 1 kHz it was divided by, and divide the model's response by it, so that model and data "
        "compare as the page draws them.",
        "D4 and D6: the model in rad/s with the values in hertz beside it, and the delay a number; \"the generated .py "
        "and .m file should show the use of the delay value\": MATLAB's model takes it as `InputDelay`, and both "
        "scripts compute the model's response at the measurement's frequencies with the delay applied, "
        "$e^{-j\\omega T}$ written out, beside the data."]),
])

S1139 = "\n\n".join([
    "### 113.9 Why the fit and the exported model take $H_1$ as measured",
    wrap("The user asked whether the fit of a measurement normalized at 1 kHz should be based on the normalized result. "
         "It should not, and the dialog has never done so: it fits $H_1$ as measured, a run measured normalized with "
         "its 1 kHz value added back (Section 111.15). Only what is drawn follows the normalization."),
    bullets([
        "The 1k Norm switch divides every point by one complex number, $c = H(1\\ \\mathrm{kHz})$. A constant factor "
        "moves no pole and no zero; it changes the gain only, $K \\to K/c$.",
        "The magnitude of $c$ is harmless. $K/\\lvert c \\rvert$ is a gain like any other, each point's SNR stays as it "
        "was, since signal and noise are divided alike, and the fit is the same.",
        "The phase of $c$ is not. $K/c$ is complex: a rotation by $-\\arg c$ at every frequency. A model with real "
        "coefficients, a real gain and its complex roots in pairs has $H(-f) = \\overline{H(f)}$, and no such model "
        "turns the phase by one angle at every frequency, except 180° with a negative gain; a delay turns it in "
        "proportion to $f$. The fit then builds the rotation from roots the system does not have, a ladder of real "
        "poles and zeros alternating over the band, as a rational function approximates a constant phase, and the "
        "system's own roots move or are lost.",
        "The 1 kHz value is itself measured or interpolated. Dividing by it puts its error on every point alike, and "
        "the 1 kHz point becomes exactly one, with no variance; the test of Eq. 456 takes each point's noise as its "
        "own and independent, which then no longer holds."]),
    wrap("Table 290 shows it on response A of Section 111.3, fitted by the gateway's own code "
         "(`scripts_archive/pz_fit/pzfit_norm_question.py`, `research_records/pz_fit/norm_question.txt`). Dividing by "
         "the magnitude leaves the roots and $\\chi^2_\\nu$ as they were and divides $K$ by 4.94. A's phase at 1 kHz is "
         "$-179.35^\\circ$, nearly a sign, which a negative gain gives; the $0.65^\\circ$ left still adds a right-half-plane "
         "pair near 166 Hz and moves the 19.98 Hz pole to 19.33 Hz. With A's delay of 0.25 ms taken out, the phase at "
         "1 kHz is $-89.34^\\circ$, and the normalized data take 11 poles and 10 zeros, a ladder from 18 Hz to 25 kHz, "
         "with no pole near 20 Hz left."),
    wrap("*Table 290. Response A of Section 111.3 fitted by the gateway (Max Order, SNR weights, the test of Eq. 456 "
         "with $k = 3$) as measured and normalized at 1 kHz: the phase divided out, the outcome, the free poles and "
         "zeros, $\\chi^2_\\nu$ and the roots. The delay is entered as A's 0.25 ms in the first three rows and none in "
         "the last two; with the delay fitted the normalized rows give 4 poles and 2 zeros, and 11 and 9.*"),
    "\n".join([
        "| Data fitted | Phase divided out | Outcome | Poles / zeros | $\\chi^2_\\nu$ | Roots |",
        "|---|---|---|---|---|---|",
        "| A as measured | none | Good | 3 / 1 | 0.829 | 19.98 Hz; 999.83 Hz with $Q$ 5.00; a zero at 0.083 Hz |",
        "| A, its magnitude at 1 kHz divided out | none | Good | 3 / 1 | 0.829 | The same; $K$ divided by 4.94 |",
        "| A, 1k Norm | $-179.35^\\circ$ | Good | 4 / 3 | 1.07 | 19.33 Hz; 998.75 Hz with $Q$ 4.99; a right-half-plane "
        "pole and zero at 167 and 165 Hz; zeros at 0.23 Hz and 932 kHz |",
        "| A without its delay, as measured | none | Good | 3 / 1 | 0.829 | As in the first row |",
        "| A without its delay, 1k Norm | $-89.34^\\circ$ | Good | 11 / 10 | 1.10 | 999.16 Hz with $Q$ 4.97, and 19 "
        "real roots from 18 Hz to 25 kHz alternating between poles and zeros, 9 in the right half-plane; no pole "
        "near 20 Hz |"]),
    wrap("So the fit and the exported model keep $H_1$ as measured, and the normalization is shown where it belongs: "
         "the overlay is normalized by the value the data it is drawn over were divided by (`fitOverlay` in "
         "`fra.js`), the list's new entry takes the measurement's 1k Norm switch (Section 111.15), and the exported "
         "scripts divide the model's response by the same value as the data (Section 113.8)."),
])

ROWS = [
    ("`pz_fit/pzfit_norm_question.py`",
     "Response A fitted by `pzfit_check --reply` as measured, with its magnitude at 1 kHz divided out and with its "
     "complex value at 1 kHz divided out (the 1k Norm switch), and the same without its delay: each fit's outcome, "
     "orders, chi2/nu, gain, delay and roots. Argument: the `pzfit_check` program.",
     "`research_records/pz_fit/norm_question.txt` (plan Section 113.9, Table 290)"),
    ("`pz_fit/notes_pzfit_norm_finding.py`",
     "Plan Section 113 brought to the user's answers (Table 289's last column, Section 113.8) and Section 113.9 with "
     "Table 290, why the fit and the exported model take H1 as measured; these rows; each edit a function of the "
     "text, which the commit applies to the committed versions.", "Historical"),
    ("`pz_fit/commit_pzfit_norm_finding.py`",
     "The commit of that change, the script and its record through a temporary index; the plan and this README as "
     "their committed versions with these edits alone.", "Historical"),
]


def edit_plan(text):
    for pat, top in ((r"\\tag\{(\d+)\}", 469), (r"\n\*Table (\d+)\.", 289), (r"\n\*Figure (\d+)\.", 364)):
        hi = max(int(x) for x in re.findall(pat, text))
        assert hi == top, (pat, hi)
    assert text.rindex("\n## ") == text.index("\n## 113.") and "### 113.8" not in text
    for old, new in ((HEAD_OLD, HEAD_NEW), (CAPTION_OLD, CAPTION_NEW)):
        assert text.count(old) == 1, old[:40]
        text = text.replace(old, new)
    lines = text.split("\n")
    start = lines.index("| Decision | Cases | Suggestion |")
    for i in range(start, start + 8):
        ln = lines[i]
        if ln in DECIDED:
            lines[i] = DECIDED[ln]
            continue
        key = ln.split(" | ")[0][2:]
        assert key in DECIDED, ln
        lines[i] = ln + f" {DECIDED[key]} |"
    text = "\n".join(lines).rstrip("\n")
    return text + "\n\n" + S1138 + "\n\n" + S1139 + "\n"


def edit_readme(text):
    lines = text.split("\n")
    at = [i for i, ln in enumerate(lines) if ln.startswith("| `pz_fit/commit_pzfit_export_plan.py` |")]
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
    print(f"Section 113 decided, 113.8 and 113.9 placed, README rows written; its lines over {WIDTH}: {len(over)}")


if __name__ == "__main__":
    main()
