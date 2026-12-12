"""Plan Section 38 and the root README after the user chose the program's licence: MIT, copyright "2026 soundcardlab
project" (the LICENSE file at the repository's root), why it fits every component the package contains, and the
licence file's name in the package.

Argument: the repository root.
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def patch(rel, edits):
    p = root / rel
    s = p.read_text(encoding="utf-8")
    for old, new in edits:
        if s.count(old) != 1:
            sys.exit(f"{rel}: expected one match: {old[:60]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="")
    print(f"{rel}: {len(edits)} edits")


patch("notes/framework/framework_plan.md", [
    ("""The program has no licence of its own yet: the repository holds no `LICENSE` file. Until it has one, nobody may
redistribute it, and the build says so with a warning. Choosing it is the user's decision; once a `LICENSE` file is at
the repository's root, the build puts it into the package as `licenses/soundcard-LICENSE.txt`. The ASIO build of the
engine stays off in a package: with the Steinberg SDK under its GPLv3 option it would put the package under GPLv3.""",
     """The program itself is under the MIT licence, as the user chose, with the copyright line "2026 soundcardlab
project": the `LICENSE` file at the repository's root, which the build puts into the package as
`licenses/soundcardlab-LICENSE.txt`. MIT fits every component above, since each of their licences lets a program that
contains them be licensed as its authors choose, on condition that the components' notices go with it, which the
`licenses/` folder does; none of them asks for the program's sources or for a licence like its own. The parts that
need no notice are named in the index for the record: the MD5 code of L. Peter Deutsch (a zlib-style licence that only
appreciates an acknowledgement) and the SHA-1 code of Steve Reid (public domain) that CivetWeb compiles in for the
WebSocket handshake, and the spectrogram's colour maps, which their authors released under CC0. The ASIO build of the
engine stays off in a package: with the Steinberg SDK under its GPLv3 option that build would have to be distributed
under GPLv3, which the MIT code allows but the package as a whole would then carry."""),
    ("""Both checks pass on both systems except for the program's own licence (Section 38.4). On Windows the three ways took""",
     """Both checks pass on both systems; until the licence was chosen they reported its file missing (Section 38.4), and
the Windows check of the package with it passes in full. On Windows the three ways took"""),
    ("""1. **The program's own licence**: the user's choice (Section 38.4).
""",
     """1. **The licence in the sources.** The program is under MIT (Section 38.4); the source files carry no licence line
   of their own, which MIT does not require, the `LICENSE` file at the root covering them.
"""),
])
patch("README.md", [
    ("""archive. The design and what remains open, including the program's own licence, are in""",
     """archive. The program is under the MIT licence (`LICENSE`). The design and what remains open are in"""),
])
