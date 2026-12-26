r"""FFTW's NEON code for doubles and the ARMv8 cycle counter in the AArch64 dependency build, as the user decided
(framework_plan.md, Section 158.10): packaging/build_deps_linux.sh applies packaging/fftw_neon.cmake to FFTW's source
and passes -DENABLE_NEON=ON -DENABLE_ARMV8_CNTVCT=ON on aarch64/arm64 only (x86-64 keeps SSE2 and AVX2, other
processors nothing), and its header and comment say so; BUILDING.md's sentence that FFTW has vector code for doubles
only on x86-64 is corrected. Idempotent: a replacement checks for its new text first, then for its old text exactly
once. Files keep their line endings.

Usage: python edit_fftw_neon_build.py <repository root>"""
import sys
from pathlib import Path

root = Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    for old, new, what in pairs:
        if new in text:
            print(f"{rel}: {what}: made already")
        elif text.count(old) == 1:
            text = text.replace(old, new)
            print(f"{rel}: {what}")
        else:
            raise SystemExit(f"{rel}: {what}: the old text is there {text.count(old)} times")
    p.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))


edit("packaging/build_deps_linux.sh", [
    ("# C++, Fortran, tools, tests or examples), with zlib's deflate filter; FFTW in double precision only, with its SSE2\n"
     "# and AVX2 code (chosen at run time), without threads; zlib-ng with its own interface (zng_ functions), so that it\n"
     "# stays apart from zlib. SOUNDCARD_DEPS_BUILD sets where the build folders go (default $HOME/soundcard-deps/build).\n",
     "# C++, Fortran, tools, tests or examples), with zlib's deflate filter; FFTW in double precision only, without threads,\n"
     "# with its SSE2 and AVX2 code (chosen at run time) on x86-64 and its NEON code with the ARMv8 cycle counter on AArch64\n"
     "# (packaging/fftw_neon.cmake); zlib-ng with its own interface (zng_ functions), so that it stays apart from zlib.\n"
     "# SOUNDCARD_DEPS_BUILD sets where the build folders go (default $HOME/soundcard-deps/build).\n",
     "the header names FFTW's code on each processor"),
    ("# SSE2 and AVX2 on x86-64 (FFTW picks them at run time); FFTW has no SIMD code for doubles on other processors\n"
     "case \"$(uname -m)\" in\n"
     "    x86_64|amd64) FFTW_SIMD=\"-DENABLE_SSE2=ON -DENABLE_AVX2=ON\" ;;\n"
     "    *) FFTW_SIMD=\"\" ;;\n"
     "esac\n",
     "# SSE2 and AVX2 on x86-64 (FFTW picks them at run time). On AArch64 FFTW's NEON code for doubles and the ARMv8 virtual\n"
     "# counter, by which FFTW measures its plans: its configure build has both, its CMake build neither until\n"
     "# fftw_neon.cmake adds the options (framework_plan.md, Sections 158.7 to 158.10); it is applied here only, and its\n"
     "# options are off unless passed. No SIMD code for doubles on other processors.\n"
     "case \"$(uname -m)\" in\n"
     "    x86_64|amd64) FFTW_SIMD=\"-DENABLE_SSE2=ON -DENABLE_AVX2=ON\" ;;\n"
     "    aarch64|arm64)\n"
     "        cmake -DDIR=\"$SRC/fftw-3.3.10\" -P \"$HERE/fftw_neon.cmake\"\n"
     "        FFTW_SIMD=\"-DENABLE_NEON=ON -DENABLE_ARMV8_CNTVCT=ON\" ;;\n"
     "    *) FFTW_SIMD=\"\" ;;\n"
     "esac\n",
     "NEON and the counter on AArch64"),
])

edit("BUILDING.md", [
    ("may matter more: FFTW has vector code for doubles only on x86-64 (`packaging/build_deps_linux.sh`), so its transforms\n"
     "there, and the loops written plainly, are what the compiler makes of them.",
     "may matter more: the loops written plainly are what the compiler makes of them there, while FFTW's transforms run its\n"
     "own NEON code for doubles, which `packaging/build_deps_linux.sh` builds in on AArch64 through\n"
     "`packaging/fftw_neon.cmake` (FFTW's CMake build has no option for it otherwise).",
     "BUILDING.md: FFTW's NEON code on AArch64"),
])
