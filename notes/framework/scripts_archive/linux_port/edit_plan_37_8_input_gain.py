"""framework_plan.md Section 37.8: the test machine's input gain, read from its codec, before any control of it is
planned. Argument: the repository root.
"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
s = p.read_text(encoding="utf-8")

SECTION = """### 37.8 The test machine's input: a digital microphone at +66 dB

On the Linux test machine the input clipped at ordinary levels with a headset in the jack, which looked like a gain
far too high. The engine's conversion is not the cause: a card's 32-bit samples with 24 valid bits are scaled by
$2^{-31}$ (`sample.cpp`), so full scale is reported as it is. The card's mixer was read, without changing it.

**Two gains at their maximum.** `Mic Boost` stood at 3 of 3 steps, $+36$ dB, and `Capture` at 63 of 63, $+30$ dB: $+66$
dB in all. PipeWire held the input's route at 100 %, which on this card puts both controls at their top; the engine
only reads `Capture` (for the volume fields of Section 37.7) and sets neither.

**Neither gain is analog on this path.** The codec (Realtek ALC283, read from `/proc/asound/card*/codec#0`) feeds the
capture stream from converter node 0x11 alone, whose only input is pin 0x12. The BIOS describes that pin as a fixed
internal microphone with a digital connection (`Pin Default 0x90a60120: [Fixed] Mic at Int`, `Conn = Digital`), a
digital microphone, which delivers samples rather than a voltage. `Mic Boost` is that pin's input amplifier and
`Capture` the converter's, so on this path both multiply numbers: they raise the microphone's signal and its own noise
alike and gain no signal-to-noise ratio, while they spend the headroom. Their right setting here is 0 dB (`Mic Boost`
0, `Capture` at its 0 dB step, 23 of 63).

**The headset's microphone is not recorded.** The jack's analog pins (0x18, 0x19, 0x1a) are marked not connected
(`[N/A]`, `Pin Default 0x411111f0`), and the analog converter (0x08) and its mixer (0x23) are muted. With the headset
in, the engine records the internal digital microphone, or, if the machine has none, what its data line gives. Using
the headset's microphone needs the jack's pin assigned again on that machine (a pin override such as
`hdajackretask`'s, or a model option of the HD-Audio driver), a change of the system that is the user's to make.

**What it means for a control in the program.** A gain worth using is an analog one ahead of the converter, such as the
boost of an analog microphone pin; a gain after it, or any gain on a digital microphone, only scales the samples and
belongs at 0 dB. A card's mixer does not say which kind a control is in general; on an HD-Audio codec the pin's default
configuration (its connection, `Digital` or not) and the node a control sits on tell it. The control and the display of
the input's gain in the pages are planned from this finding.

"""

anchor = "\n## References\n"
if s.count(anchor) != 1:
    sys.exit("References heading not found once")
s = s.replace(anchor, "\n" + SECTION + "## References\n")
p.write_text(s, encoding="utf-8", newline="")
print("framework_plan.md: Section 37.8")
