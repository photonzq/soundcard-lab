"""Plan Section 99.12, the zoom spectrum as built: the engine, the gateway and the window, Table 228 (the checks of
Section 99.4 at 160 dB and the build's own, as run), Figures 270 (the parts as built, fig_zoom_built.py) and 271 (the
window with made-up results, from frontend/checks/zoomspectrum_render_check.py), what the build decided on its own and
what is not done; a sentence in Section 99's opening naming Sections 99.7 to 99.12.

Appends to the end of notes/framework/framework_plan.md (after 99.11), in the file's own line endings; refuses to run
twice or without Section 99.11.

Run:  python notes_zoom_built.py REPO_ROOT
"""
import sys
from pathlib import Path

TEXT = r"""
### 99.12 The zoom spectrum as built

The list of Section 99.9, with the answers of Section 99.11, is built in the engine, the gateway and a window of its
own, and checked with Section 99.4's checks at 160 dB and the build's own (Table 228). Figure 270 shows the parts and
Figure 271 the window with made-up results. The contract, every command, field and message, is interfaces.md
Section 40.

**The engine.** `lockin_feed` writes the IQ product of the tapped demodulator (Eq. 370) for every frame into the
zoom's buffer before the demodulator's sections, NaN for a frame without a reference, and notes the demodulator's
phase offset and its restarts; the demodulator's own output, history and log are unchanged (`engine/src/lockin.h`,
`LockinTap`). While the zoom runs, the live processor feeds the bank in pieces of at most 4096 frames, each piece's
product going into the zoom. The chain (`engine/src/zoom.h`, `zoom.cpp`) is the half-band stages of Table 225 at
160 dB, their taps generated into `engine/src/zoom_coeffs.h` by `scripts_archive/zoom/zoom_coefficients.py` from
`zoom_design_numbers.py`'s design (each at least 163.6 dB down, `research_records/zoom/zoom_coefficients.txt`), run
in the polyphase form with zero taps skipped and symmetric pairs added first, in double precision, its outputs at the
capture indices that are multiples of $2^m$. A reset drops the outputs of the first $2\tau$ frames. The counted
outputs go into a ring that only the processing thread writes; a worker thread of the zoom's own transforms each
completed record into the RMS average and the rows, and the record in progress at the update rate, and publishes them in
results slot 12 (kind 13, layout version 12). Codes 85 to 87 set it, switch it off and act on its average. The engine
keeps the setting and sets it again after a reopen of the input, and its console names lost records and slow feeds
once a second.

**The gateway.** The page message `zoom` (`set`, `off`, `clear`, `stop`, `continue`), the settings in the state's field
`zoom`, kept only when the engine takes them and sent again to an engine found later, since the zoom runs on until it
is switched off; the slot passed on to the pages that show the view `zoom` as kind 10 (the average and the record in
progress, newest only) and kind 11 (the rows not sent yet, a time series of its own); the newest rows of the zoom
running kept, at most 256 and 4 MiB, for a window opened again; the REST front end's names `zoom` and `zoom_rows`.

**The window.** `/static/zoomspectrum.html`, opened by Zoom in the main page's spectrum heading and by Zoom spectrum in
the Lock-in page's demodulator panel (with that demodulator chosen), in one window named `scm-zoom`, with a connection of
its own. Its centre is typed, a generator tone, a PLL or the main page's spectrum cursor; it sets the demodulator's
reference with the Lock-in page's own message, so that the Lock-in page follows, and then the zoom. The average is
the trace, the record in progress lighter beside it, with a progress bar; levels per line, as a density, in dBc and in
dBc/Hz in the spectrum's units; the offset from the centre by default and the absolute frequency by a switch; a
spectrogram and a 3D view of its own, one row per completed record, that fold away. The 3D view is drawn by the 3D
waterfall's own code, which moved into `frontend/web/wf3d.js` for both windows to share; the 3D waterfall window draws
as before (its page check passes unchanged).

![Figure 270](figures/framework_zoom_built.png)

*Figure 270. The zoom spectrum as built: the lock-in bank's IQ product tapped before its sections, the half-band chain,
the ring and the worker thread in the engine, the result slot, the gateway with the settings, frames and rows it keeps,
and the zoom window, which the main page and the Lock-in page open; the window's settings reach the engine as commands
through the gateway. Built and checked. Drawing: `scripts_archive/zoom/fig_zoom_built.py`.*

![Figure 271](figures/framework_zoom_window.png)

*Figure 271. The zoom window in a headless Edge with made-up results, not a measurement: a carrier at 1 kHz on the
centre line with a skirt, the mains' sidebands at ±50 Hz and ±100 Hz, a spur that drifts across the records, at
$m = 8$ and 1600 lines (146.5 Hz span); the record in progress a quarter filled, lighter and broader beside the
average; below, the spectrogram and the 3D view of 40 records. Source: `frontend/checks/zoomspectrum_render_check.py`.*

*Table 228. The checks as run on Windows (release build): Section 99.4's at 160 dB and the build's own. Sources:
`research_records/zoom/zoom_checks_output.txt`, `zoom_reference_check_output.txt`, `zoom_gateway_check_output.txt`,
`zoomspectrum_page_check_output.txt`, `zoomspectrum_render_check_output.txt`.*

| Check | Result | Limit |
|---|---|---|
| Each stage, from the taps the engine holds ($2^{14}$ frequencies per band) | Lengths 95, 31, 19, 15, 11, 11, 7, 7, as Table 225; passband deviation at most $5.8 \times 10^{-8}$ dB; rejection 163.6 to 194.0 dB | $10^{-6}$ dB; 160 dB |
| The chain, $m$ = 1 to 20: over the span, and wherever a frequency up to $f_s/2$ folds into it | Deviation at most $1.5 \times 10^{-7}$ dB; rejection at least 163.9 dB at every $m$ (every fold up to $m = 12$, the first 4096 and every 64th after for $m$ = 16 and 20) | $10^{-3}$ dB; 160 dB |
| The chain as it runs ($m = 6$, from capture index 1, in uneven pieces) against its response | Tones in the span within $2.3 \times 10^{-13}$ dB; a tone folding into it 226.6 dB down, as its response, within $8 \times 10^{-8}$ dB | $10^{-9}$ dB; 0.05 dB |
| The delay from an impulse ($m = 6$) | The largest output exactly $\tau$ = 1859 frames after the impulse, the outputs symmetric about it | exact |
| Cost (Eq. 374) and delay (Eq. 375) at $m = 10$ | 8.209 multiplies per input sample; $\tau$ = 29.09 output periods | 8.21 and 29.1 (Section 99.8) |
| Against `scipy.signal.upfirdn`, stage by stage ($m = 10$, $2^{18}$ inputs in uneven pieces) | Largest difference over largest value $4.0 \times 10^{-16}$ to $8.7 \times 10^{-16}$ per stage, $1.9 \times 10^{-15}$ for the whole chain | $10^{-13}$; $10^{-12}$ |
| The whole zoom ($m = 6$, $N = 128$, HFT144D): a tone 7 lines above the centre at 0.5 FS, and one folding onto line $-20$ | The tone's line $-6.02060$ dBFS, $20\log_{10} 0.5$ within $7.1 \times 10^{-8}$ dB; the alias's line $-171.0$ dBFS, at the float32 input's floor ($-171.2$ dBFS beyond the tone's main lobe) | $10^{-3}$ dB; $-166$ dBFS; $-140$ dBFS |
| A phase offset set live half way through a record | The record's tone line within $7.1 \times 10^{-8}$ dB, and no reset | $10^{-3}$ dB |
| Forty records fed at once, far faster than a capture | Every record averaged or lost (34 to 37 lost in five runs, as the worker happened to wake), the loss counted in the result | none lost unaccounted |
| The average and the states | Clear; a count of 3 complete and kept; Stop and Continue; a new reference starts again; the states demodulator off, no reference, band outside | as Section 40.1 |
| The gateway (`zoom_check`) and the pages (`zoomspectrum_page_check.js` and the main page's, header, replies, Lock-in units and 3D waterfall checks) | 91 of 91; 78 of 78; all others pass | all pass |
| The window in a headless Edge: the 3D view drawn slice by slice (design B) against a full repaint | 211 of 150 288 pixels off by more than 8 of 255 (0.14 %), single pixels at slices' edges | 0.2 % |

The decimation is therefore what its design says to the rounding of double precision: SciPy's reference agrees within a
few units of the last bit, every fold into the span lies at least 163.9 dB down, and a tone reads its level in its line
within $10^{-7}$ dB. The design B comparison differs only at the anti-aliased edges of slices drawn behind others, most
where many steep slices cross at the carrier; the window draws every slice again once no row has come for 1 s, as the 3D
waterfall window does, so that the picture at rest is the full repaint's.

**What the build decided on its own**, beyond Section 99.10's list:

- *The main page's spectrum cursor is the crosshair under the mouse*: the spectrum has no fixed marker, so the main page
  sends the frequency under it while the mouse hovers over the spectrum, at most every 50 ms and when it changes, and
  the window keeps the last one for its centre Spectrum cursor.
- *A list changed while the zoom runs applies at once*: a new Span, Lines or Window starts a new zoom, a new update rate
  or count changes in place, and a new demodulator or centre sets the reference and the zoom again.
- *A refusal is said in the window with its numbers*, the band's ends and $0.47 f_s$, before anything is sent; the
  engine refuses too, with a reply short enough for a command's (31 characters), the numbers on its console.
- *The record in progress is shown from 16 outputs on*; a line without power reads $-300$ dBFS and a trace without a
  value NaN, which the window leaves out.

**Not done, or not checked.** The zoom has not run with an interface: no engine was started and nothing was measured.
It has not been built or checked on the Linux test computer. A preset does not hold the zoom's settings: a `zoom`
section of the preset file (interfaces.md, Section 36) would be a change of its own. The gateway check
`engine_link_check`, which starts an engine of its own, was not run; every other engine, gateway and page check passes,
and the build has no compiler warning.
"""

OPENING_OLD = """design (99.5), and the choices left to the user (99.6).
"""
OPENING_NEW = """design (99.5), and the choices left to the user (99.6). Sections 99.7 to 99.9 record the user's answers and the design
as decided, 99.10 and 99.11 the questions the build raised and their answers, and 99.12 the zoom spectrum as built.
"""


def main(root):
    plan = Path(root) / "notes" / "framework" / "framework_plan.md"
    raw = plan.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    if "### 99.12 " in t:
        print("Section 99.12 is there already; nothing written")
        return 1
    if "### 99.11 " not in t:
        print("Section 99.11 is missing; nothing written")
        return 1
    if t.count(OPENING_OLD) != 1:
        print("Section 99's opening not found once; nothing written")
        return 1
    t = t.replace(OPENING_OLD, OPENING_NEW)
    if not t.endswith("\n"):
        t += "\n"
    plan.write_bytes((t + TEXT).replace("\n", eol).encode("utf-8"))
    print("appended Section 99.12 and named 99.7 to 99.12 in Section 99's opening")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "."))
