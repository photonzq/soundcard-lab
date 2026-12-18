r"""Notes of the PLLs in the lock-in stream as built (branch pll-trace): interfaces.md Section 16.2 (the frame of 24
channels, the PLLs' columns, the page's ring, a new layout), Section 8.2 (Save CSV's PLL columns and info) and Section
16.5 (the strip chart's PLL quantities, the rows Demodulators shown and PLLs shown); framework_plan.md Section 92.5,
the user's choices (Table 217), what was built, its numbers and checks, and the strip chart drawn (Figure 238); the
scripts' index rows. Each anchor must be found once; line ends are kept; refuses to run twice. Argument: the
repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
NOTES = root / "notes" / "framework"


def edit(path, pairs, guard):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    if guard in s:
        sys.exit(f"{path.name} already holds this text")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            sys.exit(f"{path.name}: anchor found {n} times: {old[:70]!r}")
        s = s.replace(old, new)
    if crlf:
        s = s.replace("\n", "\r\n")
    path.write_bytes(s.encode("utf-8"))
    print(f"{path.name}: {len(pairs)} edits")


PLL_TABLE = r"""
**The PLLs in each frame.** After the demodulators come four values for each of the two PLLs (framework_plan.md,
Section 92; `engine/src/lockin.h`, `kLockinPllColumns`), as the PLL stands after the frame of the output:

| Channel | PLL 1 | PLL 2 | Value |
|---|---|---|---|
| $f_\mathrm{hi}$ | 16 | 20 | The frequency rounded to a 32-bit float (Hz, on the capture stream's clock) |
| $f_\mathrm{lo}$ | 17 | 21 | The rest, $f - f_\mathrm{hi}$, so that $f_\mathrm{hi} + f_\mathrm{lo}$ gives the frequency to about $6 \times 10^{-11}$ Hz at 12 kHz, where one float keeps $10^{-3}$ Hz (plan Eq. 343) |
| Lock | 18 | 22 | 1 locked, 0 not |
| Phase error | 19 | 23 | The phase error rms (rad) |

A PLL that is off has NaN in all four; one that is on but not yet tracking has NaN as its frequency and phase error and
0 as its lock. The frequency is the integrator's part of the loop (`pll_frequency`), the snapshot's column 1.
"""

edit(NOTES / "interfaces.md", [
    ("bank's output rate changes, with its name and generation in the snapshot below. A frame holds $X$ and $Y$ of all 8\n"
     "demodulators in the order of their numbers, NaN for a demodulator that is off and for an output whose means are not\n"
     "whole (below), so `channels` is 16 and a change of the demodulators' settings needs no new mapping.",
     "bank's output rate changes, with its name and generation in the snapshot below. A frame holds $X$ and $Y$ of all 8\n"
     "demodulators in the order of their numbers, NaN for a demodulator that is off and for an output whose means are not\n"
     "whole (below), then four values of each of the two PLLs (below), so `channels` is 24 and a change of the\n"
     "demodulators' or the PLLs' settings needs no new mapping."),
    ("splits a batch larger than the stream's maximum write $K$ into chunks of at most $K$ frames.",
     "splits a batch larger than the stream's maximum write $K$ into chunks of at most $K$ frames." ),
    ("newest `LI_MAX_FRAMES` (100 000) frames, each with its time (8 bytes), its own spacing (4 bytes) and its 16 values (64\n"
     "bytes), 7.6 MB when full.",
     "newest `LI_MAX_FRAMES` (100 000) frames, each with its time (8 bytes), its own spacing (4 bytes) and its 24 values (96\n"
     "bytes), 10.8 MB when full."),
    ("| Another frame layout (channels other than 16; the engine never changes it) |",
     "| Another frame layout (channels other than 24, as from an engine from before the PLLs' columns, which sends 16; the engine never changes it) |"),
    ("**Outputs after a change of the output rate.**", PLL_TABLE.lstrip("\n") + "\n**Outputs after a change of the output rate.**"),
    ("  (`X1`, `Y1`, `X3`, `Y3`, …), an empty cell where it had none. Its `info` line holds the newest frames' rate\n"
     "  (`sample_rate`), `index_rate` (the indices per second) and, per demodulator shown, `on` (at the download),\n"
     "  `first_s` and `last_s` (its first and last value) and, for one that is on, its reference frequency, $\\tau$, poles\n"
     "  and ENBW.\n",
     "  (`X1`, `Y1`, `X3`, `Y3`, …), an empty cell where it had none, then for each PLL with a frequency in those frames\n"
     "  `PLL1_freq` (Hz, the sum of the frame's two 32-bit parts, written in full digits), `PLL1_locked` (1 or 0) and\n"
     "  `PLL1_phase_err` (rad rms), empty where it had none (Section 16.2; framework_plan.md, Section 92). Its `info` line\n"
     "  holds the newest frames' rate (`sample_rate`), `index_rate` (the indices per second) and, per demodulator shown,\n"
     "  `on` (at the download), `first_s` and `last_s` (its first and last value) and, for one that is on, its reference\n"
     "  frequency, $\\tau$, poles and ENBW; with a PLL, `plls` (per PLL `on`, and for one that is on `channel` and\n"
     "  `bandwidth_hz`, then `first_s` and `last_s`) and `pll_units`. The calibrated columns `X1_V`, `Y1_V`, … come after\n"
     "  the PLLs' columns.\n"),
    ("phase error and amplitude, then its state at the end: locked with the time locked, or not locked), a strip chart of the\n"
     "time span set (30 s at first; the newest 100 000 frames are kept whatever the span, in a ring buffer of typed arrays,\n"
     "Section 16.2) ($R$, $X$\n"
     "and $Y$, or $\\theta$), with",
     "phase error and amplitude, then its state at the end: locked with the time locked, or not locked), a strip chart of the\n"
     "time span set (30 s at first; the newest 100 000 frames are kept whatever the span, in a ring buffer of typed arrays,\n"
     "Section 16.2) ($R$, $X$\n"
     "and $Y$, or $\\theta$ of the demodulators; or, for the PLLs, PLL frequency in Hz, the sum of the frame's two parts, or\n"
     "PLL phase error in rad, with an automatic range; a PLL's line breaks where it was not tracking), with"),
    ("the PLL settings and the plot choices. Auto-phase writes the new offset into the phase field.",
     "the PLL settings and the plot choices. Among the plot choices, Demodulators shown (tickboxes 1 to 8) picks the\n"
     "demodulators the strip chart and the X-Y plot draw and PLLs shown (1 and 2) the PLLs the strip chart draws for the PLL\n"
     "quantities; the ticks are kept in the browser, and a plot with nothing ticked says so (\"no demodulator ticked in\n"
     "Demodulators shown\", \"no PLL ticked in PLLs shown\", \"no PLL on\"). The phasor diagram shows every demodulator that\n"
     "is on. Auto-phase writes the new offset into the phase field."),
], "### 16.2 The lock-in stream\n\nThe engine publishes the demodulators' outputs as a stream mapping with the layout of Section 2 (stream header, block\nrecords, ring of interleaved 32-bit floats), created by `host_create_lockin_stream` under a fresh name whenever the\nbank's output rate changes, with its name and generation in the snapshot below. A frame holds $X$ and $Y$ of all 8\ndemodulators in the order of their numbers, NaN for a demodulator that is off and for an output whose means are not\nwhole (below), then four values")

PLAN = r"""
### 92.5 What was built: each PLL's frequency, lock and phase error in every frame

The user chose the lock-in stream, with the frequency as two 32-bit floats, and asked each PLL to record its frequency,
its lock and its phase error, the strip chart to offer the frequency and the phase error as quantities beside $R$,
$X$ and $Y$ and $\theta$, a row of tickboxes to pick which demodulators the strip chart and the X-Y plot draw, and the
PLLs' columns in the same Save CSV after the demodulators'. Table 217 sets the choices against Table 216.

*Table 217. The choices of Table 216 as the user made them, and as built.*

| Decision | Choice | As built |
|---|---|---|
| 1. The way | The lock-in stream | The engine writes each PLL into every frame (`lockin_feed`; `kLockinChannels`) |
| 2. What each PLL records | The frequency, the lock and the phase error | Four channels a PLL, 24 in all (`interfaces.md`, Section 16.2) |
| 3. The frequency's form | Two 32-bit floats | $f_\mathrm{hi}$, the frequency rounded, and $f - f_\mathrm{hi}$ |
| 4. The strip chart | PLL frequency and PLL phase error as quantities, and tickboxes for what is drawn | Strip chart shows: PLL frequency (Hz) and PLL phase error (rad); rows Demodulators shown (1 to 8; the strip chart and the X-Y plot) and PLLs shown (1, 2) |
| 5. Save CSV | The same file, after the demodulators | `PLLn_freq`, `PLLn_locked`, `PLLn_phase_err` after the demodulators' $X$ and $Y$, before the calibrated columns |

**What changed.** The engine's frame grows from 16 to 24 channels; a PLL that is off writes NaN, and one that does
not yet track writes NaN as its frequency and phase error and 0 as its lock. The gateway's memory history keeps 24
channels, and a channel that a frame does not carry reads NaN rather than 0, so that frames of an engine from before
this change show no PLL. The history on disk is written as "LKH2", whose block mask names the PLLs by bits 8 and 9;
the files of an earlier run are deleted when the history is first used, so no reader of "LKH1" is needed. Save CSV
writes the frequency as the sum of its two parts in full 64-bit digits, the other values in the shortest digits of
their 32-bit value, and gives the PLLs' settings in its info. The Lock-in page draws the PLL quantities with an
automatic range and a line per PLL in its own colour; its tickboxes are kept in the browser.

**What it costs in memory.** The page's ring of 100 000 frames grows by Eq. (344) from 7.6 MB ($C = 16$) to
$100\,000 \times (8 + 4 + 4 \times 24) = 10.8$ MB. The gateway's memory history caps at 4 000 000 frames, which at 24
values and an index take $4 \times 10^6 \times (24 \times 4 + 8) = 416$ MB at most, where they took 288 MB; with the
history on disk the memory ring holds 600 s, at 960 Sa/s $600 \times 960 = 576\,000$ frames, $576\,000 \times 104 =
59.9$ MB.

**What the checks found.** In `dsp_checks`, a PLL locked to a reference 50 ppm above 1 kHz writes
$f_\mathrm{hi} + f_\mathrm{lo}$ equal to its own frequency with no difference in 64-bit arithmetic, while $f_\mathrm{hi}$ alone is
$1.13 \times 10^{-5}$ Hz off, within its float spacing of $2^{9-23} = 6.1 \times 10^{-5}$ Hz (Eq. 343); its lock reads
1, its phase error agrees within $10^{-7}$ of itself, PLL 2 (off) has NaN in every frame, and the first output, before
the loop tracks, has NaN as its frequency and 0 as its lock. In `lockin_disk_check`, a frequency of 12 kHz with a drift
written to disk and back reads within $3.6 \times 10^{-12}$ Hz of the true one, where one float alone reads 12 000 Hz
exactly, $1.28 \times 10^{-4}$ Hz off. In `lockin_units_check`, every point of the strip chart's PLL line equals its
frame's $f_\mathrm{hi} + f_\mathrm{lo}$, the line spans the 39 mHz drift of the 40 frames, and the tickboxes and the
empty plots' texts behave as above. Every engine diagnostic, the 34 gateway check programs and the 27 page checks pass.

![Figure 238](figures/framework_pll_strip_freq.png)

*Figure 238. The strip chart with PLL frequency, drawn by the page in a headless Edge from synthetic frames (12 kHz
with a wander of 3 mHz over 25 s and 0.4 mHz over 1.3 s, as two 32-bit parts): the line follows changes of a tenth of a
millihertz, which one 32-bit float, in steps of $9.8 \times 10^{-4}$ Hz at 12 kHz, could not show.*

**Not tried.** A PLL locked to a real reference on the interface. The recorder records audio streams, as before; the
lock-in's recording is its history under Start saving, which now holds the PLLs.
"""

plan = NOTES / "framework_plan.md"
raw = plan.read_bytes().decode("utf-8")
if "### 92.5" in raw:
    sys.exit("framework_plan.md already holds Section 92.5")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
anchor = "\n## 93. "
if s.count(anchor) != 1:
    sys.exit("no single Section 93 heading")
s = s.replace(anchor, "\n" + PLAN.strip("\n") + "\n" + anchor, 1)
plan.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("framework_plan.md: Section 92.5 inserted before Section 93")

ROWS = [
    ("pll_trace/page_pll_trace.py", "The Lock-in page's PLL quantities in Strip chart shows, the tickboxes (as first written, one Show row, which `page_show_split.py` then split), the strip chart's PLL lines, the X-Y plot's filter. Argument: the repository root.", "Historical"),
    ("pll_trace/page_check_pll_trace.py", "The PLL lines' and the tickboxes' cases of `frontend/checks/lockin_units_check.js`. Argument: the repository root.", "Historical"),
    ("pll_trace/render_pll_trace.py", "The Lock-in page with synthetic 24-channel frames in a headless Edge with a fresh profile against `zoom_render_check`'s stand-in pages (no engine, no gateway): the strip chart with PLL frequency and with PLL phase error, and the Plots panel. Arguments: the repository root, the output folder.", "Plan Figure 238, `framework_pll_strip_freq`"),
    ("pll_trace/notes_pll_built.py", "interfaces.md Sections 16.2, 8.2 and 16.5 on the PLLs' columns, Save CSV and the page; plan Section 92.5 (Table 217, Figure 238); these rows. Argument: the repository root.", "Historical"),
]
readme = NOTES / "scripts_archive" / "README.md"
raw = readme.read_bytes().decode("utf-8")
if "pll_trace/notes_pll_built.py" in raw:
    sys.exit("README.md already holds the rows")
eol = "\r\n" if "\r\n" in raw else "\n"
anchor = "| `fig_pll_trace.py` |"
i = raw.index(anchor)
j = raw.index(eol, i) + len(eol)
readme.write_bytes((raw[:j] + "".join(f"| `{a}` | {b} | {c} |{eol}" for a, b, c in ROWS) + raw[j:]).encode("utf-8"))
print(f"README.md: {len(ROWS)} rows")
