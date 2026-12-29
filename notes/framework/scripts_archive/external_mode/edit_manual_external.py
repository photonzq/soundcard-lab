"""The manual's description of the FRA's external mode as built (framework_plan.md, Section 176.11; the user's choice of
176.8: Chapters 9 and 23 once the mode is built).

One-off edit, run from the repository's root: Chapter 9 gains the section "Excitation from elsewhere"
(manual_ch09_external.md beside this script) before "The measurements list", the setup table's new fields and the
fields that a run with no output drops, and pointers in "Method and stimulus" and "Stimulus outputs"; Chapter 23 gains
"Excitation from elsewhere: the averages per FFT bin" (manual_ch23_external.md) before the harmonic responses, and a
pointer in "The external trigger"; the bibliography gains SciPy's spectral code; the source map gains the two
sections and the new equations. Each replacement must match exactly once; the files keep their own line endings.
"""
from pathlib import Path

here = Path(__file__).resolve().parent


def edit(path, pairs):
    p = Path(path)
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = t.count(old)
        assert n == 1, (path, n, old[:90])
        t = t.replace(old, new)
    if crlf:
        t = t.replace("\n", "\r\n")
    p.write_bytes(t.encode("utf-8"))
    print("edited", path)


ch09 = (here / "manual_ch09_external.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n") + "\n\n"
ch23 = (here / "manual_ch23_external.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n") + "\n\n"

edit("notes/manual/ch09_fra_page.md", [
    ("| **Stimulus outputs** | output 1 | one tick box per output, at least one ticked | all but External trigger |",
     "| **Stimulus outputs** | output 1 | one tick box per output; none ticked, nothing played "
     "([@sec:fra-page-external]) | all but External trigger |"),
    ("| **Normalize at 1 kHz** | ticked | | stepped sine, one input |",
     "| **Normalize at 1 kHz** | ticked | | stepped sine with an output, one input |"),
    ("| **Log-spaced points** | 20 | at least 2 | stepped sine |",
     "| **Log-spaced points** | 20 | at least 2 | stepped sine with an output |"),
    ("| **Stimulus peak (dBFS)** | −24 | at most 0, in steps of 0.5 dB | all but External trigger |",
     "| **Stimulus peak (dBFS)** | −24 | at most 0, in steps of 0.5 dB | all with an output but External trigger |"),
    ("| **Settle (ms)** | 70 | at least 5 | stepped sine |",
     "| **Settle (ms)** | 70 | at least 5 | stepped sine with an output |"),
    ("| **Minimum dwell (ms)** | 240 | above 0 | stepped sine |",
     "| **Minimum dwell (ms)** | 240 | above 0 | stepped sine; with no output, the segment |\n"
     "| **Delay (ms)** | 0 | from 0 to below one segment | stepped sine with no output |"),
    ("| **Automatic refinement** | off | gear: its rule | stepped sine |",
     "| **Automatic refinement** | off | gear: its rule | stepped sine with an output |"),
    ("| **Align time (s)** | 1 | at least 0.1 | stepped sine, one input |",
     "| **Align time (s)** | 1 | at least 0.1 | stepped sine with an output, one input |"),
    ("| **Decay tail (s)** | 1 | above 0 | the sweeps and External trigger |",
     "| **Decay tail (s)** | 1 | above 0 | the sweeps and External trigger |\n"
     "| **Hits averaged** | 1 | 1 to 65 535; from 2, two inputs | External trigger |\n"
     "| **Window time constant (s)** | 0 | 0 or more; 0 for none | External trigger, from 2 hits |"),
    ("a positive level and falling for a negative one; it records from 0.1 s before that sample, the time zero, to the "
     "Decay\ntail after it ([@sec:fr-impulse]).",
     "a positive level and falling for a negative one; it records from 0.1 s before that sample, the time zero, to the "
     "Decay\ntail after it ([@sec:fr-impulse]). Given more than one hit, it averages them ([@sec:fra-page-external])."),
    ("chosen outputs play, for example \"Output 1 also plays the tone generator: a run's response would contain it.\", "
     "since a\nresponse recorded through them would contain those signals too.",
     "chosen outputs play, for example \"Output 1 also plays the tone generator: a run's response would contain it.\", "
     "since a\nresponse recorded through them would contain those signals too. With every box unticked the Stepped "
     "sine plays\nnothing and averages the two inputs ([@sec:fra-page-external])."),
    ("## The measurements list {#sec:fra-page-list}\n", ch09 + "## The measurements list {#sec:fra-page-list}\n"),
])

edit("notes/manual/ch23_frequency_response.md", [
    ("recorded waveform itself, in the input's units; with two, the response input divided by the trigger input over the\n"
     "analysis band, the Excite margins left aside.\n",
     "recorded waveform itself, in the input's units; with two, the response input divided by the trigger input over the\n"
     "analysis band, the Excite margins left aside. With more than one hit asked for, the run averages the hits at every\n"
     "FFT bin instead ([@sec:fr-external]).\n"),
    ("## Harmonic responses from a synchronised sweep {#sec:fr-harmonics}\n",
     ch23 + "## Harmonic responses from a synchronised sweep {#sec:fr-harmonics}\n"),
])

edit("notes/manual/references.bib", [
    ("% [D9]\n@misc{kapitanov_bh7,",
     "@misc{scipy_spectral,\n"
     "  author       = {{SciPy developers}},\n"
     "  title        = {{SciPy} 1.18.1, scipy/signal/\\_spectral\\_py.py},\n"
     "  howpublished = {Source code},\n"
     "  note         = {functions welch (window='hann' and detrend='constant' at lines 497 and 498, noverlap = "
     "nperseg // 2 at lines 526 and 527) and csd (lines 672 and 673, and 699 to 701)}\n"
     "}\n\n"
     "% [D9]\n@misc{kapitanov_bh7,"),
])

edit("notes/manual/source_map.md", [
    ("| `sec:fra-page-list`, the measurements list |",
     "| `sec:fra-page-external`, excitation from elsewhere | P176, P176.8 to P176.11 | I8.5, I13.14 | `fra.html` (the "
     "no-output line, Delay, Hits averaged, Window time constant and their bubbles), `fra.js` (`noOutput`, `freeMode`, "
     "`showState`, `fieldProblem`, `showStatus`, `externalText`), `fra_fit.js` (Q, window out), "
     "`engine/src/fra_run.cpp` (`fra_start_free`, `run_free`, `start_hits`, `run_hits`), `gateway/src/fra.cpp` "
     "(`x_result`) |\n"
     "| `sec:fra-page-list`, the measurements list |"),
    ("| `sec:fr-harmonics`, harmonic responses from a synchronised sweep |",
     "| `sec:fr-external`, excitation from elsewhere: the averages per FFT bin | P176 (Eqs. 575 to 577), P176.9 (Eq. "
     "578), P176.11 | I13.14 | `engine/src/xspectrum.cpp` (`xspec_feed`, `xspec_equivalent`, `xspec_add_record`), "
     "`engine/src/fra_run.cpp` (`publish_x`, `force_window`, `take_record`), `frontend/web/fra_fit.js` |\n"
     "| `sec:fr-harmonics`, harmonic responses from a synchronised sweep |"),
    ("| `eq:fr-ratio-bias` | Eq. 574 (P175) | `eq:fr-ratio-db` | — (derived here) |",
     "| `eq:fr-ratio-bias` | Eq. 574 (P175) | `eq:fr-ratio-db` | — (derived here) |\n"
     "| `eq:fr-x-averages` | — (Herlufsen's Eqs. (2.4), (2.5) and (2.7)) | `eq:fr-x-oc` | Eq. 578 (its first line) |\n"
     "| `eq:fr-x-equivalent` | Eq. 578 | `eq:fr-x-delay` | Eq. 576 |\n"
     "| `eq:fr-x-snr` | Eq. 575 (its right side) | `eq:fr-x-window` | Eq. 577 |"),
])
