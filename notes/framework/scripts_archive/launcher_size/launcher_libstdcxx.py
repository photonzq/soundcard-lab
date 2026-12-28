"""What libstdc++ gives the Linux launcher after the split (framework_plan.md, Section 43.3, item 4): the launcher's
symbols that libstdc++.a or libgcc defines, summed by what they are for (std::string, the demangler that the default
terminate handler uses, exception handling and the unwinder, operator new and delete, streams and locales, the rest),
from `nm --size-sort -S` of the unstripped launcher in the build folder given. Run on the Linux build machine.

    python3 launcher_libstdcxx.py <build folder>
"""
import re
import subprocess
import sys
from pathlib import Path

B = Path(sys.argv[1])


def gcc_file(name):
    return subprocess.run(["g++", "-print-file-name=" + name], capture_output=True, text=True).stdout.strip()


def defined(path):
    out = subprocess.run(["nm", "--defined-only", path], capture_output=True, text=True).stdout
    return {p[2] for p in (line.split() for line in out.splitlines()) if len(p) == 3}


LIBS = defined(gcc_file("libstdc++.a")) | defined(gcc_file("libgcc.a")) | defined(gcc_file("libgcc_eh.a"))
GROUPS = [
    ("std::string and std::wstring", re.compile(r"basic_string|char_traits|__cxx11::to_string|stoi|stol")),
    ("the demangler (the default terminate handler names the exception's type)",
     re.compile(r"^d_|__cxa_demangle|cplus_demangle|__gcclibcxx_demangle|d_print|demangle")),
    ("exception handling and the unwinder", re.compile(r"_Unwind|__cxa_|__gxx_personality|eh_|_Z.*exception|"
                                                         r"terminate|unexpected|bad_|__dynamic_cast|type_info|"
                                                         r"__class_type_info|__si_class|__vmi_class|uw_|execute_cfa|"
                                                         r"search_object|init_object|fde|frame_")),
    ("operator new and delete", re.compile(r"operator new|operator delete|nothrow")),
    ("streams and locales", re.compile(r"ios|locale|stream|ctype|codecvt|num_put|num_get|facet")),
]


def main():
    prog = B / "launcher" / "soundcardlab"
    out = subprocess.run(["nm", "--size-sort", "-S", str(prog)], capture_output=True, text=True, check=True).stdout
    rows = []
    for line in out.splitlines():
        p = line.split()
        if len(p) == 4 and p[2].lower() in "tdbr" and p[3] in LIBS:
            rows.append((int(p[1], 16), p[3]))
    names = subprocess.run(["c++filt"], input="\n".join(n for _, n in rows), capture_output=True,
                           text=True).stdout.splitlines()
    sums = {}
    for (size, _), name in zip(rows, names):
        label = next((lab for lab, rx in GROUPS if rx.search(name)), "the rest")
        sums[label] = sums.get(label, 0) + size
    total = sum(s for s, _ in rows)
    print(f"libstdc++ and libgcc in {prog}: {total} bytes of symbols")
    for label, s in sorted(sums.items(), key=lambda kv: -kv[1]):
        print(f"{s:9d}  {label}")


if __name__ == "__main__":
    main()
