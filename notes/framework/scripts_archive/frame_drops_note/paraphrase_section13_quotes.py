"""Replaces the longer quotations of Section 13 of the frame-drops note, of its references [FD15], [FD17] and [FD18],
and of the sources record `windows_user_driver.md` by paraphrases, so that the note quotes its sources only in short
phrases. The note and the archived texts it was inserted from (section13.md, references_section13.md) change alike.
Each replacement covers whole lines, so that no line grows beyond 120 characters. Every old text must occur exactly
once in each file that holds it, or nothing is written. Keeps line endings.

    python paraphrase_section13_quotes.py"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FW = HERE.parents[1]
NOTE = FW / "e2x2_frame_drops.md"
SECTION = HERE / "section13.md"
REFS = HERE / "references_section13.md"
RECORD = FW / "research_records" / "e2x2_link" / "slip_test" / "driver_research" / "windows_user_driver.md"


def lines(*ls):
    return "\n".join(ls) + "\n"


TEXT = [  # in the note and in section13.md
    (lines("Its write call takes a buffer, an offset, a length and a start frame, but no size per packet: WinUSB "
           "\"packetizes the",
           "transfer buffer so that in each 1ms interval, the host can send the maximum bytes allowed per interval\" "
           "[FD13], and",
           "libusb, which wraps it, refuses an OUT transfer whose packets do not all have the endpoint's maximum size, "
           "except the"),
     lines("Its write call takes a buffer, an offset, a length and a start frame, but no size per packet: WinUSB cuts "
           "the buffer",
           "into packets that each carry the most bytes the endpoint allows in its interval [FD13], and libusb, which "
           "wraps it,",
           "refuses an OUT transfer whose packets do not all have the endpoint's maximum size, except the")),
    (lines("**UsbDk**, from Daynix under the Apache-2.0 licence, is a filter driver rather than a replacement. It gives "
           "a program",
           "\"direct and exclusive access to USB devices by detaching those from Windows PNP manager and device "
           "drivers\" while the",
           "program holds them [FD15], and its isochronous transfers take a length for each packet, which libusb fills "
           "from the"),
     lines("**UsbDk**, from Daynix under the Apache-2.0 licence, is a filter driver rather than a replacement. It lets "
           "a program",
           "take a USB device for itself, detached from Windows' Plug and Play manager and from the device's driver, "
           "while it",
           "holds the device [FD15], and its isochronous transfers take a length for each packet, which libusb fills "
           "from the")),
    (lines("**ASIO4ALL and FlexASIO.** ASIO4ALL is \"a hardware independent low latency ASIO driver for WDM audio "
           "devices\", which",
           "uses WDM kernel streaming [FD17], and FlexASIO is an open-source universal ASIO driver over the system's "
           "audio"),
     lines("**ASIO4ALL and FlexASIO.** ASIO4ALL is an ASIO driver that works with any audio device that has a WDM "
           "driver, built",
           "on WDM kernel streaming [FD17], and FlexASIO is an open-source universal ASIO driver over the system's "
           "audio")),
    (lines("**Microsoft's low-latency class driver.** Microsoft develops a new USB Audio Class 2 driver \"optimized for",
           "low-latency musician scenarios\", with an ASIO interface, together with Yamaha and Qualcomm. It is open "
           "source under"),
     lines("**Microsoft's low-latency class driver.** Microsoft develops a new USB Audio Class 2 driver for musicians' "
           "work at",
           "low latency, with an ASIO interface, together with Yamaha and Qualcomm. It is open source under")),
]
REFERENCES = [  # in the note and in references_section13.md
    (lines("  https://github.com/mcuee/libusbk ; Daynix, UsbDk, README (an open-source library that gives user-mode "
           "programs",
           "  direct and exclusive access to USB devices by detaching them from Windows' PnP manager and device "
           "drivers, for bulk",
           "  and isochronous transfers and composite devices), release v1.00-22 of 17 March 2020, the repository "
           "last changed"),
     lines("  https://github.com/mcuee/libusbk ; Daynix, UsbDk, README (an open-source library through which a "
           "user-mode program",
           "  takes a USB device for itself, detached from Windows' Plug and Play manager and from its driver, for "
           "bulk and",
           "  isochronous transfers and composite devices), release v1.00-22 of 17 March 2020, the repository last "
           "changed")),
    (lines("- [FD17] ASIO4ALL, \"Overview\" (a hardware-independent low-latency ASIO driver for WDM audio devices, "
           "which uses WDM",
           "  kernel streaming and needs a WDM driver for the hardware). https://asio4all.org/about/ ; E. Dechamps, "
           "FlexASIO,"),
     lines("- [FD17] ASIO4ALL, \"Overview\" (an ASIO driver for any audio device with a WDM driver, built on WDM "
           "kernel streaming).",
           "  https://asio4all.org/about/ ; E. Dechamps, FlexASIO,")),
    (lines("  Class 2 driver optimized for low-latency musician scenarios, with an ASIO interface, developed with "
           "Yamaha and"),
     lines("  Class 2 driver for musicians' work at low latency, with an ASIO interface, developed with Yamaha and")),
]
RECORD_TEXT = [
    (lines("  buffer, an offset, a length, a start frame and an OVERLAPPED; no size per packet. Remarks: the call "
           "\"packetizes the",
           "  transfer buffer so that in each 1ms interval, the host can send the maximum bytes allowed per "
           "interval\", the maximum"),
     lines("  buffer, an offset, a length, a start frame and an OVERLAPPED; no size per packet. Remarks: the call cuts "
           "the buffer",
           "  into packets that each carry the most bytes the endpoint allows in its interval, within each 1 ms, the "
           "maximum")),
    (lines("- UsbDk (https://github.com/daynix/UsbDk), README: an open-source library \"to provide user mode "
           "applications with",
           "  direct and exclusive access to USB devices by detaching those from Windows PNP manager and device "
           "drivers\", meant to"),
     lines("- UsbDk (https://github.com/daynix/UsbDk), README: an open-source library through which a user-mode "
           "program takes a",
           "  USB device for itself, detached from Windows' Plug and Play manager and from the device's driver, "
           "meant to")),
    (lines("- `README.md`: a new UAC2 driver \"optimized for low-latency musician scenarios\", with an ASIO interface, "
           "to be shipped"),
     lines("- `README.md`: a new UAC2 driver for musicians' work at low latency, with an ASIO interface, to be "
           "shipped")),
    (lines("- ASIO4ALL, \"Overview\" (https://asio4all.org/about/): \"a hardware independent low latency ASIO driver "
           "for WDM audio",
           "  devices. It uses WDM Kernel-Streaming\"; it needs a WDM driver for the audio hardware."),
     lines("- ASIO4ALL, \"Overview\" (https://asio4all.org/about/): an ASIO driver independent of the hardware, for any "
           "audio",
           "  device with a WDM driver, built on WDM kernel streaming; it needs a WDM driver for the audio hardware.")),
]


def load(path):
    raw = path.read_bytes()
    return ("\r\n" if b"\r\n" in raw else "\n"), raw.decode("utf-8").replace("\r\n", "\n")


def main():
    plan = [(NOTE, TEXT + REFERENCES), (SECTION, TEXT), (REFS, REFERENCES), (RECORD, RECORD_TEXT)]
    out = []
    for path, pairs in plan:
        nl, text = load(path)
        for old, new in pairs:
            if text.count(old) != 1:
                sys.exit(f"{path.name}: {old[:50]!r} occurs {text.count(old)} times: nothing written")
            for ln in new.splitlines():
                if len(ln) > 120:
                    sys.exit(f"{path.name}: a new line has {len(ln)} characters: nothing written")
            text = text.replace(old, new)
        out.append((path, nl, text))
    for path, nl, text in out:
        path.write_bytes(text.replace("\n", nl).encode("utf-8"))
        print("paraphrased", path.name)


if __name__ == "__main__":
    main()
