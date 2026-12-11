"""framework_plan.md Section 37.9: the user's answers to its four open questions written in as decisions (PipeWire's
tools, controls of unknown kind left and offered, Windows' endpoint level shown and offered, the channel mapping for
every reader), the rule that the program is written for machines whose firmware describes their inputs correctly,
and Figures 95 to 101 (scripts_archive/fig_input_controls.py) with their captions. Argument: the repository root.
"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
b = p.read_bytes()
crlf = b"\r\n" in b
s = b.decode("utf-8").replace("\r\n", "\n")

CAP = "Drawing: `scripts_archive/fig_input_controls.py`.*"


def fig(n, name, text):
    return f"![Figure {n}](figures/{name}.png)\n\n*Figure {n}. {text} {CAP}\n"


edits = [
    # the decisions: five more
    ("""5. Declaring a missing microphone pin is a step of setting up the machine, once (`engine/README.md`, Linux setup step
   4), not a control of the program: it needs root and a restart.
""",
     """5. Declaring a missing microphone pin is a step of setting up the machine, once (`engine/README.md`, Linux setup step
   4), not a control of the program: it needs root and a restart.
6. The program is written for machines whose firmware describes their inputs correctly. A machine's own fault, such
   as the test machine's undeclared pin (Section 37.8), is fixed on that machine and shapes nothing in the program:
   no workaround, no special case, no default chosen for it.
7. The engine reaches PipeWire through PipeWire's own tools, `pw-dump` and `wpctl`, run as separate processes: for
   the route's base volume, the routes that are available, and the choice among them.
8. A control whose kind the engine cannot tell is left as found, shown as of unknown kind with its value, and offered
   like an analog one.
9. On Windows the endpoint's level (interfaces, Section 22.1), which can add gain ($+16.25$ dB at a slider position of
   0.875 on the Windows computer) and whose kind Windows does not state, is shown and offered in the same dialog;
   the program never changes it on its own.
10. The channel mapping applies to everything that reads the input: the scope, the meters, the recorder, the lock-in
    and the frequency response's reference and measured channels.
"""),
    # the chosen gain design and the ones set aside, after "What the engine sets."
    ("""split as it reads it back from the mixer.
""",
     """split as it reads it back from the mixer (Figure 95).

""" + fig(95, "framework_input_gains", "The chosen design: in exclusive mode the engine sets the card's mixer itself, in "
          "shared mode PipeWire's volume through PipeWire's tools; the kind of each control comes from the codec's "
          "description, and the dialog shows the gains and offers the analog ones.") + """
Writing the card's mixer in shared mode as well would be simpler, but PipeWire puts its own route volume back at its
next volume change, route change or restart (Figure 96). Setting the gains in exclusive mode only, with a warning in
shared mode, avoids the conflict and leaves the shared input at PipeWire's 100 %, $+66$ dB on the test machine
(Figure 97). PipeWire's library linked into the engine would reach the base volume and the routes exactly, but it is
a second audio interface beside ALSA and a new package to build against (Figure 98). Working the base volume out from
the mixer's ranges needs no PipeWire interface, but it guesses how PipeWire splits a volume among its controls and
gives no choice of route (Figure 99).

""" + fig(96, "framework_input_behind", "Set aside: the card's mixer written behind PipeWire, which puts its own route "
          "volume back.") + "\n" + fig(97, "framework_input_exclusive", "The limited design: the gains set in exclusive "
          "mode only, the shared input left at PipeWire's volume with a warning.") + "\n" + fig(
         98, "framework_input_pwlib", "The limited design: PipeWire's library in the engine, exact but a second audio "
         "interface.") + "\n" + fig(99, "framework_input_guess", "Set aside: PipeWire's base volume worked out from the "
         "card's mixer, which guesses PipeWire's rule and offers no choice of route.")),
    # the channel mapping figures
    ("""frequency response, sees In 1 and In 2 as mapped, and a recording's settings name the mapping.
""",
     """frequency response, sees In 1 and In 2 as mapped, and a recording's settings name the mapping (Figure 100). A mapping
for the display only would leave the recordings and the frequency response on the raw channels, so that they disagree
with what the scope shows (Figure 101).

""" + fig(100, "framework_input_map", "The chosen design: the channels mapped once, at the input, for every reader.")
     + "\n" + fig(101, "framework_input_mapview", "Set aside: the channels mapped for the display only.")),
    # the open list goes: everything in it is decided
    ("""**Open, for the user to decide.**

1. How the engine reaches PipeWire, for the route's base volume, the routes and their choice: by PipeWire's own tools
   run as a separate process (`pw-dump` and `wpctl`, installed with PipeWire), by linking PipeWire's library (a new
   dependency beside ALSA, Section 37.1), or by working the base volume out from the card's mixer (no PipeWire
   interface, but it guesses PipeWire's rule).
2. A control of unknown kind: left as found and offered like an analog one, or treated as digital and put at 0 dB.
3. Windows: the endpoint's level can add gain too, $+16.25$ dB at a slider position of 0.875 on the Windows computer
   (interfaces, Section 22.1), and Windows says only whether the level is set in hardware, not whether it is analog.
   Whether the program shows it only, offers it, or puts it at 0 dB.
4. Whether the channel mapping applies to everything, the frequency response's reference and measured channels
   included, or to the scope and the meters only.
""",
     """**Still open.** Which tool output the engine reads for each item (`pw-dump`'s JSON for the routes and the base
volume, `wpctl` for setting the volume, or PipeWire's `pw-cli` for the route), settled when it is built and checked
on the test machine.
"""),
]
if "--second" not in sys.argv:
    for old, new in edits:
        if s.count(old) != 1:
            sys.exit("passage not found once: " + old[:70])
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("framework_plan.md: Section 37.9 decisions and Figures 95-101")


# Second pass, run after the first: the lock-in among the mapping's readers, Windows in what the engine reads, and the
# contract's section due when it is built. Run:  python edit_plan_37_9_decisions.py <root> --second
if "--second" in sys.argv:
    s = p.read_bytes().decode("utf-8").replace("\r\n", "\n")
    more = [
        ("Everything after it, the scope, the meters, the recorder and the\nfrequency response, sees In 1 and In 2 as mapped",
         "Everything after it, the scope, the meters, the recorder, the lock-in\nand the frequency response, sees In 1 and In 2 as mapped"),
        ("with the front microphones and unknown with the headset (Section 37.8).\n",
         "with the front microphones and unknown with the headset (Section 37.8). On Windows the engine reads the endpoint's\n"
         "level as now (interfaces, Section 22.1), of unknown kind, and sets it only when the page asks.\n"),
        ("and the contract gains its section when the\ndesign is settled.",
         "and the contract gains its section when it is\nbuilt."),
    ]
    for old, new in more:
        if s.count(old) != 1:
            sys.exit("second pass: passage not found once: " + old[:70])
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("framework_plan.md: Section 37.9 second pass")
