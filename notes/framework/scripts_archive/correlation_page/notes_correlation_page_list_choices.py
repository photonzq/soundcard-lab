r"""Plan Section 145.12: the user's four choices on the active channels (the list in the Settings dialog; every page
that offers a channel honours it; the page offers the three offsets of an output's pair; the outputs ticked in the
list), and the three cases that honouring it on every page opens: a channel made inactive under a page that uses it,
the presets, and the list when the streams change; each with its mechanism, what follows and a suggestion. Inserted
after Section 145.11 (before Section 146 if that is there); no new numbers. Runs after notes_correlation_page_where.py;
the file keeps its line endings.

Usage: python notes_correlation_page_list_choices.py <repository root>"""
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
if "\n### 145.12 " in plan:
    raise SystemExit("Section 145.12 is there already")
if "\n### 145.11 " not in plan or "\nThe other choices left:\n" not in plan:
    raise SystemExit("Section 145.11 is missing, or its choices are not written out")

S = ["### 145.12 The user's choices: the list in the Settings dialog and on every page, three offsets, outputs ticked",
     wrap_md("The user chose the four cases of Sections 145.10 and 145.11:"),
     bullets([
         "**The list is set in the Settings dialog.** A row of boxes for the input's channels and one for the "
         "output's, in the audio interface section beside the devices (`settings.js`; interfaces.md, Section 9.7), the "
         "same on every page behind the header's gear. The main page's Input and Output panels say which channels are "
         "active in their lines (`in-line`, `out-line`).",
         "**Every page that offers a channel honours it.** Besides the main page's scope and spectrum ticks and the "
         "correlation page, the lists of the lock-in (`li-input`, and the PLLs' inputs), the FRA (`fra-response`, "
         "`fra-reference`), the Sweeps (`sw-input`), the Impedance page (`imp-u1`, `imp-u2`), the meters (`mt-add-ch`, "
         "`mt-tr-ch`), the XY page (`xy-x`, `xy-y`), the Filters page (`f-channel`) and the calibration "
         "(`cal-comp-rchan`) offer the active channels only, and so do the main page's own lists of an input, the "
         "trigger's and the spectrogram's.",
         "**The page offers the three offsets of an output's pair:** the FRA's delay kept (command 79), the gateway's "
         "offset record (`delta`, Section 18), or none, the lag then holding the loop's latency; the page says which "
         "aligned the lags.",
         "**The active outputs are those ticked in the list,** with the inputs, whether a source plays on them or not.",
     ]),
     wrap_md(
         "Honouring the list on every page opens three cases, because a page, a run or a preset can name a channel "
         "that the list leaves out. They are cases for the user, each with a suggestion."),
     wrap_md(
         "**A channel made inactive under a page that uses it.** A demodulator or a PLL on input 3, the FRA's "
         "response, a sweep running on input 3, a meter's panel, the Impedance page's U2, the XY page's Y, the "
         "trigger's input: the list can drop that channel while it is in use, from the Settings dialog on any page and "
         "in any browser."),
     bullets([
         "**Kept and marked.** What is set or running keeps its channel; the page's list shows it as \"Ch 3 (not "
         "active)\" and offers only the active channels for a new choice. Nothing stops behind the user's back, and a "
         "run in another browser goes on; the list then limits what can be chosen, not what is computed.",
         "**Stopped and moved.** The page stops what uses the channel (a demodulator off, a run ended, a panel "
         "removed) and its list moves to the first active channel. The pages then compute only active channels, but a "
         "change in the Settings dialog on one page ends a run on another, perhaps in another browser.",
         "**Runs kept, live uses moved.** A run with a start and an end (the FRA, the Sweeps, the Impedance page, the "
         "calibration) keeps its channel until it ends, then its list moves; a live use (the lock-in's demodulators "
         "and PLLs, the meters, the XY page, the trigger, the spectrogram) moves to the first active channel at once.",
     ]),
     wrap_md(
         "I suggest kept and marked: a setting changed on one page should not end what another page is doing, and the "
         "mark tells the user at once why the channel is still used."),
     wrap_md(
         "**The presets.** The list is a setting of the gateway, as the streams are, and the presets name channels in "
         "many sections: the trigger's and the spectrogram's input, the PLLs, the lock-in's demodulators, the meters' "
         "panels and trend, the FRA's response and reference, the Sweeps' and the Impedance page's inputs (preset "
         "file format, Section 7). Two questions:"),
     bullets([
         "**Whether a preset carries the list.** Yes: in `audio_interface`, beside the streams, loaded right after "
         "them (preset file format, Section 4.4), so that every later item is checked against the list loaded; a "
         "preset then restores the channels shown as well as the settings. No: the list stays as set when a preset "
         "loads, and a preset saved on one setup does not hide channels on another.",
         "**An item that names a channel the list leaves out.** Skipped alone with its reason in the report, as an "
         "input number the device lacks is now (preset file format, Section 4.5); or set, with the channel made "
         "active and a line in the report; or set and kept as the first case has it, marked \"not active\", with a "
         "line in the report.",
     ]),
     wrap_md(
         "I suggest that a preset carries the list, and that an item naming a channel it leaves out is set and kept as "
         "the first case has it, with a line in the report: the preset then restores what was saved, and no item is "
         "lost to the list."),
     wrap_md(
         "**The list when the streams change.** The list names channels by number, and a new input or output device, "
         "or a new mode, can change how many there are. While neither the gateway nor the browser holds a list, as at "
         "the first start, every channel is active."),
     bullets([
         "**Kept by number.** Channels within the new count keep their state, channels beyond the old count come in "
         "active, and numbers beyond the new count drop out, to come back active. Simple, but a channel hidden on one "
         "device (the E2x2's digital loopbacks, inputs 3 to 6) hides the same number on the next device.",
         "**All active on each change.** Every new device or mode starts with every channel active, and the user hides "
         "again what is not wanted. Nothing carries over by mistake, but hiding is redone after each change.",
         "**Kept per device.** The gateway, and each browser's copy, keep one list for each device by its name, "
         "restored when that device opens again; a device seen for the first time starts with every channel active. "
         "What to hide is usually a property of the device, its loopbacks or its unused digital channels, so the list "
         "follows the device; the kept copy grows a table of devices.",
     ]),
     wrap_md(
         "I suggest kept per device: the channels one hides are those a device has and does not use, so the choice "
         "belongs to the device, and a device met for the first time shows everything."),
     ]
block = "\n\n".join(S) + "\n"
at = plan.find("\n## 146. ")
if at >= 0:
    plan = plan[:at + 1] + block + "\n" + plan[at + 1:]
else:
    plan = plan.rstrip("\n") + "\n\n" + block
p.write_bytes((plan.replace("\n", "\r\n") if crlf else plan).encode("utf-8"))
print("plan Section 145.12 written")
