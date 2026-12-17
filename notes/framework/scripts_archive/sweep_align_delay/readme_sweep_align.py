"""The scripts archive's index: the rows of sweep_align_delay/ (framework_plan.md, Section 89.7). Run from the
repository's root."""
import pathlib

ROWS = [
    ("edit_engine_sweep_align.py", "The engine's side: code 97's `iargs[2]` bit 21 takes the FRA's delay kept in place of $\\Delta$ (`HarmonicsSources.kept_delta`, refused when none is kept), and code 77's `iargs[0]` 2 reads the generator's last applied change. Run from the repository root.", "Historical"),
    ("edit_sweeper_align.py", "The gateway's sweeper: the delay read at the start, an alignment first without one and without a reference input (the FRA's Align time, the sweep's highest level), each block placed Settle after the stimulus's change reaches the input, the phase read by the delay (bit 21). Run from the repository root.", "Historical"),
    ("edit_gateway_fra_sweeps.py", "Gateway `fra.cpp`: align and forget accepted from a page showing the sweep view, `fra_align` and an alignment's status sent to that view too, the delay given to a page that adds it, the status read while a Sweeps page is open; the check hook's target 3. Run from the repository root.", "Historical"),
    ("edit_sweeps_page_align.py", "The Sweeps page's Align time (s) (the FRA's `align_s`), Align delay and the line with × (`sweeps.html`, `sweeps.js`), the line's style moved from `fra.css` to `style.css`. Run from the repository root.", "Historical"),
    ("tips_sweeps_align.py", "The tips `sw-align-help` (new), `sw-help` and `sw-p-phase-help` in `frontend_edits/info_tips_texts_sweeps.py`, and a sentence in `fra-align-help`; then `info_tips_apply.py --only` for each page. Run from the repository root.", "Historical"),
    ("edit_sweeps_page_check.py", "`frontend/checks/sweeps_page_check.js`: the section \"the delay shared with the FRA page\". Run from the repository root.", "Historical"),
    ("edit_sweep_check.py", "`gateway/checks/sweep_check.cpp`: the stand-in engine's codes 72, 77 and 79, the read of code 79 inserted in the two reference scenarios' command lists (`sweep_calc.json`, as text), the cancel and Stop output checks with a delay kept, and four new scenarios. Run from the repository root.", "Historical"),
    ("edit_fra_check_sweeps.py", "`gateway/checks/fra_check.cpp`: the delay's messages to the sweep view (target 3) checked, the first poll's six messages. Run from the repository root.", "Historical"),
    ("edit_command_checks.py", "`engine/diagnostics/command_checks.cpp`: bit 21 with a wrong $\\Delta$ and the delay kept, its refusal without one; the unknown-input refusal moved from bit 21 to bit 22; the request count 5 to 7. Run from the repository root.", "Historical"),
    ("render_sweeps_panel.py", "Figure 233 of the plan: the Sweep panel with no delay kept and with one kept, rendered by headless Edge from the page's markup and style sheets and cropped. Arguments: a scratch folder outside the repository, and the PNG to write.", "Plan"),
    ("section89_7.md", "The text of plan Section 89.7, as inserted.", "Plan"),
    ("rewrap_section89_7.py", "Added the full check run's line to `section89_7.md` and rewrapped it at 120 columns, inline mathematics kept whole. Run from the repository root.", "Historical"),
    ("notes_sweep_align.py", "Inserts plan Section 89.7, and in `interfaces.md` code 77's kind 2, code 97's bit 21 (row and paragraph), a paragraph in Section 13.5 and one in Section 26.3. Run from the repository root.", "Historical"),
    ("readme_sweep_align.py", "These rows. Run from the repository root.", "Historical"),
]

p = pathlib.Path("notes/framework/scripts_archive/README.md")
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
if "(`sweep_align_delay/`" in s:
    raise SystemExit("the rows are there already")
block = ("\n## The Sweeps page sharing the FRA's delay (`sweep_align_delay/`, plan Section 89.7)\n\n"
         "| Script | What it did | Status |\n|---|---|---|\n" +
         "".join(f"| `sweep_align_delay/{name}` | {what} | {status} |\n" for name, what, status in ROWS))
s = s.rstrip("\n") + "\n" + block
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print(len(ROWS), "rows")
