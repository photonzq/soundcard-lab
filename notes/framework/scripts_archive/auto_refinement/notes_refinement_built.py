"""Places the automatic refinement as built (framework_plan.md, Section 108.10) in the notes:

- plan Section 108.10 (section108_10.md) at the end of Section 108, before Section 109, after checking that Tables 265
  and 266 and Figures 342 and 343 are free and that the tables' rows have their columns;
- the plan's Table 29 row on the stepped sine's automatic resolution;
- interfaces.md: code 89 in the command table, Section 13.7 after Section 13.6, and a paragraph at the end of Section
  26.3;
- preset_file_format.md: the FRA's and the Sweeps' `refine`;
- hp_dsa_comparison.md: the two rows on automatic resolution and item 1;
- scripts_archive/README.md: the rows of this build's scripts;
- .gitignore: research_records/auto_refinement/local/ (the figures' PDFs).

Each file keeps its line endings. Run from the repository's notes/framework/scripts_archive/auto_refinement:
    python notes_refinement_built.py <repository root>
"""
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
NOTES = ROOT / "notes" / "framework"
HERE = Path(__file__).resolve().parent


def load(path):
    raw = path.read_bytes()
    crlf = b"\r\n" in raw
    return raw.decode("utf-8").replace("\r\n", "\n"), crlf


def save(path, text, crlf):
    path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))


def replace_once(text, old, new, what):
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"{what}: expected one match, found {n}")
    return text.replace(old, new)


# ---- the plan ----------------------------------------------------------------------------------------------------
plan_path = NOTES / "framework_plan.md"
plan, plan_crlf = load(plan_path)
section = (HERE / "section108_10.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n") + "\n"
for label in ("Table 265", "Table 266"):
    if f"*{label}." in plan:
        raise SystemExit(f"{label} is taken")
for label in ("Figure 342", "Figure 343"):
    if f"*{label}." in plan or f"![{label}]" in plan:
        raise SystemExit(f"{label} is taken")
if "### 108.10" in plan:
    raise SystemExit("Section 108.10 is there already")
# every table row of the new section has its header's number of cells
for block in re.findall(r"(?:^\|.*\|\n)+", section, re.M):
    rows = block.strip("\n").split("\n")
    width = rows[0].count("|")
    bad = [r for r in rows if r.count("|") != width]
    if bad:
        raise SystemExit(f"a table row has the wrong number of cells: {bad[0][:80]}")
at = plan.index("\n## 109. ")
plan = plan[:at].rstrip("\n") + "\n\n" + section + plan[at:]
plan = replace_once(
    plan,
    "| Stepped sine with automatic resolution or level | Partly STEPS, a level search at each frequency [M3, §3.4, "
    "pp. 48–50]; partly REW, finer level steps near a distortion limit [M6, spectrum.html] | To build | "
    "`src/fra_run.cpp`; the resolution designed in Section 108 |",
    "| Stepped sine with automatic resolution or level | Partly STEPS, a level search at each frequency [M3, §3.4, "
    "pp. 48–50]; partly REW, finer level steps near a distortion limit [M6, spectrum.html] | Resolution built; level "
    "to build | `engine/src/refine.h`, `src/fra_run.cpp`, `gateway/src/sweeper.cpp`; the resolution designed in "
    "Section 108 and built in Section 108.10 |",
    "the plan's Table 29 row")
save(plan_path, plan, plan_crlf)

# ---- interfaces.md -----------------------------------------------------------------------------------------------
ip = NOTES / "interfaces.md"
iface, iface_crlf = load(ip)
iface = replace_once(
    iface,
    "| 88 | `GEN_MOD_SET` | the row (0 to 11) | as in Section 42.2 | as in Section 42.2 | A row's modulation (Section 42) |\n",
    "| 88 | `GEN_MOD_SET` | the row (0 to 11) | as in Section 42.2 | as in Section 42.2 | A row's modulation (Section 42) |\n"
    "| 89 | `FRA_REFINE` | none | as in Section 13.7 | none | The automatic refinement of the next stepped run "
    "(Section 13.7) |\n",
    "the command table's code 89")
s13_7 = r"""### 13.7 Automatic refinement of the stepped sine

The stepped sine can add points where the response changes fast, in passes inside one run, as `framework_plan.md`,
Sections 108.9 and 108.10, design and build it.

**The page's message.** The start message (`{type: "fra", action: "start", ...}`) carries `refine`, an object
`{on, threshold_db, finest, k, cap, phase, phase_deg, trend}` whose fields are each optional, a missing one taking the
default of `engine/src/refine.h` (off, 2 dB, 100, 3, 200, off, 30, off). `threshold_db` is the threshold $T$, above
0 dB; `finest` is $R$, from 1 to $10^6$, the finest spacing being $1/R$ of the grid's; `k` is the noise margin in
standard deviations, 0 or more; `cap` is the points added at most, a whole number, 0 for none; `phase_deg` is the phase
test's step $P$, above 0 and at most 180 degrees. A stepped start with `on` true sends code 89 right before code 70. A
value out of range refuses the start with "Invalid refinement settings." before anything is sent, and an engine that
does not know code 89 (result code 5) refuses it with "This engine has no refinement.". A swept start ignores
`refine`.

**Code 89**, `FRA_REFINE`: `args[0]` the threshold $T$ (dB), `args[1]` $R$, `args[2]` $k$, `args[3]` $P$ (degrees);
`iargs[0]` bit 0 on, bit 1 the phase test, bit 2 the trend test; `iargs[1]` the cap (0: none). It sets the refinement
for the next FRA start only (code 70 or 73), which takes it whether or not that start is refused. Refused with result
code 3, "Refinement settings invalid.", for a setting out of range while on.

**The run.** The grid is measured as before. Then the engine measures passes, each a stepped sine of the frequencies
the rule chose, with the run's settle, dwells and ramps, no pilot, placed by the run's offset between input and output.
The status command's `results[3]` (the steps) grows by each pass's steps when the pass is posted, and its reply reads
"Refining the stepped sine." while a pass plays. The result slot's table keeps the order measured, the grid's columns
before each pass's; the windows of Section 13.2 are unchanged. The gateway's `fra_result` gives the rows in frequency
order.

**The kept form and the presets.** The store's `fra_settings.refine` holds the page's settings, with the defaults above
(`gateway/src/state_defaults.inc`); a preset's FRA section carries it as `refine` (`preset_file_format.md`, Section
7.7).

**The page.** The tick box "Automatic refinement" below Minimum dwell, with a gear that opens the popup of the settings
(`frontend/web/refine_ui.js`; not modal, Close and Escape shut it) and an information icon.

"""
at = iface.index("\n## 14. ")
iface = iface[:at].rstrip("\n") + "\n\n" + s13_7.rstrip("\n") + "\n" + iface[at:]
p26 = r"""**The automatic refinement** (framework_plan.md, Sections 108.9 and 108.10). The start message's `refine`,
`{on, threshold_db, finest, k, cap, phase, phase_deg, trend, quantity}` with the fields and defaults of Section 13.7
and `quantity` `"auto"` (the default), `"gain"`, `"phase"` or `"thdn"`, inserts steps into each inner sweep where its
quantity changes fast. After a step, once the steps inserted before are measured, the rule (`engine/src/refine.h`) runs
on the inner sweep's points on $\ln f$ or the level, the list's spacing standing for the grid's, and its steps are
measured next. `"auto"` compares the gain in a sweep of frequency and the THD+N in a sweep of level; `"phase"` compares
the phase alone, with the phase test's step. A step added has the index `total` plus the steps added before it; the
stop rules judge the list's steps only; the cap counts the steps added in each inner sweep. While the refinement is on,
`sweep_status` and `sweep_result` carry `added`, the steps added so far, and the result's `settings` repeat `refine`.
Each inner sweep's readings take its points in the order of its variable. The store's `sweep_settings.refine` keeps the
page's settings, and the presets carry them (`preset_file_format.md`, Section 7.8). The page has the tick box and the
gear below Dwell.

"""
at = iface.index("\n### 26.4 The page")
iface = iface[:at].rstrip("\n") + "\n\n" + p26.rstrip("\n") + "\n" + iface[at:]
save(ip, iface, iface_crlf)

# ---- preset_file_format.md ---------------------------------------------------------------------------------------
pp = NOTES / "preset_file_format.md"
pre, pre_crlf = load(pp)
pre = replace_once(
    pre,
    "| `gate` | `{start_ms, end_ms, taper_ms, at_peak}`, `taper_ms` `null` for the automatic taper |\n",
    "| `gate` | `{start_ms, end_ms, taper_ms, at_peak}`, `taper_ms` `null` for the automatic taper |\n"
    "| `refine` | The automatic refinement (framework_plan.md, Section 108.10; interfaces.md, Section 13.7): `{on, "
    "threshold_db, finest, k, cap, phase, phase_deg, trend}` |\n",
    "the FRA's refine row")
pre = replace_once(
    pre,
    "| `stops` | `{load_ohm, thdn_db, compression_db, max_vrms, max_w}`, each rule `{on, value}` |\n",
    "| `stops` | `{load_ohm, thdn_db, compression_db, max_vrms, max_w}`, each rule `{on, value}` |\n"
    "| `refine` | The automatic refinement (framework_plan.md, Section 108.10; interfaces.md, Section 26.3): `{on, "
    "threshold_db, finest, k, cap, phase, phase_deg, trend, quantity}`, `quantity` `\"auto\"`, `\"gain\"`, "
    "`\"phase\"` or `\"thdn\"` |\n",
    "the Sweeps' refine row")
save(pp, pre, pre_crlf)

# ---- hp_dsa_comparison.md ----------------------------------------------------------------------------------------
hp = NOTES / "hp_dsa_comparison.md"
cmp_text, cmp_crlf = load(hp)
cmp_text = replace_once(
    cmp_text,
    "| Response | Stepped sine with automatic resolution, level and range | 35670A option 1D2 (C93 PDF 219); 3563A "
    "(D10 pp. 5-10 to 5-11) | Missing | The steps are fixed before the run, at one level |",
    "| Response | Stepped sine with automatic resolution, level and range | 35670A option 1D2 (C93 PDF 219); 3563A "
    "(D10 pp. 5-10 to 5-11) | Partly | The resolution refines itself where the response changes (framework_plan.md, "
    "Section 108.10); the level and the range stay as set |",
    "the comparison's first row")
cmp_text = replace_once(
    cmp_text,
    "| Response | Swept sine with 145 dB of dynamic range, the input range, the source level and the frequency "
    "resolution chosen automatically | SR1 pp. 3, 7 | Missing | As Table 1: the steps are fixed before the run, at one "
    "level |",
    "| Response | Swept sine with 145 dB of dynamic range, the input range, the source level and the frequency "
    "resolution chosen automatically | SR1 pp. 3, 7 | Partly | As Table 1: the frequency resolution refines itself "
    "(framework_plan.md, Section 108.10); the level and the range stay as set |",
    "the comparison's second row")
cmp_text = replace_once(
    cmp_text,
    "   quantity such a rule needs: a step whose SNR falls below a threshold could be repeated at a higher level or a "
    "longer\n   dwell, and a phase jump between two steps could insert one between them.\n",
    "   quantity such a rule needs: a step whose SNR falls below a threshold could be repeated at a higher level or a "
    "longer\n   dwell, and a phase jump between two steps could insert one between them. The resolution is now built "
    "on both the\n   FRA and the Sweeps pages (framework_plan.md, Section 108.10): the 3563A's test with a test for an "
    "extreme between\n   two points, past a noise margin from each point's SNR; the level and the range at each step "
    "are not.\n",
    "the comparison's item 1")
save(hp, cmp_text, cmp_crlf)

# ---- scripts_archive/README.md -----------------------------------------------------------------------------------
rp = NOTES / "scripts_archive" / "README.md"
readme, readme_crlf = load(rp)
rows = (
    "| `auto_refinement/refine_check_references.py` | The rule as built (engine/src/refine.h) written again in Python, "
    "and its numbers on known responses over the FRA page's default grid, which the engine's `check_refine` "
    "(dsp_checks) compares with (plan Table 266). Output in `../research_records/auto_refinement/"
    "refine_check_references.txt`. | Current |\n"
    "| `auto_refinement/refine_as_built_numbers.py` | Plan Section 108.10's numbers: the 64 positions of Table 255 "
    "with the rule as built at the finest spacing 1/100 and 1/200 against the design's model (Table 265), and the "
    "passes of the FRA's check in the simulated loop. Output in `../research_records/auto_refinement/"
    "refine_as_built_numbers.txt`. | Historical |\n"
    "| `auto_refinement/fig_refine_built.py` | Plan Figures 342 (the peak error against the resonance's position, "
    "three rules) and 343 (the FRA check's passes on a resonant device); PDFs to the ignored "
    "`research_records/auto_refinement/local/`. | Historical |\n"
    "| `auto_refinement/section108_10.md` | The text of plan Section 108.10 as placed: the automatic refinement as "
    "built, the finest spacing held strictly, a correction to Section 108.9, the checks. | Historical |\n"
    "| `auto_refinement/notes_refinement_built.py` | Places Section 108.10, Table 29's row, interfaces.md's code 89, "
    "Section 13.7 and the paragraph of Section 26.3, the presets' rows, hp_dsa_comparison.md's rows and item 1, these "
    "rows and the ignored PDF folder; checks the numbers are free and the tables' cells. | Historical |\n"
    "| `auto_refinement/linux_build_run.sh` | The release build of the branch with `build.sh --run-checks` on the "
    "Linux test computer, in a scratch HOME (summary in `../research_records/auto_refinement/"
    "linux_build_checks.txt`). | Historical |\n"
)
anchor = ("| `auto_refinement/commit_section108_9.py` | The commit of Section 108.9 and these scripts through a temporary "
          "index, the plan and this README as the committed versions with these changes alone. | Historical |\n")
readme = replace_once(readme, anchor, anchor + rows, "the README's refinement rows")
save(rp, readme, readme_crlf)

# ---- .gitignore ----------------------------------------------------------------------------------------------------
gp = ROOT / ".gitignore"
gi, gi_crlf = load(gp)
gi = replace_once(gi, "notes/framework/research_records/modulation/live_e2x2/local/\n",
                  "notes/framework/research_records/modulation/live_e2x2/local/\n"
                  "notes/framework/research_records/auto_refinement/local/\n", "the ignore list")
save(gp, gi, gi_crlf)
print("placed Section 108.10 and its entries")
