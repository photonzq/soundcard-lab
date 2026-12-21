"""framework_plan.md Section 119.5, the change as built and checked, with Figure 371 (the Generator page with Source 1
on and on no output, from no_output_shot.py's screenshot, cropped to the diagram's top rows and written to
figures/framework_no_output_row.png when a screenshot is given), appended after Section 119.4; and the archive index
rows of no_output_rows/. Each anchor must occur once; each file keeps its line endings.

Usage: python notes_no_output_built.py <repository root> [<no_output_shot.py's generator_1_page.png>]"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
if len(sys.argv) > 2:
    from PIL import Image
    Image.open(sys.argv[2]).crop((0, 0, 1100, 560)).save(ROOT / "notes/framework/figures/framework_no_output_row.png")
    print("figure written")


def edit(rel, fn):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = fn(raw.replace("\r\n", "\n"))
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{rel} written ({'CRLF' if crlf else 'LF'})")


BUILT = """
### 119.5 As built and checked

The change is that of Section 119.4. The engine takes codes 20 and 40's masks as they are, cut to the stream's
outputs (`engine/apps/engine_main.cpp`). The gateway reads a row's mask of 0 as no output (`gen_outputs_mask`) and
gives every output with `gen_every_output`; the offset measurement and a sweep's saved tone send the full mask where
they meant every output; presets write and read a generator row's outputs as an empty list for no output and as
`"all"` for the full mask (`row_outputs_list` and `outputs_mask` with `row` in `preset.cpp`). On the Generator page a
tone or a source can untick its last output and stays on; a row of mask 0 shows no box ticked, the line of what plays
names it "Source 1 (no output)", and its wire is drawn in the accent colour from its block through its filter box to
its modulation box, where another row can take it, and on no bus (Figure 371). The FRA stimulus still keeps one
output. The main page shows a mask of 0 with no box ticked, and the Calibration page counts tone 1 on an output only
where its mask names it. The Python client gives the full mask a name, `EVERY_OUTPUT` (`scm_client/layout.py`).

![Figure 371](figures/framework_no_output_row.png)

*Figure 371. The Generator page with Source 1 on and on no output (a stand-in state, no engine): its On box ticked,
neither output's box ticked, and its wire in the accent colour through its filter box to its modulation box and on no
bus. The Tone generator and Source 2 are off on every output (the full mask); Input 1 plays on output 1.*

Checks on Windows, built with `build.ps1 -RunChecks` in a build folder of its own:

- the engine's 11 diagnostics pass; `mod_checks` part 7 already renders a modulating row whose mask is 0 and finds the
  modulated row's lines with nothing of the modulating row on the output;
- every gateway check program passes; `gen_check` gains part 9 (5 checks: 0 is no output, the full mask every output
  of a stream of two, a mask above its outputs none; 0 of 1818 failed), and `preset_check` a part of 6 checks (an
  empty list loads as mask 0 and `"all"` as the full mask, a saved row of mask 0 writes `[]` and one of the full mask
  `"all"`, an empty list for the FRA's outputs is still refused), which pass;
- the page checks of this change pass: `generator_page_check.js` now checks that unticking a source's last output
  sends mask 0 without `on` and leaves no refusal, that a row on with mask 0 shows no box ticked with its On box ticked,
  is named "(no output)" and has its wire end before the buses, and that the FRA stimulus's last output is refused;
  `calibration_page_check.js` checks the full mask on both outputs and mask 0 on none;
- `generator_render_check.py` passes, its state saying every output by the full mask; with Source 1 on and on no
  output (`no_output_shot.py`) the line of what plays reads "Playing: Input 1, Source 1 (no output), Source 3,
  Source 5." and one more wire is live, Source 1's.

`fra_export_check.js` and three curve-fit checks of `preset_check` failed in the same folder at the same time because
of another change under way there (the curve fit's export and its new setting `stable`); they touch nothing of this
change. Not run: the live checks that play sound through the interface, whose senders of every output now send
`0xFFFFFFFF` (`end_to_end_check.py`, `lockin_end_to_end_check.py`, `feedback_end_to_end_check.py`,
`histogram_live_check.py`, `meters_live_check.py`, `retune_live_check.py`, `tone_bin_lock_check.py`,
`engine_results_check.py`, `passthrough_live_check.py`, `lockin_page_render_check.py`), and the Linux test computer.
"""

ANCHOR_END = ("   42.1) and preset_file_format.md say the new meaning.\n")


def plan(s):
    if s.count(ANCHOR_END) != 1 or "### 119.5" in s:
        raise SystemExit("119.4's end not found once, or 119.5 there already")
    return s.replace(ANCHOR_END, ANCHOR_END + BUILT)


edit("notes/framework/framework_plan.md", plan)

ROWS = """
## A tone or a source on with no output (`no_output_rows/`, plan Section 119)

| Script | Purpose | Output |
|---|---|---|
| `no_output_rows/notes_no_output_question.py` | Plan Sections 119 to 119.3: what stops a row on with no output, what the engine does already, the three ways of saying no output (Table 301) and what the page would show. Argument: the repository root. | Historical |
| `no_output_rows/notes_no_output_choice.py` | Plan Section 119.4: the user's choice, a mask of 0 is no output without a warning, and what it changes. Argument: the repository root. | Historical |
| `no_output_rows/edit_no_output_engine.py` | Codes 20 and 40 take the mask as it is (`engine_main.cpp`). Argument: the repository root. | Historical |
| `no_output_rows/edit_no_output_gateway.py` | `gen_outputs_mask` and `gen_every_output`, the offset measurement's burst, a sweep's saved tone, and the presets' row outputs. Argument: the repository root. | Historical |
| `no_output_rows/edit_no_output_pages.py` | The Generator page (masks as they are, the last output unticked, the line of what plays, the live wire), the main page's boxes and the Calibration page's count. Argument: the repository root. | Historical |
| `no_output_rows/edit_no_output_checks.py` | The page checks' states and new checks, the Python checks' senders of every output, and `EVERY_OUTPUT` in `scm_client/layout.py`. Argument: the repository root. | Historical |
| `no_output_rows/edit_no_output_gwchecks.py` | `gen_check` part 9 and `preset_check`'s part for the rows' outputs. Argument: the repository root. | Historical |
| `no_output_rows/notes_no_output_contract.py` | interfaces.md Sections 5, 8 and 42.1 and preset_file_format.md with the new meaning. Argument: the repository root. | Historical |
| `no_output_rows/no_output_shot.py` | `generator_render_check.py` with Source 1 on and on no output, on ports of its own, for the screenshot of Figure 371. Arguments: the repository root, an output folder. | Screenshots |
| `no_output_rows/notes_no_output_built.py` | Plan Section 119.5 and Figure 371 (cropped from that screenshot when given), and these rows. Arguments: the repository root, the screenshot. | Historical |
| `no_output_rows/commit_no_output.py` | The commit: every file above rebuilt from HEAD's version by these scripts, so that other sessions' edits in the same files stay out, compared with the working files; then a temporary index. | Historical |
"""


def readme(s):
    if "no_output_rows/" in s:
        raise SystemExit("rows already there")
    return s.rstrip("\n") + "\n" + ROWS


edit("notes/framework/scripts_archive/README.md", readme)
