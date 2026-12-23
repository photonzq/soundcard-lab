r"""Plan Section 145.17: the user's choices on the four cases of Section 145.16 (a slot of 2^22 values, the linear
estimator's automatic peak sought within 0.7 (N - 1), the lock-in's channel fields turned into lists of the active
channels, the active outputs for the correlation page's output pairs alone). Inserted after Section 145.16 (before
Section 146 if that is there); no new numbers. Runs after notes_correlation_page_code_findings.py; the file keeps its
line endings.

Usage: python notes_correlation_page_code_choices.py <repository root>"""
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
if "\n### 145.17 " in plan:
    raise SystemExit("Section 145.17 is there already")
if "\n### 145.16 " not in plan:
    raise SystemExit("Section 145.16 is missing")

S = ["### 145.17 The user's choices: a room of $2^{22}$ values, the search within $0.7 (N - 1)$, lists for the lock-in",
     wrap_md("The user chose, of the cases of Section 145.16:"),
     "\n".join(bullet(b) for b in [
         "**A room of $2^{22}$ values** for the correlation's slot, 16.8 MB a buffer: at 524 288 points 15 circular "
         "rows or 4 linear ones, at 131 072 points 63 or 16, at 8192 points 1023 or 256; a "
         "setting beyond the room is refused with the most entries allowed.",
         "**The linear estimator's automatic peak sought within $0.7 (N - 1)$,** the circular estimator's fraction of "
         "its own lags, the lags beyond shaded on the plot.",
         "**The lock-in's five channel fields become lists of the active channels** (`li-a`, `li-b`, `li-pch`, "
         "`li-f-in`, `li-d-in`), a channel in use that the list leaves out shown as \"Ch 3 (not active)\"; their "
         "fixed limit of 32 goes.",
         "**The active outputs choose only the correlation page's output pairs;** the other pages' output lists keep "
         "every output.",
     ]),
     ]
block = "\n\n".join(S) + "\n"
at = plan.find("\n## 146. ")
if at >= 0:
    plan = plan[:at + 1] + block + "\n" + plan[at + 1:]
else:
    plan = plan.rstrip("\n") + "\n\n" + block
p.write_bytes((plan.replace("\n", "\r\n") if crlf else plan).encode("utf-8"))
print("plan Section 145.17 written")
