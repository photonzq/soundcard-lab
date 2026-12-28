"""What the Linux launcher (soundcardlab) is made of: each symbol of the unstripped program in the package's build
folder (`nm --size-sort -S`, code and data), assigned to the static library that defines a symbol of that name (`nm`
of each archive the link takes: FFTW, libstdc++, libgcc, engine_core, engine_platform, engine_yyjson) or to the
launcher's own object, and summed per library; then the largest symbols. Names are compared mangled, as the linker
sees them. Run on the Linux build machine; nothing is written.

    python3 launcher_symbols.py <package build folder>
"""
import subprocess
import sys
from pathlib import Path

B = Path(sys.argv[1])
HOME = Path.home()


def gcc_file(name):
    return Path(subprocess.run(["g++", "-print-file-name=" + name], capture_output=True, text=True).stdout.strip())


ARCHIVES = [
    ("launcher.cpp (its own code)", list(B.glob("launcher/CMakeFiles/launcher.dir/*.o"))),
    ("engine_platform (shm, engine host and folder, crash report)", [B / "engine/libengine_platform.a"]),
    ("engine_core (the engine's processing core)", [B / "engine/libengine_core.a"]),
    ("FFTW (static, through engine_core)", list((HOME / "soundcard-deps/install/fftw").glob("lib*/libfftw3.a"))),
    ("yyjson", list(B.glob("engine/libengine_yyjson.a")) + list(B.glob("**/libyyjson.a"))),
    ("libstdc++ (linked in statically)", [gcc_file("libstdc++.a")]),
    ("libgcc and its unwinder (linked in statically)", [gcc_file("libgcc.a"), gcc_file("libgcc_eh.a")]),
]


def defined(path):
    out = subprocess.run(["nm", "--defined-only", str(path)], capture_output=True, text=True).stdout
    names = set()
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 3:
            names.add(parts[2])
    return names


def main():
    owners = []
    for label, paths in ARCHIVES:
        names = set()
        for p in paths:
            if p.exists():
                names |= defined(p)
        owners.append((label, names))
    prog = B / "launcher" / "soundcardlab"
    out = subprocess.run(["nm", "--size-sort", "-S", str(prog)], capture_output=True, text=True, check=True).stdout
    sums, rows = {}, []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) != 4 or parts[2].lower() not in "tdbr":
            continue
        size, name = int(parts[1], 16), parts[3]
        rows.append((size, name))
        label = next((lab for lab, names in owners if name in names), "the C library's static parts and others")
        sums[label] = sums.get(label, 0) + size
    total = sum(s for s, _ in rows)
    print(f"{prog}: {prog.stat().st_size} bytes unstripped; symbols with a size: {len(rows)}, {total} bytes")
    for label, s in sorted(sums.items(), key=lambda kv: -kv[1]):
        print(f"{s:10d}  {100 * s / total:5.1f} %  {label}")
    names = subprocess.run(["c++filt"], input="\n".join(n for _, n in sorted(rows, reverse=True)[:10]),
                           capture_output=True, text=True).stdout.splitlines()
    print("largest symbols:")
    for (size, _), name in zip(sorted(rows, reverse=True)[:10], names):
        print(f"{size:10d}  {name[:100]}")


if __name__ == "__main__":
    main()
