"""framework_plan.md, Section 16, after the paragraph on the laptop's speakers: what the Linux test computer's two cards
offer, read from /proc/asound (the built-in codec's converters and the USB interface's stream descriptors; no device
opened), and PipeWire's clock settings, which hold its shared path at 48 kHz. Run from the repository's root."""
import pathlib

p = pathlib.Path("notes/framework/framework_plan.md")
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
anchor = ("in code 97 is refused (\"output and input rates differ\"). On the built-in devices such measurements run at "
          "48 kHz.\n")
add = anchor + """
The Linux test computer has no such limit in its hardware. Its built-in codec (Realtek ALC283) gives every analog
converter, the two outputs and the three inputs, 44.1, 48, 96 and 192 kHz at 16, 20 or 24 bits, and the Topping
E2x2 gives 44.1, 48, 88.2, 96, 176.4 and 192 kHz in both directions (6 channels, S32_LE), as `/proc/asound` lists them
(the codec's converters and the interface's stream descriptors, read without opening a device). Its PipeWire runs the
graph at `clock.rate` 48000 with `clock.allowed-rates` [ 48000 ], so the shared path is 48 kHz both ways there too;
the exclusive path, which opens the ALSA device itself, reaches 192 kHz for input and output alike.
"""
if s.count(anchor) != 1 or "The Linux test computer has no such limit" in s:
    raise SystemExit("anchor not found once, or the paragraph is there already")
s = s.replace(anchor, add)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("paragraph added")

r = pathlib.Path("notes/framework/scripts_archive/README.md")
raw = r.read_bytes()
crlf = b"\r\n" in raw
t = raw.decode("utf-8").replace("\r\n", "\n")
row_after = ("measurement across the two needs one rate. Run from the repository root. | Historical |\n")
row = ("| `device_formats/notes_linux_rates.py` | The paragraph after it: the Linux test computer's built-in codec and USB "
       "interface offer 192 kHz both ways (`/proc/asound`, no device opened), PipeWire's `clock.allowed-rates` [ 48000 ] "
       "holds the shared path at 48 kHz. Run from the repository root. | Historical |\n")
if "notes_linux_rates.py" not in t:
    if t.count(row_after) != 1:
        raise SystemExit("the README's device_formats row not found once")
    t = t.replace(row_after, row_after + row)
    r.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print("README row added")
