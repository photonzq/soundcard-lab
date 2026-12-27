"""One-off edit, kept in the archive (plan Section 159.50): the Settings dialog's line "Low latency in shared mode"
(Android only) moved out of the .settings-audio flex row, where it was a narrow flex item squeezed beside the device
grid, to just before the dialog's buttons, where it spans the dialog under the device lists. Writes nothing unless
every anchor occurs once. Run from the repository root."""
import sys
from pathlib import Path

p = Path("frontend/web/settings.js")
t = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in t else "\n"
s = t.replace("\r\n", "\n")
start = s.index("            // Android: shared streams in AAudio's low-latency mode (code 101; framework_plan.md, Section 159.32)\n")
end = s.index("            // the ASIO Compatible logo beside the lists while they hold a driver")
block = s[start:end]
if s.count(block) != 1 or "lowlat-line" not in block:
    sys.exit("the low-latency block was not found once: nothing written")
s = s[:start] + s[end:]
anchor = """            '</span>' +
            '</div>' +
            '<div class="buttons"><button type="button" id="dev-refresh">Refresh the device list</button>' +"""
if s.count(anchor) != 1:
    sys.exit("the anchor before the buttons was not found once: nothing written")
moved = block.replace(
    "            // Android: shared streams in AAudio's low-latency mode (code 101; framework_plan.md, Section 159.32)\n",
    "            // Android: shared streams in AAudio's low-latency mode (code 101; framework_plan.md, Section 159.32), on a\n"
    "            // line of its own under the device lists, outside the .settings-audio flex row, which squeezed it beside\n"
    "            // the grid (Section 159.50)\n")
s = s.replace(anchor, """            '</span>' +
            '</div>' +
""" + moved + """            '<div class="buttons"><button type="button" id="dev-refresh">Refresh the device list</button>' +""")
p.write_bytes(s.replace("\n", nl).encode("utf-8"))
print("settings.js edited")
