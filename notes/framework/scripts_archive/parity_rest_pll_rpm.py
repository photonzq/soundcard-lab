"""framework_plan.md, Section 20 brought up to the program as committed after plan Section 98, by a third pass over the
features not fully built: the automation interface built (the REST front end, Section 50.10), AM, FM and PM
demodulation built fully (the PLLs' frequency against time on the Lock-in page, Section 92.5), order tracking with a
tachometer built in part (a speed in RPM on the Meters page, Section 93.10; the rest on hold, the user's decision,
Section 25) and automated test runs built in part (runs scripted and awaited through the REST front end, with presets,
Sections 50.10 and 86; test sequences with limits and reports to build), so 60 built (47 fully, 13 in part), none in
the engine and 7 to build. The recorder's armed mode (interface note, Section 15.6) and the J-test's reading (Section 87)
are named in their rows without a new rating. Figure 17's caption, what the program offers, the next items, Table 29's
rows, Table 31's row on the interface for scripts and Section 25's comparison with HP's analysers (45 of the 60 at
least in part) follow. parity_data.py's three states and its docstring are edited here too.

Each edited paragraph is joined and wrapped again at 120 characters, with guards: every passage must match exactly
once in its paragraph, no inline math span may be split, and no wrapped line may start with list, heading, quote or
table markup; every row of a table must be found once with its old end; otherwise nothing is written. Then Figure 17
is redrawn by fig_parity_distortion.parity_matrix() alone, and the counts and the scores of every column are printed
(a partial mark counted as half; this program's rows built in part counted as half). Run from this folder."""
import re
import sys
import textwrap
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = HERE.parent / "framework_plan.md"
DATA = HERE / "parity_data.py"
WIDTH = 120

PARAGRAPHS = [  # (start of the paragraph, [(old, new), ...]); old and new are on one line each, as joined
    ("*Figure 17. The 67 features of 16 established programs", [
        ("filters from their poles and zeros (Sections 32.6 and 64) and the 3D waterfall of the spectrogram's rows "
         "(Section 80.7): built and offered to the user",
         "filters from their poles and zeros (Sections 32.6 and 64), the 3D waterfall of the spectrogram's rows "
         "(Section 80.7), the REST front end (Section 50.10), the PLLs' frequency against time on the Lock-in page "
         "(Section 92.5) and the Meters page's speed in RPM (Section 93.10): built and offered to the user"),
    ]),
    ("**Where the program stands.**", [
        ("Of the 67 features, 57 are built and offered to the user.",
         "Of the 67 features, 60 are built and offered to the user."),
        ("The recorder records the input and the output from the page, from up to the ring's length in the past, and "
         "exports WAV or RF64 files (interface note, Section 15.5).",
         "The recorder records the input and the output from the page, from up to the ring's length in the past, or, "
         "armed, each time a trigger on the input fires (interface note, Section 15.6), and exports WAV or RF64 files "
         "(interface note, Section 15.5)."),
        ("The Meters page gives the true-RMS voltmeter, the sound level meter, the harmonic readings (Sections 23 and "
         "26) and the histogram of the samples with their statistics (Section 42), and the lock-in's demodulators "
         "analyse the input at chosen frequencies and give the amplitude and phase against time, which demodulates a "
         "carrier in amplitude and in phase (Section 22);",
         "The Meters page gives the true-RMS voltmeter, the sound level meter, the harmonic readings (Sections 23 and "
         "26), a frequency as a note of the chromatic scale, a periodicity, a period or a speed in RPM (Section 93.10) "
         "and the histogram of the samples with their statistics (Section 42), and the lock-in's demodulators analyse "
         "the input at chosen frequencies and give the amplitude and phase against time, which demodulates a carrier "
         "in amplitude and in phase (Section 22), while its PLLs' frequency against time demodulates it in frequency "
         "(Section 92.5);"),
        ("Another 1 exists in the engine as code but is not yet offered, because no command or page reaches it: the "
         "automation interface that scripts could use (Section 50 weighs how to offer it). The remaining 9 are still "
         "to build.",
         "Programs control the gateway over HTTP with the pages' own messages, wait for a run to end and read the "
         "state and the traces through the REST front end (Section 50.10), through which test runs can be scripted. "
         "The remaining 7 are still to build."),
        ("at least three of the four programs surveyed in full offer 37. Those are the core of parity.",
         "at least three of the four programs surveyed in full offer 37. Those are the core of parity, and all of "
         "the 38 but the decay views are built here."),
    ]),
    ("**The next items.**", [
        ("features still to build lead with the decay views of a response (6.5 of 16), automated test runs with "
         "reports (6.0) and speech intelligibility (3.5). Of the features in the engine, the automation interface "
         "(10.0) needs commands and pages; short arbitrary waveforms",
         "features still to build lead with the decay views of a response (6.5 of 16), speech intelligibility (3.5), "
         "and the stepped sine with automatic resolution and clock-drift correction (2.5 each). The automation "
         "interface (10.0) is built (Section 50.10); short arbitrary waveforms"),
        ("the fit of a model to a measured response, and an equaliser designed for a device under test, with its "
         "sections shown and exported.",
         "the fit of a model to a measured response, an equaliser designed for a device under test, with its sections "
         "shown and exported, test sequences with limits and reports, and the order spectrum and its maps from a "
         "tachometer, on hold (Section 25)."),
    ]),
    ("**The analysers lead in network analysis, the program in audio tests.**", [
        ("Of the 57 that the program offers, they offer 42 at least in part.",
         "Of the 60 that the program offers, they offer 45 at least in part."),
        ("In turn, the analysers fully offer 4 features that the program does not offer yet: order tracking with a "
         "tachometer, the stepped sine with automatic resolution and level, the automation interface and programmed "
         "test runs. Of the others they offer fully, the program has the arbitrary waveforms, from short tables and "
         "from long files played from disk (Section 48), and three only in part:",
         "In turn, the analysers fully offer one feature that the program does not offer yet, the stepped sine with "
         "automatic resolution and level, and two that it offers only in part: order tracking with a tachometer, of "
         "which it reads the speed in RPM (Section 93.10), and programmed test runs, which a program can script "
         "through the REST front end (Section 50.10). Of the others they offer fully, the program has the arbitrary "
         "waveforms, from short tables and from long files played from disk (Section 48), and the automation "
         "interface, through its REST front end (Section 50.10); it has three only in part:"),
        ("Of the 4, the automation interface exists in the engine already (Section 50 weighs how to offer it) and is "
         "offered by the most of the 16 programs (Section 20). ", ""),
    ]),
    ("**What an interface cannot give, and what software can.**", [
        ("and curve fitting, order tracking and the stepped sine's automatic resolution larger ones.",
         "and curve fitting, the rest of order tracking (on hold, the user's decision) and the stepped sine's "
         "automatic resolution larger ones."),
    ]),
]

ROWS = [  # (row start, old end, new end) for Tables 29 and 31
    ("| AM, FM and PM demodulation |",
     "| Built, AM and PM | The lock-in's amplitude and phase against time (Section 22); FM only as the PLL's frequency |",
     "| Built | The lock-in's amplitude and phase against time (Section 22), and its PLLs' frequency against time on "
     "the strip chart, in the history and in Save CSV (Section 92.5) |"),
    ("| Order tracking with a tachometer |",
     "| To build; on hold, the user's decision (Section 25) | A tachometer channel and resampling against it |",
     "| Built in part: a speed in RPM from the Peak frequency or the frequency from crossings, for a count of events "
     "per revolution or an engine's cylinders (Section 93.10); the resampling against a tachometer, the order spectrum "
     "and its maps on hold, the user's decision (Section 25) | The Meters page's RPM unit, `frontend/web/meters.js`; "
     "a tachometer channel and resampling against it |"),
    ("| Automation interface |",
     "| In the engine | The command ring and the Python package; few commands yet |",
     "| Built | The REST front end: the pages' messages over `POST /api/v1/message`, the state and the traces over "
     "`GET /api/v1/state` and `GET /api/v1/traces/{name}`, and a wait for a run to end (Section 50.10; interface "
     "note, Section 39; `frontend/examples/rest_example.py`); an SCPI front end weighed, not built (Sections 50.5 and "
     "50.6) |"),
    ("| Automated test runs and reports |",
     "| To build | The command ring; Section 21 for the interface test |",
     "| Built in part: a program runs measurements through the REST front end, each run awaited (an FRA run, a "
     "sweep, an impedance sweep, a recording, a preset's load), with presets for the settings (Sections 50.10 and "
     "86); test sequences with limits and reports to build | `gateway/src/remote.cpp` and the presets; Section 21 "
     "for the interface test |"),
    ("| Recording and offline analysis |",
     "| Built | The recorder and the Record panel (interface note, Section 15.5); the analysis of a recording to add |",
     "| Built | The recorder and the Record panel (interface note, Section 15.5), armed to record each time a trigger "
     "on the input fires (interface note, Section 15.6; recording.md, Section 7); the analysis of a recording to "
     "add |"),
    ("| Dither and test signals (J-test, jitter) |",
     "| Built in part: the J-test, 16 and 24 bit, exact at its word length (Section 48.3); dither on the output to "
     "build | `gateway/src/arb_table.cpp` (the presets), the short tables of Section 48.1 |",
     "| Built in part: the J-test, 16 and 24 bit, exact at its word length (Section 48.3), and its reading of the "
     "jitter's lines among the measurements (Section 87); dither on the output to build | `gateway/src/arb_table.cpp` "
     "(the presets), the short tables of Section 48.1 |"),
    ("| Long-term logging with alarms |",
     "| Built in part: the lock-in's history and the Meters trend logged on disk for up to 1000 hours while the user "
     "saves them (Sections 54 to 56); alarms to build | `gateway/src/lockin_disk.cpp`, `gateway/src/meters_log.cpp` |",
     "| Built in part: the lock-in's history and the Meters trend logged on disk for up to 1000 hours while the user "
     "saves them (Sections 54 to 56); alarms on the readings to build, the armed recorder recording only on a "
     "trigger of the input (interface note, Section 15.6) | `gateway/src/lockin_disk.cpp`, "
     "`gateway/src/meters_log.cpp` |"),
    ("| Interface for scripts |",
     "| An HTTP interface serves any language, but must stay on 127.0.0.1 and needs its own access rule |",
     "| An HTTP interface serves any language, but must stay on 127.0.0.1 and needs its own access rule. Decided: the "
     "HTTP front end, open as the pages are (Section 50.9), built (Section 50.10) |"),
]

DATA_EDITS = [  # parity_data.py: the three states and the docstring
    ('("Order tracking, tachometer",           "N N P N  P N P N N  N N N  N N N N  Y", "T"),',
     '("Order tracking, tachometer",           "N N P N  P N P N N  N N N  N N N N  Y", "B"),'),
    ('("Automation interface",                 "N N Y P  Y Y Y Y N  Y N Y  Y N P Y  Y", "E"),',
     '("Automation interface",                 "N N Y P  Y Y Y Y N  Y N Y  Y N P Y  Y", "B"),'),
    ('("Automated test runs and reports",      "N N P P  P P Y N Y  P N Y  N N N P  Y", "T"),',
     '("Automated test runs and reports",      "N N P P  P P Y N Y  P N Y  N N N P  Y", "B"),'),
    ("(Section 29), and the 3D waterfall of the spectrogram's rows (Section 80.7). A feature built in part counts as built,\n"
     "with what is left named in Table 29 of the plan, as for demodulation, minimum phase, the logs' alarms, the fit of a\n"
     "model to a measured response and an equaliser designed for a device under test.\n",
     "(Section 29), the 3D waterfall of the spectrogram's rows (Section 80.7), the REST front end (Section 50.10), the PLLs'\n"
     "frequency against time on the Lock-in page (Section 92.5) and the Meters page's speed in RPM (Section 93.10). A\n"
     "feature built in part counts as built, with what is left named in Table 29 of the plan, as for minimum phase, the\n"
     "logs' alarms, the fit of a model to a measured response, an equaliser designed for a device under test, order\n"
     "tracking and automated test runs.\n"),
]

IN_PART = [  # this program's rows built in part (Table 29 names what is left), by their names in parity_data.py
    "Zoom FFT or chosen frequencies", "Modulation and bursts", "Dither, J-test, jitter signal",
    "Windows, phase, group delay", "Curve fit, pole-zero synthesis", "Recording, offline analysis",
    "Export and import of results", "Math on traces, user functions", "Long-term logging with alarms",
    "Limit lines, pass/fail", "Equaliser design", "Order tracking, tachometer", "Automated test runs and reports",
]

MARKUP_START = re.compile(r"^(- |\* |\+ |#|>|\||\d+[.)] )")


def fail(msg):
    sys.exit(f"{msg}; nothing written")


def rewrap(lines, start, subs):
    at = [k for k, line in enumerate(lines) if line.startswith(start)]
    if len(at) != 1:
        fail(f"plan: the paragraph '{start}' found {len(at)} times, expected 1")
    i = j = at[0]
    while j < len(lines) and lines[j].strip():
        j += 1
    for a, b in zip(lines[i:j - 1], lines[i + 1:j]):
        if a.endswith("-") and b[:1].islower():
            fail(f"plan: a word broken at a hyphen in '{start}'")
    text = " ".join(line.strip() for line in lines[i:j])
    for old, new in subs:
        n = text.count(old)
        if n != 1:
            fail(f"plan: in '{start}' a passage found {n} times, expected 1:\n{old[:110]}")
        text = text.replace(old, new)
    out = textwrap.wrap(text, width=WIDTH, break_long_words=False, break_on_hyphens=False)
    for line in out:
        if line.count("$") % 2:
            fail(f"plan: an inline math span split in '{start}':\n{line[:110]}")
        if MARKUP_START.match(line):
            fail(f"plan: a wrapped line starts with markup in '{start}':\n{line[:110]}")
        if len(line) > WIDTH:
            fail(f"plan: a wrapped line over {WIDTH} characters in '{start}':\n{line[:110]}")
    if " ".join(out).split() != text.split():
        fail(f"plan: the words of '{start}' changed in wrapping")
    return lines[:i] + out + lines[j:]


def scores():
    sys.path.insert(0, str(HERE))
    from parity_data import N_SOFTWARE, PROGRAMS, rows  # noqa: E402
    rs = list(rows())
    names = [r[1] for r in rs]
    for n in IN_PART:
        if n not in names or next(r for r in rs if r[1] == n)[3] != "B":
            sys.exit(f"parity_data: '{n}' is not a built row")
    built = [r for r in rs if r[3] == "B"]
    print(f"this program: {len(built)} built ({len(built) - len(IN_PART)} fully, {len(IN_PART)} in part), "
          f"{sum(r[3] == 'E' for r in rs)} in the engine, {sum(r[3] == 'T' for r in rs)} to build")
    value = {"Y": 1.0, "P": 0.5}
    totals = {p: sum(value.get(r[2][k], 0.0) for r in rs) for k, p in enumerate(PROGRAMS)}
    totals["This program"] = sum(0.5 if r[1] in IN_PART else 1.0 for r in built)
    print(f"scores of {len(rs)}, a partial mark (or a row built in part here) counted as half:")
    for p, s in sorted(totals.items(), key=lambda kv: -kv[1]):
        print(f"   {s:5.1f}  {p}")
    core = [r for r in rs if sum(x in "YP" for x in r[2][:N_SOFTWARE]) >= 8]
    print(f"offered by 8 or more of the {N_SOFTWARE} programs: {len(core)}, built here "
          f"{sum(r[3] == 'B' for r in core)}; not built: {[r[1] for r in core if r[3] != 'B']}")
    sw = lambda r: r[2][:N_SOFTWARE]  # noqa: E731
    score = lambda m: sum(value.get(x, 0.0) for x in m)  # noqa: E731
    print("to build, ranked by the 16 programs:",
          [(r[1], score(sw(r))) for r in sorted((r for r in rs if r[3] == "T"), key=lambda r: -score(sw(r)))])
    print("HP's analysers offer, at least in part,", sum(r[2][N_SOFTWARE] in "YP" for r in built), "of the",
          len(built), "built here")


def main():
    data_raw = DATA.read_bytes().decode("utf-8")
    data_crlf = "\r\n" in data_raw
    data = data_raw.replace("\r\n", "\n")
    for old, new in DATA_EDITS:
        n = data.count(old)
        if n != 1:
            fail(f"parity_data.py: a passage found {n} times, expected 1:\n{old[:110]}")
        data = data.replace(old, new)
    raw = PLAN.read_bytes().decode("utf-8")
    crlf = raw.count("\r\n")
    if crlf and raw.count("\n") != crlf:
        fail("plan: mixed line endings")
    lines = raw.replace("\r\n", "\n").split("\n")
    for start, subs in PARAGRAPHS:
        lines = rewrap(lines, start, subs)
    for start, old_end, new_end in ROWS:
        at = [k for k, line in enumerate(lines) if line.startswith(start)]
        if len(at) != 1 or not lines[at[0]].endswith(old_end):
            fail(f"plan: the row '{start}' not found once with its old end")
        lines[at[0]] = lines[at[0]][: len(lines[at[0]]) - len(old_end)] + new_end
    text = "\n".join(lines)
    DATA.write_bytes((data.replace("\n", "\r\n") if data_crlf else data).encode("utf-8"))
    PLAN.write_bytes(text.replace("\n", "\r\n" if crlf else "\n").encode("utf-8"))
    print(f"plan: {len(PARAGRAPHS)} paragraphs wrapped again and {len(ROWS)} table rows written; parity_data.py: "
          f"{len(DATA_EDITS)} edits")
    scores()
    sys.path.insert(0, str(HERE))
    import fig_parity_distortion  # noqa: E402  (the feature matrix alone, Figure 17)
    fig_parity_distortion.parity_matrix()
    print("Figure 17 redrawn")


if __name__ == "__main__":
    main()
