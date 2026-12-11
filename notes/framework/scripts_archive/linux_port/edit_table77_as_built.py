"""framework_plan.md Table 77: the settings the ALSA layer and the Linux gateway were built with, as decisions with
their cases (Section 37.7). Argument: the repository root."""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
s = p.read_text(encoding="utf-8")
anchor = ("| | Any PipeWire node, by name | Needs PipeWire's node names, from its own interface or the device reservation of "
          "Section 37.1 |\n")
assert s.count(anchor) == 1
rows = (
    "| The event-driven buffer | A period of `--buffer-ms` (10 ms by default), four periods for an input and three for an "
    "output, kept full. As built first | 30 ms of output queued at the default; a late wake-up of up to two periods is "
    "absorbed |\n"
    "| | Two periods | The least latency; one late wake-up is an underrun or an overrun |\n"
    "| | Eight periods | More slack for a busy machine; 80 ms of output queued at the default |\n"
    "| The timer-driven buffer | `--buffer-ms` (200 ms by default), a period of a quarter of it and at most 10 ms, polled "
    "every `--poll-ms` (2 ms). As built first, as on WASAPI | The same settings mean the same on both systems |\n"
    "| | A period of the whole buffer | Fewer interrupts; the position moves in coarser steps on some cards |\n"
    "| The rate when none is asked for | 48 kHz, PipeWire's default clock rate, for a card and for the shared PCM. As built "
    "first | A card opened exclusively runs at 48 kHz unless the stream asks for another rate |\n"
    "| | The card's highest rate | The most bandwidth by default; more data and other filters |\n"
    "| The recorder's status folder | `$XDG_RUNTIME_DIR/soundcard-recorder`, else `~/.local/state/soundcard-recorder`. As "
    "built first | Emptied at the user's last logout, as the status files name processes that run |\n"
    "| | `~/soundcard-recorder` | Visible in the home folder; status files of ended recorders stay until removed |\n")
s = s.replace(anchor, anchor + rows)
p.write_text(s, encoding="utf-8", newline="\n")
print("ok")
