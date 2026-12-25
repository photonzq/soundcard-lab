"""One-off edit of notes/framework/interfaces.md for plan Section 154, case B2, as built: Section 6 and the row of code
20 no longer call every frequency change phase-continuous (Section 154.2 found them stale) and give the mark of a
knob's step; the row of code 77 gains kind 4; Section 8.6's rule 3 and its Interfaces paragraph, and Section 8.8 with
its rows for the two tone frequency knobs, say what a knob's step does now.

Argument: the repository root (the Drive checkout or a copy of it).
"""
import sys
from pathlib import Path

REL = "notes/framework/interfaces.md"

EDITS = [
    ("""each block in `output_render`, before `gen_render`. A change takes effect at that index. Frequency changes use the
generator's phase-continuous retune; an amplitude change cross-fades a ramp-out of the old tone into a ramp-in of a
new one with the same frequency and phase, so that the output never steps.
""", """each block in `output_render`, before `gen_render`. A change takes effect at that index. A change of a tone's frequency
or phase cross-fades into the tone at its phase counted from output frame 0 (Section 8.6); a knob's step of the
frequency, marked continuous (`TONE_SET` `iargs[1]`), is the generator's phase-continuous retune
(framework_plan.md, Section 154); an amplitude change cross-fades a ramp-out of the old tone into a ramp-in of a new
one with the same frequency and phase, so that the output never steps.
"""),
    ("""| `args[0]` frequency in Hz, `args[1]` peak amplitude (full scale 1), `iargs[0]` output channel mask (0: no output; bits above the stream's outputs are cut, so `0xFFFFFFFF` is every output) | `results[0]`: output index at which the change starts | Starts the tone with a ramp, or changes a playing tone: frequency phase-continuously, amplitude by a ramp |
""", """| `args[0]` frequency in Hz, `args[1]` peak amplitude (full scale 1), `args[2]` the phase at output frame 0 in radians (Section 8.6), `iargs[0]` output channel mask (0: no output; bits above the stream's outputs are cut, so `0xFFFFFFFF` is every output), `iargs[1]` bit 0: a knob's step, the frequency changed with the phase running on and `args[2]` not used (framework_plan.md, Section 154) | `results[0]`: output index at which the change starts | Starts the tone with a ramp, or changes a playing tone: frequency or phase by a cross-fade into the tone at its phase from frame 0 (Section 8.6), a marked step with the phase running on, amplitude by a ramp |
"""),
    ("""3 a row's own modulating oscillator (Section 42.2, with `iargs[2]` its part); `iargs[1]`: its number, or the row |""",
     """3 a row's own modulating oscillator (Section 42.2, with `iargs[2]` its part), 4 a tone with its phase counted from output frame 0 (framework_plan.md, Section 154): `results[1]`, `results[2]` then hold $\\phi_0 - n_0 s$, wrapping, $s$ being the step; `iargs[1]`: its number, or the row |"""),
    ("""| A tone's or periodic source's phase reference, for the preview's phase trigger (Section 8.10); result code 3 when it does not play or keeps no phase |""",
     """| A tone's or periodic source's phase reference, for the preview's phase trigger (Section 8.10), and with kind 4 the tone's phase from frame 0, which the gateway reads back after a knob's step; result code 3 when it does not play or keeps no phase |"""),
    ("""   or phase, still retunes it continuously, as a control loop needs; that tone then follows the controller until it is
   set again.
""", """   or phase, still retunes it continuously, as a control loop needs; that tone then follows the controller until it is
   set again. A knob's step of a playing tone's frequency (Section 8.8) is retuned continuously too, as the user chose
   (framework_plan.md, Section 154): the tone stays counted from frame 0, at a new phase there, which the gateway
   reads back (code 77, kind 4) and keeps as the tone's `phase_deg`, so that the phase field, the row and a preset
   show it; a change of level sent with the phase last set keeps the phase as it runs.
"""),
    ("""message's `phase_deg` (tone 1 and tones 2 to 4; absent: kept) and the state's tones carry it in degrees; a wave
""", """message's `phase_deg` (tone 1 and tones 2 to 4; absent: kept; not taken from a message marked `"continuous": true`,
a knob's step, framework_plan.md, Section 154) and the state's tones carry it in degrees; a wave
"""),
    ("""$10^{-6}$ FS. The code is `frontend/web/knob.js`, used by the
main page, the Generator page and the Lock-in page.
""", """$10^{-6}$ FS. The code is `frontend/web/knob.js`, used by the
main page, the Generator page and the Lock-in page.

Later the user chose phase-continuous steps for the tones as well (framework_plan.md, Section 154, case B2): both
tone frequency knobs send each step marked `"continuous": true`, the Generator page's without the phase; a playing
tone's phase runs on through the step, and the phase field shows the tone's new phase from frame 0, which the gateway
reads back. A typed frequency and the level knobs go as before. The knob's line for a playing tone says "Each step
retunes the tone, its phase running on."
"""),
    ("""| a playing tone: the tone message (a cross-fade, Section 8.6); a tone that is off: kept for Start tone, marked as edited |""",
     """| a playing tone: the tone message marked continuous, its phase running on (Section 8.6, rule 3); a tone that is off: kept for Start tone, marked as edited |"""),
    ("""| Generator page: the tone dialog's Frequency (`t-freq`) | `t-freq-knob` | Hz | 1 mHz | as on the main page | the tone's settings sent, as a change of the field sends them |""",
     """| Generator page: the tone dialog's Frequency (`t-freq`) | `t-freq-knob` | Hz | 1 mHz | as on the main page | the tone's frequency and level sent marked continuous, without the phase: a playing tone's phase runs on, and the phase field shows its new phase from frame 0 (Section 8.6, rule 3) |"""),
]


def main():
    path = Path(sys.argv[1]) / REL
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    for old, new in EDITS:
        if text.count(old) != 1:
            sys.exit(f"{REL}: the text to replace is there {text.count(old)} times: {old[:80]!r}")
        text = text.replace(old, new)
    if crlf:
        text = text.replace("\n", "\r\n")
    path.write_bytes(text.encode("utf-8"))
    print(REL, "edited")


if __name__ == "__main__":
    main()
