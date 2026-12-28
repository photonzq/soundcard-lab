"""How much of a built program each library takes, from the sizes of its symbols: nm -S lists every defined symbol with
its size, and each is put in a group by its name. HDF5 names its functions and tables H5... (H5F_open, H5D__chunk_...,
H5T_NATIVE_...); FFTW's are fftw_... (its X() macro); zlib's and zlib-ng's are inflate..., deflate..., crc32...,
adler32..., _tr_..., zng_...; the C++ runtime's are mangled std:: names (_ZNSt..., _ZSt..., _ZNKSt..., __cxa_...,
__gxx_...); the rest is the program's own code, CivetWeb, yyjson, PFFFT, pocketfft and the C library's static parts.
Symbols without a size (labels) and a library's static helpers that do not follow its prefix are not counted in its
group, so each group is a lower bound. Also prints the sizes of the program's sections. The nm to use is taken from the
environment variable NM (llvm-nm for an Android library), else nm. Arguments: the programs' paths.
"""
import os
import re
import subprocess
import sys

GROUPS = [
    ("HDF5", re.compile(r"^_?H5")),
    ("FFTW", re.compile(r"^_?fftwf?_")),
    ("zlib", re.compile(r"^_?(inflate|deflate|crc32|adler32|_tr_|zng_|zcalloc|zcfree|z_errmsg|get_crc_table|compress|"
                        r"uncompress)")),
    ("C++ runtime", re.compile(r"^_?(_ZNSt|_ZSt|_ZNKSt|_ZTVSt|_ZTISt|_ZTSSt|__cxa_|__gxx_|_ZN9__gnu_cxx|_ZNK9__gnu_cxx|"
                               r"_ZNSt3__1|_ZNKSt3__1)")),
]
NM = os.environ.get("NM", "nm")

for path in sys.argv[1:]:
    out = subprocess.run([NM, "-S", "--defined-only", path], capture_output=True, text=True).stdout
    total = 0
    sums = {name: 0 for name, _ in GROUPS}
    for line in out.splitlines():
        parts = line.split()
        if len(parts) != 4:
            continue
        size, name = int(parts[1], 16), parts[3]
        total += size
        for gname, pattern in GROUPS:
            if pattern.match(name):
                sums[gname] += size
                break
    print(f"{path}: {os.path.getsize(path)} bytes in the file, {total} bytes in sized symbols")
    for gname, _ in GROUPS:
        print(f"  {gname}: {sums[gname]} bytes ({100.0 * sums[gname] / total if total else 0:.1f} % of the symbols)")
    rest = total - sum(sums.values())
    print(f"  the rest: {rest} bytes ({100.0 * rest / total if total else 0:.1f} %)")
