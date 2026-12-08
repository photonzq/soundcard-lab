import pathlib
import sys

p = pathlib.Path(sys.argv[1])
s = p.read_text(encoding="utf-8")


def rep(old, new):
    global s
    assert s.count(old) == 1, (s.count(old), old[:80])
    s = s.replace(old, new)


rep('''# First front end: scope, spectrum, spectrogram and tone generator

A web page that shows the engine's input as a triggered scope, an averaged spectrum and a spectrogram, and sets a sine
on the output,
served by a Python gateway that reads the engine's shared memory.''', '''# First front end: scope, spectrum, spectrogram, measurements and signal generator

A web page that shows the engine's input as a triggered scope, an averaged spectrum and a spectrogram with basic
measurements of both, and sets a tone and the generator's other signals on the output, served by a Python gateway. The
engine computes the scope and the spectrum itself and publishes them in shared memory; the gateway sets them with
commands, forwards them, and computes the spectrogram and the measurements.''')
rep('''| Engine | `engine/apps/engine_main.cpp`, built as `engine.exe` | Opens one input and one output stream, writes the input into its stream mapping, plays the generator, and takes commands from the command ring in shared memory |''',
    '''| Engine | `engine/apps/engine_main.cpp`, built as `engine.exe` | Opens one input and one output stream, writes the input into its stream mapping, runs the live oscilloscope and spectrum and publishes them in the results mapping, plays the generator's tones and sources, and takes commands from the command ring in shared memory |''')
rep('''`reader` (the reader of the stream mapping, Eq. 7 of the plan), `processing` (scope, spectrum and spectrogram rows), `accent` (the Windows accent colour) |''',
    '''`reader` (the reader of the stream mapping, Eq. 7 of the plan, and a copy of a range of frames), `results` (the reader of the engine's results mapping), `processing` (the reference scope, spectrum and spectrogram rows), `measure` (the measurements), `accent` (the Windows accent colour) |''')
rep('''| Gateway | `frontend/gateway.py` | Serves the page, sends it the traces over a WebSocket, and turns its tone settings into commands |''',
    '''| Gateway | `frontend/gateway.py` | Serves the page, sets the engine's scope and spectrum with commands and sends the page their results over a WebSocket, computes the spectrogram rows and the measurements, and turns the tone and source settings into commands; with an engine that publishes no results it computes the scope and the spectrum with the reference code |''')
rep('''| Checks | `frontend/checks/` | `layout_check.py`, `processing_checks.py`, `page_logic_check.js`, `page_render_check.py`, `end_to_end_check.py` |''',
    '''| Checks | `frontend/checks/` | `layout_check.py`, `processing_checks.py`, `page_logic_check.js`, `page_render_check.py`, `engine_results_check.py`, `end_to_end_check.py` |''')
rep('''- **Scope**: time span from 1 ms to 1 s, vertical range, trigger mode (auto, normal, free running), slope (rising or
  falling), trigger level and channel, trigger position (0 to 100 % of the span before the trigger) and holdoff. The
  trigger crossing is located between samples, so the trace does not jitter by a sample. Holdoff works as on an
  oscilloscope: after an accepted trigger, crossings within the holdoff are ignored, which steadies the trace on bursts
  and complex waveforms. Run, Stop (the trace stays) and Single (the first trigger after pressing it, then stop; in
  free-running mode the first full span). Spans longer than two samples per pixel are drawn as minimum-maximum pairs
  per pixel. The trigger runs in the gateway, so its settings are shared by every page of one gateway.''',
    '''- **Scope**: computed by the engine. Time span from 1 ms to 1 s, vertical range, trigger mode (auto, normal, free
  running), trigger position (0 to 100 % of the span before the trigger) and holdoff, and the engine's four trigger
  types, each with its own fields: an edge (channel, rising, falling or either slope, level, hysteresis), a window (the
  signal leaves or enters the band between two levels), a pulse width (a pulse above or below the level that is
  shorter, longer, inside or outside two widths), and the generator's tone (a trigger phase, and the output-to-input
  offset in frames), which keeps a response standing still however noisy it is. In free-running mode the trigger's
  fields are hidden. The trigger crossing is located between frames, so the trace does not jitter by a frame. One
  button stops and runs the scope, and Single takes the first trigger after it is pressed (in free-running mode the
  first trace) and stops. Spans longer than two frames per pixel come as minimum-maximum pairs per pixel. The settings
  are shared by every page of one gateway.''')
rep('''- **Spectrum**: FFT length from 1024 to 262144, window (flat top, Blackman-Harris, Hann, rectangular), bottom of
  the dB scale.''', '''- **Spectrum**: computed by the engine. FFT length from 1024 to 262144, window (flat top, Blackman-Harris with 7 or
  4 terms, Hann, rectangular), overlap (none, 50, 75 or 87.5 %), bottom of the dB scale.''')
rep('''- **Tone generator**: frequency, level in dBFS (peak), output channels, Start and Stop.''',
    '''- **Measurements**: for every input channel, from the trace shown: the DC value, the rms and ac rms values and the
  rms level in dBFS, the largest and smallest value, the peak-to-peak value, the crest factor and the frequency; from
  the spectrum shown, in a band (20 Hz to 20 kHz by default, in a folded box with the number of harmonics): the
  fundamental's frequency and level, THD, THD+N, SINAD, SNR, ENOB referred to full scale, the noise as an rms level
  and as a density, and harmonics 2 to 5 in dBc. Noise, SNR and THD+N next to a strong tone call for the 7-term
  Blackman-Harris window, whose sidelobes stay far below the noise (the definitions and the checks are in
  `notes/framework/interfaces.md`, Section 18).
- **Signal sources**: eight source numbers besides the tone, each started, changed and stopped with one button and
  playing together: band-limited square, pulse, triangle and sawtooth waves; white noise (Gaussian or uniform) and pink
  noise; exponential, synchronized and linear sine sweeps, once or repeated; periodic noise in a band on the bins of a
  period; a multitone of up to four tones on the bins of a period, with Schroeder, random or zero phases (the engine
  reports its crest factor); a maximum-length sequence; and DC. Only the fields of the chosen kind are shown. Levels are
  in dBFS, a peak value for the waves, sweeps, multitone tones and sequences and an rms value referred to a full-scale
  sine for the noises; the engine holds every level at its limit. A changed setting of a playing source is applied at
  once, with a cross-fade. A folded box gates a source in bursts (an on time in every period). A stopped sweep
  finishes the sweep in progress.
- **Tone generator**: frequency, level in dBFS (peak), output channels, Start and Stop.''')
rep('''```powershell
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\end_to_end_check.py --silent
```''', '''```powershell
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\engine_results_check.py --silent
```

starts its own engine and talks to it directly: the engine's spectrum (7-term window, a linear average of 8 FFT
frames) against the reference code on the very frames the engine used, read back from the input ring (they agree to
the 32-bit floats of the result, about $10^{-5}$ dB), the cross-spectrum row likewise, and the scope's values against
the ring's frames (equal). Without `--silent` it also plays a tone and checks the edge trigger, the generator trigger
(successive traces stand still), the measured frequency, and the sources through the room: a square wave and its third
harmonic, a multitone's lines, pink noise and a maximum-length sequence raising the floor, and a sweep played once
ending by itself.

```powershell
& "C:\\ProgramData\\anaconda3\\python.exe" frontend\\checks\\end_to_end_check.py --silent
```''')
p.write_text(s, encoding="utf-8")
print("README updated")
