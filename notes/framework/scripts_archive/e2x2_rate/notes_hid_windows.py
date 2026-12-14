"""framework_plan.md, Section 66: the E2x2's HID interface under Windows, from hid_windows_probe.py's passive read on the
Windows test computer (Topping's driver installed, the vendor's application and an engine running). Adds Section 66.5
(where the interface sits in Windows' driver stack, what a user-mode program reads, Table 145 of the frames by
register, what is left to check), corrects the idle frame in 66.2, Table 130's caption, the Windows sentence of 66.3 and
the first step of 66.4, and adds references [W20] and [W21]. Run from the repository's root; each passage must be found
exactly once; the file's CRLF line endings are kept."""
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


SECTION = """### 66.5 On Windows a program opens the HID interface without a driver or administrator rights

On Linux the HID channel needs a udev rule, installed with administrator rights, before the program may open it
(Section 66.3). On Windows nothing is installed: the interface is open to any program of the logged-in user, as the
following shows on the Windows test computer, where the E2x2 runs with Topping's driver.

**Where the interface sits.** Topping's driver (service `ToppingProUsbAudio`) binds the whole USB device, not only its
audio interfaces, and presents interface 4 to Windows as a child device of its own,
`USB\\VID_152A&PID_8752&REV_0113&MI_04`. Windows' own USB HID driver (`HidUsb`, from `input.inf`) serves that child,
and the HID class driver above it makes one top-level collection, shown as "HID-compliant device", with usage page
0x0001 (Generic Desktop) and usage 0x0000 (undefined). Windows opens all keyboard and mouse collections for its
exclusive use [W21]; this collection is neither, so a program opens it as any other HID collection: with `CreateFile`
on the collection's device interface, the `HidD_` routines for its attributes and capabilities, `ReadFile` for input
reports and `WriteFile` for output reports [W20].

**What was read.** `scripts_archive/e2x2_rate/hid_windows_probe.py`, plain Python calling the system's own
`setupapi.dll` and `hid.dll`, found the collection, opened it for reading and writing in shared mode as an ordinary
user, and read for 5 s; it sent nothing. The collection reports vendor 152a, product 8752, version 0113 and the product
string "E2x2". Its input and output reports are 17 bytes each, the report-ID byte 0 and the 16 bytes of Section 66.2,
with no feature report, and the HID class driver keeps 32 input reports for the handle. Input reports arrived 250 times
a second, one per 4 ms report period, and the CRC of every frame matched [U1]'s description, which is the first check
of it on frames from this unit. The vendor's application (`ToppingPro.exe`) and an engine of the program were running,
and the probe received a report every 4 ms while the vendor's application ran beside it. Table 145 counts the
frames by register.

*Table 145. The frames of the E2x2's HID interface read in 5 s under Windows, by register (Table 130), with the
vendor's application and an engine running; nothing was pressed or turned.*

| Group, parameter | Frames | Value | Meaning |
|---|---|---|---|
| 00 00 | 715 | 0 | The idle frame, `22 33 20 01 01 00 00 00 00 00 00 3d 42 66 77` |
| 21 05, 22 05 | 90 each | $-56$, $-11$ | The meters of inputs 1 and 2: $-5.6$ and $-1.1$ dB |
| 31 03, 31 04 | 89 each | $-9$ | The meters of the line outputs, left and right: $-0.9$ dB |
| 41 01, 41 02 | 89 each | $-9$ | The meters of playback 1 and 2: $-0.9$ dB |

The meters arrived about 18 times a second each without the probe asking for them, and their values stayed constant
during the read, as a steady signal from the running engine would leave them. Whether the device sends them without
the vendor's application was not separated, since that application stays open on this computer; [U2] reports that the
M62 reports only while the host repeats a subscription every 2 s.

**What is left to check under Windows.** A read while MON is pressed and the Monitor Mix knob is turned, the first step
of Section 66.4 for the controls, and only after it any write: an output report of 17 bytes with `WriteFile`, which goes
out on the interrupt endpoint 0x02. The vendor's application would then write the same registers as the program [U1].

"""

edit(PLAN, [
    ("The device sends a frame of zeros about 250 times a second while nothing changes, one per 4 ms report.",
     "While nothing changes, the device sends an idle frame about 250 times a second, one per 4 ms report: the header, "
     "group, parameter and value 0, and the CRC 0x3D42 (read on this unit under Windows, Section 66.5)."),
    ("written by the host are applied without an answer, and the device has no published way to read its whole state [U1].",
     "written by the host are applied without an answer, and the device has no published way to read its whole state [U1]. "
     "On this unit, with the vendor's application running, the meters of Table 130 also arrived about 18 times a second "
     "each (Section 66.5)."),
    ("*Table 130. Registers of the E2x2's HID channel that matter here, as published in [U1]; none was sent or read on this\n"
     "unit.*",
     "*Table 130. Registers of the E2x2's HID channel that matter here, as published in [U1]; none was sent on this unit,\n"
     "and the meters were read on it under Windows (Section 66.5).*"),
    ("which the user installs once with administrator rights. On Windows the HID interface is served by the operating\n"
     "system's own HID class driver, not by the audio driver; whether a user-mode program may open it there was not checked.",
     "which the user installs once with administrator rights. On Windows nothing is installed: Windows' own HID drivers\n"
     "serve the interface, and any program of the logged-in user may open it (Section 66.5)."),
    ("Three steps, in this order, would confirm Table 130 on this unit. First, with the udev rule in place, read the HID\n"
     "interface passively while pressing MON and turning the knobs; nothing is sent.",
     "Three steps, in this order, would confirm Table 130 on this unit. First, read the HID interface passively while\n"
     "pressing MON and turning the knobs, sending nothing: on Linux with the udev rule in place, on Windows with nothing\n"
     "installed (`hid_windows_probe.py`, which has read the idle frame and the meters so far, Section 66.5)."),
    ("\n## 67. Two hours at 192 kHz on the E2x2 without a slip of the alignment\n",
     "\n" + SECTION + "## 67. Two hours at 192 kHz on the E2x2 without a slip of the alignment\n"),
    ("  https://learn.microsoft.com/en-us/windows/win32/api/audioclient/nf-audioclient-iaudiorenderclient-releasebuffer\n",
     "  https://learn.microsoft.com/en-us/windows/win32/api/audioclient/nf-audioclient-iaudiorenderclient-releasebuffer\n"
     "- [W20] Microsoft, Opening HID Collections (a user-mode application calls CreateFile to open a file on a HID\n"
     "  collection, HidD_Xxx routines for its preparsed data, ReadFile for input reports and WriteFile for output reports).\n"
     "  https://learn.microsoft.com/en-us/windows-hardware/drivers/hid/opening-hid-collections\n"
     "- [W21] Microsoft, Developing Keyboard and Mouse HID Client Drivers, section \"Architecture and overview\", \"Important\n"
     "  notes\" (\"The system opens all keyboard and mouse collections for its exclusive use\"; vendor-specific top-level\n"
     "  collections for proprietary data).\n"
     "  https://learn.microsoft.com/en-us/windows-hardware/drivers/hid/keyboard-and-mouse-hid-client-drivers\n"),
])
print("framework_plan.md: Section 66 updated")
