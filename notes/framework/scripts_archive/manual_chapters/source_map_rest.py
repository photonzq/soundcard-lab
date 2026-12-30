"""Adds to the manual's source map (notes/manual/source_map.md) the rows of the REST sections of Chapters 5, 8 and 9,
the design log's Section 174 (SI prefixes typed into the fields) on the rows whose text gained them, and what the
review of the REST sections against the code found where the code and the notes differ. Each anchor must be found
exactly once; line endings are kept. Run in notes/manual:

    python source_map_rest.py"""

P = "source_map.md"

EDITS = [
    # Chapter 5
    ("| `sec:main-page`, the page and where its settings live | P63.7, P86.14 |",
     "| `sec:main-page`, the page and where its settings live | P63.7, P86.14, P174 (typing numbers) |"),
    ("| `sec:main-page-pitfalls`, what spoils a measurement |",
     "| `sec:main-page-rest`, the main page from a program, over the REST routes | P50.3, P50.9, P50.12, P50.13, P174 | "
     "I8, I9.17, I11, I14, I18, I24.5, I39 | `gateway/src/remote.cpp` (the routes), `server.cpp` (the program's page, "
     "its views and the names it keeps), `gw_core.cpp` (`views`), `main_page.cpp` (`scope_message`, "
     "`spectrum_message`, `spectrogram_message`, `measure_message`, `persist_message`, `readout_of`), "
     "`generator.cpp` (`gen_tone_message`, `gen_source_message`, `gen_outputs_mask`), `measure.cpp`, `files.cpp` "
     "(the CSV routes); `frontend/examples/rest_example.py`, `rest_persist_example.py` |\n"
     "| `sec:main-page-pitfalls`, what spoils a measurement |"),
    ("`tbl:main-page-rows` has no counterpart in the design log; it gathers I18 and the bubble `#m-spec-help`.\n",
     "`tbl:main-page-rows` has no counterpart in the design log; it gathers I18 and the bubble `#m-spec-help`.\n"
     "`tbl:rest-routes` and `tbl:main-page-rest` have none either; they gather I39 and I8's rows with the code named "
     "in the row of `sec:main-page-rest`.\n"),
    ("""- **Not stated by any source, and so left out.** The Auto trigger mode's time-out, and why the spectrogram's window
  list leaves out the 7-term Blackman–Harris window.
""",
     """- **Not stated by any source, and so left out.** The Auto trigger mode's time-out, and why the spectrogram's window
  list leaves out the 7-term Blackman–Harris window.
- **A source with no output ticked.** The chapter gave as the reason for "Tick at least one output." that the engine
  would take no outputs as every one, as the comment in `app.js` (`startSource`) says. The gateway's
  `gen_outputs_mask` and the engine (`engine_main.cpp`, the source's channel mask) take a mask of 0 as no output; the
  chapter now says that the source would play on no output, and the comment is stale. I8's `source` row agrees with
  the code.
- **The REST section against the code** (`sec:main-page-rest`, read against the code named in its row). The section
  follows the code where the notes differ:
  - The state's `spectrum` record carries `complete` only while the gateway computes the spectrum itself
    (`main_page.cpp`, the state's spectrum fields); with the engine's results it is absent, so that I39.3's example
    path `spectrum.complete` answers 404. The section reads `complete`, `segments` and `target` from the readout.
  - I8's `readout` row describes `peaks` as the largest tone above 10 Hz; the code reports each channel's fundamental
    inside the measurement band.
  - I8's `views` row says that a view left out of the message stays off; a view other than the four that a page has
    by default is switched off by its absence even when it was on (`gw_core.cpp`, `views`).
  - I8's rows leave out fields that the page sends and the gateway takes: the spectrum's `reject_overload` and
    `vector`, the measurement's `jtest` and `jtest_margin_db`, the tone's `continuous`, the views `persist` and
    `xy_persist`; the messages `persist`, `scope_average`, `xy_persist` and `spectrum_view` have no row of their own
    (I24.5, I31.2, I33.5 and I36.1 describe them). The readout's `multitone`, `dim` and `crosstalk` are described
    nowhere in the interface note.
  - The scope's trigger arrives as `trigger` and is kept in the state as `scope.type`, which I8's `state` row does not
    say.
  - Sources 7 and 8 (slots 6 and 7) are always the inputs' pass-through (`generator.cpp`, I25.4), while the main page
    offers eight sources of every kind; I8's `source` row does not say so.
  - I39.7 says that the checks refuse a body over 64 KiB; the routes refuse one over 1 MiB, as I39.2 says, and
    `remote_check.cpp` checks that.
"""),
    # Chapter 8
    ("| `sec:lockin-page-procedures`, measurements step by step |",
     "| `sec:lockin-page-rest`, the Lock-in page from a program | P50.9, P174 | I8 (the `lockin` and `delta` rows), "
     "I8.2, I16, I22.6, I39 | `gateway/src/lockin.cpp` (`lockin_message`, the snapshot, `say`), `delta.cpp`, "
     "`files.cpp` (`trace_lockin_stream`, the history's CSV) |\n"
     "| `sec:lockin-page-procedures`, measurements step by step |"),
]

# Chapter 8's findings: after its section's heading; Chapter 9's: in its section for the user to decide
CH8_FINDINGS = """- **The REST section against the code** (`sec:lockin-page-rest`). The section follows the code where the notes
  differ:
  - I8's `lockin` row lists the snapshot's `demods`, `plls`, `stream` and `rate`; the code always adds each
    demodulator's `cal` and the top-level `calibration` (I22.6), and with the feedback `fast` and `ctl` (I16.6),
    whose list of `ctl`'s fields leaves out `outside`.
  - I8's row writes the PLL's fields beside `pll_set`; the gateway reads them inside `settings`, as the page sends them.
  - I16.7 says that a client computes the means' delay from D, command 50's fourth result; the gateway passes D on
    nowhere, so that a program derives it from the input's rate and the output rate.
  - I16.4's restart of every demodulator (code 53 with −1) and its restart of chosen demodulators' statistics (code 65's
    second argument) cannot be reached from a message: the gateway takes an `index` from 0 to 7 and sends no second
    argument.
  - A `means` other than 1 is taken as 2, not refused, while I8 says 1 or 2.
  - I8 gives the history's frames on disk as $\\mathrm{round}(T f) + 1$; the code (`files.cpp`) keeps
    $\\mathrm{round}(T f)$.
  - The gateway takes an unknown `input` as `single` and an unknown `ref` as the oscillator without a refusal, and an
    `index` out of range or an unknown `action` does nothing and leaves no reply; the section says so, and whether
    such messages should be refused is the user's to decide.
"""

CH9_FINDINGS = """- **Found while writing the REST section** (`sec:fra-page-rest`), for the user to decide:
  - A start reads its own message alone and takes 0 for a field it leaves out (`fra.cpp`, the start): a start without
    `dbfs` plays at 0 dBFS, full scale, and one without `settle_ms` or `dwell_ms` uses 0. The page always sends them;
    a program may not. The section tells a program to send every field; whether the gateway should refuse a start
    without a level, or take the page's form for a field left out, is the user's to decide.
  - The start's `output` must be present but is not used: the run is measured against the lowest output of the mask.
    The two example programs take `--output` and send it as `output`, so that it chooses nothing unless `--outputs`
    is given too; their docstrings call it the output the response is measured against.
  - The gateway also takes the actions `time_response` and `min_phase`, with the replies `fra_time` and
    `fra_min_phase`, which the page uses and the interface note does not describe; I8's `fra` row lists only start,
    cancel, gate, fit and fit_cancel, and not settings, align, forget and decay (I13.5, I13.10 and I36.1 have those).
  - I8's `fra_gate` row leaves out `filter_corrected`, `equaliser_corrected` and `partial`; I36.1's list of the kept
    form leaves out `align_s`, `delay_ms`, `hits`, `tau_w_s` and `auto_level`.
  - I39 does not say that an impulse's samples come from `GET /fra/impulse/{run}`, outside `/api/v1/`, nor that the
    gated response of an impulse comes only from a `gate` request.
"""


def main():
    with open(P, encoding="utf-8", newline="") as f:
        text = f.read()
    nl = "\r\n" if "\r\n" in text else "\n"
    text = text.replace("\r\n", "\n")
    for old, new in EDITS:
        assert text.count(old) == 1, old[:70]
        text = text.replace(old, new)
    # Chapter 8: the findings go first in its "Where the manual departs from the notes"
    start = text.index("## Chapter 8, the Lock-in page")
    head = "### Where the manual departs from the notes\n\n"
    i = text.index(head, start) + len(head)
    text = text[:i] + CH8_FINDINGS + text[i:]
    # Chapter 9: the findings go last in its "Program text and behaviour found while writing, for the user to decide"
    start = text.index("## Chapter 9, the FRA page")
    head = "### Program text and behaviour found while writing, for the user to decide\n"
    i = text.index(head, start)
    j = text.index("\n### ", i + len(head))
    text = text[:j].rstrip("\n") + "\n" + CH9_FINDINGS + text[j:]
    # Chapter 9's row
    old = "| `sec:fra-page-procedures`, measurements step by step |"
    assert text.count(old) == 1
    text = text.replace(old, "| `sec:fra-page-rest`, a frequency response from a program | P50.11, P174, P176.8 to "
                        "P176.12 | I13, I13.5, I13.13, I13.14, I39 | `gateway/src/fra.cpp` (`fra_handle`, the start, "
                        "the replies), `fra_calc.cpp` (the gate), `fra_fit.cpp`, `files.cpp` (`fra_columns`); "
                        "`frontend/examples/rest_fra_example.py`, `rest_fra_progress_example.py` |\n" + old)
    with open(P, "w", encoding="utf-8", newline="") as f:
        f.write(text.replace("\n", nl))
    print("ok")


if __name__ == "__main__":
    main()
