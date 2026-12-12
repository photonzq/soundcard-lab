"""scripts_archive/README.md: the rows of the scripts of the harmonics from a synchronised sweep (framework_plan.md,
Section 43): the four with outputs after histogram_shots.py's row, the edits at the end of the table of edits.
Argument: the repository root."""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "notes" / "framework" / "scripts_archive" / "README.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
OUT = (
    "| `sweep_harmonics_prototype.py` | The harmonics from a synchronised sweep in numpy (Section 43): the engine's "
    "synchronised sweep through a polynomial with band-limited harmonics, the engine's regularised division, the windows "
    "and the band levels of Eqs. (146) to (148), against the polynomial's exact levels; `--save` keeps the response and "
    "the windows for the figure. Arguments: `--seconds`, `--rate`, `--delay`, `--save FILE`. | The prototype's errors "
    "in Section 43; data of Figure 119 |\n"
    "| `fig_sweep_harmonics.py` | One flow diagram for each design of the harmonics from a synchronised sweep (the "
    "gateway, chosen; the page, limited; the engine, rejected), and the deconvolved response of the simulated device "
    "with the windows (from the prototype's data). | Figures 116 to 119, `framework_sweepharm_*` |\n"
    "| `sweepharm_live_diagnostic.py` | Live (starts the engine and the gateway; plays a stepped sine and a "
    "synchronised sweep through the speaker): the sweep's harmonic levels read as the gateway reads them, each beside "
    "the band power of a window at the end of the tail and the stepped sine's level; `--raw` for Windows' unprocessed "
    "input, `--gateway` for the gateway's own levels and floors. | The live results of Section 43 |\n"
    "| `sweepharm_shots.py` | Live, in a headless Edge with a fresh profile: the FRA page run with the synchronised "
    "sweep as a user would (Run), the Distortion plot and the impulse plot over the whole record saved, the readout, "
    "the message line and the page's errors printed. Arguments: `--out DIR`, `--repo ROOT`. | Figures 120 and 121, "
    "`framework_sweepharm_page_*` |\n"
)
EDITS = [
    ("sweepharm_plan.py", "`../framework_plan.md`, Section 43: the harmonics from a synchronised sweep (Figures 116 to "
     "119, Table 83, Eqs. 143 to 150), inserted before the References."),
    ("sweepharm_plan_fixes.py", "`../framework_plan.md`, Section 43: two inline equations rewrapped onto one line each, "
     "the early mention of Figure 119 dropped, and the Distortion plot's own Save CSV named (that last replacement was "
     "applied on its own, after the first three)."),
    ("sweepharm_contract.py", "`../interfaces.md`: Section 13.3, the harmonics from the synchronised sweep (the "
     "response kept ahead of the origin, the gateway's reading, `fra_harmonics`, the page), and Section 13's sentence on "
     "the 100 ms kept."),
    ("sweepharm_contract_page.py", "`../interfaces.md`, Section 13.3's page paragraph after the page was built (the THD "
     "and the 2nd to the 4th harmonic drawn as for the stepped sine, the readout, the message line, the CSV)."),
    ("sweepharm_engine.py", "`engine/src/fra_run.cpp`: the synchronised sweep's impulse result kept from "
     "max(0.1 s, L ln(K + 1)) ahead of the origin (Eq. 150), `SweepPlan::ir_before`."),
    ("sweepharm_gateway.py", "`gateway/src/fra.cpp`: `fra_harmonics` computed once when a synchronised sweep's impulse "
     "arrives, sent after `fra_impulse`, replayed to a new subscriber, forgotten with the impulse."),
    ("sweepharm_page.py", "`frontend/web/fra.js` and `fra.html`: the sweep's harmonics in the Distortion plot on their "
     "own frequencies, the readout, the message line, the marks in the impulse plot, the plot's own Save CSV, the "
     "sweep's paragraph in the plot's information."),
    ("sweepharm_page_check.py", "`frontend/checks/fra_page_check.js`: the mock canvas keeps what fillText writes, and "
     "the section on the sweep's harmonics."),
    ("sweepharm_live.py", "`frontend/checks/fra_live_check.py`: the page keeps `fra_harmonics`, the impulse's first "
     "frame at max(0.1 s, L ln 6), the message checked, and a first comparison with the stepped sine (replaced by "
     "`sweepharm_live_noise.py`)."),
    ("sweepharm_noise.py", "`gateway/src/sweep_harmonics.{h,cpp}`: the window capped at 0.1 s and each level's noise "
     "floor (Eq. 151) with the THD's, after the live run showed the speaker-and-microphone readings to be the floor."),
    ("sweepharm_noise_check.py", "`gateway/checks/sweep_harmonics_check.cpp`: checks of the noise floor and of the "
     "window's cap."),
    ("sweepharm_noise_check2.py", "`gateway/checks/sweep_harmonics_check.cpp`: the noise added over the whole record, "
     "the 5th harmonic's comparison over bands of 16 bins or more, the noiseless bound at 6 dB under the 5th harmonic."),
    ("sweepharm_page_noise.py", "`frontend/web/fra.js`, `fra.html` and `fra.css`: the 2nd harmonic's floor drawn "
     "dashed, in the readout and the key, the floors in the CSV."),
    ("sweepharm_page_check_noise.py", "`frontend/checks/fra_page_check.js`: the fixture with floors, the readout's and "
     "the key's checks, the CSV's columns."),
    ("sweepharm_live_noise.py", "`frontend/checks/fra_live_check.py`: the swept harmonics compared with the stepped "
     "sine's by their floors (within 6 dB 10 dB above it; an upper bound near it)."),
    ("sweepharm_noise_tail.py", "`gateway/src/sweep_harmonics.cpp` and its check: the noise window ending where the "
     "decay tail ends, which the capture covers at every frequency."),
    ("sweepharm_check_tail1.py", "`gateway/checks/sweep_harmonics_check.cpp`: the simulated tail at the page's "
     "default, 1 s."),
    ("sweepharm_notes.py", "After the live runs: Section 43's cap, noise floor (Eqs. 151 and 152), Table 83's rows, "
     "checks, live results and Figures 120 and 121; Section 20's counts (47 built, 2 in the engine, 18 to build), "
     "Figure 17's caption and Table 29's row; Section 25; the live checks' table; `../interfaces.md` Section 13.3; "
     "`frontend/README.md`; the state in `parity_data.py`, with Figure 17 redrawn by "
     "`fig_parity_distortion.parity_matrix()` alone."),
    ("sweepharm_readme_rows.py", "These rows."),
]
anchor = "| [`engine_diagnostics/`](engine_diagnostics/README.md)"
if s.count(anchor) != 1 or "`sweepharm_shots.py`" in s:
    raise SystemExit("anchor not found once, or the rows are there already")
s = s.replace(anchor, OUT + anchor)
s = s.rstrip("\n") + "\n" + "".join(f"| `{n}` | {d} Argument: the repository root. | Historical |\n" for n, d in EDITS)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("rows added")
