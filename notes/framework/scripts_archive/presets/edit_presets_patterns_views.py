"""Plan Section 86, after the user's two further choices: an audio interface's name in a preset may be a pattern with
`?` and `*`, and the main page's band power box, the spectrum's density view and its octave bands are carried in
presets (not left out as display). Edits Sections 86.8, 86.9 (Table 200), 86.10 (Table 201), 86.12 (step 3 and
Table 202), 86.14 (a seventh change) and 86.16 (Table 203) in framework_plan.md and in section86_design.md alike; each
old text must occur exactly once in each file. The plan keeps its CRLF line ends.

Run:  python edit_presets_patterns_views.py REPOSITORY_ROOT
"""
import sys
from pathlib import Path

EDITS = [
    # 86.8: the pattern and the spectrum's views among the user's choices
    ("- **An interface is found by its name**: the exact name first, then the name without the instance number that\n"
     "  Windows puts into the name of a USB device plugged in again (\"Analog 1/2 (3- E2x2)\" and \"Analog 1/2 (4- E2x2)\" both\n"
     "  read \"Analog 1/2 (E2x2)\").\n",
     "- **An interface is found by its name**: the exact name first, then the name without the instance number that\n"
     "  Windows puts into the name of a USB device plugged in again (\"Analog 1/2 (3- E2x2)\" and \"Analog 1/2 (4- E2x2)\" both\n"
     "  read \"Analog 1/2 (E2x2)\").\n"
     "- **A device's name may be a pattern.** In the input's or the output's name, `?` stands for any one character and `*`\n"
     "  for any run of characters, none included, compared without regard to case, so that `Analog 1/2 (* E2x2)` finds\n"
     "  the E2x2's first input pair however Windows numbered it. A name is taken as a pattern only when it holds `?` or\n"
     "  `*`; a pattern that finds no device, or more than one, is skipped, and the report names the devices it found.\n"
     "- **The band power box and the spectrum's density view and octave bands are carried.** The user counts them as\n"
     "  analysis, not display, so they move into the gateway with the rest (Section 86.14).\n"),
    ("setting a preset carries is the gateway's once the FRA's, the Sweeps' and the Meters page's layout are (Section\n"
     "86.14).",
     "setting a preset carries is the gateway's once the FRA's, the Sweeps', the Meters page's layout and the main page's\n"
     "spectrum views are (Section 86.14)."),
    # Table 200
    ("| `audio_interface` | Audio interface | `input`: `{name, mode, rate}` (`mode` \"exclusive\", \"raw\" or \"default\"); "
     "`output`: `{name, mode, rate}` (`mode` \"exclusive\" or \"shared\") | `input` and `output`, the name resolved to a "
     "device of `state.devices` |",
     "| `audio_interface` | Audio interface | `input`: `{name, mode, rate}` (`mode` \"exclusive\", \"raw\" or \"default\"); "
     "`output`: `{name, mode, rate}` (`mode` \"exclusive\" or \"shared\"); a `name` holding `?` or `*` is a pattern | "
     "`input` and `output`, the name resolved to a device of `state.devices` |"),
    ("| `spectrum` | Spectrum | `nfft`, `window`, `overlap`, `average`, `length_by`, `count`, `seconds`, `cross`, `pair`, "
     "`triggered`, `reject_overload`, `vector` | `spectrum` |",
     "| `spectrum` | Spectrum | `nfft`, `window`, `overlap`, `average`, `length_by`, `count`, `seconds`, `cross`, `pair`, "
     "`triggered`, `reject_overload`, `vector`; `units` (\"power\" or \"density\"); `octave_bands`: `{on, bands}`; "
     "`band_power`: `{on, lo_hz, hi_hz}` | `spectrum`; a new `spectrum_view` message for the units, the octave bands and "
     "the band power |"),
    # Table 201
    ("| Every page's display: plots, scales, units, the scope's persistence, the spectrum's power or density view and its "
     "octave bands, the band power box, the X–Y window",
     "| Every page's display: plots, scales, units, the scope's persistence, the X–Y window"),
    # 86.12 step 3 and Table 202
    ("   name is matched against `state.devices` (exactly, then without Windows' instance number), its mode and rate checked\n",
     "   name is matched against `state.devices` (exactly, then without Windows' instance number, or as a pattern when it\n"
     "   holds `?` or `*`), its mode and rate checked\n"),
    ("| The device's name | `state.devices`, exactly, then without Windows' instance number | `audio_interface` (the whole "
     "section) |",
     "| The device's name | `state.devices`: exactly, then without Windows' instance number; a name holding `?` or `*` as "
     "a pattern, which must find exactly one device | `audio_interface` (the whole section) |"),
    # 86.14: a seventh change
    ("The presets rest on six changes that are worth making in their own right:",
     "The presets rest on seven changes that are worth making in their own right:"),
    ("6. **The program's version in the gateway**: the build's `SCM_VERSION` (the top-level `CMakeLists.txt`) passed to the\n"
     "   gateway, for the file's `program` field.\n",
     "6. **The program's version in the gateway**: the build's `SCM_VERSION` (the top-level `CMakeLists.txt`) passed to the\n"
     "   gateway, for the file's `program` field.\n"
     "7. **The main page's spectrum views in the gateway.** The Band power box's switch and band, the spectrum's power or\n"
     "   density view and the octave bands' switch and resolution, now in the page's storage (`band-on`, `band-lo`,\n"
     "   `band-hi`, `spec-units`, `rta-on`, `rta-bands` under `scm-ui:/`), become `state.spectrum_view`, set by a new\n"
     "   `spectrum_view` message; the page follows the state and computes them as it does now.\n"),
    # Table 203
    ("| The band power box, the spectrum's density view and octave bands | Left out, as display | Carried |\n",
     "| A device-name pattern that finds more than one device | Skipped, the report naming the devices found | The first "
     "found used |\n"),
]


def apply(path, crlf):
    raw = path.read_bytes().decode("utf-8")
    text = raw.replace("\r\n", "\n") if crlf else raw
    for old, new in EDITS:
        n = text.count(old)
        if n != 1:
            raise SystemExit(f"{path.name}: {n} matches for {old[:70]!r}")
        text = text.replace(old, new)
    path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print("edited", path.name)


def main():
    root = Path(sys.argv[1])
    apply(Path(__file__).resolve().parent / "section86_design.md", False)  # first: a mismatch stops before the plan
    apply(root / "notes" / "framework" / "framework_plan.md", True)


if __name__ == "__main__":
    main()
