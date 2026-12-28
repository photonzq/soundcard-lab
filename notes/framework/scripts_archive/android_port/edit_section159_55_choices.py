"""Records in plan Section 159.55 (framework_plan.md) the user's choice on the sockets' peers and names (claim 1d: the
fixed names and no check stay, as Section 159.17 chose them) and the outcome of the minor claim on raw capture, which
the page's words of Section 159.56 fix: on Android the main page says that unprocessed input was asked of Android, no
longer that the processing is bypassed. Every anchor must occur once, else nothing is written; the plan's line endings
are kept. Run from the repository's root: python <this script>
"""
import sys
import textwrap
from pathlib import Path

PLAN = Path("notes/framework/framework_plan.md")
RAW_OLD = """the report is as defined but says less than a user reads into it. Verdict: a limit of what is reported, not a fault.
Outcome: no change here; the same triage of the second review takes up the report of processing (its finding 6).
Reading the property in the app and passing it to the engine, as the volume is (Section 159.31), would make the report
say whether the device supports it.
"""
RAW_NEW = textwrap.fill(
    "the report is as defined, but the main page read more into it: for a shared raw input it said that Android's "
    "processing is bypassed, which a device without the unprocessed source does not do. Verdict: a fault of the page's "
    "words, not of the report. Outcome: fixed by wording in Section 159.56 (the triage of the second review, its finding "
    "6): on Android the line now reads \"Mode: Shared, raw. Unprocessed input asked of Android.\", and its title says "
    "that a device without support may still process the input; an exclusive input's line says that it bypasses "
    "Android's mixer and that the device's own processing is not known. Reading the property in the app and passing it "
    "to the engine, as the volume is (Section 159.31), would let the page say whether the device supports the source; "
    "that remains an option for the user, not taken.",
    width=120, break_long_words=False, break_on_hyphens=False) + "\n"
EDITS = [
    ("### 159.55 A review of the Android port, claim by claim: seven faults fixed, one choice for the user, and the claims "
     "that do not hold",
     "### 159.55 A review of the Android port, claim by claim: seven faults fixed, the sockets left as the user chose, and "
     "the claims that do not hold"),
    ("Section 159.17 did not foresee. Outcome: a choice for the user, set out at the end of this subsection.",
     "Section 159.17 did not foresee. Outcome: the user's choice, 1 of those set out at the end of this subsection: the\n"
     "fixed names and no check stay."),
    (RAW_OLD, RAW_NEW),
    ("**The choice for the user.**", "**The user's choice on the sockets.**"),
    ("The recommendation is 3, which closes both points at the cost of a name that the notes and the checks must follow.",
     "The recommendation was 3, which closes both points at the cost of a name that the notes and the checks must follow.\n"
     "The user chose 1: the fixed names and no check of the peer stay as Section 159.17 has them."),
]

data = PLAN.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in data else "\n"
for old, new in EDITS:
    o, n = old.replace("\n", nl), new.replace("\n", nl)
    if data.count(o) != 1:
        sys.exit(f"anchor found {data.count(o)} times: nothing written ({old[:60]!r})")
    data = data.replace(o, n)
PLAN.write_bytes(data.encode("utf-8"))
print("Section 159.55: 5 edits written")
