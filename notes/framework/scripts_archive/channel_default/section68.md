## 68. Channels 1 and 2 by default, and the acquisition summary beside the settings

An interface that lists loopback or other channels beside its two analog ones, as the E2x2 does with six each way
(Section 65), filled the main page's plots with six traces and its tables with six columns, and the tone played on all
six outputs, loopback channels included. The user chose a default of channels 1 and 2 on every platform (rather than on
Linux only), for the plots, for the tone and the sources, and for the measurement tables, and asked for the
acquisition summary to move into the header's first row beside the settings button. This section records what now
starts with channels 1 and 2 and how a choice overrides it.

### 68.1 A plot shows channels 1 and 2 until a box is ticked

The Scope and the Spectrum each have a tickbox per input channel in the Display panel (`frontend/README.md`, Display).
While no box has been ticked or unticked on the page and none is kept in the browser, a stream with more than two
channels shows channels 1 and 2, and the boxes of the others stand unticked; the default applies again whenever the
count of channels changes. A box ticked or unticked is the choice from then on: it is kept in the browser per page, an
empty list (every channel shown) included, and stays when the count of channels changes, a channel beyond the old count
then being shown. The Measurements tables follow the plots: their columns are the channels the scope or the spectrum
shows, and each row's unit and prefix come from those columns only; with no channel shown in either plot both tables
are empty. The largest-tones line lists the channels the spectrum shows. A tick redraws the tables and the line at
once. Table 133 lists the defaults before and after; Figure 168 shows what decides.

*Table 133. What starts with channels 1 and 2 on a stream with more channels.*

| Part | Before | Now | What overrides it |
|---|---|---|---|
| Scope and Spectrum | Every channel shown | Channels 1 and 2 shown, the others' boxes unticked | A box ticked or unticked; the choice kept in the browser |
| Measurements tables | A column per channel | A column per channel the scope or the spectrum shows | The plots' boxes |
| Largest-tones line | Every channel | The channels the spectrum shows | Spectrum's boxes |
| Tone, tones 2 to 4, sources 1 to 6 | Mask 0, every output | Mask 3, outputs 1 and 2 | A mask a page or a message sets |
| Sources 7 and 8 | Output 1, output 2 | Unchanged | A mask a page or a message sets |

![Figure 168](figures/framework_channel_default.png)

*Figure 168. What decides the channels a plot shows: with no choice made, channels 1 and 2; a box ticked, or a choice
kept in the browser, instead. The tables and the largest-tones line follow the plots; the tone and the sources start on
outputs 1 and 2. Drawing: `scripts_archive/channel_default/fig_channel_default.py`.*

The tone's and the sources' default lives in the gateway (`gateway/src/state_defaults.inc`, and `kDefaultOutputs` in
`generator.cpp` for a record without `channels`). The gateway keeps no tone or source settings between runs, so the
default applies at each start. On an output of one channel a mask of 3 plays on that channel, because the gateway
limits a mask to the stream's channels; mask 0, still accepted, means every output.

### 68.2 The acquisition summary sits left of the settings button

The input's rate and mode with the input's gaps and the output's underruns ("192 kHz · exclusive · Gaps 0 · Underruns
0") and its Clear, which resets the streams' counters, moved from the header's second row to its first, left of the
Display settings button (`interfaces.md`, Section 8.3). The summary has a slot 46 characters wide with its text at the
slot's right end, and the Clear keeps its room while it is hidden, so that neither moves anything in the header. The
first row's right-hand group takes the room the page links leave: in a narrow window the summary shrinks and its text
is cut with an ellipsis (its title holds it whole) instead of pushing the group under the links. The recording's
indicator and Stop recording stay at the start of the second row.

`scripts_archive/channel_default/header_layout_shot.py` measured the header in a headless browser with the pages served
statically, so that nothing attached to an engine: on the main page and the Generator page at 1600 and 1100 px wide,
with three summaries of different lengths and the Clear shown and hidden, the Display button, the output indicator,
Stop output and the second row stayed in place, and the second row began 34 px from the top at both widths.

### 68.3 Checks

`frontend/checks/page_logic_check.js` checks the default on a six-channel stream, the default again after a change of
the count, a choice kept when the count changes, the tables' columns and the largest-tones line as boxes are unticked,
and empty tables with no channel shown. `frontend/checks/header_check.js` checks that the Clear keeps its room while
hidden. `gen_check`'s reference (`gateway/checks/data/gen_messages.json`) was maintained for the new mask: 801 masks in
the steps' states and 12 in their engine commands moved from 0 to 3, while every mask a message set to 0 on purpose
stayed 0 (`scripts_archive/channel_default/regen_gen_messages_outputs.py`); `gen_check` then passes its 1789 checks.
The outline of `frontend/checks/pages_header_check.py`, a live check, follows the new rows.
