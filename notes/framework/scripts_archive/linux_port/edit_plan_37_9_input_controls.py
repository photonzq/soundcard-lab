"""framework_plan.md: new Section 37.9, the input's gains and the choice of microphone (planned), after 37.8 and before
the references. Argument: the repository root.
"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
b = p.read_bytes()
crlf = b"\r\n" in b
s = b.decode("utf-8").replace("\r\n", "\n")
if "### 37.9 " in s:
    sys.exit("Section 37.9 is there already")

section = r"""### 37.9 The input's gains and the choice of microphone (planned)

Every level the program reports is the signal after the input's gains, so a gain the program neither sees nor sets
makes each reading doubtful: on the test machine $+66$ dB stood in the input unseen (Section 37.8). This section plans
how the program shows the input's gains, sets them, and lets a user at a distance choose the microphone and the
channels, without logging in to the machine.

**Decided by the user.**

1. A digital gain stays at 0 dB: it scales the samples and their noise alike and spends the headroom. An analog gain
   ahead of the converter is real gain, and the program uses it and offers it.
2. In shared mode the program sets PipeWire's input volume to the point where the card stands at 0 dB (the route's
   base volume, `volumeBase`), so that PipeWire keeps it; in exclusive mode it writes the card's mixer directly.
3. When the program closes the input it leaves the gains as it set them.
4. The controls go in a new dialog, non-modal (opened with `show()`), from a button in the Input fold of the side
   panel; the fold's summary shows the microphone in use and the input's total gain.
5. Declaring a missing microphone pin is a step of setting up the machine, once (`engine/README.md`, Linux setup step
   4), not a control of the program: it needs root and a restart.

**What the engine reads.** For a card opened directly, the engine lists the mixer's elements that act on capture (a
capture volume, or a volume with capture channels, as the boosts have), with each one's range in steps and in dB, its
step size and its value. On an HD-Audio card it reads each control's kind from the codec's description
(`/proc/asound/card<n>/codec#<m>`), where each control is listed under the node it acts on:

| Node of the control | Kind |
|---|---|
| a pin whose default configuration says `Conn = Digital` | digital |
| a pin with an analog connection (`1/8`, `Other Analog`, and the like) | analog |
| a mixer or selector whose inputs are analog pins only | analog |
| a converter (`Audio Input`) whose every input leads to digital pins | digital |
| a converter with an analog input | unknown: the HD-Audio specification leaves it to the codec whether the converter's input amplifier acts before or after the conversion |
| any control of a card that is not HD-Audio (a USB device, for instance) | unknown |

The microphone in use comes from the card's jack controls (`Mic Jack` and the like), and in shared mode from PipeWire's
route in use. On the test machine this gives `Internal Mic Boost` digital, `Mic Boost` analog, and `Capture` digital
with the front microphones and unknown with the headset (Section 37.8).

**What the engine sets.** When it opens an input, and again when the page asks, the engine puts every digital control
at its step nearest 0 dB and leaves the analog and unknown ones as it found them; the page sets an analog control to
one of its steps. In shared mode PipeWire's volume moves its route's controls together and splits a total among them
by its own rule, so the program sets the total (0 dB at the base volume, more with an analog boost) and shows the
split as it reads it back from the mixer.

**The choice of microphone.** In shared mode it is a choice among PipeWire's input routes that are available (on the
test machine "Microphone" and "Internal Microphone"). In exclusive mode the driver itself switches by the jack's
detection, and the dialog shows which microphone it uses; a choice there would need the driver's automatic switch
turned off, a setting of the machine.

**The choice of channels.** A headset's microphone is one channel on a two-channel stream, and the front microphones
are two. The engine maps the stream's channels to In 1 and In 2 before anything else reads them: left and right as
now, left on both, right on both, or swapped. Everything after it, the scope, the meters, the recorder and the
frequency response, sees In 1 and In 2 as mapped, and a recording's settings name the mapping.

**The commands and the contract.** The codes 66 to 69 are free, next to the device codes 60 to 65: the input's
controls listed again, a control set to a step, the microphone chosen, and the channels mapped. The list goes into a
mapping of its own, like the device list (Section 17.6 of the interfaces), and the contract gains its section when the
design is settled.

**Checks.** On the Linux test machine: the input reopened in exclusive mode, then each digital control read back from
the mixer at 0 dB; reopened in shared mode, then PipeWire's volume read back at the base volume; an analog step set
and read back; the channel mapping seen on a tone in one channel. In a headless browser: the dialog drawn, its kinds
and values matching the engine's list.

**Open, for the user to decide.**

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

"""
anchor = "\n## References\n"
if s.count(anchor) != 1:
    sys.exit("the references heading not found once")
s = s.replace(anchor, "\n" + section.rstrip("\n") + "\n" + anchor)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("framework_plan.md: Section 37.9 added")
