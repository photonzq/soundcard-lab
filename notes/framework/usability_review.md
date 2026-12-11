# Usability review of the front end

This review collects the usability problems found in the six pages of the front end (Scope and spectrum, Generator,
Lock-in, FRA, Meters, Files) and the shared header. It matters because several of them change a measurement or a
setting without the user noticing, which is worse than any layout fault. The problems are grouped by what they do to
the user, most harmful first; each names the page, the place in the code and a suggested fix.

## How the review was made

Each page was rendered in a headless Microsoft Edge with a fresh profile against the engine and the gateway, at
1600 × 1000 and 1280 × 720 pixels, as it opens and with every folded box opened
(`scripts_archive/frontend_edits/render_pages_tour.py`; the engine opened no output stream, so nothing was played and
the console showed no errors). The code of every page was read in full in three parts, one per group of pages, and
compared with `interfaces.md`. Findings marked **checked** were confirmed again in the code or the render while this
note was written; the others were confirmed in the code by the reading that reported them, with the lines given. Paths
are relative to `frontend/` unless they start with `engine/`.

## 1. Problems that change a measurement or a setting without the user noticing

These were fixed first: each one gave a wrong result or undid a user's choice, and nothing on the page said so. All
nine are fixed as described under each item, with checks in `page_logic_check.js`, `gateway_actions_check.py`,
`recordings_check.py`, `files_check.py` and `dsp_checks.cpp`. One part is left for the owner to decide: a default
slew limit for the controller's amplitude (item 5), a setting of the program whose cases are a ramp of a given number
of FS peak per second or none.

1. **The main page puts back an old output-to-input offset (checked).** `web/app.js` 421 sends `delta` from the hidden
   "Output-to-input offset (frames)" field with every scope message, and that field is filled only at the first state
   (782). The gateway (`gateway.py` 1387-1388) treats any difference as a new offset set by hand. So an offset measured
   on the Lock-in page is replaced by the main page's old value at the next Run, Stop, Single, trigger change, scope
   click, panel minimize or maximize, or window resize, since every resize calls `sendScope`. The lock-in and the
   generator trigger then used the old offset. **Fixed:** the offset goes to the gateway only when the user edits the
   field, in a message of its own; the field follows `state.delta.frames` whenever it is not being edited, and its
   tooltip gives the offset's source and whether it is stale.
2. **A click anywhere on the scope moves the trigger level (checked).** `web/app.js` 1163-1181 starts a level drag at
   any point in the plot area; only the hover cursor checked the 8 px distance to the level line. Clicking the scope
   to read a value or to focus the window reset the trigger level. **Fixed:** a drag starts only within 8 px of a level
   line (the nearer window edge when both are), the same rule as the hover cursor.
3. **The lock-in's dBFS is 3.01 dB below the dBFS used everywhere else (checked).** `web/lockin.js` 226 converts the
   FS rms values $R$, the PLL amplitude and the fast demodulators' $R$ as $20\log_{10} R$, while the meters
   (`web/meters.js` 116-119) and the main page's measurements (`scm_client/measure.py` 326) use
   $20\log_{10}(\sqrt{2}\,x_\mathrm{rms})$, so that a full-scale sine reads 0 dBFS (AES17; `interfaces.md` 19.1). A
   full-scale sine read −3.01 dBFS on the Lock-in page. **Fixed:** the Lock-in page uses $20\log_{10}(\sqrt{2}R)$ for
   $R$, the PLL amplitude and the fast demodulators, keeps $20\log_{10}$ of the ratio for a demodulator shown as a
   ratio, and labels the PLL's minimum amplitude "FS rms".
4. **Bursts are lost when a source is changed or started (checked in the engine).** A setting change on a playing
   source sends `SOURCE_SET`, which inserts a new source and ends the old one (`engine/src/gen_commands.cpp` 184-190);
   the new source has no burst, and `SOURCE_BURST` is not sent again. The same happens when bursts are set while the
   source is stopped and Start is pressed afterwards. The generator's diagram and dialog still say "bursts of X s every
   Y s", and the gateway kept burst values the engine refused. **Fixed:** the gateway sends the bursts again after
   every successful source set, keeps bursts set on a stopped source for its start, changes them only with "Set the
   bursts", stores them only when valid and accepted, and says when they are refused (then the source plays
   continuously and the page says so).
5. **The feedback controller can step the output when it is switched on (checked).** The controller starts from the
   tone's present value and clamps its target to the limits at its first update (`engine/src/feedback.cpp` 286-289,
   323-329); with the default slew limit of 0 there is no ramp. A tone at −3 dBFS (0.708 FS peak) drops to the default
   maximum of 0.5 at once, and a minimum above the present amplitude makes it jump up. Changing the actuator keeps the
   amplitude limits 0 to 0.5 (`web/lockin.js` 833-841): for the frequency actuator the engine refuses them, but the
   refusal is hidden (Section 2), and with the minimum raised to 0.1 the tone is retuned to 0.5 Hz. The page accepts an
   amplitude maximum above 1 FS and gave no hint about the sign of the gains. **Fixed:** while the actuator's present
   value lies outside the limits the engine does not act and reports it (flag 32), and the page says "not started"
   with the present value and the limits; new limits that hold the value start the controller. The engine refuses an
   amplitude limit above 1 FS peak, the page's amplitude fields stop at 1, changing the actuator puts limits suited to
   it into the fields, and the controller's replies appear under the controller. Open: a default slew limit (owner's
   decision, see above).
6. **The main page writes stale tone and source settings back.** `web/app.js` sets the tone's frequency and level only
   at the first state (800-802), creates every output box ticked and never reads `state.tone.channels` or a source's
   channels (587-614), and sends every field on Start or on any change (502-539). A level or output chosen on the
   Generator page was overwritten by the main page's old values at the next click there, which could raise the level.
   **Fixed:** the tone's and the selected source's fields and their output boxes follow the gateway's state at every
   state message; a field keeps the user's value while it has focus, and after a change until a message carries it.
7. **Recording with a name already used overwrites the earlier recording (checked).** Nothing checks the name
   (`scm_client/recordings.py` 163-188); the recorder opens its files with `"wb"` (`recorder/core.py` 169), and the name
   stays in the field after Record. A WAV exported earlier is then served for the new recording, because the export
   ran only `if not out.exists()` (`scm_client/filesweb.py` 387). **Fixed:** a name already used in the folder (any
   stream file, sidecar, WAV or log) or starting is refused with a message, the name field is cleared once the
   recording starts, and a WAV older than its recording is exported again.
8. **Snapshots and the Files page's frequency-response CSV hold only the last stepped-sine run (checked).** The `fra`
   trace reads only the stepped-sine result (`scm_client/filesweb.py` 22, 159-167), so after an impulse-response
   measurement the snapshot silently holds an older stepped-sine run, and the impulse and gated response are not saved.
   Its CSV also names 6 columns for 10 values per frequency (`FRA_COLUMNS`, line 24, against `kFraRows` = 10), so the
   distortion columns had no header, and the FRA page's own Export CSV used other column names. **Fixed:** snapshots
   and the Files page carry `fra_impulse` (the impulse) and `fra_gated` (the newest gated response) besides `fra`,
   whose title names the method and the run; all ten columns are named, with the FRA page's names, and the harmonics
   are `hd2_dbc` to `hd4_dbc` in both exports so that "h2" means only the estimator.
9. **Enter in an FRA field starts a sweep (checked).** The setup fields sit in a form whose submit button is Run
   (`web/fra.html` 35, 94), so pressing Enter after typing a frequency played the stimulus. **Fixed:** Run is a plain
   button that checks the form's fields and starts the measurement; a submission of the form does nothing.

## 2. Replies and refusals that never reach the user

When the engine or the gateway refused a setting, the page usually kept showing the value the user typed. All nine
items are fixed; the rule they now follow is written in `interfaces.md` Section 8.3, and the checks are in
`page_logic_check.js`, `generator_page_check.js`, `meters_page_check.js` and `gateway_actions_check.py`. What was
done for each item:

- **2.1:** the scope's and the spectrum's replies show under their panels, and their fields and the band follow the
  gateway's values.
- **2.2 and 2.3:** the lock-in keeps one reply per panel, and the selected demodulator's ENBW and settling time stay
  beside its time constant. A refused setting is no longer stored.
- **2.4:** the meters' refused interval or reset shows in the toolbar, and the interval select shows the interval in
  force.
- **2.5:** a panel's Add to trend opens the folded trend box.
- **2.6:** under the generator's diagram, only refusals (in the error colour) and warnings (in the caution colour)
  are shown.
- **2.7:** the FRA header shows the gateway's status, and the setup panel names the missing stream.
- **2.8:** the pages name empty or invalid fields before sending, the generator dialog notes multitone tones beyond
  four, and the gateway reports a request it cannot understand in the shared header.
- **2.9:** the tone needs an output ticked, as sources do, and a playing tone keeps its last one. Cancelling an output
  change resets the dropdowns. Refresh says what it found. Stop output names the gateway. The consent text for
  Windows' enhancements reads as one sentence.

The engine's refusals now name the setting at fault, from problem functions that the setters themselves use, with
checks in `dsp_checks.cpp`. The trigger drag was also fixed for a level outside the visible range, its marker keeps
clear of the trigger-time line, and the y unit of the shared plots sits above the plot area, clear of the top tick
label (Section 8.3 of `interfaces.md`). A trace can still run through the marker's label, which is drawn without a
backing, as all plot text is.

1. **Main page:** the engine's replies to scope and spectrum settings ("scope settings out of range", "the trigger's
   tone does not play", "cross-spectrum settings out of range") are stored in `scope.message` and `spectrum.message`
   (`gateway.py` 523, 555-561) but never shown; the fields keep the refused values, since they are filled from the
   state only once (769-807). Fix: show both messages under their panels and write the gateway's values back into
   fields without focus.
2. **Lock-in page:** the replies to the demodulator, PLL, fast demodulators, controller and statistics all go into one
   line under the Demodulator panel (`lockin.js` 373; `gateway.py` writes the same `message` for all). A refused
   controller setting lower down the side column shows nothing near it, and the next action from any page overwrites
   the line, including the ENBW and settling time of the last Set, which `interfaces.md` 16.5 wants shown beside the
   time constant. Fix: one message per panel, and the ENBW and settling time of the selected demodulator beside its
   time constant.
3. **Lock-in page:** settings the engine refused are kept by the gateway and shown as applied (`gateway.py` 1044-1046,
   1070-1072, 1083-1085, 1101-1103). Fix: store settings only on success, and show the engine's values from the
   snapshot.
4. **Meters page:** the replies to the interval and the reset are ignored (`gateway.py` 834-842), so "no meters" or a
   refused interval leaves the panels at "-" without a reason. Fix: a meters message in the state, shown in the toolbar.
5. **Meters page:** messages of a panel's Add to trend button go into the folded trend box (`meters.js` 335-364), so
   a refusal is invisible while the box is closed. Fix: open the box, or show the message in the panel.
6. **Generator page:** every reply to every block is kept and printed together in grey under the diagram
   (`generator.js` 274-277), so a refusal or "held at the level limit" is easy to miss. Fix: show only refusals and
   warnings, in their status colours.
7. **FRA page:** the header shows the page's own text ("Connected", "Waiting for audio streams") in place of the
   gateway's status (`fra.js` 79-86), so warnings such as breaks in the input never appear on the page where sweeps are
   run. The render showed "Waiting for audio streams" in red while the input ran and only the output was missing. Fix:
   show the gateway's status in the header and the FRA's own line in its panel, naming what is missing.
8. **Empty or invalid fields are dropped or replaced without a word.** On the main page, Start with an empty frequency
   or level does nothing, because the gateway swallows the error (`gateway.py` 1762-1765), and `num()` silently
   substitutes defaults elsewhere (`app.js` 408). On the Lock-in page an empty integer field becomes `null` and the
   gateway keeps the old value (`lockin.js` 244-248). The generator's source dialog does not enforce its min/max
   (duty 150 % is sent), drops multitone entries beyond four, and the engine replies only "settings out of range". Fix:
   check fields in the page and say what is wrong next to the button; have the gateway reply instead of passing.
9. **Smaller cases:** the tone with no output ticked does nothing, or stops, without the note sources give
   (`app.js` 502-505); cancelling an output change leaves the dropdown on the device not applied (`app.js` 716-718);
   "Refresh the device list" gives no feedback; Stop output says "Could not reach the engine" when the gateway is the
   one unreachable (`header.js` 34).

## 3. Readings that look live when they are not, and forms that drift from the engine

All six items are fixed; the rules are written in `interfaces.md` Section 8.3, and the checks are in
`page_logic_check.js`, `generator_page_check.js` and `meters_page_check.js`. What was done for each item:

- **3.1:** the main, Lock-in, Meters and generator pages note when their data last came. When the connection is
  lost, the engine is gone or nothing has come for 2 to 3 s, the plots say "no data since hh:mm:ss: reason" and the
  readouts show that line or "-". The main page's tone and sources stop claiming to play. Meter readings taken from
  the main page's measurements say "held" while its average is held, and the trend takes no frozen points. A change
  made while disconnected is said not to be sent, and a reconnect no longer reloads the forms over unsent edits.
- **3.2:** the Feedback summary is built from the engine's snapshot, in the status colours, and warns when the
  gateway and the engine disagree.
- **3.3:** the Lock-in side forms follow the gateway, keep unsent edits and say "not applied: press Set" while edits
  are pending. The selectors mark "(on)", and Enter presses Set.
- **3.4:** the generator's open dialogs and the Files page's snapshot boxes follow the gateway.
- **3.5:** a demodulator set before the gateway started shows the engine's frequency and filter.
- **3.6:** during a frequency-response sweep, the generator's diagram says the measurement uses the output, and its
  On boxes wait.

The original findings follow.

1. **Frozen readouts look live on every page.** When the gateway connection closes or the engine stops, the main
   page's traces, peaks, measurements and averaging line, the lock-in table with "settled" and "locked" in green, the
   meters' values, the generator's preview and the FRA's status all keep their last state; only the header status
   changes. The tone panel even keeps "Playing" while the header's "Output: tone" indicator disappears. Readout-based
   meter panels keep adding the last value to the trend. Clicks while disconnected are dropped silently, and on
   reconnect the page overwrites unsent edits. Fix: when no data has arrived for a few update intervals, or the socket
   is closed, mark the plots "no data since hh:mm:ss", replace values by "-", and disable or flag the controls.
2. **The lock-in's Feedback summary comes from the gateway, not the engine** (`lockin.js` 864-879): with the box folded
   it says the controller holds $R$ while the engine reports "no tone to act on", "held" or "at a limit", and after an
   engine restart it still claims the controller is on. Fix: build the summary from the snapshot, in the status colours,
   and warn when gateway and engine disagree.
3. **The lock-in's side panel overwrites edits and goes stale.** `loadDemod` rewrites every field without a focus guard
   when the phase changes (`lockin.js` 257-276, 366); the PLL, fast and controller forms load once and are not refreshed
   on reconnect, so Set can re-apply stale values. Nothing marks edited-but-not-Set fields, the demodulator list shows
   bare numbers without an on/off mark, and Enter does nothing. Fix: refresh only unedited fields, mark pending edits,
   show "(on)" in the list, and let Enter press Set.
4. **The generator's open source dialog keeps stale values** and resends them all with any edit (`generator.js`
   295-306), undoing a change made on another page. The same holds for the snapshot format boxes on the Files page,
   taken from the gateway only once (`files.js` 34-55).
5. **A demodulator set before the gateway started** is shown with gateway defaults that look like the engine's values
   (`lockin.js` 259-272), and pressing Set applies them.
6. **The generator's diagram ignores a running FRA sweep**: it says "Nothing plays" while the header says
   "Output: FRA" (`generator.js` 100, 272-277).

## 4. Layout faults, mostly at 1280 × 720

All eight items are fixed and were looked at in renders at 1280 × 720 and 1600 × 1000; the rules are written in
`interfaces.md` Section 9. What was done for each item:

- **4.1:** a plot panel is at least about 180 px tall with its padding (170 px of plot, `.plot` in style.css), and the
  column scrolls when the plots do not fit (the main page's three plots still fit 720 px). Grid labels are thinned (16
  px for y, clear by 6 px for x); on the generator at 1280 × 720 the dBFS axis now reads 0, -40, -80, -120, -160.
- **4.2:** a plot heading stays on one line, with an ellipsis for a long cursor readout. A resize sends the scope's
  settings only when its width changes.
- **4.3:** the header wraps whole items. Replaced by the user's decision on the audit (`ui_audit.md`, decision 2): two
  rows, row 1 the title, the links, the output icon and Stop output, row 2 reserved slots for the status, both clipping
  badges and the Stop reply; the status shows warnings and errors only, and a page's own state ("sweeping",
  "measuring"); `interfaces.md` Section 8.3.
- **4.4:** recording and snapshot names are not broken.
- **4.5:** sentences and text columns are in the system font, and numbers stay monospaced in their boxes and number
  cells.
- **4.6:** the Leq seconds use a narrower box.
- **4.7:** device lists and summaries carry the full endpoint name as a tooltip.
- **4.8:** an empty phasor diagram draws no scale, and the statistics table hides while no demodulator is on.

The main page's measurement tables also lost their en dashes for missing values (ASCII "-", from Section 9).

1. **Plots shrink to slivers and their axis labels pile up (checked in the render).** On the Generator page at
   1280 × 720 the preview settings panel keeps its natural height, so the output spectrum is about 50 px tall and its
   nine dBFS labels overlap; with the settings open the plots almost vanish. The plot helpers draw every grid label
   whatever the plot's height (`plot.js` `gridY`; the same in `lockin.js`). The lock-in strip chart and the FRA's
   stacked plots can be squeezed the same way. Fix: a minimum plot height (about 160 to 200 px) with the column
   scrolling, and label thinning in `gridY` when labels come closer than about 14 px.
2. **The plot heading wraps when a cursor readout appears**, which shrinks the canvas by a line, fires the resize
   observer, redraws and resends the scope settings (feeding problem 1 of Section 1). Fix: a reserved line for the
   readout, and `onResize` sending scope settings only when the scope's own width changes.
3. **The header has no wrap** except on the FRA page (`style.css` 91-96), so a long status with all indicators makes
   the title and links wrap word by word. Fix: `flex-wrap: wrap`.
4. **Snapshot names and their file links wrap on the Files page (checked in the render)**: names such as
   `snap-20261208-162038` break after the hyphen in the monospaced column. Fix: `white-space: nowrap` for the name
   cell.
5. **Prose in the monospaced font (checked in the render).** The rule of `interfaces.md` 9 gives the monospaced font to
   values, but `table.counters td` also covers message rows and text columns, so sentences such as "No demodulator is
   on: set one in the panel on the right", "No recordings in this folder", "Scope running" and "not set" appear in
   Cascadia Mono. Fix: limit the font to `td.num` and value classes, and keep message rows in the system font.
6. **Wide gaps in fixed-width boxes inside sentences (checked in the render)**, for example "Leq over      58.8 s" on
   the Meters page (6-digit box). Fix: narrower boxes for quantities that rarely grow.
7. **Device names are cut off** in the 150 px Input and Output selects, and endpoint names often differ only inside
   brackets (`style.css` 193; `app.js` 674). Fix: the full name in a tooltip or the summary.
8. **Lock-in plots with nothing to show** still draw a scale ("0.0000012" on an empty phasor diagram) and an empty
   statistics header.

## 5. Destructive or surprising actions without a warning

All five items are fixed; the rule is in `interfaces.md` Section 8.3. What was done for each item:

- **5.1:** Reset Leq and holds, Default panels and the trend's Clear ask first and name what is lost (Clear only while the trend holds values).
- **5.2:** Discard asks first, as Delete does.
- **5.3:** a new input device or mode asks first while the spectrum's average holds more than one FFT frame or the spectrogram has rows, naming which; the gateway reports "reopening the input" until the engine answers.
- **5.4:** the gate last applied is kept across runs, its edges taken relative to the impulse's peak.
- **5.5:** a WAV that does not exist yet is linked as "Export as WAV", with a tooltip saying that it is written into the data folder first; after a click the page shows the per cent written (from the file's growing length in the folder listing) and the seconds so far, until the listing shows the WAV complete.

The findings as they were made:

1. **Meters page:** Reset Leq and holds (which also wipes every panel's history line, including readings it does not
   reset), Default panels and the trend's Clear act at once (`meters.js` 541-575). Fix: ask first, naming what is lost.
2. **Files page:** Discard drops an unsaved snapshot without asking, beside Save, while Delete on disk asks
   (`files.js` 125-130).
3. **Main page:** changing the input device or mode reopens the input without asking and without a "reopening" note,
   restarting the average and the spectrogram (`app.js` 1125-1127); the output change asks.
4. **FRA page:** the impulse gate is reset to its defaults after every run (`fra.js` 178-186).
5. **Files page:** the WAV link runs a long export with no progress and writes a WAV into the data folder without
   saying so (`filesweb.py` 377-389).

## 6. Naming, units and consistency

All eight items are fixed. What was done for each item:

- **6.1:** the controller shows every phase in degrees, for the held quantity and the actuator, and converts to the engine's radians when it sends (`interfaces.md` 16.6). The gains carry their units, for example "FS peak per FS rms per s", and so do the limits and the slew limit; the labels follow the quantity and the actuator.
- **6.2:** the engine's tone 0 is "the tone generator" on every page and "tone 1" where a number is asked for; tones 2 to 4, played from the generator page since (`interfaces.md` 8.5), keep their numbers.
- **6.3:** the level's label follows the kind: "Peak level (dBFS)", "Peak level of each tone (dBFS)" for the multitone, and "RMS level (dBFS, a full-scale sine is 0)" for the noises.
- **6.4:** the FRA legend says "H1 estimator" and "H2 estimator" with their definitions as tooltips; the distortion plot names its traces THD, 2nd, 3rd and 4th harmonic, each in its trace's colour.
- **6.5:** the box says "Lock to a spectrum bin" on the main page and "Lock to a bin of the main page's spectrum" on the generator page, with a tooltip.
- **6.6:** the main page's buttons say what they act on (Hold plots, Stop scope, Single trace, Restart averaging, Stop averaging, Start tone, Start source 1); the FRA page says Save CSV and Save WAV, and its disconnection text is the one of the other pages.
- **6.7:** a demodulator keeps one colour wherever it is drawn, from its number; with X and Y shown, Y is dashed. The number in both tables is written in that colour as the key.
- **6.8:** the main page's Hold label follows the gateway's state at every message, and every held plot says "held" in the caution colour; on the Lock-in page Hold also freezes the statistics.

The findings as they were made:

1. **The controller mixes units:** the phase setpoint in degrees, its readout and limits in radians, gains without
   units, the amplitude limits in FS peak against an $R$ setpoint in FS rms, a slew limit "per s" of nothing
   (`lockin.html` 206-217). Fix: degrees throughout for phase, units on every field derived from the quantity and the
   actuator.
2. **The same tone has three names:** "Tone number 1" on the Lock-in page is tone 0, the main page calls it
   "Tone generator (tone 0)", the generator page "Tone".
3. **"Level (dBFS)"** is a peak level for waves and an rms level referred to a full-scale sine for noise, on the main
   page and the generator page, without saying which.
4. **"H2"** on the FRA page is both the $H_2$ estimator and the second harmonic; the distortion plot has no colour
   legend.
5. **"Lock to FFT bin"** follows the main page's spectrum length, not the generator page's own FFT length.
6. **Duplicate button names:** two "Run" buttons and five "Stop" buttons with different meanings on the main page;
   "Export CSV" on the FRA page against "Save CSV" elsewhere; different disconnection texts on different pages.
7. **Colours of a lock-in demodulator change** when another one is switched on (`lockin.js` 584-585), and the table has
   no colour key.
8. **Hold** freezes every main-page window but its label is read only once, nothing on the plots says "held", and on
   the Lock-in page Hold does not freeze the statistics that follow the chart.

## 7. Values cannot be copied

Fixed. The readouts of the main, generator, Lock-in and Meters pages go through `showIn` (`plot.js`, the same code in `lockin.js`): a readout with text selected in it is left alone until the selection goes, and otherwise only the text and attributes that changed are written, so that the elements stay. A meter panel moves only by its head. The finding as it was made:

The fixed-width boxes were made so that copied values carry no padding, but the readouts are rebuilt 5 to 10 times a
second (`app.js` 871-957; `lockin.js` 333-499; `meters.js` 253), so a selection disappears at once; on the Meters page
the whole panel is draggable, so a drag moves the panel instead of selecting. Fix: update only cells whose text
changed, pause an element while a selection lies in it, and make only the meter's head the drag handle.

## 8. Settings forgotten on reload

Fixed. The view-only controls listed below carry `data-persist`, and Close on a plot goes through its Show box's change event, so that the shared header stores it (`interfaces.md` 8.3, item 5). The finding as it was made:

View-only controls lack `data-persist` and return to their defaults on reload: the main page's frequency axis, vertical
range, bottom of the scale, octave bands and every spectrogram display setting; the generator's preview view settings;
the lock-in's strip quantity, X-Y persistence and fading. A plot closed with its Close button is not remembered either
(`app.js` 1086 changes `checked` without a change event).

## 9. Polish

All items are fixed. What was done:

- **Tooltips** on every control listed below.
- **ASCII numbers:** "-" in the option labels, "about" for the gate's resolution, "length not recorded" for a recording without a frame count; `toLocaleString` was already gone.
- **Fixed-width boxes** for "Input packets" and "measured ... Hz".
- **Small faults:** θ lines break at the ±180° wrap; the plot is headed "X-Y plot" with "Y up, X across"; each cross-spectrum list offers every channel but the other one's, and the gateway does not take one channel twice; the Measurements table has a row per reported harmonic, up to the Harmonics setting; the generator trigger offers tones 1 to 4; Escape anywhere on the generator page shuts the open dialog; the meters' buttons use the Segoe caption glyphs.
- **Trigger level decimals:** by the owner's decision they follow the vertical range (3 on ±1 FS up to 6 on ±0.001 FS, `interfaces.md` Section 9); a value set more finely keeps its own.
- **`interfaces.md`** has the `spectrum` row's `overlap`, `triggered` and `blackmanharris7`, the Meters page in Section 8.3, and the Input panel now has the rate line that Section 17.6 describes.

The findings as they were made:

- **Tooltips missing** on cryptic controls: Lock to FFT bin, Trigger with scope, Octave bands, Hysteresis, Holdoff, the
  shared offset field, Real part (preferred), the input modes, Hold, Set, Off, Auto phase, Restart, Harmonic, Lock
  limit, the gains, Full record and Fit gate.
- **Non-ASCII characters in numbers:** an en dash for missing values in the main page's measurement tables (`app.js`
  932-976), U+2212 in option labels such as "−200 dBFS", "≈" in the FRA gate message, `toLocaleString()` for the
  rate, and "?" for missing seconds on the Files page.
- **Fixed-width gaps:** the main page's "Input packets" and "measured … Hz" have no boxes.
- **The trigger level's three decimals** give only a few steps on the ±0.01 and ±0.001 FS ranges. This follows from the
  owner's rule; whether small ranges need more decimals is for the owner to decide.
- **Small faults:**
  - θ lines are drawn straight across the ±180° wrap.
  - "X against Y" reads as the reverse of its axes.
  - The cross-spectrum accepts the same channel twice.
  - The Measurements table shows only H2 to H5 whatever the number of harmonics.
  - The generator trigger's Tone list has a single option.
  - Escape closes a generator dialog only when focus is inside it.
  - The meters' gear and close glyphs are Unicode symbols, not the Segoe caption glyphs.
- **`interfaces.md` lags the pages:**
  - The `spectrum` row lacks `overlap`, `triggered` and `blackmanharris7`.
  - Section 8.3 lacks the Meters page.
  - Section 17.6 asks for a rate line on the Input panel, which does not exist.

## How the fixes were tested

The fixes of Sections 5 to 9 were tested in three steps, all passing, with the engine built from the same commit.

1. **The offline checks.** The eight page checks that run the pages' scripts in Node with stand-in elements (`page_logic_check.js`, `generator_page_check.js`, `meters_page_check.js`, `record_page_check.js`, `header_check.js`, `scale_controls_check.js`, `info_icons_check.js`, `lockin_history_check.js`) and the seven gateway checks without the engine (`files_check.py`, `recordings_check.py`, `gateway_actions_check.py`, `gateway_send_check.py`, `fra_outputs_check.py`, `delta_check.py`, `processing_checks.py`). They cover the confirmations of the Meters page and the input reopening, the decimals of the trigger level on each range, the harmonic rows, the page-wide Escape and the folder listing's complete WAV.
2. **The browser checks with the engine and the gateway.** `generator_render_check.py`, `page_render_check.py` (with a 1 kHz tone at -20 dBFS through the room), `lockin_page_render_check.py`, `meters_page_render_check.py` and `pages_header_check.py`, each in a headless Edge with a fresh profile and with no JavaScript error. Their screenshots were looked at: each lock-in demodulator keeps its colour in the table, the strip chart, the X-Y plot and the phasors, with Y dashed, and the meters show the caption glyphs.
3. **The interactions in a browser.** `usability_interactions_check.py`, written for these fixes, runs with the input only (nothing played). It checks, with 22 checks:
   - on the main page, that Hold names its state and the gateway takes it, and that a value selected in a readout stays selected, with its text, through two seconds of readouts, the readout going on in the same elements once the selection goes;
   - that the trigger level's step is 0.001, 0.00001 and 0.000001 on ±1, ±0.01 and ±0.001 FS;
   - that a new input mode during an average of 32 FFT frames asks first, naming them, and that a No leaves the input as it was;
   - that a scope closed with its Close button and a linear frequency axis stay across a reload;
   - on the generator page, the level label of each kind and Escape on the page;
   - on the Lock-in page, that Hold freezes the statistics for two seconds and Resume lets them go on, the colour key, and the controller's labels and bounds in degrees;
   - on the Meters page, that Reset asks first, the caption glyph font and the head-only dragging.

The "held" mark was looked at in its screenshot on the three plots of the main page. Not tested in a browser: Discard on the Files page, the WAV export's progress (only the listing's flag, offline), the FRA gate kept across runs, and the WAV's per cent written during a long export.

## What was found fine

The reviews also confirmed what works as intended:

- **Controls and colours:** the controls are the browser's own, and colours label only status, the accent and traces.
- **Numbers:** the fixed-width helpers give ASCII numbers without padding.
- **Folds:** the folded boxes follow `interfaces.md` 9.1.
- **Dialogs:** the generator's dialogs are non-modal and close with Escape and Close.
- **FRA page:** its form checks ranges and shows engine refusals in the error colour.
- **Deletion:** Delete on disk asks first.
- **Header:** its indicators and the Stop output reply behave as specified.
- **Lock-in page:** its statistics follow the strip chart's span, as the owner decided.
