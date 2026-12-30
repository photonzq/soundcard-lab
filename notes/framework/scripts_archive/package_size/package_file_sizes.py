"""The programs' sizes in a package archive, as Section 178.6 of framework_plan.md reports them: each program and the
FFT library (the launcher at the package's root, everything in bin/), its size unpacked and, in a zip, its compressed
size; their sum; and the archive's own size. Prints one line per file, MB = 10^6 bytes.

    python package_file_sizes.py <soundcardlab-...-windows-x64.zip | soundcardlab-...-linux-x86_64.tar.gz>
"""
import os
import sys
import tarfile
import zipfile

PROGRAMS = ("soundcardlab", "soundcardlab.exe")


def is_program(rel):
    """The launcher at the root, and every file in bin/."""
    parts = rel.split("/")
    return (len(parts) == 2 and parts[1] in PROGRAMS) or (len(parts) == 3 and parts[1] == "bin" and parts[2])


def main():
    path = sys.argv[1]
    rows = []
    if path.endswith(".zip"):
        with zipfile.ZipFile(path) as z:
            for i in z.infolist():
                if is_program(i.filename):
                    rows.append((i.filename.split("/", 1)[1], i.file_size, i.compress_size))
    else:
        with tarfile.open(path) as t:
            for m in t.getmembers():
                if m.isfile() and is_program(m.name):
                    rows.append((m.name.split("/", 1)[1], m.size, None))
    rows.sort()
    for name, size, packed in rows:
        print(f"{name:28s} {size / 1e6:7.3f} MB" + (f"   in the zip {packed / 1e6:6.3f} MB" if packed is not None else ""))
    total = sum(r[1] for r in rows)
    packed = sum(r[2] for r in rows if r[2] is not None)
    print(f"{'programs':28s} {total / 1e6:7.3f} MB" + (f"   in the zip {packed / 1e6:6.3f} MB" if packed else ""))
    print(f"{'archive':28s} {os.path.getsize(path) / 1e6:7.3f} MB")


if __name__ == "__main__":
    main()
