"""The header's Settings dialog in the notes: interfaces.md (the header's Settings button, Shut down in the dialog, Open
and Reopen in the dialog, Section 9.7 as the Settings dialog, Section 17.6's page, the Linux words of the Mode lists,
the status detail without an input), plan Section 78 with Figure 194 and Table 173, plan Section 38.2's line on Shut
down, and this archive's rows. Each document has a function from its text to the edited text; shared documents can be
edited from their committed version too (--blob PATH prints HEAD's version edited). Run from the repository's root.
"""
import subprocess
import sys
from pathlib import Path


def replace_once(s, old, new, what):
    if s.count(old) != 1:
        raise SystemExit(f"{what}: expected one match, found {s.count(old)}: {old[:80]!r}")
    return s.replace(old, new)


def edit_interfaces(s):
    s = replace_once(s, "The first row shows, left of the Display settings button, the acquisition summary:",
                     "The first row shows, left of the Settings button, the acquisition summary:", "8.3 header")
    s = replace_once(s, """- The Engine panel's Shut down, beside Reset counters, stops the engine and the gateway, each as on its own Ctrl+C, so
  that a program started on a computer reached over the network can be ended from the page (plan Section 38.8).""",
"""- Shut down, in the Engine section of the header's Settings dialog on every page (Section 9.7; until plan Section 78
  in the main page's Engine panel, beside Reset counters), stops the engine and the gateway, each as on its own Ctrl+C,
  so that a program started on a computer reached over the network can be ended from the page (plan Section 38.8).""",
                     "Shut down, opening")
    s = replace_once(s, """  another content type 415. The reply stands on the panel's own line under the buttons (`#shutdown-msg`, one line), a
  failure as "Not shut down: …" in the error colour. Once the gateway has answered, the page no longer connects, and
  the header's status line reads "the engine and the gateway were shut down from this page; start them again on their
  computer" whatever comes after.""",
"""  another content type 415. The reply stands on the dialog's line under the button (`#shutdown-msg`, one line), a
  failure as "Not shut down: …" in the error colour. Once the gateway has answered, the header's flag is set
  (`ScmHeader.isShutDown`): the page where Shut down was pressed no longer connects, its scripts and the header's own
  connection asking the flag before they connect again, while other open pages keep trying (the user's choice); the
  header's status line reads "the engine and the gateway were shut down from this page; start them again on their
  computer" whatever comes after, and the dialog's lists and buttons stay off.""", "Shut down, reply")
    s = replace_once(s, """can shut the instrument down (Section 8.9). Checks: `frontend/checks/page_logic_check.js` (the question, its
  recording sentence, the request, a refusal and the reply, no reconnection), `header_check.js` (the status line) and
  the package checks (`packaging/package_check_*.py`, the route end to end).""",
"""can shut the instrument down (Section 8.9). Checks: `frontend/checks/page_logic_check.js` (the question, its
  recording sentence, the request, a refusal and the reply, no reconnection), `settings_check.js` (the header told,
  its own connection not opened again), `header_check.js` (the status line) and the package checks
  (`packaging/package_check_*.py`, the route end to end).""", "Shut down, checks")
    s = replace_once(s, """the input's other conditions. The main page's Input and Output panels and the Generator page's output have a Reopen
button beside "Refresh the device list", enabled while that stream is "device lost" or "error" (it reads "Reopen")
and while no such stream is open and the device list holds one (it reads "Open"); its width stays one. It sends the
device selected in the Device list with its mode, as choosing it does:""",
"""the input's other conditions. The header's Settings dialog (Section 9.7) has, beside "Refresh the device list", a
button for each direction, enabled while that stream is "device lost" or "error" (it reads "Reopen input" or "Reopen
output") and while no such stream is open and the device list holds one ("Open input", "Open output"); its width
stays one. (Until plan Section 78 these buttons were in the main page's Input and Output panels and the Generator
page's output.) It sends the device selected in the direction's device list with its mode, as choosing it does:""",
                     "Reopen")
    s = replace_once(s, """gateway's status reads "no input device open" (level `warning`), its `status_detail` saying to plug the device in,
refresh the device list and choose it in the main page's Input panel.""",
"""gateway's status reads "no input device open" (level `warning`), its `status_detail` saying to plug the device in,
open Settings (the gear at the top right of any page), refresh the device list and choose it in the Input list.""",
                     "no input open")
    s = replace_once(s, """### 9.7 Display settings shared by the pages

The gear beside the output indicator opens a non-modal **Display** dialog. The settings apply immediately.
Close, Escape or the gear closes it. They apply to the pages of the same browser origin (protocol, host
and port).""",
"""### 9.7 The Settings dialog shared by the pages

The gear beside the output indicator, on every page, opens a non-modal **Settings** dialog under it, in three sections:
Audio interface, Display and Engine (`web/settings.js`; plan Section 78, Figure 194 there). Close, Escape or the gear
again closes it, and a change applies at once. `settings.js`, which every page loads second, after `display.js`,
builds the dialog at load, before `header.js`, so that the header wires its information icons with the page's.
`header.js` hands it the connection to send on, the page's own or the header's own where the page registers none, and
every state message, and says when the connection is lost: the dialog's lists and buttons are then off until the next
state.

**Audio interface.** For each direction a device list, with its Mode list and its Rate list side by side under it;
then Refresh the device list, Open input or Reopen input, and Open output or Reopen output; under them a reserved line
for the replies to the dialog's own requests, the input's and the output's on one line in the error or the caution
colour, and one for the refresh's note ("Device list refreshed: N inputs, M outputs.", for 6 s). The lists, the
modes with their words on Windows and Linux, the rates, the messages sent and the questions asked are those of
Sections 17.6 and 27.3 and plan Sections 61 and 62, moved here from the main page's Input and Output panels and the
Generator page's Output panel, which show the streams but choose nothing since plan Section 78. A page registers what
reopening the input restarts there (`ScmSettings.inputLosses`; the main page: the spectrum's average and the
spectrogram's history), which the question names. The main page's own processing buttons (Use Shared, raw; Use
Exclusive) send their mode through the dialog's path (`ScmSettings.inputMode`), asking the same questions. A reply
shows under the part of the page that sent the last request about its direction: in the dialog for the dialog's
requests, under the Input panel for the panel's own buttons. A reply to a request sent on the page's connection is
read with the page's number, one sent on the header's own connection with that connection's number, kept in a
tracker of its own (`ScmReplies.connection()`), so that the page's number stays the page's (Section 8.3); the X–Y
window, which loads no `replies.js`, shows every reply.

**Engine.** Shut down…, which asks first, with its reply on a reserved line under it (Section 8.3).

**Display.** The settings below apply to the pages of the same browser origin (protocol, host
and port).""", "9.7")
    s = replace_once(s, """long as a window or a separator was dragged. Only the resized plot is drawn then.

### 9.8 Zooming a plot""",
"""long as a window or a separator was dragged. Only the resized plot is drawn then.

Checks of the dialog: `frontend/checks/settings_check.js` (every page loads `settings.js` second; the gear and the
three sections; opening and shutting; the display settings; the requests on the page's connection or the header's
own, and their replies; the lists off while the connection is lost; Shut down telling the header),
`page_logic_check.js` (the lists, modes, rates, questions, messages, replies, Open and Reopen, and Shut down, with the
main page) and `generator_page_check.js` (the Generator page's output line and summary).

### 9.8 Zooming a plot""", "9.7 checks")
    s = replace_once(s, """   processing, exclusive; output: shared, exclusive), a line with the stream's rate, channels and format, a button
   that lists the devices again, and the engine's reply. Each folds to its title and the device with its mode.""",
"""   processing, exclusive; output: shared, exclusive), a line with the stream's rate, channels and format, a button
   that lists the devices again, and the engine's reply. Each folds to its title and the device with its mode. Since
   plan Section 78 the lists, the button and the reply are in the header's Settings dialog (Section 9.7), on every
   page; the panels keep the stream's line and their summaries.""", "17.6")
    s = replace_once(s, """- With `platform` `linux` in the state, the main page's Input and Output panels say "Mode: Shared. The input goes
  through PipeWire." or "Mode: Exclusive. The engine opens the card directly, without PipeWire.", their Mode lists offer""",
"""- With `platform` `linux` in the state, the main page's Input panel says "Mode: Shared. The input goes
  through PipeWire." or "Mode: Exclusive. The engine opens the card directly, without PipeWire.", the Settings
  dialog's Mode lists (Section 9.7) offer""", "27 Linux words")
    return s


SECTION_78 = """## 78. The audio interface, the display settings and Shut down sit behind the gear on every page

The gear at the right of every page's header opened the display settings alone. Choosing the input and the output,
their modes and rates, reopening a device after it was unplugged and shutting the instrument down were controls of
the main page's side column (its Input, Output and Engine panels), with a copy of the output's on the Generator page,
so that from any other page the audio interface could not be changed. The user asked to "design and add engine
shutdown and interface selection/rate setting/reconnecting into the gears symbol on the right top" and chose, from the
designs offered:

- The controls live behind the gear alone, on every page. The main page's Input and Output panels and the Generator
  page's Output panel drop their device, mode and rate lists, Refresh the device list and Open or Reopen, and the main
  page's Engine panel drops Shut down. The other design kept the panels' controls beside the gear's.
- The gear opens one Settings dialog in three sections, Audio interface, Display and Engine. The other design was a
  short menu of three items, each opening a dialog of its own.
- Reconnecting means Reopen, with Refresh the device list. A button that connects the page to the gateway again and a
  restart of the engine were offered and not chosen.
- After Shut down, the page where it was pressed stays disconnected, as the main page did, while the other open pages
  keep trying. Pages that connect again by themselves once the program runs again were offered and not chosen.

### 78.1 One Settings dialog in three sections

Figure 194 shows the dialog. It opens under the gear, not modal, and shuts with the gear, Close or Escape, as the
display dialog did. The Audio interface section has, for each direction, its device list with the Mode and Rate lists
side by side under it, then Refresh the device list, Open input or Reopen input, and Open output or Reopen output,
and two reserved lines: the replies to the dialog's requests, the input's and the output's on one line coloured by the
worse, and the refresh's note. The Display section holds the two settings of interfaces Section 9.7 as they were. The
Engine section has Shut down…, which asks first, with its reply on a reserved line. Each section's information icon
explains it, and the visible text stays at labels and button names.

![Figure 194](figures/settings_dialog.png)

*Figure 194. The Settings dialog under the gear on the main page, with a stand-in state on Windows: the input
exclusive at 96 kHz on a USB interface, the output shared at 48 kHz (its Rate list off, as in shared mode), both
running, so that Open and Reopen are off. The pages served statically, without an engine or a gateway. Screenshot:
`scripts_archive/settings_dialog/render_settings.py`.*

The lists, the modes and the rates behave as they did in the panels (interfaces Sections 17.6 and 27.3; plan
Sections 61 and 62). A device, mode or rate chosen sends the same `input` or `output` message; on Linux a card goes
with exclusive mode and PipeWire's default with shared mode, and a rate is offered in exclusive mode only. The
questions are the same: a change of the output while a tone or a source plays, Reopen input after a loss, and a new
input rate on a card whose output is open in exclusive mode. Reopening the input asks first when the page holds
something the reopening restarts. A page registers what that is (`ScmSettings.inputLosses`), and the main page names
the spectrum's average and the spectrogram's history, as its Input panel did.

### 78.2 What the pages keep, and how the dialog reaches the gateway

The main page's Input panel keeps the stream's line, the gain and microphone, Windows' processing with its buttons,
the input filter with Filters… and the levels. Its Output panel keeps the stream's line and summary, and its Engine
panel the engine's lines and Reset counters. The Generator page's Output panel keeps the stream's line and summary,
and its Output stream box the counters. The rate lists' code (`rates.js`) went into `settings.js`, its only user.

`settings.js` builds the dialog, and every page loads it second, after `display.js`. A page's script can then
register with it, and `header.js`, loaded last, wires its information icons. The header gives it the connection to
send on: the page's own, or the header's own where the page registers none, as on the X–Y window. A reply is shown
only under the part of the page that sent the last request about its direction: the dialog's line for the dialog's
requests, the main page's Input panel line for that panel's own buttons. Use Shared, raw and Use Exclusive go through
the dialog's path (`ScmSettings.inputMode`), so that they ask the same questions. A reply to a request sent on the
header's own connection is read with that connection's number, kept in a tracker of its own
(`ScmReplies.connection()`), so that the page's number stays the page's.

While the connection is lost, the dialog's lists and buttons are off, and the next state turns them on. Once the
gateway has answered Shut down, the header's flag (`ScmHeader.isShutDown`) is set: the header's status line says the
instrument was shut down, the dialog stays off, and every page script, the header's own connection included, asks the
flag before it connects again.

The words that sent users to the panels changed with them. The gateway's status detail without an input now reads
"The engine runs without an input. Plug the device in, open Settings (the gear at the top right of any page), press
Refresh the device list and choose it in the Input list.", and after a device was lost "Reconnect the device, then
press Reopen input or Reopen output in Settings (the gear at the top right of any page), or choose another device
there." The engine's start-up lines without an endpoint end "choose it in a page's Settings". The launcher's usage
and Page lines, the package READMEs and the package checks' case names say Shut down in the pages' Settings.

### 78.3 Checks

Table 173 lists the checks run for this change on Windows; all passed. None of the checks that need the engine and
the gateway in a browser was run (`pages_header_check.py`, `page_render_check.py`, `loopback_page_check.py`,
`usability_interactions_check.py`, `device_loss_live_check.py`). The controls kept their ids in the dialog, and
`pages_header_check.py` now looks for the gear as `hdr-settings-open`. The dialog was not used with a live engine.

*Table 173. The checks of the Settings dialog, on Windows.*

| Check | What it covers | Result |
|---|---|---|
| `frontend/checks/settings_check.js` (new) | Every page loads `settings.js` second and no `rates.js`; the gear and the three sections; the gear, Close and Escape; the display settings; requests on the page's connection or the header's own, their replies by number; lists off while the connection is lost; Shut down telling the header; the X–Y window | 40 of 40 |
| `page_logic_check.js` | The lists, rates, modes and Linux words, the questions, the messages, the replies, the refresh's note, Open and Reopen, and Shut down against the dialog's elements; the main page holding none of its own | 696 of 696 |
| `generator_page_check.js` | The Generator page's output line and summary, no lists of its own | 482 of 482 |
| `header_check.js`, `replies_check.js`, `info_icons_check.js` | The header without the dialog; `settings.js` loaded as a shared script, the header's own tracker; the information icons | 150, 54 and 308, all passing |
| `build.ps1 -RunChecks` | The engine and the gateway built with the new texts, every check that needs no sound card | BUILD_RESULT |
| The launcher, in the package build | Compiled with the new texts | LAUNCHER_RESULT |
| `scripts_archive/settings_dialog/render_settings.py` | The dialog in headless Edge on the main and Lock-in pages, Windows and Linux states, looked at by eye; no page errors | Figure 194 |
"""


def edit_plan(s, results):
    s = replace_once(s, """     ending SSH session) stopped both at first; it now leaves them running, and the main page's Shut down stops them
     (Section 38.8).""",
"""     ending SSH session) stopped both at first; it now leaves them running, and Shut down stops them (Section 38.8;
     in the pages' Settings dialog since Section 78).""", "38.2")
    section = SECTION_78
    for key, value in results.items():
        section = section.replace(key, value)
    if not s.endswith("\n"):
        s += "\n"
    return s + "\n" + section


ROWS = """| `settings_dialog/render_settings.py` | Pictures of the header's Settings dialog for a look by eye: the pages served as plain files, a headless Edge, a stand-in state handed to the dialog; the main page with a Windows and a Linux state, the Lock-in page, and the main page's side panels. Arguments: the repository root and an output folder. Gave plan Figure 194. | Figure |
| `settings_dialog/texts_settings.py` | The words for the controls that moved into the Settings dialog: the gateway's status details, the engine's start-up lines, the launcher's usage, Page lines and comment, the header's comment, the package READMEs, the package checks' names for Shut down, the frontend README and perf_profile.py; then the long lines rewrapped. | Historical |
| `settings_dialog/notes_settings.py` | interfaces.md (the header's Settings button, Shut down and Reopen in the dialog, Section 9.7 as the Settings dialog, Section 17.6, the Linux Mode lists, the status detail without an input), plan Section 78 with Figure 194 and Table 173, plan Section 38.2's line on Shut down, these rows. | Historical |
"""


def edit_archive_readme(s):
    anchor = next(l for l in s.splitlines(keepends=True) if l.startswith("| `ipv6_optin/ipv6_live.py` |"))
    return replace_once(s, anchor, anchor + ROWS, "archive rows")


def apply(path, fn):
    p = Path(path)
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = fn(raw.replace("\r\n", "\n"))
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", path)


def main():
    results = {"BUILD_RESULT": sys.argv[1], "LAUNCHER_RESULT": sys.argv[2]}
    plan = Path("notes/framework/framework_plan.md").read_text(encoding="utf-8")
    if "## 78. The audio interface" in plan:
        raise SystemExit("already done")
    apply("notes/framework/interfaces.md", edit_interfaces)
    apply("notes/framework/framework_plan.md", lambda s: edit_plan(s, results))
    apply("notes/framework/scripts_archive/README.md", edit_archive_readme)


if __name__ == "__main__":
    main()
