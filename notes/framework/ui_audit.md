# Audit of the pages: status lines, messages, fonts

The user found the generator page's status line squeezing into the preview plot, a note of the FRA's on the generator
page, the FRA and the sweeper shown as running whenever the generators play, block texts clipped, and text too wide
for its boxes on Linux. The user's rule since then: a status message never makes another element move, unless the page
is really out of room; each kind of message has its own reserved line; a message appears only on the page it concerns
(memory of the decisions: `usability_review.md` and this file). One reader audited each page and the shared parts
against those rules and the earlier ones (terse pages with explanations behind information icons, non-modal dialogs,
names and units). The audits read the code; nothing was rendered, and the widths are estimates from average character
widths (Segoe UI about 6 px a character at 12 px, Noto Sans about 6.5 px). Each finding that has
been fixed, wholly or in part, ends with a line naming the commit and what is left; a finding without such a line is
open (the counts are in the section after the decisions).

## The user's decisions on the audit

1. **Order.** First the faults that give wrong results or act on the wrong run, then the shared rules (reserved message
   lines, the header, the fonts, number boxes), then page by page with those rules.
2. **The header.** Two permanent rows: row 1 the title, the links, the output icon and Stop output; row 2 reserved slots
   for the status, both clipping badges and the Stop reply. The status shows only warnings and errors (empty while all
   is well), and a page may add its own state there ("sweeping", "measuring"). This replaces usability review 4.3 (the
   header wrapping whole items).
3. **The fonts.** Ship Selawik (Microsoft, SIL Open Font License 1.1) after the Segoe fonts in the text stack, and a small
   icon font with the Segoe code points built from Microsoft's Fluent UI System Icons (MIT), after the Segoe icon fonts;
   Windows never loads either. Selawik's widths are measured before it is used.
4. **Replies and messages.** A page shows only refusals and warnings, never plain confirmations (as interfaces Section 8.3
   already says), under the panel that sent the request, and only on the page that sent it: the gateway tags each reply
   with its origin, and the frozen reference data that hold the texts are edited by hand.

## Where the fixes stand

The first status was read from the code on main at 4840a72 (nothing rendered), after the bug fixes and the reserved
message lines; each fix merged since adds its line to the finding, and the counts are taken again from those lines
(`scripts_archive/ui_fixes/mark_audit_fixes.py`). The audit has 288 findings; IMP-24 was never used. The rendered pass (REN-1 to REN-18) and the active pass (ACT-1 to ACT-12) at the end are counted apart; all thirty are fixed. The six still open
are kept as they are by the user's choice: SWP-20, CAL-26, MTR-24, GEN-7 and MAIN-15 (the names section) and SHR-12.

| Page | Fixed | Partly fixed | Open |
|---|---|---|---|
| Sweeps | 22 | 0 | 1 |
| Filters | 22 | 0 | 0 |
| Calibration | 25 | 0 | 1 |
| Meters | 27 | 0 | 1 |
| Files and Record | 30 | 0 | 0 |
| Lock-in | 35 | 0 | 0 |
| Generator | 24 | 0 | 1 |
| FRA | 20 | 0 | 0 |
| Impedance | 38 | 0 | 0 |
| Main | 19 | 0 | 1 |
| Shared parts | 20 | 0 | 1 |
| All | 282 | 0 | 6 |

## The header's status, on every page

Every page has `#status` right after its title, and it shows the gateway's status of the input stream:
`gw_core.cpp:370-375` sets "running" (or "running, with breaks in the input (see the counters)", or "input stream
<state>"), and each page writes it with no word of its own. The header therefore reads "FRA running" or "Sweeps
running" while no measurement runs, whenever the input stream runs. This is the fault the user reported for the FRA
and the sweeper; their own flags are right (`state.sweep.running`, `sweeper.cpp:1251`; `gen_fra_playing()`,
`generator.cpp:337`, true only while the FRA aligns or measures). Checked at the source.

Options, for the user to decide: (a) the gateway names the stream ("input stream running"; "input stream running, with
breaks (counters on Scope and spectrum)"); (b) the pages leave `#status` empty while the level is "ok" and show only
warnings and errors; (c) a page shows its own state ("sweeping" only while `state.sweep.running`, "measuring" only
while the FRA aligns or measures). The sweeps audit recommends (a) with (b). Checks that read `#status`:
`all_pages_render_check.py:91-92` (needs it non-empty), `lockin_page_render_check.py:73` (waits for "running"),
`sweeps_page_check.js` (its stand-in state at line 259).

## Sweeps page (sweeps.html, sweeps.js)

### Status, message and readout elements

| Element | Where | Written by | Room reserved? | What moves when it changes |
|---|---|---|---|---|
| `#status` | Header, after the h1 "Sweeps" | `sweeps.js:201-207`; "connecting to the gateway" at `sweeps.html:29` | No | The links shift; a long text wraps the header and moves all of `main` |
| `#sw-devices` | Setup panel, under its title | `sweeps.js:208-219` | No | 1 line ("Waiting for the audio streams.") to 2-3 lines of device names plus ", rates differ: ..."; the form below moves |
| `#sw-fstart-lab` | Form label | `sweeps.js:180-181` | No | "Upper tone, start (Hz)" wraps in Noto Sans; the rows below move |
| `#sw-stops-sum` | Summary of the stop rules | `sweeps.js:159-166` | No | Wraps to 2 lines as rules are ticked |
| `.units-warning` | Row under Units (`sweeps.js:706`) | `units.js:109-113` | No (shown or hidden) | Steps line, buttons, progress, messages |
| `#sw-steps` | Above Run | `sweeps.js:147-157` | No | Empty, 1 or 2 lines while typing; buttons, progress and messages move |
| `#sw-progress` | Under the buttons | `sweeps.js:199-200` | Yes | Nothing |
| `#sw-message` | Under the progress bar | `say()`, `sweeps.js:556-560` (called at 572, 593, 594, 633, 643) | No | 0 to 3 lines; `#sw-warning` jumps |
| `#sw-warning` | Last line of the setup panel | `sweeps.js:595-596` | No | The panel's height |
| `#sw-result-info` | Result bar above the plots | `sweeps.js:443-450` | No | Wraps to 1-3 lines, the count changes each step; the key and every plot move |
| `#sw-keys` | Under the result bar | `sweeps.js:425-442`, rebuilt at every `draw()` | One line (`min-height: 16px`) | A chip is added for each new inner sweep; when it wraps, the plots move mid-run |
| `#sw-p-*-cursor` | Plot heads | `sweeps.js:336, 349, 413-418` | Yes (one line, ellipsis) | Nothing; cut text has no title |
| Canvas messages | Centre of each plot | `sweeps.js:335, 348` | Not measured against the width | Long text is clipped at the canvas edges |
| `#sw-readings` | Right column | `sweeps.js:454-493` | No | That column only |

### Findings

- **SWP-1, the reported fault.** "Sweeps running" in the header is the input stream's status (above), not the
  sweeper's. The page's other uses of the sweeper's state are right: `header.js:104` (the output icon's tooltip names
  "sweep" while `state.sweep.running`), `sweeps.js:612-613`, `sweeps.js:29`. "(see the counters)" names counters that
  are on Scope and spectrum, not here.
  **Fixed** in 8ee957d. The status shows trouble only, and "sweeping" while the sweeper runs.
- **SWP-2.** The page's "measuring" state is latched by `state.sweep.running` (`sweeps.js:612-613`) and never released
  by it; after a gateway restart `onStatus` drops every status with an older run number (`sweeps.js:563`;
  `sweeper.cpp:1238` resets `run` to 0), so Run stays disabled and Cancel answers "No sweep is running." in red while
  the page looks busy, until a reload. Fix: take `state.sweep` as the authority (not running: take its phase and run;
  a lower run number: the gateway restarted). Checks: add both cases to `sweeps_page_check.js` (near 563-571).
  **Fixed** in 043a92b.
- **SWP-3.** The header's status has no fixed room (`style.css:128-134`). Fix, in the shared CSS:
  `header > #status { flex: 0 1 20em; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }`
  with the full text as its title.
  **Fixed** in 8ee957d.
- **SWP-4.** `#sw-devices` grows from one line to three and appends a second kind of message (", rates differ: output
  44100 Hz, input 48000 Hz"); while disconnected it repeats the header ("The gateway is not reachable."). Fix: one line
  with ellipsis and the names in the title; when the rates differ, only "Rates differ: output 44100 Hz, input 48000 Hz"
  in the caution colour; empty while the header says the gateway is unreachable. Checks: `sweeps_page_check.js:334`.
  **Fixed** in f6aa968, 29ebefb. The rate mismatch on the warning line; the device line empty while the gateway is
  unreachable.
- **SWP-5.** `#sw-steps` is empty when invalid and wraps when long ("100 levels × 20 frequencies: 2000 steps, about
  28.0 min" is wider than the 306 px column). Fix: `min-height: 16px`, one line with ellipsis and a title, "-" when
  invalid, or the shorter "2000 steps (100 × 20), about 28.0 min". Checks: `sweeps_page_check.js:335-336, 362-363`.
  **Fixed** in f6aa968.
- **SWP-6.** `#sw-message` and `#sw-warning` have no reserved room; long refusals ("Step 31 (0 dBFS at 1000 Hz) would put
  1.414 V rms on the output, above the limit of 1 V rms.") wrap to 2-3 lines and move the warning. Fix: a fixed two-line
  room each, clamped, with the full text as the title; possibly both directly under the buttons. Checks:
  `sweeps_page_check.js:353, 398, 404, 421-422`.
  **Fixed** in f6aa968, e0003d9. `#sw-warning` has two reserved lines too, empty when there is no warning, its text in
  the title.
- **SWP-7.** Plain confirmations repeat the progress ("Starting the sweep…", "Sweep of 31 steps started.", "Sweep
  started.", "Measured 1 steps." … "Sweep complete."; `sweeps.js:572, 593, 594, 643`, `sweeper.cpp:984, 1045, 1058, 1196,
  1290`), against interfaces Section 8.3; "Measured 1 steps." is also wrong. Fix: show only refusals, failures, warnings
  and end messages that add something; the count as "12 of 31 steps" in number boxes beside the progress bar, as the FRA
  page does (`fra.js:306-307`). The gateway's texts are frozen reference data (`sweep_calc.json` lines 1561, 1601, 1641,
  1967): the user's call.
  **Fixed** in d2eaf2d. Plain confirmations hidden, "Measured N steps." among them; cancels without colour, stop-rule
  ends as warnings.
- **SWP-8.** `#sw-result-info` ("Sweep 1 · tone · input 2, reference 1 (raw) · 62 of 62 steps · complete", about 435 px)
  wraps to 2-3 lines in the 662 px column beside the tools, and moves the key and the plots as the count grows. Fix:
  `flex: 1 1 0; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis` with a title, and
  `.sweep-tools { flex: none }`.
  **Fixed** in f6aa968.
- **SWP-9.** The colour key grows during a run (a chip per new inner sweep) and carries a warning ("12 steps not drawn:
  the axis did not rise"); it is rebuilt at every pointer move. Fix: build every chip at the start from the settings,
  give the note its own slot, rebuild the key only when it changes. Checks: `sweeps_page_check.js:447-448, 517-518`.
  **Fixed** in 2d8dad9. Every chip built from the settings at the start, the note in a slot of its own, the key
  rebuilt only when it changes.
- **SWP-10.** The stop rules' summary wraps to two lines ("Stop rules: clipping, THD+N > -20 dB, gain −3 dB, 1 V rms,
  0.1 W into 32 Ω") and uses U+2212 before a number (Section 9 asks for a hyphen-minus). Fix: one line with ellipsis and
  a title; "gain -3 dB".
  **Fixed** in f6aa968, 29ebefb. "gain -3 dB".
- **SWP-11.** The units' volume warning appears as a whole row and moves the steps line, buttons and messages. Fix: a
  reserved line, or a caution mark on the Units select with the text as its title.
  **Fixed** in 0432049. The warning has its own reserved line under the Units list.
- **SWP-12.** The canvas repeats the gateway's message in every plot (e.g. "The stimulus was refused at -60 dBFS, 1000
  Hz: …"), unmeasured, so it runs past the edges; the empty page says the same thing five times ("Run a sweep to display
  its curves.", "No sweep yet" three times, "None yet."). Fix: short fixed plot texts ("No points", "No reference
  input"), the gateway's text only in `#sw-message`, ellipsis by `measureText`. Checks: `sweeps_page_check.js:483, 499`.
  **Fixed** in 2d8dad9. Short fixed plot texts cut to fit; the gateway's text only in the message line.
- **SWP-13 (Linux).** 18 information icons (`&#xE946;` at `sweeps.html:53, 58, 72, 94, 103, 110, 116, 131, 150, 165,
  169, 173, 177, 181, 185, 189, 193, 199`) and the output icon (`&#xE74F;`, U+E767 from `header.js:80`) have no font on
  Linux. Shared fix (see the shared audit).
  **Fixed** in 31a6b95. The icons come from "SCM Icons" where the Segoe icon fonts are missing; not yet seen in a
  render on Linux.
- **SWP-14.** The Units select (145 px column) cuts its options ("Full scale (dBFS, FS)", "Sound pressure (dB SPL, Pa)")
  on Windows already, more in Noto Sans, and its title does not give the chosen option. Fix: a wider row or Units in the
  result bar; the option's text as the title.
  **Fixed** in 80e9c7c, a8cb38d. Every option fits the list's room since the shorter names ("Pascals (dB SPL, Pa)" for
  sound pressure; measured with ui_fixes/select_fit.py), and the selected text is its title.
- **SWP-15 (Linux).** `.sweep-tools` is `nowrap` and can exceed the result bar in Noto Sans; the labels "Upper tone,
  start (Hz)" and "Lower tone, start (Hz)" wrap in the 153 px label column. Fix: as SWP-8, and shorter labels ("Upper
  tone, from (Hz)"). Checks: `sweeps_page_check.js:385, 388`.
  **Fixed** in f6aa968, 29ebefb. The labels fit their column ("Upper tone, start (Hz)" 132.9 px of about 136 px); the
  proposed "from" is wider, so they stay.
- **SWP-16.** The cursor readout repeats the curve's name ("1 kHz · -38.0 dBFS, 1 kHz: -38.02 dBFS") and is cut without
  a title. Fix: leave out what the curve's name says; the full text as the title. Checks: `sweeps_page_check.js:558-559`.
  **Fixed** in f6aa968, 29ebefb.
- **SWP-17.** Stale messages: `#sw-warning` keeps "Other sources play on the stimulus outputs …" after the sweep; red
  field errors stay after the fields are corrected. Fix: clear the warning when the status leaves "measuring"; clear a
  field error once it no longer applies.
  **Fixed** in d9df225, 043a92b, 29ebefb. Field errors follow the fields and clear once fixed.
- **SWP-18.** Two counts disagree: the progress bar counts steps passed (skipped by stop rules included), the result line
  only steps measured ("40 of 62 steps · complete" under a full bar). Fix: one count ("40 measured, 22 skipped by stop
  rules").
  **Fixed** in 2d8dad9. "40 of 62 steps measured, 22 skipped by stop rules", agreeing with the progress bar.
- **SWP-19.** The stop rules and Units lie outside the disabled `#sw-settings` fieldset and stay editable during a sweep.
  Fix: disable them while measuring.
  **Fixed** in 2d8dad9. The stop rules and Units are held with the setup while a sweep runs.
- **SWP-20.** Curve colours repeat after six inner sweeps. Suggestion: a second cue (a point marker) per cycle; the
  user's call.
  **Open.** Kept as it is: the user's choice (names section).
- **SWP-21.** Names and units: "Start level (dBFS)" does not say peak (the FRA page says "Stimulus peak (dBFS)"; Section
  8.3); lower-case "tone", "raw", "input 2" in the result line; an en dash for missing values (Section 9 asks for "-");
  clipping named three ways; "ohm" from the gateway where the page writes "Ω"; the "other sources" warning worded unlike
  the FRA's; the device line's "No input stream running." unlike the FRA's.
  **Fixed** in f0de6d0, eea1406, 231b46a. "Start level, peak (dBFS)" and "Stop level, peak (dBFS)"; the result line
  capitalised; "clipping" only; "Ω" from the gateway; "-" for missing values; the device line as the FRA's; the
  warning of other signals worded as the FRA page's note ("Output 1 also plays the tone generator: the response
  contains it."), as are the FRA's and, with its own ending, the Impedance page's.
- **SWP-22.** Run stays enabled when the rates differ, and the gateway then refuses; the FRA page disables its Run then
  (`fra.js:255-258`). Fix: include the rate check.
  **Fixed** in d9df225.
- **SWP-23.** Smaller faults: a restored "Filtered" input stays selected while its option is disabled (`sweeps.js:220-221`);
  Save CSV during a sweep writes the partial points without saying so (`sweeps.js:198, 544-553`); one Escape closes both
  a pinned bubble and the Plots dialog. The Plots dialog is non-modal and closes by Close and Escape (rule met).
  **Fixed** in d9df225, 29ebefb. Save CSV's title says the points are partial while the sweep runs.

## Filters page (filters.html, filters.js)

### Status, message and readout elements

| Element | Where | Written by | Room reserved? | What moves when it changes |
|---|---|---|---|---|
| `#status` | Header, after the h1 | `filters.js:112-114, 157-160` | No | As on every page (above) |
| `#f-cursor` | Magnitude plot heading | `filters.js:376-384` | Yes (one line, ellipsis) | Nothing outside; its own parts shift as numbers change width; no title |
| `#f-applied` | Input filter panel | `filters.js:126` | No | 1 line ("Applied: no filter") to 3 lines; every panel below moves |
| `#f-engine` | Input filter panel | `filters.js:127-132` | No | Empty, 1 or 2 lines; every panel below moves |
| `#f-diff` | Channels and presets panel | `filters.js:142` (`hidden`) | No | About 2 lines appear and go; `#f-msg` and the Readouts panel jump |
| `#f-msg` | Under `#f-diff` | `filters.js:133-134` | No | 0 to 3 lines; the Readouts panel moves |
| `#f-readouts` | Readouts panel | `filters.js:358-374` | No | 1 to 10 rows, values wrap; a scrollbar can appear |
| `#f-preset` options | Preset select (150 px) | `filters.js:104` | Fixed width | Text cut, no title |

The page has no dialogs; Escape closes the information bubbles (rule 5 met).

### Findings

- **FLT-1.** `#f-applied` rewraps from 1 to 3 lines at every Apply, All off or channel change ("Applied: high-pass 20 Hz
  (Butterworth, order 4); low-pass 20 kHz (Butterworth, order 8)"), moving every panel below by 16 to 32 px. Fix: two
  fixed lines, one per side ("High-pass: 20 Hz, Butterworth, order 4"; "Low-pass: off"), each one line with ellipsis and
  a title; and `scrollbar-gutter: stable` on `aside` (shared CSS), so that a scrollbar appearing does not rewrap the
  column. Checks: `all_pages_render_check.py:81-83` needs the prefix "Applied: ".
  **Fixed** in b12d41c, e35f8c1. The line is a fixed two-line room; it is not split into one line per side.
- **FLT-2.** `#f-engine` changes twice after each Apply (empty, "Settling after the last change.", then "Running in the
  engine; the lock-in reads the unfiltered input.", two lines), repeating `#f-applied` and the page's bubble; the warning
  "Set for another sample rate: off until the gateway designs it again." is drawn in plain grey. Fix: one reserved line,
  empty in the steady state, "Settling" while settling, the other-rate text in the caution colour.
  **Fixed** in b12d41c, b8f9eca.
- **FLT-3.** `#f-diff` ("The settings differ from the applied filter: Apply starts every average again.") is toggled with
  `hidden`, so `#f-msg` and the Readouts jump by about 36 px. Fix: keep its room (`visibility`), one line "Not applied:
  press Apply" (as the lock-in's "not applied: press Set"), the rest behind an information icon. Plan Section 27.7
  decided the line states both facts; the user to confirm the change.
  **Fixed** in e0003d9. The line keeps its two lines of room (visibility); its wording is unchanged, the shorter one
  is the user's to confirm.
- **FLT-4.** `#f-msg` shows the plain confirmation "applied: high-pass … ; settles in 0.192 s" (three lines), the third
  copy of the summary, against interfaces Section 8.3. Fix: show only refusals and warnings, in a reserved two-line box.
  **Fixed** in b12d41c, d2eaf2d.
- **FLT-5.** The reply's colour is guessed from words (`/refused|must|cannot|no /`, `filters.js:134`): "no filter" (All
  off's reply) shows in the error colour, while real refusals ("the design is not stable", "more sections than the
  engine holds", "the Gaussian FIR needs a corner of at least 201 Hz at this rate (255 taps)", "input 1: the filter and
  the equaliser need more than 16 sections") show in grey; `genfilter.js:194` uses another regex for the same purpose.
  Fix in the page: with FLT-4, every shown reply is a refusal. Alternative in the gateway: prefix failures "refused: "
  as Section 8.3 does for the other replies (frozen `filter_messages.json` and `filter_check.cpp` part 5 would change).
  **Fixed** in d2eaf2d, b8f9eca. The gateway gives filter.level; the page colours by it.
- **FLT-6.** `filter.message` is one global value that is never cleared: the Calibration page's compensation makes this
  page say "applied: compensation, 3 biquads" though nothing was done here; switching it off leaves that text; a reload
  or a second window shows an old reply; a refusal stays after the settings are fixed. Fix in the page: show only the
  reply to this page's own Apply or All off, cleared at the next edit and at load. Alternative: the gateway answers the
  requesting page only.
  **Fixed** in d2eaf2d. Only this page's own replies, refusals only; the Calibration page's compensation reply stays
  on that page.
- **FLT-7.** `#f-engine` says "Running in the engine …" when only the Calibration page's equaliser is loaded (the slot's
  `set` flag), beside "Applied: no filter". Fix: take the state from `f.active` and the channel's settings; name the
  equaliser at most in the title of `#f-applied` (interfaces Section 22.2 keeps the page's analysis to the high-pass and
  low-pass).
  **Fixed** in d9df225.
- **FLT-8.** The readouts add and drop rows (the "Applied" block exists only after an Apply; "Being edited" duplicates it
  when nothing is edited; a problem collapses five rows into one red row of up to four lines), rewrap about ten times a
  second while a corner is dragged, use proportional digits against Section 9, and write "–" for a missing value. Fix:
  a fixed table with the columns "Applied" and "Being edited" and six rows (noise bandwidth, settling to 80 dB, gain at
  each corner, low-pass overshoot and rise time) in fixed formats, "-" where there is no value, and the edited settings'
  problem in a reserved two-line line under it (plan Section 27.7 puts the reason "in their place"; the user to
  confirm). Checks: `input_filter_end_to_end_check.py:207-208` needs "Noise bandwidth".
  **Fixed** in b8f9eca.
- **FLT-9.** The cursor readout's numbers change format and width as the pointer moves (`hz()` switches between "999.9
  Hz" and "1.234 kHz"), have no title when cut, say "edited" where the legend says "being edited", and sit in the
  Magnitude heading also while the Phase or Group delay plot is hovered, which can be scrolled out of view. Fix: Hz with
  one decimal (Section 9's rule for the spectrum cursor), fixed boxes for dB, degrees and delay, a title, "being edited".
  **Fixed** in b12d41c, b8f9eca.
- **FLT-10 (Linux).** The information icons (`filters.html:71, 83, 94`) and the output icon (`filters.html:40`) have no
  font on Linux. Shared fix.
  **Fixed** in 31a6b95. The icons come from "SCM Icons" where the Segoe icon fonts are missing; not yet seen in a
  render on Linux.
- **FLT-11.** The Impulse and Step plot headings carry explanations ("h[n] × fs in 1/s, against time; samples along the
  top"), `nowrap`, about 520 px in Noto Sans, so the plots column scrolls sideways in a window below about 880 px. Fix:
  the titles "Impulse response" and "Step response" with the captions behind information icons.
  **Fixed** in 80e9c7c.
- **FLT-12.** Fixed widths in the side column: the 150 px Preset select cuts its labels with no title; "Corner, −3 dB
  (Hz)" fills the 148 px label column and wraps when a scrollbar appears; "The same filter on every channel" takes two or
  three lines. Fix: the selected option as the select's title, `scrollbar-gutter: stable`, the short preset labels of
  FLT-13.
  **Fixed** in b12d41c, e35f8c1, b8f9eca.
- **FLT-13.** The preset labels carry explanations and start in lower case ("ac coupling at 1 Hz, first order (the corner
  of HP's analysers)", "ac coupling at 4.1 Hz, second order (like the APx515's)", "audio band, 20 Hz to 20 kHz
  (fourth- and eighth-order Butterworth)", `input_filter.cpp:1297-1302`). Fix: "AC coupling, 1 Hz", "AC coupling, 4.1
  Hz", "Audio band, 20 Hz to 20 kHz", with the reasons behind an information icon. The labels name two commercial
  instruments; whether they should appear in the interface is the user's call.
  **Fixed** in 4bb9a35. Short labels, the reasons behind an icon, no instrument named.
- **FLT-14.** An empty corner field is sent as `null`, and the gateway silently keeps its default (20 Hz or 20 kHz): the
  page draws and applies a corner the user did not type, against Section 8.3. Fix: check every enabled corner (empty,
  below 0.1 Hz, above 0.45 times the rate) and name it instead of sending.
  **Fixed** in 023bc77.
- **FLT-15.** Apply and All off do nothing without a word while the gateway is unreachable; other pages say "the gateway
  is not reachable; the last change was not sent" (`app.js:746`, `generator.js:67`, `lockin.js:426`). Fix: the same.
  **Fixed** in d9df225.
- **FLT-16.** The Preset select keeps naming a preset the settings no longer match (a corner drag, Revert, a channel
  change). Fix: one `edited()` helper that resets it on every path.
  **Fixed** in d9df225.
- **FLT-17.** "All off" acts at once unlike every other control, switches off only the selected channel despite its
  name, and leaves the form showing both sides on. Fix: "Switch off" (and "Switch off Input n"), with a title saying it
  acts now; or untick both sides and leave it to Apply. The user's call (plan Section 27.7).
  **Fixed** in 4bb9a35. "Switch off" ("Switch off input n"), titled "Acts at once".
- **FLT-18.** With a channel selected, `#f-applied` says "Applied: different on each channel" while the readouts show
  that channel's filter. Fix: "Input n: …".
  **Fixed** in 80e9c7c. "Input n: …" with a channel chosen.
- **FLT-19.** The high-pass's type descriptions describe a low-pass step ("16 % at order 8"); the Gaussian FIR's order
  select is disabled but keeps a number (Section 9.1 hides unused fields; hiding moves the corner row, by the user's own
  action). Fix: descriptions per side; hiding or keeping the order is the user's call.
  **Fixed** in a8cb38d. Each side has its own descriptions (a high-pass step undershoots: 35 % at order 4 for the
  Butterworth, 29 % for the Bessel); the Gaussian FIR's Order row is hidden.
- **FLT-20.** The group delay's unit reads "log10 of the delay in s" while its ticks read "1 ms", "100 µs". Fix: no unit,
  or "s, log scale".
  **Fixed** in 80e9c7c. "s, log scale".
- **FLT-21.** `#status`, `#f-applied`, `#f-engine` and `#f-msg` are rewritten at every state message, so a selection in
  them is lost (usability review 7). Fix: `setText`.
  **Fixed** in b12d41c, 8ee957d. The status line is written only when its text, colour or title changes.
- **FLT-22 (header).** `#status` changes width and says "(see the counters)" about counters not on this page; a filter
  request the gateway did not understand is reported in the header's `.stop-message` on every page (usability review
  2.8 decided that; it conflicts with the rule that a message belongs to its page).
  **Fixed** in 8ee957d, d2eaf2d. The status has its room and no "(see the counters)"; a request the gateway could not
  read is answered under the sending page's panel, no more in the header (SHR-6).

No offline check covers `filters.js` (`page_logic_check.js` has no Filters section); the checks that read the page are
`all_pages_render_check.py:81-83`, `input_filter_end_to_end_check.py:207-213`, `info_icons_check.js`,
`header_check.js:88`, `pages_header_check.py:21`. Gateway text changes (FLT-5, FLT-6, FLT-13) need
`gateway/checks/filter_check.cpp` part 5 and the frozen `filter_messages.json`.

## Calibration page (calibration.html, calibration.js; replies from gateway/src/calibration.cpp)

The page does not load `units.js`. Decisions that bind it: interfaces Sections 8.3, 9, 9.1.3, 9.3, 22.4-22.5, 26.3 and
plan Section 37 (the volume warning kept on Linux).

### Status, message and readout elements

| Element | Where | Written by | Room reserved? | What moves when it changes |
|---|---|---|---|---|
| `#status` | Header | `calibration.js:135-141` | No | As on every page |
| `#cal-out-k-<c>` | Outputs table, last column | `calibration.js:157-162` | No (auto width, `nowrap`) | The table widens ("–" to "1.50000 V/FS, full scale +0.51 dBV") |
| `#cal-in-read-<c>` | Inputs table, column 3 | `calibration.js:85, 168-170` | No | At the first Read, the eight columns to its right move about 130 px; the table outgrows the plots column |
| `#cal-in-k-<c>` | Inputs table, column 6 | `calibration.js:166-167` | No | At the first Set K, columns 7-11 move about 165 px |
| `#cal-in-spl-<c>` | Inputs table, last column | `calibration.js:171-172` | No | The table widens |
| `#cal-curve-<c>` | Curves table, column 2 | `calibration.js:106, 174-181` | No (a title only) | Loading or removing a curve moves the controls to its right about 230 px |
| `#cal-plot-info` | Plot heading | `calibration.js:213, 247` | Partly (one line, no ellipsis) | Runs past the panel edge with many inputs |
| `#cal-volume` | "Windows volume" panel | `calibration.js:193-200` | No | 1 line to about 4 when the warning is appended; Compensation and `#cal-message` jump, up to once a second |
| `#cal-comp-info` | Compensation panel | `calibration.js:188-192` | No | `#cal-message` moves down at the first state |
| `#cal-message` | Last item of the side column | `calibration.js:201-202`; `calibration.cpp:1984-1988, 1622` | No | Nothing (last); wraps to 2-4 lines far from the tables where the actions are |
| `#cal-files` | File panel | `calibration.js:149-156` | `min-width: 10em` only | A long name widens it past the column; Load and Delete wrap |

### Findings

- **CAL-1.** The Inputs table's readouts push the columns to their right: after Read the DMM field the user is about to
  type into jumps about 130 px ("–" becomes "-12.500 dBFS, 0.167800 FS rms"), after Set K the calibrator and
  sensitivity fields jump about 165 px; the table grows from about 890 px to 1190 px against about 924 px of column at
  1280 px, so a scrollbar appears and the last column leaves the view; in Noto Sans the empty table already overflows.
  The readouts are proportional text against Section 9. Fix: split the table as Section 22.5 specifies (Inputs: Read,
  Reading, DMM, Set K, Factor; a "Sound pressure" panel: calibrator, sensitivity, full-scale sine); each readout in a
  fixed box with the rest in the cell's title; headers allowed to wrap. Checks: `calibration_page_check.js:169-174,
  215-220`; `all_pages_render_check.py:84-87`.
  **Fixed** in b12d41c, b8f9eca. A Sound pressure panel of its own; fixed readout cells.
- **CAL-2.** The Curves table's summary ("none" to "loopback, 20–20k Hz, 6 biquads, ±0.050 dB") moves the file chooser,
  rule, boost limit, Apply and Remove about 230 px, just when the user reaches for Apply; the table then overflows. Fix:
  a fixed-width curve cell with ellipsis (it has a title), a shorter summary, and a "From file…" button in place of the
  native chooser. Checks: `calibration_page_check.js:175-180`; no check loads a curve file.
  **Fixed** in b12d41c, b8f9eca.
- **CAL-3.** The volume warning is appended into the volume line ("Input: +16.25 dB; Output: -11.56 dB, muted. Windows'
  volume differs from the calibration's: input +16.25 dB (calibrated at +0.00 dB); …"), four lines that come and go up
  to once a second, repeating the values. Fix: two fixed lines, the present volume, and "Calibrated at: input +0.00 dB;
  output -11.56 dB, muted" always shown (Section 22.5) and in the caution colour when they differ. Checks:
  `calibration_page_check.js:185-187, 271`.
  **Fixed** in b12d41c, 8bf6301, b8f9eca.
- **CAL-4 (Linux).** Visible text names Windows ("Windows volume", "Windows' volume and mute of each stream…", and the
  gateway's "Windows' volume differs from the calibration's: ", `calibration.cpp:1801`, also shown on every page through
  `units.js:112, 175`), while on Linux the volume is ALSA's mixer or PipeWire's. Fix: "Volume settings"; "The system
  volume differs from the calibration's: …", or the wording per system. Checks: `gateway/checks/calibration_check.cpp:503`
  and stand-in texts in several page checks.
  **Fixed** in 8bf6301.
- **CAL-5 (Linux).** Seven information icons (`calibration.html:45, 52, 59, 66, 72, 103, 107`) and the output icon have no
  font on Linux. Shared fix.
  **Fixed** in 31a6b95. The icons come from "SCM Icons" where the Segoe icon fonts are missing; not yet seen in a
  render on Linux.
- **CAL-6.** Fixed widths: the placeholder "DMM, calibrator, microphone" is cut in its 150 px field (also in Segoe UI);
  the Compensation row breaks onto three lines (the tolerance field has the default width); `#cal-files` grows with the
  longest name, and its rule is in `style.css` twice (650, 652). Fix: full width or a shorter placeholder;
  `#cal-comp-tol { width: 6em }`; `#cal-files { max-width: 100%; flex: 1 1 0 }` with the name as its title.
  **Fixed** in e35f8c1, d9df225, b8f9eca.
- **CAL-7.** Every reply goes to one line at the bottom of the side column, outside any panel, including plain
  confirmations that repeat a table cell ("output 1: K = 1.5 V/FS", "tone set", "saved bench", "settings kept (save to
  write the file)" sent at every frequency change) and long explanations ("…; its Sens Factor is kept but not used (it
  holds for its own USB microphone's input volume)"), against Section 8.3 (the reply under the panel that caused it, no
  plain confirmations). Fix: the gateway names the action and channel of each reply; the page puts it in a reserved
  line under that panel and shows only refusals and warnings.
  **Fixed** in b12d41c, d2eaf2d, dad3e8f. A reply per panel on a reserved line under it, by the gateway's level; no
  line at the bottom of the side column.
- **CAL-8.** Warnings show in the confirmation grey: "held at the level limit", "the sweep on the Sweeps page is using
  the tone" (returned as a success though interfaces Section 26.3 says the tone is refused then), "; the input clipped",
  the rate-change design failures, ", clipped" in the reading cell. Fix: the sweep case refused; a level with each reply
  (or the page's classification as `app.js:811-818`); "clipped" in the error colour.
  **Fixed** in 8bf6301, dad3e8f. Warnings in the caution colour by the gateway's level; ", clipped" in the caution
  colour.
- **CAL-9.** The compensation line repeats the tick box ("Off.") and can be wrong ("On, but no input has a curve." while
  an input has a curve whose equaliser did not load); "Loaded on input 1, 2." Fix: a reserved line, empty while off,
  "Loaded on inputs 1 and 2", and "Input 2: curve, no equaliser loaded" in the caution colour with the reason as title.
  **Fixed** in b12d41c, b8f9eca.
- **CAL-10.** The plot's legend ("input 1, input 2" in grey) is not a colour key though the traces use the channel colours
  (usability review 6.4 and 6.7). Fix: coloured keys as on the other pages, one line.
  **Fixed** in 80e9c7c. Coloured keys on one line; "input n" kept lower-case for the end-to-end check.
- **CAL-11.** "Tone on" and "Off" are two buttons that undo each other (the main page uses one, "Start tone"/"Stop tone",
  Section 9.1.3); no row shows whether the tone plays there; "Tone on" takes over the generator's tone 1 silently; "Off"
  on any row stops tone 1 wherever it plays and moves its output to that row (the page sends `channels` with Off). Fix:
  one button per row from `state.tone`, the played level in its title, a question before moving tone 1, Off sent
  without `channels`.
  **Fixed** in b8f9eca, 4bb9a35. One Start tone or Stop tone per output, a question before tone 1 moves, Stop without
  moving its outputs.
- **CAL-12.** Each input row has "Set K", "Set" and "Set", and "Apply" is in two panels. Fix: "Set from calibrator",
  "Set from sensitivity" (or headers of the split table that say it).
  **Fixed** in 4bb9a35. Moot: Sound pressure is a panel of its own whose columns name each Set.
- **CAL-13.** Internal names and characters: an en dash for missing values (Section 9 asks for "-"); the curve kinds "mic",
  "csv", "loopback" as keys; "20–20k Hz"; "full scale +0.51 dBV" beside a column "Full-scale sine"; any file name with
  "mic" in it labelled a microphone file.
  **Fixed** in 80e9c7c, b8f9eca. A "Full-scale sine" column.
- **CAL-14.** "Export CSV:" where the other pages say "Save CSV" (usability review 6.6); the import row has no label; "sound
  pressure" and "Sound-pressure offsets" name one thing two ways; the curves' CSV the gateway serves has no link.
  **Fixed** in 80e9c7c, b8f9eca. "Sound pressure (dB SPL)"; a Save CSV per curve.
- **CAL-15.** A compensation, curve or file action rewrites the Filters page's reply to "applied: …" (`calibration.cpp:833-835`
  through `input_filter.cpp:1039`). Fix: reload the filters without touching their message.
  **Fixed** in dad3e8f. The calibration's reloads leave the Filters page's reply and its tag alone.
- **CAL-16, a wrong result.** Output "Set K" uses the level typed in the field, not the level that played
  (`calibration.js:70-71` sends `a_fs = 10^(typed/20)`): the engine holds a tone at its level limit, -6 dBFS by default
  (`engine_main.cpp:189`), so a tone typed at -3 dBFS plays at -6 dBFS, the warning shows grey at the far end of the
  page, and K_out comes out 3 dB, a factor of 1.41, too small with no notice; the same if the field is edited after
  Tone on; an empty field becomes 0 dBFS. Checked at the source. Fix: use the tone's applied level when it plays on that
  output (or let the gateway take it), refuse when the tone does not play there, show the held level in the row.
  **Fixed** in 8bf6301. The held level is not shown in the row.
- **CAL-17, a wrong result.** Input "Set K" and the calibrator's "Set" use the last reading of any input
  (`calibration.cpp:1282-1284, 1307-1309`, no test of the reading's input): read input 1, type a DMM value in input 2's
  row, and input 2's K is computed from input 1's reading. Checked at the source. Fix: refuse with "read input 2 first",
  or send the reading only when it is that input's.
  **Fixed** in 8bf6301.
- **CAL-18, lost input.** Typed text is replaced by the next state message before it is sent (`calibration.js:146-148,
  183-185, 189-190`; a state at least once a second): a name typed then left reverts, and Save writes under the old name,
  overwriting that file; a note or instrument list is lost; a rule chosen then left reverts and Apply sends the old one.
  Fix: a per-field "changed, not sent" flag (Section 8.3), with a reserved "not applied: press Save/Apply" line as on the
  lock-in page.
  **Fixed** in 8bf6301. There is no "not applied" line.
- **CAL-19.** Fields are not checked before sending (an empty or zero frequency silently becomes 1000 Hz; min and max not
  enforced), and the refusals name JSON keys ("refused: output, v_dmm and a_fs required", "refused: dbfs", "refused:
  negative shift count"). Fix: check on the page and say what is wrong next to the button in the labels' words.
  **Fixed** in 8bf6301, dad3e8f, b8f9eca.
- **CAL-20.** A reply never clears: one from hours ago shows as current when the page is opened. Fix: show only replies to
  this page's own requests since it opened.
  **Fixed** in d2eaf2d. A page shows only the replies to its own requests since it connected.
- **CAL-21.** While disconnected, clicks are dropped without a word. Fix: "the gateway is not reachable; the last change
  was not sent", as the other pages.
  **Fixed** in 8bf6301, d9df225.
- **CAL-22.** Values are rewritten at every state, so a selected factor cannot be copied (usability review 7). Fix:
  `setText`/`showIn`.
  **Fixed** in 80e9c7c.
- **CAL-23 (Linux).** "No streams." shows when the streams are open but their volume is unreadable (a card element without
  dB, interfaces Section 27.4); PipeWire's slider at zero shows "-360.00 dB". Fix: "not readable" per stream, "slider
  at 0" below about -120 dB.
  **Fixed** in 80e9c7c.
- **CAL-24.** New, Load and Remove throw unsaved work away without asking; nothing shows unsaved changes; Delete's question
  does not say the file is removed; Load and Delete do nothing silently with an empty list. Fix: an unsaved flag in the
  state, a question only then, Load and Delete disabled with no files.
  **Fixed** in b8f9eca. An unsaved flag from the gateway; questions only then.
- **CAL-25.** Without a stream the tables show only headers; the devices a calibration was made with are never shown, so
  a factor from one interface is applied to another without a word. Fix: a "No input stream." row; "Made with: <input>,
  <output>, 48 kHz" in the file panel.
  **Fixed** in b8f9eca.
- **CAL-26.** Two bubbles cite the plan ("(plan, Eq. 77)", "(plan, Eq. 79)"). The user's call.
  **Open.** Kept as it is: the user's choice (names section).

Rule 5: no dialogs; Escape closes the bubbles; Delete's `confirm()` is the decided cross-page pattern. Units: every
field and readout has its unit.

## Meters page (meters.html, meters.js)

The toolbar is one wrapping flex row of about 20 items, about 2000 px wide by estimate, so it fills two rows at 1280
and 1600 px; every status span inside it or at its end moves the row's break point and can add a row, which moves the
harmonic table, the panel grid and the trend. No check measures the page's layout. The panel numbers hold still (fixed
boxes by unit, "-" in the same box, the SI prefix does not change the box); panel titles truncate with a title; the
page has no `<dialog>`.

Proposed common fix for MTR-1 to MTR-5: a status strip under the toolbar, inside the toolbar panel, two lines of 16 px
in a three-column grid, each kind of message in its own cell with ellipsis and the full text as title (`#mt-info`,
`#mt-msg`, `#mt-harm-msg`, the units warning moved into its slot, the snapshot reply). Usability review 2.4 keeps the
meters' refusals in the toolbar; this keeps them there.

- **MTR-1.** `#mt-info` ("2 input channels; interval 100 ms; Leq over 12.3 s") gains "; a channel reached full scale" or
  "; a break in the data" for one interval and loses it at the next, so the toolbar can rewrap at the interval rate
  during intermittent clipping; the stale text replaces it at another width; the clipping note duplicates the header's
  badge. Fix: its strip cell; drop the clipping note; the break in its own cell held 5 s. Checks:
  `meters_page_check.js:344-345, 442-445`; `all_pages_render_check.py:75-77`; a layout check to add to
  `meters_page_render_check.py`.
  **Fixed** in 4840a72, 3e4dfe2. A strip of fixed cells; the break held 5 s; the clipping is the header's badge.
- **MTR-2.** `#mt-msg` shows "Leq and holds started again" after every Reset, a plain confirmation (Section 8.3) that the
  gateway clears only on a successful interval change; "interval refused: no meters" stays red after a new engine
  brings meters back. Fix: show only refusals; clear the "no meters" refusal when meters arrive.
  **Fixed** in d2eaf2d. "Leq and holds started again" hidden; "no meters" goes when meters arrive.
- **MTR-3.** The Snapshot reply ("Took snap-… (fra, fra_gated, fra_impulse, lockin, meters, …), saved to <path>.") lists
  every trace key and the path, wraps onto one to three toolbar lines and never clears (`save.js:9-21`). Fix: a strip
  cell with ellipsis, the title set, an ok reply cleared after 5 s as Stop output's.
  **Fixed** in 4840a72, 3e4dfe2. One line with the full answer as title, "Took snap-…." visible.
- **MTR-4.** "harmonics refused: no meters" grows in the middle of the toolbar and pushes what follows; one engine reply
  shows a command code ("harmonics refused: meters are off (code 80)"). Fix: a strip cell or a fixed slot.
  **Fixed** in 4840a72, 3e4dfe2. The gateway drops the command code.
- **MTR-5.** The units warning ("Windows' volume differs from the calibration's: …", over 100 characters) is inserted as
  a flex item right after the Units list (`units.js:123-127`) and reflows the toolbar. Interfaces Section 22.6 puts it
  "beside the choice": a fixed slot there with ellipsis keeps that.
  **Fixed** in 0432049. The warning is a cell of the status strip under the toolbar, cut with ellipsis, its text in
  the title.
- **MTR-6.** The units warning reports the output's volume on an input-only page ("… output -10.00 dB (calibrated at
  -6.00 dB)"; `volume_ok` combines both). Fix: the gateway sends the input and output parts apart; `units.js` shows only
  the kinds attached.
  **Fixed** in 8bf6301.
- **MTR-7.** The Units list widens by about 40 px when a calibration adds "Sound pressure (dB SPL, Pa)". Fix: a fixed
  width in em.
  **Fixed** in 4840a72, 3e4dfe2. 15 em.
- **MTR-8.** Labels and their lists ("Add", "Update every", "Units") and the Reset button and its information icon are
  separate flex items and can be split across rows. Fix: wrap each pair in an inline-flex span, as `.harm-tools`.
  **Fixed** in 4840a72, 3e4dfe2.
- **MTR-9.** A panel's value and unit spill past the panel: "Ch 1 · Peak frequency" needs about 222 px against 196 px of
  content when the main page's average is held (" held" is appended to the unit), also 4 decimals in dBFS, "mPa"/"µPa"
  at 4 decimals, dB SPL at 2 decimals on Linux. Fix: "held" in a reserved slot in the panel's head; the number fitted
  to the panel by a container query. Checks: `meters_page_check.js:553-558, 630-631`; an overflow check to add.
  **Fixed** in 3e4dfe2. "held" in its own slot; the number fitted to the panel's width.
- **MTR-10.** A trend message ("The plot has two axes, in dBFS and Hz; remove the traces of one first.", about 400 px)
  wraps the tools row and the canvas loses about 28 px; "Saved meters-trend-….csv." is a plain confirmation that never
  clears. Fix: its own fixed line; no "Saved" (or cleared after 5 s).
  **Fixed** in 4840a72, 3e4dfe2.
- **MTR-11.** A chip whose unit has no axis reads "Ch 1 · Peak frequency (Hz; not drawn, the plot has two axes)" and
  wraps the chip list to a second row, shrinking the plot. Fix: a disabled-colour chip with the reason as its title; a
  reserved list height.
  **Fixed** in 3e4dfe2.
- **MTR-12.** The right axis's unit overlaps its top tick label by 3 to 4 px ("dBFS" next to "-20.0"). Fix: draw it with
  the bottom baseline above the plot, as the left unit.
  **Fixed** in 4840a72.
- **MTR-13.** Long tick labels are cut by the fixed 60 px margins ("1000.005" on a peak-frequency axis). Fix: margins
  from the measured labels.
  **Fixed** in 3e4dfe2.
- **MTR-14.** The trend does not say when its data stopped, though Section 8.3 says the plots say "no data since …" and
  `Plot.stale` exists. Fix: draw it.
  **Fixed** in d9df225.
- **MTR-15.** The harmonic table keeps the last readings as live when the data stop, and says "no reading (tone 1 off or
  changing)" when the engine's harmonic meters are off, contradicting the toolbar's refusal. Fix: "-" cells while stale;
  "off in the engine" when off.
  **Fixed** in d9df225.
- **MTR-16.** The harmonic table's height jumps between a one-row message and a header plus a row per channel; the headers
  "2nd", "3rd", "4th", "5th (dBc)" give the unit on the last only. Fix: always header plus rows with the message in the
  rows; the unit on each or over the four.
  **Fixed** in d9df225, 3e4dfe2.
- **MTR-17 (Linux).** Missing icon glyphs: the two information icons, each panel's Settings (`&#xE713;`) and Close
  (`&#xE8BB;`), which become identical boxes, each chip's Remove, the output icon. The Segoe caption glyphs for the meters
  were decided (usability review 9): keep them on Windows, fall back elsewhere.
  `usability_interactions_check.py:229-230` passes on Linux despite the missing glyph (it tests only the font family name).
  **Fixed** in 31a6b95. The icons come from "SCM Icons" where the Segoe icon fonts are missing; not yet seen in a
  render on Linux.
- **MTR-18.** The Units choice has no information icon here, unlike the main, generator, lock-in, FRA and sweeps pages.
  **Fixed** in 80e9c7c.
- **MTR-19.** The info line repeats the channel and interval lists ("2 input channels; interval 100 ms", and "1000 ms"
  where the list says "1 s"); only the Leq duration is new. Fix: "Leq and Max (Fast) over 12.3 s".
  **Fixed** in 3e4dfe2. "Leq and Max (Fast) over 12.3 s".
- **MTR-20.** A Reset while the gateway is unreachable is lost, yet every history line is cleared (also when the gateway
  refuses it); other pages say the change was not sent. Fix: as they do; clear the lines only when sent.
  **Fixed** in d9df225.
- **MTR-21.** Before the first meters message the page says nothing (the stale clock starts at 0). Fix: start it at connect.
  **Fixed** in 80e9c7c.
- **MTR-22.** The Reset question names "the max and min holds", which the page does not show (it shows "Peak hold" and
  "Max (Fast)").
  **Fixed** in 80e9c7c.
- **MTR-23.** The trend's Clear question says "Save CSV keeps the values first" while the closer toolbar Save CSV saves
  only the newest interval. Fix: "the trend's Save CSV".
  **Fixed** in 80e9c7c.
- **MTR-24.** The three questions use the modal `confirm()`, which freezes the panels and the trend while open and stamps
  the queued messages at one time (a vertical cluster in the trend). Asking first was decided (usability review 5.1); a
  non-modal question is for the user to decide, for every page.
  **Open.** Kept as it is: the user's choice (names section).
- **MTR-25 (header).** `#status` changes width; `.stop-message` shows other pages' bad requests (usability review 2.8).
  **Fixed** in 8ee957d, d2eaf2d. The status has its room; another page's bad request is no more in the Stop reply's
  slot (SHR-6).
- **MTR-26.** `#mt-info` is rewritten with `innerHTML` ten times a second, so its Leq seconds cannot be copied. Fix: `showIn`.
  **Fixed** in 4840a72.
- **MTR-27.** The trend tools' lists for a sound level read bare "A" and "Fast" (the panel settings label them "Weighting"
  and "Time"); the panel's "Digits" sets decimals.
  **Fixed** in 3e4dfe2.
- **MTR-28.** Readings from the main page (peak frequency, THD, THD+N, SNR, crossing frequency) show "-" with no reason.
  Fix: the reason as the number's title.
  **Fixed** in 80e9c7c.

## Files page and the Record panel (files.html, files.js, record.js)

Only `files.html` loads `record.js` (its finished-recordings list is hidden here but rebuilt every second). Decided and
kept: names in the folder tables never broken (usability review 4.4), Discard and Delete ask first (5.2), the WAV link
while it does not exist (5.5), sizes in MB with one decimal and the running values in fixed boxes (interfaces Section 9).

- **FIL-1.** `#rec-msg` has no room of its own: "Starting rec-… (process 4242)." becomes "Recording rec-… (process 4242)
  to C:\Users\<user>\soundcard-recordings." (2-3 lines), refusals take four ("rec-x would need about 2.00 GB with its
  export, and the folder's disk has 1.50 GB free. …"), and each change moves the running list, the Snapshots panel and
  the CSV panel by 16 to 64 px. Fix: two reserved lines, clamped, the full text as title.
  **Fixed** in b12d41c.
- **FIL-2.** The start/stop replies and the automatic exports share one slot: two parallel exports replace each other's
  lines, so "Export of rec-…_input.json failed: …" can be overwritten within milliseconds by "Wrote rec-…_output.wav …";
  the text names the sidecar `.json`. Fix: the gateway keeps the export replies apart (`record.export_message`, its own
  reserved line); an export error stays until the next action.
  **Fixed** in 023bc77.
- **FIL-3.** `#rec-est` (empty, then 2-5 lines, rewritten every second, a live free-space number outside a box) sits above
  Record, so the button moves. Fix: two fixed lines, "Size: 1.00 GB, 43 min 3 s (387 kB/s)" and "Free: 120.00 GB, about
  86.1 h" (or, in the caution colour, "Does not fit: needs 2.00 GB with the HDF5 file, 1.50 GB free"), the rules behind
  an information icon. Checks: `record_page_check.js:116, 122, 126`.
  **Fixed** in b12d41c, b8f9eca. "Size: …" and "Free: …" on two fixed lines, numbers in boxes, the rules in the
  panel's bubble.
- **FIL-4.** `#rec-sum` grows at load ("…, to C:\Users\<user>\soundcard-recordings", the gateway always sends the folder)
  and with each setting, up to four lines; the folder repeats the Data folder heading. Fix: name the folder only when it
  differs from the default; one line with ellipsis and title.
  **Fixed** in b12d41c, b8f9eca.
- **FIL-5.** The snapshot reply lists every trace key and the full path (4-5 lines) and pushes the list about 80 px at
  every press. Fix: two reserved lines; the gateway's text "Took snap-… (11 results), saved." (frozen
  `files_snapshots.json` would change).
  **Fixed** in b12d41c, b8f9eca. "Took NAME (N results), saved."
- **FIL-6.** `#files-msg` and the WAV progress ("Exporting rec-… to WAV in the data folder: 17 s so far; the download
  starts when the export is done.") appear above the Recordings heading and move both tables under the pointer, inside
  the scrolling panel. Fix: the progress in the row in place of the link (fixed boxes); one reserved line for the
  folder's replies; heading and line kept out of the scroll.
  **Fixed** in b12d41c, b8f9eca. The progress in its recording's row.
- **FIL-7.** Table columns change width as a running recording's size gains a digit, and when its " recording" mark or the
  Delete button comes or goes. Fix: fixed Size and action columns; no mark (the Streams cell says "recording"); a
  disabled Delete with the title "Stop the recording first".
  **Fixed** in 80e9c7c. Fixed Size and action columns; a running recording keeps a disabled Delete titled "Stop the
  recording first".
- **FIL-8.** Snapshot rows carry a second line of internal keys and shrink after Save (two buttons give way to "saved").
  Fix: "11 results" with the names in the title; a fixed row height.
  **Fixed** in b8f9eca.
- **FIL-9.** `#dir` (the folder path) has no ellipsis or title and pushes Refresh past the panel edge (sooner in Noto Sans).
  **Fixed** in b12d41c.
- **FIL-10.** Delete in the right-hand tables answers in the Snapshots panel on the left. Fix: the gateway sends the
  folder's replies apart; the page shows them on `#files-msg`'s line. Checks: `files_live_check.py:583-595`.
  **Fixed** in e2dc060. The folder's replies travel in files.folder_message and show on #files-msg beside the tables.
- **FIL-11.** A Snapshot failure on another page ("Nothing to take: no trace has arrived yet.") shows in red here too.
  **Fixed** in d2eaf2d.
- **FIL-12.** Plain confirmations stay for hours ("Recording … to …", "Asked recorder 4242 to stop.", "Saved 3 snapshots.",
  "Discarded.", "Deleted snapshot …"). Fix: errors until the next action, ok replies hidden after 5 s; the name field
  cleared from the state, not from the text "Starting NAME ".
  **Fixed** in d2eaf2d, e2dc060. Plain confirmations hidden; the name field cleared once the state shows the recording
  started.
- **FIL-13.** Explanations in options and labels ("Nothing more (32-bit float samples and sidecar)", "WAV, 32-bit float
  (RF64 past 4 GB)", "HDF5 (samples, block records, sidecar)", "Name (empty: date and time)"), cut in the 150 px column
  with no title, and no information icon on the panel. Fix: "Nothing more", "WAV", "HDF5", "Name" with a placeholder, a
  title per select, an icon for the panel.
  **Fixed** in 80e9c7c, b8f9eca. "Nothing more", "WAV", "HDF5", "Name" with a placeholder; the rest in titles and the
  bubble.
- **FIL-14.** The CSV links' names differ from the other pages and carry explanations ("Output trace (generator page)",
  "Lock-in history (X and Y over time)"). Fix: the pages' own names, details in the bubble or titles.
  **Fixed** in b8f9eca. Grouped by page, named as each page names them.
- **FIL-15 (Linux).** Missing icon glyphs: the output icon and two information icons.
  **Fixed** in 31a6b95. The icons come from "SCM Icons" where the Segoe icon fonts are missing; not yet seen in a
  render on Linux.
- **FIL-16.** The running list's stream line ("input: 2.0 s, 3 missed, queue 0.25 s") wraps on Linux, possibly between a
  label and its box; the 7-character seconds box overflows past 27.8 h; "3 missed" lacks its unit; a recorder error is
  appended grey. Fix: no-wrap groups, h/min/s in a wider box, "missed frames", the error on its own line in red.
  **Fixed** in b8f9eca.
- **FIL-17 (Linux).** The folder field takes "~/rec" literally (a folder named "~" under the gateway's working folder) and
  relative paths too, and shows no default. Fix: the default as placeholder; the gateway refuses a path that is not
  absolute or expands "~/".
  **Fixed** in b8f9eca.
- **FIL-18.** The snapshot list, CSV links and running list are rebuilt with `innerHTML` every second and the tables every
  3 s: focus is lost, a click straddling a rebuild does nothing, selections vanish. Fix: rebuild only when the text differs.
  **Fixed** in 80e9c7c. Only the nodes that changed are rewritten, and a list holding a selection waits.
- **FIL-19.** The Record form follows the gateway only once (an emptied folder, a clamped pre-roll, HDF5 refused, another
  window's change leave the page's own value). Fix: follow the state for fields not focused and not edited.
  **Fixed** in b8f9eca.
- **FIL-20.** An invalid number silently becomes a default: "A set time" with an empty or zero length starts a recording
  until stopped; an empty limit means none; an invalid pre-roll becomes 0. Fix: check on Record, name the field, send
  nothing.
  **Fixed** in 023bc77.
- **FIL-21.** "Start in the past" accepts up to 3600 s while the recorder reaches back at most about 10.6 s at 48 kHz, and
  the summary says otherwise.
  **Fixed** in b8f9eca. The limit from the ring the gateway has open (record.pre_max_s).
- **FIL-22.** The WAV note never shows its per cent (the listing measures the final file, not the temporary one), can count
  forever after a failed export, and a second click starts a second export.
  **Fixed** in b8f9eca.
- **FIL-23.** The HDF5 export has no progress note.
  **Fixed** in b8f9eca.
- **FIL-24.** Clicks while the gateway is unreachable get no answer, and the running list keeps its last values as live;
  one condition has two wordings.
  **Fixed** in e2dc060. A click while unreachable says "the gateway is not reachable; the last change was not sent" on
  the panel's line; the running list shows "-" with since when.
- **FIL-25.** The action cells are in the monospaced font (class `num`).
  **Fixed** in 80e9c7c.
- **FIL-26.** "Zip of the raw files" holds every file (WAV, HDF5, log included); two headings read "Snapshots" (memory and
  folder). Fix: "Zip"; "Saved snapshots".
  **Fixed** in 80e9c7c. "Zip" with a title, and "Saved snapshots".
- **FIL-27.** The "Filtered input" options show without an input filter (interfaces Section 9.1).
  **Fixed** in 80e9c7c.
- **FIL-28.** Durations round badly: "1 min 60 s" for 119.6 s, "60.0 s" for 59.96 s.
  **Fixed** in 023bc77.
- **FIL-29.** The saving summary says "as CSV and HDF5" before the first state, then corrects itself without HDF5.
  **Fixed** in 80e9c7c. "Saving: -" until the first state.
- **FIL-30.** Warnings ("12 frames missed", "write error", "stream reopened", "engine stopped") are grey.
  **Fixed** in 80e9c7c.

Rule 5: no `<dialog>`; Delete and Discard ask with `confirm()` (decided). Two check files assume Windows paths:
`record_page_check.js` ("D:\rec", "C:\x") and the frozen `gateway/checks/data/files_snapshots.json` ("<DATA>\\snapshots").

## Lock-in page (lockin.html, lockin.js)

- **LCK-1.** The side column's five reply lines (`li-msg`, `li-f-msg`, `li-c-msg`, `li-p-msg`, `li-d-msg`) take as many
  lines as their text: a Set adds "demodulator 1: ENBW 1.2345 Hz, settles in 0.46 s, output rate 100.0 Sa/s" (2 lines),
  a demodulator set before the gateway started adds a note of about 5 lines, an offset failure 3-4 lines; each pushes
  every panel below. Fix: one class, one reserved line with ellipsis and the full text as title; shorter texts.
  **Fixed** in b1cb8cf.
- **LCK-2.** Plain confirmations are shown ("demodulator 1: demodulator off", "PLL 1: PLL started", "controller:
  controller set", "measured 1234.500 frames (25.719 ms); …"), some repeating the line above (`#li-filter-info`) against
  Section 8.3. Fix: show only refusals and reservations. Checks: `lockin_page_render_check.py:95-97` (asserts "ENBW" in
  `li-msg`; move it to `#li-filter-info`).
  **Fixed** in d2eaf2d. Its test kept the refusals alone, so that Auto phase's waiting line, a reservation, was hidden
  as well; the page now shows Auto phase's waiting and cancelled lines in the caution colour (framework_plan.md,
  Sections 58.1 and 58.2; `lockin_units_check.js`).
- **LCK-3.** Replies caused elsewhere appear here: the Impedance page's spot mode sets demodulators 7 and 8, and the
  Demodulator panel shows "demodulator 8: ENBW …"; a refused offset typed on the main page shows in the offset box; with
  demodulator 4 selected the line reads "demodulator 1: …"; a reload shows an old reply. Fix: the reply with its index,
  connection and time; or the page shows only replies after its own request and for the selected number.
  **Fixed** in d2eaf2d, 29ebefb. The PLL's and fast demodulator's replies by the selected number too.
- **LCK-4.** `#li-filter-info` ("As set: ENBW 1.2345 Hz, settles to 99 % in 0.46 s", about 300 px in 306 px) wraps for
  larger values and always in Noto Sans, and goes away for a demodulator that is off. Fix: a form row after "Time constant
  (s)", "-" while off (usability review 2.2 wants it beside the time constant).
  **Fixed** in b1cb8cf, 29ebefb. A form row after Time constant (s), "As set: -" while off.
- **LCK-5.** "not applied: press Set" wraps in the four-button row (about 76 px left for about 125 px), so the first
  keystroke moves everything below by about 6 px (22 px in Noto Sans). Fix: one line with ellipsis in the row.
  **Fixed** in 2d8dad9. In the rest of the row for three panels, on a reserved line under the demodulator's full row.
- **LCK-6.** The readout and statistics tables re-flow at every snapshot: after Auto phase, Y and θ flip sign ("1.2345e-05"
  against "-1.2345e-05"), dB crosses -10, a PLL's reference crosses 1000, the State cell changes word; in an automatic
  table at full width every column boundary moves. Interfaces Section 9 claims fixed formats keep the columns still; they
  do not (no sign padding). Fix: a `<colgroup>` with em widths for the fixed columns, the input/reference column taking
  the rest with ellipsis.
  **Fixed** in b1cb8cf.
- **LCK-7.** When data stop, all rows become one red row "no data since …", `#li-pll-read` repeats the sentence with no PLL
  on, and the statistics table keeps only its header (against usability review 4.8); on reconnection the plot row resizes
  twice. Fix: keep the rows with "-" and State "no data".
  **Fixed** in 2d8dad9. The rows stay with "-" and State "no data"; the PLL line only for a PLL that was on.
- **LCK-8.** "statistics: no lock-in" appears in red in the strip-chart heading when the span changes or Clear is pressed
  while the engine's live processing is not ready, though the gateway accepted the request; it stays after the input
  returns, pushes the heading's controls left and at 1280 px overflows onto the X-Y panel. The page's refusal test
  (`lockin.js:859`) matches any "no lock-in" or "not ". Fix: test only "refused:"; a statistics refusal on a reserved line
  under the statistics table.
  **Fixed** in 29ebefb. Refused statistics requests marked by the gateway and shown under the statistics table; "no
  lock-in" not shown.
- **LCK-9.** The strip-chart heading is full at 1280 px (about 650 of 685 px): "  12345 points" shows only as an ellipsis,
  with no title, nothing in Noto Sans. Fix: drop the count or move it into the Save CSV link's title.
  **Fixed** in 2d8dad9. The count is in the Save CSV link's title.
- **LCK-10.** The Feedback summary appends several kinds of message and wraps over 3-4 lines, changing at up to 10 Hz as the
  controller goes between "acting" and "at a limit", moving the PLL and Plots panels. Fix: one line with ellipsis and title,
  the decided state words (usability review 3.2) kept; the gateway/engine disagreement on its own reserved line.
  **Fixed** in b1cb8cf, 29ebefb. The disagreement on a reserved line under the Feedback box.
- **LCK-11.** The controller line starts with a state tag of varying width ("acting; measured …", "held: no valid fast
  output; …"), which moves the boxed numbers and rewraps the 3 lines. Fix: the state on its own line.
  **Fixed** in 2d8dad9. The state on a line of its own above the numbers.
- **LCK-12.** The fast demodulators' lines (about 750 px each) wrap at points that depend on the tag; "FS rms" three times.
  **Fixed** in 2d8dad9. The state on a line of its own; "FS rms" once.
- **LCK-13.** The PLL's "locked"/"not locked" tag moves every number after it by 4 characters, and flickers near the limit.
  Fix: a fixed-width tag or the tag at the end; "locked for -" always shown.
  **Fixed** in 2d8dad9. The state at the end of the line.
- **LCK-14.** The sync and units warnings share one paragraph with no reserved room; the sync message is said three times
  (here, in the table cell, in `#li-msg`) and its singular grammar breaks ("Demodulator 3 are on … Set them again").
  Fix: the per-demodulator state in its row; the volume warning on a reserved line (Section 22.6 "beside the choice").
  **Fixed** in 0432049, 29ebefb. The sync message once, on a reserved line, with its grammar right.
- **LCK-15.** The statistics header cell carries an explanation over 2-4 lines ("Unit; engine statistics over 30 s, or since
  Clear or Set if that is shorter; …"). Fix: "Unit (30 s)", the rest in the bubble.
  **Fixed** in 2d8dad9. "Unit (30 s)" with the rest in its bubble.
- **LCK-16.** The offset box's summary ("Output-to-input offset: 1234.500 frames = 25.719 ms") goes to two lines once set;
  the loop line restates the Feedback box's in other words. Fix: one line with ellipsis; one wording.
  **Fixed** in b1cb8cf, 29ebefb. "Loop about 12.3 ms, crossover about 14 Hz." in both places.
- **LCK-17.** Offset failures ("measurement failed: …", "not accepted: …") are grey; "measured …" stays after the streams
  reopen while the status says stale.
  **Fixed** in d2eaf2d, 29ebefb.
- **LCK-18 (Linux).** Thirteen icon glyphs are missing (twelve information icons and the output icon).
  **Fixed** in 31a6b95. The icons come from "SCM Icons" where the Segoe icon fonts are missing; not yet seen in a
  render on Linux.
- **LCK-19 (Linux, not verified).** The MathML bubbles may need a math font on Linux (Windows has Cambria Math). Fix:
  `math { font-family: "Cambria Math", "STIX Two Math", "Latin Modern Math", "Noto Sans Math", math }` and a math font on
  the machine; to be looked at in a render.
  **Fixed** in 5013f39, ced3ece. math { font-family: "Cambria Math", "STIX Two Math", "Latin Modern Math", "Noto Sans
  Math", math }; no math font shipped (the user's choice), one suggested for Linux in engine/README.md; seen in a
  render on Linux (ui_fixes/math_render.py): with Noto Sans Math alone the formulas are drawn in one font but brackets
  do not stretch.
- **LCK-20.** Select texts are cut in the 150 px column ("one-period mean and one section" also on Windows, "4 poles
  (24 dB/oct)", "Exponential with age", "Sound pressure (dB SPL, Pa)"). Fix: the selected text as each select's title.
  **Fixed** in 80e9c7c. Every list's selected text is its title (header.js).
- **LCK-21.** Canvas text is clipped: y labels such as "0.0001005" at the 60 px margin; the stale line ("no data since …:
  the gateway is not reachable", about 375 px) on the 220 px X-Y and phasor canvases; "R (mV rms (1, 2), FS rms (3))" over
  "90°". Fix: margins from measured labels; shorter texts when they do not fit.
  **Fixed** in 29ebefb. Margins from measured labels; stale texts that fit; units cut to fit.
- **LCK-22, a units error.** With volts chosen, the y-scale box shows a base-unit number ("±0.002") under an axis in "mV rms"
  with labels -2 to 2: read as ±0.002 mV it is 1000 times off, and the control's title says the value is "in the unit
  above the plot". Fix: the value with its prefix and unit ("±2 mV").
  **Fixed** in 4e29412.
- **LCK-23.** "output rate 100.000 Sa/s" pads to six significant digits (Section 9 gives one decimal) and moves the Save CSV
  link when it appears.
  **Fixed** in 2d8dad9.
- **LCK-24.** Labels change height with the selection ("Tone (1: the tone generator)" two lines, "PLL number" one), moving
  every row below by 20 px. Fix: a minimum height.
  **Fixed** in b1cb8cf.
- **LCK-25, wrong behaviour.** Restart restarts every demodulator and breaks every PLL's lock (the engine ignores the
  target: `engine_main.cpp:1770-1772`, `engine/src/lockin.cpp:404-409`), while its title says "Starts the selected
  demodulator's filters again" and the reply says "demodulator 1: filters started again". Checked at the source. Fix:
  honour the target in the engine, or label it "Restart all filters" and send -1 (interfaces Section 16.4 allows -1 for all).
  **Fixed** in 4e29412.
- **LCK-26.** Four "Set" and three "Off" buttons, two of each in the Feedback box; the PLL's "Stop" beside the header's
  "Stop output". A button names what it acts on (Section 8.3, usability review 6.6); the labels are the user's to decide.
  **Fixed** in 4bb9a35. The buttons name what they act on (the user took the proposal); two rows where the names do
  not fit one.
- **LCK-27, a bug.** For the fast demodulator and the controller, the listener that clears "not applied: press Set" runs
  before the one that checks the fields, so an invalid Set clears the note though nothing was sent, and a valid Set after
  a refusal keeps it; the PLL's Start sends defaults for empty fields (1000 Hz, 10 Hz, …) without the "Enter a valid value
  for: …" note (usability review 2.8); the offset's Measure and Set and the output rate are not checked. Fix: one handler
  per button that checks, sends, then clears.
  **Fixed** in 4e29412.
- **LCK-28.** "the last change was not sent" goes to the header's status, where "…; retrying" overwrites it within a second.
  Fix: on the panel's reply line.
  **Fixed** in 29ebefb. On the panel's reply line; the history length's change in the header only.
- **LCK-29.** During "no data since …" the folded Feedback summary still says "acting" in green; after Clear, or with every
  demodulator off, the strip heading keeps the old count.
  **Fixed** in 4e29412.
- **LCK-30.** The reference-number field allows 1 to 8 for tones and PLLs alike; tones 5 to 8 and PLLs 3 to 8 come back as
  engine refusals.
  **Fixed** in 4e29412.
- **LCK-31.** The output rate and the means apply only at the next Set but show no "not applied" mark, and once touched never
  follow the gateway again.
  **Fixed** in 4e29412.
- **LCK-32.** Wording: doubled names ("PLL 1: PLL started"), three empty-plot texts, "(Eq. 42 of the plan)" in a bubble,
  "(see the counters)" in the header.
  **Fixed** in 8ee957d, 29ebefb. One empty-plot text; the doubled names hidden as confirmations; the bubble's plan
  equation number kept (the user's choice).
- **LCK-33.** The engine-only note can inherit the error colour of an earlier refusal.
  **Fixed** in 4e29412.
- **LCK-34.** The history line grows by "(shortened by the gateway's frame limit)" and is rewritten every second.
  **Fixed** in 2d8dad9. Written only when it changes; the note on a reserved line of its own.
- **LCK-35 (header).** A long status or the clipping badges wrap the header at 1280 px, moving the page down.
  **Fixed** in 8ee957d.
- **LCK-36.** The strip chart's heading ran past its panel's right edge in a window narrower than about 1500 px, into
  the X-Y plot (23 px at 1440 px, 78 px at 1366 px, 278 px at 1100 px), and its information icon was squeezed to 2 px.
  **Fixed** in d530cd88. Gaps of 4 px, Start saving as wide as its longer label (6.4em, from 8em), the time span field
  4em (from 5em): one line from a window of about 1430 px. Narrower, the scale controls and Clear take a second line
  together at the right. An information icon in any plot heading keeps its width. Measured with the page served
  statically (`scripts_archive/lockin_bar/lockin_bar_measure.py`): nothing past the panel at 1920 to 1100 px.

Two passages of `interfaces.md` lag the page: Section 9.3 item 3 quotes an older loop text, and Section 9 claims the fixed
formats keep the table columns still (LCK-6 shows they do not).

## The FRA shown as running whenever a generator plays (the user's report, generator and FRA pages)

The gateway's `gen_fra_shared(mask)` (`gateway/src/generator.cpp:428-450`) lists every tone and source that is on or
playing on the FRA's outputs, whatever the FRA's phase, and `fra_out_json` sends it as `fra_out.shared` in every state
message. The pages test only that the list is not empty. So with no measurement, a tone on output 1 (the FRA's default
output) makes the FRA page say "Other sources are active on the driven output 1 (tone 1). The response contains them:
check the Generator page.", the generator's line under the diagram end with "Other sources are active on the FRA's
driven output 1 (tone 1): the response contains them.", the FRA excitation row read "Plays while a measurement runs on
output 1 · shared with tone 1 on output 1" and the tone's row "… · shares output 1 with the FRA excitation", all in the
caution colour, all worded as for a measurement in progress. Checked at the source. The pages' own playing flag is
right (`fra_out.playing` = `gen_fra_playing()`, aligning or measuring).

A second fault, checked at the source: the gateway reads the FRA's status only while some page shows the FRA or the
impedance view (`fra.cpp:375`, `fra_tick`). Closing the FRA page during a run freezes the phase at aligning or
measuring: the generator row keeps "Playing the measurement's excitation" with its box ticked, the header's output
icon keeps "Sending output: …, FRA", the filter editor stays locked, the Impedance page says the FRA holds the engine
and Sweeps refuses, until an FRA or impedance page opens again.

Fixes proposed: the generator page drops the FRA note under the diagram (the user's decision) and shows the rows'
sharing texts only while the measurement plays (or not at all, the user's call); the FRA page words its note by the
playing flag ("Output 1 also plays tone 1: the response contains it." while playing, "…: a run's response would
contain it." before); the gateway polls the FRA also while its phase is aligning, measuring or analyzing. Checks:
`generator_page_check.js:429-444` (expects the note; flip it) and `:477-481` (sends `shared: {}` after a run, which the
gateway never does while a source plays: the reason this fault went unseen).

## Generator page (generator.html, generator.js, genfilter.js, filterblocks.js, polezero.js)

- **GEN-1, the user's fault (b).** The diagram panel is `flex: none` with no width, so its width is its widest unwrapped
  line; `#diag-state` joins four kinds of message (what plays, the page's refusal note, the FRA note, the engine's
  refusals and warnings). A long line widens the panel up to its 60 % cap and the preview column loses as much (at 1600
  px from about 950 to about 630 px, both canvases resized); past the cap it wraps and moves the Output stream box. Fix:
  the panel's width from the diagram's geometry (`$("diagram-panel").style.width = geo.W + "px"`), and three lines that
  are always there and always one line tall with ellipsis and the full text as title: what plays, refusals (error
  colour), warnings such as "Tone generator: held at the level limit." (caution colour). Whether "Playing: …" stays
  (the diagram shows what plays) is the user's call. Checks: `generator_page_check.js:259, 402-413, 443-444, 479-481,
  960-962`.
  **Fixed** in e35f8c1, 72eba46. Three one-line slots under the diagram: what plays, the refusals, the warnings.
- **GEN-2, the user's fault (a).** The FRA note on the generator page; see the section above. Interfaces Section 8.5
  (lines 812-815) prescribes the note on this page and needs the new wording.
  **Fixed** in 043a92b.
- **GEN-3.** The page's refusal note ("Source 3 keeps at least one output; its On box switches it off.") stays until the
  next routing click, possibly for good, in grey though it is a refusal.
  **Fixed** in 72eba46. The note is on the refusals line in the error colour and goes at the user's next action on the
  page.
- **GEN-4, block texts cut (the user's report).** Each row's summary has 212 × 16 px (about 35 characters in Segoe UI, 31
  in Noto Sans); cut on Windows already: "Square, 1 kHz, -17.0 dBV, 400 mV p-p, 200 mV rms" (48), "Pink noise, -27.0 dBV,
  44.72 mV rms · output 2 has no factor" (60), "Pass-through of input 1 (filtered), 0.0 dB" (42), "Sine, 1517.578 Hz (bin 259),
  -20.0 dBFS" (40), "Sweep, 20 Hz to 20 kHz in 2 s, -12.0 dBFS" (41), "Periodic white noise, 20 Hz to 20 kHz, -20.0 dBFS"
  (50), "Maximum-length sequence, order 16, -20.0 dBFS" (45), "Playing the measurement's excitation on output 1"
  (48), any summary with bursts, phase, units note or FRA suffix. The warnings are appended last, so the ellipsis cuts
  exactly the warning and leaves the caution colour without a visible reason.
  **Fixed** in 72eba46. Two reserved summary lines per block, each cut with an ellipsis and its full text as title.
- **GEN-5 (Linux).** Row heads overflow in Noto Sans ("Tone generator" plus "Settings…" about 220 px against 212):
  `.block { overflow: hidden }` cuts "Settings…" or the remove button. Very likely the 4 overflowing blocks the render
  check counted.
  **Fixed** in 72eba46. The blocks' width comes from the widest head (230 to 300 px); a name is cut before its
  buttons, which are never cut.
- **GEN-6.** Filter boxes: "High-pass 20 Hz, peaking 1 kHz +6 dB" (interfaces Section 25.5's own example) is cut, and
  "(not loaded)" at the end of line 2 is cut; the earlier-session box has an empty title and an explanation as visible
  text.
  **Fixed** in 72eba46. "Not loaded" comes first, and every box has a title.
- **GEN-7.** The sum strip's clipped count grows left digit by digit and moves Σ and the limiter curve by half a digit
  each time; proportional digits; "no output" reaches about 10-15 px into the device box. A fixed box would make the
  strip wider than the buses with two outputs, against interfaces Section 8.1 (the user's call).
  **Open.** Kept as it is: the user's choice (names section).
- **GEN-8.** The output device's second line ("48000 Hz, 2 channels, float32, shared, buffer 480 frames, running", about
  360-400 px of 410) is cut at higher rates or exclusive mode, has no title, and has the state last.
  **Fixed** in 72eba46. The state comes first, with a title on both lines.
- **Recommended fix for the block texts (rejecting content-sized blocks, whose sizes would change with almost every state
  message and move the buses under the pointer):** a fixed geometry per build from what does not change with state: the
  block width from the widest measured head once per build (230 to 300 px), the name cut before any button; two
  reserved summary lines per row (`G.bh` 54 to 70 px, `G.row` 62 to 78 px), line 1 what plays, line 2 how much, each
  with ellipsis and the full text as title; the warnings out of the summary onto the warning line under the diagram (the
  row keeps the caution colour to point at it); shorter phrases where the diagram already says it ("Filtered, 0.0 dB";
  the FRA row "Idle"/"Measuring"). Cost: 16 px per row (13 rows: about 916 to 1124 px; the usual 3-5 rows: about 500
  px). Checks: `generator_page_check.js` (summary texts and geometry on 230, 54, 62), `generator_render_check.py:263,
  275-276, 286-301`; the overflow check should also count `.block-text` and `.filter-text` whose `scrollWidth >
  clientWidth`, which the ellipsis now hides from it.
- **GEN-9 (Linux).** Missing icon glyphs: 18 information icons in the HTML and four in the filter editor (`genfilter.js:66`),
  the speaker and microphone symbols of the diagram, the output icon.
  **Fixed** in 31a6b95. The icons come from "SCM Icons" where the Segoe icon fonts are missing; not yet seen in a
  render on Linux.
- **GEN-10.** The source and tone dialogs take the width of their widest unwrapped line, `#d-state` included ("Off" to
  "Playing: Square, 1 kHz, -20.0 dBFS (source set)"), so the label column and Start/Close move; `#d-pstate`'s six live
  numbers (about 100 characters, not in boxes) change the width at every state while a pass-through plays. Fix:
  `dialog.floating p { contain: inline-size }`, two clamped lines for the state, reserved message lines, boxed numbers.
  **Fixed** in e35f8c1, 72eba46, 3e4dfe2.
- **GEN-11.** A dialog can run off the bottom of a 720 px window when a kind with more fields, Bursts or the pass-through
  box opens (no max-height, top clamped only at opening).
  **Fixed** in e35f8c1.
- **GEN-12.** The dialogs' state lines repeat the row's summary and append plain confirmations ("(source set)", "Off (tone
  off)"), against Section 8.3.
  **Fixed** in 72eba46. The state lines say "Playing" or "Off" and only refusals or warnings.
- **GEN-13.** Dialog messages carry over to the next row's dialog ("Enter a valid value for: …" from Source 2 in Source 3's).
  **Fixed** in d9df225.
- **GEN-14.** Escape closes a dialog together with an open information bubble inside it (the filter editor checks; these
  do not).
  **Fixed** in d9df225.
- **GEN-15.** The preview's readout table is emptied when data go stale and refilled later (about 160 px), and the note and
  snapshot lines start at 0 px: both plots jump by about 80 px (or 10 px). Fix: rows built once with "-", a fixed table
  layout, reserved lines.
  **Fixed** in e35f8c1, 3e4dfe2.
- **GEN-16.** `#pf-info` has no ellipsis; the headings' readouts have no titles and keep "triggered" and "bin width …" when
  stale.
  **Fixed** in e35f8c1, 3e4dfe2.
- **GEN-17.** The preview settings' lists cut their selected text in 150 px ("Blackman-Harris, 7 terms", the default; "None
  (latest FFT frame)", also a default), no title; to confirm in a render.
  **Fixed** in 80e9c7c. Every list's selected text is its title (header.js).
- **GEN-18.** The filter editor's status lines (`gf-applied`, `gf-design`, `gf-problems`, `gf-pz-list`, `gf-note`, `gf-msg`)
  appear, wrap and change height while typing, moving the field being typed in and the buttons.
  **Fixed** in e35f8c1, 3e4dfe2. **Reversed** at the user's request: the lines keep no room and the block list grows
  to its blocks' height, the dialog scrolling as a whole (interfaces.md, Section 25.5).
- **GEN-19.** The filter editor shows plain confirmations ("applied: …", "off", "loaded for 48000 Hz: …") that repeat
  "Applied: …".
  **Fixed** in d2eaf2d.
- **GEN-20.** The filter editor stays open for a removed row (applying there brings the row back), and can sit over the
  settings dialog.
  **Fixed** in d9df225, 3e4dfe2.
- **GEN-21.** The units warning sits inline on the Units line and would wrap it once GEN-1 fixes the panel width.
  **Fixed** in 58875a9. The warning has its own reserved line under the Units line.
- **GEN-22.** The Output stream summary repeats the diagram's device lines.
  **Fixed** in 3e4dfe2. "Output stream counters", with the counts above zero.
- **GEN-23.** Names: "FRA excitation" here, "Stimulus outputs" on the FRA page; the gateway's "tone 1"/"source 5" beside the
  rows' "Tone generator"/"Source 5"; "Out 1" in the readout table, "Output 1" elsewhere.
  **Fixed** in f0de6d0, 231b46a. "FRA stimulus" for the row; the FRA's notes name the rows ("the tone generator",
  "Tone 2", "Source 5"); "Output 1" in the readout table; the gateway's warnings name the signals by the rows' names
  too (gen_slot_label), while the state field fra_out.shared keeps the slots' own names for the pages to translate.
- **GEN-24 (Linux, to check).** The MathML bubbles need a math font on Linux.
  **Fixed** in 5013f39, ced3ece. The math font list of LCK-19, with a math font suggested for Linux.
- **GEN-25.** `generator_render_check.py` defines `TOP` twice and repeats the sum-strip check.
  **Fixed** in 72eba46. The duplicate `TOP` and sum-strip check are gone; the check passes (render run of 11 Dec).
- **GEN-26, found while writing the manual's Chapter 25.** A row of the Speech, IEC 60268-16 spectrum whose band's bins
  all lie outside the seven octaves (below 89.1 Hz, or from 11.22 kHz up) is refused with "no room for another
  source", which names the wrong cause; so is a periodic noise row of any spectrum whose band holds no bin of the
  period (`gen_commands_build`, after the builder returns $-1$).
  **Fixed** in 12d376b. The builder returns a code of its own for each (`kGenBandEmpty`, `kGenBandNoStiOctave`), and
  the row is refused with "band holds no bin in the STI octaves, 89.1 Hz to 11.22 kHz" or "band holds no bin of the
  period" (plan Section 106.9; interfaces.md, Section 5, code 40). `command_checks` refuses five such bands with their
  reasons and builds two that hold bins.

## FRA page (fra.html, fra.js, fra_math.js)

`frontend/checks/fra_page_check.js` runs `fra.js` in Node against a stand-in for the document, and the fixes below
carry its checks. The level sweep is now on the Sweeps page. The page's dialogs are the Curve fit (`fra_fit.js`), the
STI's Levels and the Decay views (`fra_decay.js`), beside the gear popups of the automatic refinement and level.

- **FRA-1, the user's report.** See the section above. The other places that show the FRA as busy are right: `measuring()`
  from the page's own status, the output icon's tooltip, the generator's playing flag, the filter editor's lock, the
  Impedance page's "The FRA page's measurement holds the engine.", the sweeper's refusal. The header's "running" beside
  "Frequency response" is the input stream's status (top of this file).
  **Fixed** in 043a92b.
- **FRA-2.** The shared-output note (about 112 characters, three lines) has no reserved room and moves the gate panel by
  about 52 px; it is also appended to the start message ("Waiting for the alignment signa Other sources are active …",
  four lines collapsing to one a quarter-second later); three wordings for one warning; "output" stays singular for
  several; the pass-through rows appear as "source 7" and "source 8" though the generator calls them "Input 1" and
  "Input 2"; the "Generator page" link is recreated at every message, so a click can be lost. Interfaces Section 8.5 puts
  the note here with the link (kept). Fix: one reserved line with ellipsis, static markup for the link, the short
  wording of the section above, no second copy in the start message.
  **Fixed** in 043a92b, e0003d9. Two reserved lines with the link beside the text in the markup; the pass-through rows
  are named "input 1" and "input 2". **Changed** at the user's request: no room while there is nothing to say, the
  whole text when there is (interfaces.md, Section 9, the FRA panel's exception).
- **FRA-3.** `#fra-message` has no reserved room (0 to 4 lines) and appends kinds: " N points had insufficient signal." in
  grey (and "1 points"), the output warning; "Cancellation requested." is a plain confirmation; "Measurement complete."
  repeats the result bar. Fix: two clamped lines with title; the points warning in the result bar in the caution colour.
  **Fixed** in f6aa968, d2eaf2d. "Cancellation requested." and "Measurement complete." hidden; the points warning in
  the caution colour. **Changed** at the user's request: the line shows its whole text, wrapping, and "Idle" while it
  has nothing to say.
- **FRA-4.** The engine's FRA texts are cut at 31 characters (`char reply[32]`, `command_ring.h:138`), so the page shows
  "Waiting for the alignment signa", "Processing the impulse response", "Could not find the alignment si", "The input
  clipped. Reduce the s", "The 1 kHz normalization point w", "FRA needs matching input and ou", "Choose 2 to 127
  points, 10 to 2", with no title. Interfaces Section 8.3 requires replies written to fit, the full text on the console.
  Fix: texts of at most 31 characters ("Aligning output and input.", "No alignment signal found.", "Input clipped: lower
  the level.", "Input and output rates differ."); the page keys its step counter on the phase, not on the exact text.
  **Fixed** in 043a92b.
- **FRA-5.** The result bar is a wrapping flex row: an impulse run's text (about 600 px), the margins (about 400 px) and
  "(the least of 3 gain and 2 phase crossings)" (interfaces Section 21.1's wording) re-flow it into 2-3 lines at 1280 px,
  moving and resizing every plot. Fix: a two-row grid, each text one line with ellipsis and title.
  **Fixed** in f6aa968.
- **FRA-6.** The stimulus level is printed unformatted ("Output 1 at -28.572899295555 dBFS (-30.00 dBV)"). Fix: two decimals.
  **Fixed** in 043a92b.
- **FRA-7.** The FRA's cursor readouts lack `.cursor-readout` (the one-line rule, usability review 4.2): in the Phase
  heading three `margin-left: auto` labels share the free space, so Loop margins, Group delay and Wrap jump when the
  pointer enters a plot; a heading wider than its panel adds a horizontal scrollbar to the plots column while the
  pointer is in a plot (Distortion about 820-870 px). Fix: `cursor-readout` on the five readouts, the phase controls in
  one group.
  **Fixed** in f6aa968.
- **FRA-8.** The device line takes 1 to 3 lines, appends the rate mismatch and turns the names caution-coloured, has no
  title. Fix: two clamped lines with title; the mismatch on the warning line of FRA-10.
  **Fixed** in f6aa968, 29ebefb. The rate mismatch above Run; the device line without colour.
- **FRA-9.** The filtered-input note moves the buttons by about 36 px, describes the last result received rather than the
  one shown, and never shows for the impulse methods (their messages carry `filter_corrected`, not `filtered`). Fix:
  " · filtered input" in the result text from the result shown.
  **Fixed** in 043a92b, e0003d9. The note keeps its room (visibility) instead of the result bar's " · filtered input"
  the audit proposed. **Changed** at the user's request: hidden while it does not apply, its whole text when it does.
- **FRA-10.** "Two capture channels are required." inserts a line above Run (interfaces Section 9.3 item 3 keeps it in
  view). Fix: one reserved warning line for the reasons Run is disabled (this, the rate mismatch).
  **Fixed** in f6aa968. The rate mismatch is not on this line. **Changed** at the user's request: the line is hidden
  while Run has no reason to be disabled and shows its whole text when it has.
- **FRA-11.** The units warning is inserted into the form grid (shared `units.js`).
  **Fixed** in 0432049.
- **FRA-12.** The impulse plot and the gate panel vanish and come back at every new impulse (the old samples are dropped
  before the fetch), so the column re-lays out twice. Fix: keep the old until the new arrive.
  **Fixed** in 2d8dad9. The old impulse and gate stay until the new samples arrive.
- **FRA-13 (header).** The header's `#status` has no reserved room.
  **Fixed** in 8ee957d.
- **FRA-14 (Linux).** Twelve information icons and the output icon have no font.
  **Fixed** in 31a6b95. The icons come from "SCM Icons" where the Segoe icon fonts are missing; not yet seen in a
  render on Linux.
- **FRA-15.** Lists cut in the 145 px column with no title ("Sound pressure (dB SPL, Pa)", "Full scale (dBFS, FS)",
  "Periodic speech-shaped noise", "Periodic white noise"); labels wrapping in the label column ("Phase relative to
  peak", "Taper per edge (ms)"); 8-character y labels ("-0.00005") cut at the 60 px margin of the impulse plot.
  **Fixed** in 80e9c7c, 29ebefb. The impulse plot's margin from its measured labels; the gate labels on one line.
- **FRA-16.** "Peak 12.34 ms" and "Gate 55.00 ms, resolution 1/T about 18.2 Hz" are live numbers outside boxes.
  **Fixed** in 2d8dad9.
- **FRA-17.** Names: "Input 1 / generator" and "Gain is relative to the generator." (Section 8.3 reserves "generator" for
  the tone generator); "measured input" against the label "Response input"; "Stimulus" here, "FRA excitation" on the
  generator page (documented); U+2212 in "Unstable at −180°" (interfaces Section 21.1 spells it so: the user's call).
  **Fixed** in f0de6d0, eea1406. "Input 1 / stimulus", "Gain is relative to the stimulus.", "Unstable at -180°";
  "response input" in the H1 legend; the Generator's row is "FRA stimulus".
- **FRA-18.** The disconnection said three times on one page; the unit repeated after each estimator in the magnitude readout.
  **Fixed** in 2d8dad9. Only the header says the gateway is not reachable; the unit once after the values.
- **FRA-19.** Validation messages stay after the field is fixed; after a disconnection during which the engine restarted,
  the old engine's result stays as current (Save WAV then fetches a run that no longer exists); the setup bubble is
  rewritten at every state.
  **Fixed** in 043a92b, 29ebefb.
- **FRA-20.** `interfaces.md` still lists a level sweep on this page in Sections 9.3 item 5, 13 and 22.6.
  **Fixed** in 168ae35. Sections 9.3, 13 and 22.6 now say the level sweep moved to the Sweeps page.
- **FRA-21, found while writing the manual's Chapter 9.** The Distortion plot's bubble ends "Save CSV writes the THD and
  the 2nd to 5th, with their noise floors.", a button the panel no longer has: the list's Save harm. writes them.
  **Fixed** in 8927619. "Save harm. in the Measurements panel writes the THD and the 2nd to 5th, with their noise
  floors."
- **FRA-22, found while writing the manual's Chapter 9.** A curve fit's entry of the list, picked, gives the result bar
  "Measurement N · kept by Store before the history: gain and phase of H1 only": Add to the list gives its result
  `stored_only` with `synthesized`, and `displayResult` tests `stored_only` first.
  **Fixed** in 8927619. A branch for `synthesized` comes first: "Measurement 7 · fit of #5: a model of 3 poles and 1
  zero, at the frequencies of #5", its name as the list gives it and its orders, a pair counted as two.
- **FRA-23, found while writing the manual's Chapter 9.** The page accepts a Start, Minimum dwell, Sweep, Trigger
  timeout and Decay tail of 0 (each field's `min` is 0, inclusive) and a trigger level under $10^{-5}$ FS in size (its
  fields take ±0.999), which the engine then refuses (`fra_run.cpp`: `fra_start`, `prepare_steps`, `prepare_sweep`,
  `fra_start_external`).
  **Fixed** in 8927619. `fieldProblem` refuses them before Run sends, only for the fields the method uses and in the
  engine's words ("Start: above 0 Hz.", "Minimum dwell: above 0 ms.", "Sweep: above 0 s.", "Trigger timeout: above 0
  s.", "Decay tail: above 0 s.", "Trigger level: 1e-5 to 1 FS."), and each message goes once its field is corrected
  (FRA-19's rule; the five fields now call `fieldCheck`). `fra_page_check.js` checks each case, the fields a method
  leaves aside, and FRA-21 and FRA-22 (542 checks pass).

## Impedance page (impedance.html, impedance.js, impedance.css)

`usability_review.md` has no impedance section. The audit measured text widths with PIL in Segoe UI and DejaVu Sans (a
wider bound for Noto Sans).

- **IMP-1.** `#imp-message` under the Sweep panel has no reserved room (0 to 4 lines; "Measuring the device: 31 steps.
  Other sources are active on the driven output (output 1: source 2). The response contains them: check the Generator
  page." is 817 px, three lines) and moves the Save buttons and the Spot panel.
  **Fixed** in b1cb8cf.
- **IMP-2.** One gateway message (`g_message`) carries the sweep's, the steps', the spot's and the calibration sets'
  replies, all under the Sweep panel in the left column, while the sets and step buttons are in the right column; a
  refused step shows nothing in its own row (interfaces Section 8.3: under the panel that caused it). Fix: a topic with
  each message; the page shows each in its panel. The reference data `impedance_service.json` are frozen and need hand
  edits.
  **Fixed** in 2b13fe7. A reply per panel with its level: the Sweep panel, each step's row, the Calibration panel, the
  sets, the spot.
- **IMP-3.** The warning about other sources on the driven outputs is overwritten within a moment by the progress text
  ("Measuring the Thru: 3 of 31 steps."), so it is gone for the rest of the run; it uses the FRA's wording.
  **Fixed** in 2b13fe7, b8f9eca. In the impedance page's own words.
- **IMP-4.** Gateway messages never clear, and a stale one ("The device's sweep is in (run 12).") takes precedence over "The
  FRA page's measurement holds the engine.", so the user no longer learns why Measure device is greyed.
  **Fixed** in 4e29412, d2eaf2d, 2b13fe7. Each panel's reply stays until that panel's next one; a new page shows none
  of the old.
- **IMP-5.** The Snapshot reply is overwritten within a second and its error is grey; the page does not use `save.js` as
  every other page does.
  **Fixed** in 2b13fe7. The Snapshot goes through save.js on a line of its own.
- **IMP-6.** A failed import is reported for less than a second (`showSets` rewrites the line).
  **Fixed** in 2b13fe7. A failed import stays on the sets' line until the next action there.
- **IMP-7.** The device line has no fixed height and no title; "Open the input and the output from Scope and spectrum." is
  306.4 px in 306 px, two lines by a fraction of a pixel.
  **Fixed** in b1cb8cf.
- **IMP-8.** "Input U2's type (unused)" (151 px in a 148 px column) wraps whenever a step becomes used or unused. Fix: "U2's
  type (unused)".
  **Fixed** in b1cb8cf.
- **IMP-9.** The phantom-power warning (540 px, two lines) appears for Mic and moves the R table. Fix: one line "Phantom
  power (48 V) must be off on both inputs." reserved with `visibility`, the reason in the bubble.
  **Fixed** in e0003d9. One line "Phantom power (48 V) must be off on both inputs." with the reason behind an
  information icon, its room kept.
- **IMP-10.** The result bar wraps to 2-3 lines and changes with every result or ticked step, so the five plots jump.
  **Fixed** in f6aa968, b1cb8cf.
- **IMP-11, a bug.** `impedance.js:704` replaces the spot heading's classes and drops the `shrink` the HTML gives it, so from
  the first spot reading its text (394 px) pushes Span and Save CSV sideways and out of the panel at 1280 px.
  **Fixed** in 4e29412.
- **IMP-12.** The table at the cursor goes from one row to four on hover, its cells do not wrap (about 490-670 px against
  448 px), a horizontal scrollbar appears, the columns jitter, and the flag names are in the monospaced font. Fix: the
  full table always with "-", three pairs per row, flags on their own row.
  **Fixed** in b1cb8cf.
- **IMP-13.** The symbol definitions' value column goes from 0 to about 142 px when the pointer is on a plot, so the
  descriptions rewrap and everything below moves; the icon after "where (values at …)" moves at every pointer move.
  **Fixed** in b1cb8cf, b8f9eca.
- **IMP-14.** The calibration steps' status lines vary from 1 to 6 lines per step; the age ("12 s ago" to "1.2 h ago")
  changes a line's width every 5 s and its wrap on Linux; check lines take about three lines. Fix: three fixed lines per
  step (state, parameter found, first warning with all in the title).
  **Fixed** in 2d8dad9. Three fixed lines per step, cut with an ellipsis, all in the title.
- **IMP-15.** The skipped-steps warning and "The device's sweep was measured with other settings: …" appear and disappear,
  and the second concerns the result but sits in the Calibration panel.
  **Fixed** in 2b13fe7. The device's other settings in the Sweep panel; the skipped-steps line keeps its room.
  **Changed** at the user's request: the Sweep panel's reply and the device's other settings keep no room under the
  progress line, hidden while empty and as long as their text when shown (impedance_plan.md, Section 9.3).
- **IMP-16.** The spot table's columns jitter up to ten times a second; `innerHTML` loses selections.
  **Fixed** in b1cb8cf.
- **IMP-17.** The spot message repeats the Spot bubble and stays after Stop ("… the tone plays on the outputs chosen."); plain
  confirmations ("Spot measurement started.", "The thru is in (run 12).", "Saved the calibration set X.").
  **Fixed** in d2eaf2d, 2b13fe7. Confirmations hidden; the spot's description removed; its replies on the spot line.
- **IMP-18.** The cursor readout's default text "dashed: uncorrected, Eq. (1) or (2)" names equations the page does not number.
  **Fixed** in 2d8dad9.
- **IMP-19.** The progress bar fills during the FRA page's runs (it takes every `impedance_status`) and stays full after a run.
  **Fixed** in 4e29412.
- **IMP-20, acting on another page's run.** Cancel is enabled whenever any FRA run is aligning or measuring, so it cancels the
  FRA page's measurement; the steps' Measure buttons stay enabled while the FRA page runs, and the gateway's `measure()`
  does not check the FRA's phase, so a step's Measure probably replaces the other page's run (not verified by running).
  Fix: Cancel only for this page's own run; the steps' buttons disabled while another run holds the engine.
  **Fixed** in 4e29412.
- **IMP-21 (Linux).** Ten information icons and the output icon have no font.
  **Fixed** in 31a6b95. The icons come from "SCM Icons" where the Segoe icon fonts are missing; not yet seen in a
  render on Linux.
- **IMP-22.** Closed selects clip their text ("Instrument (1 MΩ stated)" also on Windows); long set names, no title. Fix: "Mic
  (3 kΩ)", "Line (60 kΩ)", "Instrument (1 MΩ)".
  **Fixed** in 80e9c7c, b8f9eca.
- **IMP-23 (Linux).** The MathML equation and symbols need a math font with a MATH table (stretchy brackets, underbraces);
  the greyed terms use a fixed `#A0A0A0` instead of the palette's disabled colour.
  **Fixed** in b8f9eca, a8cb38d, 5013f39, ced3ece. The greyed terms carry the class imp-grey, coloured with the
  palette's disabled colour; the math font list of LCK-19, with a math font suggested for Linux (the brackets stretch
  only with a full math font).
- **IMP-25.** "Input 1" and "input 2" are used for U1 and U2 in definitions, warnings and gateway texts ("Input 1 and input 2
  are swapped"), which is wrong when U2 is on channel 1; "the input used as U1 was 0" (numbered from 0), "the sample rate
  was 44100" (no unit), "input 2's type was mic" (a key).
  **Fixed** in 4bb9a35. U1 and U2 for the roles in the page, its definitions and the gateway's texts; "44100 Hz";
  "Mic".
- **IMP-26.** Two "Save CSV", two "Export", generic "Start" and "Stop" for the spot.
  **Fixed** in 4bb9a35.
- **IMP-27.** Wording differs from the FRA page ("Drive peak (dBFS)" against "Stimulus peak (dBFS)", and others); "Measuring
  the Thru" capitalised.
  **Fixed** in 4bb9a35. "Stimulus outputs" and "Stimulus peak (dBFS)" as on the FRA page; the progress line writes
  "the thru".
- **IMP-28.** Error texts show protocol names and Python error strings ("set_save: …", "settings: math domain error", "[Errno
  2] No such file or directory: '<full path>'", which cannot wrap); empty fields are sent as 0 and clamped silently.
  **Fixed** in b8f9eca, a8cb38d. Plain error texts; an empty or unreadable number field sends nothing, gets the
  gateway's value back and says why in the browser's validation bubble.
- **IMP-29.** A measured but skipped step is called "not measured" in the definitions.
  **Fixed** in 2d8dad9.
- **IMP-30.** Spot flags are never named without a device sweep (the names come with the sweep's result).
  **Fixed** in 4e29412.
- **IMP-31.** After Stop or a disconnection the spot panel keeps its last values as live; the cursor readouts keep old text
  after a result with no frequencies.
  **Fixed** in 4e29412, b8f9eca.
- **IMP-32.** Values at the cursor vanish on leaving the plot and cannot be copied (a click to pin the cursor is a suggestion).
  **Fixed** in a8cb38d. A click on a plot pins the cursor, so that its values stay and can be copied; another click
  releases it.
- **IMP-33.** `si()` gives "1.0000e+6 GΩ" above about 1e14; the times depend on the browser's locale ("10:15:23 AM").
  **Fixed** in 2d8dad9. Prefixes up to T, the exponent beyond; 24-hour times and yyyy-mm-dd dates.
- **IMP-34.** "Calibration" and "Calibration sets" here are not the Calibration page ("Fixture calibration" would separate them).
  **Fixed** in 4bb9a35. "Fixture calibration", "Fixture calibration sets".
- **IMP-35, a crash.** `hz(st.f_lo)` throws for an imported set whose frequencies are all null, which stops the page updating.
  **Fixed** in 4e29412.
- **IMP-36.** Snapshot is greyed without a device sweep, unlike every other page.
  **Fixed** in 2d8dad9.
- **IMP-37 (other pages).** A refused spot start copies `lockin.message`, which can be an unrelated confirmation; the spot's
  demodulator 7 and 8 replies land on the lock-in page; every Measure here sets the FRA's output mask, so the generator page
  shows the FRA note for an impedance run.
  **Fixed** in 4e29412, 043a92b, d2eaf2d. The spot mode's demodulator replies are tagged for the Impedance page and
  not shown on the Lock-in page.
- **IMP-38.** Live regions rewritten every second even when unchanged (screen readers re-announce; selections lost).
  **Fixed** in b1cb8cf, b8f9eca.
- **IMP-39.** No check covers `impedance.js`; `impedance_plan.md` 9.1 names two checks that no longer exist.
  **Fixed** in 4e29412, b8f9eca.

## Main page (index.html, app.js)

Decided and kept: the plot headings on one line with the cursor readout cut (usability review 4.2, interfaces Section 9);
the run state, averaging progress and tone state as hidden lines feeding their summaries (9.1); the Input panel opening
by itself when an effect appears (17.3 item 6); stale data announced in the plots (3.1); `request_message` in the header
(2.8); one Measurements row per reported harmonic up to the setting (review 9); a question before reopening the input
(5.3); the volume warning beside the Units choice (22.6); the persistence count in the scope heading (24.5).

- **MAIN-1.** A long status wraps the header ("running, with breaks in the input (see the counters)", "the engine has no
  input stream", "the gateway is not reachable; the last change was not sent"; on Linux possibly even "running"): the
  main area drops about 22 px, all three plots get shorter, and the scope's persistence picture starts again (the plot
  height is part of its key, `app.js:353`), so it is lost just when the breaks warning makes it worth having. Fix: the
  status its own room with ellipsis and title; to be safe on Linux, a header of two fixed rows (title, links, Stop
  output; status, badges, Stop reply). Shared CSS.
  **Fixed** in 8ee957d.
- **MAIN-2.** "Stopping output…" to the right of the button moves Stop output and the icon left right after the click, again
  at the reply and back after 5 s; the clipping badges and `request_message` widen the header and wrap it. Fix: fixed
  slots toggled with `visibility`. Checks: `header_check.js`, `pages_header_check.py`.
  **Fixed** in 8ee957d.
- **MAIN-3.** The scope heading's line flips between "triggered" and "waiting for a trigger" five times a second in Auto mode
  near the trigger level, moving the cursor readout beside it by about 70 px; it carries three kinds (run state, a
  missed-frames warning that never clears and that Reset counters does not reset, the persistence count), and its long
  form pushes the Auto and window buttons past the panel edge, adding a horizontal scrollbar that shortens the plots and
  restarts persistence. Fix: a fixed run-state slot, the count in its own fixed box (kept in the heading, 24.5), the
  missed frames to `#scope-msg` in the caution colour. Checks: `persistence_render_check.py:120-121`.
  **Fixed** in 3e4dfe2. A fixed run-state slot, the persistence count in its own box, the missed frames on their own
  line and reset with the counters.
- **MAIN-4.** The side column's reply and note lines have no reserved room: `#spec-msg` above the Spectrum form pushes the
  list just changed down; `#proc-reply` and `#out-reply` append "Device list refreshed: N inputs, M outputs." for 6 s, so
  the panels move twice; the snapshot reply runs to several lines and never clears; `#scope-msg`, `#persist-msg`,
  `#m-msg`, `#tone-msg`, `#src-msg`, `#src-state`, `#counters-msg` likewise. Fix: a reserved one-line class with
  ellipsis and title; `#spec-msg` below its form; the refresh note on its own line. Checks: `page_logic_check.js:729-736`.
  **Fixed** in 4840a72, e0003d9, 3e4dfe2.
- **MAIN-5.** Summary lines wrap and unwrap: `#sum-scope` ("10 ms, Auto · single: waiting for a trigger", about 310 of 306 px)
  wraps on Single trace and moves the button under the pointer; `#sum-display` wraps on choosing volts with the log axis;
  `#sum-tone` goes from "Off" to two lines on Start tone; `#sum-spectrum` wraps at large FFT sizes; `#avg-sum` and
  `#cross-sum` (14 px, numbers as plain text) move their second line and icon as digits change. Fix: one line with
  ellipsis and title on the panels' summaries; the icons after the group name or the numbers in boxes.
  **Fixed** in 4840a72, 3e4dfe2.
- **MAIN-6.** The readout tables change height with the signal: the number of "Harmonic k (dBc)" rows follows the highest
  harmonic reported, so with noise only and averaging off it changes at almost every readout, five times a second;
  dynamic-range, intermodulation, multitone and crosstalk rows come and go; stale data empty both tables; `#peaks`
  shrinks; the Engine panel lists only non-zero counters. Each change moves the panels below. Fix: harmonic rows 2 to H+1
  always, "-" where none; a group of rows kept once shown; "-" in the cells when stale; every counter listed. Checks:
  `page_logic_check.js:361-367`.
  **Fixed** in 3e4dfe2.
- **MAIN-7.** Buttons whose label toggles ("Hold plots"/"Resume plots", "Stop scope"/"Run scope") push their neighbours.
  Fix: each as wide as its longer label.
  **Fixed** in 4840a72.
- **MAIN-8.** "output counters reset at hh:mm:ss" from the Generator page shows under this page's Reset counters, which resets
  the input (the gateway keeps one `counters_message`).
  **Fixed** in d2eaf2d.
- **MAIN-9.** The volume warning concerns the output on a page that converts only the input ("… output -3.00 dB (calibrated at
  +0.00 dB)"), sits in the 150 px Units cell where it grows the row by 5 to 7 lines, and says "Windows' volume" on Linux.
  Fix: one flag and text per direction; a line of its own under Units with ellipsis; "the system volume" on Linux.
  **Fixed** in 8bf6301, 0432049.
- **MAIN-10.** A refusal of the Generator page's request shows in this page's tone and source summaries (one `tone.message`
  for every page).
  **Fixed** in d2eaf2d.
- **MAIN-11.** Three messages vanish within a second: "refused here: enter a valid value for Trigger level (FS)" is hidden by
  the next state and the gateway's value is put back in the field, so the note and the entry both disappear; "Tick at
  least one output." for a source goes into `#src-state`, rewritten by the next state; "the gateway is not reachable; the
  last change was not sent" is replaced by "…; retrying" about once a second.
  **Fixed** in 3e4dfe2.
- **MAIN-12.** Texts that never clear: while the gateway is unreachable, the folded tone and source summaries keep "Playing
  1000 Hz at -20.0 dBFS …" in the accent colour and "2 playing" (against 3.1); the snapshot reply; `#counters-msg`; the
  missed frames; "The tone keeps at least one output; Stop switches it off." in grey; the spectrum heading's "1/3 octave
  bands" or "triggered" after the setting changes (`updateSpecInfo` has no else branch).
  **Fixed** in d9df225, 3e4dfe2.
- **MAIN-13.** Plain confirmations shown against Section 8.3: "Playing 1000 Hz at -20.0 dBFS (tone set)", "Off (tone off)",
  "Source 1: square, -20.0 dBFS Source 1: source set.", "No source plays. Source 1: source off." (never hidden),
  "input shared, raw" kept for good; refusals such as "reopen failed; input as before" in the same grey.
  **Fixed** in d2eaf2d. Confirmations hidden; refusals in the error colour, warnings in the caution colour.
- **MAIN-14.** Lines that explain or repeat: `#cross-info` (four lines of explanation the bubble already gives), the snapshot
  reply's trace list and folder, `#m-source`'s band repeating the summary, "Accent colour from the fallback value", "shared
  mode." at the end of `#in-line`.
  **Fixed** in 3e4dfe2.
- **MAIN-15.** Four questions use the modal `confirm()` (output, input reopen, enhancements off, closing the spectrogram): the
  plots freeze while it is open, and the gateway may drop a page that stops reading for 5 s (likely, not tested). The
  question stays decided; its form is the user's call.
  **Open.** Kept as it is: the user's choice (names section).
- **MAIN-16 (Linux).** Missing icon glyphs: the output indicator, each plot's three window buttons (`&#xE921;`, `&#xE922;`,
  `&#xE8BB;`, which become three identical boxes), nine information icons, the GLYPH table in `app.js:1748`.
  **Fixed** in 31a6b95. The icons come from "SCM Icons" where the Segoe icon fonts are missing; not yet seen in a
  render on Linux.
- **MAIN-17 (Linux).** Fixed boxes: (a) the Scope buttons row ("Stop scope", "Single trace", "Clear persistence") does not wrap
  and is about 316 of 306 px in Noto Sans, so the side column scrolls sideways (`.buttons { flex-wrap: wrap }` as
  `.proc-buttons`); (b) the 150 px lists cut many options even on Windows ("Exponential, time constant in FFT frames",
  "Linear, number of FFT frames", "Blackman-Harris (7 terms)", "Shared, Windows’ processing", "Square, triangle or sawtooth",
  "Tone 1 (the tone generator)", "Sound pressure (dB SPL, Pa)", "Waterfall (time down)", "Real part (preferred)"), only the
  device lists have titles (4.7); (c) the plot headings' text does not shrink, and the spectrum cursor readout with two
  channels and the cross-spectrum (about 78 characters) is cut on Linux at 1280 px; (d) y labels such as "-0.00004" are cut
  at the 60 px margin; (e) the equation bubbles need a math font on Linux, to be looked at.
  **Fixed** in e35f8c1, 3e4dfe2, a8cb38d, 5013f39, ced3ece. (b) shorter option names where a closed list cut them
  ("Linear, FFT frames", "Exponential, FFT frames", "Exponential, seconds", "Square, triangle, sawtooth"), each
  keeping its meaning as its title; (e) the math font list, with a math font suggested for Linux (engine/README.md).
- **MAIN-18 (Linux).** The Input and Output panels speak of Windows: with `raw_supported`, `raw_active` and `effects_known`
  false on Linux (interfaces Section 27.4) the panel says "Shared mode with Windows' processing (the device offers no raw
  input). Windows does not list this stream's effects." and the Mode list selects "Shared, Windows’ processing"; the device
  in use is PipeWire's "Default input", which has no exclusive formats, so Exclusive is disabled, and choosing a card sends
  the current shared mode with the card's identifier, which the engine refuses (27.3), answered in grey "reopen failed;
  input as before" (from the code; not tried). Fix: the gateway names the platform; the page words its line and list from
  it ("Shared (PipeWire)", "Exclusive (the card)") and hides raw on Linux; a card is sent in exclusive mode and the
  Exclusive option follows the device selected in the list. Checks: `page_logic_check.js:422-480` with Linux-shaped states.
  **Fixed** in 023bc77.
- **MAIN-19.** Names: "Blackman-Harris (4 terms)", "Blackman-Harris" and "Blackman-Harris, 7 terms" for one window across
  panels and pages; the input mode named three ways; "-20.0 dBFS" without peak or rms; "segments" against "FFT frames"; no
  separator in "…dBFS Source 1: …".
  **Fixed** in f0de6d0, eea1406. "Blackman-Harris, 4 terms" and "Blackman-Harris, 7 terms" everywhere; "FFT frames";
  "dBFS peak"; the modes "Exclusive", "Shared" and "Shared, raw", the Generator's device line included; " · " between
  joined summaries.
- **MAIN-20, a bug and smaller faults.** The Input panel folds itself at every load: `procProblem` starts as `null`
  (`app.js:1158`), so the first state folds the panel that `header.js` has just restored as open, against 17.3 item 6 (fix:
  start it as `false`); the Input and Output panels with their device lists disappear when there is no stream, so an
  engine without an input offers no way to choose one here; the "filtered" marks shift the headings; `#scope-y-val` (9
  characters) holds "±0.002 V or FS" and runs over its "+" button; `#cross-sum` keeps the old figure after Restart; the
  notes disagree on the plot's top margin (22 px in 8.3, 18 px in 9.2 and `plot.js:33`); `#status` starts in red with
  "connecting to the gateway".
  **Fixed** in 023bc77, d9df225, 3e4dfe2, fce8038. The panels stay without a stream; the marks keep their room;
  "connecting to the gateway" in the plain colour.

## Shared parts: the header, the stylesheet, plot.js, units.js, save.js, and the fonts

### A fallback for the Windows fonts

The reader measured advance widths with fontTools over the text the ten pages show at first (13 631 characters, 609
distinct labels of four or more characters), against Segoe UI Variable at weight 400 and optical size 14 (what Chrome
on Windows 11 draws at 14 px), kerning ignored (usually under about 1 %):

| Font | Width against Windows 11 | size-adjust to match | One label in twenty still wider by, at most |
|---|---|---|---|
| Segoe UI (Windows 10) | 1.005 | 99.7 % | 3.5 % (max 10.8 %) |
| Arial = Liberation Sans, Arimo | 1.024 | 97.7 % | 7.5 % (max 17.1 %) |
| Tahoma | 1.020 | 98.0 % | 6.4 % (max 17.3 %) |
| Ubuntu (2011 design) | 1.026 | 97.5 % | 4.2 % (max 12.2 %) |
| DejaVu Sans | 1.153 | 86.8 % | 4.8 % (max 13.8 %) |
| Calibri = Carlito | 0.922 | 108.5 % | 3.6 % (max 12.6 %) |
| Noto Sans (what the Linux machine draws) | about 1.06, an estimate from Open Sans's widths, not measured | about 94 % | not measured |

Windows 10 and 11 differ only in the digit "1": Segoe UI Variable's default "1" is proportional (0.378 em), Segoe UI's
tabular (0.539 em); with `font-variant-numeric: tabular-nums` the two are equal on every label (largest ratio 1.0000).
So "Segoe UI's widths" means Segoe UI Variable's with tabular figures, and `tabular-nums` on `body` is part of any fix
(it also keeps digits still in sentences).

Chrome on Linux accepts a fontconfig substitute for a named family only if its name matches or it is on a short list of
metric-compatible pairs (Arial and Liberation Sans, Calibri and Carlito, …); Segoe UI is not on it, so the pages fall
through to `system-ui` and `sans-serif`, the fontconfig default, probably Noto Sans (reasoning from Chromium's matching,
to be confirmed in the browser). A fallback placed after "Segoe UI" and before `system-ui` is therefore reached.

- **Text, option 1 (recommended by the reader): ship Selawik.** Microsoft's own fallback for Segoe UI under the SIL Open
  Font License 1.1, described by Microsoft as metrically compatible with Segoe UI (to be measured). Three weights as
  WOFF2 in `frontend/web/fonts/` with the licence text, an `@font-face` family "SCM Text" after "Segoe UI" in the stack,
  `font-display: block` (no swap shift), a `unicode-range` from its character map so that Windows never fetches it.
  Optional gateway changes: the `font/woff2` MIME type and caching for `fonts/`. Needs the font downloaded (the user's
  permission).
- **Text, option 2: resize the local fonts.** `@font-face` families over `local()` Noto Sans, Liberation Sans and DejaVu Sans
  with the `size-adjust` of the table. No new files; one label in twenty still 4-8 % wider than on Windows, up to 17 %;
  DejaVu's glyphs shrink visibly; Noto Sans's value must be measured first.
- **Monospace (optional).** The `ch`-sized boxes follow their font; fixed-px places (plot headings, meter panels, canvases)
  do not: DejaVu Sans Mono's "0" is 2.8 % wider than Cascadia Mono's, Ubuntu Mono's 14.7 % narrower. Cascadia Mono (OFL
  1.1) can be shipped the same way; the canvases redraw once it has loaded (guarded for the Node checks).
- **Icons.** Nine private-use code points are used (U+E946 Info on 96 buttons, U+E74F and U+E767 for the output, U+E720
  microphone, U+E921/E922/E923 window buttons, U+E8BB close, U+E713 settings); both Segoe icon fonts hold all nine, with
  every glyph advancing 1 em. Recommended: a small "SCM Icons" font with the same code points and metrics, built by a
  script (`frontend/tools/make_icon_font.py`) from Microsoft's Fluent UI System Icons (MIT licence), placed after the
  Segoe fonts in every icon stack with a `unicode-range` of the nine; no HTML or JS change, the checks comparing glyph
  text keep passing, Windows never fetches it, and it also keeps a Nerd Font's unrelated logos (U+E700-E8EF) from taking
  over. Alternatives: inline SVG (about 115 markup edits and three checks rewritten), or plain-text fallbacks behind a
  font-detection class (works, looks worse). Needs the icons downloaded (the user's permission).
- **Math.** The 28 MathML bubbles and the Impedance page's equation need a font with an OpenType MATH table (Cambria Math on
  Windows). First `fc-list ':lang=und-zmth' family` on the Linux machine; then either that font in a `math` rule, or a
  shipped STIX Two Math or Noto Sans Math (OFL 1.1).
- **Still to measure:** Selawik's widths, tabular "1", vertical metrics, character map and file names; what Chrome on Linux
  draws now and after the change (CDP `CSS.getPlatformFontsForNode`, worth a check in `pages_header_check.py`); that
  Windows fetches no font file; `generator_render_check.py` on both systems; `fc-match sans-serif`, `fc-match monospace` and
  the private-use and math font lists on the Linux machine.

### Findings

- **SHR-1.** The header is one wrapping flex row, so its number of lines follows the status text, the clipping badges and
  the Stop reply (measured in Segoe UI at 1280 px, room 1264 px: main page with "running" 1161 px, with both badges 1347
  px, with "running, with breaks in the input (see the counters)" 1427 px, with "the gateway is not reachable; the last
  change was not sent" 1471 px; in DejaVu Sans even "running" needs 1336 px). With every slot reserved one line would need
  about 1490 px, so a second line is unavoidable at 1280 px. Fix: make it permanent: row 1 the title, the links, the output
  icon and Stop output (about 1100 px on the main page); row 2 the status (taking the room left, ellipsis, title), the two
  badges in reserved room (`visibility`), the Stop reply in a fixed slot. It still wraps in a narrow window, which then
  depends on the window width only. This changes usability review 4.3 ("the header wraps whole items"): the user's
  decision. The extra 22 px leaves the main page at 1280 × 720 with 652 px for 564 px of plots (arithmetic).
  **Fixed** in 8ee957d. Two rows on every page; row 2 holds the status, both badges and the Stop reply in rooms of
  their own.
- **SHR-2.** The Stop reply appears right of the button in a right-aligned group, so Stop output, the icon and the badges
  jump left by 96 to 155 px and back after 5 s; a second click lands on the icon or the message.
  **Fixed** in 8ee957d. The Stop reply has a fixed slot at the right end of row 2, so Stop output and the icon never
  move.
- **SHR-3.** The Calibration page's header puts the output icon before the badges, unlike the other nine pages.
  **Fixed** in d9df225.
- **SHR-4.** The units warning (`units.js`) becomes a third item in the `.form` grids, shifting every later label and field
  by one cell (on the lock-in page "Strip chart shows" moves into the field column), wraps the generator's paragraph and the
  meters' toolbar, names Windows' volume on Linux, and the Units select widens when "Sound pressure (dB SPL, Pa)" is added.
  Fix: each page passes a reserved element; `visibility` and a title; a fixed select width; "the system volume" on Linux.
  **Fixed** in 8bf6301, 0432049, 58875a9, b8f9eca, a8cb38d. The Units list is 11 em wide and its longest option,
  "Pascals (dB SPL, Pa)", fits also in the 150 px form columns.
- **SHR-5.** The snapshot reply has no room, never clears, and lists every trace and the folder. Fix: one reserved line with
  title; the visible text "Took snap-20261210-162038."; whether it clears after 5 s is the user's call.
  **Fixed** in e35f8c1, 4840a72, 3e4dfe2, a8cb38d. One reserved line with title and a short text on every page; "Took
  <name>." clears after 5 s (the user's choice), a refusal stays.
- **SHR-6.** A request one page sent and the gateway could not read is shown on every page (usability review 2.8 decided
  that), in the Stop reply's slot, in grey, again at every page load however old, and in Python's words ("(ValueError:
  invalid literal for int() with base 10: 'abc')"). Fix: the gateway answers the sending page alone (it knows the
  connection), the page shows it under the panel that sent it, in plain words. Against usability review 2.8: the user's
  decision.
  **Fixed** in d2eaf2d. The gateway tags the reply with the sending page; the Generator and Filters pages show it
  under their panels, the header no more.
- **SHR-7.** Without Segoe UI the text has no fallback of its widths (above).
  **Fixed** in 31a6b95. Selawik as "SCM Text" after the Segoe fonts, its widths measured; not yet seen in a render on
  Linux.
- **SHR-8.** The icon glyphs have no fallback, and four icon stacks end without a generic family (above).
  **Fixed** in 31a6b95. "SCM Icons" after the Segoe icon fonts in every icon stack (`--icons`); not yet seen in a
  render on Linux.
- **SHR-9.** Windows 10 and 11 set "1" at different widths; `tabular-nums` makes them equal (measured).
  **Fixed** in d9df225.
- **SHR-10.** The Impedance schematic's text uses `"Segoe UI", sans-serif` of its own (`impedance.css:14`).
  **Fixed** in 31a6b95.
- **SHR-11.** No `math` font rule for Linux.
  **Fixed** in 5013f39, ced3ece. The math font list of LCK-19; no math font shipped (the user's choice), one suggested
  for Linux in engine/README.md.
- **SHR-12.** The monospace font differs on Linux (optional fix above).
  **Open.** Kept as it is: DejaVu Sans Mono on Linux, no overflow in the Linux renders (the user's choice).
- **SHR-13.** One Escape closes both an information bubble and the dialog under it (generator, Sweeps): `header.js` listens in
  the bubbling phase without `preventDefault`. Fix: listen in the capture phase and prevent the event when a bubble closes.
  **Fixed** in d9df225.
- **SHR-14.** Browsers without the Popover API (Firefox before 125, Safari before 17) show every bubble's text inline. Fix:
  `.info-pop { display: none } .info-pop:popover-open { display: block }`, and the text as the icon's title there.
  **Fixed** in d9df225.
- **SHR-15.** `genfilter.js:66` holds the raw private-use character instead of `""`.
  **Fixed** in d9df225.
- **SHR-16.** Page names differ between links, headings and window titles ("Filters" opens "Sound card input filter", "FRA"
  opens "Frequency response"; "Sound card" prefixes on four headings); the main page's long heading is a large part of
  SHR-1's width.
  **Fixed** in 9dc323a. Each page's heading and window title are its link's name.
- **SHR-17.** A lost connection is worded four ways ("Could not reach the gateway.", "No connection to the gateway", "The
  gateway is not reachable.", "the gateway is not reachable; retrying").
  **Fixed** in 8ee957d. One wording: "The gateway is not reachable" ("…; retrying", "…; the last change was not
  sent").
- **SHR-18.** Remove and Close look three ways ("×", the word "Remove", the ChromeClose glyph); "Settings…" against the
  Setting glyph.
  **Fixed** in f0de6d0. "×" titled "Remove …" removes an item (meter panels, trend traces, filter blocks, response
  curves); the Close glyph closes only plot panels; "Settings…" as text.
- **SHR-19.** "(see the counters)" on every page points to counters only the main page shows.
  **Fixed** in 8ee957d. "running, with breaks in the input"; the counts are in the status line's title.
- **SHR-20.** The notes lag the code: interfaces 8.3 lists six pages; the plot's top margin is 22 px in 8.3 and 18 px in
  9.2 and `plot.js`; the minimum plot height is given as about 180, 200 and 170 px plus padding.
  **Fixed** in 7786d3d, 168ae35. Section 8.3 lists the ten pages; the top margin reads 18 px (20 px on the lock-in
  page); the minimum plot height reads about 180 px with padding everywhere.
- **SHR-21.** `#cal-files` twice in `style.css`; `.fra-header { flex-wrap: wrap }` left from before 4.3; page-only rules in the
  shared stylesheet.
  **Fixed** in d9df225, 8ee957d, 096e17e. The duplicate rule and .fra-header are gone; the rules one page uses live in
  that page's stylesheet.

## Values that move their columns, spill or resize the digits (layout review)

After the main page's measurements tables and the Lock-in tables were given a fixed layout (interfaces.md, Section
9.4), the user asked for the code to be reviewed for the same kind of fault, the meters' digit display included. These
findings come from reading the code of every table and number box; the ones marked "to confirm" need a render.

- **LAY-1 (shared, the root of several below; fixed: `fnum` and `fitText`, interfaces.md, Section 9).** `fnum` (plot.js, copied in lockin.js) gives a value a box of a fixed
  width, but a value that needs more room widens its box (interfaces.md, Section 9: "a value that needs more room
  widens its box rather than being cut"), the opposite of the fit-in-place rule the tables now follow (fewer decimals,
  then scientific notation, the full value in the tooltip). It is used 53 times on 9 pages: the meters' values, the
  meters' harmonics table, the Lock-in page's PLL, fast-demodulator and controller lines, the main page's largest
  tones, the FRA and Sweeps cursor readouts. Proposal: keep every box at its width and fit the value in it, as
  `mtFit` does, the full value as the box's title.
- **LAY-2 (Meters; fixed).** The digit size of a meter is fitted from the widths of its number box and its unit in
  characters (`--num-ch`, `--unit-ch`; meters.html). The unit's width is the length of the unit shown, which changes
  with its prefix (V to mV, Pa to mPa), and the box widens for a value beyond its unit's range (LAY-1): on a meter
  narrow enough for the fit to bind, the digits change size when the prefix changes or a value runs out of range.
  Proposal: the unit's width from the longest unit the setting can show, its prefix counted; the box's width fixed by
  the unit (LAY-1).
- **LAY-3 (Meters, harmonics table; fixed).** An automatic layout whose Fundamental cells carry their unit ("dBFS", "dBV",
  "dB SPL": 3 to 6 characters, different per channel with a calibration), and whose boxes widen (LAY-1): the columns
  move with the calibration and with values out of range. Proposal: the fixed layout of Section 9.4, the unit in the
  heading where the channels share it.
- **LAY-4 (Impedance, spot readings table; fixed).** The columns are sized in characters of the system font at 12 px
  (`col.imp-sc-val` 11ch) for numbers drawn in the monospaced font, less 10 px of padding: values of 10 to 12
  characters ("-123.45 mΩ", "-179.123 °", "1.2345e+15 Ω") spill into the next column, as the Lock-in table's did.
  Proposal: as the Lock-in tables (Section 9.4).
- **LAY-5 (Impedance, cursor table; fixed).** A fixed layout 100 % wide whose value cells do not wrap and do not
  clip: in a narrow window a long value spills into the next label. Proposal: clip the value cells and size the
  columns for the values (as LAY-4).
- **LAY-6 (Generator, output readout table; fixed).** One column per output, an automatic layout and values written without
  a fitted width: the same pattern as the main page's measurements tables before Section 9.4 (a long value moves the
  columns; many outputs overflow the panel). Proposal: the same layout and code as those tables.
- **LAY-7 (main page's engine panel; Generator's output counters; fixed).** The stream counters are written as raw numbers
  into an automatic layout, so the columns shift as a count gains a digit. Proposal: a value column of fixed width,
  wide enough for the largest count shown (12 characters).
- **LAY-8 (Filters, readouts; fixed: a settling time of 1.234 s, "1234.567 ms", needed 11 of the 10 characters a column holds).** The readouts carry their unit in each cell ("12345.6 Hz", "-3.01 dB"), in
  a table of two columns; a long value may widen a column. To check by a render before any change.
- **LAY-9 (Files; the user chose the ellipsis; fixed).** A recording's or snapshot's name never wraps (the user's rule, interfaces.md,
  Section 9), so a long name widens the table beyond its panel. With clipped text now shown whole on hover (Section
  9.6), the names could be cut with an ellipsis instead; that changes the user's rule, so it is theirs to decide.

## Names and labels for the user to decide

The findings below change what the pages call things or how a control works, which the user decides (usability review,
Section 6: one name for one thing; a button names what it acts on). Each row gives today's text and a proposal; nothing
here is built until the user chooses.

The user took the proposals, to be corrected later where they dislike one: SHR-16 in ece5c1d; LCK-26, IMP-25, IMP-26,
IMP-34, FLT-13, FLT-17 and CAL-11 in 4bb9a35; GEN-23, FRA-17, MAIN-19, SWP-21 and SHR-18 in f0de6d0 and eea1406, with
the contract in c2d2bc5, and the gateway's warnings for GEN-23 and SWP-21 in 231b46a; IMP-27 in 4bb9a35. FLT-13 names no
instrument; FLT-17 took "Switch off"; CAL-12 is moot. The rows that read "Keep, or …" are kept as they are (LCK-32 and
CAL-26, MTR-24 and MAIN-15, GEN-7, SWP-20).

| Finding | Today | Proposal |
|---|---|---|
| SHR-16 | Headings and window titles "Sound card scope and spectrum", "Sound card lock-in", "Sound card meters", "Sound card input filter", "Frequency response"; window title "Sound card generator", "Sound card files" | Each page's heading and window title as its link: "Scope and spectrum", "Generator", "Lock-in", "FRA", "Sweeps", "Impedance", "Meters", "Files", "Filters", "Calibration" |
| GEN-23, FRA-17, IMP-27, SWP-21 | The signal a measurement plays: "FRA excitation" (Generator), "Stimulus" (FRA), "Drive peak (dBFS)" (Impedance), "Start level (dBFS)" (Sweeps, peak not said) | "Stimulus" everywhere: "FRA stimulus" for the Generator's row, "Stimulus peak (dBFS)" on Impedance, "Start level, peak (dBFS)" on Sweeps |
| FRA-17 | "Input 1 / generator", "Gain is relative to the generator." ("generator" names the tone generator elsewhere) | "Input 1 / stimulus", "Gain is relative to the stimulus." |
| GEN-23 | The FRA's notes name "tone 1", "source 5"; the Generator's rows say "Tone generator", "Source 5"; the readout table "Out 1" | The rows' names in the notes ("the tone generator", "Source 5"); "Output 1" in the table |
| MAIN-19 | One window named "Blackman-Harris (4 terms)", "Blackman-Harris" and "Blackman-Harris, 7 terms"; "segments" against "FFT frames"; "-20.0 dBFS" without peak or rms; the input mode named three ways | "Blackman-Harris, 4 terms" and "Blackman-Harris, 7 terms" everywhere; "FFT frames"; "-20.0 dBFS peak"; one set of mode names ("Exclusive", "Shared", "Shared, raw") |
| SWP-21 | Lower-case "tone", "raw", "input 2" in the result line; clipping named three ways; "ohm" from the gateway | Capitalised as labels ("Tone", "Raw", "Input 2"); "Clipping" only; "Ω" |
| IMP-25 | "Input 1" and "input 2" for U1 and U2 in definitions, warnings and gateway texts; "the input used as U1 was 0"; "44100" without unit; "mic" | "U1" and "U2" where the role is meant, "input n" only for a channel; "U1 was input 1"; "44100 Hz"; "Mic" |
| IMP-34 | "Calibration", "Calibration sets" on the Impedance page, which are not the Calibration page | "Fixture calibration", "Fixture calibration sets" |
| CAL-12, LCK-26, IMP-26 | Buttons named only by their verb: four "Set" and three "Off" (Lock-in), "Stop" for the PLL beside the header's "Stop output", two "Save CSV" and two "Export" and "Start"/"Stop" (Impedance), "Set K", "Set", "Set" in one Calibration row | The verb and its object: "Set demodulator", "Demodulator off", "Start PLL", "Stop PLL", "Set controller", "Controller off"; "Save result CSV", "Save spot CSV", "Export set", "Start spot", "Stop spot"; "Set from calibrator", "Set from sensitivity" (moot if the Sound pressure panel is split off, CAL-1) |
| SHR-18 | Remove and Close drawn three ways: "×", the word "Remove", the Close glyph; "Settings…" against the Setting glyph | "×" with a title "Remove …" for removing an item; the Close glyph only for closing a plot panel; "Settings…" as text everywhere |
| FLT-13 | Presets "ac coupling at 1 Hz, first order (the corner of HP's analysers)", "ac coupling at 4.1 Hz, second order (like the APx515's)", "audio band, 20 Hz to 20 kHz (fourth- and eighth-order Butterworth)" (gateway texts) | "AC coupling, 1 Hz", "AC coupling, 4.1 Hz", "Audio band, 20 Hz to 20 kHz", the reasons behind an information icon; whether the two instruments are named there at all is the user's call |
| FLT-17 | "All off" acts at once, unlike every other control, and switches off only the selected channel | "Switch off" ("Switch off input n" with a channel chosen), titled "Acts at once"; or untick both sides and leave it to Apply |
| CAL-11 | "Tone on" and "Off" per output row; Off on any row stops tone 1 wherever it plays and moves it to that row | One button per row, "Start tone"/"Stop tone" from the state as on the main page, a question before tone 1 moves from another output, Off sent without moving it |
| LCK-32, CAL-26 | Bubbles cite the plan ("(Eq. 42 of the plan)", "(plan, Eq. 77)", "(plan, Eq. 79)") | Keep, or drop the plan's equation numbers from the pages |
| FRA-17 | U+2212 in "Unstable at −180°" (interfaces Section 21.1 spells it so; Section 9 asks for a hyphen-minus) | "Unstable at -180°" |
| MTR-24, MAIN-15 | Modal `confirm()` questions (Meters' Reset, Default panels and trend Clear; the main page's output, input reopen, enhancements off, closing the spectrogram) | Keep, or a non-modal question in the page beside the button |
| GEN-7 | The sum strip's clipped count grows by a digit and moves Σ and the limiter curve | Keep, or a fixed box for six digits, which widens the strip past the buses with two outputs |
| SWP-20 | Curve colours repeat after six inner sweeps | Keep, or a point marker per cycle of six |

## The rendered pass

The audit above read the code. This pass looked at the pages themselves, at the user's request: the engine (both
streams in shared mode, nothing played) and the gateway built from main at a29060a, every page in a headless Microsoft
Edge with a fresh profile, at 1536 x 864 (a 1920 x 1080 screen at 125 %) and at 1100 x 760, as each page opens and
with every folded box open (`scripts_archive/ui_audit_render/render_pages.py`). The computer was the Windows test
computer, its built-in microphones on the input and its speakers on the output. No measurement was run, so the
results' panels were seen empty; the findings below are about what a user sees before and around a measurement. Each
names the pages and window sizes where it was seen, what was seen, the cause where the code shows it, and a proposal.
The user asked for all eighteen to be fixed; each ends with its fix.

- **REN-1, a regression.** The time axes of the main page's scope (span 10 ms) and the Generator's output in time
  (5 ms) are labelled -1, 1, 3, 5, 7, 9 ms and -0.5, 0.5 … 4.5 ms, at both sizes: the trigger's 0 has a grid line but
  no label. Cause: since 4951957 (the axis drawn from the trigger position) the grid starts at the left edge,
  $x_0 = -0.1 \cdot \mathrm{span}$, and every second line is labelled (`app.js:282-285`, `generator.js:1622-1625`).
  Proposal: grid lines at the multiples of span/10 counted from the trigger, labels on the even ones (0, 2, 4 … ms),
  whatever the trigger position.
  **Fixed** in dbccc25. Grid lines on the multiples of a tenth of the span counted from the trigger, the even ones labelled: 0, 2, 4 … ms on the main page's scope and 0.0 to 4.0 ms on the Generator.
- **REN-2.** The Filters page's phase plot is labelled 150, 50, -50, -150 degrees, without 0, at both sizes. Proposal:
  multiples of 90° (or of 45° for a small range), with 0 always labelled.
  **Fixed** in dbccc25. Labels at multiples of 45°, 90° or 180°, eight lines at most: -180, -90, 0, 90, 180 for the default range.
- **REN-3.** In both runs the input gave no usable samples, and four pages said so four ways, none of them why: the main
  page's levels -∞ and its spectrum and spectrogram "no data"; the header "running, with breaks in the input" at
  1100 px and nothing at 1536 px; the Meters page "no data since 13:21:50: nothing from the engine" (in red, twice:
  REN-18); the histogram 0 samples. The cause was not established; Windows' microphone access switched off for desktop
  programs would give exactly this. Proposal: one header status for an input that has given nothing or only zeros for
  2 s ("Input: silent, all samples zero; Windows' microphone access may be off"), and the plots saying "input silent"
  rather than "no data".
  **Fixed** in 9c54a2b. The gateway starts a clock when every channel's newest quarter second is exactly zero and, after 2 s, says "input silent: every sample zero" in the header with the likely causes in its tooltip; the main page's empty plots then say "input silent". Checked in page_logic_check.js; not yet seen live, since the microphone gave sound in the later runs.
- **REN-4.** The Generator's Preview settings cut their values at both sizes: "Blackman-Harris, 7 t…", "None (latest
  FFT fram…", "Output 1, rising edg…"; at 1100 px the preview's pane also scrolls sideways. Proposal: the settings
  column as wide as its longest value (about 200 px), or shorter option texts.
  **Fixed** in cbbe00f. The Preview fields 210 px wide; every value shows whole.
- **REN-5.** The Generator's output spectrum heading reads "ENBW 15.42 Hz,   1 FFT frames averaged": "frames" with 1,
  and a comma before a wide gap (`generator.js:1801`). Proposal: "1 FFT frame averaged", the parts joined by " · " as
  in the main page's spectrum heading.
  **Fixed** in dbccc25. "FFT frames averaged 1", the count last in its box (left-aligned since e90f335, ACT-5).
- **REN-6.** The y scale of the Generator's output in time and of the Lock-in's strip chart reads "y − Auto + Auto": the
  value box says Auto and so does the button beside it. The main page's scope shows the range in force ("±1 FS") and
  the button Auto. Proposal: the box shows the range in force, greyed while it follows the trace.
  **Fixed** in dbccc25. The box shows the range in force, greyed, or "–" before any trace.
- **REN-7.** At 1100 px an information icon touches the text after it: "Output in time ⓘx" (Generator) and "Strip
  chart ⓘSave CSV" (Lock-in). Proposal: the heading's usual gap after the icon.
  **Fixed** in 9c54a2b. 3 px more after an icon in a heading: the gaps measured 9 and 15 px.
- **REN-8.** The Lock-in's Demodulators table and its table of means under the strip chart show only their headings
  while no demodulator is set. Proposal: one line in the empty table, "No demodulator set: set one at the right."
  **Fixed** in cbbe00f. The empty row and the hidden statistics table from the first paint, before any lock-in message.
- **REN-9.** At 1100 px the Lock-in's Demodulators table scrolls sideways with its "Input, reference" and "State"
  columns out of view, and "no lock-in output yet" spills out of the X-Y plot's square and the phasor's circle.
  Proposal: the table's widest columns wrap at this width; the empty plots' text in two lines or shorter ("no output
  yet").
  **Fixed** in 9c54a2b. Under 1300 px each demodulator's "Input, reference" and State go to a second line, so the table fits; the square plots' empty text wraps onto two lines.
- **REN-10.** At 1100 px the Impedance page falls to one column whose fields sit at the far right, about 900 px from
  their labels, and its plots start below the first screen; at both sizes the reference resistor's "alone" list falls
  to a line of its own under the field. Proposal: in one column the form keeps its width (fields beside their labels);
  the list beside the Ω.
  **Fixed** in cbbe00f. One-column forms keep their fields beside their labels; R's list beside the Ω (the label on one line since e90f335, ACT-11).
- **REN-11.** At 1536 px the Impedance page's fixture calibration squeezes its legend ("where …") into a narrow column:
  each definition wraps to three or four lines and the list runs past the window; at the bottom of the left column
  "Start spot" and "Stop spot" are half cut. Proposal: the legend's two columns over the panel's whole width, or the
  legend behind its information icon.
  **Fixed** in cbbe00f. The legend's definitions get 13 em and its values wrap. "Start spot" at the column's bottom is the column's scroll, not a fault.
- **REN-12.** At 1100 px the Calibration page's Response curves table scrolls sideways: "Outside its range" is cut and
  the Boost limit, Apply and × are out of view; the target plot is cut at the right. Proposal: the curve's file and
  "From FRA" on a second line of the row at this width.
  **Fixed** in 9c54a2b. The curve's file box behind a "Load file…" button, the curve's name 8 em, and narrower boxes and padding under 1300 px: the row fits.
- **REN-13.** At 1100 px the Sweeps page's Run bar covers the last row of the settings column: the "Into (Ω)" field
  shows through behind Run, Cancel and Save CSV. Proposal: the bar with the panel's background and the column ending
  above it.
  **Fixed** in 9c54a2b. The sticky button bar takes the panel's colour over the page's, opaque; nothing shows through.
- **REN-14.** The Files page's snapshot links lose their underscores in the underline: "lockin_stream.csv" reads
  "lockin stream.csv". Proposal: `text-underline-offset` of 2 px on links, so the underscore shows.
  **Fixed** in cbbe00f. Links underlined 3 px below the text; "lockin_stream.csv" shows its underscore.
- **REN-15.** The Record panel's Folder and Name boxes cut their values at both sizes ("C:\Users\…\soundcar", the
  placeholder "rec-yyyymmdd-hhmms…"). Proposal: these two boxes on the panel's whole width with the label above, and
  the whole value as the title.
  **Fixed** in cbbe00f. Folder and Name over the form's width, their labels above, the whole value as the title.
- **REN-16.** On the FRA page "Normalize at 1 kHz"'s tick box sits in the middle of the field column, while the
  Stimulus outputs' boxes start at its left edge. Proposal: every tick box at the field column's left edge.
  **Fixed** in cbbe00f. A tick box in a form starts at its field column's left edge.
- **REN-17.** The Filters page's Readouts wrap their labels at 1536 px, and "Low-pass rise, 10 to 90 % (ms)" splits
  "%" from its number. Proposal: non-breaking spaces in "10 to 90 %" and "-3 dB", or a wider label column.
  **Fixed** in cbbe00f. Non-breaking spaces keep "10 to 90 % (ms)" and each unit with its word.
- **REN-18.** The Meters page repeats one message in two places: "no data since 13:21:50: nothing from the engine"
  under the toolbar and inside the trend plot. The user's rule is one place for each message. Proposal: only under the
  toolbar, the plot keeping "Waiting for values".
  **Fixed** in cbbe00f. Said once, on the toolbar's line.

## The active pass

The rendered pass saw the pages before any measurement. At the user's request this pass drove them as a user would,
with the engine and gateway built from the fixes above, the sound going from the Windows test computer's speakers to its
microphones through the air (`scripts_archive/ui_audit_render/render_active.py`): the tone started; the Generator and
the Meters seen with it; a lock-in demodulator set; a high-pass applied; a stepped sine of 12 points and a 1 s sweep on
the FRA page; a level sweep of 6 steps; an impedance sweep of 10 points; then every page at 1100 x 760. Each finding was
fixed on the same branch and the run repeated to see it fixed.

- **ACT-1.** The FRA page showed the Impedance page's measurement (run 3, "Input 2 / Input 1", 20 Hz to 20 kHz,
  800 ms/point) as its own result, beside settings that did not match it: the impedance service starts its sweeps on
  the same FRA engine. **Fixed** in e90f335: the gateway keeps the runs the impedance service started and marks their
  `fra_status` and `fra_result` with `"origin": "impedance"`; the FRA page keeps its own result and says "The Impedance
  page is measuring (run N); its result is on that page." while it runs.
- **ACT-2.** During a stepped sine the plots' frequency axis spanned only the points measured so far (100 to 500 Hz
  after five steps) and rescaled with every step. **Fixed** in e90f335: while the run measures, the axis spans the band
  it was started with.
- **ACT-3.** "Measured 5 of 13 steps." for 12 points asked: the 13th is the 1 kHz reference of a normalized run.
  **Fixed** in e90f335: "… steps: the points asked for and the 1 kHz reference." **Changed** at the user's request:
  the line reads "Measured 5 of 13 steps." and that explanation is in its title.
- **ACT-4.** The sweep's gated phase held the path's delay (16 ms through the air) and ran to -70 000°. **Fixed** in
  e90f335: a new gate's phase is relative to the impulse's peak by default (the box stays for the user to clear); the
  phase then stays within about -2000° over the band, what is left being the peak's position to a whole frame.
- **ACT-5.** The Generator's "FFT frames averaged     1": the count's box, right-aligned, stood apart from its words
  (from the REN-5 fix). **Fixed** in e90f335: that box left-aligned.
- **ACT-6.** At 1100 px the Generator's "Output in time" heading cut "Save CSV". **Fixed** in e90f335: under 1300 px the
  preview's headings wrap their scale controls to a second line.
- **ACT-7.** The Meters page left a blank band of about 170 px between its four meters and the trend plot: the meters'
  grid grew to fill the column. **Fixed** in e90f335: the grid is as tall as its cards, up to the room there is.
- **ACT-8.** A meter's title "Ch 1 · Peak freque…" was cut. **Fixed** in e90f335: cards at least 230 px wide.
- **ACT-9.** The Lock-in's X-Y plot drew the x axis's first label under the y axis's lowest at the corner. **Fixed** in
  e90f335: the first bottom label starts at the corner, the last ends at the other.
- **ACT-10.** The Filters page's impulse response of a 20 Hz high-pass showed 640 µs (32 frames), its unit spike at
  t = 0 setting the scale, while the filter settles in 191 ms. **Fixed** in e90f335 and 2d97ba2: a first sample more
  than ten times all that follows is a direct term; the gateway then judges the length by the tail (4000 frames, its
  cap, for this filter; the reference data's case 4 updated) and the page scales to the tail, the spike clipped and its
  value written in the free corner.
- **ACT-11.** The REN-10 fix made "Reference resistor R" wrap to two lines on the Impedance page. **Fixed** in
  e90f335: the label on one line, the field 4.5 em.
- **ACT-12.** At 1100 px the Calibration curves' row still scrolled sideways by a few pixels. **Fixed** in e90f335:
  narrower cell padding under 1300 px.

## Floating dialogs under the sticky button bars (the user's report, every page with such a bar)

The user reported that the Lock-in page's Set demodulator and Demodulator off showed over the floating windows. The
floating windows are the non-modal dialogs (`dialog.floating` in `style.css`): the gear's Settings dialog and the preset
windows on every page, and the knob, FFT, input-controls, generator and sweeps dialogs. A dialog opened with `show()`,
as these are (settings dialogs are not modal, so that the page stays in use), is not in the browser's top layer as
a modal dialog or a popover is; it was positioned (`position: fixed`) with no z-index, so every positioned element with a z-index
above 0 was painted over it. Two such elements lie in the pages: the sticky button bar at a panel's foot (REN-13; the
rule `.buttons:has(> :is(#fra-start, #sw-start, #f-apply, #imp-measure, #li-set, #rec-start, #tone-toggle, #src-start,
#imp-spot-start))`, z-index 2), and the main page's measurement table's sticky labels (z-index 1). The fault therefore
was not the Lock-in page's alone: the FRA's Start, the Sweeps' Run, the Filters' Apply, the Impedance page's Measure and
the Files page's Record showed over the dialogs the same way.

**Fixed** in c390f38a: `dialog.floating` takes `z-index: 10`, above both, and below the splitter's guide (1000), which
shows only while a splitter is dragged. The information bubbles are popovers, in the top layer, and were not affected.
`scripts_archive/dialog_stacking/dialog_stacking_check.py` opens the Settings dialog over each bar's first button in a
headless Microsoft Edge and asks which element is on top at the button's centre: with the style sheet of the commit
before, the button on the Lock-in, FRA, Sweeps, Filters, Impedance and Files pages; with the fix, the dialog on all
six. On the main page Tone was not shown without a running engine, so that page gave no reading either way; the same
rule covers it. A screenshot of the Lock-in page before and after showed the two buttons over the dialog and then under
it.

## The levels of inactive inputs in the main page's Input panel (the user's report)

The user reported that the levels table in the main page's Input panel (Ch, Peak, RMS, Headroom) showed every channel
of the input stream, where it should show only the channels selected in the global settings. Those are the active
inputs of the Settings dialog (interfaces.md, Section 41.9; framework_plan.md, Sections 145.11 to 145.13), which bound
the scope's and the spectrum's ticks and every list of an input. `showInputLevels` (`frontend/web/app.js`) built a row
for every entry of `state.input.levels`, one for each channel of the stream, and was never given the active list.

**Fixed** in 54ae2f5b: the table lists the active inputs alone, each under its own channel number, and every channel
while the gateway holds no list; a list that names none of the stream's channels leaves every channel shown rather
than an empty table (the dialog keeps one input active, so it does not arise). interfaces.md Sections 28.7 and 41.9
say so. `page_logic_check.js` checks the table with input 1 active alone (channel 1 listed), input 2 alone (channel 2,
under its own number), both, and no list (both); all 32 page check programs pass.

## The scope's Draw list and the Meters page's peaks (framework_plan.md, Section 155.11)

Section 155.11 added controls to two pages; they were checked against this audit's rules before they were merged, and
none adds a finding.

- **The main page's Draw list** gains Auto, the new default, and Auto and dots before Lines and Dots. The list keeps its
  place in the Scope panel's form, whose column of fields is as wide as before, so that no field moves; what each
  option does is behind the list's information icon, and the options' names stay short. No message was added.
- **The Meters page's group Peaks** is a label and a gear in the toolbar's wrapping row, after Update every. Like every
  item of that row it moves the row's break point by its width, about 70 px, but it never changes while the page runs,
  so no message moves anything (MTR-1 to MTR-5).
- **The popup Peaks from** is a floating dialog, not modal: opened with `show()` below the gear and inside the window,
  dragged by its title bar, shut by its close glyph or Escape, with the focus on its title when it opens rather than on
  its information icon. It holds three radio buttons with short names; the accuracy, cost and lag of each are behind
  the information icon in its title bar.
- **The names** True peak, True maximum, True minimum, True peak to peak, True crest factor and True peak hold replace
  the readings' names while the peaks are not the samples'. Rendered in a window 1000 px wide, whose cards are about
  240 px wide, the longest titles, "Ch 1 · True peak to peak" and "Ch 1 · True crest factor", fit whole; a narrower card
  cuts them with an ellipsis and the whole name in the tooltip, as every panel title is cut.
- **OVER** stands after a Peak panel's title in the error colour, as CLIP does, and never with it, since the flag needs
  an interval without a sample at full scale; "Ch 1 · True peak OVER" fits the card whole.
- **The refusal** of a choice shares the reply cell of the interval's and the reset's refusals (`#mt-msg`), so that the
  status strip keeps its two lines, and only the page that asked shows it (decision 4).

`meters_page_check.js` and `page_logic_check.js` check them as plan Section 155.11 says;
`scripts_archive/scope_peaks_build/render_peaks_pages.py` rendered both pages from a static copy in a headless Edge,
without a gateway, the popup open at 1500 px and shut at 1000 px.

## The 3D waterfall window's View list, gimbal button and Reset view (framework_plan.md, Sections 156.13 to 156.15)

Section 156.13 added controls to the 3D waterfall window and a list to the Settings dialog; they were checked against
this audit's rules before they were merged, and none adds a finding.

- **The Settings dialog's 3D waterfall drawing** stands under Spectrogram drawing in the Display section, a label and
  a list of the same three choices; what each does is behind the section's information icon.
- **The View list** is the Look panel's last field, after Floor, with two short options, Oblique and Perspective; the
  panel's column of fields keeps its width, so that no field moves. Reset view stands under it in the panel's row of
  buttons, disabled unless the perspective view is drawn, as Angle is disabled while it is.
- **The gimbal button** stands at the right of the plot's heading, where the other pages' zoom tools stand
  (`zoom-tools`), with a drawn gimbal (a circle, two ellipses across it and a dot, in the text's colour) and a
  tooltip. It is a toggle whose state shows by `aria-pressed`, in the zoom tools' colours for a pressed button.
  Disabled, it keeps its place, so that the heading does not move when the view changes.
- **The labels** over the plot area are page text in the plot's font and label colour and do not take the pointer, so
  that a drag over a label turns the camera as a drag over the plot does. The scales take the box's edges nearer the
  camera (plan Section 156.14), so that the frequencies' and the times' labels stay off the slices as the camera turns,
  but for the frequencies' from the side, where their edges are seen end on.
- **The message** for Perspective drawn oblique joins the window's message line (`wf-message`, two lines, the whole
  text in its tooltip), so that the panel does not move.
- **The level scale** stands at the newest slice's right end in the three oblique views (plan Section 156.15): the right
  margin holds its labels above the corner where the time labels start, and its unit stands above the plot area at the
  scale, where the program puts a y axis's unit; the left margin holds no labels. A level label within 14 px of that
  corner is left out, so that the two scales never overlap, and nothing moves with the data.
- **What each control does** is behind the plot's and the Look panel's information icons; the visible text stays
  terse.

`waterfall_page_check.js` checks the controls' states with the 2D drawing, and `wf_gl_render_check.py` renders the
window in a headless Edge with the gimbal button pressed, the plot dragged and the wheel turned (plan Section 156.13).

## An information bubble opens with seven dialogs (the user's report, the Settings dialog on every page)

The user reported that a click on the gear in the header, which opens the Settings dialog on every page, always shows
an information bubble, where a bubble should show only when its icon is pointed at or clicked. The bubble is that of
the information icon beside the dialog's first heading, Audio interface. Opening a dialog with `show()` focuses its
element with `autofocus` or, without one, its first element that Tab reaches: the dialog focusing steps
([HTML Living Standard, Section 4.11.4](https://html.spec.whatwg.org/multipage/interactive-elements.html#dialog-focusing-steps))
take the dialog's focus delegate, which is its autofocus delegate where there is one, and otherwise its first
descendant that is sequentially focusable
([Section 6.6.4, the focus delegate, step 6.2](https://html.spec.whatwg.org/multipage/interaction.html#focus-delegate)).
An element with `tabindex="-1"` and `autofocus` is an autofocus delegate
([Section 6.6.4, the autofocus delegate](https://html.spec.whatwg.org/multipage/interaction.html#autofocus-delegate));
one with `tabindex="-1"` alone is not sequentially focusable and is passed over. `header.js` shows an icon's bubble
while the icon has the focus (its `focus` listener; interfaces.md, Section 9.3), and its wrapper of `show()` keeps the
title bar's close glyph out of the opening focus (interfaces.md, Section 9.10, item 4) but not an information icon. A
dialog whose first such element is an information icon therefore opens with that icon's bubble shown; Section 9.10
recorded it for Settings.

A reading of the pages' markup and of the scripts that build dialogs, without a run in a browser (the program is in
use), finds seven such dialogs: Settings (every page, `settings.js`), the knob (main page, Generator and Lock-in pages),
FFT length and window (main page and Generator page), Automatic refinement (FRA and Sweeps pages, `refine_ui.js`), and
on the FRA page Decay views (`fra_decay.js`), the Nyquist popup (`nyquist_popup.js`) and Curve fit (`fra_fit.js`).
In the knob and FFT dialogs the opener then moves the focus to the chosen digit or row (`knob.js`, `fftdialog.js`), so
that the bubble shows until it goes 300 ms after its icon loses the focus; in the other five it stays. Decay views and
the Nyquist popup give their title `tabindex="-1"` without `autofocus`, which does not take the opening focus. Seven
other dialogs give it to their title, or to a list, with `autofocus`, for this reason: STI levels, Source, Tone
generator, Gain and microphone, the Meters page's peaks, the modulation editor (its title) and the filter editor (its
Kind list). Plots begins with a tick box, and Automatic level with a tick box that has `autofocus`.

Two fixes were put to the user:

- **A. The title takes the opening focus in each of the seven**, as in the seven others: `tabindex="-1"` and
  `autofocus` on the title, in `settings.js`, `index.html`, `generator.html`, `lockin.html`, `refine_ui.js`,
  `fra_decay.js`, `nyquist_popup.js` and `fra_fit.js`; `refine_ui.js` and `fra_fit.js` name the `h2` itself as the
  title, which then gains a span. Nothing that acts or shows a bubble holds the focus when a dialog opens; a first Tab
  goes on to the icon, whose bubble then shows, as on any Tab onto an icon. Each new dialog that starts with an icon
  needs the same attributes.
- **B. `header.js` keeps every dialog's opening off its information icons**: its wrapper of `show()` marks the
  opening, an icon focused while it runs shows no bubble, and where the opening focus has landed on an icon, the
  dialog's title (the element its `aria-labelledby` names, given `tabindex="-1"`) takes the focus. Every dialog,
  present and future, then opens as the seven with a title focus do, from one place and with no change to the pages;
  a dialog that names its own `autofocus` keeps it.

Two others were set aside. Keeping the icons out of the opening as the close glyph is kept out, disabled while `show()`
runs, would move the focus to the first other control: in the knob dialog that is Step down, so that a press of Enter
right after the knob opens would step its value down. Showing a bubble on focus only for a keyboard focus
(`:focus-visible`) would not hold: the suggested heuristics of
[Selectors Level 4, Section 9.4](https://www.w3.org/TR/selectors-4/#the-focus-visible-pseudo) count an element that
takes the focus by itself in a freshly opened dialog as keyboard focus, and they are suggestions, which each browser
follows in its own way.

**Fixed** in `33a9bb46`, the user's choice A: each of the seven gives its title `tabindex="-1"` and `autofocus`, so
that the opening focus is on the title and no bubble shows; in `refine_ui.js` and `fra_fit.js` the `h2` gains a span
that carries the title's id, and the knob and FFT dialogs then focus the chosen digit or row, as before. interfaces.md
Sections 9.3 and 9.10 say so. `info_icons_check.js` reads every dialog of the pages' markup for an opening focus on an
information icon, and every script that builds a floating dialog with icons for an element with `autofocus`: on the
code before the fix it fails for the knob (main page, Generator and Lock-in pages), FFT length and window (main page and
Generator page) and the five scripts, and with the fix all its 412 checks pass, as do the other 31 page check programs.
The fix was checked by these readings, not in a browser. The opening focus that
`scripts_archive/dialog_bar/dialog_bar_shots.py` recorded on 20 December 2026, an icon in Settings, Curve fit and both
Automatic refinement dialogs, is that of the code before the fix.

## Minimizing the maximized plot left that plot alone on the page (the user's report, main page)

The user reported that on the main page, minimizing a maximized plot did not bring the other plots back: only that plot
was left on the page, folded to its heading. Maximize (`setMaximized` in `frontend/web/app.js`) gives one plot the whole
plot area by marking the area `maximized` and the plot `maxed`, and a rule of `index.css` hides every other plot while
the area is so marked (`.plots.maximized > .panel:not(.maxed)`). Minimize (`setMinimized`) only marked the plot
`minimized` and left the maximized marks and the kept maximized plot as they were, so that the other two stayed hidden
and the one shown was folded; the layout so kept came back after a reload too. Close already restored the layout before
closing a maximized plot (`setOpen`), and Maximize already took a plot's minimize away; Minimize lacked the reverse.

**Fixed** in c7f27ab1: `setMinimized` restores the layout first when the plot minimized is the maximized one, so that
the other plots show again and this one sits minimized among them, and the kept layout then holds no maximized plot.
`page_logic_check.js` maximizes the spectrum and minimizes it: nothing is left maximized and the spectrum is minimized,
and restored again it is shown and not maximized. On the code before the fix both checks fail; with it they and all 36
page check programs pass. The fix was checked by these readings, not in a browser.
