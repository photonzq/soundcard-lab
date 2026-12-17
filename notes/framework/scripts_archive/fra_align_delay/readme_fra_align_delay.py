"""The scripts archive's index: the rows of fra_align_delay/ (framework_plan.md, Section 89). Run from the repository's
root."""
import pathlib

ROWS = [
    ("edit_engine_main_align.py", "The engine's code 79 (`CMD_FRA_ALIGN`) in `engine_main.cpp`: its name, the stop-settling guard for measuring, the streams' keys (`fra_keys`) set before a run, the handler that reads, measures and forgets the delay kept, and the read left out of the log. Argument: the path of `engine_main.cpp`.", "Historical"),
    ("dsp_check_fra_alignment.cpp.txt", "The text of the check \"FRA delay alignment\" in `engine/diagnostics/dsp_checks.cpp` (a loop through a device of gain 0.5 and delay 137 frames, the check playing the render and capture threads), as `insert_dsp_check.py` inserts it and `fix_pilot_rms.py` corrected it.", "Historical"),
    ("insert_dsp_check.py", "Inserts that check after `check_fra_replies` in `dsp_checks.cpp`, calls it, and includes `xcorr.h`. Argument: the path of `dsp_checks.cpp`.", "Historical"),
    ("fix_pilot_rms.py", "The pilot's rms is its peak over $\\sqrt{3}$, not over 3: the check's reference and its weak path's gain corrected in `dsp_checks.cpp` and in the archived text. Run from the repository root.", "Historical"),
    ("edit_gateway_fra_state.py", "Gateway `fra.cpp`: the alignment's state reset in `fra_init`, cleared with the results, sent to a page that adds the FRA view, and read again when a stream reopens (`fra_tick`). Run from the repository root.", "Historical"),
    ("edit_gateway_fra_actions.py", "Gateway `fra.cpp`: the page's actions `align` (code 79 measuring) and `forget`, each answered with `fra_reply`, and the sweeper's refusal covering `align`. Run from the repository root.", "Historical"),
    ("edit_align_setting.py", "The setting `align_s` (default 1 s) in the gateway's state defaults, in a preset's FRA section (saved, accepted, loaded) and in `preset_file_format.md` Section 7.7. Run from the repository root.", "Historical"),
    ("edit_gateway_fra_check.py", "`gateway/checks/fra_check.cpp`: the stand-in engine answers code 79, the first poll's reference of 4 messages becomes 5 (the alignment's), and the checks of Align delay, forget, `kind: \"align\"` and `fra_align`. Run from the repository root.", "Historical"),
    ("verify_fra_tips.py", "Compares each information tip of a page with its source's conversion (as `info_tips_apply.py` converts it) and the run-time tips with the texts module's JS entries; prints those that differ. Arguments: the repository root, the texts module, the page.", "Reusable"),
    ("edit_fra_page_align.py", "The FRA page's Align time (s) field (in a form of its own), Align delay by Run, and the line of the delay kept with × (`fra.html`, `fra.css`, `fra.js`), the status of an alignment and the setting `align_s`. Run from the repository root.", "Historical"),
    ("tips_fra_align.py", "The tip `fra-align-help` in `frontend_edits/info_tips_texts_fra.py`, and the magnitude's, the phase's and the setup's tips (with `fra.js` and its JS entry) on where the path's delay comes from; then `info_tips_apply.py --only fra-align-help,fra-mag-help,fra-phase-help`. Run from the repository root.", "Historical"),
    ("edit_fra_page_check.py", "`frontend/checks/fra_page_check.js`: the section \"Align delay and the delay kept\", and the FRA-17 check following the setup tip's new wording. Run from the repository root.", "Historical"),
    ("render_align_panel.py", "Figure 232 of the plan: the Measurement setup panel with no delay kept and with one kept, rendered by headless Edge from the page's markup and style sheets and cropped. Arguments: a scratch folder outside the repository, and the PNG to write.", "Plan"),
    ("edit_align_line_two.py", "The line of the delay kept in a fixed room of two lines, worded \"Delay kept: ...\", with the page check's references and the render script. Run from the repository root.", "Historical"),
    ("renumber_13_5.py", "The references to `interfaces.md` Section 13.6 made 13.5 (Section 13 ended at 13.4) in the change's files and in this folder's scripts. Run from the repository root.", "Historical"),
    ("fig_align_threshold.py", "Figure 231 and Table 211 of the plan: the pilot's acceptance $6/\\sqrt{N}$ against the former 0.02 and the largest correlation of unrelated noise, against the pilot's length at 48 kHz and 192 kHz; prints the table's numbers. The PDF goes to the git-ignored `research_records/fra_align/local/`.", "Plan"),
    ("section89.md", "The text of plan Section 89, as inserted.", "Plan"),
    ("section13_5.md", "The text of `interfaces.md` Section 13.5, as inserted.", "Plan"),
    ("notes_fra_align_delay.py", "Inserts plan Section 89, the paragraph closing Section 24.6's \"When the pilot is not found\", and `interfaces.md` Section 13.5 with code 79's row and a sentence in Section 13's single-channel bullet. Run from the repository root.", "Historical"),
    ("readme_fra_align_delay.py", "These rows. Run from the repository root.", "Historical"),
]

p = pathlib.Path("notes/framework/scripts_archive/README.md")
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
if "(`fra_align_delay/`" in s:
    raise SystemExit("the rows are there already")
block = ("\n## The FRA's delay alignment kept for stepped runs with one input (`fra_align_delay/`, plan Section 89)\n\n"
         "| Script | What it did | Status |\n|---|---|---|\n" +
         "".join(f"| `fra_align_delay/{name}` | {what} | {status} |\n" for name, what, status in ROWS))
s = s.rstrip("\n") + "\n" + block
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print(len(ROWS), "rows")
