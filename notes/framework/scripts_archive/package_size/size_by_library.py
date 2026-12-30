"""What each library brings into each Windows program, from the linker maps that relink_with_map.ps1 writes: every
public and static symbol of the map with its section, offset and Lib:Object; a symbol's size taken as the distance to
the next symbol of its section (the last one's to the section's end, from the map's section table), so that the data
and padding that follow a symbol count with it; summed by library and grouped (FFTW, HDF5, zlib-ng, zlib, the C and
C++ runtime, the program's own code, the others). Sections with no symbol at all (the unwind tables .pdata, .xdata
where they carry none) are counted apart, with the file's headers and relocations as the rest of its size. The
uninitialized data (.bss), which takes no room in the file, and the absolute symbols of section 0 are left out.

    python size_by_library.py <folder with engine.map, fft_wisdom.map, gateway.map and the .exe files>
"""
import collections
import re
import sys
from pathlib import Path

GROUPS = [("FFTW", r"^fftw3$"), ("HDF5", r"^libhdf5$"), ("zlib-ng", r"^zlibstatic-ng$"), ("zlib", r"^zlibstatic$"),
          ("C and C++ runtime", r"^(libcmt|libcpmt|libucrt|libvcruntime|msvcprt|libconcrt|oldnames|.*\.dll)$"),
          ("Windows import stubs", r"^(kernel32|user32|ole32|avrt|shell32|advapi32|ws2_32|dbghelp|shlwapi|"
                                   r"iphlpapi|winmm|bcrypt|crypt32|secur32|oleaut32|uuid|comdlg32|gdi32|winspool)$")]
SYM = re.compile(r"^\s*([0-9a-fA-F]{4}):([0-9a-fA-F]{8})\s+(\S+)\s+([0-9a-fA-F]{16})\s+(?:[fi]\s+)*(\S+)\s*$")
SEC = re.compile(r"^\s*([0-9a-fA-F]{4}):([0-9a-fA-F]{8})\s+([0-9a-fA-F]{8})H\s+(\S+)\s+(CODE|DATA)\s*$")


def group_of(lib, own):
    for name, pat in GROUPS:
        if re.match(pat, lib, re.I):
            return name
    if lib in ("", "(own objects)"):
        return own
    return "The program's own libraries" if lib.startswith(("engine", "gateway")) else lib


def sizes(map_path):
    sec_end = collections.defaultdict(int)
    bss = collections.defaultdict(list)  # (start, end) of the .bss parts of each section
    syms = []
    for line in map_path.read_text(errors="replace").splitlines():
        m = SEC.match(line)
        if m:
            s, start, length = int(m.group(1), 16), int(m.group(2), 16), int(m.group(3), 16)
            if m.group(4).startswith(".bss"):
                bss[s].append((start, start + length))
                continue
            sec_end[s] = max(sec_end[s], start + length)
            continue
        m = SYM.match(line)
        if m:
            s, off, where = int(m.group(1), 16), int(m.group(2), 16), m.group(5)
            if s == 0 or any(a <= off < b for a, b in bss[s]):
                continue
            lib = where.split(":", 1)[0] if ":" in where else "(own objects)"
            syms.append((s, off, lib))
    syms.sort()
    out = collections.Counter()
    seen = set()
    for k, (s, off, lib) in enumerate(syms):
        nxt = syms[k + 1][1] if k + 1 < len(syms) and syms[k + 1][0] == s else sec_end.get(s, off)
        nxt = min(nxt, sec_end.get(s, nxt))  # not into a .bss that follows the initialized data
        out[lib] += max(0, nxt - off)
        seen.add(s)
    unattributed = sum(e for s, e in sec_end.items() if s not in seen)
    # the part of each symbolled section before its first symbol
    first = {}
    for s, off, lib in syms:
        first.setdefault(s, off)
    unattributed += sum(first[s] for s in first)
    return out, unattributed


def main():
    folder = Path(sys.argv[1])
    table = {}
    for name in ("engine", "fft_wisdom", "gateway"):
        libs, unattributed = sizes(folder / f"{name}.map")
        grouped = collections.Counter()
        for lib, n in libs.items():
            grouped[group_of(lib, "The program's own objects")] += n
        exe = (folder / f"{name}.exe").stat().st_size
        table[name] = grouped
        print(f"== {name}.exe: {exe} bytes; sections mapped {sum(libs.values()) + unattributed}, of which without "
              f"symbols {unattributed}")
        for g, n in grouped.most_common():
            print(f"   {g:32s} {n:9d} bytes  {100 * n / exe:5.1f} %")
        top = [(lib, n) for lib, n in libs.most_common(12)]
        print("   largest libraries:", ", ".join(f"{lib} {n}" for lib, n in top))


if __name__ == "__main__":
    main()
