r"""Plan Section 145.9: the user's choice that the correlation page keeps no compatibility with what came before: what
goes and what an older preset or program then meets (command 37 refuses forms 3 and 4 as out of range; the spectrum's
`cross` loses the two correlation values, which the gateway then ignores as any name it does not know; the readout
loses `correlation`; the trace name and the REST route serve the new page's traces alone), and the two cases left.
Inserted after Section 145.8 (before Section 146 if that is there); no new numbers. Runs after
notes_correlation_page_choices2.py; the file keeps its line endings.

Usage: python notes_correlation_page_nocompat.py <repository root>"""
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
if "\n### 145.9 " in plan:
    raise SystemExit("Section 145.9 is there already")
if "\n### 145.8 " not in plan:
    raise SystemExit("Section 145.8 is missing")

S = ["### 145.9 The user's choice: no compatibility with what came before",
     wrap_md(
         "The user wants no compatibility with any earlier preset, program or result: nothing is moved, translated or "
         "kept for them. What goes, and what an older preset or program then meets:"),
     "\n".join(bullet(b) for b in [
         "**The engine.** Command 37 loses its forms 3 and 4 (`CROSS_CORRELATION`, `CROSS_CORRELATION_PHAT`) and "
         "`welch_correlation` its place in `publish_spectrum`; the code that remains takes forms 0 to 2 and 5, and a "
         "client asking for 3 or 4 meets the refusal any form out of range meets now, \"cross form out of range\" "
         "(result code 3, `engine_main.cpp`).",
         "**The gateway.** The spectrum's `cross` takes `off`, `magnitude`, `real` and `real_signed` only. A spectrum "
         "message or a preset holding `correlation` or `correlation_phat` then sets nothing, as any name the list does "
         "not hold sets nothing now (`mstr_in` in `main_page.cpp`); the readout loses `correlation`; the trace name "
         "`correlation`, the Files page's entry and the REST route `/api/v1/traces/correlation` serve the new page's "
         "traces alone, with their own header and columns.",
         "**The checks and their reference data** lose the main page's correlation (`main_check`, `files_check`, "
         "`page_logic_check`, `spectrum_extras_checks`, `zoom_render_check`), and the new page's checks take its place.",
     ]),
     wrap_md(
         "Two choices remain for the build: which inputs the page offers in a browser that does not hold the main "
         "page's ticks (Section 145.8), and the record lengths, the average's modes and counts and their defaults.")]
block = "\n\n".join(S) + "\n"
at = plan.find("\n## 146. ")
if at >= 0:
    plan = plan[:at + 1] + block + "\n" + plan[at + 1:]
else:
    plan = plan.rstrip("\n") + "\n\n" + block
p.write_bytes((plan.replace("\n", "\r\n") if crlf else plan).encode("utf-8"))
print("plan Section 145.9 written")
