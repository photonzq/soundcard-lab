"""recording.md, Section 7: the user's choices for recording on a trigger. Adds Section 7.9 (design A, the Record
panel's own trigger settings taken from the scope's at first, the filtered input, dropped triggers with a query about
every 100 ms, the output lined up by time stamps, names with a prefix, the trigger's time and the event's number, the
data folder by default, no limit on the events with a 32-bit number, overlap taken from the ring as it is, free space
checked before arming, Disarm as is simplest, Stop also disarms, the bar in the recorder's routine status), marks design
A as chosen in Section 7.3 and Table 4, and gives Figure 9's badge the same words (fig_recording_trigger.py). Run from
the repository's root; each passage must be found exactly once; CRLF line endings kept."""
from pathlib import Path

NOTE = Path("notes/framework/recording.md")
FIG = Path("notes/framework/scripts_archive/fig_recording_trigger.py")


def edit(path, pairs):
    b = path.read_bytes()
    eol = "\r\n" if b"\r\n" in b else "\n"
    t = b.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        assert t.count(old) == 1, (str(path), old[:80])
        t = t.replace(old, new)
    path.write_bytes(t.replace("\n", eol).encode("utf-8"))


CHOICES = r"""### 7.9 The user's choices

The user chose design A and settled the open cases of Sections 7.4 to 7.7 as follows; the build follows them.

- **Where the triggers are found.** In the engine (design A, Section 7.3), by a detector of its own beside the scope's.
- **Whose settings.** Since the engine runs this trigger apart from the scope's, the Record panel has trigger settings
  of its own (the third case of Section 7.4). Until they have been set once, the panel takes the scope's settings when
  it first loads, where those can be had easily from the engine or the gateway.
- **Which stream.** The filtered input: the trigger sees the input after the input filter set on the Filters page.
- **Triggers at the signal's rate.** Triggers may be dropped, and the recorder asks for new ones about every 100 ms;
  the feature is meant for long records rather than a scope's segmented memory. The engine therefore writes a trigger
  only when it comes at least $n_\mathrm{min}$ frames after the last one written, and keeps the newest of those for the
  recorder's query. The first trigger after a quiet time is always written, so an event's start, Eq. (7), stays exact;
  its end, Eq. (8), can come up to $n_\mathrm{min}$ frames before the last trigger's $T_\mathrm{post}$ would end it.
  $n_\mathrm{min}$ and the number of triggers kept are set when it is built, so that a query every 100 ms misses none of
  the triggers written.
- **The output with an input trigger.** Lined up by the block records' time stamps (the second case of Section 7.4).
- **Names.** Each event's files are named by a prefix the user sets, followed by the trigger's local date and time and
  the event's number, `PREFIX-YYYYMMDD-HHMMSS-N`, so that they sort by time and two events in the same second differ.
- **Folder.** The data folder by default, where the Files page lists the recordings.
- **How many events.** No limit set by the program. The event's number is a 32-bit unsigned integer, so a recorder
  armed repeatedly counts up to $2^{32} - 1 = 4\,294\,967\,295$ events.
- **Overlap.** Allowed. Each event takes from the ring whatever it holds of its time before the trigger. Where the
  ring does not yet hold $T_\mathrm{pre}$, as just after the stream has started, the event starts at the oldest frame
  the ring still holds, and its sidecar records how much time before the trigger it got.
- **Free space.** Checked before arming: at least one event's least size, $R\,(T_\mathrm{pre} + T_\mathrm{post})$ with
  $R$ the bytes per second of the streams chosen. A disk that fills later ends the recording with `write error`.
- **Disarm during an event.** Whatever is simplest to build: Disarm only keeps new events from starting, so an event
  that runs goes on, and its triggers still move its end (the first case of Section 7.6).
- **Stop.** Stop during an event ends it and disarms the recorder (the first case of Section 7.6).
- **The progress bar.** The recorder reports the bar's value $p$ of Eq. (10) in its routine status, and the page draws
  what the status says.

"""

edit(NOTE, [
    ("Table 4 sets them side by side. Design A is suggested; the user decides.",
     "Table 4 sets them side by side. The user chose design A (Section 7.9)."),
    ("| Verdict | suggested | possible, limited for the generator's phase | not suitable |",
     "| Verdict | chosen | possible, limited for the generator's phase | not suitable |"),
    ("\n## References\n", "\n" + CHOICES + "## References\n"),
])
edit(FIG, [
    ('''    d = Diagram(cols=4, rows=3, verdict="Suggested: every trigger of any kind at its exact frame, independent of the "
                                         "scope; needs a command and a trigger ring", verdict_kind="good", **GRID)''',
     '''    d = Diagram(cols=4, rows=3, verdict="Chosen: the engine finds each trigger's exact frame, apart from the scope; "
                                         "needs a command and a trigger ring", verdict_kind="good", **GRID)'''),
])
print("recording.md: Section 7.9 added, design A chosen; Figure 9's badge")
