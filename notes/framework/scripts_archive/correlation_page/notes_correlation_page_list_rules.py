r"""Plan Section 145.13: the user's choices on the three cases of Section 145.12 (a channel made inactive under a page
is kept and marked; a preset carries the list and an item naming a channel it leaves out is set and marked; one list
for each device), what follows for the views, the presets and the kept copies, what the build adds to the interfaces,
and what is left. Inserted after Section 145.12 (before Section 146 if that is there); no new numbers. Runs after
notes_correlation_page_list_choices.py; the file keeps its line endings.

Usage: python notes_correlation_page_list_rules.py <repository root>"""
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
if "\n### 145.13 " in plan:
    raise SystemExit("Section 145.13 is there already")
if "\n### 145.12 " not in plan:
    raise SystemExit("Section 145.12 is missing")

S = ["### 145.13 The user's choices: kept and marked, presets that carry the list, one list for each device",
     wrap_md("The user took the suggestion in each of the three cases of Section 145.12:"),
     bullets([
         "**A channel made inactive under a page that uses it is kept and marked.** What is set or running keeps its "
         "channel, and nothing stops; the page's list shows it as \"Ch 3 (not active)\" and offers only the active "
         "channels for a new choice. The engine and the gateway go on computing what uses it, so the list limits what "
         "can be chosen, not what is computed. The views are the exception that Section 145.11 already makes: the main "
         "page's scope and spectrum draw the active channels only, an inactive channel's tick kept in the browser so "
         "that it comes back as it was, and the correlation page, which builds its entries from the list (Section "
         "145.10), drops an entry on an inactive channel the same way, its tick kept.",
         "**A preset carries the list, and an item naming a channel it leaves out is set and marked.** The preset's "
         "`audio_interface` holds the active inputs and outputs of the devices it names, loaded right after the "
         "streams (preset file format, Section 4.4), so that every later item is checked against the list loaded. An "
         "item naming a channel that list leaves out is set, kept and marked as above, with a line in the report; an "
         "item naming a channel the device lacks is skipped as now (preset file format, Section 4.5). Saving writes "
         "the lists in force for the devices open.",
         "**One list for each device.** The gateway, and each browser's copy, keep a list for each device by its name "
         "as the Settings dialog shows it, restored when that device opens again; a device seen for the first time "
         "starts with every channel active, and so does every device while neither the gateway nor the browser holds "
         "a list. The browser's copy holds the whole table and is written back by the rule of the kept forms "
         "(`follow.js`, Section 86.14), so a gateway started afresh gets the table from the first page that connects.",
     ]),
     wrap_md(
         "What the build adds to the interfaces, to be written into interfaces.md and preset_file_format.md with the "
         "code: the gateway's state carries the lists of the open devices and the Settings dialog sets them by a "
         "message of its own; every page's channel list reads them and marks a channel in use that they leave out; the "
         "preset's `audio_interface` gains the lists; the correlation page's settings carry the offset chosen for the "
         "output pairs (Section 145.12)."),
     wrap_md(
         "Left, to be set when the page is built: the record lengths, the average's modes and counts, and their "
         "defaults."),
     ]
block = "\n\n".join(S) + "\n"
at = plan.find("\n## 146. ")
if at >= 0:
    plan = plan[:at + 1] + block + "\n" + plan[at + 1:]
else:
    plan = plan.rstrip("\n") + "\n\n" + block
p.write_bytes((plan.replace("\n", "\r\n") if crlf else plan).encode("utf-8"))
print("plan Section 145.13 written")
