r"""Plan Section 145.11: the user's choice that the gateway's list of active channels lies around the main page's ticks:
the list set in one place, the scope's and the spectrum's ticks choosing among the active channels only, per plot and in
the browser as now; what follows for the plots, the Measurements tables and the correlation page; and the choices left.
Inserted after Section 145.10 (before Section 146 if that is there); no new numbers. Runs after
notes_correlation_page_channels.py; the file keeps its line endings.

Usage: python notes_correlation_page_ticks.py <repository root>"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "decay_views"))
from md_wrap import wrap_md  # noqa: E402


def bullet(text):
    lines = wrap_md(text, width=118).split("\n")
    return "\n".join(["- " + lines[0]] + ["  " + line for line in lines[1:]])


root = Path(sys.argv[1])
p = root / "notes" / "framework" / "framework_plan.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
plan = raw.replace("\r\n", "\n")
if "\n### 145.11 " in plan:
    raise SystemExit("Section 145.11 is there already")
if "\n### 145.10 " not in plan:
    raise SystemExit("Section 145.10 is missing")

S = ["### 145.11 The user's choice: the active list around the plots' ticks",
     wrap_md(
         "The user chose the list around the ticks (Section 145.10). The active channels are set in one place and held "
         "by the gateway for every page; the main page's scope and spectrum ticks go on choosing, per plot and in the "
         "browser as now, but among the active channels only. What follows:"),
     "\n".join(bullet(b) for b in [
         "**The plots.** A channel made inactive leaves both plots and their ticks; its tick stays in the browser "
         "(`scm-ui:/:plot-scope-hidden`, `scm-ui:/:plot-spectrum-hidden`), so that the channel comes back as it was "
         "when it is made active again. The ticks' rule of channels 1 and 2 until a box is ticked (Section 68) applies "
         "among the active channels.",
         "**The Measurements tables** take the channels the scope or the spectrum shows (Section 68), so they follow "
         "the active channels through the ticks.",
         "**The correlation page** offers its entries from the active channels alone (Section 145.10), each computed "
         "only while ticked there (Section 145.8).",
     ]),
     wrap_md("The choices left:"),
     "\n".join(bullet(b) for b in [
         "**Where the active channels are set:** the main page's Input and Output panels, or the Settings dialog.",
         "**Which other pages honour the list** (the lock-in, the meters, the FRA's and the Sweeps' input lists), or "
         "the main page and the correlation page only.",
         "**The offset of an output's pair** and **which outputs are active** (Section 145.10).",
         "**The record lengths, the average's modes and counts, and their defaults,** set when the page is built.",
     ])]
block = "\n\n".join(S) + "\n"
at = plan.find("\n## 146. ")
if at >= 0:
    plan = plan[:at + 1] + block + "\n" + plan[at + 1:]
else:
    plan = plan.rstrip("\n") + "\n\n" + block
p.write_bytes((plan.replace("\n", "\r\n") if crlf else plan).encode("utf-8"))
print("plan Section 145.11 written")
