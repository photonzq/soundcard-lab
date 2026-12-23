r"""Plan Section 145.11, its choices left: the first two (where the active channels are set; which other pages honour
the list) written out with each option's mechanism, what follows from it and a suggestion, before they are put to the
user. Replaces the two one-line bullets that notes_correlation_page_ticks.py wrote; the other two bullets stay. No new
numbers. The file keeps its line endings.

Usage: python notes_correlation_page_where.py <repository root>"""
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

OLD = ("The choices left:\n\n"
       "- **Where the active channels are set:** the main page's Input and Output panels, or the Settings dialog.\n"
       "- **Which other pages honour the list** (the lock-in, the meters, the FRA's and the Sweeps' input lists), "
       "or the "
       "main\n  page and the correlation page only.\n")
if plan.count(OLD) != 1:
    raise SystemExit("the two bullets of Section 145.11 are not there once")

S = [wrap_md(
        "**Where the active channels are set.** The list bounds what the pages offer, and its boxes come from the "
        "channels of the open input and output streams, which the device and its mode fix. Two places can hold it:"),
     "\n".join(bullet(b) for b in [
         "**The Settings dialog.** A row of boxes for the input's channels and one for the output's, in the dialog's "
         "audio interface section beside the devices (`settings.js`; interfaces.md, Section 9.7). The dialog is the "
         "same on every page, behind the header's gear, so the list is set from any page, the correlation page "
         "included, without leaving it; it sits with the stream settings whose channels it lists, and a new device or "
         "mode changes its boxes in the same place. It is one click away from the plots, so the main page's Input and "
         "Output panels say which channels are active in their lines (`in-line`, `out-line`).",
         "**The main page's Input and Output panels.** The same boxes in the two panels, which show the streams now "
         "without choosing them (Section 78). They sit beside the plots whose ticks they bound, but the two panels are "
         "folds, the Input panel shut unless the input has a problem (`proc-fold`, `out-fold`), and from another page "
         "the list is changed only by going to the main page, unless that page shows the boxes as well.",
     ]),
     wrap_md(
         "I suggest the Settings dialog: the list is a setting of the gateway for every page, as the streams are, and "
         "every page has the dialog."),
     wrap_md(
         "**Which other pages honour the list.** Besides the main page and the correlation page, eight pages choose a "
         "channel from all the stream's channels now: the lock-in's input (`li-input`), the FRA's response and "
         "reference (`fra-response`, `fra-reference`), the Sweeps' input (`sw-input`), the Impedance page's U1 and U2 "
         "(`imp-u1`, `imp-u2`), the channel of a new meter or meter trace (`mt-add-ch`, `mt-tr-ch`), the XY page's X "
         "and Y inputs (`xy-x`, `xy-y`), the Filters page's channel when each channel has its own filter "
         "(`f-channel`), and the calibration's reference input for matching channels (`cal-comp-rchan`). The cases:"),
     "\n".join(bullet(b) for b in [
         "**The main page and the correlation page only.** The eight pages keep offering every channel. Nothing "
         "changes on them, and an inactive channel can still be measured there; the list then means the channels the "
         "live plots draw and the correlation page correlates.",
         "**Every page that offers a channel.** The eight pages offer the active channels only, so one setting takes "
         "unused channels, such as the E2x2's digital loopbacks, out of every list. A channel a page uses can then "
         "become inactive under it: the page keeps it and says so, or stops what uses it, a rule for each page; a "
         "preset that names an inactive channel loads it so or reports it (Sections 86.8 to 86.16); the eight pages "
         "and their checks change.",
         "**The views but not the measurements.** The XY page and the meters, which show the live signal, follow the "
         "list; the lock-in, the FRA, the Sweeps, the Impedance page, the Filters page and the calibration, which name "
         "a channel for a run or a file, keep every channel.",
     ]),
     wrap_md(
         "I suggest the main page and the correlation page only for the first build: the measuring pages and their "
         "presets name their channel for a run, so a list that takes it away under them needs a rule on each page, "
         "and widening the list to more pages later breaks nothing."),
     "The other choices left:\n"]
NEW = "\n\n".join(S) + "\n"
plan = plan.replace(OLD, NEW)
p.write_bytes((plan.replace("\n", "\r\n") if crlf else plan).encode("utf-8"))
print("plan Section 145.11: the first two choices written out")
