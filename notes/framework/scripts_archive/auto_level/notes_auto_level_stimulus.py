r"""The automatic level's notes after the user's two later choices: the Impedance page's readouts name the stimulus level
of the point at the cursor ("Stim. -12.5 dBFS") in place of a trace of it, and the pages' words say Stimulus, as every
page names what a measurement plays (ui_audit.md, IMP-27). framework_plan.md Section 143.8: the pages' bullet (the
popup's Stimulus ceiling, the Stimulus level panels), the bullet "Not built" replaced by the Impedance readouts and the
words, the checks' counts; interfaces.md: the impedance_result row's drive_dbfs, Section 13.11 (the engine's refusal
"Stimulus ceiling above limit.", the Impedance result and readouts, the panels' names) and Section 26.3's paragraph.
Each paragraph or bullet changed is unwrapped, edited by exact replacements (each found once) and wrapped again. Runs
after notes_auto_level_built.py; each file keeps its line endings.

Usage: python notes_auto_level_stimulus.py <repository root>"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "decay_views"))
from md_wrap import wrap_md  # noqa: E402


def load(p):
    raw = p.read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" in raw


def save(p, s, crlf):
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


def once(s, old, new, what):
    if s.count(old) != 1:
        raise SystemExit(f"{what}: found {s.count(old)} times")
    return s.replace(old, new)


def bullet(text):
    lines = wrap_md(text, width=118).split("\n")
    return "\n".join(["- " + lines[0]] + ["  " + line for line in lines[1:]])


root = Path(sys.argv[1])
plan_p = root / "notes" / "framework" / "framework_plan.md"
iface_p = root / "notes" / "framework" / "interfaces.md"
plan, plan_crlf = load(plan_p)
iface, iface_crlf = load(iface_p)
if "Stim. -12.5 dBFS" in plan:
    raise SystemExit("done already")

# ---- framework_plan.md, Section 143.8 (the plan's last section) ------------------------------------------------------
HEAD = "\n### 143.8 The automatic level as built\n\n"
i = plan.index(HEAD) + len(HEAD)
intro_end = plan.index("\n\n- ", i)
intro, bullets = plan[i:intro_end], plan[intro_end + 2:].rstrip("\n").split("\n- ")
bullets[0] = bullets[0][2:]  # the first one's "- "
bullets = [b.replace("\n  ", " ") for b in bullets]
WORDS = (
    "**The words.** The pages call what a measurement plays the stimulus (ui_audit.md, IMP-27), and so does the "
    "automatic level, at the user's word: the popup's Stimulus ceiling, the Stimulus level panels, the Impedance "
    "readouts' Stim., and the engine's refusal \"Stimulus ceiling above limit.\". These notes, the code and the data "
    "keep the name drive for the stimulus level a point was measured at (`drive_dbfs`, the CSV columns, row 11).")
READOUT = (
    "**The Impedance page's readouts.** In place of a trace of the stimulus level, the user's choice, each plot's "
    "cursor readout, the complex plane's too, ends with the stimulus level of the point at the cursor, \", Stim. -12.5 "
    "dBFS\", for a sweep made with the automatic level: the device's `impedance_result` carries `drive_dbfs`, row 11 "
    "of the run, when row 12 has a mark, its partial results too.")
out = []
for b in bullets:
    if b.startswith("**The pages.**"):
        b = once(b, "the target, the band, the two ceilings, the start and the measurements of a point",
                 "the target, the band, the stimulus ceiling, the other input's ceiling, the start and the measurements "
                 "of a point", "the popup's fields")
        b = once(b, "The FRA page draws each point's drive in a Drive level panel,",
                 "The FRA page draws each point's stimulus level in a Stimulus level panel,", "the FRA panel")
        b = once(b, "The Sweeps page draws the drive as the quantity Drive level,",
                 "The Sweeps page draws it as the quantity Stimulus level,", "the Sweeps quantity")
    elif b.startswith("**Not built.**"):
        out.extend([READOUT, WORDS])
        continue
    elif b.startswith("**Checks.**"):
        b = once(b, "`impedance_check` (2160; its reference data with the new settings, "
                    "`scripts_archive/auto_level/reference_impedance_auto_level.py`)",
                 "`impedance_check` (2163; its reference data with the new settings, "
                 "`scripts_archive/auto_level/reference_impedance_auto_level.py`, and the stimulus level passed into "
                 "the Impedance result)", "impedance_check")
        b = once(b, "the page checks of the FRA, Sweeps and Impedance pages;",
                 "the page checks of the FRA, Sweeps and Impedance pages (the Impedance readouts' Stim. among them);",
                 "the page checks")
        b = once(b, "the Drive level panel and its cursor)", "the Stimulus level panel and its cursor)", "render check")
    out.append(b)
plan = plan[:i] + intro + "\n\n" + "\n".join(bullet(b) for b in out) + "\n"

# ---- interfaces.md ----------------------------------------------------------------------------------------------------
iface = once(iface, "`h_re`, `h_im` (the measured ratio), `coherence`, `flags`",
             "`h_re`, `h_im` (the measured ratio), `coherence`, `drive_dbfs` (each point's stimulus level, for a sweep "
             "made with the automatic level, Section 13.11; left out otherwise), `flags`", "the impedance_result row")
H = "### 13.11 Automatic level of the stepped sine\n\n"
a = iface.index(H) + len(H)
z = iface.index("## 14. Requests from the front end to the engine")
paras = [p.replace("\n", " ") for p in iface[a:z].strip("\n").split("\n\n")]
done = []
for p in paras:
    if p.startswith("**Code 22**"):
        p = once(p, "\"Drive ceiling above the limit.\"", "\"Stimulus ceiling above limit.\"", "the refusal")
    elif p.startswith("**The Impedance page.**"):
        p = once(p, "The state's `impedance.cfg.auto_level` and the fixture calibration sets' `cfg` hold it.",
                 "The state's `impedance.cfg.auto_level` and the fixture calibration sets' `cfg` hold it. The device's "
                 "`impedance_result` carries `drive_dbfs`, each point's stimulus level, for a sweep made with the "
                 "automatic level (row 12 with a mark), its partial results too, and the page's plot readouts end "
                 "with \", Stim. -12.5 dBFS\" for the point at the cursor.", "the Impedance paragraph")
    elif p.startswith("**The pages.**"):
        p = once(p, "The FRA page draws rows 11 and 12 in its Drive level panel (Section 143.8).",
                 "The FRA page draws rows 11 and 12 in its Stimulus level panel, the Sweeps page its points' levels "
                 "as the quantity Stimulus level (Section 143.8); the pages say Stimulus where the data say drive.",
                 "the pages paragraph")
    done.append(p)
iface = iface[:a] + "\n\n".join(wrap_md(p) for p in done) + "\n\n" + iface[z:]
S = "**The automatic level** (framework_plan.md, Sections 143.7 and 143.8)."
a = iface.index(S)
z = iface.index("\n\n", a)
p = iface[a:z].replace("\n", " ")
p = once(p, "it draws the drive as the quantity Drive level,", "it draws the stimulus level as the quantity Stimulus level,",
         "Section 26.3's quantity")
iface = iface[:a] + wrap_md(p) + iface[z:]

save(plan_p, plan, plan_crlf)
save(iface_p, iface, iface_crlf)
print("plan 143.8, interfaces 13.11, 26.3 and the impedance_result row written")
