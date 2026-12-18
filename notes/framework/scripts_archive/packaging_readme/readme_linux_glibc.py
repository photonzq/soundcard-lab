"""packaging/README-linux.txt: a section after Requirements on the message an older glibc gives ("version `GLIBC_2.38'
not found"), how to read this computer's glibc, and the two ways out (a newer distribution, or building from the
source here); and libasound.so.2's message. The user's choice: documented in the README, no start script. Arguments:
the repository root and a folder for the committed text's new version."""
import subprocess
import sys
from pathlib import Path

root, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
REL = "packaging/README-linux.txt"
ANCHOR = "\nThe group audio (once per computer)\n"
SECTION = """
If it does not start: "version `GLIBC_2.38' not found"
  A Linux program runs only where the system's glibc (the C library every program uses) is at least as new as the one
  it was built with; every newer glibc runs it. On an older system the programs do not start at all, and the system's
  loader says why, one line for each version it lacks, for example:
    ./soundcardlab: /lib/x86_64-linux-gnu/libc.so.6: version `GLIBC_2.38' not found (required by ./soundcardlab)
  The highest number named is the oldest glibc the package runs on. This computer's glibc is at the end of the first
  line of
    ldd --version
  (2.35 on Ubuntu 22.04, for example). On an older one, either use the package on a newer distribution (Ubuntu 24.04,
  Debian 13, Fedora 39, RHEL 10 or later, or a rolling one such as Arch), or build the program from its source on this
  computer, which links it against this computer's glibc: BUILDING.md in the source, "A fresh Linux machine, step by
  step". When ALSA's library is missing instead, the message names it ("error while loading shared libraries:
  libasound.so.2: cannot open shared object file"): install libasound2 (Debian, Ubuntu) or alsa-lib (elsewhere).
"""


def add(s):
    assert s.count(ANCHOR) == 1 and "If it does not start:" not in s
    return s.replace(ANCHOR, SECTION + ANCHOR)


head = subprocess.run(["git", "-C", str(root), "show", f"HEAD:{REL}"], capture_output=True, check=True).stdout.decode("utf-8")
(out / "README-linux.txt").write_bytes(add(head).encode("utf-8"))
p = root / REL
work = p.read_bytes().decode("utf-8")
crlf = "\r\n" in work
w = add(work.replace("\r\n", "\n"))
p.write_bytes((w.replace("\n", "\r\n") if crlf else w).encode("utf-8"))
print("ok")
