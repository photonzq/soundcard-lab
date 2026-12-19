"""engine/README.md, Linux setup step 3 ("Room for the build folders"): the advice to keep the build folders on a USB
drive formatted as btrfs, with its formatting, mounting and linking commands, is dropped on the user's word, after the
Linux test machine's USB stick wrote at about 1 MB/s and stalled builds for many minutes (its build folders went back to
its SSD, move_dev_to_ssd.sh). The step keeps its number, since later steps are cited by number elsewhere. Argument: the
repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
p = root / "engine/README.md"
raw = p.read_bytes().decode("utf-8")
eol = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")

start = "### 3. Room for the build folders (optional)\n"
end = "### 4. A headset jack whose microphone the BIOS does not declare (some machines)\n"
if s.count(start) != 1 or s.count(end) != 1 or s.index(start) > s.index(end):
    sys.exit("step 3 or step 4 is not there once, in order")
old = s[s.index(start):s.index(end)]
if "mkfs.btrfs" not in old or "/mnt/artifacts" not in old:
    sys.exit("step 3 no longer holds the USB drive's advice")
new = start + """
The presets build into `~/soundcard-engine-build` and `~/soundcard-gateway-build`, about 1 GB together for the release
builds. On a machine whose system drive is small, these can be links (`ln -s`) to folders on another internal drive.
A USB flash drive is too slow for them: on the Linux test machine one wrote at about 1 MB/s, builds on it stalled for
many minutes, and its build folders went back to the machine's SSD.

"""
s = s.replace(old, new)
p.write_bytes(s.replace("\n", eol).encode("utf-8"))
print("engine/README.md: step 3 without the USB drive's advice")
