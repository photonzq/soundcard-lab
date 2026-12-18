"""framework_plan.md, Section 16, after Table 19 (the laptop's built-in microphone): what the laptop's speakers accept
in exclusive mode, from the device lister, and what that means for a measurement across the two (the microphone's
48 kHz is the driver's answer to WASAPI, not the engine's choice). Run from the repository's root."""
import pathlib

p = pathlib.Path("notes/framework/framework_plan.md")
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
anchor = "| Timer-driven exclusive buffer granted | 2005 ms when 2000 ms is requested |\n"
add = anchor + """
The laptop's speakers ("Surface Omnisonic Speakers") accept more. In exclusive mode they take 1 or 2 channels, as
int16, int24 or int24-in-32, at 44.1, 48, 88.2, 96, 176.4 and 192 kHz, six of the eight rates the device lister tries
(44.1 kHz to 384 kHz); their shared-mode mix format is 48 kHz, 2 channels, 32-bit float. Of the same eight rates the
microphone accepts 48 kHz alone, in shared and in exclusive mode. On this laptop the output can therefore run at
192 kHz while the input cannot leave 48 kHz: the limit is the driver's answer to WASAPI's format query
(`IsFormatSupported`), which the engine asks and follows, not a choice of the engine's. A measurement across the two
needs one rate: the FRA refuses ("Input and output rates differ."), the sweeper refuses, and a reference tone's phase
in code 97 is refused ("output and input rates differ"). On the built-in devices such measurements run at 48 kHz.
"""
if s.count(anchor) != 1 or "Surface Omnisonic Speakers\") accept more" in s:
    raise SystemExit("anchor not found once, or the paragraph is there already")
s = s.replace(anchor, add)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("paragraph added after Table 19")

r = pathlib.Path("notes/framework/scripts_archive/README.md")
raw = r.read_bytes()
crlf = b"\r\n" in raw
t = raw.decode("utf-8").replace("\r\n", "\n")
if "(`device_formats/`" not in t:
    t = t.rstrip("\n") + "\n" + (
        "\n## The built-in devices' formats (`device_formats/`, plan Section 16, after Table 19)\n\n"
        "| Script | What it did | Status |\n|---|---|---|\n"
        "| `device_formats/notes_surface_rates.py` | The paragraph after plan Table 19: the laptop's speakers accept 44.1 to "
        "192 kHz in exclusive mode, its microphone 48 kHz alone, the driver's answer to WASAPI's format query; a "
        "measurement across the two needs one rate. Run from the repository root. | Historical |\n")
    r.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print("README row added")
