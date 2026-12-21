"""framework_plan.md Section 119.4 in the contract: interfaces.md says that a row's mask of 0 is no output and that every
output is the full mask (Section 5's codes 20 and 40, the tone and source messages of Section 8, the Generator page's
routing in Section 8.1, Section 42.1's row as a modulating signal); preset_file_format.md says that a generator row's
outputs may be an empty list, no output, and that "all" is every output. Each anchor must occur once; each file keeps
its line endings.

Usage: python notes_no_output_contract.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])


def edit(rel, pairs):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: anchor found {n} times: {old[:80]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{rel} written ({'CRLF' if crlf else 'LF'})")


edit("notes/framework/interfaces.md", [
    ("`args[0]` frequency in Hz, `args[1]` peak amplitude (full scale 1), `iargs[0]` output channel mask |",
     "`args[0]` frequency in Hz, `args[1]` peak amplitude (full scale 1), `iargs[0]` output channel mask (0: no output; "
     "bits above the stream's outputs are cut, so `0xFFFFFFFF` is every output) |"),
    ("`iargs[1]` is the channel mask (0: every channel). Times are in seconds;",
     "`iargs[1]` is the channel mask, cut to the stream's outputs: 0 plays on no output, as a row that only modulates\n"
     "another (framework_plan.md, Section 119; until then 0 meant every channel), and `0xFFFFFFFF` on every output.\n"
     "Times are in seconds;"),
    ("channels` (mask of output channels, bit 0 = first; 0 = all; 3, outputs 1 and 2, by default for the tone and tones 2 to 4,",
     "channels` (mask of output channels, bit 0 = first; 0 = no output, the tone on and heard nowhere, as a modulating "
     "signal; the full mask, `0xFFFFFFFF`, every output; 3, outputs 1 and 2, by default for the tone and tones 2 to 4,"),
    ("`channels` (output mask; 0 = all; by default 3, outputs 1 and 2, for sources 0 to 5,",
     "`channels` (output mask; 0 = no output; the full mask, `0xFFFFFFFF`, every output; by default 3, outputs 1 and 2, "
     "for sources 0 to 5,"),
    ("  output (the `channels` mask; a mask of 0, every output, shows every box ticked). A block keeps at least one output:\n"
     "  unticking the last one is refused with a note on the refusals line under the diagram, and its On box switches it off.\n",
     "  output (the `channels` mask, within the outputs there are: a mask of 0 shows no box ticked, the full mask every\n"
     "  box). A tone or a source may be left with no output and stay on, to modulate another row (Section 42.1;\n"
     "  framework_plan.md, Section 119): unticking its last box sends mask 0, the line of what plays names it \"Tone 2 (no\n"
     "  output)\", and its live wire runs from its block to its modulation box's right edge. The FRA stimulus keeps at\n"
     "  least one output: unticking its last box is refused with a note on the refusals line under the diagram.\n"),
    ("   another in a loop are refused. Whether the modulating row is heard is up to its own crossings.\n",
     "   another in a loop are refused. Whether the modulating row is heard is up to its own crossings: with none ticked\n"
     "   (mask 0) it stays on and is heard nowhere (framework_plan.md, Section 119).\n"),
])

edit("notes/framework/preset_file_format.md", [
    ("- **Outputs** are a list such as `[1, 2]`, or the text `\"all\"` for every output of the device. An empty list is\n"
     "  refused.\n",
     "- **Outputs** are a list such as `[1, 2]`, or the text `\"all\"` for every output of the device. An empty list is\n"
     "  refused, except for a tone or a source of the generator, where it is no output: the row plays on none and can\n"
     "  modulate another (interfaces.md, Section 42.1). Files saved before keep their meaning, since a row that played\n"
     "  on every output was saved as `\"all\"`.\n"),
    ("| `dbfs` | The peak level, dBFS |\n| `outputs` | A list of outputs, or `\"all\"` |\n",
     "| `dbfs` | The peak level, dBFS |\n| `outputs` | A list of outputs, `\"all\"`, or `[]` for no output |\n"),
    ("| `file_left_out` | Written by a saved preset for a played file, which only `paths.playback` can name |\n"
     "| `outputs` | A list of outputs, or `\"all\"` |\n",
     "| `file_left_out` | Written by a saved preset for a played file, which only `paths.playback` can name |\n"
     "| `outputs` | A list of outputs, `\"all\"`, or `[]` for no output |\n"),
])

