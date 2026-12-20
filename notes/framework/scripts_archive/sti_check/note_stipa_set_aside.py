"""STIPA and the direct method set aside by the user: not needed while the impulse response is measured well. Written
into plan Table 29's STI row, Table 252's scope row and Section 106.10's list of what is left, and this script's row
into the archive's index. Each edit is applied to the working file and, separately, to the committed (HEAD) text,
whose result is staged with git update-index, so that another session's uncommitted edits in the same files stay out
of the commit. Each replacement must find its text exactly once in both. Argument: the repository root.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"

PLAN_EDITS = [
    ("from the standard's speech spectrum or from a recording; STIPA and the direct method to build |",
     "from the standard's speech spectrum or from a recording; STIPA and the direct method set aside by the user, not "
     "needed while the impulse response is measured well (Section 106.10) |"),
    ("| Scope | The full STI from the impulse response; STIPA later | |",
     "| Scope | The full STI from the impulse response; STIPA set aside, not needed while the impulse response is "
     "measured well | |"),
    ("**What is left.** STIPA and the direct method, which need their own test signal and analysis; the speech level and the\n"
     "noise derived from the impulse response, and a noise criterion curve, not offered; a measuring time rounded to whole\n"
     "periods of the test noise;",
     "**STIPA and the direct method are set aside by the user: a good impulse response makes them unnecessary.** From the\n"
     "impulse response the indirect method gives the full STI, all 98 modulation transfer values against STIPA's 14, and\n"
     "the noise comes from its own measurement. The two would still differ where the path is not linear and time-invariant,\n"
     "as through a public-address chain that compresses or limits, or where the noise changes during the measurement: the\n"
     "impulse response does not see either, while STIPA records them in one signal.\n"
     "\n"
     "**What is left.** The speech level and the noise derived from the impulse response, and a noise criterion curve, not\n"
     "offered; a measuring time rounded to whole periods of the test noise;"),
]
ROW = ("| `sti_check/note_stipa_set_aside.py` | STIPA and the direct method set aside by the user (not needed while the "
       "impulse response is measured well): plan Table 29's STI row, Table 252's scope row and Section 106.10, staged "
       "from the committed text so that another session's uncommitted edits stay out. Argument: the repository root. "
       "| Historical |")
ANCHOR = "| `sti_check/ui_energy_decay_wrap.py` |"


def apply_plan(s):
    for old, new in PLAN_EDITS:
        if s.count(old) != 1:
            sys.exit(f"plan: {s.count(old)} matches for {old[:70]!r}")
        s = s.replace(old, new)
    return s


def apply_readme(s):
    lines = s.split("\n")
    idx = [i for i, l in enumerate(lines) if l.startswith(ANCHOR)]
    if len(idx) != 1:
        sys.exit("README: the anchor row not found once")
    lines.insert(idx[0] + 1, ROW)
    return "\n".join(lines)


def git(*args, data=None):
    r = subprocess.run(["git", "-C", str(ROOT), *args], input=data, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {args[0]}: {r.stderr.decode(errors='replace')}")
    return r.stdout


for rel, fn in ((PLAN, apply_plan), (README, apply_readme)):
    head = git("show", f"HEAD:{rel}").decode("utf-8").replace("\r\n", "\n")
    work = (ROOT / rel).read_text(encoding="utf-8")
    new_head, new_work = fn(head), fn(work)
    sha = git("hash-object", "-w", "--stdin", data=new_head.encode("utf-8")).decode().strip()
    git("update-index", "--cacheinfo", f"100644,{sha},{rel}")
    (ROOT / rel).write_text(new_work, encoding="utf-8", newline="\n")
    print(rel, "staged", sha[:8])
