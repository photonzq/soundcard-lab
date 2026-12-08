import pathlib
import sys

p = pathlib.Path(sys.argv[1])
s = p.read_text(encoding="utf-8")


def rep(old, new):
    global s
    assert s.count(old) == 1, (s.count(old), old[:90])
    s = s.replace(old, new)


# ---- Section 1: files and ownership ------------------------------------------------------------------------------------
rep("""| Engine command path | `engine/src/command_ring.h`, `engine/src/engine_dir.h`, `engine/src/engine_dir.cpp`, `engine/src/gen_commands.h`, `engine/src/gen_commands.cpp`, `engine/src/shm_access.cpp`, `engine/apps/engine_main.cpp`, `engine/checks/command_checks.cpp` | Directory mapping, command mapping, helper library (Sections 3 to 6) |""",
    """| Engine command path | `engine/src/command_ring.h`, `engine/src/engine_dir.h`, `engine/src/engine_dir.cpp`, `engine/src/gen_commands.h`, `engine/src/gen_commands.cpp`, `engine/src/shm_access.cpp`, `engine/apps/engine_main.cpp`, `engine/checks/command_checks.cpp`, `engine/tools/layout_dump.cpp` | Directory mapping, command mapping, helper library, the commands the engine executable executes (Sections 3 to 6) |""")
rep("""| Front end | `frontend/` | Gateway and page protocol (Section 8), page colours and fonts (Section 9) |""",
    """| Front end | `frontend/` | Gateway and page protocol (Section 8), page colours and fonts (Section 9), measurements (Section 18) |

The command path and the front end are edited by one line of work, which owns these files: the engine executable and
the render-time queue, the gateway (`frontend/gateway.py`), the client package (`frontend/scm_client/`), the page
(`frontend/web/index.html`, `app.js`, `style.css`) and the front end's checks. Another line of work that needs a change
in one of them, such as the layout rules of Section 9.1 applied to a panel, waits until the owner has committed its
edits, makes its change in its own commit, and says here what it changed; the two never edit the same file at the same
time.""")
rep("""- Every client: the control mapping's layout version is 4.""",
    """- Engine core, asked by the command path: the sweep source does not pass through the source envelope
  (`sweep_value` in `generator.cpp` applies neither the stop index with its ramp nor the burst gate), so a sweep can
  be neither ramped out nor gated in bursts. Until it does, the engine executable ends a stopped or replaced sweep by
  letting the sweep in progress finish with its fade and not repeat (Section 5), and code 42 has no effect on a sweep.
- Every client: the control mapping's layout version is 4.""")

# ---- Section 3: one engine per Windows session ------------------------------------------------------------------------
rep("""## 4. Commands: the command mapping""", """One engine runs per Windows session: the directory mapping's name is fixed, so a second engine that starts while one
runs takes the directory over (or fails to open a device the first holds in exclusive mode). A client that started an
engine itself compares the directory's `engine_pid` with the process it started before it trusts the directory.

## 4. Commands: the command mapping""")

# ---- Section 5: the codes the engine executable executes ---------------------------------------------------------------
rep("""| 99 | `SHUTDOWN` | none | none | none | Stops the streams and ends the engine |

Amplitudes above the output's level limit are held at the limit, and the reply says so.""",
    """| 30 to 38 | the live oscilloscope and spectrum | | as in Section 11.3 | as in Section 11.3 | as in Section 11.3, with the details below |
| 40 | `SOURCE_SET` | source number 0 to 7 | as in Section 12, with the details below | `results[0]`: output index at which the change starts, `results[1]`: the amplitude applied, `results[2]`: the multitone's crest factor or the sweep's length in s | Starts the source with a ramp, or replaces the source of that number with a cross-fade |
| 41 | `SOURCE_OFF` | source number | none | none | Ramps the source out (a sweep finishes the sweep in progress) |
| 42 | `SOURCE_BURST` | source number | `args[0]` period (s), `args[1]` on time (s); period 0 ends the bursts | none | Gates the source (not a sweep, Section 1) |
| 43 | `SOURCE_STATUS` | none | none | `results[0]`: bit $k$ set while source number $k$ plays, `results[1]`: source changes dropped because the generator was full | The command path's query, so that a client sees a sweep played once end by itself |
| 99 | `SHUTDOWN` | none | none | none | Stops the streams and ends the engine |

Amplitudes above the output's level limit are held at the limit, and the reply says so; for code 40 this applies to
the peak amplitude, the rms value of a noise and the value of DC alike, and to each multitone tone.

**Code 40 in detail**, as the engine executable reads it (`iargs[0]` = kind + 256 × sub-kind):

| Kind | Code | Sub-kind | `iargs[2]` | `iargs[3]` | `args` used |
|---|---|---|---|---|---|
| White noise | 3 | 0 uniform, 1 Gaussian | seed | | `args[1]` rms, `args[5]` ramp |
| Pink noise | 4 | | seed | | `args[1]` rms, `args[5]` ramp |
| Wave | 5 | 0 square or pulse, 1 triangle, 2 sawtooth | | | `args[0]` frequency, `args[1]` peak amplitude, `args[2]` duty (0 means 0.5), `args[5]` ramp, `args[7]` phase |
| DC | 6 | | | | `args[1]` value, `args[5]` ramp |
| Sweep | 7 | 0 exponential, 1 synchronized, 2 linear | | | `args[0]` $f_1$, `args[1]` amplitude, `args[3]` $f_2$, `args[4]` length, `args[5]` fade, `args[6]` repeat period (0 once) |
| Periodic noise | 8 | 0 white, 1 pink | period ($2^k$ frames, at least 16) | seed | `args[0]` band low, `args[1]` rms, `args[3]` band high, `args[5]` ramp |
| Multitone | 9 | 0 Schroeder, 1 random, 2 zero phases | period ($2^k$ frames) | number of tones, 1 to 4 | the tones in `text` as pairs "frequency amplitude" separated by spaces, for example `700 0.1 2100 0.1`; `args[5]` ramp |
| Maximum-length sequence | 10 | | order, 2 to 20 | | `args[1]` amplitude, `args[5]` ramp |

`iargs[1]` is the channel mask (0: every channel). Times are in seconds; a ramp of 0 takes the engine's ramp
(`--ramp-ms`). White noise (kind 3) is an addition of the command path to the kinds of Section 12.

**Codes 30 to 38 in detail.** Code 30 with an auto time-out of 0 (`args[5]`) takes 0.25 s. The generator trigger
reads the tone's phase reference, which the render thread publishes after every change of the tone, and the engine
sets the scope again whenever that reference changes (a new frequency, or the tone started or stopped) and when code
35 gives a new $\Delta$; a tone that does not play gives no triggers, and the reply of code 30 says so. Code 33's
`args[1]` is the shortest time between two published spectra. Codes 37 and 38 act on the spectrum last set, so a
client sends code 37 again after each code 33.""")

# ---- Section 6: sources and memory ----------------------------------------------------------------------------------
rep("""## 7. Atomic operations from Python: the helper library""", """**Sources (codes 40 to 42).** The command thread builds each source whole on a staging generator with the output's
channels and rate, including the tables of the periodic noise, the multitone and the maximum-length sequence, and
posts the finished source through the same queue; the render thread copies it into the generator at the first index of
a block, with its start index there, and never allocates. A source that replaces another of the same number
cross-fades with it. A source that has ended (its ramp-out done, or a sweep played to its end) is removed at a later
block, and the memory it owns goes back to the command thread through a second queue of 64 pointers, which frees it;
when that queue is full the removal waits. The render thread also publishes, for each source number, whether it plays
(read by code 43), and for each tone its phase reference under a sequence count (read by the generator trigger).

## 7. Atomic operations from Python: the helper library""")

# ---- Section 8: the page's messages ------------------------------------------------------------------------------------
rep("""The gateway is a Python process on the engine's computer. It reads the shared memory, computes the scope, the
spectrum and the rows of the spectrogram with NumPy,""", """The gateway is a Python process on the engine's computer. It sets the engine's live oscilloscope and spectrum with
the commands of Section 11.3 and forwards their results (Section 10), computes the rows of the spectrogram and the
measurements of Section 18 with NumPy,""")
rep("""| `spectrogram` | `nfft` (a power of two from 256 to 16384)""",
    """| `scope`, further fields | `trigger` (`edge`, `window`, `pulse` or `generator`), `slope` may also be `either`, `hysteresis` (FS), `low` and `high` (the window, FS), `window_when` (`exit` or `enter`), `pulse_negative` (true or false), `pulse_condition` (`shorter`, `longer`, `inside` or `outside`), `width_min` and `width_max` (s), `gen_tone` (0 to 3), `gen_phase_deg` (the trigger phase in degrees), `delta` (the offset $\\Delta$ in frames, code 35). With the engine's results, `action` `single` in free-running mode takes the first trace and then stops the scope |
| `spectrogram` | `nfft` (a power of two from 256 to 16384)""")
rep("""| `views` | `scope`, `spectrum`, `spectrogram` (true or false)""",
    """| `measure` | `f_lo` and `f_hi` (the measurement band in Hz), `harmonics` (1 to 50) |
| `source` | `slot` (source number 0 to 7), `kind` (`white`, `pink`, `wave`, `dc`, `sweep`, `periodic`, `multitone` or `mls`), `sub` (the sub-kind of code 40), `freq`, `freq2` (Hz), `level_db` (dBFS: a peak amplitude for the wave, the sweep, the multitone's tones and the sequence; an rms value referred to a full-scale sine, $\\sigma = 10^{L/20}/\\sqrt{2}$, for the noises), `value` (DC, FS), `duty` (0 to 1), `phase_deg`, `length` and `repeat` (s), `fade_ms` and `ramp_ms` (ms), `period` (frames), `order`, `seed`, `tones` (up to four pairs [frequency, level in dBFS]), `channels` (output mask), and then `on` (true: start or change; false: stop) or `burst` (true: set `burst_period` and `burst_on`, in s) |
| `views` | `scope`, `spectrum`, `spectrogram` (true or false)""")
rep("""`spectrum` (the settings, with `bin_hz`, `target`, the count $N$ in force, 0 for an unbounded linear average, `hold` and `complete`),""",
    """`spectrum` (the settings, with `overlap`, `bin_hz`, `hop`, `target`, the count $N$ in force, 0 for an unbounded linear average, `hold` and `complete`), `engine_live` (true while the engine computes the scope and the spectrum; false when the gateway computes them with its reference code, for an engine without a results mapping), `measure` (the band and harmonics), `sources` (eight records with the settings of each source number and `on`, `playing` from code 43, `applied_db`, `info` and `message`),""")
rep("""`target`, `complete`, `hold`, `data_seconds` (the continuous data the averaged segments span) |""",
    """`target`, `complete`, `hold`, `data_seconds` (the continuous data the averaged segments span), `equivalent_segments`, `source` (`engine` or `gateway`), `measurements` (`waveform`: per input channel `mean`, `rms`, `ac_rms`, `max`, `min`, `pp`, `crest`, `rms_dbfs`, `freq_hz`; `spectrum`: per input channel `f1_hz`, `level_dbfs`, `harmonics` [`n`, `freq_hz`, `dbc`], `thd_pct`, `thd_db`, `thdn_pct`, `thdn_db`, `sinad_db`, `snr_db`, `enob`, `noise_dbfs`, `noise_density_db`, `band_hz`; Section 18) |""")
rep("""Scope traces are sent at the gateway's update rate (30 per second by default) when a new trace exists;""",
    """With the engine's results, the scope and spectrum messages carry the engine's values unchanged (Section 10: the
pairs flag, `x0`, `dx`, the cross row with flag bit 1 of the page's header for flag bit 5 of the result), and a
result published before a command that changed the settings is not sent. Scope traces are sent at the gateway's
update rate (30 per second by default) when a new trace exists;""")

# ---- Section 18: measurements ------------------------------------------------------------------------------------------
rep("""## References""", """## 18. Measurements in the gateway

The page shows basic measurements of the waveform and of the spectrum for every input channel. The gateway computes
them (`frontend/scm_client/measure.py`) at the readout rate from what the page shows: the waveform measurements from
the raw frames of the latest trace, read from the input ring by the trace's `first_index` and `end_index` (so a trace
reduced to minimum-maximum pairs is measured on all its frames), and the spectrum measurements from the latest
spectrum, converted back from dBFS to the one-sided power $P_k$ in FS² per bin. They can move into the engine later
like the scope and the spectrum did.

**Waveform.** For the frames $x_i$ of one channel: the mean, the rms value $\\sqrt{\\overline{x^2}}$, the ac rms value
$\\sqrt{\\overline{x^2} - \\bar{x}^2}$, the largest and smallest value and their difference, the crest factor (largest
magnitude over rms), the rms level $20 \\log_{10}(x_\\mathrm{rms}\\sqrt{2})$ dBFS (a full-scale sine reads 0 dBFS), and the
frequency from the rising crossings of the mean, armed after the signal has gone a tenth of the half peak-to-peak value
below it and located between frames by linear interpolation: $f = (n_c - 1) f_s / (t_{n_c} - t_1)$ for $n_c \\ge 2$
crossings at fractional frame times $t_1 \\ldots t_{n_c}$.

**Spectrum.** In the band from `f_lo` to `f_hi` (limited to $f_s/2$), with $B$ the window's equivalent noise
bandwidth in bins and $h$ the half width of its main lobe in bins (1 rectangular, 2 Hann, 4 and 7 for the 4- and
7-term Blackman-Harris windows, 5 flat top, the number of cosine terms):

- the fundamental is the largest line; its power is $P_1 = \\sum_{|k - k_1| \\le h} P_k / B$, its level
  $10 \\log_{10}(2 P_1)$ dBFS, and its frequency the power-weighted centre of the lobe;
- harmonic $n$ is the power in a lobe of $h$ bins around $n f_1$, $P_n$, given in dBc, $10 \\log_{10}(P_n/P_1)$, for
  $n = 2$ to `harmonics` + 1 inside the band;
- $\\mathrm{THD} = \\sqrt{\\sum_n P_n / P_1}$ (also in dB), $\\mathrm{THD{+}N} = \\sqrt{(P_\\mathrm{band} - P_1)/P_1}$ with
  $P_\\mathrm{band} = \\sum_\\mathrm{band} P_k / B$, and $\\mathrm{SINAD} = -\\mathrm{THD{+}N}$ in dB;
- the noise $P_N$ is the mean of $P_k$ over the band's bins outside the fundamental's and the harmonics' lobes and a
  guard of $h$ more bins on each side, times the band's bins, divided by $B$; $\\mathrm{SNR} = P_1/P_N$; the noise also
  as an rms level $10 \\log_{10}(2 P_N)$ dBFS and as a mean density $10 \\log_{10}(P_N/\\Delta f_\\mathrm{band})$ dB relative
  to FS²/Hz;
- ENOB referred to full scale, $(\\mathrm{SINAD}_\\mathrm{FS} - 1.76)/6.02$ with
  $\\mathrm{SINAD}_\\mathrm{FS} = 10 \\log_{10}(0.5/(P_\\mathrm{band} - P_1))$, which equals the usual ENOB for a full-scale
  tone and refers a weaker tone's noise and distortion to full scale.

**The window matters for noise.** On a tone of amplitude 0.5 (997 Hz) with harmonics of 0.005 and 0.0005 and white
noise of rms $10^{-4}$, averaged over 4 s with $n_\\mathrm{fft} = 16384$, the THD reads 1.00497 % (1.00499 % expected)
and the THD+N 1.00533 % (1.00532 %). The noise is $-77.79$ dBFS in the band from 20 Hz to 20 kHz. With the 7-term
Blackman-Harris window the measured noise is 0.02 dB from that, and so is the SNR. With the flat-top window the noise
reads 0.48 dB high, and a guard of 20 bins still leaves 0.33 dB: its far sidelobes lie above a floor about 104 dB
below the tone. The 4-term Blackman-Harris window needs the guard of $h$ bins to come within 0.02 dB. Noise, SNR and
THD+N next to a strong tone are therefore measured with the 7-term window, and the levels of the lines, where the
flat-top window's flat top matters, with either (`frontend/checks/processing_checks.py`).

## References""")
p.write_text(s, encoding="utf-8")
print("interfaces.md: Sections 1, 3, 5, 6, 8 and 18")
