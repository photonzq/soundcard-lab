"""Finding 1 of fra_impulse_review.md, options B and D: ImpulseResultInfo gained excite_low_hz and excite_high_hz (layout
version 16). Three gateway checks build it positionally without them; they read 0, which the gateway takes as the
analysis band, so the checks were right, but GCC and Clang with -Wextra warn of the missing initializers on the Linux
build. Each now gives the band played, equal to its analysis band.
Usage: python fix_finding1_check_inits.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
staged = {}


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: {n} matches for {old[:70]!r}; nothing written")
        s = s.replace(old, new)
    staged[p] = (s.replace("\n", "\r\n") if crlf else s).encode("utf-8")
    print(rel, len(pairs), "edits staged")


edit("gateway/checks/sweep_harmonics_check.cpp", [
    ("                                   0, 0, -1, 0, imp.level_dbfs, 0, 0};\n",
     "                                   0, 0, -1, 0, imp.level_dbfs, 0, 0, static_cast<float>(kF1),\n"
     "                                   static_cast<float>(kF2)};\n"),
])
edit("gateway/checks/room_acoustics_check.cpp", [
    ("        ImpulseResultInfo iinfo = {11, -6.0, 20.0, 20000.0, 0.0, 0.0, imp.first_frame, imp.peak_frame, 0, 0, -1, 2,\n"
     "                                   -6.0, 4, 0};\n",
     "        ImpulseResultInfo iinfo = {11, -6.0, 20.0, 20000.0, 0.0, 0.0, imp.first_frame, imp.peak_frame, 0, 0, -1, 2,\n"
     "                                   -6.0, 4, 0, 20.0f, 20000.0f};\n"),
])
edit("gateway/checks/sti_check.cpp", [
    ("        ImpulseResultInfo iinfo = {11, -6.0, 20.0, 20000.0, 0.0, 0.0, imp.first_frame, imp.peak_frame, 0, 0, -1, 6,\n"
     "                                   -6.0, 4, 0};\n",
     "        ImpulseResultInfo iinfo = {11, -6.0, 20.0, 20000.0, 0.0, 0.0, imp.first_frame, imp.peak_frame, 0, 0, -1, 6,\n"
     "                                   -6.0, 4, 0, 20.0f, 20000.0f};\n"),
])

for path, data in staged.items():
    path.write_bytes(data)
print(len(staged), "files written")
