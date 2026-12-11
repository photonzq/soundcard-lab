"""After the driver option model=alc283-headset was set on the Linux test machine and the machine restarted: plan
Section 37.8 gains what the driver then declared and how the gains stand on the headset's path, and engine/README.md's
Linux setup step 4 says what the check shows after the fix, as seen there. Argument: the repository root. Stops if a
passage is not found exactly once.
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
            sys.exit(f"{rel}: passage not found once: {old[:70]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{rel}: {len(pairs)} edits")


plan_anchor = "**What it means for a control in the program.**"
plan_new = """**After the driver option.** With `model=alc283-headset` set and the machine restarted, the driver's own pin table
(`/sys/class/sound/hwC0D0/driver_pin_configs`) declares pin 0x19 as `0x04a110f0`, an external microphone jack; the
codec's description in `/proc` still prints the BIOS value for the pin, because the driver does not write its
declaration back into the codec. The driver's setup now lists two inputs, `Internal Mic=0x12` and `Mic=0x19`, and the
controls are named after them:

| Control | Node | What it is | Kind | Read |
|---|---|---|---|---|
| `Internal Mic Boost` | 0x12, the front digital microphones' pin | the pin's input amplifier on a digital stream | digital | 0 of 3, 0 dB |
| `Mic Boost` | 0x19, the headset microphone's pin | the pin's input amplifier, ahead of the converter | analog | 3 of 3, $+36$ dB |
| `Capture` | 0x11, the converter of the digital microphones | the converter's input amplifier | digital on this path | 63 of 63, $+30$ dB |

The headset's path runs from pin 0x19 through the mixer 0x23 (its input from 0x19 unmuted) to the converter 0x08,
whose input amplifier holds the same value as 0x11's, 0x3f: the driver moves the recording to the converter of the
microphone in use and carries `Capture` across. Whether a converter's input amplifier acts before or after the
conversion the HD-Audio specification leaves to the codec, so on the headset's path the kind of `Capture` is not known.
With the headset plugged in, `Mic Jack` is on, and PipeWire's input routes are `analog-input-mic` ("Microphone",
available, in use) and `analog-input-internal-mic` ("Internal Microphone", not available): the driver and PipeWire
switch between the microphones by the jack's detection. The route in use reports `volumeBase` 0.000501, which is
$20 \\log_{10}(0.000501) = -66.0$ dB: PipeWire's 100 % is again $+66$ dB in all, $+36$ dB of it analog, and its volume
0.000501 puts both controls at 0 dB. Whether the headset's microphone gives a signal with this headset's wiring (CTIA or
OMTP), and at what level, has not been measured yet.

"""

readme_pairs = [
    ("""After the restart, the check above lists a headset microphone as well, and the engine's input then offers both
microphones. To undo the fix, delete the file and restart:""",
     """After the restart, the check above lists the headset microphone as well; on the NUC7i7BNH it lists
`Internal Mic=0x12` and `Mic=0x19`. The driver then switches between the two microphones as the headset is plugged in
or out, and PipeWire shows them as the input routes "Microphone" and "Internal Microphone". The codec's description in
`/proc` still prints the BIOS's value for the pin, because the driver keeps its own declaration apart; that one is in
`/sys/class/sound/hwC0D0/driver_pin_configs`. Where `dmesg` needs `sudo`, `journalctl -k -b | grep -A12 'autoconfig
for'` shows the same lines. To undo the fix, delete the file and restart:"""),
]

edit("notes/framework/framework_plan.md", [(plan_anchor, plan_new + plan_anchor)])
edit("engine/README.md", readme_pairs)
