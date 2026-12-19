"""Adds to engine/README.md, "Setting up a Linux machine", step 7, the script frontend/tools/e2x2-playback-first.sh,
which does the step's commands for the running kernel (status, enable, enable --now, verify, disable). The anchor must
occur exactly once; the file is written as a fresh copy (written beside it, then os.replace), so that Git for Windows on
the Drive checkout reads the new content.

    python readme_quirk_script.py <repository root>"""
import os
import sys
from pathlib import Path

ANCHOR = "**For good.** A file of driver options, read at every start. Kernel 6.18 and newer:\n"
NEW = """**With the script.** `frontend/tools/e2x2-playback-first.sh` does the commands below for the running kernel, run
from the repository's folder. `status` needs no root and tells what is set now and what is set for the next start.
`enable` writes the file of driver options, and `enable --now` also sets the option in the running driver and detects
the E2x2 afresh (6.18 and newer). `verify` detects the E2x2 afresh with the driver's debug messages on and reports
whether the driver applied the flag (6.18 and newer), and `disable`, with `--now` likewise, removes it. The script asks
for the password through `sudo` itself, keeps other devices' entries of the option, refuses values it did not write
unless given `--force`, does not detect the E2x2 afresh while one of its streams is open, and with `--dry-run` only
prints what it would change:

```bash
sh frontend/tools/e2x2-playback-first.sh status
```

```bash
sh frontend/tools/e2x2-playback-first.sh enable --now
```

```bash
sh frontend/tools/e2x2-playback-first.sh verify
```

The commands it runs are these.

"""


def main():
    path = Path(sys.argv[1]) / "engine" / "README.md"
    raw = path.read_bytes()
    crlf = b"\r\n" in raw
    text = raw.decode("utf-8").replace("\r\n", "\n")
    n = text.count(ANCHOR)
    if n != 1:
        sys.exit(f"anchor found {n} times")
    if "frontend/tools/e2x2-playback-first.sh" in text:
        sys.exit("the script is already described")
    text = text.replace(ANCHOR, NEW + ANCHOR)
    out = text.replace("\n", "\r\n") if crlf else text
    tmp = path.with_name(path.name + ".new")
    tmp.write_bytes(out.encode("utf-8"))
    os.replace(tmp, path)
    print(f"engine/README.md: the script added to step 7 ({'CRLF' if crlf else 'LF'} kept)")


if __name__ == "__main__":
    main()
