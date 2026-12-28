"""The user's choices of design A's cases written into plan Section 173 (173.2's list of cases introduced as decided,
173.4 rewritten with the choices and what was built for them) and into interfaces.md, Section 13.11 (the start level on
the FRA page, the Sweeps page's target). Exact replacements found once; the files keep their line ends.

    python edit_notes_173_cases.py REPOSITORY_ROOT
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])

PLAN = [
    ("""Three cases remain for the user before the rest of design A is built:""",
     """Three cases were left to the user, as follows; Section 173.4 gives the choices:"""),
    ("""### 173.4 The user's choices

- **Design A is built first**: the automatic level's target in the page's units through the factor of the input held,
  on the FRA page; cases A1 to A3 above are the user's.
- **Design C is kept for the longer term**, as Section 173.3 sets it out; nothing of it is built yet.""",
     """### 173.4 The user's choices

- **Design A is built first**: the automatic level's target in the page's units through the factor of the input held.
- **A1, (b): the start level follows the page's level field, the two ceilings stay in dBFS.** On the FRA page the
  start level is shown through the factor of the first output ticked, as the level field is: with 1 V/FS the default
  $-15.5$ dBFS reads $-15.5 + 20\\log_{10}(1/\\sqrt{2}) = -18.51$ dBV. The stimulus ceiling and the other input's ceiling
  guard full scale and stay in dBFS, each unit named in its label.
- **A2: the Sweeps page too.** Its popup shows the target through the factor of the input held, the response input or
  the reference input. Its start level stays in dBFS, since the Sweeps page's own level fields are in dBFS whatever the
  Units list shows ("Start level, peak (dBFS)"): the rule of A1, the start as the page's level field, gives dBFS there.
- **A3: later.** The Impedance page's target stays in dBFS; a target in amperes with the current held is that page's
  own case.
- **Design C is kept for the longer term**, as Section 173.3 sets it out; nothing of it is built yet.

As built, the popup (`frontend/web/auto_level_ui.js`) takes from the page an option `units(hold)`, which gives each
level field the page shows in its units the offset and the unit, and a method `syncUnits()`, which the page calls when
the units, an input's channel or the outputs change; the input held changing re-expresses the fields by itself. The
popup leaves its first re-expression to the page, since the page's callback reads state the page declares after the
popup is mounted. `frontend/checks/auto_level_render_check.py` checks both pages against its stand-in gateway with a
calibration of 1 V/FS on input 1 and output 1: on the FRA page the target $-1$ dBFS read as $-4.01$ dBV with its top at
$-3.01$, $-10$ dBV sent as $-6.9897$ dBFS (Eq. 570 to $10^{-9}$), a positive entry turned negative, the start at
$-18.51$ dBV and the stimulus ceiling in dBFS, and with the reference input 2 held, which has no factor, the target back
in dBFS at $-6.99$; on the Sweeps page the target in dBV and sent in dBFS, its start in dBFS."""),
]

IFACE = [
    ("""**The target in the page's units** (`framework_plan.md`, Section 173.2, design A). On the FRA page the popup's Target
follows the Units list through the calibration of the input held, the response input's channel or the reference
input's:""",
     """**The target in the page's units** (`framework_plan.md`, Sections 173.2 and 173.4, design A). On the FRA and Sweeps
pages the popup's Target follows the Units list through the calibration of the input held, the response input's
channel or the reference input's:"""),
    ("""gateway, the engine, the kept forms and the presets are unchanged. The popup's other level fields stay in dBFS, and the
Sweeps and Impedance pages' popups show the target in dBFS (the plan's cases A1 to A3). `auto_level_ui.js` offers the
page a `units(hold)` option and a `syncUnits()` method for this.""",
     """gateway, the engine, the kept forms and the presets are unchanged. On the FRA page the Start level follows the first
output ticked, as the level field does, and is sent as `start_dbfs`; on the Sweeps page it stays in dBFS, as that
page's own level fields are. The two ceilings stay in dBFS, and the Impedance page's popup shows its target in dBFS
(the plan's cases A1 to A3, Section 173.4). `auto_level_ui.js` offers the page a `units(hold)` option and a
`syncUnits()` method for this, the page making the first call once its state exists."""),
]


def apply(path, edits):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in edits:
        n = s.count(old)
        if n != 1:
            sys.exit(f"{path.name}: found {n} times: {old[:70]!r}")
        s = s.replace(old, new)
    path.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", path.name)


apply(ROOT / "notes" / "framework" / "framework_plan.md", PLAN)
apply(ROOT / "notes" / "framework" / "interfaces.md", IFACE)
