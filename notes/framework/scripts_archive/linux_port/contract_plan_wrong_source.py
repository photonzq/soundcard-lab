"""interfaces.md Section 28 and framework_plan.md Section 37.9: the source status 7, wrong_source (the engine's input
linked by PipeWire to something that is not a microphone's source, such as an output's monitor), its message, the
five-second rereading that follows a microphone connected again, and the Linux test machine's forced-route test as it
went with the change. Argument: the repository root. Stops if a passage is not found exactly once.
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    b = p.read_bytes()
    crlf = b"\r\n" in b
    s = b.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            sys.exit(f"{rel}: passage not found once: {old[:80]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{rel}: {len(pairs)} edits")


edit("notes/framework/interfaces.md", [
    ("The source codes are 0 not used, 1 ok, 2 missing, 3 timeout, 4 failed, 5 output not readable, 6 not applied.",
     "The source codes are 0 not used, 1 ok, 2 missing, 3 timeout, 4 failed, 5 output not readable, 6 not applied, 7 the\n"
     "engine's input connected to something that is not a microphone's source."),
    ("""  first line of its error output in quotation marks, the consequence, and the same check. Output not readable: what
  was missing from it (not JSON, no default source, the source's device or routes not found).""",
     """  first line of its error output in quotation marks, the consequence, and the same check. Output not readable: what
  was missing from it (not JSON, no default source, the source's device or routes not found); a source found through
  the link of the engine's capture stream is named "the source … linked to the engine's capture stream", not the
  default source. When that link leads to a node that is not a source, PipeWire records something other than a
  microphone for the engine, which is no fault of the tool: code 7. For an output (`Audio/Sink`) the message says that
  PipeWire has connected the engine's input to the monitor of that output, so that the program records its playback,
  not a microphone, and shows no input gains; that this happens when the microphone's source has no available route
  or when the monitor is chosen as the input; and to choose an available microphone or plug one in. Another node is
  named with its class. The microphone in use then reads "the monitor of <output>, not a microphone", no card control
  is listed, and the total is null. PipeWire's tools are read again every fifth second after codes 5 and 7, as when
  they answer, so that the controls follow when a microphone is connected again; after a missing tool, a time-out or
  an error exit only an open or code 67 runs them again."""),
    ("""  `"timeout"`, `"failed"`, `"bad_output"`, `"not_applied"`), `tool`, `message`;""",
     """  `"timeout"`, `"failed"`, `"bad_output"`, `"not_applied"`, `"wrong_source"`), `tool`, `message`;"""),
])

edit("notes/framework/framework_plan.md", [
    ("""microphone source to the output's monitor (`alsa_output…analog-stereo`), so that the engine recorded its own
playback; the engine reported its PipeWire source as unreadable and kept the microphone in use from the card's jacks
("Mic, in its jack"). Setting the headset's route back restored its gains and the stream's link to the microphone
source; the engine's PipeWire reading came back with **Refresh**. So on this machine a route alone cannot choose the""",
     """microphone source to the output's monitor (`alsa_output…analog-stereo`), so that the engine recorded its own
playback. The engine first reported its PipeWire source as unreadable and took the microphone from the card's jacks;
it now tells this state as its own (source status 7, interfaces Section 28.3). Run again with that change, the
dialog showed, within one five-second rereading of PipeWire, the microphone as "the monitor of Built-in Audio Analog
Stereo, not a microphone", no card gains and no total, and the message that PipeWire records the output's playback for
the program. Setting the headset's route back restored its gains and the stream's link to the microphone source, and
the controls followed at the next rereading, about 2 s later, without **Refresh**: "Microphone", $+66$ dB. Until that
rereading, the dialog shows the mixer's new values under the route read last. So on this machine a route alone cannot
choose the"""),
])
