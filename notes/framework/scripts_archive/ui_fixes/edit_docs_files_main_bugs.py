"""interfaces.md Sections 8 (the state's `platform`, the record row's export replies), 15.5, 20.5 and 27.5 after the
recording, filter and main-page bugs FIL-20, FIL-2, FIL-28, FLT-14, MAIN-20 and MAIN-18 of ui_audit.md were fixed.
Argument: the repository root."""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "interfaces.md"
s = p.read_text(encoding="utf-8")


def rep(old, new):
    global s
    assert s.count(old) == 1, old[:70]
    s = s.replace(old, new)


rep("| `state` | once a second and after a change | `status` (text), `level` (`ok`, `warning` or `error`), `running`,",
    "| `state` | once a second and after a change | `status` (text), `level` (`ok`, `warning` or `error`), `platform` "
    "(`windows` or `linux`: the platform the gateway was built for; the main page words its Input and Output panels from "
    "it, Section 27.5), `running`,")
rep("`exporting`), `message` and `level` (`ok` or `error`), `default_dir`,",
    "`exporting`), `message` and `level` (`ok` or `error`: the replies to `start`, `stop` and `forget`), `export_message` "
    "and `export_level` (the exports' replies, on a line of their own: an export that starts while none runs clears the "
    "line and says \"Exporting NAME_STREAM to WAV.\" (or HDF5, RF64); an error (\"Export of NAME_STREAM to WAV failed: …\", "
    "\"NAME_STREAM is not a finished recording in DIR.\") stays until an export starts while none runs or the user's next "
    "`start`, `stop` or `forget`, and another export's start or success does not replace it; a success reads \"Wrote "
    "NAME_STREAM.wav (WAV, N frames).\"), `default_dir`,")
rep("  export of `export.py` in the gateway (format `auto`). The page names a sidecar by its file name only, which must\n"
    "  lie in the folder listed and be finished.\n",
    "  export of `export.py` in the gateway (format `auto`). The page names a sidecar by its file name only, which must\n"
    "  lie in the folder listed and be finished. Its replies, and those of the automatic exports, go to the state's\n"
    "  `record.export_message`, which the panel shows on its own line under the start and stop replies.\n\n"
    "Record checks the number fields shown before it sends anything: an empty or out-of-range field is named on the reply\n"
    "line (\"Length (s): a number of at least 0.1\", \"Stop at (GB): a number of at least 0.001\", \"Start in the past (s): a\n"
    "number from 0 to 3600\"), and neither a start nor a setting is sent.\n")
rep("leaves out the time responses). A preview is designed by the gateway alone and answered to that page; while one is\n",
    "leaves out the time responses). Before a preview or Apply, the Filters page checks the corner of each side that is on\n"
    "(empty, below 0.1 Hz, above 0.45 times the sample rate), sends nothing and names it on the reply line (\"High-pass\n"
    "corner: 0.1 Hz to 21600 Hz\"). A preview is designed by the gateway alone and answered to that page; while one is\n")
rep("- The page's accent colour is the fallback of Section 9, since Linux has no system accent to read.\n",
    "- The page's accent colour is the fallback of Section 9, since Linux has no system accent to read.\n"
    "- With `platform` `linux` in the state, the main page's Input and Output panels say \"Shared mode through PipeWire.\" or\n"
    "  \"Exclusive mode: the engine opens the card directly, without PipeWire.\", their Mode lists offer \"Shared (PipeWire)\"\n"
    "  and \"Exclusive (the card)\" without the raw choice, a card chosen from the device list (mix rate 0 or an identifier\n"
    "  starting \"hw:\") is sent with exclusive mode and PipeWire's `default` with shared mode, and a mode chosen is sent with a\n"
    "  device it takes: `default` for shared, the card selected or else the first that accepts an exclusive format for\n"
    "  exclusive (Section 27.3). Exclusive is offered while any card in the list accepts an exclusive format or exclusive\n"
    "  mode is in use.\n")
p.write_text(s, encoding="utf-8", newline="\n")
print("ok")
