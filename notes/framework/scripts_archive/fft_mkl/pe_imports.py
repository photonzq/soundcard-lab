"""The DLLs that Windows programs and DLLs import (their PE import tables, read directly, no tools needed), to find what
oneMKL's runtime needs beside the programs (framework_plan.md, Section 94). Arguments: the files to read.

    python pe_imports.py <file.dll|file.exe> [...]"""
import struct
import sys


def imports(path):
    data = open(path, "rb").read()
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe:pe + 4] != b"PE\0\0":
        raise ValueError("not a PE file")
    nsec = struct.unpack_from("<H", data, pe + 6)[0]
    opt_size = struct.unpack_from("<H", data, pe + 20)[0]
    opt = pe + 24
    magic = struct.unpack_from("<H", data, opt)[0]
    dirs = opt + (112 if magic == 0x20B else 96)
    imp_rva = struct.unpack_from("<I", data, dirs + 8)[0]
    dly_rva = struct.unpack_from("<I", data, dirs + 13 * 8)[0]
    secs = []
    for i in range(nsec):
        s = opt + opt_size + 40 * i
        vsize, va, rsize, raw = struct.unpack_from("<IIII", data, s + 8)
        secs.append((va, max(vsize, rsize), raw))

    def off(rva):
        for va, size, raw in secs:
            if va <= rva < va + size:
                return rva - va + raw
        raise ValueError(f"rva {rva:#x} outside the sections")

    def name_at(rva):
        o = off(rva)
        return data[o:data.index(b"\0", o)].decode()

    names = []
    if imp_rva:
        o = off(imp_rva)
        while True:
            name_rva = struct.unpack_from("<I", data, o + 12)[0]
            if name_rva == 0:
                break
            names.append(name_at(name_rva))
            o += 20
    delayed = []
    if dly_rva:
        o = off(dly_rva)
        while True:
            name_rva = struct.unpack_from("<I", data, o + 4)[0]
            if name_rva == 0:
                break
            delayed.append(name_at(name_rva))
            o += 32
    return names, delayed


for p in sys.argv[1:]:
    n, d = imports(p)
    print(p.replace("\\", "/").split("/")[-1], "imports:", ", ".join(n), "| delay-loaded:", ", ".join(d) or "none")
