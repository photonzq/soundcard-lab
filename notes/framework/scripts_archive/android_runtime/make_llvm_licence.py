"""Writes licenses/LLVM-runtimes-LICENSE.txt: the licences of LLVM's runtime libraries that the Android app carries
(framework_plan.md, Section 178.10), each copied unchanged after a short header that says which part of the app each
covers.

The texts are the LLVM project's LICENSE.TXT files of release 21.1.0, the release line of the NDK r30's clang
(21.0.0, Android's r574158c):
    https://raw.githubusercontent.com/llvm/llvm-project/llvmorg-21.1.0/libcxx/LICENSE.TXT
    https://raw.githubusercontent.com/llvm/llvm-project/llvmorg-21.1.0/libcxxabi/LICENSE.TXT
    https://raw.githubusercontent.com/llvm/llvm-project/llvmorg-21.1.0/libunwind/LICENSE.TXT
    https://raw.githubusercontent.com/llvm/llvm-project/llvmorg-21.1.0/compiler-rt/LICENSE.TXT
saved as libcxx.txt, libcxxabi.txt, libunwind.txt and compiler-rt.txt in one folder. The NDK's NOTICE.toolchain
carries the same texts for libc++, libc++abi and compiler-rt (compared with diff -w; libunwind has no section there).

    python make_llvm_licence.py <folder of the four texts> <repository root>
"""
import sys
from pathlib import Path

HEADER = """\
LLVM's runtime libraries in the Android app

The app carries libc++ with libc++abi, LLVM's C++ standard library and its support for the C++ ABI, as
lib/arm64-v8a/libc++_shared.so, which the app's libraries share. It is linked from the Android NDK's static libraries
of the two (NDK r30, clang 21.0.0), unmodified, and keeps only the parts that the app's libraries use. The NDK's
compiler also links two more of LLVM's runtime libraries into each of the app's libraries, as it does into every
library it builds: libunwind, the unwinder that C++ exceptions use, and compiler-rt's builtins, helper routines for
arithmetic. The licence of each of the four follows, unchanged, as its LICENSE.TXT in the LLVM project gives it
(llvm-project, release 21.1.0): libc++, libc++abi, libunwind and compiler-rt.
"""

PARTS = [("libc++", "libcxx"), ("libc++abi", "libcxxabi"), ("libunwind", "libunwind"),
         ("compiler-rt", "compiler-rt")]


def main():
    src = Path(sys.argv[1])
    root = Path(sys.argv[2])
    out = HEADER
    for name, folder in PARTS:
        text = (src / f"{folder}.txt").read_bytes().decode("utf-8").replace("\r\n", "\n")
        rule = "#" * 80
        out += f"\n\n{rule}\n{name}: llvm-project, release 21.1.0, {folder}/LICENSE.TXT\n{rule}\n\n"
        out += text.rstrip("\n") + "\n"
    dest = root / "licenses" / "LLVM-runtimes-LICENSE.txt"
    dest.write_bytes(out.encode("utf-8"))
    print(f"{dest}: {len(out.encode('utf-8'))} bytes, {out.count(chr(10))} lines")


if __name__ == "__main__":
    main()
