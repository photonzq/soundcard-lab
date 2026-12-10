"""Section 36.8 after the end-to-end test was run: Table 76's last column (the checks written, their names), and the
results, the faults found and fixed, and what remains. Argument: the repository root.
"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
s = p.read_text(encoding="utf-8")

edits = [
    ("*Table 76. The live checks of the end-to-end test: those that exist and run through a gateway, and those still to\nwrite.",
     "*Table 76. The live checks of the end-to-end test: those that existed and run through a gateway, and those written\nfor it."),
    ("| Check | What it covers through the gateway | Needs | State |",
     "| Check | What it covers through the gateway | Needs | Result on both gateways |"),
    ("| FRA through the gateway | Stepped and swept sine on the path, the response, `/fra/impulse`, the gated response, the CSV exports | Tone, loopback best | To write |",
     "| `fra_live_check` | Stepped and swept sine on the path, the response, `/fra/impulse` and its WAV, two gates, the three FRA CSV exports, the replay to a second page | Tone | 98 checks pass |"),
    ("| Impedance through the gateway | A run on a known resistor, the result, its CSV and ZMA | A resistor and its wiring | To write |",
     "| Impedance through the gateway | A run on a known resistor, the result, its CSV and ZMA | A resistor and its wiring | Not written: no resistor in this setup |"),
    ("| Recorder and Files page | Record a few seconds, list it, download raw, zip, WAV (and HDF5 when built); a snapshot, its files and zip; the trace CSVs | None | To write |",
     "| `files_live_check` | Record a few seconds, list it, download raw, zip, WAV and HDF5 (501 without it); a snapshot, its files and zip; every trace CSV; the data folder left as it was | None | Pass |"),
    ("| Meters page | The level, rms and peak readings of a known tone | Tone | To write |",
     "| `meters_live_check` | Every level against the room and the tone's coherent fundamental, holds and Leq across resets, the interval and the harmonic window, the CSV | Tone | Pass |"),
    ("| Generator page | Rows added and removed, a source with a filter read back from the output ring, the pass-through rows | None | To write |",
     "| `generator_live_check` | Rows added, converted and removed, a sine and a multitone and a generator filter read back from the output ring, the inputs' rows | None | 82 checks pass |"),
    ("| Page screenshots | Every page against each gateway, side by side | None | To write |",
     "| `all_pages_render_check` | Every page against each gateway: loads, state filled, header, no script errors; screenshots compared side by side | None | 101 checks pass |"),
]
for old, new in edits:
    n = s.count(old)
    if n != 1:
        sys.exit(f"expected one match, found {n}: {old[:70]!r}")
    s = s.replace(old, new)

RESULTS = """
**The test as run.** The engine, the compiled gateway and the Python gateway were built from one commit, with the
Python gateway's faults of Section 36.7 fixed, and the setup was the built-in speaker and microphone. Windows' output
volume stood at 28 %, at which the checks' default tones (from $-36$ to $-20$ dBFS) reached the microphone only 3 to
9 dB above the room. A tone at $-16$ dBFS rose 36 dB above it, so the checks took their tone level as an option
(`--dbfs`; the engine check `--gain-db`) and `gateway/tools/live_suite.py` passed $-16$ dBFS to every check, $-22$ dBFS
to the feedback check, whose $+6$ dB step must stay under its controller's limit of $-14$ dBFS. No threshold was
lowered, and no Windows setting was changed.

All 15 check programs of Table 75 pass. Of the engine's own live checks, five pass; the engine check
(`engine_results_check`) fails its pink-noise and maximum-length-sequence rises and the generator trigger's
correlation, as Windows' noise suppression on the shared microphone input takes out steady noise; this concerns
neither gateway. Through the gateways, the ten functional live checks of Table 76 that existed pass on both, and the
five written for the test pass on both, with the same verdict on every check line. The three render checks that
existed fail on both alike, on "WebSocket connection refused" entries in the browser's log; the new render check,
which opens a page only once the gateway answers, sees none.

**Faults the test found.** A trace's CSV quoted no text, so the meters table's quantity "harmonics: the fundamental,
coherent" made its row one field wider than the header, in both gateways; text fields are now quoted as Python's
`csv` module does (`datafiles.trace_csv`, `files_data.cpp`). The compiled gateway reported a stream's `wav_done` as 1
or null, where the Python gateway reports the fraction written while a WAV export runs; it now does the same. Both
are fixed in both gateways and checked live.

**Remaining differences and open items.**

1. The compiled build here has no HDF5 (Section 36.7, open item 3): `/api/h5` answers 501, a snapshot has no
   `snapshot.h5`, and the Files page says "as CSV" only.
2. The WAV download's content type is `audio/x-wav` from the Python gateway and `audio/wav` from the compiled one.
3. The page status reads "running, with breaks in the input" on either gateway when the engine's input counters show
   one time mismatch at the stream's start; whether that first mismatch should count, as the first discontinuity of a
   session already does not, is the user's decision.
4. The existing render checks' refused WebSocket connections are not yet explained.
5. The contract's text lags behind both gateways in places the new checks found: the page's `fra` message and its
   replies are not in Section 8's table; a run's phase ends in `complete`, not `idle`; `fra_impulse.sweep_s` is the
   length played; Section 13 still says the FRA slot has six rows (both gateways send ten); `files.available` never
   lists `fra_impulse` or `fra_gated`, which `/api/trace` serves; the Meters page's peak frequency follows the main
   page's measurement band, which the Meters page cannot set; recording names are limited to 64 characters by both
   gateways but 80 by the listing; and the refusal texts of the Generator page's rows are not fixed.
6. The impedance check through a gateway needs a known resistor wired to the interface.

"""
anchor = "\n## References\n"
if s.count(anchor) != 1:
    sys.exit("References heading not found once")
s = s.replace(anchor, "\n" + RESULTS.strip("\n") + "\n\n## References\n")
p.write_text(s, encoding="utf-8", newline="")
print("framework_plan.md: Table 76 and the results of Section 36.8")
