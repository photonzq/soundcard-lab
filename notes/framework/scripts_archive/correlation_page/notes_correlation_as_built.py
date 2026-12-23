r"""Plan Section 145.18: the correlation page and the active channels as built (commits edb38865, 34ff3908, 48bafe81,
fb2a273c): what each layer holds, the choices the build made within the design, what the checks cover and what was not
run. Inserted after Section 145.17 (before Section 146 if that is there); no new numbers. The file keeps its line
endings.

Usage: python notes_correlation_as_built.py <repository root>"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "decay_views"))
from md_wrap import wrap_md  # noqa: E402


def bullet(text):
    lines = wrap_md(text, width=118).split("\n")
    return "\n".join(["- " + lines[0]] + ["  " + line for line in lines[1:]])


def bullets(items):
    return "\n".join(bullet(b) for b in items)


root = Path(sys.argv[1])
p = root / "notes" / "framework" / "framework_plan.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
plan = raw.replace("\r\n", "\n")
if "\n### 145.18 " in plan:
    raise SystemExit("Section 145.18 is there already")
if "\n### 145.17 " not in plan:
    raise SystemExit("Section 145.17 is missing")

S = ["### 145.18 As built",
     wrap_md("The design of Sections 145.7 to 145.17 is built in four parts; interfaces.md, Section 41, gives the "
             "interfaces in full."),
     bullets([
         "**The engine** (`engine/src/correlation.h`, `correlation.cpp`): an averager of its own on the processing "
         "thread, fed the pieces of the (filtered) input the spectrum takes; each signal an entry uses is transformed "
         "once a record; output signals read from the output ring at $n - \\Delta$, the whole part of $\\Delta$ picking "
         "the frames and its fraction a phase ramp; the main loop hands it the output stream and the offset in force "
         "before each poll. Results slot 13 (`correlation`, kind 14, $2^{22}$ values, results layout version 14); codes "
         "23 (set), 24 (stage up to eight entries under a load number), 25 (off) and 26 (the average). The spectrum's "
         "cross forms 3 and 4 are refused as out of range, and their code is gone.",
         "**The gateway** (`gateway/src/correlation.cpp`): the table of active channels (one list per device, null "
         "until a page sends its browser's table) and the page's settings (null until a page sends its browser's "
         "copy), both kept for every page; the entries whose signals are active and present sent to the engine, again "
         "on any change of the settings, the table, the streams or the engine; the slot read each pass and sent as "
         "the binary message of kind 12 with each row's automatic peak; the trace `correlation`; presets' "
         "`audio_interface` active lists and section `correlation`; the main page's correlation readout gone.",
         "**The pages:** `correlation.html` and `correlation.js` at `/correlation`, the eleventh entry of every page's "
         "list of links; the Settings dialog's active channels and every page keeping the table in the browser; the "
         "main page's ticks among the active inputs and its Cross-spectrum box without the correlation.",
         "**Every page's lists of an input** among the active inputs, an input in use kept and marked \"(not "
         "active)\"; the lock-in's five channel fields as lists; a preset's items that name an inactive input named in "
         "its report (Section 145.13).",
     ]),
     wrap_md("**Choices the build made within the design.**"),
     bullets([
         "An autocorrelation's automatic peak is its **largest value** past the first zero crossing after lag 0 (a "
         "pair's stays the value of largest magnitude): past the crossing the largest magnitude of a sine is its "
         "trough at half the period, which the rule of Section 145.8, the strongest echo or period, does not mean. A "
         "region's peak of an autocorrelation follows the same rule where the region lies at positive lags.",
         "A setting names at most 1024 entries (`kCorrMaxEntries`), above every entry of 32 inputs (528) and beneath "
         "the slot's room at short records; the room decides at long records (Section 145.17).",
         "The averager runs on the engine's processing thread, as the spectrum does, its cost by Eq. 509 that of a "
         "spectrum of the signals the entries use (Section 145.3); no worker thread.",
         "The Settings dialog keeps one input active: the last input's box cannot be unticked.",
     ]),
     wrap_md("**What was checked, and what was not run.**"),
     bullets([
         "Checked: `correlation_checks` (110 checks: peaks at known delays with both estimators, the coefficient "
         "$1/\\sqrt{2}$, the phase transform, autocorrelations at 1 in every mode, inversion, rejection, output signals "
         "paired by an integer and half a frame of offset, the waiting states, the room and the refusals, the "
         "equivalent count, the latest record, the linear estimator's reach); the engine's command, dsp, core, zoom and "
         "triggered-average checks and the layout comparison; all 42 gateway check programs, among them "
         "`correlation_check` (98); all 32 page checks in Node, among them `correlation_page_check.js`; "
         "`correlation_render_check.py` and `zoom_render_check.py` in a headless Edge with made-up data.",
         "Not run: the program on a device (no live run of the averager, the output ring's pairing or the page against "
         "a running engine); the live page checks that count the links (`all_pages_render_check.py`, "
         "`pages_header_check.py`, `header_row_render_check.py`), updated for eleven links; the build on the Linux "
         "test computer. No check loads a preset whose items name an inactive input.",
     ]),
     ]
block = "\n\n".join(S) + "\n"
at = plan.find("\n## 146. ")
if at >= 0:
    plan = plan[:at + 1] + block + "\n" + plan[at + 1:]
else:
    plan = plan.rstrip("\n") + "\n\n" + block
p.write_bytes((plan.replace("\n", "\r\n") if crlf else plan).encode("utf-8"))
print("plan Section 145.18 written")
