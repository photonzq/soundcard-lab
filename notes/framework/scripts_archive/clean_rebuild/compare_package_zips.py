"""Compares two Windows packages of the sound-card program, entry by entry, to tell whether the package built in the
shared build folder equals a clean build of the same commit (clean_package_windows.ps1). Each side is a package zip
or an unpacked package folder; the zip's top folder (soundcardlab-<version>-windows-x64) is left out of the names.

For every entry it compares the size and the CRC-32 (the one the zip stores, or computed for a folder's file). For a
program or library (.exe, .dll) whose bytes differ, it finds where they differ and says how many of the differing
bytes lie in the fields that a Windows linker fills anew at every link, so that a build that differs only there counts
as the same build. The offsets are those of Microsoft's PE format specification
(https://learn.microsoft.com/en-us/windows/win32/debug/pe-format):
  - "MS-DOS Stub (Image Only)": the file offset of the PE signature at 0x3c;
  - "COFF File Header (Object and Image)", 20 bytes after the 4-byte signature: NumberOfSections at offset 2,
    TimeDateStamp at 4, SizeOfOptionalHeader at 16;
  - "Optional Header Windows-Specific Fields (Image Only)": Magic 0x10b for PE32 and 0x20b for PE32+, CheckSum at
    offset 64 of the optional header in both, NumberOfRvaAndSizes at 92 (PE32) or 108 (PE32+);
  - "Optional Header Data Directories (Image Only)": 8 bytes each from offset 96 (PE32) or 112 (PE32+); the export
    table is the first (index 0), the resource table index 2, the debug directory index 6, the load configuration
    table index 10;
  - "Section Table (Section Headers)": 40 bytes each, VirtualSize at 8, VirtualAddress at 12, SizeOfRawData at 16,
    PointerToRawData at 20;
  - "Debug Directory (Image Only)": 28 bytes per entry, TimeDateStamp at 4, Type at 12 (2 is CodeView), SizeOfData at
    16, PointerToRawData at 24;
  - ".edata Section (Image Only)": the export directory's TimeDateStamp at offset 4;
  - ".rsrc Section": each resource directory table's TimeDateStamp at offset 4, its numbers of name and ID entries at
    12 and 14, then entries of 8 bytes whose second word, with its high bit set, is the offset of a lower table from
    the start of the resource data;
  - "Load Configuration Structure (Image Only)": TimeDateStamp at offset 4.
A CodeView record "RSDS" (the PDB format's record, which that specification does not describe; recognised here by its
signature) holds a GUID of 16 bytes and an age of 4 bytes after the signature, both new at every link.

Usage: compare_package_zips.py <first: zip or folder> <second: zip or folder>
"""
import struct
import sys
import zipfile
import zlib
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

import numpy as np

CONTEXT = 16  # bytes shown on each side of a differing run
RUNS_SHOWN = 8  # differing runs listed per entry
GAP = 16  # differing bytes closer than this are one run


class Side:
    """The entries of a package zip or of an unpacked package folder: name -> (size, CRC-32), and their bytes."""

    def __init__(self, path):
        self.path = Path(path)
        self.entries = {}
        if self.path.is_dir():
            self.zip = None
            for f in sorted(self.path.rglob("*")):
                if f.is_file():
                    name = f.relative_to(self.path).as_posix()
                    data = f.read_bytes()
                    self.entries[name] = (len(data), zlib.crc32(data), f)
        else:
            self.zip = zipfile.ZipFile(self.path)
            for info in self.zip.infolist():
                if info.is_dir():
                    continue
                parts = PurePosixPath(info.filename).parts
                name = "/".join(parts[1:]) if len(parts) > 1 else parts[0]
                self.entries[name] = (info.file_size, info.CRC, info)

    def read(self, name):
        handle = self.entries[name][2]
        return handle.read_bytes() if self.zip is None else self.zip.read(handle)


def u16(b, o):
    return struct.unpack_from("<H", b, o)[0]


def u32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def link_stamps(b):
    """The fields a link fills anew in the PE image b, as (start, end, what), and its sections as (name, file start,
    file end); None when b is no PE image."""
    if len(b) < 0x40 or b[:2] != b"MZ":
        return None
    pe = u32(b, 0x3C)
    if b[pe:pe + 4] != b"PE\0\0":
        return None
    coff = pe + 4
    nsec = u16(b, coff + 2)
    opt_size = u16(b, coff + 16)
    opt = coff + 20
    plus = u16(b, opt) == 0x20B
    ndirs = u32(b, opt + (108 if plus else 92))
    dirs = opt + (112 if plus else 96)
    stamps = [(coff + 4, coff + 8, "COFF TimeDateStamp"), (opt + 64, opt + 68, "CheckSum")]
    sections = []
    for i in range(nsec):
        s = opt + opt_size + 40 * i
        name = b[s:s + 8].rstrip(b"\0").decode("ascii", "replace")
        vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", b, s + 8)
        sections.append((name, vaddr, vsize, rawptr, rawsize))

    def offset(rva):
        for _, vaddr, vsize, rawptr, rawsize in sections:
            if vaddr <= rva < vaddr + max(vsize, rawsize) and rva - vaddr < rawsize:
                return rawptr + rva - vaddr
        return None

    def directory(i):
        if i >= ndirs:
            return None
        rva, size = struct.unpack_from("<II", b, dirs + 8 * i)
        if rva == 0 or size == 0:
            return None
        o = offset(rva)
        return None if o is None else (o, size)

    export = directory(0)
    if export:
        stamps.append((export[0] + 4, export[0] + 8, "export TimeDateStamp"))
    resources = directory(2)
    if resources:
        base, seen, todo = resources[0], set(), [resources[0]]
        while todo:
            table = todo.pop()
            if table in seen or table + 16 > len(b):
                continue
            seen.add(table)
            stamps.append((table + 4, table + 8, "resource TimeDateStamp"))
            for k in range(u16(b, table + 12) + u16(b, table + 14)):
                target = u32(b, table + 16 + 8 * k + 4)
                if target & 0x80000000:
                    todo.append(base + (target & 0x7FFFFFFF))
    debug = directory(6)
    if debug:
        for k in range(debug[1] // 28):
            e = debug[0] + 28 * k
            stamps.append((e + 4, e + 8, "debug TimeDateStamp"))
            ptr = u32(b, e + 24)
            if u32(b, e + 12) == 2 and b[ptr:ptr + 4] == b"RSDS":
                stamps.append((ptr + 4, ptr + 24, "CodeView GUID and age"))
    config = directory(10)
    if config:
        stamps.append((config[0] + 4, config[0] + 8, "load config TimeDateStamp"))
    return stamps, [(name, rawptr, rawptr + rawsize) for name, _, _, rawptr, rawsize in sections]


def printable(b):
    return "".join(chr(c) if 32 <= c < 127 else "." for c in b)


def runs_of(positions):
    """Consecutive differing positions, closer than GAP, as (start, end)."""
    runs = []
    for p in positions:
        if runs and p - runs[-1][1] < GAP:
            runs[-1][1] = p + 1
        else:
            runs.append([p, p + 1])
    return runs


def describe_runs(a, b, positions, sections):
    runs = runs_of(positions.tolist())
    for start, end in runs[:RUNS_SHOWN]:
        where = next((name for name, s, e in sections if s <= start < e), "headers") if sections else "-"
        lo, hi = max(0, start - CONTEXT), min(len(a), end + CONTEXT)
        print(f"      0x{start:08x}, {end - start} bytes, in {where}")
        print(f"        first:  {printable(a[lo:hi])}")
        print(f"        second: {printable(b[lo:hi])}")
    if len(runs) > RUNS_SHOWN:
        print(f"      ... and {len(runs) - RUNS_SHOWN} more runs")


def folders(names):
    """The names counted by their top folder (web/ 102) or as files at the top (VERSION 1)."""
    groups = Counter(name.split("/", 1)[0] + "/" if "/" in name else name for name in names)
    return ", ".join(f"{group} {count}" for group, count in sorted(groups.items(), key=lambda g: (-g[1], g[0])))


def compare(first, second):
    a_side, b_side = Side(first), Side(second)
    names_a, names_b = set(a_side.entries), set(b_side.entries)
    same, stamps_only, different = [], [], []
    for label, side in (("first", a_side), ("second", b_side)):
        total = sum(size for size, _, _ in side.entries.values())
        print(f"{label}: {side.path}, {len(side.entries)} files, {total} bytes")
    for name in sorted(names_a & names_b):
        size_a, crc_a, _ = a_side.entries[name]
        size_b, crc_b, _ = b_side.entries[name]
        if size_a == size_b and crc_a == crc_b:
            same.append(name)
            continue
        a, b = a_side.read(name), b_side.read(name)
        if a == b:  # a CRC-32 collision is not expected, but the bytes decide
            same.append(name)
            continue
        parsed = link_stamps(a) if len(a) == len(b) else None
        if parsed is not None:
            stamps, sections = parsed
            diff = np.frombuffer(a, np.uint8) != np.frombuffer(b, np.uint8)
            mask = np.zeros(len(a), bool)
            for s, e, _ in stamps:
                mask[s:e] = True
            outside = np.flatnonzero(diff & ~mask)
            inside = {what for s, e, what in stamps if diff[s:e].any()}
            if outside.size == 0:
                stamps_only.append(name)
                # the COFF header's TimeDateStamp: seconds since 1970-01-01 00:00 UTC, the time of each link
                linked = [datetime.fromtimestamp(u32(x, stamps[0][0]), timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
                          for x in (a, b)]
                print(f"  {name}: the same apart from the link stamps, {int(diff.sum())} bytes in"
                      f" {', '.join(sorted(inside))}; linked {linked[0]} and {linked[1]}")
                continue
            different.append(name)
            print(f"  {name}: {outside.size} differing bytes outside the link stamps"
                  f" (and in: {', '.join(sorted(inside)) or 'none'})")
            describe_runs(a, b, outside, sections)
            continue
        different.append(name)
        if len(a) != len(b):
            print(f"  {name}: sizes differ, {len(a)} and {len(b)} bytes")
        else:
            print(f"  {name}: {int((np.frombuffer(a, np.uint8) != np.frombuffer(b, np.uint8)).sum())} bytes differ")
        n = min(len(a), len(b))
        diff = np.flatnonzero(np.frombuffer(a[:n], np.uint8) != np.frombuffer(b[:n], np.uint8))
        if diff.size:
            describe_runs(a, b, diff, None)
    only_a, only_b = sorted(names_a - names_b), sorted(names_b - names_a)
    for label, names in (("only in the first", only_a), ("only in the second", only_b)):
        for name in names:
            print(f"  {label}: {name}")
    print(f"same: {len(same)} ({folders(same)}); the same apart from the link stamps: {len(stamps_only)};"
          f" different: {len(different)}; only in the first: {len(only_a)}; only in the second: {len(only_b)}")
    return not different and not only_a and not only_b


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sys.exit(0 if compare(sys.argv[1], sys.argv[2]) else 1)
