"""engine/cmake/scm_mkl.cmake, Linux: libmkl_intel_lp64.so.2 copied too. On Linux mkl_rt loads the LP64 interface as a
library of its own (on Windows it is inside mkl_rt.2.dll); without it every transform stopped the program with "Intel
oneMKL FATAL ERROR: Cannot load libmkl_intel_lp64.so.2". With it, LD_DEBUG=files showed fft_checks loading
libmkl_rt, _intel_lp64, _core, _sequential and _avx2 from the build folder, and the C and C++ libraries from the
system. Run from the repository's root."""
import pathlib

PAIRS = [
    ("""        foreach(name mkl_rt mkl_core mkl_sequential mkl_def mkl_mc3 mkl_avx2 mkl_avx512)
            if(NOT EXISTS "${lib_dir}/lib${name}.so.2")""",
     """        # on Linux mkl_rt also loads the LP64 interface as a library of its own (on Windows it is inside mkl_rt)
        foreach(name mkl_rt mkl_intel_lp64 mkl_core mkl_sequential mkl_def mkl_mc3 mkl_avx2 mkl_avx512)
            if(NOT EXISTS "${lib_dir}/lib${name}.so.2")"""),
    ("""# DLLs on Windows, the lib*.so.2 on Linux, where the programs link the copy (through its link name libmkl_rt.so) and
# so find it in the build folder.""",
     """# DLLs on Windows, the lib*.so.2 on Linux, with mkl_intel_lp64 (the LP64 interface, a library of its own there),
# where the programs link the copy (through its link name libmkl_rt.so) and so find it in the build folder."""),
]

p = pathlib.Path("engine/cmake/scm_mkl.cmake")
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
for old, new in PAIRS:
    if s.count(old) != 1:
        raise SystemExit(f"found {s.count(old)} times:\n{old}")
    s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("scm_mkl.cmake:", len(PAIRS), "edits")
