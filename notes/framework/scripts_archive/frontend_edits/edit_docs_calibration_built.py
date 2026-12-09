"""The calibration as built, in the documents: frontend/README.md (the Calibration page, the units on the other pages,
the exports, the checks), notes/framework/interfaces.md, Section 22 (the reading's band, the equaliser's error over the
curve's range, the units and exports as built, the checks), and notes/framework/framework_plan.md (Table 29's rows and
Section 29.8, the calibration as built). Each anchor must occur once; the script stops otherwise.

    python edit_docs_calibration_built.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])

# ---- what each page shows in physical units (from the pages' code and their checks) --------------------------------
PAGES = [
    ("Scope and spectrum", "the scope's traces, cursors and waveform measurements in V or Pa (times the factor); the "
                           "spectrum with its octave bands, the spectrogram and the measured levels in dBV, dBu or dB SPL "
                           "(plus the offset); the noise density, whose 0 dB is 1 FS rms in 1 Hz rather than a "
                           "full-scale sine, in dBV/√Hz (plus $20 \\log_{10} K$) and V/√Hz; a cross-spectrum takes the "
                           "mean of its two channels' offsets. The vertical range, the spectrum's bottom and the "
                           "spectrogram's colour scale keep their places in their lists and read in the new units; the "
                           "trigger's fields stay in FS, as the engine takes them, with their lines drawn in the axis's "
                           "units"),
    ("Generator", "the levels of the tones and sources shown and typed in dBV or dBu and in volts at the connector, "
                  "each block by the first output it plays on, with a warning where its outputs' factors differ; a "
                  "sine or a noise in V rms, a square, triangle, sawtooth or sequence in V peak (its level in dB that "
                  "of a sine with the same peak); what the page sends stays in dBFS and FS, and a field left as it "
                  "was goes back exactly; the output preview converts once every output has a factor"),
    ("Lock-in", "the readouts, the statistics and the three plots: X, Y and R in V rms (dBV, dBu) or Pa (dB SPL) through "
                "each demodulator's factor $K_\\mathrm{in} H_\\mathrm{eq}(h f_r)$ from the snapshot's `cal`, the phase "
                "turned by its argument; a demodulator without a factor stays in FS rms, ratios stay ratios; the fast "
                "demodulators, the PLL's amplitude and the controller stay in FS and say so. The standard deviations "
                "assume no covariance of X and Y, which the snapshot does not give; that is exact without an equaliser"),
    ("FRA", "the gain in V/V (plan, Eq. 82) or, for a microphone input with its full-scale SPL, in Pa/V, the impulse "
            "response scaled alike, and a missing factor leaving it in FS/FS; the loop margins found on the gain in V/V "
            "once both factors are known, since a loop gain is a ratio of voltages; the level sweep's axes at the "
            "connectors in dBV or dBu (dB SPL for a microphone) and its stimulus levels typed in them; phase, group "
            "delay, coherence and distortion unchanged"),
    ("Meters", "the panels and the trend in V, dBV, dBu, or Pa and dB SPL: linear readings times the factor, levels "
               "referred to a full-scale sine plus the offset; a peak in dB stays referred to a sine, so 1 V peak reads "
               "$-3.01$ dBV; ratios, THD and frequencies stay. The trend keeps its values in FS and converts them when "
               "drawn, so a new factor redraws the past too; its axes are grouped by the unit shown"),
]


def page_lines():
    return "\n".join(f"- **{name}**: {text}." for name, text in PAGES)


README = ROOT / "frontend" / "README.md"
IFACE = ROOT / "notes" / "framework" / "interfaces.md"
PLAN = ROOT / "notes" / "framework" / "framework_plan.md"

README_EDITS = [
    ("`monitor` (the generator page's preview of the output ring), `accent` (the Windows accent colour) |",
     "`monitor` (the generator page's preview of the output ring), `accent` (the Windows accent colour), "
     "`calibration` (the conversions, the CSV readers and the IIR equaliser), `calibrationweb` (the gateway's "
     "calibration: files, procedures, the equalisers, the lock-in's factors), `calexport` (physical units in the "
     "exports) |"),
    ("and the Filters page `filters.html` with `filters.js` (the input filter, `notes/framework/interfaces.md`, Section 20) |",
     "the Filters page `filters.html` with `filters.js` (the input filter, `notes/framework/interfaces.md`, Section 20), "
     "the Calibration page `calibration.html` with `calibration.js`, and `units.js` (every page's choice of units, "
     "Section 22.6) |"),
    ("`input_filter_design_check.py`, `input_filter_end_to_end_check.py` |",
     "`input_filter_design_check.py`, `input_filter_end_to_end_check.py`, `calibration_check.py`, "
     "`calibration_gateway_check.py`, `calibration_export_check.py`, `calibration_page_check.js`, "
     "`lockin_units_check.js`, `volume_live_check.py`, `calibration_end_to_end_check.py` |"),
    ("The levels are in dB relative to full scale until a calibration exists.",
     "The levels are in dB relative to full scale until the toolbar's Units choice asks for physical ones (the "
     "Calibration page below)."),
    ("## Checks\n",
     "## The Calibration page\n\n"
     "`http://127.0.0.1:8765/calibration`, the ninth link in every header, makes the calibration in physical units "
     "(`notes/framework/interfaces.md`, Section 22; plan, Section 29). A calibration holds for one state of the "
     "interface, one setting of its gains, knobs and modes; the program does not read the interface's controls. Each "
     "panel's information icon explains its steps.\n\n"
     "- **Outputs**: per output a tone at the calibration frequency and a chosen level, the DMM's reading at the "
     "connector, and Set K, which gives K_out = √2 V/a in V/FS.\n"
     "- **Inputs**: per input Read (the tone's level from a block of the raw input, in the third of an octave round the "
     "calibration frequency), the DMM's reading across the input and Set K (K_in = V/x_rms); for a microphone, a "
     "calibrator's level with its reading, or the microphone's sensitivity, giving the level in dB SPL of a full-scale "
     "sine.\n"
     "- **Response curves**: per input the latest single-channel FRA result through a loopback cable, a CSV file or a "
     "microphone's correction file (REW's format); outside the curve's range the correction tapers to 0 dB or holds "
     "the edge value; an optional boost limit; a plot of the target and the equaliser's response.\n"
     "- **Compensation**: on or off, and the tolerance. The gateway designs each input's IIR equaliser (shelving and "
     "peaking biquads, normalised to 0 dB at the calibration frequency) and loads it with the input filter, so the "
     "scope, the spectra and the meters read the compensated input; it corrects the lock-in and the FRA results on "
     "the raw input.\n"
     "- **Calibration file**: name, calibration frequency (1 kHz by default), instruments and note; New, Save, Load and "
     "Delete; CSV export and import of the factors and the sound-pressure offsets. The files are in the data folder's "
     "`calibration` folder.\n"
     "- **Windows volume**: each stream's level and mute. When they differ from the calibration's, the pages that show "
     "physical units warn.\n\n"
     "Every other page keeps full-scale units until its **Units** choice asks for volts (dBV or dBu) or sound pressure "
     "(dB SPL and Pa). The browser keeps the choice per page, and a channel without the factor it needs stays in full "
     "scale and says so. `units.js` holds the choice, the conversions and the volume warning for all the pages:\n\n"
     + "PAGE_LINES" + "\n\n"
     "The exports (each trace's CSV and the snapshots) keep their full-scale columns and gain columns or rows in "
     "physical units where the calibration has the factor: `ch1_V` and `ch1_Pa` for the scope, `ch1_dBV`, `ch1_dBu` "
     "and `ch1_dBSPL` for the spectrum, rows such as `rms (V)` and `L_AF (dB SPL)` for the meters and the "
     "measurements, `gain_v_db` and `gain_pa_per_v_db` for the frequency response, `x_v`, `y_v`, `r_v` for the "
     "lock-in; each trace's info names the calibration and its factors (`scm_client/calexport.py`).\n\n"
     "## Checks\n"),
]

README_TAIL = """
```powershell
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\calibration_check.py
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\calibration_gateway_check.py
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\calibration_export_check.py
node frontend\\checks\\calibration_page_check.js
node frontend\\checks\\lockin_units_check.js
```

check the calibration without the engine and without sound: the conversions, the CSV readers and the equaliser
(within the tolerance at 48 and 192 kHz, the boost limit and the range rules kept, 0 dB at the calibration frequency,
every pole inside the unit circle); the gateway's procedures through stand-ins for the engine and the input, the
equaliser loaded with the input filter, the FRA and lock-in corrections, the volume warning and the files; the
physical units added to the exports; the Calibration page's panels and messages; and the lock-in page's conversions.

```powershell
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\volume_live_check.py
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\calibration_end_to_end_check.py --page
```

start the engine (shared input and output) and the gateway. The first reads each stream's Windows volume settings.
The second plays a 1 kHz tone at -20 dBFS for a few seconds, reads it back on input 1, sets the factors from
stand-in DMM readings, checks the spectrum's CSV in dBV, loads an equaliser for a 6 dB shelf and compares the engine's
filtered ring with SciPy on the raw ring, and with `--page` renders the Calibration page in a headless Edge. It makes
a calibration in memory only and never saves one, and it does not change Windows' volume settings.
"""

IFACE_EDITS = [
    ("tolerance (a setting, 0.1 dB by default) and sections remain, and keeps the result with its largest error.",
     "tolerance (a setting, 0.1 dB by default) and sections remain, and keeps the result with its largest error over "
     "the curve's range; outside it the target is a rule, fitted with a weight of 0.3 and not counted in the error."),
    ("Takes a block of the raw input and measures the tone's rms in FS as the level sweep does (Section 21.2);",
     "Takes a block of the raw input and measures the tone's rms in FS as the level sweep does (Section 21.2), in "
     "the third of an octave round `freq_hz`, so that hum or a louder line elsewhere is not taken for the tone;"),
    ("sweep's axes in dBu. Exports carry both units and the calibration's name.\n",
     "sweep's axes in dBu. Exports carry both units and the calibration's name.\n\n"
     "As built: `frontend/web/units.js` holds each page's choice (full scale; volts with levels in dBV or dBu; sound "
     "pressure in dB SPL and Pa) in the browser's storage under `scm-ui:<page>:units`, offers only what the "
     "calibration in force allows, converts with `factor` (FS to V or Pa) and `offset` (dBFS to dBV, dBu or dB SPL), "
     "and shows the volume warning beside the choice; a channel without what the choice needs stays in full scale "
     "and its unit says so. The lock-in's `cal` is also null for a demodulator the gateway has not set (one on since "
     "before the gateway started, whose input it does not know), and the snapshot carries the calibration's name as "
     "`calibration`. `frontend/scm_client/calexport.py` adds the calibration to every exported trace's info and, beside "
     "the full-scale values, columns or rows in physical units named by their unit (`ch1_V`, `ch1_Pa`, `ch1_dBV`, "
     "`ch1_dBu`, `ch1_dBSPL`, `rms (V)`, `L_AF (dB SPL)`, `gain_v_db`, `gain_pa_per_v_db`, `x_v`, `y_v`, `r_v`, "
     "`phase_v_rad`, `X1_V`); a channel without the factor gets empty values. The Calibration page explains its "
     "steps behind information icons (Section 9.3). Two more readers of the raw input are corrected: a gated "
     "response of the swept measurement's impulse is multiplied by $H_\\mathrm{eq,response}/H_\\mathrm{eq,reference}$ "
     "as the stepped sine's results are (`equaliser_corrected` marks it), and the level sweep reads each block through "
     "the input's equaliser, from a pre-roll of up to 0.2 s taken out of the settling time, so that its level and "
     "harmonics are those of the compensated input; clipping is still judged on the raw samples. The FRA page finds "
     "the loop margins on the gain in V/V once both factors are known, a loop gain being a ratio of voltages.\n"),
    ("rules kept, 0 dB at $f_\\mathrm{cal}$, every pole inside the unit circle) and the gateway's actions through a stand-in for\n"
     "the engine; `calibration_page_check.js`; and live: the scale at two Windows volume settings in each mode, and the chain\n"
     "of an output calibrated with a DMM and read back through the input.\n",
     "rules kept, 0 dB at $f_\\mathrm{cal}$, every pole inside the unit circle) and the gateway's actions through a stand-in for\n"
     "the engine; `calibration_page_check.js`; and live: the scale at two Windows volume settings in each mode, and the chain\n"
     "of an output calibrated with a DMM and read back through the input.\n\n"
     "As built: `calibration_check.py` (the calculations), `calibration_gateway_check.py` (the gateway's actions, the "
     "equaliser loaded with the input filter, the FRA and lock-in factors, `filter.compensation`, the volume warning, "
     "the files), `calibration_export_check.py` (the exports), `calibration_page_check.js` (the Calibration page), "
     "`lockin_units_check.js` and the units checks added to `page_logic_check.js`, `meters_page_check.js`, "
     "`generator_page_check.js` and `fra_math_check.js`; live, `volume_live_check.py` and "
     "`calibration_end_to_end_check.py` (the chain of Eq. (77) with stand-in DMM readings through the speaker and the "
     "microphone, the spectrum's CSV in dBV, the equaliser in the engine against SciPy, the page). The scale at two "
     "Windows volume settings needs a change of a system setting and a real DMM for the chain; both wait for the "
     "user.\n"),
]

PLAN_ROWS = [
    ("| Built, in FS | `src/meters.cpp`, the Meters page (Section 23); calibration in volts for readings in volts |",
     "| Built | `src/meters.cpp`, the Meters page (Section 23), in V, dBV or dBu with the calibration (Section 29) |"),
    ("| Built, in dB re FS | `src/meters.cpp`, the Meters page (Section 23); the microphone calibration for SPL |",
     "| Built | `src/meters.cpp`, the Meters page (Section 23), in dB SPL with the microphone's calibration (Section 29) |"),
    ("REW [M6, calfiles.html] | To build | Section 29 (planned) |\n| Curve fit and pole-zero synthesis",
     "REW [M6, calfiles.html] | Built | Section 29: the loopback curve given to the input and compensated by its "
     "equaliser |\n| Curve fit and pole-zero synthesis"),
    ("| Microphone correction and SPL calibration | VA [M1, calibration]; ARTA [M2, pp. 21–22]; Daqarta [M5, dw_00uu]; "
     "REW [M6, calfiles.html] | To build | Section 29 (planned) |",
     "| Microphone correction and SPL calibration | VA [M1, calibration]; ARTA [M2, pp. 21–22]; Daqarta [M5, dw_00uu]; "
     "REW [M6, calfiles.html] | Built | Section 29: the calibrator or the sensitivity, the correction file's "
     "equaliser |"),
    ("REW [M6, inputcal.html, calfiles.html] | To build | Section 29 (planned) |",
     "REW [M6, inputcal.html, calfiles.html] | Built | Section 29, the Calibration page |"),
]

PLAN_SECTION = """
### 29.8 The calibration as built

The calibration was built as Table 56 decided. The engine reads each stream's Windows volume settings once a second
(layout version 6) and runs the equalisers in the input filter's stage; the gateway's `scm_client/calibrationweb.py`
keeps the files, runs the procedures, designs the equalisers with `scm_client/calibration.py` and loads them with the
input filter; the Calibration page holds the procedures, its explanations behind information icons; `units.js` gives
every other page its choice of units; and `scm_client/calexport.py` adds physical units and the calibration to the
exports (interfaces.md, Section 22.6).

Two choices made while building it. A reading of the tone takes the third of an octave round the calibration
frequency rather than the whole audio band, because through a speaker and a microphone the hum or a fan can be louder
than the tone, and the whole-band rule of the level sweep then finds no tone. And the equaliser's error that the page
shows, and that stops the adding of biquads, is counted over the curve's range only: outside it the target is a rule,
not a measurement, so it is fitted with a lower weight and not counted.

The live check (`frontend/checks/calibration_end_to_end_check.py`) ran on this computer with the built-in speaker and
microphone. A 1 kHz tone at -20 dBFS on output 1 read back at about -43 dBFS on input 1. Stand-in DMM readings of
0.1 V at the output and 0.05 V at the input gave $K_\\mathrm{out} = \\sqrt{2} \\cdot 0.1/0.1 = 1.414$ V/FS and
$K_\\mathrm{in} = 0.05/x_\\mathrm{rms}$, about 10 V/FS, as Eq. (77) states, and the spectrum's CSV gained dBV columns
offset by $20 \\log_{10}(K_\\mathrm{in}/\\sqrt{2})$, about 17 dB. A curve of a 6 dB shelf above 3 kHz gave an equaliser
of 2 biquads within 0.023 dB over the curve's range, the engine loaded it on input 1 alone, and the engine's filtered
ring matched SciPy's `sosfilt` on the raw ring within $4 \\times 10^{-9}$ for an input peak of 0.1, once the starting
state had decayed: the engine keeps one start index for the whole filter, and the gateway switches the other inputs'
filters after loading input 1, so input 1's filter was already running at that index (the check skips the frames in
which the largest pole radius, 0.9988, leaves a difference above $10^{-9}$ of it). Two checks wait for the user: the
scale at two Windows volume settings, which changes a setting of the system, and the chain with a real DMM.

Building the pages raised three points. The loop margins are found on the gain in V/V once both factors are known,
because a loop gain is a ratio of voltages and the FS/FS ratio is off by
$20 \\log_{10}(K_\\mathrm{response}/K_\\mathrm{other})$ where the factors differ. Two more readers of the raw input
take the equaliser: the gated response of the swept measurement's impulse, by the same ratio as the stepped sine's
results, and the level sweep, whose blocks pass through the input's equaliser before they are measured. And two
display conventions are left for the user, each built as its first case in Table 57.

*Table 57. Two display conventions of the units on the pages, with their cases.*

| Convention | Cases | Consequence |
|---|---|---|
| A peak shown in dB on the Meters page | As the level of a sine with that peak, so 1 V peak reads $-3.01$ dBV (as built) | Agrees with the rms levels for a sine, as a peak programme meter is scaled |
| | As $20 \\log_{10} V_\\mathrm{peak}$, so 1 V peak reads 0 dBV | Reads the peak voltage directly, 3.01 dB above a sine's rms level |
| The volts of a square, triangle, sawtooth or sequence on the Generator page | Their peak, $K a$ (as built) | Exact for any shape; their level in dB stays that of a sine with the same peak |
| | Their rms, which depends on the shape: $K a$ for a square, $K a/\\sqrt{3}$ for a triangle or a sawtooth | Comparable with a true-rms DMM's reading |
"""


def edit(path, edits):
    t = path.read_text(encoding="utf-8")
    for old, new in edits:
        n = t.count(old)
        if n != 1:
            raise SystemExit(f"{path.name}: anchor found {n} times: {old[:90]!r}")
        t = t.replace(old, new)
    return t


def main():
    if any(v.endswith("_NOTE") for _, v in PAGES):
        raise SystemExit("a page's note is still a placeholder")
    # A part already applied (its new text present) is left alone, so that a run stopped part-way can be repeated.
    if "## The Calibration page" not in README.read_text(encoding="utf-8"):
        t = edit(README, [(o, n.replace("PAGE_LINES", page_lines())) for o, n in README_EDITS])
        README.write_text(t.rstrip("\n") + "\n" + README_TAIL, encoding="utf-8", newline="\n")
    if "As built: `frontend/web/units.js`" not in IFACE.read_text(encoding="utf-8"):
        IFACE.write_text(edit(IFACE, IFACE_EDITS), encoding="utf-8", newline="\n")
    t = edit(PLAN, PLAN_ROWS)
    anchor = "| The uncertainty | Left out of the program for now. Decided | No $u(K)$ computed or carried into results; Eq. (78) stays as a guide; the page records the instruments by name |\n"
    if t.count(anchor) != 1:
        raise SystemExit("plan: the end of Table 56 not found once")
    t = t.replace(anchor, anchor + PLAN_SECTION)
    PLAN.write_text(t, encoding="utf-8", newline="\n")
    print("done")


if __name__ == "__main__":
    main()
