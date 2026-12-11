"""framework_plan.md Section 37.9: what the Linux test machine showed when PipeWire's route was forced to the internal
microphone with the headset plugged in (the driver kept recording the headset; WirePlumber moved the engine's capture
stream to the output's monitor; the route set back restored both). Argument: the repository root.
"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
b = p.read_bytes()
crlf = b"\r\n" in b
s = b.decode("utf-8").replace("\r\n", "\n")

old = """hardware-backed endpoint level was read back as unknown kind. A software-only Windows endpoint and a switch
between two available Linux microphones remain hardware checks."""
new = """hardware-backed endpoint level was read back as unknown kind. A software-only Windows endpoint remains a
hardware check.

**Choosing the microphone by software on the test machine.** Its two microphones are never available together:
the HD-Audio driver switches between them by the jack (its automatic microphone switching, which gives the mixer no
input selector), and PipeWire's route for the internal microphone is marked not available while the jack's microphone
is plugged in. With the engine running shared and the headset plugged in, the internal microphone's route was forced
with `pw-cli set-param <device> Route '{ index: 0, device: 0, save: false }'`. PipeWire accepted it and applied that
route's gains (`Internal Mic Boost` $+36$ dB, `Mic Boost` 0 dB), but the converter that recorded stayed the
headset's, 0x08 (stream tag 1; 0x11 stayed at 0): the sound still came from the headset, now without its analog
boost, under the label "Internal Microphone". WirePlumber also moved the engine's capture stream from the
microphone source to the output's monitor (`alsa_output…analog-stereo`), so that the engine recorded its own
playback; the engine reported its PipeWire source as unreadable and kept the microphone in use from the card's jacks
("Mic, in its jack"). Setting the headset's route back restored its gains and the stream's link to the microphone
source; the engine's PipeWire reading came back with **Refresh**. So on this machine a route alone cannot choose the
microphone, and the engine is right to refuse a route that PipeWire marks not available. Choosing either microphone
whatever the jack says would need the driver's automatic switching off (the hint `auto_mic=no`, a setting of the
machine made once with root), which gives the card an input selector, and engine support for that selector; neither
is built."""
if s.count(old) != 1:
    sys.exit("the verification sentence not found once")
s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("framework_plan.md: Section 37.9, the forced route")
