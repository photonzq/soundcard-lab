"""framework_plan.md, Section 66: the mix knob read under Windows while the user turned it (hid_windows_watch.py,
hid_watch_summary.py), and the MONITOR knob recorded as an analog control of the line output's level, as the user
knows from the device (the user did not want it read). Updates the paragraph on the two knobs and Table 146 in 66.2,
Table 130's caption, the first step of 66.4, and adds the mix knob's read to 66.5 with what is left. Run from the
repository's root; each passage must be found exactly once; CRLF line endings kept."""
from pathlib import Path

PLAN = Path("notes/framework/framework_plan.md")


def edit(path, pairs):
    b = path.read_bytes()
    eol = "\r\n" if b"\r\n" in b else "\n"
    t = b.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        assert t.count(old) == 1, old[:80]
        t = t.replace(old, new)
    path.write_bytes(t.replace("\n", eol).encode("utf-8"))


MIX = """**The mix knob reports each step while it turns.** In a second read of 90 s, during which the user turned the mix knob
back and forth (`hid_windows_watch.py`, which prints each register whose value changes, with its time), register 11 01
arrived 99 times, between 4.2 and 11.4 s after the start: once for each change of its value and never while the knob
rested. The value ran between 34 and 75 on its scale of 0 to 100, in steps of 1 or 2, and the changes came 12 ms to a
few hundred milliseconds apart, with a median of 44 ms (`hid_watch_summary.py`). Every CRC matched [U1]. The meters
kept their values throughout, those of the line outputs at $-0.9$ dB. The knob was read, as the meters were, while the
vendor's application ran.

"""

edit(PLAN, [
    ("*Table 130. Registers of the E2x2's HID channel that matter here, as published in [U1]; none was sent on this unit,\n"
     "and the meters were read on it under Windows (Section 66.5).*",
     "*Table 130. Registers of the E2x2's HID channel that matter here, as published in [U1]; none was sent on this unit,\n"
     "and the meters and 11 01 were read on it under Windows (Section 66.5).*"),
    ("this mix knob has a published register, 11 01. No source gives a register for the MONITOR knob, and none says whether\n"
     "it acts before or after the device's digital meters of the line outputs; the registers 31 01 and 31 02 [U1] set a\n"
     "digital line output level from the host and are not tied to the knob. Whether the MONITOR knob is analog or reports\n"
     "anything on the HID channel is for a read with the controls moved to show (Sections 66.4 and 66.5).",
     "this mix knob has a published register, 11 01, and its frames were read on this unit (Section 66.5). The MONITOR knob\n"
     "is an analog control of the line output's level, as the user knows from the device; no source gives a register for\n"
     "it, and the registers 31 01 and 31 02 [U1], which set a digital line output level from the host, are not tied to it."),
    ("| MONITOR, the large knob (8) | The level of the rear LINE OUT, to the speakers | None published |",
     "| MONITOR, the large knob (8) | The level of the rear LINE OUT, to the speakers | None: an analog level control, as "
     "the user knows from the device |"),
    ("| 11 01, 0 to 100, reported when it turns |",
     "| 11 01, 0 to 100, one frame per step while it turns (read under Windows, Section 66.5) |"),
    ("installed (`hid_windows_probe.py`, which has read the idle frame and the meters so far, Section 66.5).",
     "installed (`hid_windows_probe.py` and `hid_windows_watch.py`, which have read the idle frame, the meters and the mix\n"
     "knob so far, Section 66.5)."),
    ("**What is left to check under Windows.** A read while MON is pressed and the mix knob and the MONITOR knob are\n"
     "turned, one after the other, the first step of Section 66.4 for the controls, which also shows whether the MONITOR\n"
     "knob reports anything or moves the line outputs' meters (Table 146), and only after it any write:",
     MIX + "**What is left to check under Windows.** A read while MON is pressed, which completes the first step of Section\n"
     "66.4 for the controls, and only after it any write:"),
])
print("framework_plan.md: Section 66 updated")
