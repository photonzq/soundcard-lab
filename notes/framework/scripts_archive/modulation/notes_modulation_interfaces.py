"""Writes the modulation on the generator's rows, as built (framework_plan.md, Section 105), into interfaces.md: the new
Section 42 before the references, code 77's row and a row for code 88 in Section 5's command table, the `preview` row and
a `genmod` row in Section 8's message table, Section 8.1 (the page's new layout, the modulation box), Section 8.10 (the
trigger on a modulator, spans up to 10 s, the history), Section 9.5 (the separator across the Generator page), and
preset_file_format.md, Section 7.4 (the generator's `modulation`).

Each edit replaces a passage that must occur exactly once; the script stops before writing anything if one does not.
Line endings are kept as the files have them.

Run:  python notes_modulation_interfaces.py <repository root>
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[4]

SECTION_42 = r"""## 42. Modulation on the generator's rows

The contract of `framework_plan.md`, Section 100, as decided in Sections 100.10 and 100.11 and built as Section 105 records: each
row of the Generator page but the FRA stimulus can be modulated after its filter, in amplitude and in angle at once,
each part by a modulating signal of its own. The engine renders it (`engine/src/gen_mod.h`, `gen_mod.cpp`) and takes it
with code 88; the gateway keeps each row's setting, checks it, sends it again when the output or the row changes, and
warns where its lines fold (`gateway/src/genmod.cpp`); the page shows it in a box on each row and sets it in a dialog
(`frontend/web/genmod.js`). The phase references of the tones and sources stay the unmodulated carrier's; each own
modulating oscillator has a reference of its own, on which the preview can trigger (Section 8.10).

### 42.1 The rows, the parts and the modulating signals

**The rows** are the filter slots of Section 25.1 without the FRA's: tones 0 to 3 are rows 0 to 3, source numbers 0 to
7 are rows 4 to 11. The gateway names them by their slots, `tone0` to `tone3` and `source0` to `source7`.

**Two parts.** The amplitude part multiplies what the row plays after its slot's filter by a factor $g[n]$: off
($g = 1$), AM ($g = 1 + m\,s[n]$) or AM with the carrier suppressed ($g = m\,s[n]$, the double-sideband product), with
$s[n]$ the modulating signal and $m$ the depth. A factor below zero is kept as it is, so the product stays exact and an
overmodulation reverses the carrier's phase. The angle part adds a phase term $\Phi[n]$ to the carrier's 64-bit phase
after the filter's response at the carrier: off, PM ($\Phi = \beta\,s[n]$, $\beta$ in rad) or FM ($\Phi$ the integral of
$2\pi\,\Delta f\,s$, $\Delta f$ in Hz). The level set stays the carrier's.

**The kinds.** The amplitude part acts on every kind but DC, the inputs' pass-through rows included. The angle part
needs a carrier phase: a tone, a wave (square, triangle or sawtooth, which plays from its harmonics while its row's
angle part is on, as a filtered wave does, Section 25.2) or a table played as one cycle; on a row of another kind it does
nothing, and the gateway refuses it or, when the row's kind changes later, warns. A row that a sweep of the Sweeps page
borrows (Section 8.1) plays unmodulated while the sweep runs, and its setting comes back after it.

**The modulating signals.** Each part takes one of three:

1. **The row's own oscillator**: a sine, triangle, square or sawtooth at the frequency $f_m$, with its phase at output
   frame 0 as a tone's (Section 8.6), so that a modulation set again repeats exactly. It runs between $-1$ and 1 and
   rises through 0 at phase 0: the triangle $4x$, $2 - 4x$, $4x - 4$ over the cycle $x$, the square $+1$ then $-1$, the
   sawtooth $2x$ then $2x - 2$ with its step at half the cycle. Its lines $k\,f_m$ are kept below the band the command
   gives (the gateway sends $0.45\,f_s - f_c$ for a row with a carrier $f_c$ and $0.45\,f_s$ otherwise; the fundamental
   is always kept): with fewer than 32 harmonics in the band, the shape is its Fourier series cut at the band; with
   more, its steps and corners are band-limited by the generator's edge kernel stretched in time by the band over
   $0.45\,f_s$.
2. **Another row**: all it plays, after its filter and its own modulation, in units of full scale, so that the depth,
   the radians and the hertz are per FS. The rows a row takes are rendered first in each block; rows that take one
   another in a loop are refused. Whether the modulating row is heard is up to its own crossings.
3. **An input**: an input channel through the pass-through's filtered or raw ring (Section 23), late by the
   pass-through's offset, in units of full scale; missing frames give 0.

**Frequency modulation.** By the row's own oscillator, the phase term is a closed form of the output index (the shape's
integral with zero mean). By another row or an input, the engine integrates the signal by a running sum followed by a
symmetric FIR of 32 taps fitted from 0 to $0.30\,f_s$ (`engine/src/gen_mod_coeffs.h`), whose whole response is the
integral to $4.5 \times 10^{-11}$ up to $0.10\,f_s$, $5.7 \times 10^{-11}$ up to $0.20\,f_s$, $4.4 \times 10^{-10}$
up to $0.30\,f_s$ and $1.5 \times 10^{-2}$ up to $0.40\,f_s$, 15 frames late (framework_plan.md, Section 105). A mean in the modulating
signal becomes a constant frequency offset.

**Changes.** A new setting fades in from the one playing over the command queue's ramp (`--ramp-ms`, raised cosine);
FM by the row's own oscillator over at least one period of $f_m$ and at most 10 s, so that the fade's own term adds
at most a quarter of the deviation set to the instantaneous frequency for a sine, 0.20 for a triangle, 0.26 for a
sawtooth and 0.39 for a square (framework_plan.md, Section 105). A setting that arrives while a fade is under way
waits for its end, only the last one waiting being kept. Every new output stream starts with no row modulated.

### 42.2 Commands

| Code | Name | Target | Arguments | Results | Effect |
|---|---|---|---|---|---|
| 88 | `GEN_MOD_SET` | the row, 0 to 11 | `args[0]` to `args[3]`: the amplitude part's depth ($m$, or per FS), modulating frequency (Hz), phase at output frame 0 (rad) and band (Hz; 0: $0.45\,f_s$), each of the last three for an own oscillator only; `args[4]` to `args[7]`: the same for the angle part (its depth $\beta$ in rad for PM, $\Delta f$ in Hz for FM); `iargs[0]` and `iargs[1]`: the two parts packed as kind + 16 from + 256 shape + 65536 src + $2^{24}$ ring, with kind 0 off, 1 AM or PM, 2 AM with the carrier suppressed or FM; from 0 the own oscillator, 1 another row, 2 an input; shape 0 sine, 1 triangle, 2 square, 3 sawtooth; src the modulating row or the input channel from 0; ring 0 filtered, 1 raw; `iargs[3]`: a tag | `results[0]`: the output stream's write count when the setting was posted; `results[1]`: 1 when a wave playing in the row was built again from its harmonics; `results[2]`: the tag | Sets the row's modulation; both parts off switch it off. Refused with result code 1 without an output stream, 2 for a row out of range, 3 for a part out of its limits (an AM depth above 1000, a PM deviation above $10^6$ rad, an FM deviation above $f_s/2$, a modulating frequency not between 0 and $f_s/2$, a row taking itself, an input channel from 64, a ring other than 0 and 1), for rows that would take one another in a loop and for a wave that cannot be built again, 4 when the output's queue is full |

Code 77, `GEN_REFERENCE` (Section 8.10), with `iargs[0]` 3 gives the phase reference of a row's own modulating
oscillator: `iargs[1]` the row, `iargs[2]` the part (0 the amplitude part, 1 the angle part). `results[0]` is 0, the
output index at which its phase holds; `results[1]` and `results[2]` that phase's high and low 32 bits in 1/2^64 of a
cycle; `results[3]` its step per frame. It refuses with result code 2 a row or part out of range and with 3 a part that
is off or not an own oscillator. The render thread publishes the references after every batch of commands.

### 42.3 The gateway

**The message `genmod`.** A page or a program (through `POST /api/v1/message`, Section 39) sends
`{"type": "genmod", "slot": S, "am": A, "angle": P}` to set row S, or `{"type": "genmod", "slot": S, "action": "off"}`
to switch its modulation off. Each part is an object with `type` (`off`, `am` or `dsb` for the amplitude part; `off`,
`pm` or `fm` for the angle part), `source` (`own`, `row` or `input`), `shape` (`sine`, `triangle`, `square` or
`sawtooth`), `depth` ($m$ as a fraction, $\beta$ in rad or $\Delta f$ in Hz; per FS for a row or an input), `freq` (Hz),
`phase_deg` (the own oscillator's phase at output frame 0), `row` (the modulating row's slot), `input` (from 1) and
`ring` (`filtered` or `raw`); a part left out is off. Both parts off switch the row's modulation off.

**What the gateway checks** before it sends: the row exists and is not the FRA's (`fra`); the row does not play DC;
the angle part is on a row that plays a tone, a wave or a table (any kind while the row plays nothing); each part's
depth, frequency and phase are numbers in the engine's limits (Section 42.2); a modulating row exists and is not the
row itself; an input channel lies within the input stream's channels; the rows' settings take one another in no loop.
A refusal keeps the previous setting.

**The command it sends** is code 88 with the band $0.45\,f_s - f_c$ (at least 1 Hz) for a row whose carrier is $f_c$
(a tone's frequency, a wave's, or a table's played as one cycle), $0.45\,f_s$ otherwise. It sends a row's setting again
when the output changes (its mapping, generation or rate), when the row's carrier frequency or kind changes, and when
the Sweeps page's sweep takes or gives back the row (taken, it sends the row as off). An output for which the engine
refused a setting is not tried again until the output changes. After a setting reaches the engine, the preview asks for
its phase trigger's reference again (Section 8.10).

**The band rule** warns and plays (the user's choice, framework_plan.md, Table 235): for a row with a carrier and only
own oscillators, the gateway finds the highest line at or above $-140$ dBc of the carrier: for the amplitude part, the
sidebands of the series' harmonics, $\lvert b_k\rvert m/2$; for the angle part, the lines $c_k$ of the complex envelope
$e^{i\Phi}$ over one period of the modulating signal, from a transform of $M$ points, $M$ doubled from 4096 until the
lines near $M/2$ lie below the floor (for a sine, $c_k = J_k(\beta)$, which gives the orders of the plan's Table 229).
A highest line above $0.45\,f_s$ gives the warning "lines above -140 dBc reach F Hz, beyond 0.45 fs (L Hz): they fold
back". A row of DC, or an angle part on a row without a carrier, is warned of as doing nothing.

**The state.** `generator.modulation` is an object keyed by slot, for each modulated row: `am` and `angle` (the parts
as the message gives them, every field present), `in_engine` (the setting is in the engine for the present output and
not held off for a sweep), `held_by_sweep`, `warning` (the band rule's or "a part does nothing" sentence, or empty) and
`top_hz` (the highest line checked, or null where the gateway cannot check: a row or an input as the signal).
`generator.modulation_messages` holds the last reply per slot, tagged for the page whose request it answers (Section
8.3): "set", "off", "kept; sent when the engine has an output stream", "kept; off while the Sweeps page's sweep plays in
this row", "refused: ..., the previous setting stays", "sent: ..." and "not sent: ..." after a new output, and "not
switched off: ...".

**Rows that move or go.** A row converted between a tone slot and a source slot (Section 25.4) takes its modulation to
its new slot; a removed row's modulation is switched off.

**Presets** save and load it (preset_file_format.md, Section 7.4): the generator section's `modulation`, keyed by row
name, each `{am, angle}` with the message's fields and the modulating row named as the page names it.

### 42.4 The page

**The modulation box.** Each row but the FRA stimulus has a modulation box after its filter box on the row's wire,
200 px wide and 70 px high, 20 px after the filter box; the output buses move right by 220 px (framework_plan.md, Eq.
399). Its two lines are those of the filter box: "No modulation", dimmed; or each part in a few words, "AM 30 % · sine
10 Hz" over "FM ±50 Hz · sine 5 Hz" ("AM-SC" for the suppressed carrier, "/FS" after the depth of a part taken from a
row or an input, which is named, "Input 2, raw"); with one part on, the second line gives the FM index of the own
oscillator ("index 10"), "Not in the engine" while the setting waits for an output stream or was refused for this one,
or "Off while the sweep plays". The box's title gives every part in full with the index. Both lines take the caution
colour with a warning, while the setting is not in the engine, and while the sweep holds the row; the warning also
stands on the warnings line under the diagram ("Source 3: modulation: lines above -140 dBc reach ...").

**The peak warning.** The page warns when the row's peak, as its level gives it (before its filter), times the largest
amplitude factor $1 + m S$ (or $m S$ with the carrier suppressed) passes full scale, where the output's level limit
clips: "the modulated peak, 1.159 FS (1.279 dBFS), passes full scale: the level limit clips it". $S$ is the modulating
signal's peak: 1 for a sine and for a shape band-limited by the edge kernel, the series' own peak for a triangle,
square or sawtooth of fewer than 32 harmonics (a square of one harmonic is $4/\pi$), the modulating row's peak, or 1 FS
for an input. The row's peak is a tone's $a = 10^{L/20}$; a square or pulse of duty $d$, $2a\max(d, 1 - d)$; a triangle,
sawtooth, sequence or sweep, $a$; a table, $a$ times its peak; a multitone, its crest factor times its rms. A row of
noise, an input's row and a played file have no peak the page knows, and are not checked.

**The dialog.** A click on the box opens the modulation's dialog beside it, not modal, titled "Modulation: Source 3";
Close or Escape shuts it, and it shuts when its row goes. It has the two parts, each in a frame: Type; Modulating
signal; for the own oscillator Shape, Frequency (Hz) and Phase (degrees); for another row the Row list (the rows shown
but this one and the FRA stimulus); for an input the Input and its Signal (filtered or raw); and the depth with its unit
beside it: AM in % or dBc of each sideband, $20\log_{10}(m/2)$; PM in rad or degrees; FM in Hz or in % of the carrier,
with the index $\Delta f/f_m$ on a line under it. A change of unit shows the same depth in the new unit, and a depth
not typed again keeps its exact value, not its rounded text. PM and FM are offered only on a row with a carrier. Apply
sends `genmod` with both parts; Off switches both off. The fields are filled when the dialog opens and are not
overwritten while it is open. Under the parts, a line for the reply (a refusal in the error colour, a reservation in
the caution colour, a plain confirmation not shown; a page's own "Not sent: ..." for a field that is not a number)
and a line for the warnings, each keeping its room when empty. Information icons explain the modulation, the
modulating signals and the units. The dialog opens beside its box, or clear of the page's other open dialogs, as the
filter editor (Section 25.5).

**The preview** triggers on a row's own modulator, listed as "Source 3, AM modulator's phase" or "Source 3, FM
modulator's phase" (Section 8.10), and shows spans of up to 10 s (Section 8.1).

### 42.5 Checks

`engine/diagnostics/mod_checks` (run by `build.ps1 -RunChecks` and `build.sh`, at $f_s$ = 65536 Hz with 1 Hz bins): AM
and the suppressed carrier by a sine; PM and FM by a sine against $J_n(\beta)$ to $2 \times 10^{-9}$; AM by the shapes
by the series and by the kernel; FM by the shapes frame by frame against the closed form, and the kernel's integral
against Simpson's rule; AM on white noise as the product; continuity through changes; the corrected integrator and FM
and PM by another row; the command's parsing, the loops and the rows' order; a wave in PM from its harmonics; AM by an
input through the pass block; the modulators' references through the command queue; FM of a sawtooth from its
harmonics without an alias. `gateway/checks/genmod_check`: the parts read and refused, the checks of a setting, loops,
code 88's arguments and packing, the band rule's highest line against the plan's Table 229, and the message through
`gw_handle`. `preview_check`: code 77 asked with `{3, row, part}`, a trace on a modulator's reference, the fallback's
notes, the settings' ranges, the spans above a second and the history (Section 8.10). `gen_check`: the state's two new
fields. `frontend/checks/generator_page_check.js`: the boxes, the dialog's fields, units and messages, the replies and
warnings, the trigger on a modulator and the spans; `generator_render_check.py`: the layout, the boxes and the dialog in
a headless Edge; `notes/framework/scripts_archive/splitter/splitter_check.py`: the Generator page's separator.

"""

EDITS = {
    "interfaces.md": [
        # Section 5's command table: code 77 and a row for code 88
        ("| 77 | `GEN_REFERENCE` | none (the engine's output) | `iargs[0]`: 0 a tone, 1 a source slot, 2 the generator's "
         "last applied change (`results[0]` only; framework_plan.md, Section 89.7); `iargs[1]`: its number |",
         "| 77 | `GEN_REFERENCE` | none (the engine's output) | `iargs[0]`: 0 a tone, 1 a source slot, 2 the generator's "
         "last applied change (`results[0]` only; framework_plan.md, Section 89.7), 3 a row's own modulating oscillator "
         "(Section 42.2, with `iargs[2]` its part); `iargs[1]`: its number, or the row |"),
        ("| 85 to 87 | the zoom spectrum: `ZOOM_SET`, `ZOOM_OFF`, `ZOOM_AVERAGE` | the demodulator (85) | as in Section 40.2 "
         "| as in Section 40.2 | as in Section 40.2 |\n",
         "| 85 to 87 | the zoom spectrum: `ZOOM_SET`, `ZOOM_OFF`, `ZOOM_AVERAGE` | the demodulator (85) | as in Section 40.2 "
         "| as in Section 40.2 | as in Section 40.2 |\n"
         "| 88 | `GEN_MOD_SET` | the row (0 to 11) | as in Section 42.2 | as in Section 42.2 | A row's modulation (Section "
         "42) |\n"),
        # Section 8's message table
        ("| `preview` | the generator page's preview of the output (Section 8.1): `span` (s, 0.0001 to 1), `trigger` "
         "(`auto`: a rising edge through `level` on output `channel`, free-running after a third of a second without one; "
         "`generator`: the phase of a tone or source, Section 8.10, with `gen_ref`, `gen_number` and `gen_phase_deg`;",
         "| `preview` | the generator page's preview of the output (Section 8.1): `span` (s, 0.0001 to 10), `trigger` "
         "(`auto`: a rising edge through `level` on output `channel`, free-running after a third of a second without one; "
         "`generator`: the phase of a tone, a source or a row's own modulator, Section 8.10, with `gen_ref`, `gen_number`, "
         "`gen_part` and `gen_phase_deg`;"),
        ("`pixels` (width of the time plot in device pixels). FFT frames overlap by half |\n",
         "`pixels` (width of the time plot in device pixels). FFT frames overlap by half |\n"
         "| `genmod` | a generator row's modulation (Section 42.3): `slot` (`tone0` to `tone3`, `source0` to `source7`) "
         "with `am` and `angle`, each with `type`, `source`, `shape`, `depth`, `freq`, `phase_deg`, `row`, `input` and "
         "`ring`; or `action` `off`. Code 88. Section 42 |\n"),
        # Section 8.1
        ("The generator page, `frontend/web/generator.html` with `generator.js`, shows a block diagram of the generator beside a\n"
         "preview of what the engine gives the output device, in time and in frequency.",
         "The generator page, `frontend/web/generator.html` with `generator.js`, shows a block diagram of the generator in a\n"
         "panel across the page above a preview of what the engine gives the output device, in time and in frequency\n"
         "(framework_plan.md, Section 100.11). The panel takes the diagram's height up to 55 % of the page's and scrolls the\n"
         "diagram beyond it; a separator across the page between the panel and the preview sets the panel's height (Section\n"
         "9.5)."),
        ("so pages open side by side agree. Which rows the diagram shows, each row's filter box, and adding, removing and\n"
         "moving rows between a tone slot and a source slot are described in Section 25.5.",
         "so pages open side by side agree. Which rows the diagram shows, each row's filter box, and adding, removing and\n"
         "moving rows between a tone slot and a source slot are described in Section 25.5; each row's modulation box, after\n"
         "its filter box, in Section 42.4."),
        ("- **Preview.** The time plot and the spectrum of kinds 5 and 6, a folded box with the `preview` settings whose summary\n"
         "  states them, and a table of `out_readout` with a column per output.",
         "- **Preview.** The time plot and the spectrum of kinds 5 and 6, side by side under a folded box with the `preview`\n"
         "  settings whose summary states them, and beside them the Snapshot button and a table of `out_readout` with a\n"
         "  column per output. Unfolded, the settings stand in as many columns of a label and its field as the page's width\n"
         "  holds. The time span runs from 1 ms to 10 s."),
        # Section 8.10
        ("level trigger, as before); \"Tone k, phase\" for the tones 1 to 4; and \"Source n, phase\" for each source row of the\n"
         "generator page whose source keeps a phase, a sine or a waveform (square, triangle, sawtooth).",
         "level trigger, as before); \"Tone k, phase\" for the tones 1 to 4; \"Source n, phase\" for each source row of the\n"
         "generator page whose source keeps a phase, a sine or a waveform (square, triangle, sawtooth); and, for each row's own\n"
         "modulating oscillator (Section 42.1), \"Source n, AM modulator's phase\" or \"Source n, FM modulator's phase\" (PM\n"
         "for a phase modulation), 0 degrees being the oscillator's rising zero crossing, a square's rising edge."),
        ("level trigger) or `generator`; with `generator`, `gen_ref` (`tone` or `source`), `gen_number` (0 to 3 for a tone, 0 to 7\n"
         "for a source slot) and `gen_phase_deg` (0 to 360). `channel` and `level` keep their meaning and are the fallback's.",
         "level trigger) or `generator`; with `generator`, `gen_ref` (`tone`, `source` or `mod`), `gen_number` (0 to 3 for a\n"
         "tone, 0 to 7 for a source slot, the row from 0 to 11 for a modulator), `gen_part` (a modulator's part: 0 the\n"
         "amplitude part, 1 the angle part; 0 at first) and `gen_phase_deg` (0 to 360). `channel` and `level` keep their\n"
         "meaning and are the fallback's. The page sends `gen_part` only with `mod`."),
        ("holds a source without a phase. The render thread publishes the sources' references after every batch of commands, as\n"
         "it does the tones' (`gen_commands.h`).",
         "holds a source without a phase. The render thread publishes the sources' references after every batch of commands, as\n"
         "it does the tones' (`gen_commands.h`). For a modulator the gateway asks with `iargs[0]` 3, `iargs[1]` the row and\n"
         "`iargs[2]` the part (Section 42.2); the engine refuses with code 3 a part that is off or not an own oscillator, and\n"
         "the fallback's note reads \"The AM modulator of source 3 is not the row's own oscillator, or is off: level trigger\n"
         "on output 1.\""),
        ("sample is examined. The gateway asks code 77 when the preview's trigger choice changes, after it sends a tone or source\n"
         "command, and once a second while the preview shows a phase trigger, and keeps the last answer between.",
         "sample is examined. The gateway asks code 77 when the preview's trigger choice changes, after it sends a tone or source\n"
         "command or a modulation (Section 42.3), and once a second while the preview shows a phase trigger, and keeps the\n"
         "last answer between."),
        ("**Slow tones.** For a tone whose period exceeds the preview's history less its span (about 2.2 s), no trigger time\n"
         "fits most of the time.",
         "**The history and long spans.** The preview's scope keeps the newest 2.2 s of every output for a span up to 1 s, and\n"
         "the span and 1.2 s more for a longer one (up to 11.2 s for 10 s), grown when the span is set and given back when the\n"
         "monitor closes. Its buffer holds twice that and is written forward, the newest frames moving to its start about once\n"
         "per history's length, so that a poll costs the frames it adds however long the history is. A trace of a span above\n"
         "a second, the minimum and maximum of each pixel's frames over the whole span, is made at most every hundredth of the\n"
         "span (every 0.1 s for 10 s).\n"
         "\n"
         "**Slow tones.** For a tone whose period exceeds the preview's history less its span (1.2 s or more), no trigger time\n"
         "fits most of the time."),
        ("**Saved with the traces.** The Files page saves `gen_ref`, `gen_number` and `gen_phase_deg` with the preview's other\n"
         "settings, and they are in the gateway's default state (`tone`, 0, 0).",
         "**Saved with the traces.** The Files page saves `gen_ref`, `gen_number`, `gen_part` and `gen_phase_deg` with the\n"
         "preview's other settings; the state gives `gen_ref`, `gen_number`, `gen_part` and `gen_phase_deg` as `tone`, 0, 0\n"
         "and 0 until a page sets them."),
        ("**Checks.** `preview_check` (gateway): the trigger times from a stand-in reference, the trace's first frame and $x_0$\n"
         "against the formula, the fallback when code 77 refuses, the held trace and `next_trace_s` of a slow tone, and the\n"
         "settings' validation;",
         "**Checks.** `preview_check` (gateway): the trigger times from a stand-in reference, the trace's first frame and $x_0$\n"
         "against the formula, for the tones, the sources and the modulators (code 77 asked with `{3, row, part}`), the\n"
         "fallback when code 77 refuses, the held trace and `next_trace_s` of a slow tone, the settings' validation, a span of\n"
         "10 s (the history grown to 11.2 s, the trace of the newest 480000 frames, at most one every 0.1 s) and the\n"
         "forward-written history against the frames written, over its moves;"),
        # Section 9.5
        ("row (the FRA, Impedance, Files and Sweeps pages have one on the left; the Sweeps page one on each side; the Generator\n"
         "page none).",
         "row (the FRA, Impedance, Files and Sweeps pages have one on the left; the Sweeps page one on each side). The Generator\n"
         "page, whose block diagram stands in a panel above its plots (Section 8.1), has one across the page instead (item 6)."),
        ("5. **Its look.** The separator lies in the 6 px gap of the row, shows the resize cursor, and a 2 px line in the accent\n"
         "   colour while it is hovered or has the focus; it has the role `separator` and its width as `aria-valuenow`.\n",
         "5. **Its look.** The separator lies in the 6 px gap of the row, shows the resize cursor, and a 2 px line in the accent\n"
         "   colour while it is hovered or has the focus; it has the role `separator` and its width as `aria-valuenow`.\n"
         "6. **A panel above the plots.** A page's panel of class `upper-panel` (the Generator page's diagram,\n"
         "   framework_plan.md, Section 100.11) gets a separator across the page between it and the plots, in the column's 6 px\n"
         "   gap, with the row-resize cursor: the same guide line while it is dragged, the panel's height on release, kept as\n"
         "   `scm-ui:<page>:upper-height`, a double click or Home for the panel's own height, the arrow keys up and down by\n"
         "   16 px; the panel keeps at least 120 px and the plots at least 240 px. Its role is `separator`, horizontal, with\n"
         "   the panel's height as `aria-valuenow`.\n"),
        ("`splitter_check.py` (`scripts_archive/splitter`) checks it in a headless Edge with the pages served from disk.",
         "`splitter_check.py` (`scripts_archive/splitter`) checks it in a headless Edge with the pages served from disk, the\n"
         "Generator page's separator across the page included."),
        # Section 42 before the references
        ("## References\n", SECTION_42 + "## References\n"),
    ],
    "preset_file_format.md": [
        ("| `filters` | An object keyed by row name, `\"FRA stimulus\"` included, each the row's list of filter blocks as a saved "
         "preset writes them, or `[]` for no filter. The blocks are best copied from a saved preset rather than written by "
         "hand. |\n",
         "| `filters` | An object keyed by row name, `\"FRA stimulus\"` included, each the row's list of filter blocks as a saved "
         "preset writes them, or `[]` for no filter. The blocks are best copied from a saved preset rather than written by "
         "hand. |\n"
         "| `modulation` | An object keyed by row name (not `\"FRA stimulus\"`), each `{am, angle}`: the row's amplitude and "
         "angle parts with the fields of the page message `genmod` (interfaces.md, Section 42.3), `type`, `source`, "
         "`shape`, `depth`, `freq`, `phase_deg`, `row` (the modulating row, by name), `input` (from 1) and `ring`; a part "
         "left out is off, and both parts `{\"type\": \"off\"}` switch the row's modulation off. Set after the rows and "
         "signals; a row not named keeps its modulation. |\n"),
    ],
}


def main():
    folder = ROOT / "notes" / "framework"
    out = {}
    for name, edits in EDITS.items():
        path = folder / name
        raw = path.read_bytes().decode("utf-8")
        crlf = "\r\n" in raw
        text = raw.replace("\r\n", "\n")
        for old, new in edits:
            n = text.count(old)
            if n != 1:
                raise SystemExit(f"{name}: expected one occurrence, found {n}: {old[:90]!r}")
            text = text.replace(old, new)
        out[path] = text.replace("\n", "\r\n") if crlf else text
    for path, text in out.items():
        path.write_bytes(text.encode("utf-8"))
        print(f"written {path.name}")


if __name__ == "__main__":
    main()
