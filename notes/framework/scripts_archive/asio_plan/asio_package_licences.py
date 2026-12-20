"""The package's licence files for ASIO (framework_plan.md, Sections 110.6, 110.9 D1 and 110.20): the GPLv3 text, and
the notice of the ASIO SDK's host files, which a binary must reproduce (each host file's own licence). Both verbatim:

- licenses/GPL-3.0.txt: a copy of the FSF's text of the GNU General Public License, version 3, given as an argument
  (a file from an installed package; its SHA-256 must be the one below, which two packages' copies shared).
- licenses/ASIO-SDK-host-LICENSE.txt: the licence block of engine/third_party/asiosdk/host/asiodrivers.cpp from its
  "LICENSE" line to the end of the disclaimer, the comment marks "// " taken off; the script checks that the other host
  files carry the same block.

    python asio_package_licences.py <repository root> <a copy of the GPLv3 text>
"""
import hashlib
import sys
from pathlib import Path

GPL3_SHA256 = "8ceb4b9ee5adedde47b31e975c1d90c73ad27b6b165a1dcd80c7c545eb65b903"  # 35147 bytes, the "http://" links


def licence_block(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    start = next(i for i, l in enumerate(lines) if l.strip() == "// LICENSE")
    out = []
    rules = 0
    for l in lines[start:]:
        if not l.startswith("//"):
            break
        text = l[2:]
        if text.startswith(" "):
            text = text[1:]
        if text.startswith("----"):  # a rule: the first follows the copyright line, the second closes the block
            rules += 1
            if rules == 2:
                break
            continue
        out.append(text.rstrip())
    while out and not out[-1]:
        out.pop()
    return out


def main():
    root, gpl = Path(sys.argv[1]), Path(sys.argv[2])
    data = gpl.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    print(f"GPLv3 copy: {len(data)} bytes, SHA-256 {digest}")
    if digest != GPL3_SHA256:
        sys.exit("not the expected text: nothing written")
    (root / "licenses" / "GPL-3.0.txt").write_bytes(data)
    host = root / "engine" / "third_party" / "asiosdk" / "host"
    block = licence_block(host / "asiodrivers.cpp")
    for other in ("asiodrivers.h", "ginclude.h", "pc/asiolist.cpp", "pc/asiolist.h"):
        same = licence_block(host / other) == block
        print(f"{other}: {'the same block' if same else 'A DIFFERENT BLOCK'}")
        if not same:
            sys.exit("the host files' licences differ: nothing written for them")
    head = ["The ASIO SDK's host files (host/asiodrivers.cpp, host/asiodrivers.h, host/ginclude.h,",
            "host/pc/asiolist.cpp, host/pc/asiolist.h), compiled into the engine: their licence, as each file carries it.", ""]
    (root / "licenses" / "ASIO-SDK-host-LICENSE.txt").write_text("\n".join(head + block) + "\n", encoding="utf-8",
                                                                  newline="\n")
    print(f"licenses/ASIO-SDK-host-LICENSE.txt: {len(block)} lines of the licence")


main()
