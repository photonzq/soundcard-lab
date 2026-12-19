"""race_audit.md: RACE-13 and RACE-14, the pages' forms that follow the gateway (the user's report: the FRA's drive
level, set by hand, sometimes reverted without a word): Table 1's rows, the two findings with their interleavings and
the reproductions (repro_fra_level_revert.py, repro_other_pages.py), Table 6's rows (open), and the options for the
fixes (Table 8). Keeps the file's line ends; refuses to run twice. Argument: the repository root.
"""
import sys
from pathlib import Path

p = Path(sys.argv[1] if len(sys.argv) > 1 else ".") / "notes" / "framework" / "race_audit.md"
raw = p.read_bytes().decode("utf-8")
eol = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")
if "RACE-13" in s:
    sys.exit("RACE-13 is there already")

ROWS = """| RACE-13 | A value typed into a settings field of the FRA, Sweeps or main page is never sent, and the next state puts the old value back (found from the user's report on the FRA's level) | any browser | likely: whenever a state arrives while the field is being typed in, which it does at least once a second | count as sent only what the gateway holds, not the field being typed in |
| RACE-14 | A state the gateway sent before it read a page's change puts the old value back in the field, and the next change of another field sends that old value to the gateway | any browser | rare: a few milliseconds per change, but it loses the change for good on the pages that send their whole form | keep a sent value until the gateway's state shows it; send only the fields that changed |
"""

FINDINGS = r"""## RACE-13. A value typed into a settings field is never sent, and is put back at the next state

This was found after the audit, from the user's report that the FRA's drive level, set by hand, was sometimes rejected
and reverted without a word. The gateway refuses nothing here: it merges whatever settings a page sends
(`fra_settings_message`, `jmerge_typed` in `gateway/src/fra.cpp` and `json.cpp`, which takes any number for a field
that holds a real, as the level does). The fault is in the pages.

Three pages keep a form that the gateway also keeps, so that every page, a reload and a preset find it: the FRA page's
setup (`fra.js`: `formSettings`, `sendSettings`, `followSettings`), the Sweeps page's setup (`sweeps.js`: `formSetup`,
`sendSetup`, `followSetup`) and the main page's spectrum views (`app.js`: `viewNow`, `sendView`, `followView`). Each
works the same way.

- **Sending.** A change of any field (the `change` event, which a number field fires when it loses the focus or on
  Enter) sends the whole form, unless its text equals the text last sent, kept in `settingsSent`, `setupSent` or
  `viewSent`.
- **Following.** At each state the fields take the gateway's values, except the one that has the focus, so that what
  is being typed stays. Then the "last sent" text is set to the whole form as it now stands, so that following does
  not send the same values back.

The second step counts the focused field's unsent edit as sent.

- **The interleaving.**
  1. The FRA's level shows −12.5 dBFS, which the gateway holds. The user clicks into the field and types −20. The
     field has the focus, so nothing is sent yet; its `input` events keep −20 as the level in dBFS (`levelFields`).
  2. A state arrives while the field still has the focus. The gateway sends one at least once a second, and after
     every change from any page. `followSettings` leaves the focused field alone, then sets `settingsSent` to the form
     as it stands, with −20 in it.
  3. The user leaves the field. Its `change` event calls `sendSettings`, which finds the form equal to `settingsSent`
     and sends nothing.
  4. The next state still carries −12.5. The field no longer has the focus, so −12.5 goes back into it. Nothing is
     said, and a run started now plays −12.5 dBFS, which the field shows.
- **The reproduction.** `scripts_archive/settings_follow_race/repro_fra_level_revert.py` runs a copy of the FRA page's
  check harness (`fra_page_check.js`) with these steps inserted: the blur sent no settings message, and the field read
  −12.5 after the next state. `repro_other_pages.py` does the same on the other two pages: a Settle time typed on the
  Sweeps page (300 ms over 200 ms) and the band power's lower edge on the main page (250 Hz over 100 Hz) were not sent
  either, and were back at 200 ms and 100 Hz after the next state.
- **How likely.** An edit that keeps the focus for less time than the gap between two states (a click on the field's
  arrows, which sends at once, or a value typed and ended with Enter or Tab within the second) gets through; one that
  takes longer, as typing a value usually does, is lost. That matches "sometimes". Every field of the three forms is
  exposed, not only the level; the level is the field typed most often.
- **What it does not touch.** The other pages keep no "last sent" text made from a form with a focused field in it:
  they send a field, or a small group of fields, when it changes (the Generator, the Lock-in, the Impedance and
  Calibration pages; read in the code, not reproduced), or rebuild a layout that has no field being typed in (the
  Meters page's layout).

## RACE-14. A state sent before the gateway read a change puts the old value back, and the next change sends it

- **The interleaving.**
  1. The user sets the FRA's level to −18 dBFS and leaves the field; the page sends the whole form with −18.
  2. The gateway had already built a state, with −12.5, before it read that message, and the state arrives after the
     page sent it. The field does not have the focus, so −12.5 goes back into it, and `settingsSent` becomes the form
     with −12.5.
  3. The gateway reads the message and keeps −18; its next state brings −18 back into the field.
  4. If, between steps 2 and 3, the user changes another field (the points, say), the page sends the whole form, with
     −12.5 in it, and the gateway keeps −12.5 once it has read that message. The level the user set is lost, again
     without a word. A Run pressed between steps 2 and 3 plays −12.5 too, since Run reads the field.
- **The reproduction.** `repro_fra_level_revert.py`'s second scenario: the level −18 was sent, a state with −12.5 put
  −12.5 back into the field, and the change of the points that followed sent `level_dbfs` −12.5.
- **How likely.** The window is the time from the gateway building a state to it reading the page's message, a few
  milliseconds on one computer, and a state must fall in it; most changes never meet one. The pages that send their
  whole form (the FRA, the Sweeps page, the main page's views and, from reading the code, the Meters page's layout,
  which `applyLayout` rebuilds from a stale state in the same way) can lose a change this way. The pages that send a
  field on its own only show the old value for one state's time, then the new one; those that send a small group (the
  Impedance page's resistor: its ohms, its extra part and that part's value) could send a stale member of the group
  back with the next change in it (read in the code, not reproduced).

"""

TABLE6 = """| RACE-13 | open: found after the audit from the user's report on the FRA's level; reproduced on the FRA, Sweeps and main pages; options in Table 8 |
| RACE-14 | open: reproduced on the FRA page; options in Table 8 |
"""

OPTIONS = r"""### RACE-13 and RACE-14: the forms that follow the gateway

The problem in plain terms: a page counts a value as sent when it has only been typed (RACE-13), and takes a state the
gateway built before reading the page's change as newer than the change (RACE-14). The fixes are in the three pages'
JavaScript; the gateway, the engine and the messages stay as they are.

*Table 8. The options for RACE-13 and RACE-14.*

| Option | How it works | What can happen | Changes |
|---|---|---|---|
| 13-A. "Last sent" from the gateway's values (recommended) | After following a state, the "last sent" text is made from the form with each skipped field (the one with the focus) given the gateway's value, not the typed one | A typed value always differs from it, so the blur sends it. Nothing else changes: a form the gateway already holds is still not sent back | `followSettings`, `followSetup`, `followView`; one check per page that types with the focus, delivers a state and blurs |
| 13-B. Send while typing | Each `input` event sends the form, perhaps after a pause of 300 ms | Values half typed reach the gateway and every other page ("-2" on the way to "-24"), and a preset saved then keeps them; more messages | The three pages' input handling |
| 14-A. Keep a sent value until the gateway shows it (recommended) | The page keeps each field it sent, with its value and the time. A state that still shows the old value for that field leaves the field alone; once the state shows the value sent, or 3 s have passed (another page or a preset changed it since), the gateway's value is followed again | The stale state no longer puts the old value back, so neither a Run nor the next change can take it. If the gateway never takes the value (none of these forms refuses one today), the field shows the gateway's value after 3 s | The three pages' follow and send functions, and the Meters layout's `applyLayout`; checks with a stale state |
| 14-B. Send only the fields that changed (recommended with 14-A) | The message carries only the fields that differ from what the gateway was last known to hold, which the gateway's merge already accepts (`jmerge_typed`, `jmerge_keys`) | A stale value in a field the user did not touch is never sent back, from this page or from a second page open on the same form. Alone, it does not stop the field showing the old value for one state | The three pages' send functions; the checks that expect the whole form (fra_page_check's "a changed field sends the whole setup", the Sweeps and main page's likewise) |
| 14-C. A revision echoed by the gateway | The gateway counts the changes to each form and the state carries, per page, the number of the last change it applied from that page; the page ignores a state older than its last send | Exact, with no time limit, but the state and the messages change | The gateway's three handlers and the state, interfaces.md, the three pages |

13-A with 14-A and 14-B are recommended: they stay in the pages, they close both interleavings, and 14-B also covers two
pages open on the same form.

"""

# Table 1's rows after RACE-12's
a = "| RACE-12 | A command's result can be overwritten before its client reads it"
i = s.index(a)
j = s.index("\n", i) + 1
s = s[:j] + ROWS + s[j:]
# the findings before "The fixes"
b = "## The fixes: their design, and the choices to make"
if s.count(b) != 1:
    sys.exit("the fixes' heading was not found once")
s = s.replace(b, FINDINGS + b)
# Table 6's rows after RACE-12's
c = "| RACE-12 | fixed (option A):"
i = s.index(c)
j = s.index("\n", i) + 1
s = s[:j] + TABLE6 + s[j:]
# the options before "What was checked and found correct"
d = "## What was checked and found correct"
if s.count(d) != 1:
    sys.exit("the checked heading was not found once")
s = s.replace(d, OPTIONS + d)
p.write_bytes(s.replace("\n", eol).encode("utf-8"))
print("edited")
