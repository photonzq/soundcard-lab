"""Notes for the sweep of the information tips: interfaces.md Section 9.3, item 5, gains the user's rule that every
symbol is defined in its own tip and named by the control that sets it, and says where the tips' LaTeX now lives;
framework_plan.md gains Section 83 (Table 189) at its end. Refuses to run if the plan already has a Section 83.
Argument: the repository root.

    python info_tips_notes.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()


def load(rel):
    p = ROOT / rel
    raw = p.read_bytes()
    return p, b"\r\n" in raw, raw.decode("utf-8").replace("\r\n", "\n")


def save(p, crlf, s):
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


p, crlf, s = load("notes/framework/interfaces.md")
old = """   The bubbles are written in LaTeX in `scripts_archive/frontend_edits/definition_bubbles.py` and converted to MathML
   there, so that the pages carry plain MathML. A bubble must follow the code: a change of what a quantity means
   changes its bubble in the same commit."""
new = """   The user also asked that every symbol and parameter in a bubble be defined in that bubble, as close to the page's
   settings as possible (framework_plan.md, Section 83): a symbol set by a control is named by that control, with its
   label and option names as the page shows them ("$N$, the FFT length chosen in FFT length and window"); a symbol
   the program fixes gives its value or its source; a measured one says what it is measured from; no bubble defines
   a symbol by pointing at another bubble; and units and reference levels are stated. The Lock-in page's Filter
   bubble was the first written to this rule. The bubbles are written in LaTeX and converted to MathML with
   latex2mathml, so that the pages carry plain MathML: since that sweep, in the modules `info_tips_texts_*.py` of
   `scripts_archive/frontend_edits` (one per page group, applied by `info_tips_apply.py`), which also hold the texts that
   the pages' scripts write at run time, in plain text; the first bubbles are in `definition_bubbles.py`. A bubble
   with equations has the classes `info-pop info-math`. A bubble must follow the code: a change of what a quantity
   means changes its bubble in the same commit."""
if s.count(old) != 1:
    raise SystemExit(f"interfaces.md: expected one match, found {s.count(old)}")
save(p, crlf, s.replace(old, new))
print("interfaces.md: Section 9.3, item 5")

SECTION = r"""

## 83. Every information tip defines its symbols and names the controls that set them

The user found information tips that were not clear enough, the main page's Cross-spectrum bubble among them: it used
$c_k$ and $S_1$, which only the Spectrum bubble defined, never defined $m_\mathrm{eq}$, did not say which controls
choose the channels $a$ and $b$, and spoke of "the two correlation forms" and "the phase transform" without the names
of the options the page shows. The user asked that the symbols and parameters in the tips be defined, as close to the
actual settings as possible. This section gives the rule that followed, how every tip was checked against it and
against the code, and what the check found in the code.

### 83.1 The rule

Every symbol and parameter a tip uses is defined in that tip; a symbol set by a control is named by that control, with
the label and option names as the page shows them; a symbol fixed by the program gives its value or where it comes
from; a measured one says what it is measured from; units and reference levels are stated; and every claim is what the
program computes, read from its code. A tip keeps its voice: full sentences, with no label-colon fragments
(interfaces.md, Section 9.3, item 5). The Lock-in page's Filter tip, written again to this rule earlier (Section
82.6), was the model.

### 83.2 How the tips were checked and written

A script listed every element of class `info-pop` in the twelve pages, 139 tips, and the tips the pages' scripts write
at run time. Six reviews, one per group of pages, read each tip against the page's controls and against the code
behind each quantity (the page's script, the gateway's C++ and the engine's C++), and proposed a text for every tip
that fell short; each finding against the code names its file and line. Their texts are the modules
`info_tips_texts_main.py`, `_generator.py`, `_fra.py` (with the 3D waterfall and X-Y windows), `_sweeps.py` (with the
Files page), `_lockin.py` (with the Meters page) and `_impedance.py` (with the Calibration and Filters pages), in LaTeX
in prose, which `info_tips_apply.py` converts to MathML with latex2mathml and writes into each tip by its id; a tip
that gains equations takes the class `info-math`. The texts that scripts write with `textContent` stay plain text and
are edited in the scripts. The two Impedance tips that `frontend/tools/make_impedance_equations.js` renders, the
definitions and the warnings, were changed in that generator and `impedance_equations.js` made again with KaTeX
0.16.22 (the file before was made with 0.16.9). The points that the user had asked for in a tip earlier were kept,
such as the Meters page's harmonic fit being a measurement of its own, off by default and computed only while asked
for. Table 189 counts the tips by page.

*Table 189. The information tips after the sweep, by page: the tips in the page, those written again in the page, and
those that a page's script writes at run time and that were written again in the script.*

| Page | Tips in the page | Written again in the page | Written again in a script |
|---|---|---|---|
| Scope and spectrum (`index.html`) | 21 | 20 | The Engine panel's accent colour (`app.js`), the input kinds' live line (`inputcontrols.js`), two Settings tips (`settings.js`) |
| Generator | 28 | 26 | The units of a source and of a tone and the preview's measurements (`generator.js`), the filter editor's four tips (`genfilter.js`), its limits (`filterblocks.js`) |
| FRA | 19 | 18 | The reference's five texts and the units' line (`fra.js`) |
| 3D waterfall window | 4 | 4 | |
| X-Y window | 3 | 3 | |
| Sweeps | 18 | 18 | |
| Files | 2 | 2 | The Record panel's tip (`record.js`) |
| Lock-in | 14 | 11 | The statistics' units and the two loop lines (`lockin.js`); the Filter tip kept |
| Meters | 4 | 4 | |
| Impedance | 12 | 9 | The definitions and the warnings (`make_impedance_equations.js`, `impedance.js`); the phantom tip kept |
| Calibration | 8 | 8 | |
| Filters | 6 | 5 | The types' descriptions and the presets (`filters.js`), the imported coefficients (`coeffparse.js`, also on the Generator page) |
| All | 139 | 128 | |

### 83.3 What the tips said that the code does not

Sixty-eight statements in the tips did not match the code, and the new texts follow the code. Among them: the
main page's noise density was given 3.01 dB low and in the wrong reference, as $10\log_{10}(P/(n\Delta f))$ re FS²/Hz
where the page shows $10\log_{10}(2P/(n\Delta f))$ in dBFS/√Hz; the correlation coefficient with equal noise of their
own on both channels is 0.5, not 0.71 (0.71 is the value with noise on one channel); the Sweeps page allows
10 000 000 steps, not 2000, and its intermodulation method follows the measured ratio $f_2/f_1$ (above 7, below 2, or
between), not the stimulus's name; a lock-in demodulator's overload tests Channel A and Channel B each, not their
difference; a fast demodulator's oscillator starts at phase 0 at its Set, not at input frame 0; the controller's
Phase actuator counts the phase added since it started; the PLL's amplitude is that of the filtered detector output,
shown in dBFS; the FRA's stepped-sine THD counts harmonics 2 to 10, not 2 to 5, and a noise stimulus's peak lies 8.5
to 9 dB above its rms level, not 11.5 to 12 dB; the generator's free source slots are 1 to 6, not 1 to 8; its tables
are no longer limited to 4096 or 262 144 samples; and its gain limit takes any value, not at most 40 dB. Four tips of
the main page held MathML edited by hand with the wrong number of children in a superscript or subscript; written
again from LaTeX, they are well formed.

### 83.4 What the check found in the code, left for the user

These are faults of the code, not of the tips; the tips describe the code as it is.

1. The main page's live THD+N, SINAD, ENOB and dynamic range take the fundamental's main lobe from a table of five
   windows (`meas_lobe_by_code`, `gateway/src/measure.cpp`), so that every other window, the default Flat top,
   HFT144D among them, takes a half width of 5 bins where the spectrum's own table (`kLobeHalfWidth`,
   `gateway/src/processing.cpp`) gives 5, 6, 7 and 7. Part of the fundamental's lobe is then counted as noise: with
   HFT144D and $N=8192$, a tone half a bin off a bin's centre reads a floor of THD+N near −56.6 dB, against −136 dB
   with the correct width, computed in the review from the windows' coefficients in `engine/src/spectrum.cpp`, not
   measured. The SNR is not affected. The Scope and spectrum page's
   Measurements tip keeps, beside its entry in `info_tips_texts_main.py`, the clause to put in after a fix.
2. For an arbitrary waveform with Normalise peak unticked, the Generator page shows an RMS and a Peak (V) that leave
   out the table's raw peak (`generator.js`, the RMS of a table).
3. The gateway's refusal of a filter on a source slot says "sources 1 to 8" (`gateway/src/genfilter.cpp`), and the
   filter editor's problems line says that noise and sweeps alone refuse more than 1023 taps (`genfilter.js`), where
   every streaming kind does.
4. The FRA page's tooltip with the length of a run covers Sequence order 10 to 17 only, while the field takes 4 to 20
   (`fra.js`).
5. The Files page lists the Impedance page's result under Other by its key, since its list of pages has no Impedance
   group (`files.js`).
6. The plan's table of the FRA's limits still gives a record of at most $2^{20}$ frames for the sweep's SNR, which the
   code no longer has; the limit is the input's ring. Comments in `gateway/src/sweep_calc.h` still speak
   of 2000 steps.

### 83.5 What was checked

All 27 checks of the pages that run in Node pass after the change. Eight of them held a tip's old wording or read a
tip as plain text and were changed to test the same requirement in the new text (`info_tips_check_updates.py`):
`lockin_units_check.js` (LCK-15, LCK-16), `generator_page_check.js` (the preview's trigger), `input_controls_page_check.js`,
`meters_page_check.js` (MTR-18), `page_logic_check.js` (MAIN-14), `record_page_check.js` (FIL-3), `fra_page_check.js`
(FRA-17) and `filters_page_check.js` (FLT-11, FLT-13). Every edited script passes `node --check`, and the pages' MathML
was converted without error. Ten tips were rendered in a headless Edge from the pages served without a gateway
(`info_tips_shots.py`); the long ones scroll inside the bubble, at most 400 px high, as Section 9.3 of interfaces.md
sets. The tips were not read against a running engine.
"""

p, crlf, s = load("notes/framework/framework_plan.md")
if "\n## 83. " in s:
    raise SystemExit("framework_plan.md already has a Section 83: renumber first")
save(p, crlf, s.rstrip("\n") + SECTION)
print("framework_plan.md: Section 83 appended")
