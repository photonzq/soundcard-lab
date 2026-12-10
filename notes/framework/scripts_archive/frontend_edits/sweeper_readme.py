"""frontend/README.md: the Sweeps page and the Meters page's harmonic readings (interfaces.md, Sections 26.3, 26.4 and
26.6). The FRA section no longer describes a level sweep and points to a new section on the Sweeps page; the checks
of the level sweep give way to sweeper_check.py, sweeps_page_check.js and meters_harmonics_check.py; the tables of
parts and checks name the new files. Each replacement must match once.
Usage: python sweeper_readme.py <repository root>"""
import sys
from pathlib import Path

PATH = Path(sys.argv[1]) / "frontend" / "README.md"


def once(t, old, new):
    n = t.count(old)
    if n != 1:
        raise SystemExit(f"expected one match, found {n}: {old[:80]!r}")
    return t.replace(old, new)


t = PATH.read_text(encoding="utf-8")
# the tables of parts: the client package's sweeper, the Sweeps page, and the new checks
t = once(t, "`results` (the reader of the engine's results mapping), ",
         "`results` (the reader of the engine's results mapping), `sweeper` (the sweeps of level and frequency of the "
         "Sweeps page, interfaces.md Section 26.3), ")
t = once(t, "the Meters page `meters.html` with `meters.js`, ",
         "the Meters page `meters.html` with `meters.js`, the Sweeps page `sweeps.html` with `sweeps.js` "
         "(interfaces.md, Section 26.4), ")
t = once(t, "`header_check.js`, `pages_header_check.py`, ",
         "`header_check.js`, `pages_header_check.py`, `sweeper_check.py`, `sweep_standin.py`, `sweeps_page_check.js`, "
         "`meters_harmonics_check.py`, ")
for name in ("`level_sweep_check.py`, ", "`fra_level_render_check.py`, "):
    if name in t.split("\n## Running it", 1)[0]:
        t = t.replace(name, "", 1)
# the FRA section: the level sweep has its own page now
t = once(t,
         "comes back). **Group delay** adds a plot of the phase's slope. **Level sweep** in the Method list steps the test tone\n"
         "through a list of levels at one frequency and plots THD+N, THD, the 2nd and 3rd harmonics and the gain against the\n"
         "level; it stops at the first level where the input clips and sets the tone back afterwards. Details: interface note,\n"
         "Section 21. The excitation's filter",
         "comes back). **Group delay** adds a plot of the phase's slope. Sweeps of level, and distortion and THD+N against\n"
         "frequency, are on the Sweeps page (below). The excitation's filter")
t = once(t,
         "A cancelled or failed run leaves the last completed result available. The [FRA archive](../notes/framework/scripts_archive/fra/README.md)\n"
         "contains the development checks and records.\n",
         "A cancelled or failed run leaves the last completed result available. The [FRA archive](../notes/framework/scripts_archive/fra/README.md)\n"
         "contains the development checks and records.\n"
         "\n"
         "## The Sweeps page\n"
         "\n"
         "Open [Sweeps](http://127.0.0.1:8765/sweeps) from any page's header. It steps the test signal's level, its frequency,\n"
         "or both as a grid, and measures each step: the fundamental and harmonics 2 to 10 read coherently by the engine's\n"
         "demodulator (code 97), THD+N, the noise and the SNR from the block's spectrum, and for two tones (SMPTE, DIN, AES17,\n"
         "CCIF) the intermodulation. The stimulus is tone 1, or a twin tone played on the Generator page's Input 2 row; its own\n"
         "settings come back when the sweep ends. Set the levels, one frequency or a range, the settling time and the dwell,\n"
         "the raw or the filtered input, a reference input (the device's input voltage) if wired, and the stop rules (the\n"
         "input clipping always; a THD+N limit, a compression limit, an output voltage or power limit checked before the\n"
         "start), and press **Run**. The plots show the quantities chosen in **Plots…** against the generator's level, the\n"
         "received level, the reference level, the power into a load or the frequency, one curve per inner sweep; the readings\n"
         "beside them give the compression point, the level at a THD+N, the least THD+N, the dynamic range and the largest\n"
         "level before clipping. **Save CSV** writes the points and the readings. Details: interface note, Sections 26.3 and\n"
         "26.4.\n"
         "\n"
         "The Meters page's **Harmonics** box shows each channel's coherent harmonic readings of a tone (its level, phase, THD\n"
         "and harmonics 2 to 5); the engine computes them only while the box is ticked and a Meters page is open (Section 26.6).\n")
# the checks
t = once(t,
         "```powershell\n"
         "& \"C:\\ProgramData\\anaconda3\\python.exe\" frontend\\checks\\level_sweep_check.py\n"
         "```\n"
         "\n"
         "runs the level sweep through stand-ins for the engine and the input: one block's THD and THD+N, a device with a known\n"
         "cubic distortion at ten levels, the stop at a clipped input, Cancel and Stop output, the tone set back, and the\n"
         "refusals.\n"
         "\n"
         "```powershell\n"
         "& \"C:\\ProgramData\\anaconda3\\python.exe\" frontend\\checks\\fra_level_render_check.py\n"
         "```\n"
         "\n"
         "starts the engine and the gateway, opens the FRA page in a headless Edge, gives it a response with known margins and\n"
         "reads back the margins and the group delay, then runs a level sweep from −50 to −10 dBFS on the default output and\n"
         "input. It plays sound and saves screenshots (`--out DIR`).\n",
         "```powershell\n"
         "& \"C:\\ProgramData\\anaconda3\\python.exe\" frontend\\checks\\sweeper_check.py\n"
         "```\n"
         "\n"
         "runs the gateway's sweeps through `sweep_standin.py`, a stand-in for the engine (tone 0, the sources, code 97 and\n"
         "the harmonics slot) and its input, whose device is $y = 0.5x - 0.2x^3$ with noise of $3 \\times 10^{-6}$ FS: a sweep\n"
         "of level against the received level of Eq. (100), the compression point of Eq. (101) and the dynamic range of\n"
         "Eq. (104) (framework plan), a sweep of frequency through a low-pass, a grid in both orders, the twin tones' $d_3$\n"
         "against Eq. (102), each stop rule at its step, the output limits, Cancel and Stop output, the settings put back,\n"
         "the filtered input, the messages and the refusals.\n"
         "\n"
         "```powershell\n"
         "node frontend\\checks\\sweeps_page_check.js\n"
         "```\n"
         "\n"
         "runs the Sweeps page in Node against a stand-in document: the messages it sends, the curves, axes, readings, units,\n"
         "the CSV, the header's link and the Plots dialog.\n"
         "\n"
         "```powershell\n"
         "& \"C:\\ProgramData\\anaconda3\\python.exe\" frontend\\checks\\meters_harmonics_check.py\n"
         "```\n"
         "\n"
         "decodes the meters' harmonic columns and checks the gateway's code 82, on while a page shows the meters with\n"
         "Harmonics ticked and off when none does, through the same stand-in engine, and the rows of the meters' CSV.\n")
t = once(t,
         "moving panels, the history line, the trend plot (traces, axes, limits, CSV and the hour it keeps), and the layout\n"
         "restored after a reload.\n",
         "moving panels, the history line, the trend plot (traces, axes, limits, CSV and the hour it keeps), the layout\n"
         "restored after a reload, and the Harmonics setting and table.\n")
PATH.write_text(t, encoding="utf-8", newline="\n")
print("README.md edited")
