"""Adds Android to the interface notes (notes/framework/interfaces.md): the `platform` field's values in the state
message, and Section 27.6, the pages on Android, before Section 28. Writes nothing unless each anchor occurs exactly
once; keeps the file's own line endings. Argument: the repository root."""
import sys
from pathlib import Path

root = Path(sys.argv[1])
path = root / "notes" / "framework" / "interfaces.md"
raw = path.read_bytes()
text = raw.decode("utf-8")
nl = "\r\n" if "\r\n" in text else "\n"
t = text.replace("\r\n", "\n")

old_field = ("`platform` (`windows` or `linux`: the platform the gateway was built for; the main page words its Input and "
             "Output panels from it, Section 27.5)")
new_field = ("`platform` (`windows`, `linux` or `android`: the platform the gateway was built for; the main page words its "
             "Input and Output panels and the Settings dialog its Mode lists from it, Sections 27.5 and 27.6)")

anchor = "\n## 28. The input's controls\n"
section = """
### 27.6 The pages on Android

On Android the engine and the gateway are the Linux build's, with the differences of framework_plan.md, Section 159
(the AAudio backend, and the hub that hands out the shared memory). The gateway names the platform `android` in the
state (Section 8), and the pages then differ from their Linux form in these points (framework_plan.md, Sections 159.25
and 159.26):

- The Settings dialog's input Mode list (Section 9.7) offers "Shared, raw", "Shared" and "Exclusive", as on Windows,
  with Android's titles: Shared, raw takes Android's unprocessed input preset, Shared its processed one (the preset for
  voice recognition), and Exclusive AAudio's low-latency path (MMAP), which Android may turn into shared mode when the
  stream opens. The output's list offers "Shared", through Android's mixer, and "Exclusive".
- Exclusive mode is offered at all times in both directions, since AAudio grants it or falls back to shared mode only
  when a stream opens. The engine's device list gives AAudio's default devices as accepting exclusive mode, with no
  format or rate known before a stream opens.
- A mode is sent without a device, as on Windows, so that the device in use stays.
- The main page's Input panel speaks of Android's processing where it speaks of Windows' on Windows: "Mode: Shared,
  raw. Android's processing is bypassed.", "Mode: Shared. Android processes this input; the device also offers Shared,
  raw." and "Mode: Exclusive. Android does not process the input." Android lists no effects, so the lines about
  Windows' effects are left out.
"""

if t.count(old_field) != 1 or t.count(anchor) != 1 or "### 27.6 " in t:
    sys.exit(f"anchors: field {t.count(old_field)}, Section 28 {t.count(anchor)}, 27.6 present {'### 27.6 ' in t}: "
             "nothing written")
t = t.replace(old_field, new_field)
t = t.replace(anchor, section + anchor)
path.write_bytes(t.replace("\n", nl).encode("utf-8"))
print("interfaces.md: the platform field and Section 27.6 written")
